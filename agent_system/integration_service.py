from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agent_system.context import GenerationContext
from agent_system.models import ProjectModel
from agent_system.planner import build_tasks
from agent_system.project_layout import GeneratedArtifact, ProjectLayout
from agent_system.task_dispatcher import TaskDispatcher, TaskExecutionContext


@dataclass
class IntegrationResult:
    project_dir: Path
    tasks_executed: list[str] = field(default_factory=list)
    generated_files: list[str] = field(default_factory=list)
    created_base_files: list[str] = field(default_factory=list)


class IntegrationService:
    def integrate(
        self,
        project_model: ProjectModel,
        output_dir: Path,
        layout: ProjectLayout,
        *,
        gen_ctx: GenerationContext | None = None,
        tasks: list | None = None,
    ) -> IntegrationResult:
        project_dir = output_dir
        java_root = project_dir / "src" / "main" / "java" / Path(layout.package_path)
        resources_root = project_dir / "src" / "main" / "resources"

        self._ensure_directories(java_root, resources_root)
        self._write_file(project_dir / "pom.xml", self.render_pom(layout))
        self._write_file(java_root / "DemoApplication.java", self.render_application(layout.base_package))
        self._write_file(resources_root / "application.yml", self.render_application_yml(layout))

        if tasks is None:
            tasks = build_tasks(project_model)
        if gen_ctx is None:
            gen_ctx = GenerationContext.build(
                base_package=layout.base_package,
                m1=project_model.m1,
                m2=project_model.m2,
                m3=project_model.m3,
                m4=project_model.m4,
                m5=project_model.m5,
                m6=project_model.m6,
                m7=project_model.m7,
            )
        dispatcher = TaskDispatcher(
            TaskExecutionContext(
                project_model=project_model,
                layout=layout,
                java_root=java_root,
                generation_context=gen_ctx,
            )
        )

        result = IntegrationResult(project_dir=project_dir)
        result.generated_files.extend(
            [
                "pom.xml",
                f"{layout.package_path}/DemoApplication.java",
                "resources/application.yml",
            ]
        )
        result.created_base_files.extend(result.generated_files)

        for task in tasks:
            result.tasks_executed.append(f"{task.id}:{task.type}:{task.target}")
            artifacts = dispatcher.execute(task)
            for artifact in artifacts:
                self._write_artifact(java_root, artifact)
                result.generated_files.append(artifact.relative_path)

        return result

    def prepare_dirs(
        self,
        output_dir: Path,
        layout: ProjectLayout,
    ) -> tuple[Path, Path, Path]:
        """计算并创建项目目录结构，返回 (project_dir, java_root, resources_root)。"""
        project_dir = output_dir
        java_root = project_dir / "src" / "main" / "java" / Path(layout.package_path)
        resources_root = project_dir / "src" / "main" / "resources"
        self._ensure_directories(java_root, resources_root)
        return project_dir, java_root, resources_root

    def write_base_files(
        self,
        project_dir: Path,
        java_root: Path,
        resources_root: Path,
        layout: ProjectLayout,
    ) -> None:
        """写入 pom.xml、DemoApplication.java、application.yml 三个基础文件。"""
        self._write_file(project_dir / "pom.xml", self.render_pom(layout))
        self._write_file(java_root / "DemoApplication.java", self.render_application(layout.base_package))
        self._write_file(resources_root / "application.yml", self.render_application_yml(layout))

    def _ensure_directories(self, java_root: Path, resources_root: Path) -> None:
        for path in [
            java_root / "domain",
            java_root / "service",
            java_root / "rule",
            java_root / "workflow",
            java_root / "security",
            java_root / "compensation",
            java_root / "quality",
            java_root / "config",
            resources_root,
        ]:
            path.mkdir(parents=True, exist_ok=True)

    def _write_artifact(self, java_root: Path, artifact: GeneratedArtifact) -> None:
        self._write_file(java_root / artifact.relative_path, artifact.content)

    def _write_file(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    def render_pom(self, layout: ProjectLayout) -> str:
        return f"""<project xmlns="http://maven.apache.org/POM/4.0.0"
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
    <artifactId>{layout.app_name}</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <name>{layout.app_name}</name>
    <description>Generated by OntoAgent</description>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-jpa</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.retry</groupId>
            <artifactId>spring-retry</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-aspects</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
"""

    def render_application(self, base_package: str) -> str:
        return f"""package {base_package};

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoApplication {{

    public static void main(String[] args) {{
        SpringApplication.run(DemoApplication.class, args);
    }}
}}
"""

    def render_application_yml(self, layout: ProjectLayout) -> str:
        return f"""spring:
  application:
    name: {layout.app_name}
"""
