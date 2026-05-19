from __future__ import annotations

from dataclasses import dataclass

from agent_system.models import RuleModel
from agent_system.workers.common import java_default_value, normalize_java_type, write_doc_block
from agent_system.workers.expr_translator import translate_rule_expression


@dataclass
class RuleWorker:
    base_package: str

    def build_rule_artifact(self, rule_name: str, rule: RuleModel) -> tuple[str, str]:
        safe_name = rule_name.replace("-", "_")
        return (f"service/{safe_name}.java", self.render_rule(rule_name, rule))

    def render_rule(self, rule_name: str, rule: RuleModel) -> str:
        safe_name = rule_name.replace("-", "_")
        output_type = normalize_java_type(rule.output)
        imports: set[str] = {
            f"{self.base_package}.entity.{rule.input}",
            "org.springframework.stereotype.Component",
        }
        if output_type == "BigDecimal":
            imports.add("java.math.BigDecimal")

        imports_block = "\n".join(f"import {item};" for item in sorted(imports))
        expression_doc = write_doc_block("Expression", [rule.expression])

        # --- 尝试翻译 DSL 表达式为 Java ---
        translated = translate_rule_expression(
            rule.expression,
            output_type=output_type,
            input_var="input",
        )

        if translated:
            return_stmt = f"return {translated};"
            body = f"        {return_stmt}"
        else:
            default_value = java_default_value(output_type)
            body = (
                f"        // TODO: translate and execute rule expression\n"
                f"        return {default_value};"
            )

        return f"""package {self.base_package}.service;

{imports_block}

@Component
public class {safe_name} {{

{expression_doc}    public {output_type} evaluate({rule.input} input) {{
        if (input == null) {{
            throw new IllegalArgumentException("input must not be null");
        }}

{body}
    }}
}}
"""
