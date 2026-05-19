# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

OntoAgent is an **AI-driven multi-agent software generation platform**. It transforms structured business ontology DSL (M1~M7) into production-grade Spring Boot projects through a three-stage pipeline:

1. **Deterministic skeleton generation** — rule-based translation from DSL to Java guarantees compilable output
2. **Semantic TODO auto-assembly** — when `custom_logic` is not provided, the system auto-generates TODO descriptions from structured DSL fields (behavior name, pre/post conditions, events, cross-model context)
3. **LLM business logic synthesis** — identifies `// TODO` placeholders (from `custom_logic` or auto-assembly) and calls an LLM to synthesize real business logic using full domain context
4. **Compile-error self-healing** — when Maven compilation fails, parses error logs and calls an LLM to fix the offending Java files, retrying up to 3 times

Key design principle: the Python codebase contains **zero hard-coded business terms** (no "Order", "PayOrder", etc.). All domain knowledge comes from the DSL input. LLM inference is driven by structured DSL fields, not hard-coded logic.

## Tech Stack

- **Python 3.13+** — generator engine, LangGraph orchestration
- **LangGraph + LangChain** — agent state machine and LLM invocation
- **OpenAI API / compatible endpoints** — LLM for logic synthesis and self-healing
- **JDK 17** — target for generated Java code
- **Maven 3.6+** — build tool for generated projects
- **Spring Boot 3.3.2** — target framework for generated code

## Common Commands

### Environment Setup
```bash
pip install -r requirements.txt
# Or vendor locally:
python -m pip install --target .vendor -r requirements.txt
```

Configure LLM (copy `.env.example` to `.env` and fill in `OPENAI_API_KEY`).

### Run the Full LLM Agent Pipeline (recommended)
```bash
python -m agent_system.cli graph --dsl-dir dsl --output-dir generated/demo-app --verify
```

This runs the complete LangGraph pipeline:
1. Loads DSL and builds task DAG
2. Generates deterministic Java skeletons
3. Calls LLM to fill `// TODO` business logic
4. Runs `mvn clean compile`
5. If compilation fails, enters self-healing loop (max 3 retries)

Flags:
- `--dsl-dir`: directory containing M1~M7 YAML files
- `--output-dir`: where the Spring Boot project is written
- `--verify`: runs Maven compile after generation
- `--base-package`: default is `com.example.demo`
- `--app-name`: default is `demo-app`

### Preview Execution Plan
```bash
python -m agent_system.cli plan --dsl-dir dsl
```

### Legacy Skeleton-Only Generation (skips LLM)
```bash
python -m agent_system.cli generate --dsl-dir dsl --output-dir generated/demo-app --verify
```

### Verify an Already Generated Project
```bash
cd generated/demo-app
mvn clean compile
```

## High-Level Architecture

### Agent Pipeline Flow
```
DSL YAMLs → Loader → Planner → Static Analysis → Entity Worker → Parallel Workers → Integration → LLM Logic → Verification → Self-Healing (loop)
```

The pipeline is implemented as a **LangGraph state machine** (`agent_system/graph_runner.py`) with an **external self-healing loop** that retries on compilation failure.

### M1~M7 DSL Model Dimensions

| Model | Dimension | Generated Artifacts |
|---|---|---|
| **M1** | Entity (attributes, states, constraints) | Domain entity `@Entity` + enum + `Repository` |
| **M2** | Behavior (pre/post conditions, events) | `Service` class with method skeletons + auto-assembled `// TODO` placeholders |
| **M3** | Rule (expressions) | `Rule` class with `evaluate(...)` |
| **M4** | Scenario (workflow steps, compensation) | `Workflow Orchestrator` + `Controller` API |
| **M5** | Actor (roles/permissions) | Spring Security `@PreAuthorize` annotations |
| **M6** | Compensation (failure recovery) | `Compensation` classes + try-catch chains |
| **M7** | Quality (timeout, retry, idempotency) | `@Retryable`, `@Transactional` annotations |

### Key Files and Responsibilities

- **`agent_system/cli.py`** — CLI entry point. Supports `plan`, `generate`, `graph` commands.
- **`agent_system/graph_runner.py`** — Builds and runs the LangGraph pipeline. Includes an **external self-healing loop** (max 3 retries) that triggers when Maven compilation fails.
- **`agent_system/graph_nodes.py`** — All graph node implementations (`planner_node`, `static_analysis_node`, `entity_worker_node`, `fan_in_node`, `integration_node`, `verification_node`, `llm_logic_node`).
- **`agent_system/graph_state.py`** — TypedDict state definition with reducers for LangGraph.
- **`agent_system/planner.py`** — Validates cross-model references (e.g., M2 behaviors must target M1 entities) and builds the task DAG (`PlannerTask` list).
- **`agent_system/dsl_loader.py`** — Loads M1~M7 from YAML. Supports two DSL formats: legacy (`m1.yaml` … `m7.yaml`) and v2 (`m1-object-model.yaml` … `m7-quality-model.yaml`). V2 files are converted to v1 models via `v2_converter.py`.
- **`agent_system/task_dispatcher.py`** — Dispatches `PlannerTask` instances to the correct worker. **Critical behavior**: all behaviors targeting the same entity are merged into a single `Service` file to avoid overwrites.
- **`agent_system/integration_service.py`** — Creates the Maven project skeleton (`pom.xml`, `DemoApplication.java`, `application.yml`) and writes generated artifacts.
- **`agent_system/verification_service.py`** — Runs `mvn clean compile` and returns structured results.
- **`agent_system/context.py`** — `GenerationContext` holds all DSL models plus reverse indexes (behavior→actors, behavior→quality, behavior→compensation, scenario→compensation classes). Workers use this for cross-model awareness.
- **`agent_system/static_analyzer.py`** — Pre-generation static analysis: null-safety warnings (postconditions without `!= null` guards) and circular dependency detection across scenarios.
- **`agent_system/workers/`** — One worker per artifact type (`entity_worker`, `behavior_worker`, `rule_worker`, `scenario_worker`, `actor_worker`, `compensation_worker`, `quality_worker`, `repository_worker`, `controller_worker`).
- **`agent_system/workers/llm_logic_worker.py`** — Scans generated Java files for `// TODO` placeholders (from `custom_logic` or auto-assembled from structured fields) and calls LLM to synthesize real business logic based on full domain context (M1~M7 structured summary + Java files).
- **`agent_system/workers/self_healing_worker.py`** — Parses Maven compilation errors, locates offending `.java` files, and calls LLM to fix them.
- **`agent_system/workers/common.py`** — Shared utilities: type normalization (`BigDecimal`, `Instant`, `Long`), naming conventions, JPA import maps, condition-to-Java translation helpers.
- **`agent_system/workers/expr_translator.py`** — Translates DSL preconditions/postconditions/expressions into Java boolean expressions and assignments.

### DSL Consistency Rules (Enforced by Planner)

- M2 `Behavior.target` must exist in M1 `entities`
- M3 `Rule.input` must exist in M1 `entities`
- M4 `Scenario.steps` must exist in M2 `behaviors`
- M5 `Actor.permissions` must exist in M2 `behaviors` or M3 `rules`
- M6 `Compensation` keys must exist in M2 `behaviors`
- M7 `Quality` keys must exist in M2 `behaviors`

### Generation Concurrency Model

1. **Planner** and **Static Analysis** run sequentially.
2. **Entity Worker** runs sequentially first (other workers depend on entity files).
3. **Behavior, Rule, Scenario, Actor, Compensation, Quality** workers run sequentially in `fan_in_node` (parallel Send API exists in `route_fan_out` / `type_worker_node` but the current main path uses sequential execution in `fan_in_node`).
4. **Integration** → **LLM Logic** → **Verification** run sequentially.
5. If verification fails and `--verify` is set, the **external self-healing loop** in `graph_runner.py` retries.

### Environment Variables for LLM Features

The LLM logic worker and self-healing worker require:
- `OPENAI_API_KEY` — set to a real key (not `mock`) to enable LLM features
- `OPENAI_API_BASE` — optional custom base URL
- `LLM_MODEL` — defaults to `gpt-4o-mini`

If `OPENAI_API_KEY` is unset or `mock`, LLM features are skipped gracefully and the system falls back to skeleton-only generation.

## Working with Generated Output

Generated Spring Boot projects land under `generated/`. Each project contains:
```
pom.xml
src/main/java/{base_package}/
  DemoApplication.java
  domain/          # Entities and Enums
  service/         # Service classes (merged by entity target)
  repository/      # Spring Data JPA Repositories
  rule/            # Rule classes
  workflow/        # Scenario orchestrators
  security/        # Permission constants
  compensation/    # Compensation handlers
  quality/         # Quality configuration classes
  config/          # Spring configuration
  controller/      # REST Controllers
src/main/resources/
  application.yml
```

## Important Notes

- The system supports **two DSL formats** simultaneously. If both `m1.yaml` and `m1-object-model.yaml` exist in the DSL directory, the v2 format takes precedence.
- **`TaskDispatcher._execute_behavior_task`** merges all behaviors with the same `target` entity into a single `XxxService.java`. Do not expect one behavior to generate one file.
- The **self-healing loop** is driven externally in `graph_runner.py.run_graph()`, not inside the LangGraph graph itself. This gives explicit control over retry counting.
- **LLM workers must remain optional**. The system must always generate a compilable skeleton even without LLM. TODO placeholders are auto-assembled from structured DSL fields when `custom_logic` is absent.
- The `.vendor/` directory is used for local dependency vendoring. `cli.py` inserts `.vendor` into `sys.path` if it exists.
