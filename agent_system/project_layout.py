from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GeneratedArtifact:
    relative_path: str
    content: str


@dataclass
class ProjectLayout:
    base_package: str = "com.example.demo"
    app_name: str = "demo-app"
    artifacts: list[GeneratedArtifact] = field(default_factory=list)

    @property
    def package_path(self) -> str:
        return self.base_package.replace(".", "/")
