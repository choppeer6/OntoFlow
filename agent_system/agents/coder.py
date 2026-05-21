from __future__ import annotations

import os
from pathlib import Path

from agent_system.agents.base import (
    ArchitectureBlueprint,
    ClassDesign,
    FileOutput,
    GeneratedProject,
    MiddlewarePlan,
    call_structured_llm,
    llm_available,
)
from agent_system.context import GenerationContext


CODER_SYSTEM_PROMPT = """You are a senior Java developer specializing in Spring Boot 3.3.
Your task is to generate complete, compilable Java source files based on an architecture blueprint and DSL model.

Code generation rules:
1. Use Java 17 syntax (records, pattern matching, text blocks)
2. Use Spring Boot 3.3 annotations (@Entity, @Service, @RestController, etc.)
3. Use Jakarta EE (jakarta.persistence.*), not javax
4. Use Lombok (@Data, @NoArgsConstructor, @AllArgsConstructor) for entities
5. Use Spring Data JPA repositories as interfaces extending JpaRepository
6. Generate complete compilable code (no placeholders, no TODOs)
7. Include proper package declarations and imports
8. Use proper JPA annotations (@Table, @Column, @Id, @GeneratedValue, @ManyToOne, etc.)
9. Use Spring Security @PreAuthorize for permission control
10. Generate complete method bodies with business logic from the DSL

IMPORTANT — API compatibility (Spring Boot 3.3.x):
- Elasticsearch: Use org.elasticsearch.client.RestClient + org.apache.http.HttpHost.
  Do NOT use RestHighLevelClient (removed in ES 8.x).
  Do NOT use RestClients from Spring Data.
- Redis: Use RedisTemplate<String, Object> with StringRedisSerializer.
- RabbitMQ: Use org.springframework.amqp.core.* (TopicExchange, Queue, Binding, BindingBuilder).
  Do NOT use the old @RabbitListener syntax for config classes.
- JPA: Use jakarta.persistence.*, not javax.persistence.*.
  Use GenerationType.IDENTITY, not AUTO or SEQUENCE.

DEPENDENCY RESTRICTIONS:
- Only use imports from these packages (already in pom.xml):
  - java.*, jakarta.*, org.springframework.*, org.springframework.boot.*
  - org.springframework.data.jpa.*, org.springframework.data.redis.*
  - org.springframework.amqp.*, org.elasticsearch.client.*, org.apache.http.*
  - org.springframework.security.*, org.springframework.retry.*
  - org.springframework.transaction.*, org.aspectj.*, lombok.*
  - com.alibaba.cloud.nacos.*, com.alibaba.nacos.*
  (pom.xml is already generated — do NOT generate pom.xml, application.yml,
  docker-compose.yml, Dockerfile, or bootstrap.yml files.)

OUTPUT RULES:
- Only generate Java source files under src/main/java/...
- Include ALL necessary imports (java.util.List, java.math.BigDecimal, etc.)
- Do NOT generate pom.xml, application.yml, docker-compose.yml, Dockerfile, or bootstrap.yml
- Do NOT use external libraries not listed above (e.g., io.jsonwebtoken)

Output a GeneratedProject with ONLY Java source files under src/main/java/..."""


def _middleware_deps(gen_ctx: GenerationContext) -> list[str]:
    """Get extra Maven dependency XML snippets for middleware starters."""
    deps = []
    for mw in gen_ctx.m8.middleware:
        t = mw.type.upper()
        if t == "REDIS":
            deps.append('        <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-data-redis</artifactId></dependency>')
        elif t == "RABBITMQ":
            deps.append('        <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-amqp</artifactId></dependency>')
        elif t == "ELASTICSEARCH":
            deps.append('        <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-data-elasticsearch</artifactId></dependency>')
        elif t == "NACOS":
            deps.append('        <dependency><groupId>com.alibaba.cloud</groupId><artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId><version>2023.0.1.0</version></dependency>')
    return deps


def _render_pom(app_name: str, gen_ctx: GenerationContext | None = None) -> str:
    mw_deps = _middleware_deps(gen_ctx) if gen_ctx else []
    mw_xml = "\n".join(mw_deps)
    nacos_extra = ""
    if gen_ctx and any(mw.type.upper() == "NACOS" for mw in gen_ctx.m8.middleware):
        nacos_extra = """
    <dependencyManagement>
        <dependencies>
            <dependency><groupId>com.alibaba.cloud</groupId><artifactId>spring-cloud-alibaba-dependencies</artifactId><version>2023.0.1.0</version><type>pom</type><scope>import</scope></dependency>
        </dependencies>
    </dependencyManagement>"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.2</version>
        <relativePath/>
    </parent>
    <groupId>com.example</groupId>
    <artifactId>{app_name}</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <name>{app_name}</name>
    <description>Generated by OntoAgent</description>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-web</artifactId></dependency>
        <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-data-jpa</artifactId></dependency>
        <dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-security</artifactId></dependency>
        <dependency><groupId>org.springframework.retry</groupId><artifactId>spring-retry</artifactId></dependency>
        <dependency><groupId>org.springframework</groupId><artifactId>spring-aspects</artifactId></dependency>
        <dependency><groupId>org.projectlombok</groupId><artifactId>lombok</artifactId><optional>true</optional></dependency>
        <dependency><groupId>com.h2database</groupId><artifactId>h2</artifactId><scope>runtime</scope></dependency>
{mw_xml}
    </dependencies>
    <build>
        <plugins>
            <plugin><groupId>org.springframework.boot</groupId><artifactId>spring-boot-maven-plugin</artifactId></plugin>
        </plugins>
    </build>{nacos_extra}
</project>"""


def _render_application(base_package: str, app_name: str) -> str:
    return f"""package {base_package};

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoApplication {{
    public static void main(String[] args) {{
        SpringApplication.run(DemoApplication.class, args);
    }}
}}"""


def _render_application_yml(app_name: str, gen_ctx: GenerationContext | None = None) -> str:
    lines = [f"""spring:
  application:
    name: {app_name}
  datasource:
    url: jdbc:h2:mem:testdb
    driver-class-name: org.h2.Driver
  h2:
    console:
      enabled: true"""]

    if gen_ctx:
        for mw in gen_ctx.m8.middleware:
            t = mw.type.upper()
            if t == "REDIS":
                cfg = mw.config or {}
                lines.append(f"""  redis:
    host: {cfg.get("host", "localhost")}
    port: {cfg.get("port", 6379)}""")
            elif t == "RABBITMQ":
                cfg = mw.config or {}
                lines.append(f"""  rabbitmq:
    host: {cfg.get("host", "localhost")}
    port: {cfg.get("port", 5672)}
    virtual-host: {cfg.get("virtualHost", "/")}""")
            elif t == "ELASTICSEARCH":
                cfg = mw.config or {}
                lines.append(f"""  elasticsearch:
    uris: http://{cfg.get("host", "localhost")}:{cfg.get("port", 9200)}""")

    lines.append(f"""
server:
  port: 8080""")
    return "\n".join(lines)


def _render_docker_compose(gen_ctx: GenerationContext, app_name: str) -> str | None:
    """Generate docker-compose.yml based on M8 middleware declarations. Returns None if no middleware."""
    services: list[str] = []
    for mw in gen_ctx.m8.middleware:
        t = mw.type.upper()
        if t == "REDIS":
            services.append("""  redis:
    image: redis:7-alpine
    container_name: redis
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5""")
        elif t == "RABBITMQ":
            services.append("""  rabbitmq:
    image: rabbitmq:3-management-alpine
    container_name: rabbitmq
    ports:
      - "5672:5672"
      - "15672:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5""")
        elif t == "ELASTICSEARCH":
            services.append("""  elasticsearch:
    image: elasticsearch:8.11.0
    container_name: elasticsearch
    environment:
      - discovery.type=single-node
      - xpack.security.enabled=false
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "9200:9200"
      - "9300:9300"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9200/_cluster/health"]
      interval: 10s
      timeout: 5s
      retries: 10""")
        elif t == "NACOS":
            services.append("""  nacos:
    image: nacos/nacos-server:v2.2.3
    container_name: nacos
    environment:
      - MODE=standalone
    ports:
      - "8848:8848"
      - "9848:9848"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8848/nacos/v1/console/health"]
      interval: 10s
      timeout: 5s
      retries: 10""")

    if not services:
        return None

    app_service = f"""  app:
    build: .
    container_name: {app_name}
    ports:
      - "8080:8080"
    environment:"""
    for mw in gen_ctx.m8.middleware:
        t = mw.type.upper()
        if t == "REDIS":
            app_service += f"""
      - SPRING_REDIS_HOST=redis
      - SPRING_REDIS_PORT=6379"""
        elif t == "RABBITMQ":
            app_service += f"""
      - SPRING_RABBITMQ_HOST=rabbitmq
      - SPRING_RABBITMQ_PORT=5672"""
        elif t == "ELASTICSEARCH":
            app_service += f"""
      - SPRING_ELASTICSEARCH_URIS=http://elasticsearch:9200"""
        elif t == "NACOS":
            app_service += f"""
      - SPRING_CLOUD_NACOS_CONFIG_SERVER-ADDR=http://nacos:8848"""
    app_service += """
    depends_on:"""
    for mw in gen_ctx.m8.middleware:
        t = mw.type.upper()
        if t == "REDIS":
            app_service += """
      redis:
        condition: service_healthy"""
        elif t == "RABBITMQ":
            app_service += """
      rabbitmq:
        condition: service_healthy"""
        elif t == "ELASTICSEARCH":
            app_service += """
      elasticsearch:
        condition: service_healthy"""
        elif t == "NACOS":
            app_service += """
      nacos:
        condition: service_healthy"""

    all_services = "\n".join(services) + "\n" + app_service

    return f"""version: "3.8"

services:
{all_services}
"""


def _render_bootstrap_yml(gen_ctx: GenerationContext) -> str | None:
    """Generate bootstrap.yml for Nacos config center. Returns None if no Nacos."""
    for mw in gen_ctx.m8.middleware:
        if mw.type.upper() == "NACOS":
            cfg = mw.config or {}
            data_ids = cfg.get("dataIds", [])
            data_ids_str = "\n".join(f"        - {d}" for d in data_ids) if data_ids else ""
            return f"""spring:
  application:
    name: {gen_ctx.m1.domain or 'app'}
  cloud:
    nacos:
      config:
        server-addr: {cfg.get('serverAddr', 'localhost:8848')}
        namespace: {cfg.get('namespace', 'dev')}
        file-extension: yml
        shared-configs:
{data_ids_str}
"""
    return None


def _write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def coder_node(state: dict) -> dict:
    """Coder agent: take ArchitectureBlueprint, generate all files, write to disk."""
    blueprint_data = state.get("architecture_blueprint")
    gen_ctx: GenerationContext | None = state.get("gen_ctx")
    if blueprint_data is None:
        return {"generated_project": None, "errors": ["[coder] No ArchitectureBlueprint available"]}

    output_dir = Path(state["output_dir"])
    base_package = state.get("base_package", "com.example.demo")
    app_name = state.get("app_name", "demo-app")
    package_path = base_package.replace(".", "/")

    blueprint = ArchitectureBlueprint(**blueprint_data) if isinstance(blueprint_data, dict) else blueprint_data

    # Base files (always generated)
    files: list[FileOutput] = []

    # pom.xml (with middleware deps if configured)
    pom_xml = _render_pom(app_name, gen_ctx)
    files.append(FileOutput(path="pom.xml", content=pom_xml))
    _write_file(output_dir / "pom.xml", pom_xml)

    # DemoApplication.java
    app_java = _render_application(base_package, app_name)
    app_path = f"src/main/java/{package_path}/DemoApplication.java"
    files.append(FileOutput(path=app_path, content=app_java))
    _write_file(output_dir / app_path, app_java)

    # application.yml (with middleware sections if configured)
    app_yml = _render_application_yml(app_name, gen_ctx)
    yml_path = "src/main/resources/application.yml"
    files.append(FileOutput(path=yml_path, content=app_yml))
    _write_file(output_dir / yml_path, app_yml)

    # docker-compose.yml (if middleware configured)
    if gen_ctx:
        dc = _render_docker_compose(gen_ctx, app_name)
        if dc:
            files.append(FileOutput(path="docker-compose.yml", content=dc))
            _write_file(output_dir / "docker-compose.yml", dc)

        # bootstrap.yml (if Nacos configured)
        bs = _render_bootstrap_yml(gen_ctx)
        if bs:
            bs_path = "src/main/resources/bootstrap.yml"
            files.append(FileOutput(path=bs_path, content=bs))
            _write_file(output_dir / bs_path, bs)

    # Class files from blueprint -- try LLM first, fallback to templates
    if llm_available() and gen_ctx is not None:
        try:
            dsl_summary = _summarize_for_coder(gen_ctx)
            qa_report = state.get("qa_report")
            human = _build_coder_prompt(blueprint, dsl_summary, base_package, package_path, qa_report)
            result = call_structured_llm(CODER_SYSTEM_PROMPT, human, GeneratedProject)
            if result and result.files:
                # Only keep Java source files from LLM; infra files (pom.xml,
                # application.yml, docker-compose.yml, etc.) are managed by Python.
                llm_files = [f for f in result.files if f.path.startswith("src/main/java/")]
                for f in llm_files:
                    full_path = output_dir / f.path
                    _write_file(full_path, f.content)
                files.extend(llm_files)
                return {
                    "generated_project": GeneratedProject(
                        files=files, project_dir=str(output_dir)
                    ).model_dump(),
                    "errors": [],
                }
        except Exception:
            pass

    # Fallback: generate minimal compilable files for each class
    for cd in blueprint.classes:
        java = _generate_class_stub(cd, base_package, package_path)
        class_path = f"src/main/java/{package_path}/{cd.package}/{cd.class_name}.java"
        files.append(FileOutput(path=class_path, content=java))
        _write_file(output_dir / class_path, java)

    # Generate proper middleware config classes (replacing stubs from blueprint)
    if gen_ctx:
        _generate_middleware_configs(gen_ctx, base_package, package_path, output_dir, files, app_name)

    # Dockerfile
    dockerfile = f"""FROM eclipse-temurin:17-jre-alpine
WORKDIR /app
COPY target/*.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
"""
    files.append(FileOutput(path="Dockerfile", content=dockerfile))
    _write_file(output_dir / "Dockerfile", dockerfile)

    # Deduplicate files by path — keep LAST occurrence so middleware configs replace stubs
    seen: set[str] = set()
    deduped: list[FileOutput] = []
    for f in reversed(files):
        if f.path not in seen:
            seen.add(f.path)
            deduped.append(f)
    deduped.reverse()

    return {
        "generated_project": GeneratedProject(files=deduped, project_dir=str(output_dir)).model_dump(),
        "errors": [],
    }


def _summarize_for_coder(ctx: GenerationContext) -> str:
    """Compact DSL summary tailored for code generation."""
    lines: list[str] = []
    for e in ctx.m1.entities:
        lines.append(f"ENTITY {e.alias}:")
        for a in e.attributes:
            req = "required" if a.required else ""
            uniq = "unique" if a.unique else ""
            tags = " ".join(filter(None, [req, uniq]))
            lines.append(f"  {a.name}: {a.type} {tags}")
        if e.lifecycle:
            lines.append(f"  lifecycle: {' -> '.join(e.lifecycle)}")
    lines.append("")
    for b in ctx.m2.behaviors:
        lines.append(f"BEHAVIOR {b.id} on {b.ownerEntity} [{b.behaviorType}]:")
        if b.preconditions:
            lines.append(f"  pre: {'; '.join(b.preconditions)}")
        if b.postconditions:
            for p in b.postconditions:
                lines.append(f"  post: {p.field} = {p.setValue}")
    lines.append("")
    for r in ctx.m1.relations:
        lines.append(f"RELATION: {r.sourceEntity}.{r.sourceRole} -> {r.targetEntity}.{r.targetRole}")
    lines.append("")
    for mw in ctx.m8.middleware:
        lines.append(f"MIDDLEWARE: {mw.type}")
    return "\n".join(lines)


def _build_coder_prompt(blueprint: ArchitectureBlueprint, dsl_summary: str,
                        base_package: str, package_path: str,
                        qa_report: dict | None = None) -> str:
    import json
    feedback = ""
    if qa_report:
        issues = qa_report.get("validation_errors", []) or []
        if not qa_report.get("compilation_success", True):
            issues.append({"severity": "error", "message": "Compilation failed", "suggestion": "Fix compilation errors"})
        if issues:
            feedback = "\nQA Feedback (fix these issues):\n"
            for i in issues:
                fb_file = i.get("file", "")
                fb_msg = i.get("message", "")
                fb_sug = i.get("suggestion", "")
                feedback += f"  - {fb_file}: {fb_msg}"
                if fb_sug:
                    feedback += f"  Suggestion: {fb_sug}\n"

    return f"""Base package: {base_package}
Package path: {package_path}
App name: {json.dumps(blueprint.model_dump() if hasattr(blueprint, 'model_dump') else blueprint)}

DSL Model Summary:
{dsl_summary}
{feedback}
Generate ALL Java files for this Spring Boot project. Output as a GeneratedProject with one entry per file.
Use the standard directory layout under src/main/java/.../
Include ALL entity, repository, service, controller, and config classes."""


def _java_var_name(name: str) -> str:
    """Convert a class name to a valid Java camelCase variable name.
    E.g., OrderRepository -> orderRepository, HTTPClient -> httpClient
    """
    if not name:
        return "repo"
    # Remove non-alphanumeric characters and split
    import re
    cleaned = re.sub(r'[^a-zA-Z0-9]', '', name)
    if not cleaned:
        return "repo"
    return cleaned[0].lower() + cleaned[1:]


def _generate_class_stub(cd: ClassDesign, base_package: str, package_path: str) -> str:
    """Generate a minimal compilable Java class stub for a class design."""
    pkg = f"{base_package}.{cd.package}" if cd.package else base_package
    imports: list[str] = []

    if cd.stereotype == "entity":
        imports.extend([
            "jakarta.persistence.*",
            "lombok.Data",
            "lombok.NoArgsConstructor",
            "lombok.AllArgsConstructor",
        ])
        annotations = ["@Data", "@NoArgsConstructor", "@AllArgsConstructor", "@Entity", f"@Table(name = \"{cd.class_name.lower()}\")"]
        extends = ""

        id_field = "    @Id\n    @GeneratedValue(strategy = GenerationType.IDENTITY)\n    private Long id;\n"
        dsl_fields = [f for f in cd.key_fields if f.lower() != "id"]
        key_fields_str = "\n".join(f"    private String {fld.replace('-', '_')};" for fld in dsl_fields) if dsl_fields else ""
        fields = id_field + key_fields_str
        method_area = ""
    elif cd.stereotype == "repository":
        imports.extend(["org.springframework.data.jpa.repository.JpaRepository", "org.springframework.stereotype.Repository"])
        if cd.depends_on:
            imports.append(f"{base_package}.entity.{cd.depends_on[0]}")
        annotations = ["@Repository"]
        extends = f" extends JpaRepository<{cd.depends_on[0] if cd.depends_on else 'Object'}, Long>"
        fields = ""
        method_area = ""
    elif cd.stereotype == "service":
        imports.extend([
            "org.springframework.stereotype.Service",
            "org.springframework.transaction.annotation.Transactional",
            "lombok.RequiredArgsConstructor",
        ])
        for dep in cd.depends_on:
            imports.append(f"{base_package}.repository.{dep}")
        annotations = ["@Service", "@RequiredArgsConstructor"]
        extends = ""
        repo_field = cd.depends_on[0] if cd.depends_on else ""
        repo_var = _java_var_name(repo_field) if repo_field else "repository"
        fields = f"    private final {repo_field} {repo_var};" if repo_field else ""

        methods = ""
        for m in cd.key_methods:
            safe_method = m.replace("-", "_").replace(" ", "_")
            methods += f"""
    @Transactional
    public void {safe_method}() {{
        // TODO: implement {safe_method}
    }}
"""
        method_area = methods
    elif cd.stereotype == "controller":
        imports.extend([
            "org.springframework.web.bind.annotation.*",
            "lombok.RequiredArgsConstructor",
        ])
        annotations = ["@RestController", "@RequestMapping(\"/api\")", "@RequiredArgsConstructor"]
        extends = ""
        # Reference the first service class from blueprint, or generate a generic one
        controller_service = cd.depends_on[0] if cd.depends_on else ""
        if controller_service:
            service_var = _java_var_name(controller_service)
            fields = f"    private final {controller_service} {service_var};"
        else:
            fields = ""
        method_area = f"""
    @GetMapping("/health")
    public String health() {{
        return "OK";
    }}
"""
    elif cd.stereotype == "config":
        imports.extend(["org.springframework.context.annotation.*", "org.springframework.context.annotation.Configuration"])
        annotations = ["@Configuration"]
        extends = ""
        fields = ""
        method_area = f"""
    @Bean
    public String {cd.class_name[0].lower() + cd.class_name[1:]}Marker() {{
        return "{cd.class_name} configured";
    }}
"""
    else:
        annotations = ["@org.springframework.stereotype.Component"]
        extends = ""
        fields = ""
        method_area = ""

    imports_str = "\n".join(f"import {i};" for i in sorted(imports))
    annotations_str = "\n".join(f"{a}" for a in annotations)
    class_kw = "interface" if cd.stereotype == "repository" else "class"

    return f"""package {pkg};

{imports_str}

{annotations_str}
public {class_kw} {cd.class_name}{extends} {{
{fields}
{method_area}
}}
"""


def _generate_middleware_configs(
    gen_ctx: GenerationContext, base_package: str, package_path: str,
    output_dir: Path, files: list[FileOutput], app_name: str = "app",
) -> None:
    """Generate proper @Configuration classes for each declared middleware type.
    Called in the fallback path after basic class stubs.
    """
    for mw in gen_ctx.m8.middleware:
        t = mw.type.upper()
        cfg = mw.config or {}
        imports: list[str] = []
        body = ""

        if t == "REDIS":
            imports = [
                "org.springframework.context.annotation.Bean",
                "org.springframework.context.annotation.Configuration",
                "org.springframework.data.redis.connection.RedisConnectionFactory",
                "org.springframework.data.redis.core.RedisTemplate",
                "org.springframework.data.redis.serializer.StringRedisSerializer",
            ]
            host = cfg.get("host", "localhost")
            port = cfg.get("port", 6379)
            body = f"""
    @Bean
    public RedisTemplate<String, Object> redisTemplate(RedisConnectionFactory connectionFactory) {{
        RedisTemplate<String, Object> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(new StringRedisSerializer());
        return template;
    }}
"""
        elif t == "RABBITMQ":
            imports = [
                "org.springframework.amqp.core.*",
                "org.springframework.context.annotation.Bean",
                "org.springframework.context.annotation.Configuration",
            ]
            # Map exchange name -> Java type class
            ex_type_map: dict[str, str] = {}
            exchange_bodies: list[str] = []
            for ex in mw.exchanges:
                ex_type_class = {
                    "TOPIC": "TopicExchange",
                    "DIRECT": "DirectExchange",
                    "FANOUT": "FanoutExchange",
                    "HEADERS": "HeadersExchange",
                }.get(ex.type.upper(), "TopicExchange")
                ex_type_map[ex.name] = ex_type_class
                bean = _safe_bean_name(ex.name)
                exchange_bodies.append(f"""
    @Bean
    public {ex_type_class} {bean}() {{
        return new {ex_type_class}("{ex.name}");
    }}
""")
            # Generate queue + binding beans
            queue_bodies: list[str] = []
            for q in mw.queues:
                q_bean = _safe_bean_name(q.name)
                ex_bean = _safe_bean_name(q.exchange)
                ex_type = ex_type_map.get(q.exchange, "TopicExchange")
                queue_bodies.append(f"""
    @Bean
    public Queue {q_bean}() {{
        return QueueBuilder.durable("{q.name}").build();
    }}
""")
                queue_bodies.append(f"""
    @Bean
    public Binding {q_bean}Binding(Queue {q_bean}, {ex_type} {ex_bean}) {{
        return BindingBuilder.bind({q_bean}).to({ex_bean}).with("{q.routingKey}");
    }}
""")
            body = "".join(exchange_bodies) + "".join(queue_bodies)
            if not body.strip():
                body = f"""
    @Bean
    public TopicExchange defaultExchange() {{
        return new TopicExchange("{app_name}.exchange");
    }}
"""
        elif t == "ELASTICSEARCH":
            imports = [
                "org.springframework.context.annotation.Bean",
                "org.springframework.context.annotation.Configuration",
                "org.elasticsearch.client.RestClient",
                "org.apache.http.HttpHost",
            ]
            host = cfg.get("host", "localhost")
            port = cfg.get("port", 9200)
            body = f"""
    @Bean
    public RestClient restClient() {{
        return RestClient.builder(new HttpHost("{host}", {port}, "http")).build();
    }}
"""
        elif t == "NACOS":
            # Nacos config is handled via bootstrap.yml + starter dependency
            imports = [
                "org.springframework.context.annotation.Configuration",
            ]
            body = """
    // Nacos configuration is handled via spring-cloud-starter-alibaba-nacos-config
    // and bootstrap.yml. No additional beans needed.
"""

        if not imports:
            continue

        imports_str = "\n".join(f"import {i};" for i in sorted(imports))
        class_name = f"{t.capitalize()}Config"
        java = f"""package {base_package}.config;

{imports_str}

@Configuration
public class {class_name} {{
{body}
}}
"""
        path = f"src/main/java/{package_path}/config/{class_name}.java"
        files.append(FileOutput(path=path, content=java))
        _write_file(output_dir / path, java)


def _safe_bean_name(name: str) -> str:
    """Convert a dotted name like 'order.exchange' to a valid Java bean name."""
    sanitized = name.replace(".", "_").replace("-", "_")
    # Ensure it starts with a lowercase letter
    if sanitized and not sanitized[0].isalpha():
        sanitized = "mq_" + sanitized
    return sanitized
