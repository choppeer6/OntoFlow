from __future__ import annotations

import os
from pathlib import Path

from agent_system.agents.base import (
    GeneratedProject,
    QaIssue,
    QaReport,
    call_structured_llm,
    llm_available,
)
from agent_system.context import GenerationContext
from agent_system.validator import validate


QA_SYSTEM_PROMPT = """You are a QA engineer for a code generation system.
Your task is to analyze compilation errors and validation issues, and produce structured feedback.

Given the issues found, determine:
1. Whether the project PASSES or NEEDS_FIX
2. What specific files need to be fixed
3. Concrete suggestions for the fix

Output a QaReport with clear, actionable feedback."""


def _run_maven_compile(project_dir: Path) -> tuple[int, str]:
    """Run mvn clean compile and return (exit_code, stdout)."""
    import subprocess
    try:
        result = subprocess.run(
            ["mvn", "clean", "compile"],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.returncode, result.stdout + "\n" + result.stderr
    except FileNotFoundError:
        return -1, "Maven not found on PATH"
    except subprocess.TimeoutExpired:
        return -1, "Maven compile timed out after 120s"
    except Exception as e:
        return -1, f"Maven compile error: {e}"


def qa_node(state: dict) -> dict:
    """QA agent: compile + validate generated project, return QaReport."""
    project_data = state.get("generated_project")
    gen_ctx: GenerationContext | None = state.get("gen_ctx")
    output_dir = Path(state["output_dir"])
    verify = state.get("verify", False)
    qa_attempts: int = state.get("qa_attempts", 0)

    if project_data is None:
        return {
            "qa_report": QaReport(verdict="FAIL", fix_attempts=qa_attempts).model_dump(),
            "errors": ["[qa] No GeneratedProject to validate"],
        }

    # 1. Run DSL validation
    val_errors: list[QaIssue] = []
    val_warnings: list[QaIssue] = []
    if gen_ctx is not None:
        validation = validate(gen_ctx)
        for issue in validation.issues:
            qi = QaIssue(
                severity=issue.severity,
                message=f"[{issue.category}] {issue.location}: {issue.message}",
            )
            if issue.severity == "error":
                val_errors.append(qi)
            else:
                val_warnings.append(qi)

    # 2. Run Maven compile (if verify mode)
    compile_success = True
    compile_output = ""
    if verify:
        exit_code, compile_output = _run_maven_compile(output_dir)
        compile_success = exit_code == 0

    # 3. Determine verdict
    has_errors = bool(val_errors) or not compile_success

    if not has_errors:
        report = QaReport(
            compilation_success=compile_success,
            validation_errors=val_errors,
            validation_warnings=val_warnings,
            fix_attempts=qa_attempts,
            verdict="PASS",
        )
        return {
            "qa_report": report.model_dump(),
            "qa_attempts": qa_attempts + 1,
            "success": True,
            "errors": [],
        }

    # 4. Has errors -- try LLM to produce structured feedback, or build basic report
    if llm_available() and compile_output:
        human = f"""Compilation {'failed' if not compile_success else 'succeeded'}.
Exit code: {'non-zero' if not compile_success else 'zero'}.
Compilation output:
{compile_output[:3000]}

Validation errors: {len(val_errors)}
Validation warnings: {len(val_warnings)}

Determine verdict and provide fix suggestions."""
        result = call_structured_llm(QA_SYSTEM_PROMPT, human, QaReport)
        if result is not None:
            result.fix_attempts = qa_attempts
            return {
                "qa_report": result.model_dump(),
                "qa_attempts": qa_attempts + 1,
                "success": False,
                "errors": [f"[qa] Project has {len(val_errors)} validation error(s)" if val_errors else "[qa] Compilation failed"],
            }

    # Fallback: basic report
    issues = val_errors + ([] if compile_success else [QaIssue(severity="error", message="Compilation failed")])
    max_retries = 3
    needs_fix = qa_attempts < max_retries
    report = QaReport(
        compilation_success=compile_success,
        validation_errors=val_errors,
        validation_warnings=val_warnings,
        fix_attempts=qa_attempts,
        verdict="NEEDS_FIX" if needs_fix else "FAIL",
    )
    return {
        "qa_report": report.model_dump(),
        "qa_attempts": qa_attempts + 1,
        "success": compile_success and not val_errors,
        "errors": [] if needs_fix else [f"[qa] Max retries ({max_retries}) reached, giving up"],
    }
