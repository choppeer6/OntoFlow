# v3.0 开发计划

> 基于需求文档 v3.0 和清理后的代码库，按依赖顺序排列。

---

## 阶段一：M8 中间件模型（P0）

**目标**：完成 M8 的数据模型、DSL 加载和示例文件，为后续 Agent 提供中间件上下文。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 1.1 | `agent_system/models_v2.py` — 新增 MiddlewareModel | ~30 行 |
| 1.2 | `agent_system/dsl_loader.py` — 新增 M8 YAML 加载 | ~15 行 |
| 1.3 | `agent_system/context.py` — 新增 M8 上下文索引 | ~20 行 |
| 1.4 | `dsl_v2/m8-middleware-model.yaml` — 新增 M8 示例 | ~60 行 |
| 1.5 | 验证：加载 DSL 并打印 M8 内容 | — |

**依赖**：无（可最先开始）

---

## 阶段二：Validator 规则校验引擎（P0）

**目标**：将 `planner.py` 的 DSL 引用校验 + `static_analyzer.py` 的静态分析合并为 `validator.py`，供 Agent 流水线使用。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 2.1 | `agent_system/validator.py` — 新建校验引擎（8 条一致性规则 + 结构检查） | ~120 行 |
| 2.2 | 删除 `agent_system/planner.py` + `static_analyzer.py` | — |
| 2.3 | 验证：对 dsl_v2 目录运行校验，确认通过 | — |

**依赖**：阶段一（M8 校验规则需要 M8 模型）

---

## 阶段三：4 阶段 Agent 流水线框架（P0）

**目标**：搭建完整的 LangGraph 状态机和 4 个 Agent 节点（Analyst / Architect / Coder / QA），先跑通最小闭环。

### 3a. Graph State & Agent 目录

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 3.1 | `agent_system/agents/__init__.py` — Agent 包标记 | ~5 行 |
| 3.2 | `agent_system/graph_state.py` — 重写 State 类型（agent 间结构化 JSON 传递） | ~80 行 |

### 3b. Analyst Agent

接收 DSL → 调用 LLM → 输出 DomainAnalysis JSON → 调用 Validator 校验结果。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 3.3 | `agent_system/agents/analyst.py` — Analyst Agent 实现 | ~120 行 |

### 3c. Architect Agent

接收 DomainAnalysis → 调用 LLM → 输出 ArchitectureBlueprint JSON。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 3.4 | `agent_system/agents/architect.py` — Architect Agent 实现 | ~120 行 |

### 3d. Coder Agent

接收 ArchitectureBlueprint → 调用 LLM → 生成所有项目文件。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 3.5 | `agent_system/agents/coder.py` — Coder Agent 实现 | ~200 行 |

### 3e. QA Agent

接收 GeneratedProject → 调用 mvn compile + Validator 校验 → 不通过则反馈给 Coder。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 3.6 | `agent_system/agents/qa.py` — QA Agent 实现 | ~150 行 |

### 3f. Graph Orchestration

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 3.7 | `agent_system/graph_nodes.py` — 4 个 graph node + routing logic | ~100 行 |
| 3.8 | `agent_system/graph_runner.py` — LangGraph 状态机构建 + QA retry 外部循环 | ~80 行 |

### 3g. 端到端验证（最小闭环）

- 输入 `dsl_v2/` 仅含 M1（实体）+ M2（行为）
- 预期：完整项目生成

**依赖**：阶段一（M8 模型）、阶段二（Validator）

---

## 阶段四：CLI & Integration（P1）

**目标**：更新 CLI 入口和集成服务，适配新流水线。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 4.1 | `agent_system/cli.py` — 重写：run / analyze / design 三个命令 | ~100 行 |
| 4.2 | `agent_system/integration_service.py` — 更新：支持 M8 中间件配置 | ~30 行 |
| 4.3 | 验证：`python -m agent_system.cli run --dsl-dir dsl_v2 --output-dir generated/test1` | — |

**依赖**：阶段三（Agent 流水线）

---

## 阶段五：M8 深度实现 + Docker 编排（P1）

**目标**：Coder Agent 生成的中间件集成代码和 Docker 编排达到可用水平。

| 步骤 | 文件 | 工作量 |
|------|------|--------|
| 5.1 | Coder Agent prompt 增强：中间件集成模式 + docker-compose 模板 | ~30 行 |
| 5.2 | 验证：生成含 Redis + RabbitMQ + ES 的项目，docker-compose config 合法 | — |

**依赖**：阶段三

---

## 阶段六：README 最终更新（P2）

| 步骤 | 工作量 |
|------|--------|
| 6.1 更新 README.md | ~30 行 |

---

## 优先级总结

| 阶段 | 优先级 | 依赖 |
|------|--------|------|
| 一：M8 模型 | P0 | 无 |
| 二：Validator | P0 | 阶段一 |
| 三：Agent 流水线 | P0 | 阶段一 + 二 |
| 四：CLI | P1 | 阶段三 |
| 五：M8 + Docker 深度实现 | P1 | 阶段三 |
| 六：README 收尾 | P2 | 阶段一~五 |

---

## 当前状态

- [x] 需求文档 v3.0
- [x] CLAUDE.md v3.0
- [x] 代码库清理完成
- [ ] **下一步：阶段一 — models_v2.py 新增 M8 MiddlewareModel**
