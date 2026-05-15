from __future__ import annotations

from pathlib import Path

import yaml

from agent_system.models import M1Model, M2Model, M3Model, M4Model, M5Model, M6Model, M7Model, ProjectModel


def load_m1_model(dsl_dir: Path) -> M1Model:
    m1_path = dsl_dir / "m1.yaml"
    if not m1_path.exists():
        raise FileNotFoundError(f"Missing DSL file: {m1_path}")

    with m1_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M1Model.model_validate(data)


def load_m2_model(dsl_dir: Path) -> M2Model:
    m2_path = dsl_dir / "m2.yaml"
    if not m2_path.exists():
        return M2Model()

    with m2_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M2Model.model_validate(data)


def load_project_model(dsl_dir: Path) -> ProjectModel:
    return ProjectModel(
        m1=load_m1_model(dsl_dir),
        m2=load_m2_model(dsl_dir),
        m3=load_m3_model(dsl_dir),
        m4=load_m4_model(dsl_dir),
        m5=load_m5_model(dsl_dir),
        m6=load_m6_model(dsl_dir),
        m7=load_m7_model(dsl_dir),
    )


def load_m3_model(dsl_dir: Path) -> M3Model:
    m3_path = dsl_dir / "m3.yaml"
    if not m3_path.exists():
        return M3Model()

    with m3_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M3Model.model_validate(data)


def load_m4_model(dsl_dir: Path) -> M4Model:
    m4_path = dsl_dir / "m4.yaml"
    if not m4_path.exists():
        return M4Model()

    with m4_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M4Model.model_validate(data)


def load_m5_model(dsl_dir: Path) -> M5Model:
    m5_path = dsl_dir / "m5.yaml"
    if not m5_path.exists():
        return M5Model()

    with m5_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M5Model.model_validate(data)


def load_m6_model(dsl_dir: Path) -> M6Model:
    m6_path = dsl_dir / "m6.yaml"
    if not m6_path.exists():
        return M6Model()

    with m6_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M6Model.model_validate(data)


def load_m7_model(dsl_dir: Path) -> M7Model:
    m7_path = dsl_dir / "m7.yaml"
    if not m7_path.exists():
        return M7Model()

    with m7_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M7Model.model_validate(data)
