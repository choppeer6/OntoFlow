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

from agent_system.dsl_loader import load_project
from agent_system.result_models import CommandResult, ErrorDetail
from agent_system.validator import validate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OntoAgent v3 -- AI-driven multi-agent Java project generation"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Pipeline command (v3 default)
    pipeline_parser = subparsers.add_parser(
        "pipeline",
        help="Run the full 4-stage Agent pipeline (Analyst -> Architect -> Coder -> QA)"
    )
    pipeline_parser.add_argument("--dsl-dir", default="dsl_v2", help="Directory containing DSL YAML files")
    pipeline_parser.add_argument("--output-dir", default="generated/demo-app", help="Output directory for generated project")
    pipeline_parser.add_argument("--base-package", default="com.example.demo", help="Base Java package")
    pipeline_parser.add_argument("--app-name", default="demo-app", help="Maven artifact name")
    pipeline_parser.add_argument("--verify", action="store_true", help="Run Maven compile after generation")

    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate DSL files")
    validate_parser.add_argument("--dsl-dir", default="dsl_v2", help="Directory containing DSL YAML files")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "pipeline":
        result = run_pipeline_cmd(args)
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        if not result.success:
            raise SystemExit(1)
        return

    if args.command == "validate":
        result = run_validate_cmd(args)
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        if not result.success:
            raise SystemExit(1)
        return

    parser.error(f"Unsupported command: {args.command}")


def run_validate_cmd(args: argparse.Namespace) -> CommandResult:
    """Validate DSL files in the given directory."""
    try:
        models = load_project(Path(args.dsl_dir))
        from agent_system.context import GenerationContext
        ctx = GenerationContext.build(models)
        vr = validate(ctx)
        issues = [
            {"severity": i.severity, "category": i.category, "location": i.location, "message": i.message}
            for i in vr.issues
        ]
        data = {
            "dsl_dir": args.dsl_dir,
            "total_issues": len(vr.issues),
            "errors": len([i for i in vr.issues if i.severity == "error"]),
            "warnings": len([i for i in vr.issues if i.severity == "warning"]),
            "issues": issues,
        }
        has_errors = any(i.severity == "error" for i in vr.issues)
        return CommandResult(success=not has_errors, data=data)
    except Exception as exc:
        return CommandResult(
            success=False,
            errors=[ErrorDetail(code="VALIDATE_FAILED", stage="validate", message=str(exc), details={})],
        )


def run_pipeline_cmd(args: argparse.Namespace) -> CommandResult:
    """Run the full 4-stage Agent pipeline."""
    try:
        from agent_system.graph_runner import run_pipeline
    except ImportError as exc:
        return CommandResult(
            success=False,
            errors=[ErrorDetail(code="PIPELINE_IMPORT_ERROR", stage="pipeline", message=str(exc), details={})],
        )

    try:
        final_state = run_pipeline(
            dsl_dir=Path(args.dsl_dir),
            output_dir=Path(args.output_dir),
            base_package=args.base_package,
            app_name=args.app_name,
            verify=args.verify,
        )
    except Exception as exc:
        return CommandResult(
            success=False,
            errors=[ErrorDetail(code="PIPELINE_FAILED", stage="pipeline", message=str(exc), details={})],
        )

    data: dict = {
        "project_dir": str(final_state.get("output_dir", "")),
        "domain_analysis": final_state.get("domain_analysis"),
        "architecture_blueprint": final_state.get("architecture_blueprint"),
        "generated_project": final_state.get("generated_project"),
        "qa_report": final_state.get("qa_report"),
        "qa_attempts": final_state.get("qa_attempts", 0),
        "pipeline_errors": final_state.get("errors", []),
    }
    success = bool(final_state.get("success", False))
    errors = []
    if not success:
        for msg in final_state.get("errors", []):
            errors.append(ErrorDetail(code="PIPELINE_ERROR", stage="pipeline", message=msg, details={}))
        if not errors:
            errors.append(ErrorDetail(code="PIPELINE_FAILED", stage="pipeline", message="Pipeline did not succeed", details={}))

    return CommandResult(success=success, data=data, errors=errors)


if __name__ == "__main__":
    main()
