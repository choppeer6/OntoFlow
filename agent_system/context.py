from __future__ import annotations

import re
from dataclasses import dataclass, field

from agent_system.models import (
    M1Model,
    M2Model,
    M3Model,
    M4Model,
    M5Model,
    M6Model,
    M7Model,
    QualityConstraintModel,
)


def _parse_timeout_seconds(timeout_str: str | None) -> int | None:
    """将 '3s'、'30s' 等字符串解析为秒数整数，解析失败返回 None。"""
    if not timeout_str:
        return None
    match = re.fullmatch(r"(\d+)s", timeout_str.strip())
    if match:
        return int(match.group(1))
    return None


@dataclass
class GenerationContext:
    """跨模型生成上下文，聚合所有 DSL Model 与反向索引。

    由 IntegrationService 在执行前构建，通过 TaskDispatcher 注入每个 Worker，
    使 Worker 能感知其他模型的信息，从而生成跨模型关联代码。
    """

    base_package: str
    m1: M1Model
    m2: M2Model
    m3: M3Model
    m4: M4Model
    m5: M5Model
    m6: M6Model
    m7: M7Model

    # --- 反向索引 ---
    # behavior_name -> [actor_name, ...]  (哪些 Actor 有权调用该 Behavior)
    behavior_to_actors: dict[str, list[str]] = field(default_factory=dict)
    # behavior_name -> QualityConstraintModel  (该 Behavior 的质量约束)
    behavior_to_quality: dict[str, QualityConstraintModel] = field(default_factory=dict)
    # behavior_name -> [onFailure_action, ...]  (该 Behavior 的补偿动作列表)
    behavior_to_compensation_actions: dict[str, list[str]] = field(default_factory=dict)
    # scenario_name -> [CompensationClassName, ...]  (该 Scenario 需要注入的补偿类)
    scenario_to_compensation_classes: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def build(cls, base_package: str, m1: M1Model, m2: M2Model, m3: M3Model,
              m4: M4Model, m5: M5Model, m6: M6Model, m7: M7Model) -> "GenerationContext":
        """从各 DSL Model 构建 GenerationContext，同时计算所有反向索引。"""
        ctx = cls(
            base_package=base_package,
            m1=m1, m2=m2, m3=m3, m4=m4, m5=m5, m6=m6, m7=m7,
        )
        ctx._build_behavior_to_actors()
        ctx._build_behavior_to_quality()
        ctx._build_behavior_to_compensation_actions()
        ctx._build_scenario_to_compensation_classes()
        return ctx

    # ------------------------------------------------------------------
    # 反向索引构建
    # ------------------------------------------------------------------

    def _build_behavior_to_actors(self) -> None:
        """从 M5 actors 构建 behavior_name -> [actor_name] 的反向映射。"""
        result: dict[str, list[str]] = {}
        for actor_name, actor in self.m5.actors.items():
            for permission in actor.permissions:
                if permission in self.m2.behaviors:
                    result.setdefault(permission, []).append(actor_name)
        self.behavior_to_actors = result

    def _build_behavior_to_quality(self) -> None:
        """从 M7 quality 构建 behavior_name -> QualityConstraintModel 的映射。"""
        self.behavior_to_quality = {
            name: constraint
            for name, constraint in self.m7.quality.items()
            if name in self.m2.behaviors
        }

    def _build_behavior_to_compensation_actions(self) -> None:
        """从 M6 compensations 构建 behavior_name -> [onFailure actions] 的映射。"""
        self.behavior_to_compensation_actions = {
            name: comp.onFailure
            for name, comp in self.m6.compensations.items()
            if name in self.m2.behaviors
        }

    def _build_scenario_to_compensation_classes(self) -> None:
        """
        从 M4 scenarios 的 compensation 字段推导出每个 Scenario 需要注入的
        Compensation 类名列表。

        规则：scenario.compensation 中的每个名字，若在 M6 compensations 中存在，
        则对应类名为 '{name}Compensation'。
        """
        result: dict[str, list[str]] = {}
        for scenario_name, scenario in self.m4.scenarios.items():
            classes: list[str] = []
            for comp_name in scenario.compensation:
                if comp_name in self.m6.compensations:
                    # M6 key 是 Behavior 名，类名为 BehaviorNameCompensation
                    classes.append(f"{comp_name}Compensation")
                # 若不在 M6，comp_name 可能只是注释提示，跳过
            if classes:
                result[scenario_name] = classes
        self.scenario_to_compensation_classes = result

    # ------------------------------------------------------------------
    # 便捷查询方法
    # ------------------------------------------------------------------

    def get_quality(self, behavior_name: str) -> QualityConstraintModel | None:
        """获取 behavior 对应的质量约束，不存在返回 None。"""
        return self.behavior_to_quality.get(behavior_name)

    def get_actors_for_behavior(self, behavior_name: str) -> list[str]:
        """获取有权调用 behavior 的 actor 列表。"""
        return self.behavior_to_actors.get(behavior_name, [])

    def get_compensation_classes_for_scenario(self, scenario_name: str) -> list[str]:
        """获取 scenario 需要注入的 Compensation 类名列表。"""
        return self.scenario_to_compensation_classes.get(scenario_name, [])

    def parse_timeout_seconds(self, behavior_name: str) -> int | None:
        """将 behavior 的 timeout 字符串解析为秒数，不存在或解析失败返回 None。"""
        quality = self.get_quality(behavior_name)
        if quality is None:
            return None
        return _parse_timeout_seconds(quality.timeout)
