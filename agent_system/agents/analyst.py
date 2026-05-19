from __future__ import annotations

from agent_system.agents.base import (
    ArchitectureBlueprint,
    BehaviorInfo,
    ClassDesign,
    DomainAnalysis,
    EntityInfo,
    FileOutput,
    GeneratedProject,
    MiddlewarePlan,
    QaIssue,
    QaReport,
    call_structured_llm,
    llm_available,
    summarize_dsl,
)
from agent_system.context import GenerationContext
from agent_system.validator import validate


ANALYST_SYSTEM_PROMPT = """You are a domain analyst for a code generation system.
Your task is to analyze a structured domain model (M1~M8) and produce a concise analysis.

Focus on:
1. Understanding the core domain and its entities
2. Identifying key behaviors and their relationships to entities
3. Noting cross-model dependencies and potential issues
4. Identifying middleware needs (Redis, RabbitMQ, ES, Nacos)

Output a structured DomainAnalysis with entity summaries, behavior summaries, and key observations."""


def analyst_node(state: dict) -> dict:
    """Analyst agent: load DSL, validate, produce DomainAnalysis."""
    gen_ctx: GenerationContext | None = state.get("gen_ctx")
    if gen_ctx is None:
        return {"domain_analysis": None, "errors": ["[analyst] No GenerationContext available"]}

    # 1. Run deterministic validation
    validation = validate(gen_ctx)
    val_errors = [f"[{i.category}] {i.location}: {i.message}" for i in validation.issues if i.severity == "error"]
    val_warnings = [f"[{i.category}] {i.location}: {i.message}" for i in validation.issues if i.severity == "warning"]

    # 2. If LLM available, call for enriched analysis
    analysis: DomainAnalysis | None = None
    if llm_available():
        dsl_text = summarize_dsl(gen_ctx)
        val_text = "\n".join(val_errors + val_warnings) if val_errors or val_warnings else "No issues found."
        human = f"""DSL Model:
{dsl_text}

Validation Results:
{val_text}

Analyze this domain model and produce a structured analysis."""
        result = call_structured_llm(ANALYST_SYSTEM_PROMPT, human, DomainAnalysis)
        if result is not None:
            analysis = result

    # 3. Fallback: build basic analysis from structured data
    if analysis is None:
        entities = [
            EntityInfo(
                id=e.id, alias=e.alias, name=e.name,
                attribute_count=len(e.attributes),
                lifecycle_states=e.lifecycle,
                has_relations=any(r.sourceEntity == e.alias or r.targetEntity == e.alias for r in gen_ctx.m1.relations),
                key_field_names=[a.name for a in e.attributes],
            )
            for e in gen_ctx.m1.entities
        ]
        behaviors = [
            BehaviorInfo(
                id=b.id, name=b.name,
                owner_entity_alias=b.ownerEntity,
                behavior_type=b.behaviorType,
                trigger_type=b.triggerType,
                has_rules=bool(b.appliedRules),
                has_events=bool(b.producedEvents),
                has_compensation=bool(b.compensationRef),
            )
            for b in gen_ctx.m2.behaviors
        ]
        middleware = [mw.type for mw in gen_ctx.m8.middleware]

        analysis = DomainAnalysis(
            domain_summary=f"Domain: {gen_ctx.m1.domain} ({len(entities)} entities, {len(behaviors)} behaviors)",
            entities=entities,
            behaviors=behaviors,
            middleware_required=middleware,
            validation_errors=val_errors,
            validation_warnings=val_warnings,
        )

    return {"domain_analysis": analysis.model_dump() if analysis else None, "errors": []}
