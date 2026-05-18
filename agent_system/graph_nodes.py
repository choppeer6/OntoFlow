from __future__ import annotations

"""
graph_nodes.py
--------------
OntoAgent LLM Agent 编排平台 —— LangGraph 图节点实现。

每个节点是一个纯函数  (state: GraphState) -> dict，
返回值是对 GraphState 的增量更新（只包含本节点写入的字段）。

完整 Agent 流水线（按执行顺序）：
  planner_node          — 加载 DSL → tasks + GenerationContext
  static_analysis_node  — 静态分析（null 安全 / 循环依赖）
  entity_worker_node    — 串行生成 Entity（其他 Worker 依赖它先完成）
  fan_in_node           — 顺序执行并行 Worker 并聚合结果
  integration_node      — 结构校验（pom.xml 完整性检查）
  llm_logic_node        — 调用 LLM 补全 // TODO 业务逻辑
  verification_node     — mvn clean compile 验证
  self_healing_node     — 解析编译错误并调用 LLM 修复（由外部循环触发）

路由函数：
  route_after_analysis     — 有 error 则跳过 worker，直接到 verification
  route_after_fan_in       — fan_in 后直接进 integration
  route_after_integration  — 没错误则进入 llm_logic_node
  route_after_verification — 编译失败时进入 self_healing（图内预留，当前主要由外部循环驱动）
"""

import traceback
from pathlib import Path

from langgraph.types import Send

from agent_system.context import GenerationContext
from agent_system.dsl_loader import load_project_model
from agent_system.graph_state import GraphState, WorkerOutput
from agent_system.integration_service import IntegrationService
from agent_system.models import PlannerTask
from agent_system.planner import build_tasks
from agent_system.project_layout import GeneratedArtifact, ProjectLayout
from agent_system.static_analyzer import run_static_analysis
from agent_system.task_dispatcher import TaskDispatcher, TaskExecutionContext
from agent_system.verification_service import VerificationService


# ---------------------------------------------------------------------------
# 节点 1：Planner
# ---------------------------------------------------------------------------

def planner_node(state: GraphState) -> dict:
    """
    加载 DSL，运行 validate_project + build_tasks，构建 GenerationContext。
    写入：project_model, tasks, gen_ctx, errors
    """
    dsl_dir: Path = state["dsl_dir"]
    layout: ProjectLayout = state["layout"]

    try:
        project_model = load_project_model(dsl_dir)
    except Exception as exc:
        return {
            "project_model": None, "tasks": [], "gen_ctx": None,
            "success": False,
            "errors": [f"[planner] DSL load failed: {exc}"],
        }

    try:
        tasks = build_tasks(project_model)
    except Exception as exc:
        return {
            "project_model": project_model, "tasks": [], "gen_ctx": None,
            "success": False,
            "errors": [f"[planner] Task build failed: {exc}"],
        }

    gen_ctx = GenerationContext.build(
        base_package=layout.base_package,
        m1=project_model.m1, m2=project_model.m2, m3=project_model.m3,
        m4=project_model.m4, m5=project_model.m5, m6=project_model.m6,
        m7=project_model.m7,
    )
    return {"project_model": project_model, "tasks": tasks, "gen_ctx": gen_ctx, "errors": []}


# ---------------------------------------------------------------------------
# 节点 2：Static Analysis
# ---------------------------------------------------------------------------

def static_analysis_node(state: GraphState) -> dict:
    """
    对 DSL 进行静态分析（null 安全 / 循环依赖）。
    警告不阻断流程，只追加到 static_warnings。
    写入：static_warnings, errors
    """
    if state.get("errors"):
        return {"static_warnings": [], "errors": []}

    gen_ctx: GenerationContext | None = state.get("gen_ctx")
    tasks: list[PlannerTask] = state.get("tasks", [])

    if gen_ctx is None:
        return {"static_warnings": [], "errors": []}

    try:
        analysis = run_static_analysis(tasks, gen_ctx)
        warnings = analysis.summary()
        return {"static_warnings": warnings, "errors": []}
    except Exception as exc:
        # 静态分析失败不阻断主流程，只记录为 warning
        return {
            "static_warnings": [f"[static_analysis] Analysis failed (non-blocking): {exc}"],
            "errors": [],
        }


# ---------------------------------------------------------------------------
# 节点 3：Entity Worker（串行，先于并行 worker 执行）
# ---------------------------------------------------------------------------

def entity_worker_node(state: GraphState) -> dict:
    """
    专门处理 Entity 类型任务，必须在其他 Worker 之前完成（其他 Worker 依赖 Entity 文件）。
    写入：entity_files, entity_tasks_executed, project_dir, errors
    """
    if state.get("errors"):
        return {"entity_files": [], "entity_tasks_executed": [], "errors": []}

    project_model = state.get("project_model")
    gen_ctx = state.get("gen_ctx")
    layout: ProjectLayout = state["layout"]
    output_dir: Path = state["output_dir"]

    if project_model is None or gen_ctx is None:
        return {
            "entity_files": [], "entity_tasks_executed": [],
            "errors": ["[entity_worker] Missing project_model or gen_ctx"],
        }

    try:
        svc = IntegrationService()
        project_dir, java_root, resources_root = svc.prepare_dirs(output_dir, layout)
        svc.write_base_files(project_dir, java_root, resources_root, layout)

        entity_tasks = [t for t in state.get("tasks", []) if t.type == "entity"]
        dispatcher = TaskDispatcher(TaskExecutionContext(
            project_model=project_model,
            layout=layout,
            java_root=java_root,
            generation_context=gen_ctx,
        ))

        files: list[str] = []
        executed: list[str] = []
        for task in entity_tasks:
            artifacts: list[GeneratedArtifact] = dispatcher.execute(task)
            for artifact in artifacts:
                full_path = java_root / artifact.relative_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                full_path.write_text(artifact.content, encoding="utf-8")
                files.append(artifact.relative_path)
            executed.append(f"{task.id}:{task.type}:{task.target}")

        return {
            "project_dir": project_dir,
            "entity_files": files,
            "entity_tasks_executed": executed,
            "errors": [],
        }
    except Exception as exc:
        return {
            "entity_files": [], "entity_tasks_executed": [],
            "errors": [f"[entity_worker] Failed: {exc}\n{traceback.format_exc()}"],
        }


# ---------------------------------------------------------------------------
# 节点 4：Fan-out（使用 Send API 分发并行任务）
# ---------------------------------------------------------------------------

# 除 entity 之外的 task 类型（可并行）
_PARALLEL_TASK_TYPES = ("behavior", "rule", "scenario", "actor", "compensation", "quality", "repository", "controller")


def route_fan_out(state: GraphState) -> list[Send]:
    """
    将非 entity 任务按 task_kind 分组，通过 Send API 并行分发到 type_worker_node。
    作为 conditional edge 返回 Send 列表。
    """
    if state.get("errors"):
        # 有错误时，发送一个哨兵 Send 让 fan_in 能正常触发
        return [Send("type_worker_node", {"_sentinel": True, **state})]

    tasks: list[PlannerTask] = state.get("tasks", [])
    by_kind: dict[str, list[PlannerTask]] = {}
    for task in tasks:
        if task.type in _PARALLEL_TASK_TYPES:
            by_kind.setdefault(task.type, []).append(task)

    if not by_kind:
        # 没有并行任务，也发一个空哨兵
        return [Send("type_worker_node", {"_sentinel": True, **state})]

    sends = []
    for kind, kind_tasks in by_kind.items():
        sends.append(Send("type_worker_node", {
            **state,
            "_current_kind": kind,
            "_current_tasks": kind_tasks,
        }))
    return sends


# ---------------------------------------------------------------------------
# 节点 5：Type Worker（并行实例，每种 task_kind 一个）
# ---------------------------------------------------------------------------

def type_worker_node(state: dict) -> dict:
    """
    处理单一 task_kind 的所有任务（可与其他 kind 并行运行）。
    接收来自 fan_out_node 的 Send 分发，返回 WorkerOutput 追加到 worker_outputs。
    """
    # 哨兵处理
    if state.get("_sentinel"):
        return {"worker_outputs": [WorkerOutput(task_kind="_sentinel", generated_files=[], tasks_executed=[], error=None)]}

    kind: str = state.get("_current_kind", "")
    kind_tasks: list[PlannerTask] = state.get("_current_tasks", [])

    project_model = state.get("project_model")
    gen_ctx = state.get("gen_ctx")
    layout: ProjectLayout = state["layout"]
    output_dir: Path = state["output_dir"]

    if not project_model or not gen_ctx:
        return {"worker_outputs": [WorkerOutput(
            task_kind=kind, generated_files=[], tasks_executed=[],
            error=f"[type_worker:{kind}] Missing project_model or gen_ctx",
        )]}

    try:
        svc = IntegrationService()
        project_dir, java_root, _ = svc.prepare_dirs(output_dir, layout)

        dispatcher = TaskDispatcher(TaskExecutionContext(
            project_model=project_model,
            layout=layout,
            java_root=java_root,
            generation_context=gen_ctx,
        ))

        files: list[str] = []
        executed: list[str] = []
        for task in kind_tasks:
            artifacts: list[GeneratedArtifact] = dispatcher.execute(task)
            for artifact in artifacts:
                full_path = java_root / artifact.relative_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                full_path.write_text(artifact.content, encoding="utf-8")
                files.append(artifact.relative_path)
            executed.append(f"{task.id}:{task.type}:{task.target}")

        return {"worker_outputs": [WorkerOutput(
            task_kind=kind, generated_files=files, tasks_executed=executed, error=None,
        )]}
    except Exception as exc:
        return {"worker_outputs": [WorkerOutput(
            task_kind=kind, generated_files=[], tasks_executed=[],
            error=f"[type_worker:{kind}] {exc}\n{traceback.format_exc()}",
        )]}


# ---------------------------------------------------------------------------
# 节点 6：Fan-in（聚合并行 Worker 结果）
# ---------------------------------------------------------------------------

def fan_in_node(state: GraphState) -> dict:
    """
    顺序执行所有业务 Worker 任务（取代并行的 Send），并将结果汇总。
    """
    tasks: list[PlannerTask] = state.get("tasks", [])
    project_model = state.get("project_model")
    gen_ctx = state.get("gen_ctx")
    layout: ProjectLayout = state["layout"]
    output_dir: Path = state["output_dir"]
    project_dir = state.get("project_dir")
    
    all_files = list(state.get("entity_files", []))
    all_executed = list(state.get("entity_tasks_executed", []))
    new_errors = []
    
    try:
        from agent_system.integration_service import IntegrationService
        from agent_system.task_dispatcher import TaskDispatcher, TaskExecutionContext
        
        svc = IntegrationService()
        _, java_root, _ = svc.prepare_dirs(output_dir, layout)

        dispatcher = TaskDispatcher(TaskExecutionContext(
            project_model=project_model,
            layout=layout,
            java_root=java_root,
            generation_context=gen_ctx,
        ))
        
        # 顺序执行除 entity 之外的所有类型任务
        for kind in ["behavior", "rule", "scenario", "actor", "compensation", "quality"]:
            kind_tasks = [t for t in tasks if t.type == kind]
            for task in kind_tasks:
                try:
                    artifacts: list[GeneratedArtifact] = dispatcher.execute(task)
                    for artifact in artifacts:
                        full_path = java_root / artifact.relative_path
                        full_path.parent.mkdir(parents=True, exist_ok=True)
                        full_path.write_text(artifact.content, encoding="utf-8")
                        all_files.append(artifact.relative_path)
                    all_executed.append(f"{task.id}:{task.type}:{task.target}")
                except Exception as e:
                    new_errors.append(f"[worker:{kind}] {task.id} failed: {e}")
                    
        # 补充基础文件
        base_files = [
            "pom.xml",
            f"{layout.package_path}/DemoApplication.java",
            "resources/application.yml",
        ]
        
        return {
            "generated_files": base_files + all_files,
            "tasks_executed": all_executed,
            "errors": new_errors
        }
    except Exception as e:
        return {"errors": [f"[multi_worker] Global failure: {e}"]}


# ---------------------------------------------------------------------------
# 节点 7：Integration（轻量 pass-through，预留扩展）
# ---------------------------------------------------------------------------

def integration_node(state: GraphState) -> dict:
    """
    验证工程结构完整（pom.xml 存在），未来可扩展为跨文件 import 一致性校验。
    写入：errors
    """
    if state.get("errors"):
        return {"errors": []}

    project_dir = state.get("project_dir")
    if project_dir is None:
        return {"success": False, "errors": ["[integration] No project_dir produced"]}

    pom = Path(project_dir) / "pom.xml"
    if not pom.exists():
        return {"success": False, "errors": [f"[integration] pom.xml not found in {project_dir}"]}

    return {"errors": []}


# ---------------------------------------------------------------------------
# 节点 8：Verification
# ---------------------------------------------------------------------------

def verification_node(state: GraphState) -> dict:
    """
    若 verify=True，运行 mvn clean compile 并写入结果。
    写入：verification_exit_code, verification_stdout, success, errors
    """
    if state.get("errors"):
        return {
            "success": False, "verification_exit_code": -1,
            "verification_stdout": "", "errors": [],
        }

    if not state.get("verify", False):
        return {
            "success": True, "verification_exit_code": None,
            "verification_stdout": "", "errors": [],
        }

    project_dir = state.get("project_dir")
    if project_dir is None:
        return {
            "success": False, "verification_exit_code": -1,
            "verification_stdout": "",
            "errors": ["[verification] No project_dir available"],
        }

    try:
        vr = VerificationService().verify_compile(Path(project_dir))
        if vr.success:
            return {
                "success": True, "verification_exit_code": vr.exit_code,
                "verification_stdout": vr.stdout, "errors": [],
            }
        return {
            "success": False, "verification_exit_code": vr.exit_code,
            "verification_stdout": vr.stdout,
            "errors": [f"[verification] Maven compile failed (exit={vr.exit_code})"],
        }
    except Exception as exc:
        return {
            "success": False, "verification_exit_code": -1,
            "verification_stdout": "",
            "errors": [f"[verification] Exception: {exc}"],
        }


# ---------------------------------------------------------------------------
# 节点 9：LLM Logic
# ---------------------------------------------------------------------------

def llm_logic_node(state: GraphState) -> dict:
    """
    读取已生成的 Java 文件，根据 `// TODO: ` 调用大模型补全真实业务逻辑。
    写入：无状态变更（直接修改磁盘文件），可扩展以记录修改了哪些文件。
    """
    if state.get("errors"):
        return {}
    
    from agent_system.workers.llm_logic_worker import apply_llm_logic
    return apply_llm_logic(state)


# ---------------------------------------------------------------------------
# 节点 10：Self-Healing
# ---------------------------------------------------------------------------

def self_healing_node(state: GraphState) -> dict:
    """
    自愈节点：当编译失败时触发，分析报错并修复代码。
    """
    from agent_system.workers.self_healing_worker import apply_self_healing
    return apply_self_healing(state)


# ---------------------------------------------------------------------------
# 路由函数
# ---------------------------------------------------------------------------

def route_after_analysis(state: GraphState) -> str:
    """静态分析后：有 error 则跳过所有 worker，直接到 verification 上报错误。"""
    if state.get("errors"):
        return "verification"
    return "entity_worker"


def route_after_fan_in(state: GraphState) -> str:
    """fan_in 后：有错误则跳过 integration。"""
    if state.get("errors"):
        return "verification"
    return "integration"


def route_after_integration(state: GraphState) -> str:
    """integration 后：没错误则进入 llm_logic_node 进行大模型补全。"""
    if state.get("errors"):
        return "verification"
    return "llm_logic_node"


def route_after_verification(state: GraphState) -> str:
    """
    验证后的核心路由：
    1. 如果没有开启 verify，结束。
    2. 如果编译成功，结束。
    3. 如果编译失败，进入 self_healing_node 尝试修复。
    """
    if not state.get("verify", False):
        return "__end__"
    
    if state.get("success", False):
        return "__end__"
    
    # 编译失败且尝试次数未达上限，进入自愈
    attempts_list = state.get("repair_attempts", [])
    repair_count = len(attempts_list)
    print(f"DEBUG: Entering route_after_verification, success={state.get('success')}, attempts={repair_count}")
    if repair_count < 3:
        print(f"🛠️ 编译失败，启动第 {repair_count + 1} 次自愈修复...")
        return "self_healing_node"
    
    print("🚫 已达到最大修复次数，停止。")
    return "__end__"
