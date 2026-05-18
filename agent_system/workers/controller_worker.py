from __future__ import annotations

from typing import TYPE_CHECKING

from agent_system.models import BehaviorModel, EntityModel, ScenarioModel
from agent_system.workers.common import lower_camel_case

if TYPE_CHECKING:
    from agent_system.context import GenerationContext


class ControllerWorker:
    def __init__(self, base_package: str) -> None:
        self.base_package = base_package

    def build_controller_artifact(
        self,
        target_entity_name: str,
        entity: EntityModel,
        behaviors: dict[str, BehaviorModel],
        scenarios: dict[str, ScenarioModel],
        ctx: "GenerationContext",
    ) -> tuple[str, str]:
        class_name = f"{target_entity_name}Controller"
        return (
            f"controller/{class_name}.java",
            self.render_controller(class_name, target_entity_name, entity, behaviors, scenarios, ctx),
        )

    def render_controller(
        self,
        class_name: str,
        entity_name: str,
        entity: EntityModel,
        behaviors: dict[str, BehaviorModel],
        scenarios: dict[str, ScenarioModel],
        ctx: "GenerationContext",
    ) -> str:
        id_type = entity.attributes.get("id", "Long")
        base_path = f"/api/{entity_name.lower()}s"

        imports = {
            "org.springframework.web.bind.annotation.*",
            "org.springframework.beans.factory.annotation.Autowired",
            "org.springframework.http.ResponseEntity",
            f"{self.base_package}.domain.{entity_name}",
            f"{self.base_package}.repository.{entity_name}Repository",
        }

        service_class = f"{entity_name}Service"
        imports.add(f"{self.base_package}.service.{service_class}")

        fields = [
            f"    @Autowired\n    private {entity_name}Repository repository;",
            f"    @Autowired\n    private {service_class} service;"
        ]

        methods = []

        # Generate Behavior endpoints
        for b_name, behavior in behaviors.items():
            method_name = lower_camel_case(b_name)
            methods.append(f"""
    @PostMapping("/{{id}}/{method_name}")
    public ResponseEntity<Void> {method_name}(@PathVariable {id_type} id) {{
        {entity_name} target = repository.findById(id).orElseThrow(() -> new RuntimeException("{entity_name} not found"));
        service.{method_name}(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }}""")

        # Generate Scenario endpoints (only scenarios where the first step belongs to this entity)
        for s_name, scenario in scenarios.items():
            if not scenario.steps:
                continue
            first_step = scenario.steps[0]
            first_behavior = ctx.m2.behaviors.get(first_step)
            if first_behavior and first_behavior.target == entity_name:
                safe_s_name = s_name.replace("-", "_")
                orchestrator_class = f"{safe_s_name}Orchestrator"
                orchestrator_field = lower_camel_case(orchestrator_class)
                imports.add(f"{self.base_package}.workflow.{orchestrator_class}")
                fields.append(f"    @Autowired\n    private {orchestrator_class} {orchestrator_field};")
                
                method_name = lower_camel_case(safe_s_name)
                methods.append(f"""
    @PostMapping("/{{id}}/scenario/{method_name}")
    public ResponseEntity<Void> {method_name}(@PathVariable {id_type} id) {{
        {entity_name} target = repository.findById(id).orElseThrow(() -> new RuntimeException("{entity_name} not found"));
        {orchestrator_field}.{method_name}(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }}""")

        imports_str = "\n".join(sorted(f"import {imp};" for imp in imports))
        fields_str = "\n".join(fields)
        methods_str = "\n".join(methods)

        content = f"""package {self.base_package}.controller;

{imports_str}

@RestController
@RequestMapping("{base_path}")
public class {class_name} {{

{fields_str}
{methods_str}
}}
"""
        return content
