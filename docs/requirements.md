# OntoAgent 需求文档（v3.0）

> 本文档替代旧版 `docs/requirements.md`（v2.0），基于以下决策重新梳理：
>
> - **目标框架**：Spring Boot + 主流中间件（Redis / MQ / ES / 配置中心）
> - **DSL 模型**：M1~M7 精简保留 + 新增 M8 中间件模型
> - **生成引擎**：4 阶段 Agent 流水线，全部走 LLM，规则引擎做事后校验
> - **Agent 分工**：分析师 → 架构师 → 编码 → 质检
> - **约束机制**：LLM 生成 → 规则引擎校验 → LLM 修复（事后检查 + 修正）
> - **交付标准**：可编译 + 可启动 + Docker 编排一键运行
> - **工具形态**：CLI 工具

---

## 1. 项目定位

**OntoAgent** 是一个 AI 驱动的 Java 项目代码生成工具。

它接收结构化的领域模型定义（M1~M8 DSL YAML），通过 **4 阶段 Agent 流水线**（分析师 → 架构师 → 编码 → 质检）自动生成**可直接运行**的 Spring Boot 工程，集成 Redis、消息队列、Elasticsearch、配置中心等主流中间件。

### 1.1 一句话描述

> 输入领域 YAML → 输出带中间件集成、Docker 编排、可直接启动的 Spring Boot 项目。

### 1.2 核心原则

#### 原则一：DSL 驱动，零业务硬编码

Python 代码库中不得出现任何具体业务名词。所有类名、方法名、字段名、注解、配置均来自 DSL 输入。

#### 原则二：Agent 主导，规则校验

4 个 Agent 全部使用 LLM 驱动，规则引擎只做：
- 生成前的 DSL 校验（引用一致性、字段合法性）
- 生成后的代码校验（结构正确性、DSL 匹配度）
- 校验不通过时驱动 LLM 修复

#### 原则三：编译 + 启动 + 编排 三级交付

| 级别 | 要求 | 说明 |
|------|------|------|
| L1: 编译 | `mvn clean compile` 通过 | 代码无语法错误 |
| L2: 启动 | `mvn spring-boot:run` 能启动 | 配置完整，依赖就绪 |
| L3: 编排 | `docker-compose up` 全套运行 | 中间件 + 应用一套命令全起来 |

---

## 2. DSL 规范（M1~M8）

### 2.1 M1 对象模型

以 `dsl_v2/m1-object-model.yaml` 为基准模板。

核心字段：

| 字段 | 说明 | 简化原则 |
|------|------|----------|
| `alias` | 实体英文名 | 保留，用作 Java 类名 |
| `name` | 中文名称 | 保留，用于注释和文档 |
| `attributes` | 属性列表 | 保留，精简为 name / type / required / unique 四个核心字段 |
| `lifecycle` | 生命周期状态 | 保留，走 LLM 生成 Enum |
| `constraints` | 约束条件 | 保留，作为 LLM 上下文参考 |
| `relations` | 实体间关系 | 保留，走 LLM 生成 JPA 注解 |

**核心产出**：
- `@Entity` 类（含 JPA 关联注解）
- 枚举类
- 对应的 `Repository` 接口

### 2.2 M2 行为模型

核心字段精简为：

| 字段 | 说明 |
|------|------|
| `id` | 行为唯一标识 |
| `name` | 行为中文名 |
| `ownerEntity` | 所属实体 |
| `behaviorType` | COMMAND / QUERY / EVENT |
| `triggerType` | USER_ACTION / EVENT / SYSTEM / SCHEDULE |
| `preconditions` | 前置条件列表（LLM 翻译为校验代码） |
| `postconditions` | 后置条件列表（LLM 翻译为赋值代码） |
| `appliedRules` | 引用的规则 ID 列表 |
| `requiredPermissions` | 需要的权限 ID |
| `producedEvents` | 产出的事件定义 |
| `compensationRef` | 补偿引用 |

**核心产出**：
- `@Service` 类中的对应方法
- 方法内的条件校验、业务逻辑、事件发布、补偿调用
- `@PreAuthorize` / `@Transactional` 等注解

### 2.3 M3 规则模型

核心字段精简为：

| 字段 | 说明 |
|------|------|
| `id` | 规则唯一标识 |
| `name` | 规则中文名 |
| `ruleType` | VALIDATION / CALCULATION / RISK |
| `inputParams` | 输入参数列表（name / type / sourceField） |
| `outputType` | 输出类型 |
| `expression` | 规则表达式 |
| `externalEngine` | 可选：外部引擎引用 |

**核心产出**：
- `@Component` 规则类，含 `evaluate(...)` 方法

### 2.4 M4 场景模型

核心字段精简为：

| 字段 | 说明 |
|------|------|
| `id` | 场景唯一标识 |
| `name` | 场景中文名 |
| `actors` | 参与角色 |
| `preconditions` | 前置条件 |
| `postconditions` | 后置条件 |
| `primaryFlow` | 主流程步骤（stepType: BEHAVIOR_CALL / EVENT_WAIT / GATEWAY） |
| `alternativeFlows` | 可选：替代流程 |
| `exceptionFlows` | 可选：异常流程 |
| `qualityAnnotation` | 可选：质量注解引用 |

**核心产出**：
- `@Service` 编排类，含步骤链调用
- 对应 `@RestController` 端点
- Saga 补偿编排

### 2.5 M5 主体/权限模型

核心字段精简为：

| 字段 | 说明 |
|------|------|
| `actorId` | 主体唯一标识 |
| `name` | 主体名称 |
| `roles` | 角色列表 |
| `permissions` | 权限定义（targetType / targetRef / dataScope / abacCondition） |

**核心产出**：
- Spring Security 配置
- `@PreAuthorize` 注解（跨 M2 协同）

### 2.6 M6 补偿模型

核心字段精简为：

| 字段 | 说明 |
|------|------|
| `compensationId` | 补偿唯一标识 |
| `targetBehavior` | 目标行为 |
| `compensationBehavior` | 补偿行为 |
| `retryPolicy` | 重试策略（maxRetries / backoffType） |
| `fallback` | 降级策略 |
| `sagas` | 可选：Saga 定义 |

**核心产出**：
- 补偿处理类
- `try-catch` 补偿调用链
- Saga 编排

### 2.7 M7 质量模型

核心字段精简为：

| 字段 | 说明 |
|------|------|
| `qaId` | 质量注解唯一标识 |
| `appliesTo` | 适用范围（行为 ID 或场景 ID） |
| `performance` | 性能要求（maxResponseMs / targetTps） |
| `reliability` | 可靠性（availabilityTarget / retry） |
| `consistency` | 一致性级别（STRONG / EVENTUAL） |
| `concurrency` | 并发策略（OPTIMISTIC_LOCK / PESSIMISTIC_LOCK） |
| `auditRequired` | 是否需要审计日志 |
| `idempotencyRequired` | 是否需要幂等 |

**核心产出**：
- 方法级注解（`@Retryable` / `@Transactional(timeout=...)`）
- AOP 切面（审计日志、幂等校验）
- Resilience4j 配置

### 2.8 M8 中间件模型（新增）

新增模型，声明项目需要集成的中间件及其配置。

```yaml
model_type: MIDDLEWARE
version: "1.0"
domain: "订单管理"

middleware:
  - type: REDIS
    config:
      mode: STANDALONE
      host: localhost
      port: 6379
      usage:
        - key: "order:{id}"
          type: STRING
          ttlSeconds: 3600
          description: "订单缓存"

  - type: RABBITMQ
    config:
      host: localhost
      port: 5672
    exchanges:
      - name: order.exchange
        type: TOPIC
    queues:
      - name: order.pay.queue
        routingKey: order.pay.*
        exchange: order.exchange
    bindings:
      - behaviorRef: Order_ConfirmPayment
        publishTo: order.exchange
        routingKey: order.pay.confirmed

  - type: ELASTICSEARCH
    config:
      host: localhost
      port: 9200
    indices:
      - name: orders
        mappings:
          - field: orderId
            type: keyword
          - field: status
            type: keyword

  - type: NACOS
    config:
      serverAddr: localhost:8848
      namespace: dev
      dataIds:
        - order-service-dev.yml
```

**M8 核心产出**：
- `@Configuration` 类（RedisTemplate / RabbitTemplate / Elasticsearch RestClient 等）
- `application.yml` 中间件配置段
- `docker-compose.yml` 中间件容器定义
- 消息收发骨架代码（与 M2 Behavior 联动）

**关键规则**：M8 中的 `behaviorRef` 必须关联到 M2 中定义的 Behavior。

---

## 3. Agent 架构

### 3.1 四阶段流水线

```text
DSL YAML (M1~M8)
    │
    ▼
┌─────────────────────────────────────┐
│  分析师 Agent (Analyst)             │
│  ───────────────────                │
│  职责：理解 DSL 语义、验证引用一致性、   │
│         输出分析报告                  │
│  输入：DSL YAML                      │
│  输出：Domain Analysis Report        │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  架构师 Agent (Architect)           │
│  ─────────────────────              │
│  职责：设计项目结构、技术选型、        │
│         规划包结构和中间件集成方案      │
│  输入：Domain Analysis Report        │
│  输出：Architecture Blueprint        │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  编码 Agent (Coder)                 │
│  ────────────────                   │
│  职责：生成所有 Java 源文件、          │
│         docker-compose.yml、配置    │
│  输入：Architecture Blueprint        │
│  输出：完整项目文件                    │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  质检 Agent (QA)                    │
│  ────────────                       │
│  职责：编译校验 + 规则校验 +          │
│         不通过时驱动 Coder 修复       │
│  输入：项目文件                       │
│  输出：质检报告 + 最终项目             │
└──────────────┬──────────────────────┘
               │
               ▼
     可运行的 Spring Boot 项目
```

### 3.2 Agent 实现方式

| Agent | 驱动方式 | 说明 |
|-------|----------|------|
| 分析师 | LLM | 语义理解 |
| 架构师 | LLM | 设计决策 |
| 编码 | LLM | 代码生成 |
| 质检 | LLM（规则引擎为工具） | LLM 解读编译错误 + 规则校验结果，驱动 Coder 修复 |

### 3.3 Agent 间通信格式

所有 Agent 之间通过**结构化 JSON** 传递产物：

| Agent | 输出 | 格式说明 |
|-------|------|----------|
| 分析师 | `DomainAnalysis` | 实体清单、行为依赖图、规则引用关系、中间件需求、跨模型引用校验结果 |
| 架构师 | `ArchitectureBlueprint` | 项目结构树、包路径规划、类职责分配、中间件集成方案、技术选型决策 |
| 编码 | `GeneratedProject` | 文件路径 → 代码内容映射、docker-compose.yml、配置文件 |
| 质检 | `QaReport` | 编译结果、规则校验结果、修复历史、最终判定（PASS / FAIL） |

每个 JSON 产物包含固定的结构字段（如 `entityRefs`、`behaviorRefs`）+ 自由文本说明区，兼顾机器可读性和 LLM 表达力。

### 3.4 约束机制（事后检查 + 修正）

```
Agent 生成产物
    │
    ▼
规则引擎校验 ──── 通过 ────> 进入下一阶段 / 输出
    │
   不通过
    │
    ▼
反馈给当前 Agent 修复（带具体错误信息）
    │
    ▼
最多 3 次重试后仍未通过 → 保留当前结果并报告
```

**规则引擎检查项**（确定性检查，不调用 LLM）：
1. 跨模型引用一致性（M1~M8 之间）
2. 代码结构完整性：类、注解、方法签名
3. M8 中间件配置完整性

---

## 4. 技术选型

| 层级 | 选型 | 说明 |
|------|------|------|
| 运行环境 | Python 3.13+ | 生成器引擎 |
| Agent 编排 | LangGraph | 状态机与流水线编排 |
| LLM 接口 | LangChain + OpenAI API | 统一 LLM 调用 |
| DSL 解析 | Pydantic + PyYAML | 结构化校验与加载 |
| 代码校验规则 | 自研（validator.py） | DSL 与代码的匹配校验 |
| 目标语言 | Java 17 | 生成代码 |
| 目标框架 | Spring Boot 3.3.x | Web + Data JPA + Security |
| 构建工具 | Maven 3.6+ | 编译验证 |
| 容器编排 | Docker Compose | 中间件 + 应用 |

---

## 5. 交付标准

### 5.1 三级交付

| 级别 | 验证方式 | 判定标准 |
|------|----------|----------|
| L1: 编译 | `mvn clean compile` | 返回码 0 |
| L2: 启动 | `mvn spring-boot:run` (等待 30s) | 进程不崩溃 |
| L3: 编排 | `docker-compose up --wait` | 所有服务健康检查通过 |

### 5.2 项目结构

```
generated/{app-name}/
├── pom.xml
├── docker-compose.yml
├── Dockerfile
├── src/main/java/com/example/demo/
│   ├── DemoApplication.java
│   ├── entity/           # JPA 实体 + 枚举（M1）
│   ├── repository/       # Spring Data Repository（M1）
│   ├── service/          # 业务服务（M2）
│   ├── controller/       # REST 控制器（M2 + M4）
│   ├── rule/             # 规则引擎（M3）
│   ├── workflow/         # 场景编排（M4）
│   ├── security/         # 权限配置（M5）
│   ├── compensation/     # 补偿处理（M6）
│   ├── config/           # 中间件配置 + 质量配置（M7 + M8）
│   └── mq/               # 消息收发骨架（M8）
├── src/main/resources/
│   ├── application.yml
│   ├── bootstrap.yml     # Nacos 配置（如果 M8 声明了）
│   └── db/migration/     # SQL 初始化脚本（可选）
└── src/test/java/
    └── ...
```

---

## 6. 成功标准

### 6.1 功能性标准

- [ ] 输入任意业务领域的 DSL，生成的项目结构一致
- [ ] 4 阶段 Agent 流水线完整，上下文正确传递
- [ ] M8 中间件声明在项目中有对应的 Config + application.yml + docker-compose 定义
- [ ] M2 事件 + M8 消息队列联动，生成对应的发布/消费代码
- [ ] LLM 失败时不阻塞流水线

### 6.2 编译/启动/编排标准

- [ ] L1: `mvn clean compile` 100% 通过
- [ ] L2: `mvn spring-boot:run` 正常启动
- [ ] L3: `docker-compose up` 一键运行

### 6.3 工程性标准

- [ ] Python 代码库中零业务硬编码
- [ ] DSL 校验模块具备 pytest 覆盖

### 6.4 DSL 一致性标准

- [ ] M2 `ownerEntity` 存在于 M1 `entities`
- [ ] M3 `inputParams.sourceField` 存在于对应实体
- [ ] M4 `steps.behaviorRef` 存在于 M2
- [ ] M5 `permissions.targetRef` 存在于 M2 或 M3
- [ ] M6 `targetBehavior` 存在于 M2
- [ ] M7 `appliesTo` 存在于 M2 或 M4
- [ ] M8 `behaviorRef` 存在于 M2

---

## 7. 与 v2.0 的关键差异

| 维度 | v2.0 | v3.0 |
|------|------|------|
| 生成引擎 | 规则引擎 + LLM 混合 | 4 阶段 Agent 全 LLM |
| 规则引擎角色 | 主要翻译引擎 | 事后校验 + 修复驱动 |
| 中间件集成 | 无 | M8 中间件模型 + Docker 编排 |
| Agent 设计 | 单节点 Worker | 分析师 → 架构师 → 编码 → 质检 |
| 交付标准 | 仅编译 | 编译 + 启动 + Docker 编排 |
| LLM 约束 | 骨架固定，LLM 填充 | 事后检查 + 修正 |
| DSL 格式基准 | v1 | v2（dsl_v2 目录格式） |
