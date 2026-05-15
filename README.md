# OntoAgent

OntoAgent is an ontology-driven code generator that transforms domain DSL files
into a runnable Spring Boot project.

This initial MVP focuses on:

- a Python generator scaffold
- M1 entity DSL parsing
- M2 behavior DSL parsing
- Java entity and enum generation
- Java service skeleton generation
- minimal Spring Boot project output

## Quick start

```bash
python -m pip install --target .vendor -r requirements.txt
python -m agent_system.cli plan --dsl-dir dsl
python -m agent_system.cli generate --dsl-dir dsl --output-dir generated/demo-app
```

Then compile the generated project:

```bash
cd generated/demo-app
mvn clean compile
```
