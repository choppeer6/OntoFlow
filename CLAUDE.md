# CLAUDE.md

This file provides guidance to Claude Code when working with code in this repository.

## Project Overview

OntoAgent is an **AI-driven Java project code generator**. It transforms structured domain DSL (M1~M8) into production-grade Spring Boot projects through a **4-stage Agent pipeline**:

1. **Analyst Agent** — understands DSL semantics, validates cross-model references, outputs structured analysis report
2. **Architect Agent** — designs project structure, technology choices, middleware integration plan
3. **Coder Agent** — generates all Java source files, docker-compose.yml, and configuration
4. **QA Agent** — runs `mvn compile`, validates code against DSL, drives Coder to fix issues (max 3 retries)

Key design principles:
- **Zero hard-coded business terms**: Python codebase must not contain any specific business nouns. All class names, method names, annotations come from DSL input.
- **LLM-driven, rule-validated**: All 4 agents use LLM. Rule engine only does post-generation verification and drives fixes.
- **Three-level delivery**: Compile (`mvn clean compile`) + Start (`mvn spring-boot:run`) + Orchestrate (`docker-compose up`).
- **M8 Middleware Model**: Redis, RabbitMQ, Elasticsearch, Nacos — declared in DSL, auto-generated Config + docker-compose.

## Tech Stack

- **Python 3.13+** — generator engine, LangGraph orchestration
- **LangGraph + LangChain** — agent state machine and LLM invocation
- **OpenAI API / compatible endpoints** — LLM for all 4 agents
- **JDK 17** — target for generated Java code
- **Maven 3.6+** — build tool for generated projects
- **Spring Boot 3.3.x** — target framework for generated code
- **Docker Compose** — middleware + application orchestration

## Common Commands

### Environment Setup
```bash
pip install -r requirements.txt
```

Configure LLM (copy `.env.example` to `.env` and fill in `OPENAI_API_KEY`).

### Run the Full Pipeline
```bash
python -m agent_system.cli pipeline --dsl-dir dsl_v2 --output-dir generated/my-app --verify
```

Flags:
- `--dsl-dir`: directory containing M1~M8 YAML files
- `--output-dir`: where the Spring Boot project is written
- `--base-package`: default is `com.example.demo`
- `--app-name`: default is `my-app`
- `--verify`: run `mvn clean compile` after generation

### Validate DSL
```bash
python -m agent_system.cli validate --dsl-dir dsl_v2
```

### Verify Generated Project
```bash
cd generated/my-app
mvn clean compile
mvn spring-boot:run
docker-compose up
```

## High-Level Architecture

### Agent Pipeline Flow
```
DSL YAML (M1~M8) → Analyst → Architect → Coder → [QA → Coder (loop)] → Runnable Project
```

The pipeline is implemented as a **LangGraph state machine** (`agent_system/graph_runner.py`). Each agent passes **structured JSON** to the next:

| Agent | Output | Format |
|-------|--------|--------|
| Analyst | `DomainAnalysis` | entities, behavior dependencies, rules, middleware requirements, validation results |
| Architect | `ArchitectureBlueprint` | project tree, package layout, class assignments, middleware integration plan |
| Coder | `GeneratedProject` | file path → content map, docker-compose.yml, configs |
| QA | `QaReport` | compile result, rule check results, fix history, final verdict |

### M1~M8 DSL Model Dimensions

| Model | Dimension | Generated Artifacts |
|---|---|---|
| **M1** | Entity (attributes, lifecycle, constraints, relations) | `@Entity` + enum + `Repository` + JPA associations |
| **M2** | Behavior (pre/post conditions, events, rules) | `@Service` methods with logic, events, permissions |
| **M3** | Rule (input/output/expression) | `@Component` rule class with `evaluate()` |
| **M4** | Scenario (workflow steps, gateways, compensations) | Orchestrator + `@RestController` + Saga |
| **M5** | Actor (roles, permissions, ABAC) | Spring Security config, `@PreAuthorize` |
| **M6** | Compensation (retry, fallback, saga) | Compensation handlers, try-catch chains |
| **M7** | Quality (performance, reliability, concurrency) | `@Retryable`, `@Transactional`, AOP aspects |
| **M8** | Middleware (Redis, MQ, ES, Nacos) | `@Configuration` + `application.yml` + `docker-compose.yml` |

### Constraint Mechanism (Post-check + Fix)

```
Agent generates output → Rule engine validates → PASS → next stage
                                              → FAIL → feedback to Agent (max 3 retries)
```

Rule engine checks (deterministic, no LLM):
1. Cross-model reference consistency (M1~M8)
2. Code structure completeness (classes, annotations, method signatures)
3. Middleware configuration completeness

## Key Files

### Pipeline Core
- **`agent_system/cli.py`** — CLI entry point. Supports `run`, `analyze`, `design` commands.
- **`agent_system/graph_runner.py`** — Builds and runs the 4-agent LangGraph pipeline with QA retry loop.
- **`agent_system/graph_nodes.py`** — Node implementations for Analyst, Architect, Coder, QA.
- **`agent_system/graph_state.py`** — TypedDict state definition with structured JSON fields for agent handoff.

### Agents (new in v3)
- **`agent_system/agents/analyst.py`** — Analyst Agent: reads DSL, validates references, outputs `DomainAnalysis` JSON.
- **`agent_system/agents/architect.py`** — Architect Agent: produces `ArchitectureBlueprint` JSON.
- **`agent_system/agents/coder.py`** — Coder Agent: generates complete project files.
- **`agent_system/agents/qa.py`** — QA Agent: compiles, validates, drives fixes.

### DSL & Context
- **`agent_system/models_v2.py`** — Pydantic models for M1~M8 DSL. M8 (middleware) included.
- **`agent_system/dsl_loader.py`** — Loads M1~M8 from YAML. Supports v2 format only.
- **`agent_system/context.py`** — `GenerationContext` holds all DSL models plus reverse indexes.

### Shared Infrastructure
- **`agent_system/validator.py`** — Rule engine for cross-model consistency and code structure checks.
- **`agent_system/verification_service.py`** — Runs `mvn clean compile` and returns structured results.
- **`agent_system/result_models.py`** — CLI result type definitions.

## DSL Consistency Rules (Enforced by Validator)

- M2 `Behavior.ownerEntity` must exist in M1 `entities`
- M3 `Rule.inputParams.sourceField` must exist in corresponding entity attributes
- M4 `Scenario.steps.behaviorRef` must exist in M2 `behaviors`
- M5 `Permission.targetRef` must exist in M2 `behaviors` or M3 `rules`
- M6 `Compensation.targetBehavior` must exist in M2 `behaviors`
- M7 `Quality.appliesTo` must exist in M2 `behaviors` or M4 `use_cases`
- M8 `Middleware.bindings.behaviorRef` must exist in M2 `behaviors`

## Generated Output Structure

```
generated/{app-name}/
├── pom.xml
├── docker-compose.yml
├── Dockerfile
├── src/main/java/com/example/demo/
│   ├── DemoApplication.java
│   ├── entity/           # JPA entities + enums (M1)
│   ├── repository/       # Spring Data Repository (M1)
│   ├── service/          # Business services (M2)
│   ├── controller/       # REST controllers (M2 + M4)
│   ├── rule/             # Rule classes (M3)
│   ├── workflow/         # Scenario orchestrators (M4)
│   ├── security/         # Permission config (M5)
│   ├── compensation/     # Compensation handlers (M6)
│   ├── config/           # Middleware + quality config (M7 + M8)
│   └── mq/               # Message send/receive skeletons (M8)
└── src/main/resources/
    ├── application.yml
    └── bootstrap.yml     # Nacos config (if M8 declares it)
```

## Important Notes

- **All 4 agents use LLM**. Rule engine (`validator.py`) is a deterministic post-generation checker, not a code generator.
- **Zero business hard-coding**: never put domain terms like "Order", "PayOrder", "Customer" in Python code. Everything comes from DSL.
- **LLM failure is non-blocking**: if LLM call fails, the pipeline keeps the last successful result and continues.
- **QA loop max 3 retries**: if QA finds issues, Coder gets feedback with specific errors. After 3 failed attempts, the pipeline reports and exits.
- **M8 is optional**: pipelines without `m8-middleware-model.yaml` generate standard Spring Boot projects without middleware.
- **DSL format**: only `dsl_v2/` format is supported. v1 (`m1.yaml` … `m7.yaml`) format has been removed.
