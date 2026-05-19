from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from agent_system.models import BehaviorModel, EntityModel
from agent_system.workers.common import (
    lower_camel_case,
    render_behavior_body,
    resolve_enum_name,
    write_doc_block,
)

if TYPE_CHECKING:
    from agent_system.context import GenerationContext


@dataclass
class BehaviorWorker:
    base_package: str

    # ------------------------------------------------------------------
    # 公共入口：多 Behavior 合并到同一 Service
    # ------------------------------------------------------------------

    def build_service_artifact(
        self,
        behaviors: dict[str, BehaviorModel],
        target_entity_name: str,
        target_entity: EntityModel,
        ctx: "GenerationContext | None" = None,
    ) -> tuple[str, str]:
        """
        将同一 target entity 下的所有 Behavior 合并生成一个 Service 类。

        behaviors: {behavior_name -> BehaviorModel}，所有 behavior.target 相同
        """
        service_name = f"{target_entity_name}Service"
        return (
            f"service/{service_name}.java",
            self.render_service(service_name, behaviors, target_entity_name, target_entity, ctx),
        )

    # ------------------------------------------------------------------
    # 渲染
    # ------------------------------------------------------------------

    def render_service(
        self,
        service_name: str,
        behaviors: dict[str, BehaviorModel],
        target_entity_name: str,
        target_entity: EntityModel,
        ctx: "GenerationContext | None" = None,
    ) -> str:
        imports: set[str] = {
            f"{self.base_package}.entity.{target_entity_name}",
            "org.springframework.stereotype.Service",
            "org.springframework.transaction.annotation.Transactional",
        }

        if target_entity.lifecycle.states and "status" in target_entity.attributes:
            imports.add(
                f"{self.base_package}.entity.{resolve_enum_name(target_entity_name, target_entity)}"
            )

        # 若 entity 有 BigDecimal 字段，precondition 可能生成 compareTo(BigDecimal.X) 需要 import
        if "BigDecimal" in target_entity.attributes.values():
            imports.add("java.math.BigDecimal")

        # 收集所有方法，同时收集额外 import
        methods: list[str] = []
        for behavior_name, behavior in behaviors.items():
            qa = self._resolve_quality_annotations(behavior_name, ctx)
            if qa.retryable:
                imports.add("org.springframework.retry.annotation.Retryable")
            if qa.pre_authorize:
                imports.add("org.springframework.security.access.prepost.PreAuthorize")
            methods.append(self._render_method(behavior_name, behavior, target_entity, qa))

        imports_block = "\n".join(f"import {item};" for item in sorted(imports))
        methods_block = "\n".join(methods)

        return f"""package {self.base_package}.service;

{imports_block}

@Service
public class {service_name} {{

{methods_block}}}
"""

    def _render_method(
        self,
        behavior_name: str,
        behavior: BehaviorModel,
        target_entity: EntityModel,
        qa: "_QualityAnnotations",
    ) -> str:
        method_name = lower_camel_case(behavior_name)
        body_lines = render_behavior_body(behavior, target_entity)
        docs = "".join(
            part
            for part in [
                write_doc_block("Preconditions", behavior.preconditions),
                write_doc_block("Postconditions", behavior.postconditions),
                write_doc_block("Emits", behavior.emits),
            ]
            if part
        )
        annotations = self._render_method_annotations(qa)
        body_block = "\n".join(f"        {line}" for line in body_lines)

        return f"""{docs}{annotations}    public void {method_name}({behavior.target} target) {{
{body_block}
    }}

"""

    # ------------------------------------------------------------------
    # Quality / Security 注解辅助
    # ------------------------------------------------------------------

    class _QualityAnnotations:
        def __init__(self) -> None:
            self.transactional_timeout: int | None = None
            self.retryable: int | None = None
            self.pre_authorize: str | None = None

    def _resolve_quality_annotations(
        self,
        behavior_name: str,
        ctx: "GenerationContext | None",
    ) -> "_QualityAnnotations":
        qa = self._QualityAnnotations()
        if ctx is None:
            return qa

        quality = ctx.get_quality(behavior_name)
        if quality:
            timeout_sec = ctx.parse_timeout_seconds(behavior_name)
            if timeout_sec is not None:
                qa.transactional_timeout = timeout_sec
            if quality.retry and quality.retry > 0:
                qa.retryable = quality.retry

        actors = ctx.get_actors_for_behavior(behavior_name)
        if actors:
            authority_list = ", ".join(f"'{a}'" for a in actors)
            qa.pre_authorize = f"hasAnyAuthority({authority_list})"

        return qa

    def _render_method_annotations(self, qa: "_QualityAnnotations") -> str:
        lines: list[str] = []
        if qa.pre_authorize:
            lines.append(f'    @PreAuthorize("{qa.pre_authorize}")')
        if qa.retryable is not None:
            lines.append(f"    @Retryable(maxAttempts = {qa.retryable})")
        if qa.transactional_timeout is not None:
            lines.append(f"    @Transactional(timeout = {qa.transactional_timeout})")
        else:
            lines.append("    @Transactional")
        return "\n".join(lines) + "\n" if lines else ""
