# OntoAgent

> CLI 工具：输入领域 YAML，输出可直接运行的 Spring Boot 项目。
> 80% 业务逻辑由规则引擎硬翻译，20% 由 LLM 基于结构化字段推断补全。

---

## 核心定位

OntoAgent 不是模板复制器，也不是纯 LLM 代码生成器。它是一个**确定性规则翻译引擎**：

1. **规则引擎翻译**：DSL 中的 `preconditions`、`postconditions`、`expression`、`constraints` 由确定性代码直接翻译为完整 Java 业务逻辑。
2. **LLM 推断补全**：系统自动将行为名、pre/post 条件、事件等结构化字段组装为语义化 TODO，LLM 据此推断并补全业务逻辑。`custom_logic` 为可选增强字段。
3. **零业务硬编码**：系统内部不出现任何具体业务名词，所有类名/方法名/字段名 100% 来自 DSL。
4. **编译即真理**：无论是否启用 LLM，生成的工程必须 100% 通过 `mvn clean compile`。

---

## 适用场景

- 领域模型相对清晰，需要快速从 YAML 定义跳转到可运行工程
- 团队内部统一建模规范，减少手写 Service 层的重复劳动
- 需要生成具备前置条件校验、状态转换、权限控制、补偿链、重试容错的完整骨架

**不适用**：需要可视化建模界面的场景、多技术栈（Go/Python）生成、纯 LLM 驱动的任意代码生成。

---

## 生成深度说明

输入以下 DSL（无需 `custom_logic`，LLM 也能从结构化字段推断业务逻辑）：

```yaml
# dsl/m1.yaml
entities:
  Order:
    attributes:
      id: Long
      status: OrderStatus
      totalAmount: BigDecimal
    lifecycle:
      states: [DRAFT, PAID]
    constraints:
      - totalAmount >= 0

# dsl/m2.yaml
behaviors:
  PayOrder:
    target: Order
    preconditions:
      - status == DRAFT
    postconditions:
      - status == PAID
    emits:
      - OrderPaidEvent
```

生成结果中的 `OrderService.payOrder(...)` 方法体：

```java
public void payOrder(Order order) {
    // --- 规则引擎翻译：preconditions ---
    if (order == null) {
        throw new IllegalArgumentException("order must not be null");
    }
    if (!order.getStatus().equals(OrderStatus.DRAFT)) {
        throw new IllegalStateException("status must be DRAFT");
    }

    // --- 自动组装 TODO（从行为名 + pre/post + emits）→ LLM 补全 ---
    // TODO: Execute PayOrder logic. Pre: order.status == DRAFT. 
    // Post: order.status = PAID. Publish OrderPaidEvent.
    // [LLM 依据此 TODO + 全局领域上下文生成：支付处理、状态变更等代码]

    // --- 规则引擎翻译：postconditions ---
    order.setStatus(OrderStatus.PAID);
}
```

**关键**：无论 `custom_logic` 是否存在，骨架代码始终可编译。LLM 在骨架上增强逻辑丰满度。若用户额外提供了 `custom_logic: "调用支付网关..."`，则该字段直接作为 TODO 指令（优先级高于自动组装）。

---

## 快速开始

### 环境要求

- Python 3.13+
- JDK 17
- Maven 3.6+（`mvn` 需在 PATH 中）

### 安装

```bash
pip install -r requirements.txt
```

配置 LLM（可选，用于补全业务逻辑；无 LLM 时骨架仍可编译）：

```bash
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY
```

### 运行

**预览任务分解**（不生成代码）：

```bash
python -m agent_system.cli plan --dsl-dir dsl
```

**生成骨架**（跳过 LLM，纯规则翻译）：

```bash
python -m agent_system.cli generate --dsl-dir dsl --output-dir generated/app
```

**完整生成**（规则翻译 + LLM 补全 + 编译验证）：

```bash
python -m agent_system.cli graph --dsl-dir dsl --output-dir generated/app --verify
```

命令说明：

| 命令 | 作用 | LLM 参与 | Maven 编译 |
|---|---|---|---|
| `plan` | 预览 DSL 分解为哪些生成任务 | 否 | 否 |
| `generate` | 仅规则翻译生成骨架 | 否 | 可选 `--verify` |
| `graph` | 完整流水线：规则翻译 → LLM 补全 → 编译验证 → 错误自愈 | 是 | 是 |

---

## M1~M7 领域模型

系统从 7 个维度读取领域知识：

| 模型 | 维度 | 生成产物 | 翻译方式 |
|---|---|---|---|
| **M1** | 实体、属性、状态、约束 | `@Entity` + `Enum` + `Repository` | 规则引擎 |
| **M2** | 行为、前置条件、后置条件、事件 | `Service` 方法 | 规则引擎 + LLM（从结构化字段推断） |
| **M3** | 规则计算表达式 | `Rule.evaluate(...)` | 规则引擎 |
| **M4** | 场景流程与补偿链 | `Orchestrator` + `Controller` | 规则引擎 |
| **M5** | 角色与权限 | `@PreAuthorize` 注解 | 规则引擎 |
| **M6** | 异常恢复补偿 | `Compensation` 类 | 规则引擎 |
| **M7** | 超时、重试、幂等 | `@Retryable` + 配置 | 规则引擎 |

**无 LLM 时**：M1/M2/M3/M4/M5/M6/M7 均能独立生成完整骨架代码并编译通过。

---

## 核心特性

- **混合生成**：`preconditions`/`postconditions`/`expression` 由确定性规则翻译；结构化字段自动组装为 TODO 后由 LLM 推断补全
- **零业务硬编码**：Python 代码库中不出现任何具体业务名词
- **编译自愈**：`mvn compile` 失败时自动解析错误、调用 LLM 修复、重试（最多 3 次）
- **LLM 可降级**：无 API Key 时自动退化为纯骨架生成，工程仍能编译通过
- **跨模型协同**：自动将 M5 权限映射为 `@PreAuthorize`，将 M7 质量约束映射为 `@Retryable`
- **LangGraph 编排**：Planner → Workers → Integration → Verification 的状态机流水线

---

## 目录结构

```text
OntoAgent/
├── agent_system/          # Python 生成器引擎
│   ├── cli.py             # CLI 入口
│   ├── dsl_loader.py      # DSL 解析
│   ├── planner.py         # 任务 DAG 构建
│   ├── graph_runner.py    # LangGraph 流水线
│   ├── graph_nodes.py     # 图节点实现
│   ├── task_dispatcher.py # Worker 调度
│   ├── workers/           # 各类型生成 Worker
│   │   ├── entity_worker.py
│   │   ├── behavior_worker.py
│   │   ├── rule_worker.py
│   │   ├── scenario_worker.py
│   │   ├── expr_translator.py   # DSL → Java 规则翻译引擎
│   │   ├── llm_logic_worker.py  # LLM 基于结构化字段推断补全业务逻辑
│   │   └── self_healing_worker.py
│   └── ...
├── dsl/                   # DSL 输入目录（示例）
│   ├── m1.yaml            # 实体定义
│   ├── m2.yaml            # 行为定义
│   └── m3.yaml ~ m7.yaml
├── generated/             # 生成结果输出目录
├── docs/
│   ├── requirements.md    # 需求文档（本文档的设计依据）
│   └── ...
├── requirements.txt
└── README.md
```

---

## 设计约束

1. **规则先行，LLM 增强**：能用规则翻译的绝不调用 LLM；LLM 基于结构化上下文推断补全
2. **编译即真理**：任何提交必须保证 `mvn clean compile` 通过
3. **通用性优先**：先保证任意领域词汇都能生成正确结构，再追求复杂特性
4. **单栈聚焦**：当前只输出 Java Spring Boot，不扩展多技术栈

---

## 许可证

MIT
