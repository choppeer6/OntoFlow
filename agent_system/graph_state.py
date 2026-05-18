from __future__ import annotations

"""
graph_state.py
--------------
定义 LangGraph 图执行所用的统一 State。

State 是不可变快照（TypedDict），图中每个节点对其做增量更新（返回部分字段的 dict）。
LangGraph 内部按 Annotated reducer 合并各节点的输出。

字段设计原则：
  · 输入字段（dsl_dir, output_dir, layout, thread_id）在 planner_node 初始化后只读
  · 中间输出字段（tasks, gen_ctx, artifacts）随流程推进逐节点填充
  · 最终状态字段（verification, errors）在末尾节点写入
  · success 由最后节点计算
  · worker_outputs 使用追加 reducer，收集并行 worker 的结果

Reducer 策略：
  _replace      — 新值覆盖旧值（适用于单值字段）
  _append_list  — 新值追加到旧列表（适用于并行 worker 结果收集）
  _append_errors — 错误追加（收集所有节点的错误）
"""

from operator import add as _list_add
from pathlib import Path
from typing import Annotated, Any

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


def _append_warnings(old: list[str], new: list[str]) -> list[str]:
    """警告消息 reducer：追加而非替换，收集所有节点的警告。"""
    return old + new


class WorkerOutput(TypedDict, total=False):
    """单个并行 Worker 节点的输出。"""
    task_kind: str
    generated_files: list[str]
    tasks_executed: list[str]
    error: str | None


class GraphState(TypedDict, total=False):
    """OntoAgent LangGraph 统一状态。

    字段对应节点：
      planner_node       → project_model, tasks, gen_ctx
      static_analysis_node → static_warnings
      entity_worker_node → entity_files, entity_tasks_executed
      fan_out_node       → (触发 Send，不写状态)
      type_worker_node   → worker_outputs (追加)
      fan_in_node        → generated_files, tasks_executed (聚合)
      integration_node   → (pass-through 校验)
      verification_node  → verification_exit_code, verification_stdout, success
    """

    # --- 输入（由调用方在 invoke 时传入） ---
    dsl_dir: Annotated[Path, _replace]
    output_dir: Annotated[Path, _replace]
    layout: Annotated[ProjectLayout, _replace]
    verify: Annotated[bool, _replace]
    # Checkpoint 断点续跑用，传入相同 thread_id 即可从上次位置继续
    thread_id: Annotated[str, _replace]

    # --- 阶段一：Planner 输出 ---
    project_model: Annotated[ProjectModel | None, _replace]
    tasks: Annotated[list[PlannerTask], _replace]
    gen_ctx: Annotated[GenerationContext | None, _replace]

    # --- 阶段一·五：静态分析 ---
    static_warnings: Annotated[list[str], _append_warnings]

    # --- 阶段二 Phase-1：Entity Worker（顺序，最先执行）---
    entity_files: Annotated[list[str], _replace]
    entity_tasks_executed: Annotated[list[str], _replace]

    # --- 阶段二 Phase-2：并行 Worker 收集容器 ---
    # 使用 operator.add 作为 reducer，各并行节点的输出追加进来
    worker_outputs: Annotated[list[WorkerOutput], _list_add]

    # --- 阶段二 Fan-in：聚合结果 ---
    project_dir: Annotated[Path | None, _replace]
    generated_files: Annotated[list[str], _replace]
    tasks_executed: Annotated[list[str], _replace]

    # --- 阶段四：Verification 输出 ---
    verification_exit_code: Annotated[int | None, _replace]
    verification_stdout: Annotated[str, _replace]

    # --- 阶段五：Self-Healing ---
    repair_attempts: Annotated[list[int], _list_add]

    # --- 全局状态 ---
    success: Annotated[bool, _replace]
    errors: Annotated[list[str], _append_errors]
