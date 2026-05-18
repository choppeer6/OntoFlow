from __future__ import annotations

import argparse
import json
import site
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

CURRENT_FILE = Path(__file__).resolve()
PROJECT_ROOT = CURRENT_FILE.parent.parent
VENDOR_DIR = PROJECT_ROOT / ".vendor"

if VENDOR_DIR.exists():
    sys.path.insert(0, str(VENDOR_DIR))

user_site = site.getusersitepackages()
if user_site and user_site not in sys.path:
    sys.path.append(user_site)

from agent_system.dsl_loader import load_project_model
from agent_system.generator import generate_project_from_model
from agent_system.planner import build_tasks
from agent_system.project_layout import ProjectLayout
from agent_system.result_models import CommandResult, ErrorDetail
from agent_system.verification_service import VerificationService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OntoAgent — AI-driven multi-agent software generation platform")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate_parser = subparsers.add_parser("generate", help="Generate a Spring Boot skeleton project from DSL (skips LLM logic)")
    generate_parser.add_argument("--dsl-dir", default="dsl", help="Directory containing DSL files")
    generate_parser.add_argument("--output-dir", default="generated/demo-app", help="Directory for generated project")
    generate_parser.add_argument("--base-package", default="com.example.demo", help="Base Java package")
    generate_parser.add_argument("--app-name", default="demo-app", help="Generated Maven artifact name")
    generate_parser.add_argument("--verify", action="store_true", help="Run Maven compile verification after generation")

    plan_parser = subparsers.add_parser("plan", help="Preview planner tasks for the current DSL")
    plan_parser.add_argument("--dsl-dir", default="dsl", help="Directory containing DSL files")

    graph_parser = subparsers.add_parser("graph", help="Run the full LLM Agent pipeline via LangGraph (skeleton + LLM synthesis + verification + self-healing)")
    graph_parser.add_argument("--dsl-dir", default="dsl", help="Directory containing DSL files")
    graph_parser.add_argument("--output-dir", default="generated/demo-app", help="Directory for generated project")
    graph_parser.add_argument("--base-package", default="com.example.demo", help="Base Java package")
    graph_parser.add_argument("--app-name", default="demo-app", help="Generated Maven artifact name")
    graph_parser.add_argument("--verify", action="store_true", help="Run Maven compile verification after generation")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "generate":
        result = run_generate(args)
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        if not result.success:
            raise SystemExit(1)
        return

    if args.command == "plan":
        result = run_plan(args)
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        if not result.success:
            raise SystemExit(1)
        return

    if args.command == "graph":
        result = run_graph_cmd(args)
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        if not result.success:
            raise SystemExit(1)
        return

    parser.error(f"Unsupported command: {args.command}")


def run_generate(args: argparse.Namespace) -> CommandResult:
    try:
        project_model = load_project_model(Path(args.dsl_dir))
    except Exception as exc:
        return CommandResult(
            success=False,
            errors=[
                ErrorDetail(
                    code="DSL_LOAD_FAILED",
                    stage="loader",
                    message=str(exc),
                    details={"dsl_dir": args.dsl_dir},
                )
            ],
        )

    try:
        output_dir = Path(args.output_dir)
        layout = ProjectLayout(base_package=args.base_package, app_name=args.app_name)
        integration_result = generate_project_from_model(project_model, output_dir, layout)
    except Exception as exc:
        return CommandResult(
            success=False,
            errors=[
                ErrorDetail(
                    code="INTEGRATION_FAILED",
                    stage="integration",
                    message=str(exc),
                    details={"output_dir": args.output_dir},
                )
            ],
        )

    data: dict[str, object] = {
        "project_dir": integration_result.project_dir,
        "tasks_executed": integration_result.tasks_executed,
        "generated_files": integration_result.generated_files,
        "created_base_files": integration_result.created_base_files,
    }

    if args.verify:
        try:
            verification_result = VerificationService().verify_compile(integration_result.project_dir)
            data["verification"] = verification_result
            if not verification_result.success:
                return CommandResult(
                    success=False,
                    data=data,
                    errors=[
                        ErrorDetail(
                            code="VERIFICATION_FAILED",
                            stage="verification",
                            message="Maven compile failed",
                            details={"exit_code": verification_result.exit_code},
                        )
                    ],
                )
        except Exception as exc:
            return CommandResult(
                success=False,
                data=data,
                errors=[
                    ErrorDetail(
                        code="VERIFICATION_ERROR",
                        stage="verification",
                        message=str(exc),
                        details={"project_dir": str(integration_result.project_dir)},
                    )
                ],
            )

    return CommandResult(success=True, data=data)


def run_plan(args: argparse.Namespace) -> CommandResult:
    try:
        project_model = load_project_model(Path(args.dsl_dir))
        tasks = [task.model_dump() for task in build_tasks(project_model)]
        return CommandResult(success=True, data={"tasks": tasks})
    except Exception as exc:
        return CommandResult(
            success=False,
            errors=[
                ErrorDetail(
                    code="PLAN_BUILD_FAILED",
                    stage="planner",
                    message=str(exc),
                    details={"dsl_dir": args.dsl_dir},
                )
            ],
        )


def run_graph_cmd(args: argparse.Namespace) -> CommandResult:
    """通过 LangGraph 流水线运行生成流程。"""
    try:
        from agent_system.graph_runner import run_graph
        from agent_system.project_layout import ProjectLayout as PL
    except ImportError as exc:
        return CommandResult(
            success=False,
            errors=[
                ErrorDetail(
                    code="LANGGRAPH_NOT_AVAILABLE",
                    stage="graph",
                    message=f"LangGraph not installed: {exc}",
                    details={},
                )
            ],
        )

    try:
        layout = PL(base_package=args.base_package, app_name=args.app_name)
        final_state = run_graph(
            dsl_dir=Path(args.dsl_dir),
            output_dir=Path(args.output_dir),
            layout=layout,
            verify=args.verify,
        )
    except Exception as exc:
        return CommandResult(
            success=False,
            errors=[
                ErrorDetail(
                    code="GRAPH_RUN_FAILED",
                    stage="graph",
                    message=str(exc),
                    details={},
                )
            ],
        )

    data: dict[str, object] = {
        "project_dir": str(final_state.get("project_dir") or ""),
        "tasks_executed": final_state.get("tasks_executed", []),
        "generated_files": final_state.get("generated_files", []),
        "verification_exit_code": final_state.get("verification_exit_code"),
        "graph_errors": final_state.get("errors", []),
    }
    success = bool(final_state.get("success", False))
    errors = []
    if not success:
        for msg in final_state.get("errors", []):
            errors.append(ErrorDetail(code="GRAPH_ERROR", stage="graph", message=msg, details={}))
        if not errors:
            errors.append(ErrorDetail(code="GRAPH_FAILED", stage="graph", message="Graph run failed", details={}))

    return CommandResult(success=success, data=data, errors=errors)


if __name__ == "__main__":
    main()
