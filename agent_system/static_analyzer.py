from __future__ import annotations

"""
static_analyzer.py
------------------
对生成任务进行静态分析，在写入文件之前检测潜在问题。

检查项：
  1. null 安全 (null_safety)
     · 若 M2 behavior 的 postcondition 里设值了某个字段 F，
       但 precondition 里没有对 F 做 "!= null" 守护，则产生 WARNING。
     · 适用于引用类型字段（String、BigDecimal、自定义类等）。

  2. 循环依赖 (circular_dep)
     · 通过 M4 scenario steps 构建 "scenario → entity target → scenario" 调用图，
       若发现有向环则产生 WARNING。
     · 当前为近似检测（场景共享 entity target 即视为潜在依赖），
       后续可升级为精确 service call 图。
"""

from dataclasses import dataclass, field as dc_field

from agent_system.context import GenerationContext
from agent_system.models import PlannerTask


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class StaticIssue:
    severity: str   # "warning" | "error"
    category: str   # "null_safety" | "circular_dep"
    location: str   # 人类可读的定位，如 "PayOrder.postcondition[payerName]"
    message: str


@dataclass
class StaticAnalysisResult:
    issues: list[StaticIssue] = dc_field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(i.severity == "error" for i in self.issues)

    @property
    def has_warnings(self) -> bool:
        return any(i.severity == "warning" for i in self.issues)

    def summary(self) -> list[str]:
        return [
            f"[{i.severity.upper()}][{i.category}] {i.location}: {i.message}"
            for i in self.issues
        ]


# ---------------------------------------------------------------------------
# 公共入口
# ---------------------------------------------------------------------------

def run_static_analysis(
    tasks: list[PlannerTask],
    gen_ctx: GenerationContext,
) -> StaticAnalysisResult:
    """运行全部静态分析检查，返回聚合结果。"""
    result = StaticAnalysisResult()
    _check_null_safety(gen_ctx, result)
    _check_circular_deps(gen_ctx, result)
    return result


# ---------------------------------------------------------------------------
# 检查 1：null 安全
# ---------------------------------------------------------------------------

# 不需要 null 检查的 Java 基本类型
_PRIMITIVE_TYPES = frozenset({
    "boolean", "int", "long", "double", "float", "short", "byte", "char",
    "Boolean", "Integer", "Long", "Double", "Float", "Short", "Byte",
})

# 通常由框架或持久层保证非 null 的字段名关键词，跳过警告
_SAFE_FIELD_KEYWORDS = frozenset({"status", "id", "type", "state"})


def _check_null_safety(gen_ctx: GenerationContext, result: StaticAnalysisResult) -> None:
    """
    检测 M2 behavior：postcondition 设值的字段，在 precondition 里没有 != null 守护。
    """
    m2 = gen_ctx.m2
    m1 = gen_ctx.m1

    for behavior_name, behavior in m2.behaviors.items():
        # 收集 precondition 里做了 != null 检查的字段名
        null_guarded: set[str] = set()
        for cond in behavior.preconditions:
            cond = cond.strip()
            if "!= null" in cond:
                field_part = cond.split("!=")[0].strip()
                null_guarded.add(field_part)

        # 检查每个 postcondition 里设值的字段
        for post in behavior.postconditions:
            post = post.strip()

            # 匹配 "field == value" 或 "field = value"
            lhs = None
            if "==" in post:
                lhs = post.split("==")[0].strip()
            elif "=" in post and "!=" not in post:
                lhs = post.split("=")[0].strip()

            if not lhs:
                continue

            # 跳过安全关键词字段
            if any(kw in lhs.lower() for kw in _SAFE_FIELD_KEYWORDS):
                continue

            # 获取字段类型
            target_entity = m1.entities.get(behavior.target)
            if target_entity is None:
                continue

            field_type = target_entity.attributes.get(lhs, "")

            # 只对引用类型报告
            if field_type in _PRIMITIVE_TYPES or not field_type:
                continue

            if lhs not in null_guarded:
                result.issues.append(StaticIssue(
                    severity="warning",
                    category="null_safety",
                    location=f"{behavior_name}.postcondition[{lhs}]",
                    message=(
                        f"Field '{lhs}' (type={field_type}) is set in postcondition "
                        f"but has no '!= null' precondition guard. "
                        f"Consider adding: '{lhs} != null' to preconditions."
                    ),
                ))


# ---------------------------------------------------------------------------
# 检查 2：循环依赖
# ---------------------------------------------------------------------------

def _check_circular_deps(gen_ctx: GenerationContext, result: StaticAnalysisResult) -> None:
    """
    通过 M4 scenario steps 构建 scenario → entity target 调用图，
    检测是否有两个 scenario 通过共享 entity target 形成双向循环依赖。

    精确度：近似检测（同 entity target 视为潜在服务依赖）。
    """
    m4 = gen_ctx.m4
    m2 = gen_ctx.m2

    if not m4.scenarios or not m2.behaviors:
        return

    # behavior_name -> entity target
    behavior_target: dict[str, str] = {
        name: beh.target for name, beh in m2.behaviors.items()
    }

    # scenario -> 该 scenario 引用到的 entity targets
    scenario_targets: dict[str, set[str]] = {}
    for sname, scenario in m4.scenarios.items():
        targets: set[str] = set()
        for step in scenario.steps:
            # step 可能直接是 behavior_name
            if step in behavior_target:
                targets.add(behavior_target[step])
            else:
                # 尝试后缀匹配（如 "OrderService.payOrder"）
                for bname, target in behavior_target.items():
                    if step.endswith(bname):
                        targets.add(target)
        scenario_targets[sname] = targets

    # entity -> 使用它的 scenario 列表
    entity_to_scenarios: dict[str, list[str]] = {}
    for sname, targets in scenario_targets.items():
        for target in targets:
            entity_to_scenarios.setdefault(target, []).append(sname)

    # 构建 scenario 有向图：若 A、B 共享同一 entity target，
    # 则 A -> B 和 B -> A（代表潜在双向服务依赖）
    dep_graph: dict[str, set[str]] = {sname: set() for sname in scenario_targets}
    for sname, targets in scenario_targets.items():
        for target in targets:
            for other in entity_to_scenarios.get(target, []):
                if other != sname:
                    dep_graph[sname].add(other)

    # DFS 检测有向环
    visited: set[str] = set()
    rec_stack: set[str] = set()
    cycle_reported: set[frozenset[str]] = set()

    def dfs(node: str, path: list[str]) -> None:
        visited.add(node)
        rec_stack.add(node)
        path.append(node)

        for neighbor in dep_graph.get(node, set()):
            if neighbor not in visited:
                dfs(neighbor, path)
            elif neighbor in rec_stack:
                # 找到环，提取环的节点集合避免重复报告
                cycle_start = path.index(neighbor)
                cycle_nodes = frozenset(path[cycle_start:])
                if cycle_nodes not in cycle_reported:
                    cycle_reported.add(cycle_nodes)
                    cycle_str = " → ".join(path[cycle_start:]) + f" → {neighbor}"
                    result.issues.append(StaticIssue(
                        severity="warning",
                        category="circular_dep",
                        location=f"scenario:{node}",
                        message=(
                            f"Potential circular service dependency detected: {cycle_str}. "
                            f"These scenarios share entity targets and may create runtime loops."
                        ),
                    ))

        path.pop()
        rec_stack.discard(node)

    for sname in scenario_targets:
        if sname not in visited:
            dfs(sname, [])
