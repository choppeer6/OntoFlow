from __future__ import annotations

import traceback
from pathlib import Path

from agent_system.agents.analyst import analyst_node as _analyst_impl
from agent_system.agents.architect import architect_node as _architect_impl
from agent_system.agents.coder import coder_node as _coder_impl
from agent_system.agents.qa import qa_node as _qa_impl
from agent_system.context import GenerationContext
from agent_system.dsl_loader import load_project
from agent_system.graph_state import GraphState


# ---------------------------------------------------------------------------
# Node 1: Loader
# ---------------------------------------------------------------------------

def loader_node(state: GraphState) -> dict:
    """Load DSL from disk and build GenerationContext."""
    dsl_dir: Path = state["dsl_dir"]
    try:
        models = load_project(dsl_dir)
        gen_ctx = GenerationContext.build(models)
        return {"gen_ctx": gen_ctx, "errors": []}
    except Exception as exc:
        return {
            "gen_ctx": None,
            "success": False,
            "errors": [f"[loader] DSL load failed: {exc}\n{traceback.format_exc()}"],
        }


# ---------------------------------------------------------------------------
# Node 2: Analyst
# ---------------------------------------------------------------------------

def analyst_node(state: GraphState) -> dict:
    """Analyst agent: analyze DSL, produce DomainAnalysis."""
    return _analyst_impl(state)


# ---------------------------------------------------------------------------
# Node 3: Architect
# ---------------------------------------------------------------------------

def architect_node(state: GraphState) -> dict:
    """Architect agent: design project architecture from analysis."""
    return _architect_impl(state)


# ---------------------------------------------------------------------------
# Node 4: Coder
# ---------------------------------------------------------------------------

def coder_node(state: GraphState) -> dict:
    """Coder agent: generate Java project files from blueprint."""
    return _coder_impl(state)


# ---------------------------------------------------------------------------
# Node 5: QA
# ---------------------------------------------------------------------------

def qa_node(state: GraphState) -> dict:
    """QA agent: compile + validate, produce QaReport."""
    return _qa_impl(state)


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------

MAX_QA_RETRIES = 3


def route_after_loader(state: GraphState) -> str:
    """After loading: if errors, end; otherwise proceed to analyst."""
    if state.get("errors"):
        return "__end__"
    return "analyst"


def route_after_analyst(state: GraphState) -> str:
    """After analyst: if no analysis produced, end; otherwise architect."""
    if state.get("domain_analysis") is None or state.get("errors"):
        return "__end__"
    return "architect"


def route_after_architect(state: GraphState) -> str:
    """After architect: if no blueprint produced, end; otherwise coder."""
    if state.get("architecture_blueprint") is None or state.get("errors"):
        return "__end__"
    return "coder"


def route_after_coder(state: GraphState) -> str:
    """After coder: proceed to QA always."""
    return "qa"


def route_after_qa(state: GraphState) -> str:
    """After QA: PASS -> end, NEEDS_FIX and retries left -> coder, FAIL -> end."""
    qa_report = state.get("qa_report")
    if qa_report is None:
        return "__end__"

    verdict = qa_report.get("verdict", "FAIL")
    qa_attempts = state.get("qa_attempts", 0)

    if verdict == "PASS":
        return "__end__"

    if verdict == "NEEDS_FIX" and qa_attempts < MAX_QA_RETRIES:
        return "coder"

    return "__end__"
