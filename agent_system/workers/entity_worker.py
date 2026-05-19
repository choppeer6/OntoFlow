from __future__ import annotations

from dataclasses import dataclass

from agent_system.models import EntityModel
from agent_system.workers.common import (
    JAVA_TYPE_IMPORTS,
    JPA_TYPE_IMPORTS,
    indent_block,
    render_getter,
    render_setter,
    resolve_enum_name,
    resolve_table_name,
    write_constraints_doc,
    normalize_java_type,
)


@dataclass
class EntityWorker:
    base_package: str

    def build_enum_artifact(self, entity_name: str, entity: EntityModel) -> tuple[str, str] | None:
        if not entity.lifecycle.states:
            return None
        enum_name = resolve_enum_name(entity_name, entity)
        return (f"entity/{enum_name}.java", self.render_enum(enum_name, entity.lifecycle.states))

    def build_entity_artifact(self, entity_name: str, entity: EntityModel) -> tuple[str, str]:
        return (f"entity/{entity_name}.java", self.render_entity(entity_name, entity))

    def render_enum(self, enum_name: str, states: list[str]) -> str:
        values = ",\n".join(f"    {state}" for state in states)
        return f"""package {self.base_package}.entity;

public enum {enum_name} {{
{values}
}}
"""

    def render_entity(self, entity_name: str, entity: EntityModel) -> str:
        imports = set(JPA_TYPE_IMPORTS.values())
        fields: list[str] = []
        methods: list[str] = []

        for field_name, raw_field_type in entity.attributes.items():
            field_type = normalize_java_type(raw_field_type)
            if field_type in JAVA_TYPE_IMPORTS:
                imports.add(JAVA_TYPE_IMPORTS[field_type])
            if field_name == "status" and entity.lifecycle.states:
                imports.add(JPA_TYPE_IMPORTS["Enum"])
                imports.add(JPA_TYPE_IMPORTS["Enumerated"])

            field_lines = []
            if field_name == "id":
                field_lines.append("@Id")
                field_lines.append("@GeneratedValue(strategy = GenerationType.IDENTITY)")
            if field_name == "status" and entity.lifecycle.states:
                field_lines.append("@Enumerated(EnumType.STRING)")
            field_lines.append(f"private {field_type} {field_name};")
            fields.append("\n".join(field_lines))
            methods.append(render_getter(field_name, field_type))
            methods.append(render_setter(field_name, field_type))

        imports_block = "\n".join(f"import {item};" for item in sorted(imports))
        constraints_doc = write_constraints_doc(entity.constraints)
        fields_block = "\n\n".join(indent_block(field, 4) for field in fields)
        methods_block = "\n\n".join(indent_block(method, 4) for method in methods)
        table_name = resolve_table_name(entity_name)

        return f"""package {self.base_package}.entity;

{imports_block}

@Entity
@Table(name = "{table_name}")
public class {entity_name} {{
{constraints_doc}{fields_block}

{methods_block}
}}
"""
