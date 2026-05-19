from __future__ import annotations

from pathlib import Path

import yaml

from agent_system.models_v2 import (
    M1ModelV2, M2ModelV2, M3ModelV2, M4ModelV2,
    M5ModelV2, M6ModelV2, M7ModelV2, M8ModelV2,
)


def _load_v2_yaml(dsl_dir: Path, filename: str, model_cls: type):
    """Load a v2 YAML file and validate it with the given Pydantic model."""
    path = dsl_dir / filename
    if not path.exists():
        return model_cls()
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return model_cls.model_validate(data)


def load_m1_model(dsl_dir: Path) -> M1ModelV2:
    return _load_v2_yaml(dsl_dir, "m1-object-model.yaml", M1ModelV2)


def load_m2_model(dsl_dir: Path) -> M2ModelV2:
    return _load_v2_yaml(dsl_dir, "m2-behavior-model.yaml", M2ModelV2)


def load_m3_model(dsl_dir: Path) -> M3ModelV2:
    return _load_v2_yaml(dsl_dir, "m3-rule-model.yaml", M3ModelV2)


def load_m4_model(dsl_dir: Path) -> M4ModelV2:
    return _load_v2_yaml(dsl_dir, "m4-scenario-model.yaml", M4ModelV2)


def load_m5_model(dsl_dir: Path) -> M5ModelV2:
    return _load_v2_yaml(dsl_dir, "m5-actor-model.yaml", M5ModelV2)


def load_m6_model(dsl_dir: Path) -> M6ModelV2:
    return _load_v2_yaml(dsl_dir, "m6-compensation-model.yaml", M6ModelV2)


def load_m7_model(dsl_dir: Path) -> M7ModelV2:
    return _load_v2_yaml(dsl_dir, "m7-quality-model.yaml", M7ModelV2)


def load_m8_model(dsl_dir: Path) -> M8ModelV2:
    return _load_v2_yaml(dsl_dir, "m8-middleware-model.yaml", M8ModelV2)


def load_project(dsl_dir: str | Path) -> dict:
    """Load all M1~M8 models from a DSL directory.

    Returns a dict keyed by model name: 'm1', 'm2', ..., 'm8'.
    Only v2 format is supported; v1 (m1.yaml etc.) has been removed.
    """
    dsl_path = Path(dsl_dir)
    return {
        "m1": load_m1_model(dsl_path),
        "m2": load_m2_model(dsl_path),
        "m3": load_m3_model(dsl_path),
        "m4": load_m4_model(dsl_path),
        "m5": load_m5_model(dsl_path),
        "m6": load_m6_model(dsl_path),
        "m7": load_m7_model(dsl_path),
        "m8": load_m8_model(dsl_path),
    }
