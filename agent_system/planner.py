from __future__ import annotations

from agent_system.models import PlannerTask, ProjectModel


class DslValidationError(ValueError):
    """DSL 跨模型一致性校验失败时抛出。"""


def validate_project(project: ProjectModel) -> None:
    """校验 M1~M7 之间的跨模型引用一致性，发现问题时抛出 DslValidationError。"""
    errors: list[str] = []

    entity_names = set(project.m1.entities.keys())
    behavior_names = set(project.m2.behaviors.keys())
    rule_names = set(project.m3.rules.keys())

    # M2: Behavior.target 必须在 M1 entities 中
    for b_name, behavior in project.m2.behaviors.items():
        if behavior.target not in entity_names:
            errors.append(
                f"M2 Behavior '{b_name}' references unknown target entity '{behavior.target}'"
            )

    # M3: Rule.input 必须在 M1 entities 中
    for r_name, rule in project.m3.rules.items():
        if rule.input not in entity_names:
            errors.append(
                f"M3 Rule '{r_name}' references unknown input entity '{rule.input}'"
            )

    # M4: Scenario.steps 中每个名字必须在 M2 behaviors 中
    for s_name, scenario in project.m4.scenarios.items():
        for step in scenario.steps:
            if step not in behavior_names:
                errors.append(
                    f"M4 Scenario '{s_name}' step '{step}' is not defined in M2 behaviors"
                )

    # M5: Actor.permissions 中每个名字必须在 M2 behaviors 或 M3 rules 中
    for a_name, actor in project.m5.actors.items():
        for perm in actor.permissions:
            if perm not in behavior_names and perm not in rule_names:
                errors.append(
                    f"M5 Actor '{a_name}' permission '{perm}' is not defined in M2 behaviors or M3 rules"
                )

    # M6: Compensation key 必须在 M2 behaviors 中
    for c_name in project.m6.compensations:
        if c_name not in behavior_names:
            errors.append(
                f"M6 Compensation key '{c_name}' is not defined in M2 behaviors"
            )

    # M7: Quality key 必须在 M2 behaviors 中
    for q_name in project.m7.quality:
        if q_name not in behavior_names:
            errors.append(
                f"M7 Quality key '{q_name}' is not defined in M2 behaviors"
            )

    if errors:
        detail = "\n  - ".join(errors)
        raise DslValidationError(f"DSL validation failed with {len(errors)} error(s):\n  - {detail}")


def build_tasks(project_model: ProjectModel) -> list[PlannerTask]:
    validate_project(project_model)
    tasks: list[PlannerTask] = []
    task_ids_by_entity: dict[str, str] = {}
    task_ids_by_behavior: dict[str, str] = {}
    task_ids_by_rule: dict[str, str] = {}
    task_ids_by_scenario: dict[str, str] = {}
    task_ids_by_compensation: dict[str, str] = {}
    task_ids_by_repository: dict[str, str] = {}
    next_id = 1

    for entity_name in project_model.m1.entities.keys():
        task_id = f"T{next_id}"
        tasks.append(
            PlannerTask(
                id=task_id,
                type="entity",
                target=entity_name,
            )
        )
        task_ids_by_entity[entity_name] = task_id
        next_id += 1
        
        # 为每个 entity 生成一个 repository 任务
        repo_task_id = f"T{next_id}"
        tasks.append(
            PlannerTask(
                id=repo_task_id,
                type="repository",
                target=entity_name,
                depends_on=[task_id],
            )
        )
        task_ids_by_repository[entity_name] = repo_task_id
        next_id += 1

    for behavior_name, behavior in project_model.m2.behaviors.items():
        depends_on = []
        entity_task_id = task_ids_by_entity.get(behavior.target)
        if entity_task_id:
            depends_on.append(entity_task_id)

        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="behavior",
                target=behavior_name,
                depends_on=depends_on,
            )
        )
        task_ids_by_behavior[behavior_name] = f"T{next_id}"
        next_id += 1

    for rule_name, rule in project_model.m3.rules.items():
        depends_on = []
        entity_task_id = task_ids_by_entity.get(rule.input)
        if entity_task_id:
            depends_on.append(entity_task_id)

        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="rule",
                target=rule_name,
                depends_on=depends_on,
            )
        )
        task_ids_by_rule[rule_name] = f"T{next_id}"
        next_id += 1

    for scenario_name, scenario in project_model.m4.scenarios.items():
        depends_on = [
            task_ids_by_behavior[step_name]
            for step_name in scenario.steps
            if step_name in task_ids_by_behavior
        ]

        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="scenario",
                target=scenario_name,
                depends_on=depends_on,
            )
        )
        task_ids_by_scenario[scenario_name] = f"T{next_id}"
        next_id += 1

    for actor_name, actor in project_model.m5.actors.items():
        depends_on = []
        for permission in actor.permissions:
            if permission in task_ids_by_behavior:
                depends_on.append(task_ids_by_behavior[permission])
            elif permission in task_ids_by_rule:
                depends_on.append(task_ids_by_rule[permission])

        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="actor",
                target=actor_name,
                depends_on=depends_on,
            )
        )
        next_id += 1

    for compensation_name, compensation in project_model.m6.compensations.items():
        depends_on = []
        if compensation_name in task_ids_by_behavior:
            depends_on.append(task_ids_by_behavior[compensation_name])
        for action_name in compensation.onFailure:
            if action_name in task_ids_by_behavior:
                depends_on.append(task_ids_by_behavior[action_name])
            elif action_name in task_ids_by_scenario:
                depends_on.append(task_ids_by_scenario[action_name])

        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="compensation",
                target=compensation_name,
                depends_on=list(dict.fromkeys(depends_on)),
            )
        )
        task_ids_by_compensation[compensation_name] = f"T{next_id}"
        next_id += 1

    for quality_name in project_model.m7.quality.keys():
        depends_on = []
        if quality_name in task_ids_by_behavior:
            depends_on.append(task_ids_by_behavior[quality_name])
        if quality_name in task_ids_by_compensation:
            depends_on.append(task_ids_by_compensation[quality_name])

        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="quality",
                target=quality_name,
                depends_on=list(dict.fromkeys(depends_on)),
            )
        )
        next_id += 1

    # 在所有任务生成完毕后，为每个 entity 追加一个 controller 任务
    for entity_name in project_model.m1.entities.keys():
        depends_on = []
        if entity_name in task_ids_by_entity:
            depends_on.append(task_ids_by_entity[entity_name])
        if entity_name in task_ids_by_repository:
            depends_on.append(task_ids_by_repository[entity_name])
            
        # 依赖与该实体相关的所有 behavior
        for b_name, behavior in project_model.m2.behaviors.items():
            if behavior.target == entity_name and b_name in task_ids_by_behavior:
                depends_on.append(task_ids_by_behavior[b_name])
                
        # 依赖与该实体相关的所有 scenario (以第一个 step 的 target 为准)
        for s_name, scenario in project_model.m4.scenarios.items():
            if scenario.steps:
                first_step = scenario.steps[0]
                first_b = project_model.m2.behaviors.get(first_step)
                if first_b and first_b.target == entity_name and s_name in task_ids_by_scenario:
                    depends_on.append(task_ids_by_scenario[s_name])
                    
        tasks.append(
            PlannerTask(
                id=f"T{next_id}",
                type="controller",
                target=entity_name,
                depends_on=list(dict.fromkeys(depends_on)),
            )
        )
        next_id += 1

    return tasks
