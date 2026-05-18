from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from agent_system.models import BehaviorModel, ScenarioModel
from agent_system.workers.common import lower_camel_case, write_doc_block

if TYPE_CHECKING:
    from agent_system.context import GenerationContext


@dataclass
class ScenarioWorker:
    base_package: str

    def build_scenario_artifact(
        self,
        scenario_name: str,
        scenario: ScenarioModel,
        ctx: "GenerationContext | None" = None,
    ) -> tuple[str, str]:
        safe_name = scenario_name.replace("-", "_")
        class_name = f"{safe_name}Orchestrator"
        return (
            f"workflow/{class_name}.java",
            self.render_scenario(class_name, scenario_name, scenario, ctx),
        )

    def render_scenario(
        self,
        class_name: str,
        scenario_name: str,
        scenario: ScenarioModel,
        ctx: "GenerationContext | None" = None,
    ) -> str:
        imports: set[str] = {"org.springframework.stereotype.Component"}

        # --- 解析 steps 对应的 Behavior 信息 ---
        step_infos = self._resolve_steps(scenario, ctx)

        # --- 解析 compensation 对应的 Compensation 类 ---
        comp_classes = ctx.get_compensation_classes_for_scenario(scenario_name) if ctx else []

        # 补充 import
        for info in step_infos:
            imports.add(f"{self.base_package}.service.{info['service_class']}")
            imports.add(f"{self.base_package}.domain.{info['entity_class']}")
        for comp_class in comp_classes:
            imports.add(f"{self.base_package}.compensation.{comp_class}")

        imports_block = "\n".join(f"import {item};" for item in sorted(imports))
        steps_doc = write_doc_block("Steps", scenario.steps)
        compensation_doc = write_doc_block("Compensation", scenario.compensation)
        docs = "".join(part for part in [steps_doc, compensation_doc] if part)

        safe_name = scenario_name.replace("-", "_")
        method_name = lower_camel_case(safe_name)

        # --- 构造注入字段 ---
        fields_block = self._render_fields(step_infos, comp_classes)
        constructor_block = self._render_constructor(class_name, step_infos, comp_classes)

        # --- 方法体 ---
        body_block = self._render_body(scenario, step_infos, comp_classes, ctx)

        return f"""package {self.base_package}.workflow;

{imports_block}

@Component
public class {class_name} {{

{fields_block}
{constructor_block}
{docs}    public void {method_name}({self._resolve_param(step_infos)}) {{
{body_block}
    }}
}}
"""

    # ------------------------------------------------------------------
    # 解析辅助
    # ------------------------------------------------------------------

    def _resolve_steps(
        self,
        scenario: ScenarioModel,
        ctx: "GenerationContext | None",
    ) -> list[dict[str, str]]:
        """
        将 scenario.steps 中每个 behavior 名解析为：
          service_class, service_field, method_name, entity_class, entity_field
        需要 ctx 才能拿到 behavior.target；若 ctx 不可用，则只保留注释占位。
        """
        infos: list[dict[str, str]] = []
        if ctx is None:
            return infos

        for step_name in scenario.steps:
            behavior = ctx.m2.behaviors.get(step_name)
            if behavior is None:
                continue
            entity_class = behavior.target
            service_class = f"{entity_class}Service"
            service_field = lower_camel_case(service_class)
            entity_field = lower_camel_case(entity_class)
            method_name = lower_camel_case(step_name)
            infos.append({
                "step_name": step_name,
                "service_class": service_class,
                "service_field": service_field,
                "method_name": method_name,
                "entity_class": entity_class,
                "entity_field": entity_field,
            })
        return infos

    def _resolve_param(self, step_infos: list[dict[str, str]]) -> str:
        """生成方法参数列表，使用第一个 step 的 entity 类型（多 entity 场景后续扩展）。"""
        if not step_infos:
            return ""
        # 去重，按 entity_class 汇总
        seen: dict[str, str] = {}
        for info in step_infos:
            seen[info["entity_class"]] = info["entity_field"]
        return ", ".join(f"{cls} {field}" for cls, field in seen.items())

    def _render_fields(
        self,
        step_infos: list[dict[str, str]],
        comp_classes: list[str],
    ) -> str:
        lines: list[str] = []
        seen_services: set[str] = set()
        for info in step_infos:
            sc = info["service_class"]
            if sc not in seen_services:
                seen_services.add(sc)
                lines.append(f"    private final {sc} {lower_camel_case(sc)};")
        for comp_class in comp_classes:
            lines.append(f"    private final {comp_class} {lower_camel_case(comp_class)};")
        return "\n".join(lines) if lines else "    // no injected dependencies"

    def _render_constructor(
        self,
        class_name: str,
        step_infos: list[dict[str, str]],
        comp_classes: list[str],
    ) -> str:
        params: list[str] = []
        assignments: list[str] = []

        seen_services: set[str] = set()
        for info in step_infos:
            sc = info["service_class"]
            if sc not in seen_services:
                seen_services.add(sc)
                field = lower_camel_case(sc)
                params.append(f"{sc} {field}")
                assignments.append(f"        this.{field} = {field};")
        for comp_class in comp_classes:
            field = lower_camel_case(comp_class)
            params.append(f"{comp_class} {field}")
            assignments.append(f"        this.{field} = {field};")

        if not params:
            return ""

        param_block = ", ".join(params)
        assign_block = "\n".join(assignments)
        return f"""    public {class_name}({param_block}) {{
{assign_block}
    }}
"""

    def _render_body(
        self,
        scenario: ScenarioModel,
        step_infos: list[dict[str, str]],
        comp_classes: list[str],
        ctx: "GenerationContext | None",
    ) -> str:
        """
        若有 step_infos，生成真实的 try-catch 调用；
        否则退化为注释占位（ctx 不可用时的兼容路径）。
        """
        indent = "        "

        if not step_infos:
            # 兼容路径：ctx 不可用
            lines = ["// TODO: orchestrate scenario steps"]
            for step in scenario.steps:
                lines.append(f"// invoke step: {step}")
            if scenario.compensation:
                lines.append("")
                lines.append("// TODO: compensation chain")
                for item in scenario.compensation:
                    lines.append(f"// compensation step: {item}")
            return "\n".join(f"{indent}{line}" for line in lines)

        # 有 step_infos → 生成真实调用
        has_comp = bool(comp_classes)
        lines: list[str] = []

        if has_comp:
            lines.append(f"{indent}try {{")
            call_indent = indent + "    "
        else:
            call_indent = indent

        # step 调用
        seen_services: set[str] = set()
        for info in step_infos:
            sc = info["service_class"]
            if sc in seen_services:
                continue
            seen_services.add(sc)
            svc_field = info["service_field"]
            method = info["method_name"]
            entity_field = info["entity_field"]
            lines.append(f"{call_indent}{svc_field}.{method}({entity_field});")

        if has_comp:
            lines.append(f"{indent}}} catch (Exception e) {{")
            for comp_class in comp_classes:
                comp_field = lower_camel_case(comp_class)
                # 调用约定：compensate + CompensationKey
                comp_key = comp_class.removesuffix("Compensation")
                lines.append(f"{indent}    {comp_field}.compensate{comp_key}();")
            lines.append(f"{indent}    throw e;")
            lines.append(f"{indent}}}")

        return "\n".join(lines)
