from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import List

from agent_system.context import GenerationContext


class DslValidationError(ValueError):
    """DSL 跨模型一致性校验失败时抛出。"""


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class ValidationIssue:
    severity: str  # "error" | "warning"
    category: str  # "reference" | "null_safety" | "circular_dep" | "structure"
    location: str
    message: str


@dataclass
class ValidationResult:
    issues: List[ValidationIssue] = dc_field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(i.severity == "error" for i in self.issues)

    def raise_if_errors(self) -> None:
        if self.has_errors:
            details = "\n  - ".join(
                f"[{i.category}] {i.location}: {i.message}"
                for i in self.issues if i.severity == "error"
            )
            raise DslValidationError(
                f"DSL validation failed with {sum(1 for i in self.issues if i.severity == 'error')} error(s):\n  - {details}"
            )


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def validate(ctx: GenerationContext) -> ValidationResult:
    """运行全部校验（引用一致性 + 静态分析），返回聚合结果。"""
    result = ValidationResult()
    _check_reference_consistency(ctx, result)
    _check_null_safety(ctx, result)
    _check_circular_deps(ctx, result)
    return result


# ========================== 引用一致性 ==========================

def _entity_ids(ctx: GenerationContext) -> set[str]:
    return {e.id for e in ctx.m1.entities}


def _behavior_ids(ctx: GenerationContext) -> set[str]:
    return {b.id for b in ctx.m2.behaviors}


def _rule_ids(ctx: GenerationContext) -> set[str]:
    return {r.id for r in ctx.m3.rules}


def _check_reference_consistency(ctx: GenerationContext, result: ValidationResult) -> None:
    entities = _entity_ids(ctx)
    behaviors = _behavior_ids(ctx)
    rules = _rule_ids(ctx)

    # M2: Behavior.ownerEntity 必须在 M1 entities 中
    for b in ctx.m2.behaviors:
        if b.ownerEntity not in entities:
            result.issues.append(ValidationIssue(
                severity="error", category="reference",
                location=f"M2.{b.id}",
                message=f"Behavior '{b.id}' references unknown entity '{b.ownerEntity}'",
            ))

    # M3: Rule.inputParams.sourceField 必须在对应实体的 attributes 中
    entity_map = {e.alias: {a.name for a in e.attributes} for e in ctx.m1.entities}
    for r in ctx.m3.rules:
        for param in r.inputParams:
            if param.sourceField:
                parts = param.sourceField.split(".")
                if len(parts) == 2:
                    ent, field = parts
                    if ent in entity_map and field not in entity_map[ent]:
                        result.issues.append(ValidationIssue(
                            severity="error", category="reference",
                            location=f"M3.{r.id}",
                            message=f"Rule '{r.id}' param '{param.name}' references unknown field '{param.sourceField}'",
                        ))

    # M4: Scenario primaryFlow steps.behaviorRef 必须在 M2 behaviors 中
    for uc in ctx.m4.use_cases:
        for step in uc.primaryFlow:
            if step.behaviorRef and step.behaviorRef not in behaviors:
                result.issues.append(ValidationIssue(
                    severity="error", category="reference",
                    location=f"M4.{uc.id}",
                    message=f"Scenario '{uc.id}' step '{step.stepId}' references unknown behavior '{step.behaviorRef}'",
                ))

    # M5: Permission.targetRef 必须在 M2 behaviors 或 M3 rules 中
    for p in ctx.m5.permissions:
        if p.targetRef not in behaviors and p.targetRef not in rules:
            result.issues.append(ValidationIssue(
                severity="error", category="reference",
                location=f"M5.{p.permissionId}",
                message=f"Permission '{p.permissionId}' references unknown target '{p.targetRef}'",
            ))

    # M6: Compensation.targetBehavior 必须在 M2 behaviors 中
    for c in ctx.m6.compensations:
        if c.targetBehavior not in behaviors:
            result.issues.append(ValidationIssue(
                severity="error", category="reference",
                location=f"M6.{c.compensationId}",
                message=f"Compensation '{c.compensationId}' references unknown behavior '{c.targetBehavior}'",
            ))

    # M7: Quality.appliesTo 必须在 M2 behaviors 或 M4 use_cases 中
    scenario_ids = {uc.id for uc in ctx.m4.use_cases}
    for qa in ctx.m7.quality_annotations:
        for target in qa.appliesTo:
            if target not in behaviors and target not in scenario_ids:
                result.issues.append(ValidationIssue(
                    severity="error", category="reference",
                    location=f"M7.{qa.qaId}",
                    message=f"Quality '{qa.qaId}' appliesTo unknown target '{target}'",
                ))

    # M8: RabbitMQ bindings.behaviorRef 必须在 M2 behaviors 中
    for mw in ctx.m8.middleware:
        if mw.type == "RABBITMQ":
            bindings = mw.config.get("bindings", [])
            for b in bindings:
                br = b.get("behaviorRef")
                if br and br not in behaviors:
                    result.issues.append(ValidationIssue(
                        severity="error", category="reference",
                        location=f"M8.{mw.type}",
                        message=f"Middleware binding references unknown behavior '{br}'",
                    ))


# ========================== 空值安全 ==========================

_PRIMITIVE_TYPES = frozenset({
    "boolean", "int", "long", "double", "float",
    "Boolean", "Integer", "Long", "Double",
})

_SAFE_FIELD_KEYWORDS = frozenset({"status", "id", "type", "state"})


def _check_null_safety(ctx: GenerationContext, result: ValidationResult) -> None:
    """检查 M2 behavior：postcondition 设值的字段在 precondition 里没有 != null 守护。"""
    for behavior in ctx.m2.behaviors:
        null_guarded: set[str] = set()
        for cond in behavior.preconditions:
            if "!= null" in cond:
                parts = cond.split("!=")
                if parts:
                    null_guarded.add(parts[0].strip().split(".")[-1])

        for post in behavior.postconditions:
            field_name = post.field
            if field_name in _SAFE_FIELD_KEYWORDS:
                continue

            entity = next((e for e in ctx.m1.entities if e.alias == behavior.ownerEntity), None)
            if not entity:
                continue
            attr = next((a for a in entity.attributes if a.name == field_name), None)
            if not attr or attr.type in _PRIMITIVE_TYPES:
                continue

            if field_name not in null_guarded:
                result.issues.append(ValidationIssue(
                    severity="warning", category="null_safety",
                    location=f"M2.{behavior.id}.postcondition[{field_name}]",
                    message=f"Field '{field_name}' (type={attr.type}) is set in postcondition "
                            f"but has no '!= null' precondition guard",
                ))


# ========================== 循环依赖 ==========================

def _check_circular_deps(ctx: GenerationContext, result: ValidationResult) -> None:
    """检测 M4 scenario 之间通过共享 entity target 形成的循环依赖。"""
    use_cases = ctx.m4.use_cases
    if not use_cases:
        return

    behavior_map = {b.id: b.ownerEntity for b in ctx.m2.behaviors}

    uc_targets: dict[str, set[str]] = {}
    for uc in use_cases:
        targets: set[str] = set()
        for step in uc.primaryFlow:
            if step.behaviorRef and step.behaviorRef in behavior_map:
                targets.add(behavior_map[step.behaviorRef])
        uc_targets[uc.id] = targets

    entity_to_uc: dict[str, list[str]] = {}
    for uid, targets in uc_targets.items():
        for t in targets:
            entity_to_uc.setdefault(t, []).append(uid)

    dep_graph: dict[str, set[str]] = {uid: set() for uid in uc_targets}
    for uid, targets in uc_targets.items():
        for t in targets:
            for other in entity_to_uc.get(t, []):
                if other != uid:
                    dep_graph[uid].add(other)

    visited: set[str] = set()
    rec_stack: set[str] = set()
    reported: set[frozenset[str]] = set()

    def dfs(node: str, path: list[str]) -> None:
        visited.add(node)
        rec_stack.add(node)
        path.append(node)
        for neighbor in dep_graph.get(node, set()):
            if neighbor not in visited:
                dfs(neighbor, path)
            elif neighbor in rec_stack:
                cycle_start = path.index(neighbor)
                cycle = frozenset(path[cycle_start:])
                if cycle not in reported:
                    reported.add(cycle)
                    cycle_str = " → ".join(path[cycle_start:]) + f" → {neighbor}"
                    result.issues.append(ValidationIssue(
                        severity="warning", category="circular_dep",
                        location=f"M4.scenario:{node}",
                        message=f"Potential circular dependency: {cycle_str}",
                    ))
        path.pop()
        rec_stack.discard(node)

    for uid in uc_targets:
        if uid not in visited:
            dfs(uid, [])
