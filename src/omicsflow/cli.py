from __future__ import annotations

import argparse
import sys

from .config import ConfigError, load_project
from .db import RunStore
from .registry import RECIPE_REGISTRY
from .recipes import RecipeError, plan_commands
from .reporting import generate_report
from .runner import RunError, create_run, resume_run
from .validation import validate_project_contract
from .web import serve


def _unique(values: tuple[str, ...]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omicsflow")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="校验 project.yaml 与 samples.tsv")
    validate.add_argument("project_yaml")

    plan = subparsers.add_parser("plan", help="生成 Pixi 命令计划，不执行")
    plan.add_argument("project_yaml")
    plan.add_argument("--analysis")

    recipes = subparsers.add_parser("recipes", help="列出已注册 Pixi recipe")
    recipes.add_argument("--with-aliases", action="store_true")

    run = subparsers.add_parser("run", help="创建运行台账；添加 --execute 才执行 Pixi")
    run.add_argument("project_yaml")
    run.add_argument("--analysis", required=True)
    run.add_argument("--execute", action="store_true")

    resume = subparsers.add_parser("resume", help="恢复台账状态，不隐式执行 Pixi")
    resume.add_argument("run_id")

    report = subparsers.add_parser("report", help="生成 report_context.json、report.md、report.html")
    report.add_argument("run_id")

    web = subparsers.add_parser("web", help="启动轻量 Web 管理界面")
    web.add_argument("--host", default="127.0.0.1")
    web.add_argument("--port", type=int, default=8765)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "validate":
            project = load_project(args.project_yaml)
            result = validate_project_contract(project)
            if not result.ok:
                for error in result.errors:
                    print(f"错误: {error}", file=sys.stderr)
                return 2
            print(f"校验通过: {project.name}，样本数 {len(project.samples)}，分析 {', '.join(project.analyses)}")
            for warning in result.warnings:
                print(f"警告: {warning}")
            return 0

        if args.command == "plan":
            project = load_project(args.project_yaml)
            for item in plan_commands(project, args.analysis):
                print(" ".join(item.command))
            return 0

        if args.command == "recipes":
            for name, spec in RECIPE_REGISTRY.items():
                print(f"{name}\t{spec.title}\t{spec.tier}\t{spec.description}")
                if args.with_aliases:
                    aliases = ", ".join(_unique(spec.assays + spec.library_strategies))
                    print(f"  aliases: {aliases}")
            return 0

        if args.command == "run":
            project = load_project(args.project_yaml)
            run_id = create_run(project, args.analysis, execute=args.execute)
            if args.execute:
                report_path = generate_report(run_id)
                print(f"运行完成: {run_id}")
                print(f"报告: {report_path}")
            else:
                print(f"已创建运行计划: {run_id}")
            return 0

        if args.command == "resume":
            resume_run(args.run_id, store=RunStore())
            print(f"已标记恢复: {args.run_id}")
            return 0

        if args.command == "report":
            print(generate_report(args.run_id))
            return 0

        if args.command == "web":
            serve(args.host, args.port)
            return 0

    except (ConfigError, RecipeError, RunError, KeyError, ValueError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
