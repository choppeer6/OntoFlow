# OntoAgent

> DSL-driven Spring Boot project generator powered by a 4-stage AI Agent pipeline.
> Input M1~M8 YAML domain models → output production-grade Java code + Docker Compose.

---

## Core Philosophy

OntoAgent is an **AI-driven Java project code generator** built on a 4-stage Agent pipeline:

1. **Analyst Agent** — understands DSL semantics, validates cross-model references, outputs structured analysis
2. **Architect Agent** — designs project structure, package layout, technology choices, middleware integration
3. **Coder Agent** — generates all Java source files, configuration, and Docker Compose
4. **QA Agent** — runs `mvn compile`, validates code against DSL, drives Coder to fix issues (max 3 retries)

Key design principles:
- **Zero business hard-coding**: Python codebase contains no domain terms — all class names, annotations, and method signatures come from DSL input
- **LLM-driven, rule-validated**: All 4 agents use LLM with structured output. The rule engine performs post-generation verification only
- **Three-level delivery**: Compile (`mvn clean compile`) + Start (`mvn spring-boot:run`) + Orchestrate (`docker-compose up`)
- **M8 Middleware Model**: Redis, RabbitMQ, Elasticsearch, Nacos — declared in DSL, auto-generated Config + docker-compose

---

## M1~M8 DSL Models

The system reads domain knowledge from 8 dimensions:

| Model | Dimension | Generated Artifacts |
|-------|-----------|-------------------|
| **M1** | Entity (attributes, lifecycle, constraints, relations) | `@Entity` + enum + `Repository` + JPA associations |
| **M2** | Behavior (pre/post conditions, events, rules) | `@Service` methods with logic, events, permissions |
| **M3** | Rule (input/output/expression) | `@Component` rule class with `evaluate()` |
| **M4** | Scenario (workflow steps, gateways, compensations) | Orchestrator + `@RestController` + Saga |
| **M5** | Actor (roles, permissions, ABAC) | Spring Security config, `@PreAuthorize` |
| **M6** | Compensation (retry, fallback, saga) | Compensation handlers, try-catch chains |
| **M7** | Quality (performance, reliability, concurrency) | `@Retryable`, `@Transactional`, AOP aspects |
| **M8** | Middleware (Redis, MQ, ES, Nacos) | `@Configuration` + `application.yml` + `docker-compose.yml` |

### Pipeline Flow

```
DSL YAML (M1~M8) → Analyst → Architect → Coder → [QA → Coder (loop)] → Runnable Project
```

Each agent passes structured JSON to the next:

| Agent | Output | Format |
|-------|--------|--------|
| Analyst | `DomainAnalysis` | entities, behavior dependencies, rules, middleware requirements |
| Architect | `ArchitectureBlueprint` | project tree, package layout, class assignments, middleware plan |
| Coder | `GeneratedProject` | file path → content map, docker-compose.yml, configs |
| QA | `QaReport` | compile result, rule check results, fix history, final verdict |

---

## Quick Start

### Prerequisites

- Python 3.13+
- JDK 17
- Maven 3.6+ (`mvn` in PATH)
- Docker (optional, for middleware orchestration)

### Install

```bash
pip install -r requirements.txt
```

Configure LLM:

```bash
cp .env.example .env
# Edit .env, fill in OPENAI_API_KEY
```

### Run Full Pipeline

```bash
python -m agent_system.cli pipeline --dsl-dir dsl_v2 --output-dir generated/my-app --verify
```

Flags:
- `--dsl-dir`: directory containing M1~M8 YAML files
- `--output-dir`: where the Spring Boot project is written
- `--base-package`: default is `com.example.demo`
- `--app-name`: default is `my-app`
- `--verify`: run `mvn clean compile` after generation

### Other Commands

```bash
# Validate DSL only (cross-model reference checks)
python -m agent_system.cli validate --dsl-dir dsl_v2
```

### Run Generated Project

```bash
cd generated/my-app
mvn clean compile
mvn spring-boot:run
docker-compose up -d
```

---

## Directory Structure

```text
OntoAgent/
├── agent_system/              # Python generator engine
│   ├── cli.py                 # CLI entry point
│   ├── dsl_loader.py          # DSL parser (v2 format)
│   ├── models_v2.py           # Pydantic models for M1~M8
│   ├── context.py             # GenerationContext with reverse indexes
│   ├── validator.py           # Post-generation rule checker
│   ├── verification_service.py # mvn compile runner
│   ├── graph_runner.py        # LangGraph 4-agent pipeline
│   ├── graph_state.py         # TypedDict state definition
│   ├── graph_nodes.py         # Node + router implementations
│   ├── agents/
│   │   ├── base.py            # Agent handoff models + LLM utilities
│   │   ├── analyst.py         # Analyst Agent
│   │   ├── architect.py       # Architect Agent
│   │   ├── coder.py           # Coder Agent
│   │   └── qa.py              # QA Agent
│   └── result_models.py       # CLI result types
├── dsl_v2/                    # Example DSL input directory
│   ├── m1-entity-model.yaml
│   ├── m2-behavior-model.yaml
│   ├── m3-rule-model.yaml
│   ├── m4-scenario-model.yaml
│   ├── m5-actor-model.yaml
│   ├── m6-compensation-model.yaml
│   ├── m7-quality-model.yaml
│   └── m8-middleware-model.yaml
├── generated/                 # Output directory
├── docs/
├── requirements.txt
└── README.md
```

### Generated Project Structure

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

---

## Architecture

### Constraint Mechanism (Post-check + Fix)

```
Agent generates output → Rule engine validates → PASS → next stage
                                              → FAIL → feedback to Agent (max 3 retries)
```

Rule engine checks (deterministic, no LLM):
1. Cross-model reference consistency (M1~M8)
2. Code structure completeness (classes, annotations, method signatures)
3. Middleware configuration completeness

### Design Constraints

1. **Zero business hard-coding**: Python codebase contains no domain-specific nouns
2. **Compile is truth**: Every generated project must pass `mvn clean compile`
3. **Graceful LLM degradation**: Pipeline continues with fallback logic when LLM is unavailable
4. **Generality first**: Works with any domain vocabulary before adding complex features
5. **Single-stack focus**: Java Spring Boot only, no multi-language expansion

---

## License

MIT
