from __future__ import annotations

from agent_system.agents.base import (
    ArchitectureBlueprint,
    ClassDesign,
    DomainAnalysis,
    MiddlewarePlan,
    call_structured_llm,
    llm_available,
)


ARCHITECT_SYSTEM_PROMPT = """You are a software architect for a Spring Boot code generation system.
Your task is to design a complete project architecture based on a domain analysis.

Design considerations:
1. Standard Spring Boot layered architecture (entity -> repository -> service -> controller)
2. One @Entity class per domain entity with JPA annotations
3. One Repository interface per entity
4. Service classes grouped by entity (all behaviors for one entity go in one service)
5. Rule classes for validation/calculation rules
6. Controller classes for scenario workflows
7. Security configuration for actors/permissions
8. Compensation handlers for failure recovery
9. Middleware configuration classes (RedisTemplate, RabbitTemplate, ES client, Nacos)
10. Package structure: domain, repository, service, controller, rule, workflow, config, security, compensation, mq

Output an ArchitectureBlueprint with class designs for ALL needed classes."""


def architect_node(state: dict) -> dict:
    """Architect agent: take DomainAnalysis, produce ArchitectureBlueprint."""
    analysis_data = state.get("domain_analysis")
    if analysis_data is None:
        return {"architecture_blueprint": None, "errors": ["[architect] No DomainAnalysis available"]}

    analysis = DomainAnalysis(**analysis_data) if isinstance(analysis_data, dict) else analysis_data

    blueprint: ArchitectureBlueprint | None = None

    if llm_available():
        import json
        human = f"""Domain Analysis:
{json.dumps(analysis.model_dump(), indent=2, ensure_ascii=False)}

Design a complete Spring Boot project architecture based on this domain analysis.
Include all entity classes, repositories, services, controllers, rules, configuration, security, and middleware classes."""
        result = call_structured_llm(ARCHITECT_SYSTEM_PROMPT, human, ArchitectureBlueprint)
        if result is not None:
            blueprint = result

    # Fallback: build a minimal blueprint from the analysis
    if blueprint is None:
        classes: list[ClassDesign] = []

        # Map entity ID -> alias for class naming
        id_to_alias = {ent.id: ent.alias for ent in analysis.entities}

        for ent in analysis.entities:
            alias = ent.alias
            classes.append(ClassDesign(
                package="entity", class_name=alias,
                stereotype="entity",
                responsibilities=[f"JPA entity for {alias}"],
                key_fields=ent.key_field_names,
            ))
            classes.append(ClassDesign(
                package="repository", class_name=f"{alias}Repository",
                stereotype="repository",
                responsibilities=[f"Spring Data JPA repository for {alias}"],
                depends_on=[alias],
            ))

        # Service per entity (merge behaviors targeting same entity)
        # owner_entity_alias may be entity ID (ORD-001) or alias — map both
        service_entities = set()
        for b in analysis.behaviors:
            real_alias = id_to_alias.get(b.owner_entity_alias, b.owner_entity_alias)
            service_entities.add(real_alias)

        for real_alias in sorted(service_entities):
            entity_behaviors = [b for b in analysis.behaviors
                                if id_to_alias.get(b.owner_entity_alias, b.owner_entity_alias) == real_alias]
            classes.append(ClassDesign(
                package="service", class_name=f"{real_alias}Service",
                stereotype="service",
                responsibilities=[b.name or b.id for b in entity_behaviors],
                key_methods=[b.id for b in entity_behaviors],
                depends_on=[f"{real_alias}Repository"],
            ))

        # Controller per scenario
        classes.append(ClassDesign(
            package="controller", class_name="WorkflowController",
            stereotype="controller",
            responsibilities=["REST endpoints for scenario workflows"],
        ))

        # Middleware configs
        for mw_type in analysis.middleware_required:
            classes.append(ClassDesign(
                package="config", class_name=f"{mw_type.capitalize()}Config",
                stereotype="config",
                responsibilities=[f"{mw_type} configuration and bean definitions"],
            ))

        middleware_plans = [
            MiddlewarePlan(type=mw, config_class=f"{mw.capitalize()}Config", usage=[])
            for mw in analysis.middleware_required
        ]

        structure = [
            "src/main/java/.../entity/",
            "src/main/java/.../repository/",
            "src/main/java/.../service/",
            "src/main/java/.../controller/",
            "src/main/java/.../config/",
        ]
        if any(b.has_events for b in analysis.behaviors):
            structure.append("src/main/java/.../mq/")
        if any(b.has_compensation for b in analysis.behaviors):
            structure.append("src/main/java/.../compensation/")

        blueprint = ArchitectureBlueprint(
            project_structure=structure,
            classes=classes,
            middleware_plans=middleware_plans,
            technical_decisions=[
                f"Spring Boot 3.3 with Java 17",
                "Layered architecture: entity -> repository -> service -> controller",
                "JPA for persistence, Spring Security for access control",
            ],
        )

    return {"architecture_blueprint": blueprint.model_dump() if blueprint else None, "errors": []}
