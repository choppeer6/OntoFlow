from __future__ import annotations

from pathlib import Path

import yaml

from agent_system.models import M1Model, M2Model, M3Model, M4Model, M5Model, M6Model, M7Model, ProjectModel


def load_m1_model(dsl_dir: Path) -> M1Model:
    m1_v2_path = dsl_dir / "m1-object-model.yaml"
    m1_path = dsl_dir / "m1.yaml"
    
    if m1_v2_path.exists():
        with m1_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m1
        return convert_m1(data, dsl_dir)
        
    if not m1_path.exists():
        raise FileNotFoundError(f"Missing DSL file: {m1_path} or {m1_v2_path}")

    with m1_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M1Model.model_validate(data)


def load_m2_model(dsl_dir: Path) -> M2Model:
    m2_v2_path = dsl_dir / "m2-behavior-model.yaml"
    m2_path = dsl_dir / "m2.yaml"
    
    if m2_v2_path.exists():
        with m2_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m2
        return convert_m2(data, dsl_dir)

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
    m3_v2_path = dsl_dir / "m3-rule-model.yaml"
    m3_path = dsl_dir / "m3.yaml"
    
    if m3_v2_path.exists():
        with m3_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m3
        return convert_m3(data, dsl_dir)

    if not m3_path.exists():
        return M3Model()

    with m3_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M3Model.model_validate(data)


def load_m4_model(dsl_dir: Path) -> M4Model:
    m4_v2_path = dsl_dir / "m4-scenario-model.yaml"
    m4_path = dsl_dir / "m4.yaml"
    
    if m4_v2_path.exists():
        with m4_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m4
        return convert_m4(data, dsl_dir)

    if not m4_path.exists():
        return M4Model()

    with m4_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M4Model.model_validate(data)


def load_m5_model(dsl_dir: Path) -> M5Model:
    m5_v2_path = dsl_dir / "m5-actor-model.yaml"
    m5_path = dsl_dir / "m5.yaml"

    if m5_v2_path.exists():
        with m5_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m5
        return convert_m5(data, dsl_dir)

    if not m5_path.exists():
        return M5Model()

    with m5_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M5Model.model_validate(data)


def load_m6_model(dsl_dir: Path) -> M6Model:
    m6_v2_path = dsl_dir / "m6-compensation-model.yaml"
    m6_path = dsl_dir / "m6.yaml"

    if m6_v2_path.exists():
        with m6_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m6
        return convert_m6(data, dsl_dir)

    if not m6_path.exists():
        return M6Model()

    with m6_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M6Model.model_validate(data)


def load_m7_model(dsl_dir: Path) -> M7Model:
    m7_v2_path = dsl_dir / "m7-quality-model.yaml"
    m7_path = dsl_dir / "m7.yaml"

    if m7_v2_path.exists():
        with m7_v2_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        from agent_system.v2_converter import convert_m7
        return convert_m7(data, dsl_dir)

    if not m7_path.exists():
        return M7Model()

    with m7_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    return M7Model.model_validate(data)
