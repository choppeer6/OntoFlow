from __future__ import annotations

from dataclasses import dataclass

from agent_system.models import ActorModel
from agent_system.workers.common import to_upper_snake_case, write_doc_block


@dataclass
class ActorWorker:
    base_package: str

    def build_actor_artifact(self, actor_name: str, actor: ActorModel) -> tuple[str, str]:
        class_name = f"{actor_name}Permissions"
        return (f"security/{class_name}.java", self.render_actor(class_name, actor))

    def render_actor(self, class_name: str, actor: ActorModel) -> str:
        permissions_doc = write_doc_block("Permissions", actor.permissions)
        constants = "\n".join(
            f'    public static final String {to_upper_snake_case(permission)} = "{permission}";'
            for permission in actor.permissions
        )
        if not constants:
            constants = '    public static final String NONE = "NONE";'

        return f"""package {self.base_package}.security;

public final class {class_name} {{

{permissions_doc}{constants}

    private {class_name}() {{
    }}
}}
"""
