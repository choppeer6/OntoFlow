from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from typing_extensions import TypedDict

from agent_system.context import GenerationContext


def _replace(old: Any, new: Any) -> Any:
    return new if new is not None else old


def _append_errors(old: list[str], new: list[str]) -> list[str]:
    return old + new


class GraphState(TypedDict, total=False):
    # --- 输入 ---
    dsl_dir: Annotated[Path, _replace]
    output_dir: Annotated[Path, _replace]
    base_package: Annotated[str, _replace]
    app_name: Annotated[str, _replace]
    verify: Annotated[bool, _replace]

    # --- Context（DSL 加载后构建）---
    gen_ctx: Annotated[GenerationContext | None, _replace]

    # --- Agent 1: Analyst 输出 ---
    domain_analysis: Annotated[dict | None, _replace]

    # --- Agent 2: Architect 输出 ---
    architecture_blueprint: Annotated[dict | None, _replace]

    # --- Agent 3: Coder 输出 ---
    generated_project: Annotated[dict | None, _replace]

    # --- Agent 4: QA 输出 ---
    qa_report: Annotated[dict | None, _replace]
    qa_attempts: Annotated[int, _replace]

    # --- 最终状态 ---
    success: Annotated[bool, _replace]
    errors: Annotated[list[str], _append_errors]
