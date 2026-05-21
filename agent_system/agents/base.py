from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Agent handoff types
# ---------------------------------------------------------------------------

# Analyst → Architect

class EntityInfo(BaseModel):
    id: str
    alias: str
    name: str
    attribute_count: int = 0
    lifecycle_states: list[str] = Field(default_factory=list)
    has_relations: bool = False
    key_field_names: list[str] = Field(default_factory=list)


class BehaviorInfo(BaseModel):
    id: str
    name: str
    owner_entity_alias: str
    behavior_type: str
    trigger_type: str
    has_rules: bool = False
    has_events: bool = False
    has_compensation: bool = False


class DomainAnalysis(BaseModel):
    domain_summary: str = ""
    entities: list[EntityInfo] = Field(default_factory=list)
    behaviors: list[BehaviorInfo] = Field(default_factory=list)
    middleware_required: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)


# Architect → Coder

class ClassDesign(BaseModel):
    package: str
    class_name: str
    stereotype: str  # entity / repository / service / controller / rule / config / compensation / security
    responsibilities: list[str] = Field(default_factory=list)
    key_fields: list[str] = Field(default_factory=list)
    key_methods: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)


class MiddlewarePlan(BaseModel):
    type: str
    config_class: str
    usage: list[str] = Field(default_factory=list)


class ArchitectureBlueprint(BaseModel):
    project_structure: list[str] = Field(default_factory=list)
    classes: list[ClassDesign] = Field(default_factory=list)
    middleware_plans: list[MiddlewarePlan] = Field(default_factory=list)
    technical_decisions: list[str] = Field(default_factory=list)


# Coder → QA

class FileOutput(BaseModel):
    path: str
    content: str


class GeneratedProject(BaseModel):
    files: list[FileOutput] = Field(default_factory=list)
    project_dir: str = ""


# QA feedback loop

class QaIssue(BaseModel):
    severity: str  # error / warning
    file: str = ""
    message: str
    suggestion: str = ""


class QaReport(BaseModel):
    compilation_success: bool = False
    validation_errors: list[QaIssue] = Field(default_factory=list)
    validation_warnings: list[QaIssue] = Field(default_factory=list)
    fix_attempts: int = 0
    verdict: str = "FAIL"  # PASS / FAIL / NEEDS_FIX


# ---------------------------------------------------------------------------
# LLM utilities
# ---------------------------------------------------------------------------

def get_llm(**kwargs: Any) -> Any:
    """Create a ChatOpenAI instance from environment config, or None if unavailable."""
    api_key = os.environ.get("OPENAI_API_KEY", "mock")
    if not api_key or api_key == "mock":
        return None
    try:
        from langchain_openai import ChatOpenAI
        model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
        base_url = os.environ.get("OPENAI_API_BASE")
        return ChatOpenAI(
            model=model,
            temperature=kwargs.pop("temperature", 0),
            api_key=api_key,
            base_url=base_url,
            **kwargs,
        )
    except ImportError:
        return None


def call_structured_llm(
    system_prompt: str,
    human_prompt: str,
    output_model: type[BaseModel],
) -> BaseModel | None:
    """Call LLM with structured output. Returns parsed model or None on failure.

    Tries with_structured_output first (OpenAI native), then falls back to
    json_mode + manual parse for compatible APIs (DeepSeek, etc.).
    """
    llm = get_llm()
    if llm is None:
        return None
    try:
        structured = llm.with_structured_output(output_model)
        result = structured.invoke([
            ("system", system_prompt),
            ("human", human_prompt),
        ])
        return result
    except Exception:
        pass

    # Fallback: json_mode + manual parse (works with DeepSeek, etc.)
    try:
        import json
        schema = output_model.model_json_schema()
        json_llm = llm.with_structured_output(None, method="json_mode")
        response = json_llm.invoke([
            ("system", f"{system_prompt}\n\nYou MUST output valid JSON matching this JSON Schema:\n{json.dumps(schema, indent=2)}"),
            ("human", human_prompt),
        ])
        raw = response.content if hasattr(response, "content") else response
        if isinstance(raw, str):
            return output_model.model_validate_json(raw)
        return output_model.model_validate(raw)
    except Exception:
        return None


def llm_available() -> bool:
    """Check if LLM is configured and available."""
    return get_llm() is not None


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------

def summarize_dsl(ctx: Any) -> str:
    """Serialize GenerationContext into a compact text summary for LLM prompts."""
    lines: list[str] = []
    lines.append(f"Domain: {ctx.m1.domain or '(not set)'}")
    lines.append("")
    lines.append("--- Entities ---")
    for e in ctx.m1.entities:
        attrs = ", ".join(f"{a.name}:{a.type}" for a in e.attributes)
        lines.append(f"  {e.alias} (id={e.id}): [{attrs}]")
        if e.lifecycle:
            lines.append(f"    lifecycle: {' → '.join(e.lifecycle)}")
    lines.append("")
    lines.append("--- Relations ---")
    for r in ctx.m1.relations:
        lines.append(f"  {r.sourceEntity} --[{r.type}]--> {r.targetEntity}")
    lines.append("")
    lines.append("--- Behaviors ---")
    for b in ctx.m2.behaviors:
        lines.append(f"  {b.id}: owner={b.ownerEntity}, type={b.behaviorType}, trigger={b.triggerType}")
        if b.preconditions:
            lines.append(f"    pre: {b.preconditions}")
        if b.postconditions:
            pc = ", ".join(f"{p.field}={p.setValue}" for p in b.postconditions)
            lines.append(f"    post: [{pc}]")
        if b.appliedRules:
            lines.append(f"    rules: {b.appliedRules}")
        if b.producedEvents:
            for ev in b.producedEvents:
                lines.append(f"    event: {ev.eventId} ({ev.triggerCondition})")
    lines.append("")
    lines.append("--- Rules ---")
    for r in ctx.m3.rules:
        lines.append(f"  {r.id} (type={r.ruleType}): {r.description}")
    lines.append("")
    lines.append("--- Scenarios ---")
    for uc in ctx.m4.use_cases:
        steps = ", ".join(f"{s.stepId}:{s.stepType}" for s in uc.primaryFlow)
        lines.append(f"  {uc.id}: actors={uc.actors}, steps=[{steps}]")
    lines.append("")
    lines.append("--- Actors & Permissions ---")
    for a in ctx.m5.actors:
        lines.append(f"  {a.name} ({a.actorType}): roles={a.roles}")
    for p in ctx.m5.permissions:
        lines.append(f"  perm {p.permissionId}: {p.targetType} {p.targetRef} scope={p.dataScope}")
    lines.append("")
    lines.append("--- Compensations ---")
    for c in ctx.m6.compensations:
        lines.append(f"  {c.compensationId}: target={c.targetBehavior}, compensation={c.compensationBehavior}")
    lines.append("")
    lines.append("--- Quality Annotations ---")
    for qa in ctx.m7.quality_annotations:
        lines.append(f"  {qa.qaId}: applies to {qa.appliesTo}")
    lines.append("")
    lines.append("--- Middleware ---")
    for mw in ctx.m8.middleware:
        lines.append(f"  type={mw.type}, config keys={list(mw.config.keys())}")
        if mw.exchanges:
            for ex in mw.exchanges:
                lines.append(f"    exchange: {ex.name} ({ex.type}, durable={ex.durable})")
        if mw.queues:
            for q in mw.queues:
                lines.append(f"    queue: {q.name} routingKey={q.routingKey} exchange={q.exchange}")
        if mw.bindings:
            for b in mw.bindings:
                action = f"publishTo={b.publishTo}" if b.publishTo else f"consumeFrom={b.consumeFrom}"
                lines.append(f"    binding: {b.behaviorRef} {action}")
        if mw.usage:
            for u in mw.usage:
                lines.append(f"    usage: {u.key} ({u.type})")
        if mw.indices:
            for idx in mw.indices:
                fields = ", ".join(f"{m.field}:{m.type}" for m in idx.mappings)
                lines.append(f"    index: {idx.name} [{fields}]")
    return "\n".join(lines)
