from __future__ import annotations

from agent_system.models import BehaviorModel, EntityModel
from agent_system.workers.expr_translator import translate_condition, translate_postcondition


JAVA_TYPE_IMPORTS = {
    "BigDecimal": "java.math.BigDecimal",
    "Instant": "java.time.Instant",
}

JPA_TYPE_IMPORTS = {
    "Entity": "jakarta.persistence.Entity",
    "Enum": "jakarta.persistence.EnumType",
    "Enumerated": "jakarta.persistence.Enumerated",
    "GeneratedValue": "jakarta.persistence.GeneratedValue",
    "GenerationType": "jakarta.persistence.GenerationType",
    "Id": "jakarta.persistence.Id",
    "Table": "jakarta.persistence.Table",
}


def write_doc_block(title: str, values: list[str]) -> str:
    if not values:
        return ""
    lines = "\n".join(f"     * {value}" for value in values)
    return f"""    /**
     * {title}
{lines}
     */
"""


def write_constraints_doc(constraints: list[str]) -> str:
    if not constraints:
        return ""
    comment_lines = "\n".join(f"     * {constraint}" for constraint in constraints)
    return f"""    /**
{comment_lines}
     */
"""


def render_getter(field_name: str, field_type: str) -> str:
    method_name = f"get{field_name[0].upper()}{field_name[1:]}"
    return f"""public {field_type} {method_name}() {{
    return {field_name};
}}"""


def render_setter(field_name: str, field_type: str) -> str:
    method_name = f"set{field_name[0].upper()}{field_name[1:]}"
    return f"""public void {method_name}({field_type} {field_name}) {{
    this.{field_name} = {field_name};
}}"""


def indent_block(value: str, spaces: int) -> str:
    prefix = " " * spaces
    return "\n".join(f"{prefix}{line}" if line else "" for line in value.splitlines())


def resolve_table_name(entity_name: str) -> str:
    base = entity_name.lower()
    if base.endswith("s"):
        return base
    return f"{base}s"


def resolve_enum_name(entity_name: str, entity: EntityModel) -> str:
    status_type = entity.attributes.get("status")
    if status_type:
        return status_type
    return f"{entity_name}State"


def lower_camel_case(value: str) -> str:
    if not value:
        return value
    return value[0].lower() + value[1:]


def to_upper_snake_case(value: str) -> str:
    if not value:
        return value
    parts: list[str] = []
    current = value[0]
    for char in value[1:]:
        if char.isupper() and (current[-1].islower() or current[-1].isdigit()):
            parts.append(current)
            current = char
        else:
            current += char
    parts.append(current)
    return "_".join(part.replace("-", "_").replace(" ", "_").upper() for part in parts)


def normalize_java_type(value: str) -> str:
    mapping = {
        "Decimal": "BigDecimal",
        "Reference": "Long",
        "DateTime": "Instant",
    }
    v = value.strip()
    return mapping.get(v, v)


def java_default_value(value: str) -> str:
    normalized = normalize_java_type(value)
    defaults = {
        "boolean": "false",
        "Boolean": "Boolean.FALSE",
        "int": "0",
        "Integer": "0",
        "long": "0L",
        "Long": "0L",
        "double": "0.0d",
        "Double": "0.0d",
        "float": "0.0f",
        "Float": "0.0f",
        "BigDecimal": "BigDecimal.ZERO",
        "String": '""',
    }
    return defaults.get(normalized, "null")


def _build_behavior_todo(behavior: BehaviorModel) -> str | None:
    """Build a semantic TODO description from behavior metadata.

    If custom_logic is provided, use it directly. Otherwise, auto-assemble
    a descriptive TODO from structured fields so the LLM can infer intent.
    """
    if behavior.custom_logic:
        return behavior.custom_logic

    parts = [f"Execute {behavior.target} business logic"]

    if behavior.preconditions:
        parts.append(f"Preconditions: {'; '.join(behavior.preconditions)}")
    if behavior.postconditions:
        parts.append(f"Postconditions: {'; '.join(behavior.postconditions)}")
    if behavior.emits:
        parts.append(f"Publish events: {', '.join(behavior.emits)}")

    if len(parts) == 1:
        parts.append("Implement according to domain rules and constraints")
    return ". ".join(parts) + "."


def render_behavior_body(behavior: BehaviorModel, target_entity: EntityModel) -> list[str]:
    lines = ['if (target == null) {', '    throw new IllegalArgumentException("target must not be null");', "}"]

    for condition in behavior.preconditions:
        java_condition = translate_condition("target", condition, target_entity.attributes)
        lines.extend(
            [
                f"if (!({java_condition})) {{",
                f'    throw new IllegalStateException("Precondition failed: {condition}");',
                "}",
            ]
        )

    todo_text = _build_behavior_todo(behavior)
    if todo_text:
        lines.append("")
        lines.append(f"// TODO: {todo_text}")

    for condition in behavior.postconditions:
        assignment = translate_postcondition(condition, target_entity)
        if assignment:
            lines.append(assignment)

    if behavior.emits:
        lines.append("")
        lines.append("// Event publication hook")
        for event_name in behavior.emits:
            lines.append(f"// publish {event_name}")

    return lines
