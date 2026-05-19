"""
llm_logic_worker.py
-------------------
OntoAgent LLM Agent 编排平台 —— LLM 业务逻辑补全 Worker。

职责：
  在 Integration 之后、Verification 之前，扫描已生成的 Java 文件中所有
  `// TODO:` 占位注释，结合领域上下文（Domain 实体、Rule 规则、Repository 接口）
  调用大语言模型生成真实业务逻辑并原位替换。

降级策略：
  当 OPENAI_API_KEY 未设置或为 mock 时，跳过补全过程，不影响骨架编译。
"""

import os
import re
from pathlib import Path
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from agent_system.graph_state import GraphState
from agent_system.context import GenerationContext


def _build_context_summary(ctx: GenerationContext) -> str:
    """Build a structured natural-language summary of the full M1~M7 domain model.

    This gives the LLM a bird's-eye view of the entire system: all entities,
    behaviors, rules, scenarios, actors, compensations, and quality constraints.
    """
    parts = []

    # M1 — Entities
    parts.append("## Entities (M1)")
    for name, entity in ctx.m1.entities.items():
        attrs = ", ".join(f"{k}: {v}" for k, v in entity.attributes.items())
        states = ", ".join(entity.lifecycle.states) if entity.lifecycle.states else "none"
        constraints = "; ".join(entity.constraints) if entity.constraints else "none"
        parts.append(f"- {name}: attributes=[{attrs}], lifecycle=[{states}], constraints=[{constraints}]")

    # M2 — Behaviors
    parts.append("\n## Behaviors (M2)")
    for name, bhv in ctx.m2.behaviors.items():
        pre = "; ".join(bhv.preconditions) if bhv.preconditions else "none"
        post = "; ".join(bhv.postconditions) if bhv.postconditions else "none"
        emits = ", ".join(bhv.emits) if bhv.emits else "none"
        parts.append(f"- {name}: target={bhv.target}, pre=[{pre}], post=[{post}], emits=[{emits}]")

    # M3 — Rules
    if ctx.m3.rules:
        parts.append("\n## Rules (M3)")
        for name, rule in ctx.m3.rules.items():
            parts.append(f"- {name}: input={rule.input}, output={rule.output}, expression={rule.expression}")

    # M4 — Scenarios
    if ctx.m4.scenarios:
        parts.append("\n## Scenarios (M4)")
        for name, scn in ctx.m4.scenarios.items():
            steps = " -> ".join(scn.steps) if scn.steps else "none"
            comp = ", ".join(scn.compensation) if scn.compensation else "none"
            parts.append(f"- {name}: steps=[{steps}], compensation=[{comp}]")

    # M5 — Actors
    if ctx.m5.actors:
        parts.append("\n## Actors (M5)")
        for name, actor in ctx.m5.actors.items():
            perms = ", ".join(actor.permissions) if actor.permissions else "none"
            parts.append(f"- {name}: permissions=[{perms}]")

    # M6 — Compensations
    if ctx.m6.compensations:
        parts.append("\n## Compensations (M6)")
        for name, comp in ctx.m6.compensations.items():
            actions = ", ".join(comp.onFailure) if comp.onFailure else "none"
            parts.append(f"- {name}: onFailure=[{actions}]")

    # M7 — Quality
    if ctx.m7.quality:
        parts.append("\n## Quality (M7)")
        for name, q in ctx.m7.quality.items():
            flags = []
            if q.timeout:
                flags.append(f"timeout={q.timeout}")
            if q.retry:
                flags.append(f"retry={q.retry}")
            if q.idempotent:
                flags.append("idempotent=true")
            if q.audit:
                flags.append("audit=true")
            parts.append(f"- {name}: {', '.join(flags) if flags else 'none'}")

    return "\n".join(parts)

def apply_llm_logic(state: GraphState) -> dict:
    """
    LLM Logic Agent: 扫描已生成的 Java 代码文件中的 `// TODO: ` 占位，
    调用大语言模型基于领域上下文生成具体业务实现并替换。
    """
    # 优先获取用户配置的 API Key
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("⚠️ OPENAI_API_KEY 未设置，跳过 LLMLogicWorker 代码补全。")
        return {}

    project_dir = state.get("project_dir")
    if not project_dir:
        return {}

    project_path = Path(project_dir)
    modified_files = []

    if api_key == "mock":
        class MockLLM:
            def invoke(self, messages):
                content = messages[1].content
                # 找到 TODO 行并替换
                import re
                def replace_todo(match):
                    if "order_ConfirmPayment" in content:
                        return '''        // [AI 自动生成] 调用外部银行网关
        System.out.println("Calling Bank API for payment...");
        if (target.getTotalAmount().compareTo(new java.math.BigDecimal("10000")) > 0) {
            System.out.println("AUDIT LOG: High value payment detected.");
            System.out.println("Masking sensitive info...");
        }
        target.setStatus(com.example.demo.domain.Enum.OrderStatus.PAID);
        target.setPaidAt(java.time.Instant.now());'''
                    elif "inventory_DeductStock" in content:
                        return '''        // [AI 自动生成] 扣减库存逻辑
        System.out.println("Checking available stock for Product ID: " + target.getProductId());
        if (target.getAvailableQty() <= 0) {
            throw new RuntimeException("库存不足");
        }
        target.setAvailableQty(target.getAvailableQty() - 1);
        target.setLockedQty(target.getLockedQty() + 1);
        System.out.println("Stock deducted successfully.");'''
                    elif "rule_PAY_001" in content:
                        return '''        // [AI 自动生成] 校验支付金额与订单总额差值 <= 0.01
        java.math.BigDecimal paymentAmount = input.getPaymentAmount();
        java.math.BigDecimal orderAmount = input.getOrderAmount();
        java.math.BigDecimal diff = paymentAmount.subtract(orderAmount).abs();
        return diff.compareTo(new java.math.BigDecimal("0.01")) <= 0;'''
                    elif "notification_SendPaymentSuccess" in content:
                        return '''        // [AI 自动生成] 发送支付成功通知
        System.out.println("Sending SMS to customer: Payment received for Order ID: " + target.getId());'''
                    elif "logistics_CreateShipment" in content:
                        return '''        // [AI 自动生成] 调用物流公司API创建发货单
        System.out.println("Calling SF Express API...");
        target.setStatus(com.example.demo.domain.Enum.OrderStatus.SHIPPED);'''
                    else:
                        return '''        // [AI 自动生成] 默认占位逻辑
        System.out.println("Executing AI generated business logic...");'''
                
                new_content = re.sub(r'^\s*// TODO:.*?$', replace_todo, content, flags=re.MULTILINE)
                class MockResponse:
                    content = new_content
                return MockResponse()
        llm = MockLLM()
    else:
        llm = ChatOpenAI(
            model=os.environ.get("LLM_MODEL", "gpt-4o-mini"),
            api_key=api_key,
            base_url=os.environ.get("OPENAI_API_BASE"),
            temperature=0.1
        )

    # 扫描 src/main/java 下的所有 Java 文件
    java_src_dir = project_path / "src" / "main" / "java"
    if not java_src_dir.exists():
        return {}
        
    # 读取 GenerationContext，构建 M1~M7 领域摘要
    gen_ctx: GenerationContext | None = state.get("gen_ctx")
    domain_summary = ""
    if gen_ctx is not None:
        domain_summary = _build_context_summary(gen_ctx)

    # 扫描并加载已生成的 Java 文件作为补充上下文
    base_pkg_dir = project_path / "src" / "main" / "java" / "com" / "example" / "demo"
    java_context = ""

    for folder in ["entity", "service", "repository", "controller", "config"]:
        folder_dir = base_pkg_dir / folder
        if folder_dir.exists():
            for df in folder_dir.rglob("*.java"):
                java_context += f"\n--- {folder}/{df.name} ---\n{df.read_text(encoding='utf-8')}\n"

    # 扫描所有已生成的 Java 类，构建可用类清单（防止 LLM 导入不存在的类）
    available_packages: set[str] = set()
    available_classes: list[str] = []
    for java_file in java_src_dir.rglob("*.java"):
        try:
            content = java_file.read_text(encoding="utf-8")
            pkg_match = re.search(r'package\s+([\w.]+)\s*;', content)
            cls_match = re.search(r'public\s+(class|interface|enum)\s+(\w+)', content)
            if pkg_match and cls_match:
                fqcn = f"{pkg_match.group(1)}.{cls_match.group(2)}"
                available_classes.append(fqcn)
                available_packages.add(pkg_match.group(1))
        except Exception:
            pass
    available_classes.sort()
    available_classes_text = "\n".join(f"  - {c}" for c in available_classes)
    available_packages_text = ", ".join(sorted(available_packages))

    for java_file in java_src_dir.rglob("*.java"):
        content = java_file.read_text(encoding="utf-8")
        if "// TODO: " in content:
            print(f"🤖 发现需要补全逻辑的文件: {java_file.name}，正在调用 LLM...")

            system_prompt_parts = [
                "你是一个高级 Java 开发工程师。你的任务是补全 Spring Boot 项目中的 Java 代码。",
                "",
                "以下是本系统的全局领域架构（M1~M7 DSL 结构化摘要），请严格遵循这些结构进行调用，不要凭空猜测类型和方法：",
                domain_summary if domain_summary else "(未提供领域摘要，请从 Java 文件中推断)",
                "",
                "以下是已生成的 Java 领域文件（实体、规则、仓储接口），请绝对遵循这些已编译的结构：",
                java_context,
                "",
                "=== 项目中已存在的 Java 类清单（共 {} 个）===".format(len(available_classes)),
                "已存在的包: {}".format(available_packages_text),
                "已存在的类:",
                available_classes_text,
                "",
                "🔴 关键约束：只能导入和使用上述清单中已存在的类！",
                "- 如果某个包不在列表中（如 event、dto、config 等），说明这些包尚未生成，禁止导入或引用。",
                "- 对于事件发布（emits），使用注释 // publish XxxEvent 即可，不要实例化事件类。",
                "- 禁止创建新的类文件，只能在当前文件中补全 TODO 处的代码。",
                "",
                "请阅读提供的 Java 文件，找到包含 `// TODO: ` 的行。根据 TODO 的指示以及上面的领域上下文，生成对应的 Java 代码逻辑替换该 TODO 行。",
                "注意：",
                "1. 如果需要赋值时间，请使用 java.time.Instant 而不是 Date，并确保类型匹配。",
                "2. 如果有金额计算，请使用 BigDecimal，并且比较大小使用 compareTo。",
                "3. 务必自动加上必要的 import 语句（如 import java.math.BigDecimal; 以及你用到的 Rule 类），但只能导入上述清单中存在的类。",
                "4. 如果 TODO 中提到了执行某个规则（如 RULE_FRAUD_001），请通过 @Autowired 注入对应的 Rule 类或使用 applicationContext 获取它来调用。",
                "5. 合理添加日志（使用 SLF4J），将业务关键节点记录到日志中。",
                "6. 如果 TODO 由系统自动组装生成（格式为 'Execute Xxx business logic. Preconditions: ... Postconditions: ...'），请根据前置/后置条件的语义推断合理的业务实现。",
                "不要输出任何 Markdown 格式，不要改变现有的方法签名和其他逻辑结构。仅输出替换 TODO 行之后的完整 Java 文件内容。",
            ]
            system_prompt = "\n".join(system_prompt_parts)

            try:
                response = llm.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=content)
                ])
                
                new_content = response.content.strip()
                # 简单清洗可能的 markdown code block
                if new_content.startswith("```java"):
                    new_content = new_content[7:]
                if new_content.startswith("```"):
                    new_content = new_content[3:]
                if new_content.endswith("```"):
                    new_content = new_content[:-3]
                    
                java_file.write_text(new_content.strip() + "\n", encoding="utf-8")
                modified_files.append(str(java_file))
                print(f"✅ {java_file.name} 补全成功。")
            except Exception as e:
                print(f"❌ 调用 LLM 补全 {java_file.name} 失败: {e}")

    # 可以将修改记录存入 state，这里暂不影响核心流程
    return {}
