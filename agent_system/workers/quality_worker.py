from __future__ import annotations

from dataclasses import dataclass

from agent_system.models import QualityConstraintModel
from agent_system.workers.common import lower_camel_case


@dataclass
class QualityWorker:
    base_package: str

    def build_quality_artifact(
        self,
        quality_name: str,
        quality: QualityConstraintModel,
    ) -> tuple[str, str]:
        class_name = f"{quality_name}QualityProfile"
        return (
            f"quality/{class_name}.java",
            self.render_quality(class_name, quality_name, quality),
        )

    def render_quality(
        self,
        class_name: str,
        quality_name: str,
        quality: QualityConstraintModel,
    ) -> str:
        lines = [
            f'public static final String TARGET = "{quality_name}";',
            f'public static final String TIMEOUT = "{quality.timeout or ""}";',
            f"public static final int RETRY = {quality.retry if quality.retry is not None else 0};",
            f"public static final boolean IDEMPOTENT = {str(bool(quality.idempotent)).lower()};",
            f"public static final boolean AUDIT = {str(bool(quality.audit)).lower()};",
        ]
        fields_block = "\n".join(f"    {line}" for line in lines)
        method_name = lower_camel_case(f"describe{quality_name}")

        return f"""package {self.base_package}.quality;

public final class {class_name} {{

{fields_block}

    private {class_name}() {{
    }}

    public static String {method_name}() {{
        return "timeout=" + TIMEOUT + ", retry=" + RETRY + ", idempotent=" + IDEMPOTENT + ", audit=" + AUDIT;
    }}
}}
"""
