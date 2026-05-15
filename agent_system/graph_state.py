from __future__ import annotations

"""
graph_state.py
--------------
定义 LangGraph 图执行所用的统一 State。

State 是不可变快照（TypedDict），图中每个节点对其做增量更新（返回部分字段的 dict）。
LangGraph 内部按 Annotated reducer 合并各节点的输出。

字段设计原则：
  · 输入字段（dsl_dir, output_dir, layout）在 planner_node 初始化后只读
  · 中间输出字段（tasks, gen_ctx, artifacts）随流程推进逐节点填充
  · 最终状态字段（verification, errors）在末尾节点写入
  · success 由 END 前的路由或最后节点计算
"""

from pathlib import Path
from typing import Annotated, Any

from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from agent_system.context import GenerationContext
from agent_system.models import PlannerTask, ProjectModel
from agent_system.project_layout import ProjectLayout


def _replace(old: Any, new: Any) -> Any:
    """默认 reducer：新值完全替换旧值（适用于非列表字段）。"""
    return new if new is not None else old


def _append_errors(old: list[str], new: list[str]) -> list[str]:
    """错误消息 reducer：追加而非替换，收集所有节点的错误。"""
    return old + new


class GraphState(TypedDict, total=False):
    """OntoAgent LangGraph 统一状态。

    设计对应关系：
      planner_node   → 填充 project_model, tasks, gen_ctx
      worker_node    → 填充 generated_files, project_dir
      integration_node → 确认/更新 project_dir（当前为轻量 pass-through）
      verification_node → 填充 verification_exit_code, verification_stdout, success
    """

    # --- 输入（由调用方在 invoke 时传入） ---
    dsl_dir: Annotated[Path, _replace]
    output_dir: Annotated[Path, _replace]
    layout: Annotated[ProjectLayout, _replace]
    verify: Annotated[bool, _replace]

    # --- 阶段一：Planner 输出 ---
    project_model: Annotated[ProjectModel | None, _replace]
    tasks: Annotated[list[PlannerTask], _replace]
    gen_ctx: Annotated[GenerationContext | None, _replace]

    # --- 阶段二：Worker 输出 ---
    project_dir: Annotated[Path | None, _replace]
    generated_files: Annotated[list[str], _replace]
    tasks_executed: Annotated[list[str], _replace]

    # --- 阶段四：Verification 输出 ---
    verification_exit_code: Annotated[int | None, _replace]
    verification_stdout: Annotated[str, _replace]

    # --- 全局状态 ---
    success: Annotated[bool, _replace]
    errors: Annotated[list[str], _append_errors]
