from __future__ import annotations
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field

# ----------------- M1 Object Model -----------------
class AttributeV2(BaseModel):
    name: str
    label: str
    type: str
    required: bool = False
    unique: bool = False
    enumValues: List[str] = Field(default_factory=list)
    refEntity: str | None = None
    refCardinality: str | None = None

class ConstraintV2(BaseModel):
    constraintType: str
    scope: str
    expression: str
    violationMessage: str

class EntityV2(BaseModel):
    id: str
    name: str
    alias: str
    lifecycle: List[str] = Field(default_factory=list)
    attributes: List[AttributeV2] = Field(default_factory=list)
    constraints: List[ConstraintV2] = Field(default_factory=list)

class RelationV2(BaseModel):
    id: str
    type: str
    sourceEntity: str
    targetEntity: str
    sourceRole: str
    targetRole: str
    sourceCardinality: str
    targetCardinality: str
    inverseOf: str | None = None
    cascadeDelete: bool = False

class M1ModelV2(BaseModel):
    model_type: str = "OBJECT"
    version: str = "1.0"
    domain: str = ""
    entities: List[EntityV2] = Field(default_factory=list)
    relations: List[RelationV2] = Field(default_factory=list)


# ----------------- M2 Behavior Model -----------------
class PostconditionV2(BaseModel):
    field: str
    setValue: str

class EventV2(BaseModel):
    eventId: str
    eventName: str
    triggerCondition: str
    payload: List[str] = Field(default_factory=list)
    ordering: str

class BehaviorV2(BaseModel):
    id: str
    name: str
    ownerEntity: str
    behaviorType: str
    triggerType: str
    preconditions: List[str] = Field(default_factory=list)
    postconditions: List[PostconditionV2] = Field(default_factory=list)
    appliedRules: List[str] = Field(default_factory=list)
    requiredPermissions: List[str] = Field(default_factory=list)
    producedEvents: List[EventV2] = Field(default_factory=list)
    qualityAnnotation: str | None = None
    compensationRef: str | None = None

class M2ModelV2(BaseModel):
    model_type: str = "BEHAVIOR"
    version: str = "1.0"
    domain: str = ""
    behaviors: List[BehaviorV2] = Field(default_factory=list)


# ----------------- M3 Rule Model -----------------
class ParamV2(BaseModel):
    name: str
    type: str
    sourceField: str | None = None

class RuleV2(BaseModel):
    id: str
    name: str
    ruleType: str
    description: str
    inputParams: List[ParamV2] = Field(default_factory=list)
    outputType: str
    expression: str | None = None
    externalEngine: str | None = None
    version: str
    reusedBy: List[str] = Field(default_factory=list)

class M3ModelV2(BaseModel):
    model_type: str = "RULE"
    version: str = "1.0"
    domain: str = ""
    rules: List[RuleV2] = Field(default_factory=list)


# ----------------- M4 Scenario Model -----------------
class FlowStepV2(BaseModel):
    stepId: str
    stepType: str
    behaviorRef: str | None = None
    waitForEvent: str | None = None
    gatewayType: str | None = None
    waitFor: List[str] = Field(default_factory=list)
    condition: str | None = None
    timeout: str | None = None
    nextSteps: List[str] = Field(default_factory=list)
    onTimeout: str | None = None

class AltFlowV2(BaseModel):
    id: str
    triggerAt: str
    condition: str
    steps: List[FlowStepV2] = Field(default_factory=list)

class ExcFlowV2(BaseModel):
    id: str
    triggerAt: str
    compensationRef: str

class UseCaseV2(BaseModel):
    id: str
    name: str
    actors: List[str] = Field(default_factory=list)
    preconditions: List[str] = Field(default_factory=list)
    postconditions: List[str] = Field(default_factory=list)
    primaryFlow: List[FlowStepV2] = Field(default_factory=list)
    alternativeFlows: List[AltFlowV2] = Field(default_factory=list)
    exceptionFlows: List[ExcFlowV2] = Field(default_factory=list)
    qualityAnnotation: str | None = None

class BusinessProcessV2(BaseModel):
    id: str
    name: str
    useCases: List[str] = Field(default_factory=list)
    sagaBoundary: str | None = None

class M4ModelV2(BaseModel):
    model_type: str = "SCENARIO"
    version: str = "1.0"
    domain: str = ""
    use_cases: List[UseCaseV2] = Field(default_factory=list)
    business_processes: List[BusinessProcessV2] = Field(default_factory=list)


# ----------------- M5 Actor Model -----------------
class ContractV2(BaseModel):
    protocol: str
    dataFormat: str
    authMethod: str
    timeoutMs: int
    retryPolicy: str | None = None

class ActorV2(BaseModel):
    actorId: str
    name: str
    actorType: str
    roles: List[str] = Field(default_factory=list)
    externalContract: ContractV2 | None = None

class RoleV2(BaseModel):
    roleId: str
    name: str
    inheritsFrom: List[str] = Field(default_factory=list)
    permissions: List[str] = Field(default_factory=list)

class PermissionV2(BaseModel):
    permissionId: str
    targetType: str
    targetRef: str
    dataScope: str
    abacCondition: str | None = None

class M5ModelV2(BaseModel):
    model_type: str = "ACTOR"
    version: str = "1.0"
    domain: str = ""
    actors: List[ActorV2] = Field(default_factory=list)
    roles: List[RoleV2] = Field(default_factory=list)
    permissions: List[PermissionV2] = Field(default_factory=list)


# ----------------- M6 Compensation Model -----------------
class RetryPolicyV2(BaseModel):
    maxRetries: int
    backoffType: str
    initialDelayMs: int
    maxDelayMs: int | None = None

class CompensationV2(BaseModel):
    compensationId: str
    targetBehavior: str
    compensationBehavior: str
    exceptionTypes: List[str] = Field(default_factory=list)
    retryPolicy: RetryPolicyV2 | None = None
    fallback: str | None = None
    idempotencyKey: str | None = None

class SagaStepV2(BaseModel):
    stepOrder: int
    behavior: str
    compensation: str

class SagaV2(BaseModel):
    sagaId: str
    name: str
    steps: List[SagaStepV2] = Field(default_factory=list)
    compensationOrder: str
    onCompensationFailure: str

class M6ModelV2(BaseModel):
    model_type: str = "COMPENSATION"
    version: str = "1.0"
    domain: str = ""
    compensations: List[CompensationV2] = Field(default_factory=list)
    sagas: List[SagaV2] = Field(default_factory=list)


# ----------------- M7 Quality Model -----------------
class PerformanceV2(BaseModel):
    maxResponseMs: int | None = None
    targetTps: int | None = None
    maxConcurrency: int | None = None

class ReliabilityV2(BaseModel):
    availabilityTarget: str | None = None
    rtoMinutes: int | None = None
    rpoMinutes: int | None = None

class ConsistencyV2(BaseModel):
    level: str

class ConcurrencyV2(BaseModel):
    strategy: str

class QualityAnnotationV2(BaseModel):
    qaId: str
    name: str
    appliesTo: List[str] = Field(default_factory=list)
    performance: PerformanceV2 | None = None
    reliability: ReliabilityV2 | None = None
    consistency: ConsistencyV2 | None = None
    concurrency: ConcurrencyV2 | None = None
    auditRequired: bool = False
    idempotentRequired: bool = False

class M7ModelV2(BaseModel):
    model_type: str = "QUALITY"
    version: str = "1.0"
    domain: str = ""
    quality_annotations: List[QualityAnnotationV2] = Field(default_factory=list)


# ----------------- M8 Middleware Model -----------------
class M8RedisUsageV2(BaseModel):
    key: str
    type: str
    ttlSeconds: int | None = None
    description: str | None = None

class M8RedisConfigV2(BaseModel):
    mode: str = "STANDALONE"
    host: str = "localhost"
    port: int = 6379
    usage: List[M8RedisUsageV2] = Field(default_factory=list)

class M8ExchangeV2(BaseModel):
    name: str
    type: str = "TOPIC"
    durable: bool = True

class M8QueueV2(BaseModel):
    name: str
    routingKey: str
    exchange: str
    deadLetter: bool = False

class M8BindingV2(BaseModel):
    behaviorRef: str
    publishTo: str | None = None
    consumeFrom: str | None = None
    routingKey: str | None = None

class M8RabbitConfigV2(BaseModel):
    host: str = "localhost"
    port: int = 5672
    virtualHost: str = "/"
    exchanges: List[M8ExchangeV2] = Field(default_factory=list)
    queues: List[M8QueueV2] = Field(default_factory=list)
    bindings: List[M8BindingV2] = Field(default_factory=list)

class M8ESMappingV2(BaseModel):
    field: str
    type: str

class M8ESIndexV2(BaseModel):
    name: str
    mappings: List[M8ESMappingV2] = Field(default_factory=list)

class M8ESConfigV2(BaseModel):
    host: str = "localhost"
    port: int = 9200
    indices: List[M8ESIndexV2] = Field(default_factory=list)

class M8NacosConfigV2(BaseModel):
    serverAddr: str = "localhost:8848"
    namespace: str = "dev"
    dataIds: List[str] = Field(default_factory=list)

class MiddlewareEntryV2(BaseModel):
    type: str  # REDIS / RABBITMQ / ELASTICSEARCH / NACOS
    config: Dict[str, Any] = Field(default_factory=dict)
    # Entry-level fields (outside config: key in YAML)
    exchanges: List[M8ExchangeV2] = Field(default_factory=list)
    queues: List[M8QueueV2] = Field(default_factory=list)
    bindings: List[M8BindingV2] = Field(default_factory=list)
    usage: List[M8RedisUsageV2] = Field(default_factory=list)
    indices: List[M8ESIndexV2] = Field(default_factory=list)

class M8ModelV2(BaseModel):
    model_type: str = "MIDDLEWARE"
    version: str = "1.0"
    domain: str = ""
    middleware: List[MiddlewareEntryV2] = Field(default_factory=list)

