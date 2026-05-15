from __future__ import annotations

"""
graph_nodes.py
--------------
OntoAgent LangGraph 图节点实现。

每个节点是一个纯函数  (state: GraphState) -> dict，
返回值是对 GraphState 的增量更新（只包含本节点写入的字段）。

节点列表：
  planner_node      — 加载 DSL → 构建 tasks + GenerationContext
  worker_node       — 执行所有任务 → 生成文件
  integration_node  — 确认工程结构（当前为 pass-through，预留扩展）
  verification_node — mvn clean compile 验证

路由函数：
  route_after_worker    — worker 失败则跳过 integration_node，直接到 verification
  route_after_verify    — verification 结果决定最终 success 标记
"""

import traceback
from pathlib import Path

from agent_system.context import GenerationContext
from agent_system.dsl_loader import load_project_model
from agent_system.graph_state import GraphState
from agent_system.integration_service import IntegrationService
from agent_system.planner import build_tasks
from agent_system.project_layout import ProjectLayout
from agent_system.verification_service import VerificationService


# ---------------------------------------------------------------------------
# 节点 1：Planner
# ---------------------------------------------------------------------------

def planner_node(state: GraphState) -> dict:
    """
    加载 DSL 文件，运行 validate_project + build_tasks，构建 GenerationContext。

    写入：project_model, tasks, gen_ctx, errors
    """
    dsl_dir: Path = state["dsl_dir"]
    layout: ProjectLayout = state["layout"]

    try:
        project_model = load_project_model(dsl_dir)
    except Exception as exc:
        return {
            "project_model": None,
            "tasks": [],
            "gen_ctx": None,
            "success": False,
            "errors": [f"[planner] DSL load failed: {exc}"],
        }

    try:
        tasks = build_tasks(project_model)
    except Exception as exc:
        return {
            "project_model": project_model,
            "tasks": [],
            "gen_ctx": None,
            "success": False,
            "errors": [f"[planner] Task build failed: {exc}"],
        }

    gen_ctx = GenerationContext.build(
        base_package=layout.base_package,
        m1=project_model.m1,
        m2=project_model.m2,
        m3=project_model.m3,
        m4=project_model.m4,
        m5=project_model.m5,
        m6=project_model.m6,
        m7=project_model.m7,
    )

    return {
        "project_model": project_model,
        "tasks": tasks,
        "gen_ctx": gen_ctx,
        "errors": [],
    }


# ---------------------------------------------------------------------------
# 节点 2：Worker（批量执行）
# ---------------------------------------------------------------------------

def worker_node(state: GraphState) -> dict:
    """
    使用 IntegrationService 执行所有生成任务，写入文件系统。

    写入：project_dir, generated_files, tasks_executed, errors
    """
    if state.get("errors"):
        # 上游已有错误，跳过
        return {"success": False, "errors": []}

    project_model = state.get("project_model")
    gen_ctx = state.get("gen_ctx")
    layout: ProjectLayout = state["layout"]
    output_dir: Path = state["output_dir"]

    if project_model is None or gen_ctx is None:
        return {
            "success": False,
            "errors": ["[worker] Missing project_model or gen_ctx from planner"],
        }

    try:
        svc = IntegrationService()
        result = svc.integrate(project_model, output_dir, layout, gen_ctx=gen_ctx)
        return {
            "project_dir": result.project_dir,
            "generated_files": result.generated_files,
            "tasks_executed": result.tasks_executed,
            "errors": [],
        }
    except Exception as exc:
        return {
            "project_dir": None,
            "generated_files": [],
            "tasks_executed": [],
            "success": False,
            "errors": [f"[worker] Generation failed: {exc}\n{traceback.format_exc()}"],
        }


# ---------------------------------------------------------------------------
# 节点 3：Integration（轻量 pass-through，预留扩展）
# ---------------------------------------------------------------------------

def integration_node(state: GraphState) -> dict:
    """
    确认生成工程结构完整，未来可扩展为：
      · 跨文件 import 一致性校验
      · 多模块 pom.xml 聚合
      · 自定义代码注入

    当前为 pass-through，仅记录日志字段。
    写入：errors（空列表，表示通过）
    """
    project_dir = state.get("project_dir")
    generated_files = state.get("generated_files", [])

    if state.get("errors"):
        return {"errors": []}  # 上游出错，不再累计

    if project_dir is None:
        return {
            "success": False,
            "errors": ["[integration] No project_dir produced by worker_node"],
        }

    # 简单检查：pom.xml 必须存在
    pom = Path(project_dir) / "pom.xml"
    if not pom.exists():
        return {
            "success": False,
            "errors": [f"[integration] pom.xml not found in {project_dir}"],
        }

    return {"errors": []}


# ---------------------------------------------------------------------------
# 节点 4：Verification
# ---------------------------------------------------------------------------

def verification_node(state: GraphState) -> dict:
    """
    若 verify=True，运行 mvn clean compile，将结果写入 State。

    写入：verification_exit_code, verification_stdout, success, errors
    """
    if state.get("errors"):
        return {
            "success": False,
            "verification_exit_code": -1,
            "verification_stdout": "",
            "errors": [],
        }

    if not state.get("verify", False):
        # 不要求验证，直接 success
        return {
            "success": True,
            "verification_exit_code": None,
            "verification_stdout": "",
            "errors": [],
        }

    project_dir = state.get("project_dir")
    if project_dir is None:
        return {
            "success": False,
            "verification_exit_code": -1,
            "verification_stdout": "",
            "errors": ["[verification] No project_dir available"],
        }

    try:
        vr = VerificationService().verify_compile(Path(project_dir))
        if vr.success:
            return {
                "success": True,
                "verification_exit_code": vr.exit_code,
                "verification_stdout": vr.stdout,
                "errors": [],
            }
        else:
            return {
                "success": False,
                "verification_exit_code": vr.exit_code,
                "verification_stdout": vr.stdout,
                "errors": [f"[verification] Maven compile failed (exit={vr.exit_code})"],
            }
    except Exception as exc:
        return {
            "success": False,
            "verification_exit_code": -1,
            "verification_stdout": "",
            "errors": [f"[verification] Exception: {exc}"],
        }


# ---------------------------------------------------------------------------
# 路由函数（用于条件边）
# ---------------------------------------------------------------------------

def route_after_worker(state: GraphState) -> str:
    """worker_node 后：有错误则跳过 integration，直接到 verification（快速失败）。"""
    if state.get("errors"):
        return "verification"
    return "integration"
