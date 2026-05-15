from __future__ import annotations

"""
graph_runner.py
---------------
构建并运行 OntoAgent LangGraph 执行图。

图结构：
    START
      │
      ▼
  planner_node
      │
      ▼
  worker_node ──(有错误)──► verification_node
      │                          │
      ▼ (无错误)                 │
  integration_node               │
      │                          │
      ▼                          │
  verification_node ◄────────────┘
      │
      ▼
     END

用法：
    from agent_system.graph_runner import run_graph
    from pathlib import Path
    from agent_system.project_layout import ProjectLayout

    result = run_graph(
        dsl_dir=Path("dsl"),
        output_dir=Path("generated/demo-app"),
        layout=ProjectLayout(base_package="com.example.demo", app_name="demo-app"),
        verify=True,
    )
    print(result["success"])
"""

from pathlib import Path

from langgraph.graph import END, START, StateGraph

from agent_system.graph_nodes import (
    integration_node,
    planner_node,
    route_after_worker,
    verification_node,
    worker_node,
)
from agent_system.graph_state import GraphState
from agent_system.project_layout import ProjectLayout


def build_graph() -> StateGraph:
    """构建 OntoAgent 生成流水线图（不编译，便于单元测试）。"""
    builder = StateGraph(GraphState)

    # 注册节点
    builder.add_node("planner", planner_node)
    builder.add_node("worker", worker_node)
    builder.add_node("integration", integration_node)
    builder.add_node("verification", verification_node)

    # 固定边
    builder.add_edge(START, "planner")
    builder.add_edge("planner", "worker")

    # 条件边：worker 有错误则跳过 integration，直接到 verification
    builder.add_conditional_edges(
        "worker",
        route_after_worker,
        {
            "integration": "integration",
            "verification": "verification",
        },
    )
    builder.add_edge("integration", "verification")
    builder.add_edge("verification", END)

    return builder


def build_compiled_graph():
    """构建并编译 OntoAgent 图，返回可直接 invoke 的 CompiledGraph。"""
    return build_graph().compile()


def run_graph(
    dsl_dir: Path,
    output_dir: Path,
    layout: ProjectLayout | None = None,
    verify: bool = False,
) -> GraphState:
    """
    运行完整 OntoAgent 生成图，返回最终 GraphState。

    Parameters
    ----------
    dsl_dir    : DSL 文件目录
    output_dir : 生成项目输出目录
    layout     : 项目布局配置，默认 com.example.demo / demo-app
    verify     : 是否运行 Maven compile 验证
    """
    if layout is None:
        layout = ProjectLayout()

    app = build_compiled_graph()

    initial_state: GraphState = {
        "dsl_dir": dsl_dir,
        "output_dir": output_dir,
        "layout": layout,
        "verify": verify,
        "project_model": None,
        "tasks": [],
        "gen_ctx": None,
        "project_dir": None,
        "generated_files": [],
        "tasks_executed": [],
        "verification_exit_code": None,
        "verification_stdout": "",
        "success": False,
        "errors": [],
    }

    final_state: GraphState = app.invoke(initial_state)
    return final_state
