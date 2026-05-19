from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from agent_system.models_v2 import (
    M1ModelV2, M2ModelV2, M3ModelV2, M4ModelV2,
    M5ModelV2, M6ModelV2, M7ModelV2, M8ModelV2,
)


@dataclass
class GenerationContext:
    """跨模型生成上下文，聚合所有 M1~M8 DSL 模型及反向索引。

    由流水线在 Analyst 阶段后构建，供后续 Agent 使用。
    """

    m1: M1ModelV2
    m2: M2ModelV2
    m3: M3ModelV2
    m4: M4ModelV2
    m5: M5ModelV2
    m6: M6ModelV2
    m7: M7ModelV2
    m8: M8ModelV2

    # 反向索引：behavior_id -> actor names
    behavior_to_actors: Dict[str, List[str]] = field(default_factory=dict)
    # 反向索引：behavior_id -> applied rule IDs
    behavior_to_rules: Dict[str, List[str]] = field(default_factory=dict)

    @classmethod
    def build(cls, models: dict) -> "GenerationContext":
        """从 load_project() 返回的 dict 构建 GenerationContext。"""
        ctx = cls(
            m1=models.get("m1", M1ModelV2()),
            m2=models.get("m2", M2ModelV2()),
            m3=models.get("m3", M3ModelV2()),
            m4=models.get("m4", M4ModelV2()),
            m5=models.get("m5", M5ModelV2()),
            m6=models.get("m6", M6ModelV2()),
            m7=models.get("m7", M7ModelV2()),
            m8=models.get("m8", M8ModelV2()),
        )
        ctx._build_behavior_to_actors()
        ctx._build_behavior_to_rules()
        return ctx

    def _build_behavior_to_actors(self) -> None:
        """从 M5 actors 构建 behavior_id -> [actor_name] 的反向映射。"""
        behavior_ids = {b.id for b in self.m2.behaviors}
        result: Dict[str, List[str]] = {}
        for actor in self.m5.actors:
            for role in self.m5.roles:
                if role.roleId in actor.roles:
                    for perm_id in role.permissions:
                        perm = next(
                            (p for p in self.m5.permissions if p.permissionId == perm_id),
                            None,
                        )
                        if perm and perm.targetRef in behavior_ids:
                            result.setdefault(perm.targetRef, []).append(actor.name)
        self.behavior_to_actors = result

    def _build_behavior_to_rules(self) -> None:
        """从 M2 behaviors 的 appliedRules 构建 behavior_id -> [rule_id] 映射。"""
        result: Dict[str, List[str]] = {}
        for behavior in self.m2.behaviors:
            if behavior.appliedRules:
                result[behavior.id] = behavior.appliedRules
        self.behavior_to_rules = result
