from __future__ import annotations

from pathlib import Path

from agent_system.integration_service import IntegrationResult, IntegrationService
from agent_system.models import M1Model, ProjectModel
from agent_system.project_layout import ProjectLayout


def generate_project(m1_model: M1Model, output_dir: Path, layout: ProjectLayout | None = None) -> Path:
    project_model = ProjectModel(m1=m1_model)
    result = generate_project_from_model(project_model, output_dir, layout)
    return result.project_dir


def generate_project_from_model(
    project_model: ProjectModel,
    output_dir: Path,
    layout: ProjectLayout | None = None,
) -> IntegrationResult:
    layout = layout or ProjectLayout()
    return IntegrationService().integrate(project_model, output_dir, layout)
