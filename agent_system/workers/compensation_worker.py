from __future__ import annotations

from dataclasses import dataclass

from agent_system.models import CompensationActionModel
from agent_system.workers.common import lower_camel_case, write_doc_block


@dataclass
class CompensationWorker:
    base_package: str

    def build_compensation_artifact(
        self,
        compensation_name: str,
        compensation: CompensationActionModel,
    ) -> tuple[str, str]:
        class_name = f"{compensation_name}Compensation"
        return (
            f"compensation/{class_name}.java",
            self.render_compensation(class_name, compensation_name, compensation),
        )

    def render_compensation(
        self,
        class_name: str,
        compensation_name: str,
        compensation: CompensationActionModel,
    ) -> str:
        docs = write_doc_block("On Failure", compensation.onFailure)
        method_name = f"compensate{compensation_name}"
        body_lines = self.render_body(compensation)
        body_block = "\n".join(f"        {line}" for line in body_lines)

        return f"""package {self.base_package}.compensation;

import org.springframework.stereotype.Component;

@Component
public class {class_name} {{

{docs}    public void {lower_camel_case(method_name)}() {{
{body_block}
    }}
}}
"""

    def render_body(self, compensation: CompensationActionModel) -> list[str]:
        lines = ["// TODO: execute compensation steps"]
        for action_name in compensation.onFailure:
            lines.append(f"// compensation action: {action_name}")
        return lines
