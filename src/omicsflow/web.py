from __future__ import annotations

import html
import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from .db import RunStore
from .models import RunRecord
from .registry import RECIPE_REGISTRY


STATUS_LABELS = {
    "planned": "已计划",
    "running": "运行中",
    "completed": "已完成",
    "failed": "失败",
    "resumed": "已恢复",
}

ARTIFACT_GROUPS = {
    "qc": ("qc", "fastp", "fastqc"),
    "mapping": ("mapping", "bam", "flagstat"),
    "counts": ("counts", "count"),
    "peaks": ("peaks", "narrowpeak", "xls"),
    "matrix": ("matrix", "h5ad", "mtx"),
    "multiqc": ("multiqc",),
    "reports": ("report", "reports"),
}


def _escape(value: object) -> str:
    return html.escape(str(value))


def _read_text_tail(path: Path, limit: int) -> str:
    if not path.exists():
        return "暂无日志文件"
    text = path.read_text(encoding="utf-8", errors="replace")
    return text[-limit:]


def _status_badge(status: str) -> str:
    classes = {
        "planned": "badge badge-plan",
        "running": "badge badge-run",
        "completed": "badge badge-ok",
        "failed": "badge badge-fail",
        "resumed": "badge badge-resume",
    }
    return f"<span class='{classes.get(status, 'badge')}'>{_escape(STATUS_LABELS.get(status, status))}</span>"


def _run_link(run_id: str, label: str, page: str = "run", **query: str) -> str:
    params = {"run_id": run_id}
    params.update(query)
    href = f"/{page}?{urlencode(params)}"
    return f"<a href='{href}'>{_escape(label)}</a>"


def _artifact_group(path: Path) -> str:
    probe = path.as_posix().lower()
    for group, tokens in ARTIFACT_GROUPS.items():
        if any(token in probe for token in tokens):
            return group
    return "other"


def _artifact_index(root: Path) -> dict[str, list[Path]]:
    grouped: dict[str, list[Path]] = {group: [] for group in [*ARTIFACT_GROUPS, "other"]}
    if not root.exists():
        return grouped
    for path in sorted(root.rglob("*")):
        if path.is_file():
            grouped[_artifact_group(path)].append(path)
    return grouped


class Page:
    def __init__(self, title: str, body: str) -> None:
        self.title = title
        self.body = body

    def render(self) -> bytes:
        return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_escape(self.title)}</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f8fafc;
      --panel: #ffffff;
      --text: #111827;
      --muted: #6b7280;
      --line: #e5e7eb;
      --accent: #0f766e;
      --danger: #b91c1c;
      --ok: #047857;
      --warn: #b45309;
    }}
    body {{ margin: 0; background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    header {{ padding: 20px 28px; background: #0f172a; color: white; display: flex; align-items: center; justify-content: space-between; gap: 16px; }}
    header a {{ color: white; text-decoration: none; }}
    main {{ padding: 24px 28px 40px; max-width: 1280px; margin: 0 auto; }}
    h1 {{ margin: 0; font-size: 22px; }}
    h2 {{ margin-top: 0; font-size: 18px; }}
    a {{ color: var(--accent); }}
    table {{ width: 100%; border-collapse: collapse; background: var(--panel); }}
    th, td {{ padding: 11px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
    th {{ color: #374151; background: #f9fafb; font-weight: 650; }}
    .toolbar {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 16px; }}
    .tabs a, .button {{ display: inline-block; padding: 7px 10px; border: 1px solid var(--line); border-radius: 6px; background: white; text-decoration: none; margin-right: 6px; }}
    .panel {{ background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
    .muted {{ color: var(--muted); }}
    .badge {{ display: inline-block; border-radius: 999px; padding: 3px 9px; font-size: 12px; border: 1px solid var(--line); }}
    .badge-plan {{ color: var(--warn); background: #fffbeb; border-color: #fde68a; }}
    .badge-run {{ color: #1d4ed8; background: #eff6ff; border-color: #bfdbfe; }}
    .badge-ok {{ color: var(--ok); background: #ecfdf5; border-color: #bbf7d0; }}
    .badge-fail {{ color: var(--danger); background: #fef2f2; border-color: #fecaca; }}
    .badge-resume {{ color: #6d28d9; background: #f5f3ff; border-color: #ddd6fe; }}
    pre {{ margin: 0; padding: 16px; overflow: auto; background: #111827; color: #f9fafb; border-radius: 8px; }}
    code {{ background: #f3f4f6; padding: 2px 5px; border-radius: 4px; }}
    ul {{ margin-top: 8px; }}
  </style>
</head>
<body>
  <header>
    <a href="/"><h1>omicsflow</h1></a>
    <nav><a href="/recipes">Recipes</a> · <a href="/api/runs">API</a></nav>
  </header>
  <main>{self.body}</main>
</body>
</html>""".encode("utf-8")


class OmicsflowHandler(BaseHTTPRequestHandler):
    store: RunStore | None = None

    def _store(self) -> RunStore:
        if self.__class__.store is None:
            self.__class__.store = RunStore()
        return self.__class__.store

    def _send_page(self, page: Page, status: int = 200) -> None:
        payload = page.render()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: object, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        if parsed.path == "/":
            self._runs(params)
        elif parsed.path == "/run":
            self._run_detail(self._param(params, "run_id"))
        elif parsed.path == "/logs":
            self._logs(self._param(params, "run_id"), self._int_param(params, "limit", 8000))
        elif parsed.path == "/artifacts":
            self._artifacts(self._param(params, "run_id"))
        elif parsed.path == "/report":
            self._report(self._param(params, "run_id"))
        elif parsed.path == "/recipes":
            self._recipes()
        elif parsed.path == "/api/runs":
            self._api_runs()
        elif parsed.path == "/api/run":
            self._api_run(self._param(params, "run_id"))
        else:
            self._send_page(Page("Not Found", "<div class='panel'><h2>页面不存在</h2></div>"), 404)

    def _param(self, params: dict[str, list[str]], name: str) -> str:
        return params.get(name, [""])[0]

    def _int_param(self, params: dict[str, list[str]], name: str, default: int) -> int:
        raw = self._param(params, name)
        return int(raw) if raw.isdigit() else default

    def _record_or_404(self, run_id: str) -> RunRecord | None:
        record = self._store().get_run(run_id)
        if record is None:
            self._send_page(Page("运行不存在", "<div class='panel'><h2>运行不存在</h2><p>请检查 run_id。</p></div>"), 404)
        return record

    def _runs(self, params: dict[str, list[str]]) -> None:
        status_filter = self._param(params, "status")
        records = self._store().list_runs()
        if status_filter:
            records = [record for record in records if record.status == status_filter]

        tabs = [""] + list(STATUS_LABELS)
        tab_html = "".join(
            f"<a href='/{('?status=' + status) if status else ''}'>{_escape(STATUS_LABELS.get(status, '全部'))}</a>"
            for status in tabs
        )
        rows = [self._run_row(record) for record in records]
        empty = "<tr><td colspan='8' class='muted'>暂无运行记录</td></tr>" if not rows else ""
        body = f"""
<div class="toolbar">
  <div>
    <h2>运行列表</h2>
    <div class="muted">查看状态、日志、产物索引和报告预览。</div>
  </div>
  <div class="tabs">{tab_html}</div>
</div>
<table>
  <tr><th>Run ID</th><th>项目</th><th>分析</th><th>状态</th><th>开始</th><th>结束</th><th>产物</th><th>操作</th></tr>
  {''.join(rows)}
  {empty}
</table>
"""
        self._send_page(Page("omicsflow 运行列表", body))

    def _run_row(self, record: RunRecord) -> str:
        return (
            "<tr>"
            f"<td>{_run_link(record.run_id, record.run_id)}</td>"
            f"<td>{_escape(record.project_name)}</td>"
            f"<td>{_escape(record.analysis)}</td>"
            f"<td>{_status_badge(record.status)}</td>"
            f"<td>{_escape(record.started_at)}</td>"
            f"<td>{_escape(record.ended_at or '-')}</td>"
            f"<td><code>{_escape(record.artifact_path)}</code></td>"
            f"<td>{_run_link(record.run_id, '日志', 'logs')} · {_run_link(record.run_id, '产物', 'artifacts')} · {_run_link(record.run_id, '报告', 'report')}</td>"
            "</tr>"
        )

    def _run_detail(self, run_id: str) -> None:
        record = self._record_or_404(run_id)
        if record is None:
            return
        commands = json.loads(record.commands_json)
        command_items = "".join(f"<li><code>{_escape(' '.join(command))}</code></li>" for command in commands)
        body = f"""
<div class="panel">
  <h2>{_escape(record.run_id)}</h2>
  <div class="grid">
    <div><strong>项目</strong><br>{_escape(record.project_name)}</div>
    <div><strong>分析</strong><br>{_escape(record.analysis)}</div>
    <div><strong>状态</strong><br>{_status_badge(record.status)}</div>
    <div><strong>开始时间</strong><br>{_escape(record.started_at)}</div>
    <div><strong>结束时间</strong><br>{_escape(record.ended_at or '-')}</div>
    <div><strong>报告</strong><br>{_escape(record.report_path or '未生成')}</div>
  </div>
</div>
<div class="panel">
  <h2>快捷入口</h2>
  {_run_link(record.run_id, '查看日志', 'logs', limit='12000')} {_run_link(record.run_id, '产物索引', 'artifacts')} {_run_link(record.run_id, '报告预览', 'report')}
</div>
<div class="panel">
  <h2>Pixi 命令</h2>
  <ul>{command_items}</ul>
</div>
"""
        self._send_page(Page(record.run_id, body))

    def _logs(self, run_id: str, limit: int) -> None:
        record = self._record_or_404(run_id)
        if record is None:
            return
        log_tail = _read_text_tail(Path(record.log_path), limit)
        body = f"""
<div class="toolbar">
  <div><h2>{_escape(run_id)} 日志</h2><div class="muted">显示最后 {limit} 个字符。</div></div>
  <div>{_run_link(run_id, '4K', 'logs', limit='4000')} {_run_link(run_id, '12K', 'logs', limit='12000')} {_run_link(run_id, '详情', 'run')}</div>
</div>
<pre>{_escape(log_tail)}</pre>
"""
        self._send_page(Page(f"{run_id} 日志", body))

    def _artifacts(self, run_id: str) -> None:
        record = self._record_or_404(run_id)
        if record is None:
            return
        root = Path(record.artifact_path)
        grouped = _artifact_index(root)
        panels = []
        for group, files in grouped.items():
            shown = files[:100]
            items = "".join(f"<li><code>{_escape(path.as_posix())}</code></li>" for path in shown)
            if not items:
                items = "<li class='muted'>暂无文件</li>"
            if len(files) > len(shown):
                items += f"<li class='muted'>还有 {len(files) - len(shown)} 个文件未显示</li>"
            panels.append(f"<div class='panel'><h2>{_escape(group)} ({len(files)})</h2><ul>{items}</ul></div>")
        body = f"<h2>{_escape(run_id)} 产物索引</h2><p class='muted'>根目录: <code>{_escape(root)}</code></p>{''.join(panels)}"
        self._send_page(Page(f"{run_id} 产物", body))

    def _report(self, run_id: str) -> None:
        record = self._record_or_404(run_id)
        if record is None:
            return
        path = Path(record.report_path)
        if path.exists():
            body = path.read_text(encoding="utf-8")
            self._send_page(Page(f"{run_id} 报告", body))
        else:
            body = f"<div class='panel'><h2>报告尚未生成</h2><p>运行 <code>{_escape(run_id)}</code> 还没有 report.html。请先执行 <code>omicsflow report { _escape(run_id) }</code>。</p></div>"
            self._send_page(Page(f"{run_id} 报告", body))

    def _recipes(self) -> None:
        panels = []
        for spec in RECIPE_REGISTRY.values():
            aliases = ", ".join(spec.assays + spec.library_strategies)
            refs = ", ".join(spec.reference_keys)
            outputs = ", ".join(spec.primary_outputs)
            panels.append(
                f"<div class='panel'><h2>{_escape(spec.title)} <span class='badge'>{_escape(spec.tier)}</span></h2>"
                f"<p>{_escape(spec.description)}</p>"
                f"<p><strong>标准名:</strong> <code>{_escape(spec.name)}</code></p>"
                f"<p><strong>可识别名称:</strong> {_escape(aliases)}</p>"
                f"<p><strong>参考 key:</strong> {_escape(refs)}</p>"
                f"<p><strong>主要产物:</strong> {_escape(outputs)}</p></div>"
            )
        self._send_page(Page("Recipes", "".join(panels)))

    def _api_runs(self) -> None:
        self._send_json([asdict(record) for record in self._store().list_runs()])

    def _api_run(self, run_id: str) -> None:
        record = self._store().get_run(run_id)
        if record is None:
            self._send_json({"error": "run not found", "run_id": run_id}, 404)
            return
        payload = asdict(record)
        payload["commands"] = json.loads(record.commands_json)
        payload["artifacts"] = {
            group: [path.as_posix() for path in files]
            for group, files in _artifact_index(Path(record.artifact_path)).items()
        }
        self._send_json(payload)


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    OmicsflowHandler.store = RunStore()
    server = ThreadingHTTPServer((host, port), OmicsflowHandler)
    print(f"omicsflow web 已启动: http://{host}:{port}")
    server.serve_forever()
