from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, Field


class LifecycleModel(BaseModel):
    states: List[str] = Field(default_factory=list)


class EntityModel(BaseModel):
    attributes: Dict[str, str] = Field(default_factory=dict)
    lifecycle: LifecycleModel = Field(default_factory=LifecycleModel)
    constraints: List[str] = Field(default_factory=list)


class M1Model(BaseModel):
    entities: Dict[str, EntityModel] = Field(default_factory=dict)


class BehaviorModel(BaseModel):
    target: str
    preconditions: List[str] = Field(default_factory=list)
    postconditions: List[str] = Field(default_factory=list)
    emits: List[str] = Field(default_factory=list)
    custom_logic: str | None = None


class M2Model(BaseModel):
    behaviors: Dict[str, BehaviorModel] = Field(default_factory=dict)


class RuleModel(BaseModel):
    input: str
    output: str
    expression: str


class M3Model(BaseModel):
    rules: Dict[str, RuleModel] = Field(default_factory=dict)


class ScenarioModel(BaseModel):
    steps: List[str] = Field(default_factory=list)
    compensation: List[str] = Field(default_factory=list)


class M4Model(BaseModel):
    scenarios: Dict[str, ScenarioModel] = Field(default_factory=dict)


class ActorModel(BaseModel):
    permissions: List[str] = Field(default_factory=list)


class M5Model(BaseModel):
    actors: Dict[str, ActorModel] = Field(default_factory=dict)


class CompensationActionModel(BaseModel):
    onFailure: List[str] = Field(default_factory=list)


class M6Model(BaseModel):
    compensations: Dict[str, CompensationActionModel] = Field(default_factory=dict)


class QualityConstraintModel(BaseModel):
    timeout: str | None = None
    retry: int | None = None
    idempotent: bool | None = None
    audit: bool | None = None


class M7Model(BaseModel):
    quality: Dict[str, QualityConstraintModel] = Field(default_factory=dict)


class ProjectModel(BaseModel):
    m1: M1Model = Field(default_factory=M1Model)
    m2: M2Model = Field(default_factory=M2Model)
    m3: M3Model = Field(default_factory=M3Model)
    m4: M4Model = Field(default_factory=M4Model)
    m5: M5Model = Field(default_factory=M5Model)
    m6: M6Model = Field(default_factory=M6Model)
    m7: M7Model = Field(default_factory=M7Model)


class PlannerTask(BaseModel):
    id: str
    type: str
    target: str
    depends_on: List[str] = Field(default_factory=list)
