import yaml
from pathlib import Path
from agent_system.models import (
    M1Model, EntityModel, LifecycleModel,
    M2Model, BehaviorModel,
    M3Model, RuleModel,
    M4Model, ScenarioModel,
    M5Model, ActorModel,
    M6Model, CompensationActionModel,
    M7Model, QualityConstraintModel
)
from agent_system.models_v2 import (
    M1ModelV2, M2ModelV2, M3ModelV2, M4ModelV2, M5ModelV2, M6ModelV2, M7ModelV2
)

def _get_m1_map(dsl_dir: Path) -> dict:
    m1_v2_path = dsl_dir / "m1-object-model.yaml"
    if not m1_v2_path.exists():
        return {}
    with m1_v2_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    v2 = M1ModelV2.model_validate(data)
    return {e.id: e.alias for e in v2.entities}

def _get_m2_map(dsl_dir: Path) -> dict:
    m2_v2_path = dsl_dir / "m2-behavior-model.yaml"
    if not m2_v2_path.exists():
        return {}
    with m2_v2_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    v2 = M2ModelV2.model_validate(data)
    return {b.id: b.id for b in v2.behaviors} # Behaviors usually use their ID as Name like Order_ConfirmPayment

def _get_m3_map(dsl_dir: Path) -> dict:
    m3_v2_path = dsl_dir / "m3-rule-model.yaml"
    if not m3_v2_path.exists():
        return {}
    with m3_v2_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    v2 = M3ModelV2.model_validate(data)
    return {r.id: r for r in v2.rules}

def convert_m1(data: dict, dsl_dir: Path) -> M1Model:
    v2 = M1ModelV2.model_validate(data)
    v1 = M1Model()
    for e in v2.entities:
        attributes = {attr.name: attr.type for attr in e.attributes}
        lifecycle = LifecycleModel(states=e.lifecycle)
        constraints = [c.expression for c in e.constraints]
        v1.entities[e.alias] = EntityModel(attributes=attributes, lifecycle=lifecycle, constraints=constraints)
    return v1

def convert_m2(data: dict, dsl_dir: Path) -> M2Model:
    v2 = M2ModelV2.model_validate(data)
    v1 = M2Model()
    m1_map = _get_m1_map(dsl_dir)
    m3_map = _get_m3_map(dsl_dir)
    for b in v2.behaviors:
        postconditions = [f"field: {p.field}, setValue: {p.setValue}" for p in b.postconditions]
        target_alias = m1_map.get(b.ownerEntity, b.ownerEntity)
        
        rule_descriptions = []
        for rule_id in b.appliedRules:
            rule = m3_map.get(rule_id)
            if rule and rule.description:
                rule_descriptions.append(f"[{rule_id}] {rule.description}")
            else:
                rule_descriptions.append(f"Apply rule {rule_id}")
        custom_logic = " ".join(rule_descriptions) if rule_descriptions else None

        v1.behaviors[b.id] = BehaviorModel(
            target=target_alias,
            preconditions=b.preconditions,
            postconditions=postconditions,
            emits=[e.eventId for e in b.producedEvents],
            custom_logic=custom_logic
        )
    return v1

def convert_m3(data: dict, dsl_dir: Path) -> M3Model:
    v2 = M3ModelV2.model_validate(data)
    v1 = M3Model()
    m1_map = _get_m1_map(dsl_dir)
    fallback_entity = next(iter(m1_map.values()), "Order") if m1_map else "Order"
    for r in v2.rules:
        # V1 strictly requires input to be an entity. Use fallback if none provided.
        v1.rules[r.id] = RuleModel(
            input=fallback_entity,
            output=r.outputType,
            expression=r.expression or ""
        )
    return v1

def convert_m4(data: dict, dsl_dir: Path) -> M4Model:
    v2 = M4ModelV2.model_validate(data)
    v1 = M4Model()
    # Ignore business_processes for V1 compatibility as V1 planner expects all steps to be behaviors
    for uc in v2.use_cases:
        steps = [s.behaviorRef for s in uc.primaryFlow if s.behaviorRef]
        v1.scenarios[uc.id] = ScenarioModel(
            steps=steps,
            compensation=[e.compensationRef for e in uc.exceptionFlows]
        )
    return v1

def convert_m5(data: dict, dsl_dir: Path) -> M5Model:
    v2 = M5ModelV2.model_validate(data)
    v1 = M5Model()
    m2_map = _get_m2_map(dsl_dir)
    perm_map = {p.permissionId: p.targetRef for p in v2.permissions}
    for r in v2.roles:
        resolved_perms = []
        for p in r.permissions:
            target = perm_map.get(p)
            if target and target in m2_map:
                resolved_perms.append(target)
        v1.actors[r.name] = ActorModel(permissions=resolved_perms)
    return v1

def convert_m6(data: dict, dsl_dir: Path) -> M6Model:
    v2 = M6ModelV2.model_validate(data)
    v1 = M6Model()
    for c in v2.compensations:
        v1.compensations[c.targetBehavior] = CompensationActionModel(
            onFailure=[c.compensationBehavior]
        )
    return v1

def convert_m7(data: dict, dsl_dir: Path) -> M7Model:
    v2 = M7ModelV2.model_validate(data)
    v1 = M7Model()
    m2_map = _get_m2_map(dsl_dir)
    for q in v2.quality_annotations:
        for target in q.appliesTo:
            resolved_target = m2_map.get(target, target)
            if resolved_target in m2_map:
                timeout = str(q.performance.maxResponseMs) + "ms" if q.performance and q.performance.maxResponseMs else None
                v1.quality[resolved_target] = QualityConstraintModel(
                    timeout=timeout,
                    retry=3,
                    idempotent=q.idempotentRequired,
                    audit=q.auditRequired
                )
    return v1
