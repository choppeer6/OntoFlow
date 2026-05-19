from __future__ import annotations

import uuid
from pathlib import Path

from langgraph.graph import END, START, StateGraph

from agent_system.graph_nodes import (
    MAX_QA_RETRIES,
    analyst_node,
    architect_node,
    coder_node,
    loader_node,
    qa_node,
    route_after_analyst,
    route_after_architect,
    route_after_coder,
    route_after_loader,
    route_after_qa,
)
from agent_system.graph_state import GraphState


def build_pipeline() -> StateGraph:
    """Build the 4-stage Agent pipeline graph.

    Flow:
      START -> loader -> analyst -> architect -> coder -> qa -> END
                                                    ^        |
                                                    |   (NEEDS_FIX)
                                                    +--------+
    """
    builder = StateGraph(GraphState)

    builder.add_node("loader", loader_node)
    builder.add_node("analyst", analyst_node)
    builder.add_node("architect", architect_node)
    builder.add_node("coder", coder_node)
    builder.add_node("qa", qa_node)

    builder.add_edge(START, "loader")

    builder.add_conditional_edges("loader", route_after_loader, {
        "analyst": "analyst",
        "__end__": END,
    })
    builder.add_conditional_edges("analyst", route_after_analyst, {
        "architect": "architect",
        "__end__": END,
    })
    builder.add_conditional_edges("architect", route_after_architect, {
        "coder": "coder",
        "__end__": END,
    })
    builder.add_conditional_edges("coder", route_after_coder, {
        "qa": "qa",
    })
    builder.add_conditional_edges("qa", route_after_qa, {
        "coder": "coder",
        "__end__": END,
    })

    return builder


def run_pipeline(
    dsl_dir: Path,
    output_dir: Path,
    base_package: str = "com.example.demo",
    app_name: str = "demo-app",
    verify: bool = False,
) -> GraphState:
    """Run the full 4-stage Agent pipeline."""
    graph = build_pipeline().compile()

    initial: GraphState = {
        "dsl_dir": dsl_dir,
        "output_dir": output_dir,
        "base_package": base_package,
        "app_name": app_name,
        "verify": verify,
        "gen_ctx": None,
        "domain_analysis": None,
        "architecture_blueprint": None,
        "generated_project": None,
        "qa_report": None,
        "qa_attempts": 0,
        "success": False,
        "errors": [],
    }

    final = graph.invoke(initial)
    return final
