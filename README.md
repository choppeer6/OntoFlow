# OntoAgent (AI 驱动的多 Agent 软件生成平台)

OntoAgent 是一个基于 **LLM Agent 编排与 LangGraph 状态机** 的领域驱动设计 (DDD) 代码生成平台。它能够将结构化的业务本体知识（M1~M7 DSL）自动转化为具备完整三层架构、附带权限、容错与补偿机制的生产级 Spring Boot 工程，并通过大语言模型实现业务逻辑补全与编译错误自愈闭环。

## 💡 核心定位

OntoAgent 扮演的是"**AI 软件工程 Agent**"的角色：

1. **确定性骨架生成**：底层基于 AST 语法分析和规则引擎翻译领域语言（DSL 到 Java 表达式），生成 100% 可编译的代码骨架，为 LLM 提供安全的代码上下文。
2. **LLM 业务逻辑补全**：对于骨架中无法规则化的具体业务逻辑（`// TODO` 占位），调用大模型基于 DSL 语义上下文进行智能补全。
3. **编译反馈自愈**：当 `mvn compile` 报错时，自动解析错误日志并调用 LLM 修复代码，形成完整的 Agentic Workflow 闭环。

无论您在 DSL 中定义的是**电商系统（订单、商品）**、**仓储系统（入库、盘点）**还是**图书馆管理系统（图书、借阅）**，引擎都会泛化地读取您的实体定义、行为逻辑、以及它们之间的权限、流程等关联引用，自动为您生成对应的 `XxxRepository`、`XxxService` 和 `XxxController`。

## 🌟 核心特性

- **多 Agent 并行编译流**：基于 `LangGraph` 状态机构建图执行流，串联 `Planner`（计划阶段）、并发 `Worker`（生成阶段）、`LLM Logic`（业务补全）、`Integration`（集成）与 `Verification`（编译验证）。
- **LLM 驱动的业务逻辑 synthesis**：自动识别生成代码中的 `// TODO` 占位，结合领域上下文调用大模型生成真实业务实现。
- **编译错误自我愈合 (Self-Healing)**：Maven 编译失败后，Agent 自动分析报错、定位文件、调用 LLM 修复，最多重试 3 次形成闭环。
- **全局协同感知 (Context-Aware)**：Worker 生成 Service 时，会利用 `GenerationContext` 跨模型查询，自动将 M5 的角色映射为 `@PreAuthorize` 权限控制，将 M7 映射为 `@Retryable` 重试容错。
- **无缝集成与断点续跑**：带有静态检测（空指针安全、循环依赖）、Maven 编译反馈以及内部状态 Checkpoint 持久化能力。

## 🚀 快速开始

### 1. 环境准备
- Python 3.10+
- JDK 17
- Maven 3.6+ (确保 `mvn` 命令在环境变量中)
- OpenAI API Key (用于 LLM 业务补全与自愈功能)

安装依赖：
```bash
pip install -r requirements.txt
```

配置 LLM (复制 .env.example 到 .env 并填写)：
```bash
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY
```

### 2. 运行生成流水线
通过 `graph` 命令触发 LangGraph 多 Agent 生成图管线：
```bash
python -m agent_system.cli graph --dsl-dir dsl --output-dir generated/demo-app --verify
```

此命令将：
1. 读取 `dsl` 目录下的 YAML 领域定义
2. 生成完整的 Spring Boot 源码并落盘至 `generated/demo-app`
3. 调用 LLM 补全 `// TODO` 业务逻辑
4. 自动调用 `mvn clean compile` 验证代码有效性
5. 若编译失败，自动进入 Self-Healing 修复循环（最多 3 次）

### 3. 查看执行规划
如果您只想预览当前的 DSL 知识会被分解出哪些生成任务：
```bash
python -m agent_system.cli plan --dsl-dir dsl
```

### 4. 仅生成骨架（跳过 LLM 补全）
```bash
python -m agent_system.cli generate --dsl-dir dsl --output-dir generated/demo-app --verify
```

## 🧩 领域模型体系 (M1~M7)

系统当前支持将 7 种不同维度的知识（本体）融合到单个微服务项目中：

| 模型 | 定义维度 | 映射的 Java/Spring Boot 产物 |
|---|---|---|
| **M1** | Entity (实体、属性、状态) | Domain (Entity, Enum) + Repository |
| **M2** | Behavior (行为、前/后置条件) | Service 方法 + 逻辑条件转换代码 |
| **M3** | Rule (业务规则计算) | Rule 规则逻辑组件 |
| **M4** | Scenario (场景工作流) | Workflow Orchestrator + Controller API |
| **M5** | Actor (角色与权限) | Spring Security `@PreAuthorize` 注解 |
| **M6** | Compensation (异常恢复) | Compensation 补偿类 + `try-catch` 恢复链 |
| **M7** | Quality (质量约束) | Spring Retry `@Retryable` + `@Transactional` |

## 🤖 Agent 工作流架构

```
DSL 输入
  -> Planner Agent (任务分解)
  -> Static Analysis Agent (预检)
  -> Entity Worker Agent (串行生成实体)
  -> Parallel Worker Agents (行为/规则/场景/权限/补偿/质量)
  -> Integration Agent (工程组装)
  -> LLM Logic Agent (业务逻辑补全)
  -> Verification Agent (Maven 编译)
  -> Self-Healing Agent (编译错误修复) --(失败时)-> LLM Logic Agent
```

## 📚 文档指引

更深入的设计理念、协同关系推演及开发记录，请参阅 [`docs/`](./docs) 目录。
