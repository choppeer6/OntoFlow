from __future__ import annotations

"""
graph_runner.py
---------------
OntoAgent LLM Agent 编排平台 —— LangGraph 流水线构建与执行入口。

职责：
  1. 构建 LangGraph 状态图（Planner → Workers → Integration → LLM Logic → Verification）
  2. 运行图执行流水线
  3. 管理外部 Self-Healing 循环：编译失败时触发 LLM 修复，最多重试 3 次

架构说明：
  Self-Healing 循环由外部 Python for 循环驱动（而非图内条件路由），
  以便精确控制重试计数和状态回滚。
"""

import uuid
from pathlib import Path
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from agent_system.graph_nodes import (
    entity_worker_node,
    fan_in_node,
    integration_node,
    planner_node,
    route_after_analysis,
    route_after_fan_in,
    route_after_integration,
    static_analysis_node,
    verification_node,
    llm_logic_node,
)
from agent_system.workers.self_healing_worker import apply_self_healing
from agent_system.graph_state import GraphState
from agent_system.project_layout import ProjectLayout

def build_graph() -> StateGraph:
    """构建一条直线型的生成流水线，不包含自愈循环。"""
    builder = StateGraph(GraphState)

    builder.add_node("planner", planner_node)
    builder.add_node("static_analysis", static_analysis_node)
    builder.add_node("entity_worker", entity_worker_node)
    builder.add_node("multi_worker", fan_in_node)
    builder.add_node("integration", integration_node)
    builder.add_node("llm_logic_node", llm_logic_node)
    builder.add_node("verification", verification_node)

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "static_analysis")

    builder.add_conditional_edges(
        "static_analysis",
        route_after_analysis,
        {"entity_worker": "entity_worker", "verification": "verification"}
    )
    builder.add_edge("entity_worker", "multi_worker")
    builder.add_conditional_edges(
        "multi_worker",
        route_after_fan_in,
        {"integration": "integration", "verification": "verification"}
    )
    builder.add_conditional_edges(
        "integration",
        route_after_integration,
        {"llm_logic_node": "llm_logic_node", "verification": "verification"}
    )
    builder.add_edge("llm_logic_node", "verification")
    builder.add_edge("verification", END)

    return builder

def run_graph(
    dsl_dir: Path,
    output_dir: Path,
    layout: ProjectLayout | None = None,
    verify: bool = False,
    thread_id: str | None = None,
    checkpointer=None,
) -> GraphState:
    if layout is None:
        layout = ProjectLayout()

    effective_thread_id = thread_id or f"onto-{uuid.uuid4().hex[:8]}"
    
    app = build_graph().compile()

    state: GraphState = {
        "dsl_dir": dsl_dir,
        "output_dir": output_dir,
        "layout": layout,
        "verify": verify,
        "thread_id": effective_thread_id,
        "project_model": None,
        "tasks": [],
        "gen_ctx": None,
        "static_warnings": [],
        "entity_files": [],
        "entity_tasks_executed": [],
        "worker_outputs": [],
        "project_dir": None,
        "generated_files": [],
        "tasks_executed": [],
        "verification_exit_code": None,
        "verification_stdout": "",
        "repair_attempts": [],
        "success": False,
        "errors": [],
    }

    # --- 外部驱动循环：真正受控的自愈 ---
    max_retries = 3
    for i in range(max_retries + 1):
        if i > 0:
            print(f"\n🛠️ 启动外部自愈循环 第 {i} 次修复...")
            # 手动调用自愈逻辑
            repair_result = apply_self_healing(state)
            if not repair_result.get("success", False):
                print("⚠️ 自愈 Agent 未能产生有效修复，停止重试。")
                break
            # 更新状态中的计数器（仅用于展示）
            state["repair_attempts"].append(1)

        # 运行图（或重运行验证）
        print(f"🚀 运行生成与验证流水线 (尝试 {i+1}/{max_retries+1})...")
        state = app.invoke(state)

        if state.get("success", False) or not verify:
            break
        
        print(f"❌ 编译失败，准备进入自愈逻辑。")

    return state
