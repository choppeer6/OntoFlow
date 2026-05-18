from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agent_system.context import GenerationContext
from agent_system.models import BehaviorModel, PlannerTask, ProjectModel
from agent_system.project_layout import GeneratedArtifact, ProjectLayout
from agent_system.workers.actor_worker import ActorWorker
from agent_system.workers.behavior_worker import BehaviorWorker
from agent_system.workers.compensation_worker import CompensationWorker
from agent_system.workers.controller_worker import ControllerWorker
from agent_system.workers.entity_worker import EntityWorker
from agent_system.workers.quality_worker import QualityWorker
from agent_system.workers.repository_worker import RepositoryWorker
from agent_system.workers.rule_worker import RuleWorker
from agent_system.workers.scenario_worker import ScenarioWorker


@dataclass
class TaskExecutionContext:
    project_model: ProjectModel
    layout: ProjectLayout
    java_root: Path
    generation_context: GenerationContext | None = None


class TaskDispatcher:
    def __init__(self, context: TaskExecutionContext) -> None:
        self.context = context
        self.gen_ctx = context.generation_context
        self.entity_worker = EntityWorker(context.layout.base_package)
        self.behavior_worker = BehaviorWorker(context.layout.base_package)
        self.rule_worker = RuleWorker(context.layout.base_package)
        self.scenario_worker = ScenarioWorker(context.layout.base_package)
        self.actor_worker = ActorWorker(context.layout.base_package)
        self.compensation_worker = CompensationWorker(context.layout.base_package)
        self.quality_worker = QualityWorker(context.layout.base_package)
        self.repository_worker = RepositoryWorker(context.layout.base_package)
        self.controller_worker = ControllerWorker(context.layout.base_package)

        # 记录已为哪些 target entity 生成过 Service，避免同 target 多 Behavior 重复写文件
        self._generated_service_targets: set[str] = set()

        # 预先按 entity target 分组所有 Behavior，供首次遇到时一次性合并生成
        self._behaviors_by_target: dict[str, dict[str, BehaviorModel]] = {}
        for b_name, behavior in context.project_model.m2.behaviors.items():
            self._behaviors_by_target.setdefault(behavior.target, {})[b_name] = behavior

    def execute(self, task: PlannerTask) -> list[GeneratedArtifact]:
        if task.type == "entity":
            return self._execute_entity_task(task)
        if task.type == "behavior":
            return self._execute_behavior_task(task)
        if task.type == "rule":
            return self._execute_rule_task(task)
        if task.type == "scenario":
            return self._execute_scenario_task(task)
        if task.type == "actor":
            return self._execute_actor_task(task)
        if task.type == "compensation":
            return self._execute_compensation_task(task)
        if task.type == "quality":
            return self._execute_quality_task(task)
        if task.type == "repository":
            return self._execute_repository_task(task)
        if task.type == "controller":
            return self._execute_controller_task(task)
        raise ValueError(f"Unsupported task type: {task.type}")

    def _execute_entity_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        entity = self.context.project_model.m1.entities.get(task.target)
        if not entity:
            raise ValueError(f"Unknown entity task target: {task.target}")

        artifacts: list[GeneratedArtifact] = []
        enum_artifact = self.entity_worker.build_enum_artifact(task.target, entity)
        if enum_artifact:
            relative_path, content = enum_artifact
            artifacts.append(GeneratedArtifact(relative_path=relative_path, content=content))

        relative_path, content = self.entity_worker.build_entity_artifact(task.target, entity)
        artifacts.append(GeneratedArtifact(relative_path=relative_path, content=content))
        return artifacts

    def _execute_behavior_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        behavior = self.context.project_model.m2.behaviors.get(task.target)
        if not behavior:
            raise ValueError(f"Unknown behavior task target: {task.target}")

        target_entity_name = behavior.target
        # 若该 target 的 Service 已生成，跳过（避免同 target 多 Behavior 覆盖写）
        if target_entity_name in self._generated_service_targets:
            return []

        target_entity = self.context.project_model.m1.entities.get(target_entity_name)
        if not target_entity:
            raise ValueError(
                f"Behavior '{task.target}' references unknown target entity '{target_entity_name}'"
            )

        # 一次性把该 target 下所有 Behavior 合并生成
        all_behaviors = self._behaviors_by_target[target_entity_name]
        relative_path, content = self.behavior_worker.build_service_artifact(
            all_behaviors,
            target_entity_name,
            target_entity,
            self.gen_ctx,
        )
        self._generated_service_targets.add(target_entity_name)
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_rule_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        rule = self.context.project_model.m3.rules.get(task.target)
        if not rule:
            raise ValueError(f"Unknown rule task target: {task.target}")

        if rule.input not in self.context.project_model.m1.entities:
            raise ValueError(f"Rule '{task.target}' references unknown input entity '{rule.input}'")

        relative_path, content = self.rule_worker.build_rule_artifact(task.target, rule)
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_scenario_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        scenario = self.context.project_model.m4.scenarios.get(task.target)
        if not scenario:
            raise ValueError(f"Unknown scenario task target: {task.target}")

        relative_path, content = self.scenario_worker.build_scenario_artifact(
            task.target,
            scenario,
            self.gen_ctx,
        )
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_actor_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        actor = self.context.project_model.m5.actors.get(task.target)
        if not actor:
            raise ValueError(f"Unknown actor task target: {task.target}")

        relative_path, content = self.actor_worker.build_actor_artifact(task.target, actor)
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_compensation_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        compensation = self.context.project_model.m6.compensations.get(task.target)
        if not compensation:
            raise ValueError(f"Unknown compensation task target: {task.target}")

        relative_path, content = self.compensation_worker.build_compensation_artifact(
            task.target,
            compensation,
        )
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_quality_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        quality = self.context.project_model.m7.quality.get(task.target)
        if not quality:
            raise ValueError(f"Unknown quality task target: {task.target}")

        relative_path, content = self.quality_worker.build_quality_artifact(
            task.target,
            quality,
        )
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_repository_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        entity = self.context.project_model.m1.entities.get(task.target)
        if not entity:
            raise ValueError(f"Unknown entity task target for repository: {task.target}")

        relative_path, content = self.repository_worker.build_repository_artifact(
            task.target,
            entity,
        )
        return [GeneratedArtifact(relative_path=relative_path, content=content)]

    def _execute_controller_task(self, task: PlannerTask) -> list[GeneratedArtifact]:
        entity = self.context.project_model.m1.entities.get(task.target)
        if not entity:
            raise ValueError(f"Unknown entity task target for controller: {task.target}")

        # 找出相关的 behaviors
        behaviors = {}
        for b_name, b_model in self.context.project_model.m2.behaviors.items():
            if b_model.target == task.target:
                behaviors[b_name] = b_model
                
        # 找出相关的 scenarios
        scenarios = {}
        for s_name, s_model in self.context.project_model.m4.scenarios.items():
            if s_model.steps:
                first_b = self.context.project_model.m2.behaviors.get(s_model.steps[0])
                if first_b and first_b.target == task.target:
                    scenarios[s_name] = s_model

        relative_path, content = self.controller_worker.build_controller_artifact(
            task.target,
            entity,
            behaviors,
            scenarios,
            self.gen_ctx,
        )
        return [GeneratedArtifact(relative_path=relative_path, content=content)]
