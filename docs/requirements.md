# OntoAgent 需求文档（v2.0）

> 本文档替代旧版 `Requiement.md`，基于以下确认重新梳理：
> - **生成模式**：混合模式（规则引擎自动翻译 + LLM 从结构化 DSL 字段推断并补全业务逻辑）
> - **目标用户**：内部提效工具，CLI 驱动
> - **通用性底线**：先聚焦 Java Spring Boot，领域词汇完全通用
> - **核心痛点**：消除代码中一切业务硬编码；让生成结果从"骨架"进化为"真实可运行代码"

---

## 1. 项目定位

**OntoAgent** 是一个面向开发团队的内部 CLI 工具。

它接收结构化的领域模型定义（M1~M7 DSL YAML），通过**确定性规则引擎**将 DSL 中的条件、状态转换、计算表达式翻译成完整的 Java 业务逻辑，同时将结构化字段（行为名、前置/后置条件、事件、跨模型上下文）自动组装为语义化 TODO，交由 LLM 推断并补全业务逻辑。

最终输出：一个**不依赖 LLM 也能编译运行**、具备真实业务逻辑的 Spring Boot 3 工程。

### 1.1 一句话描述

> 输入领域 YAML → 输出可直接运行的 Spring Boot 项目。
> 其中 80% 的业务逻辑由规则引擎硬翻译，20% 由 LLM 基于结构化字段推断补全。

### 1.2 非目标（明确不做）

| 不做的事 | 原因 |
|---|---|
| 可视化 DSL 编辑器 | 内部工具，YAML 手写足够 |
| 多技术栈输出（Go/Python） | 先在一个栈上证明可行性 |
| SaaS / 多租户 / 权限体系 | 不是产品，是工具 |
| LLM 生成全部业务逻辑 | 成本高、不稳定、不可审计；LLM 只处理无法规则化的黑盒 |
| 运行时自动部署 | 只负责代码生成，部署由 CI/CD 接管 |

---

## 2. 核心原则

### 原则一：零业务硬编码

Python 代码库中**不得出现任何具体业务名词**（如 Order、Book、Patient）。

- 所有类名、方法名、字段名必须来自 DSL 输入
- 所有逻辑判断条件必须来自 DSL 中的表达式
- Worker 模板中只能出现通用占位符，如 `{entity_name}`、`{behavior_name}`
- 违反此原则视为架构级缺陷

### 原则二：规则先行，LLM 兜底

| DSL 字段 | 翻译方式 | 说明 |
|---|---|---|
| `preconditions` | **规则引擎** | DSL 表达式 → Java 条件校验代码 |
| `postconditions` | **规则引擎** | DSL 表达式 → Java 赋值/校验代码 |
| `expression` | **规则引擎** | DSL 表达式 → Java 计算代码 |
| `constraints` | **规则引擎** | DSL 表达式 → Java 校验代码 |
| `lifecycle.states` | **规则引擎** | 生成 Enum 定义 |
| 结构化字段（行为名、pre/post、emits、跨模型上下文） | **自动组装 → LLM** | 无 `custom_logic` 时，系统自动将结构化字段组装为语义化 TODO，LLM 据此推断业务逻辑 |
| `custom_logic` | **LLM** | 当此字段存在时直接作为 TODO 指令，优先级高于自动组装 |
| `description` | **LLM 上下文** | 作为 LLM 的参考信息，不直接翻译 |

**关键约束**：无论 `custom_logic` 是否为空，生成的 Java 骨架代码必须能**独立编译通过**（`mvn clean compile`）。LLM 在骨架之上增强逻辑丰满度，而非保证骨架的正确性。

### 原则三：编译即真理

生成代码必须通过 `mvn clean compile`。
编译失败是最高优先级缺陷，必须立即修复。

---

## 3. DSL 规范（M1~M7）

每个模型的字段分为两类：
- **结构化字段**：规则引擎可直接翻译为 Java 代码
- **描述性字段**：仅用于 LLM 上下文或人类阅读

### 3.1 M1 对象模型

```yaml
entities:
  Order:                          # {entity_name} — 来自 DSL
    attributes:
      id: Long                    # 规则翻译为 private Long id; + Getter/Setter
      status: OrderStatus         # 规则翻译为 Enum 引用
      totalAmount: BigDecimal     # 规则翻译为 BigDecimal
    lifecycle:
      states:
        - DRAFT                   # 规则翻译为 Enum 常量
        - PAID
    constraints:
      - totalAmount >= 0          # 规则翻译为校验逻辑（如 Bean Validation 或 Service 层校验）
```

**生成产物**：
- `@Entity` 类（含 JPA 注解）
- `status` 对应的 `Enum` 类
- 基础 Getter/Setter（或 Lombok `@Data`）
- `constraints` 翻译为 `javax.validation` 注解或 Service 层前置校验

### 3.2 M2 行为模型

```yaml
behaviors:
  PayOrder:                       # {behavior_name} — 来自 DSL
    target: Order                 # 规则翻译为 Service 方法参数类型
    preconditions:                # 规则翻译为方法开头的条件校验
      - status == DRAFT           # → if (!order.getStatus().equals(OrderStatus.DRAFT)) throw ...
    postconditions:               # 规则翻译为方法结尾的状态赋值/校验
      - status == PAID            # → order.setStatus(OrderStatus.PAID);
    emits:
      - OrderPaidEvent            # 规则翻译为事件发布占位/接口调用
    custom_logic: "调用支付网关完成扣款，更新订单状态并记录支付流水"
                                  # ↑ 可选字段：存在时直接作为 LLM 指令；
                                  #   不存在时系统自动从行为名 + pre/post + emits 组装 TODO
    description: "用户支付订单"
                                  # ↑ 仅作为 LLM 上下文参考，不直接翻译
```

**生成产物**：
- `OrderService.java` 中的 `payOrder(Order order)` 方法
- 方法体内：
  1. `preconditions` → 前置条件校验代码（规则翻译）
  2. `postconditions` → 后置状态赋值代码（规则翻译）
  3. TODO 占位 → 若 `custom_logic` 存在则直接使用；否则从行为名 + pre/post + emits + 跨模型上下文自动组装
  4. LLM 补全 → 读取 TODO + 全局领域上下文，生成核心业务逻辑
  5. `emits` → 事件发布代码（规则翻译为注释或接口调用）

**关键约束**：
- 无论 `custom_logic` 是否为空，LLM 补全后的代码必须**兼容**已有的 pre/post 条件上下文
- 无 LLM 时，骨架代码（仅 pre/post + 事件注释）必须能独立编译通过

### 3.3 M3 规则模型

```yaml
rules:
  DiscountRule:
    input: Order
    output: BigDecimal
    expression: "order.totalAmount > 100 ? order.totalAmount * 0.1 : 0"
                                  # ↑ 规则翻译为完整的 Java 三目运算
```

**生成产物**：
- `DiscountRule.java`
- `evaluate(Order order)` 方法，方法体内是完整的 Java 表达式计算
- 无 `// TODO`，无 LLM 参与

### 3.4 M4 场景模型

```yaml
scenarios:
  OrderFlow:
    steps:
      - PayOrder                  # 规则翻译为 Service 方法调用链
      - DeductStock
    compensation:                 # 规则翻译为 try-catch 补偿链
      - RefundPayment
      - RestoreStock
```

**生成产物**：
- `OrderFlowOrchestrator.java`
- `execute()` 方法，按顺序调用各 Step 的 Service 方法
- `try-catch` 包裹，异常时按 `compensation` 逆序调用

### 3.5 M5 主体/权限模型

```yaml
actors:
  Customer:
    permissions:
      - PayOrder                  # 规则翻译为 Spring Security 权限常量
      - ViewOrder
```

**生成产物**：
- `CustomerPermissions.java`（权限常量类）
- Service 方法上的 `@PreAuthorize("hasAuthority('PayOrder')")`（由规则引擎根据 M2+M5 协同生成）

### 3.6 M6 补偿模型

```yaml
compensations:
  PayOrder:
    onFailure:
      - RefundPayment            # 规则翻译为补偿方法调用
      - RestoreOrderState
```

**生成产物**：
- `PayOrderCompensation.java`
- 补偿方法骨架，内含规则翻译的调用链

### 3.7 M7 质量约束模型

```yaml
quality:
  PayOrder:
    timeout: 3s                   # 规则翻译为 @TimeLimiter 或方法级超时配置
    retry: 3                      # 规则翻译为 @Retryable(maxAttempts = 3)
    idempotent: true              # 规则翻译为幂等校验代码或注解
    audit: true                   # 规则翻译为审计日志切入
```

**生成产物**：
- `PayOrderQualityProfile.java`（质量元数据配置）
- Service 方法上的 Spring Retry / Resilience4j 注解（规则翻译）

---

## 4. 技术架构

### 4.1 核心流水线

```text
DSL YAMLs (M1~M7)
  → DSL Loader（解析 + 校验）
  → Planner（构建任务 DAG，校验跨模型引用一致性）
  → Static Analysis（空指针安全、循环依赖预检）
  → Worker 层（按任务类型分发）
      ├── Entity Worker（规则翻译）
      ├── Repository Worker（规则翻译）
      ├── Behavior Worker（规则翻译 + 自动组装 TODO + LLM 补全）
      ├── Rule Worker（规则翻译）
      ├── Scenario Worker（规则翻译）
      ├── Actor Worker（规则翻译）
      ├── Compensation Worker（规则翻译）
      └── Quality Worker（规则翻译）
  → Integration Service（组装 Spring Boot 工程）
  → Verification Service（mvn clean compile）
  → Self-Healing（编译失败时：解析错误 → 定位文件 → LLM 修复 → 重试，最多 3 次）
```

### 4.2 LLM 介入点

| 介入时机 | 触发条件 | 输入 | 输出 |
|---|---|---|---|
| LLM Logic Worker | TODO 占位存在（来自 `custom_logic` 或自动组装） | 完整 DSL 上下文（M1~M7 结构化摘要 + 已生成的 domain/rule/repository Java 文件）+ 骨架代码 | 替换 `// TODO` 为真实 Java 代码 |
| Self-Healing Worker | `mvn compile` 返回非 0 | 编译错误日志 + 报错的 `.java` 文件内容 | 修复后的 Java 代码 |

**LLM 失败降级**：
- 如果 `OPENAI_API_KEY` 未设置或 LLM 调用失败，所有 `// TODO`（无论来自 `custom_logic` 还是自动组装）保留原样
- 系统必须保证：**即使没有 LLM，生成的工程也能编译通过**

### 4.3 技术选型

| 层级 | 选型 | 说明 |
|---|---|---|
| 运行环境 | Python 3.13+ | 生成器引擎 |
| Agent 编排 | LangGraph + LangChain | 状态机与 LLM 调用编排 |
| LLM 接口 | OpenAI API / 兼容接口 | 通过 `langchain-openai` 统一调用 |
| DSL 解析 | Pydantic + PyYAML | 结构化校验 |
| 表达式翻译 | 自研规则引擎 (`expr_translator.py`) | DSL 表达式 → Java 表达式 |
| 目标语言 | Java 17 | 生成代码运行环境 |
| 目标框架 | Spring Boot 3.3.x | Web + Data JPA |
| 构建工具 | Maven 3.6+ | 编译验证 |
| 代码简化 | Lombok | 减少 Getter/Setter 样板 |
| 质量增强 | Spring Retry / Resilience4j | M7 规则翻译的目标注解 |

---

## 5. 成功标准

### 5.1 功能性标准

- [ ] 输入任意领域词汇（如 `Book`/`BorrowBook`、`Inventory`/`CheckInStock`），生成的代码结构完全一致
- [ ] `preconditions` / `postconditions` / `expression` / `constraints` 100% 由规则引擎翻译，不依赖 LLM
- [ ] TODO 占位要么来自 `custom_logic`（用户显式提供），要么从结构化字段自动组装（行为名 + pre/post + emits + 跨模型上下文）
- [ ] 无 LLM 时，生成的 Spring Boot 工程 `mvn clean compile` 100% 通过（骨架模式）
- [ ] 有 LLM 时，LLM 依据 TODO + 全局领域上下文补全业务逻辑，补全后仍能编译通过
- [ ] Self-Healing 循环最多重试 3 次，修复失败后优雅降级（保留 `// TODO`）

### 5.2 工程性标准

- [ ] Python 代码库中零业务硬编码（可通过静态扫描 `Order`、`Book`、`Patient` 等具体名词验证）
- [ ] 核心模块（`expr_translator`、`planner`、`task_dispatcher`）具备 pytest 单元测试覆盖
- [ ] 所有代码格式化通过 `black`，类型检查通过 `mypy --strict`
- [ ] `requirements.txt` 精确声明所有顶层依赖，`requirements-dev.txt` 声明开发依赖
- [ ] `.gitignore` 正确排除 `__pycache__`、`.env`、编译产物

### 5.3 DSL 一致性标准

- [ ] M2 `Behavior.target` 必须存在于 M1 `entities`
- [ ] M3 `Rule.input` 必须存在于 M1 `entities`
- [ ] M4 `Scenario.steps` 必须存在于 M2 `behaviors`
- [ ] M5 `Actor.permissions` 必须存在于 M2 `behaviors` 或 M3 `rules`
- [ ] M6 `Compensation` 键必须存在于 M2 `behaviors`
- [ ] M7 `Quality` 键必须存在于 M2 `behaviors`

---

## 6. 演进路线

### v2.0（当前目标）
- 重写需求文档与 README
- 实现混合生成模式：规则翻译全部表达式，LLM 基于结构化字段推断补全业务逻辑
- 消除代码库中一切业务硬编码
- 补齐 pytest 单元测试
- 引入 Lombok 简化生成代码

### v2.1（后续）
- 持久化 LangGraph Checkpoint（SQLite），支持断点续跑
- 优化 Self-Healing 错误解析准确率
- 增加 Verification Agent 的 JUnit 测试骨架生成能力

### v2.2（远期）
- 支持多 LLM Provider（Claude、本地 Ollama）
- 支持多模块聚合工程结构
- 支持复杂泛型、集合关系映射等高级 JPA 特性

---

## 7. 关键术语表

| 术语 | 定义 |
|---|---|
| **规则翻译** | 由确定性代码将 DSL 表达式直接转换为 Java 代码，不调用 LLM |
| **语义化 TODO** | 无 `custom_logic` 时，系统将行为名、pre/post 条件、事件、跨模型上下文自动组装为 TODO 描述，指导 LLM 生成 |
| **custom_logic** | M2 Behavior 中的可选字段，用户显式提供时直接作为 LLM 指令；为空时系统自动从结构化字段组装 |
| **Self-Healing** | 编译失败后，自动解析错误日志并调用 LLM 修复代码的闭环机制 |
| **混合生成** | 规则翻译 + LLM 基于结构化上下文推断补全的代码生成策略 |
