from __future__ import annotations

import hashlib
import json
import math
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePath
from statistics import NormalDist
from typing import Mapping

from .agent_constants import DEFAULT_CLAIM_STRATEGY
from .agent_core import _compact_timestamp, _hash_json, _hash_text, _parse_datetime, _utc_now
from .agent_ids import (
    _orchestration_id,
    _run_id,
    _plan_id,
    _claim_id,
    _dispatch_id,
    _hold_id,
    _quarantine_id,
    _circuit_id,
    _agent_manifest_id,
    _agent_manifest_verification_id,
    _ingest_id,
    _heartbeat_id,
    _retry_id,
    _recovery_id,
    _cycle_id,
    _agent_loop_id,
    _suite_id,
    _suite_report_id,
    _pipeline_id,
    _pipeline_advance_id,
    _arena_id,
    _arena_report_id,
    _judge_panel_id,
    _judge_panel_report_id,
    _outcome_id,
    _scorecard_id,
    _work_packet_id,
    _loop_id,
    _memory_id,
    _curriculum_id,
    _allocation_id,
    _route_id,
    _promotion_id,
    _comparison_id,
    _balance_id,
    _decision_id,
    _power_id,
    _schedule_id,
    _schedule_report_id,
    _leaderboard_id,
    _config_proposal_id,
    _status_id,
    _audit_id,
    _preflight_id,
    _timeline_id,
    _watchdog_id,
    _capacity_id,
    _slo_id,
    _mix_id,
    _snapshot_id,
    _budget_id,
    _drift_id,
    _readiness_id,
    _rollout_id,
    _rollout_check_id,
    _evolve_id,
    _dashboard_id,
    _timeline_event_id,
    _gate_id,
    _adjudication_id,
    _quorum_id,
    _merge_id,
)
from .agent_reports import (
    _render_scorecard_report,
    _render_work_packet_report,
    _render_ingest_report,
    _render_dispatch_report,
    _render_hold_report,
    _render_quarantine_report,
    _render_circuit_report,
    _render_orchestration_report,
    _render_retry_report,
    _render_recovery_report,
    _render_cycle_report,
    _render_loop_report,
    _render_comparison_report,
    _render_balance_report,
    _render_decision_report,
    _render_power_report,
    _render_schedule_report,
    _render_schedule_report_report,
    _render_arena_report,
    _render_arena_report_report,
    _render_judge_panel_report,
    _render_judge_panel_report_report,
    _render_pipeline_report,
    _render_pipeline_advance_report,
    _render_leaderboard_report,
    _render_config_proposal_report,
    _render_promotion_report,
    _render_improvement_report,
    _render_memory_report,
    _render_curriculum_report,
    _render_allocation_report,
    _render_route_report,
    _render_plan_report,
    _render_merge_report,
    _render_status_report,
    _render_suite_report,
    _render_suite_report_report,
    _render_audit_report,
    _render_manifest_report,
    _render_manifest_verification_report,
    _render_preflight_report,
    _render_timeline_report,
    _render_watchdog_report,
    _render_agent_dashboard_html,
    _render_budget_report,
    _render_capacity_report,
    _render_slo_report,
    _render_mix_report,
    _render_snapshot_report,
    _render_drift_report,
    _render_readiness_report,
    _render_rollout_report,
    _render_rollout_check_report,
    _render_evolve_report,
    _render_adjudication_report,
    _render_quorum_report,
    _render_gate_report,
)
from .agent_text import (
    _quarantine_target_text,
    _single_line,
    _table_number,
    format_agent_run_text,
    format_agent_plan_text,
    format_agent_suite_text,
    format_agent_suite_report_text,
    format_agent_pipeline_text,
    format_agent_pipeline_advance_text,
    format_agent_arena_text,
    format_agent_arena_report_text,
    format_agent_judge_panel_text,
    format_agent_judge_panel_report_text,
    format_agent_merge_text,
    format_agent_claim_text,
    format_agent_dispatch_text,
    format_agent_hold_text,
    format_agent_quarantine_text,
    format_agent_circuit_text,
    format_agent_orchestration_text,
    format_agent_heartbeat_text,
    format_agent_retry_text,
    format_agent_recovery_text,
    format_agent_gate_text,
    format_agent_adjudication_text,
    format_agent_quorum_text,
    format_agent_audit_text,
    format_agent_manifest_text,
    format_agent_manifest_verification_text,
    format_agent_preflight_text,
    format_agent_timeline_text,
    format_agent_watchdog_text,
    format_agent_capacity_text,
    format_agent_slo_text,
    format_agent_mix_text,
    format_agent_snapshot_text,
    format_agent_budget_text,
    format_agent_drift_text,
    format_agent_readiness_text,
    format_agent_rollout_text,
    format_agent_rollout_check_text,
    format_agent_evolve_text,
    format_agent_dashboard_text,
    format_agent_status_text,
    format_agent_cycle_text,
    format_agent_loop_text,
    format_agent_outcome_text,
    format_agent_scorecard_text,
    format_agent_ingest_text,
    format_agent_work_packet_text,
    format_agent_improvement_text,
    format_agent_memory_text,
    format_agent_curriculum_text,
    format_agent_allocation_text,
    format_agent_route_text,
    format_agent_promotion_text,
    format_agent_comparison_text,
    format_agent_decision_text,
    format_agent_balance_text,
    format_agent_power_text,
    format_agent_schedule_text,
    format_agent_schedule_report_text,
    format_agent_leaderboard_text,
    format_agent_config_text,
)
from .brain import ensure_vault, safe_child, slugify, write_unique_dashboard, write_unique_text
from .privacy import OPENAI_STYLE_KEY_RE


EXPERIMENT_CONFIG_SCHEMA = "griosai.agent-experiment.v1"
AGENT_RUN_SCHEMA = "griosai.agent-run.v1"
AGENT_OUTCOME_SCHEMA = "griosai.agent-outcome.v1"
AGENT_INGEST_SCHEMA = "griosai.agent-ingest.v1"
AGENT_IMPROVEMENT_SCHEMA = "griosai.agent-improvement.v1"
AGENT_PLAN_SCHEMA = "griosai.agent-plan.v1"
AGENT_MERGE_SCHEMA = "griosai.agent-merge.v1"
AGENT_STATUS_SCHEMA = "griosai.agent-status.v1"
AGENT_CLAIM_SCHEMA = "griosai.agent-claim.v1"
AGENT_DISPATCH_SCHEMA = "griosai.agent-dispatch.v1"
AGENT_HOLD_SCHEMA = "griosai.agent-hold.v1"
AGENT_QUARANTINE_SCHEMA = "griosai.agent-quarantine.v1"
AGENT_CIRCUIT_SCHEMA = "griosai.agent-circuit.v1"
AGENT_GATE_SCHEMA = "griosai.agent-gate.v1"
AGENT_PROMOTION_SCHEMA = "griosai.agent-promotion.v1"
AGENT_SCORECARD_SCHEMA = "griosai.agent-scorecard.v1"
AGENT_WORK_PACKET_SCHEMA = "griosai.agent-work-packet.v1"
AGENT_ADJUDICATION_SCHEMA = "griosai.agent-adjudication.v1"
AGENT_AUDIT_SCHEMA = "griosai.agent-audit.v1"
AGENT_PREFLIGHT_SCHEMA = "griosai.agent-preflight.v1"
AGENT_TIMELINE_SCHEMA = "griosai.agent-timeline.v1"
AGENT_COMPARISON_SCHEMA = "griosai.agent-comparison.v1"
AGENT_DECISION_SCHEMA = "griosai.agent-decision.v1"
AGENT_DRIFT_SCHEMA = "griosai.agent-drift.v1"
AGENT_BALANCE_SCHEMA = "griosai.agent-balance.v1"
AGENT_HEARTBEAT_SCHEMA = "griosai.agent-heartbeat.v1"
AGENT_WATCHDOG_SCHEMA = "griosai.agent-watchdog.v1"
AGENT_CAPACITY_SCHEMA = "griosai.agent-capacity.v1"
AGENT_SLO_SCHEMA = "griosai.agent-slo.v1"
AGENT_MIX_SCHEMA = "griosai.agent-mix.v1"
AGENT_SNAPSHOT_SCHEMA = "griosai.agent-snapshot.v1"
AGENT_RETRY_SCHEMA = "griosai.agent-retry.v1"
AGENT_RECOVERY_SCHEMA = "griosai.agent-recovery.v1"
AGENT_SUITE_SCHEMA = "griosai.agent-suite.v1"
AGENT_SUITE_REPORT_SCHEMA = "griosai.agent-suite-report.v1"
AGENT_ARENA_SCHEMA = "griosai.agent-arena.v1"
AGENT_ARENA_REPORT_SCHEMA = "griosai.agent-arena-report.v1"
AGENT_JUDGE_PANEL_SCHEMA = "griosai.agent-judge-panel.v1"
AGENT_JUDGE_PANEL_REPORT_SCHEMA = "griosai.agent-judge-panel-report.v1"
AGENT_PIPELINE_SCHEMA = "griosai.agent-pipeline.v1"
AGENT_PIPELINE_ADVANCE_SCHEMA = "griosai.agent-pipeline-advance.v1"
AGENT_BUDGET_SCHEMA = "griosai.agent-budget.v1"
AGENT_DASHBOARD_SCHEMA = "griosai.agent-dashboard.v1"
AGENT_ORCHESTRATION_SCHEMA = "griosai.agent-orchestration.v1"
AGENT_ALLOCATION_SCHEMA = "griosai.agent-allocation.v1"
AGENT_CYCLE_SCHEMA = "griosai.agent-cycle.v1"
AGENT_LOOP_SCHEMA = "griosai.agent-loop.v1"
AGENT_MEMORY_SCHEMA = "griosai.agent-memory.v1"
AGENT_CURRICULUM_SCHEMA = "griosai.agent-curriculum.v1"
AGENT_ROUTE_SCHEMA = "griosai.agent-route.v1"
AGENT_QUORUM_SCHEMA = "griosai.agent-quorum.v1"
AGENT_READINESS_SCHEMA = "griosai.agent-readiness.v1"
AGENT_ROLLOUT_SCHEMA = "griosai.agent-rollout.v1"
AGENT_ROLLOUT_CHECK_SCHEMA = "griosai.agent-rollout-check.v1"
AGENT_EVOLVE_SCHEMA = "griosai.agent-evolve.v1"
AGENT_POWER_SCHEMA = "griosai.agent-power.v1"
AGENT_SCHEDULE_SCHEMA = "griosai.agent-schedule.v1"
AGENT_SCHEDULE_REPORT_SCHEMA = "griosai.agent-schedule-report.v1"
AGENT_LEADERBOARD_SCHEMA = "griosai.agent-leaderboard.v1"
AGENT_CONFIG_PROPOSAL_SCHEMA = "griosai.agent-config-proposal.v1"
AGENT_MANIFEST_SCHEMA = "griosai.agent-manifest.v1"
AGENT_MANIFEST_VERIFICATION_SCHEMA = "griosai.agent-manifest-verification.v1"
DEFAULT_PRIMARY_METRIC = "score"
DEFAULT_TRAFFIC_SALT = "griosai-agent-harness-v1"
DEFAULT_MIN_TRIALS_PER_VARIANT = 3
DEFAULT_PARALLEL_LANES = ("scout", "implementer", "reviewer", "adversary")
DEFAULT_MERGE_STRATEGY = "scoreboard"
DEFAULT_CLAIM_TTL_SECONDS = 3600
CLAIM_LOCK_TIMEOUT_SECONDS = 30.0
CLAIM_LOCK_POLL_SECONDS = 0.02
CLAIM_LOCK_STALE_SECONDS = 120.0
CLAIM_STRATEGIES = (
    "fifo",
    "lane-balanced",
    "variant-balanced",
    "lane-variant-balanced",
)
DEFAULT_ROLLOUT_STAGES = (0.05, 0.25, 0.5, 1.0)
MAX_CLAIM_TTL_SECONDS = 86_400
MAX_PARALLEL_RUNS = 128
MAX_SUITE_CASES = 64
MAX_SUITE_RUNS = 512
MAX_ARENA_RUNS = 512
MAX_JUDGE_PANEL_RUNS = 512
MAX_PIPELINE_STAGES = 32
MAX_AGENT_LOOP_CYCLES = 20
MAX_AGENT_HOLD_TTL_SECONDS = 2_592_000
MAX_AGENT_QUARANTINE_TTL_SECONDS = 2_592_000
MAX_AGENT_MANIFEST_ARTIFACTS = 50_000
AGENT_HOLD_SCOPES = ("all", "dispatch", "rollout", "promotion", "evolve")
AGENT_CIRCUIT_GROUPS = ("provider", "variant", "lane")
LOCAL_AGENT_PROVIDERS = frozenset({"ollama", "local", "llamacpp", "mlx", "vllm"})

_LABEL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,79}$")
_PROVIDER_RE = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")
_RUN_ID_RE = re.compile(r"^[a-zA-Z0-9_.:-]{1,120}$")
_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(api[_-]?key|credential|password|secret|"
    r"(^|[_-])(access|auth|bearer|refresh)?[_-]?token($|[_-]))"
)
_SECRET_VALUE_RE = re.compile(r"(?i)\b(bearer|api[_-]?key|token|secret|password)\b")
_OPENAI_STYLE_KEY_RE = OPENAI_STYLE_KEY_RE
_ALLOWED_STATUSES = frozenset({"succeeded", "failed", "cancelled", "timeout"})
_DIRECTIONS = {
    "max": "maximize",
    "maximize": "maximize",
    "higher": "maximize",
    "higher_is_better": "maximize",
    "min": "minimize",
    "minimize": "minimize",
    "lower": "minimize",
    "lower_is_better": "minimize",
}


@dataclass(frozen=True)
class MetricSpec:
    name: str = DEFAULT_PRIMARY_METRIC
    direction: str = "maximize"

    @classmethod
    def from_value(cls, value: object) -> "MetricSpec":
        if value is None:
            return cls()
        if isinstance(value, str):
            return cls(name=_safe_label(value), direction="maximize")
        if not isinstance(value, Mapping):
            raise ValueError("primary_metric must be a string or object")
        name = _safe_label(str(value.get("name") or DEFAULT_PRIMARY_METRIC))
        direction = _normalize_direction(str(value.get("direction") or "maximize"))
        return cls(name=name, direction=direction)

    def as_dict(self) -> dict[str, str]:
        return {"name": self.name, "direction": self.direction}


@dataclass(frozen=True)
class RubricCriterion:
    name: str
    weight: float = 1.0
    min_score: float = 0.0
    max_score: float = 1.0
    direction: str = "maximize"

    @classmethod
    def from_value(cls, value: object) -> "RubricCriterion":
        if isinstance(value, str):
            name = _safe_label(value)
            if len(name) > 60:
                raise ValueError("rubric criterion name must be 60 characters or fewer")
            return cls(name=name)
        if not isinstance(value, Mapping):
            raise ValueError("rubric criterion must be a string or object")
        name = _safe_label(str(value.get("name") or "criterion"))
        if len(name) > 60:
            raise ValueError("rubric criterion name must be 60 characters or fewer")
        min_score = _finite_number(value.get("min", 0.0), field=f"{name} min")
        max_score = _finite_number(value.get("max", 1.0), field=f"{name} max")
        if max_score <= min_score:
            raise ValueError(f"{name} max must be greater than min")
        return cls(
            name=name,
            weight=_positive_number(value.get("weight", 1.0), field=f"{name} weight"),
            min_score=min_score,
            max_score=max_score,
            direction=_normalize_direction(str(value.get("direction") or "maximize")),
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "weight": self.weight,
            "min": self.min_score,
            "max": self.max_score,
            "direction": self.direction,
        }


@dataclass(frozen=True)
class RubricSpec:
    aggregate_metric: str
    criteria: tuple[RubricCriterion, ...]

    @classmethod
    def from_value(cls, value: object, *, primary_metric: MetricSpec) -> "RubricSpec":
        if value is None:
            if len(primary_metric.name) > 60:
                raise ValueError("primary metric name must be 60 characters or fewer for default rubric")
            return cls(
                aggregate_metric=primary_metric.name,
                criteria=(
                    RubricCriterion(
                        name=primary_metric.name,
                        direction=primary_metric.direction,
                    ),
                ),
            )
        if isinstance(value, list):
            raw_criteria = value
            aggregate_metric = primary_metric.name
        elif isinstance(value, Mapping):
            aggregate_metric = _safe_label(
                str(value.get("aggregate_metric") or primary_metric.name)
            )
            raw_criteria = value.get("criteria")
        else:
            raise ValueError("rubric must be an object or list")
        if not isinstance(raw_criteria, list) or not raw_criteria:
            raise ValueError("rubric must include at least one criterion")
        criteria = tuple(RubricCriterion.from_value(item) for item in raw_criteria)
        names = [item.name for item in criteria]
        duplicates = sorted({item for item in names if names.count(item) > 1})
        if duplicates:
            raise ValueError(f"rubric criterion names must be unique: {', '.join(duplicates)}")
        return cls(aggregate_metric=aggregate_metric, criteria=criteria)

    def as_dict(self) -> dict[str, object]:
        return {
            "aggregate_metric": self.aggregate_metric,
            "criteria": [item.as_dict() for item in self.criteria],
        }


@dataclass(frozen=True)
class ModelVariant:
    id: str
    provider: str
    model: str
    weight: float = 1.0
    adapter: str | None = None
    settings: dict[str, object] | None = None

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "ModelVariant":
        provider = _safe_provider(str(data.get("provider") or "custom"))
        model = _safe_text_label(str(data.get("model") or "default"), field="model")
        raw_id = str(data.get("id") or f"{provider}-{model}")
        variant_id = slugify(raw_id, fallback=f"{provider}-model")
        weight = _positive_number(data.get("weight", 1.0), field="variant weight")
        adapter = data.get("adapter")
        settings = _safe_settings(data.get("settings"))
        return cls(
            id=variant_id,
            provider=provider,
            model=model,
            weight=weight,
            adapter=_optional_safe_text(adapter, field="adapter"),
            settings=settings,
        )

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "id": self.id,
            "provider": self.provider,
            "model": self.model,
            "weight": self.weight,
        }
        if self.adapter:
            payload["adapter"] = self.adapter
        if self.settings:
            payload["settings"] = dict(self.settings)
        return payload


@dataclass(frozen=True)
class ExperimentSpec:
    name: str
    slug: str
    description: str
    primary_metric: MetricSpec
    rubric: RubricSpec
    variants: tuple[ModelVariant, ...]
    traffic_salt: str
    guardrails: tuple[str, ...]
    min_trials_per_variant: int

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "ExperimentSpec":
        name = _safe_text_label(
            str(data.get("experiment") or data.get("name") or "agent-experiment"),
            field="experiment",
        )
        slug = slugify(name, fallback="agent-experiment")
        raw_variants = data.get("variants") or data.get("models")
        if not isinstance(raw_variants, list) or not raw_variants:
            raise ValueError("agent experiment config must include at least one variant")
        variants = tuple(_variant_from_value(item) for item in raw_variants)
        variant_ids = [item.id for item in variants]
        duplicates = sorted({item for item in variant_ids if variant_ids.count(item) > 1})
        if duplicates:
            raise ValueError(f"agent experiment variant ids must be unique: {', '.join(duplicates)}")
        primary_metric = MetricSpec.from_value(data.get("primary_metric"))
        return cls(
            name=name,
            slug=slug,
            description=_optional_safe_text(data.get("description"), field="description") or "",
            primary_metric=primary_metric,
            rubric=RubricSpec.from_value(data.get("rubric"), primary_metric=primary_metric),
            variants=variants,
            traffic_salt=_safe_text_label(
                str(data.get("traffic_salt") or data.get("salt") or DEFAULT_TRAFFIC_SALT),
                field="traffic_salt",
                max_length=120,
            ),
            guardrails=tuple(_safe_short_lines(data.get("guardrails"))),
            min_trials_per_variant=_positive_int(
                data.get("min_trials_per_variant", DEFAULT_MIN_TRIALS_PER_VARIANT),
                field="min_trials_per_variant",
            ),
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "schema": EXPERIMENT_CONFIG_SCHEMA,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "primary_metric": self.primary_metric.as_dict(),
            "rubric": self.rubric.as_dict(),
            "traffic_salt": self.traffic_salt,
            "guardrails": list(self.guardrails),
            "min_trials_per_variant": self.min_trials_per_variant,
            "variants": [item.as_dict() for item in self.variants],
        }


@dataclass(frozen=True)
class AgentLane:
    id: str
    role: str
    objective: str = ""

    @classmethod
    def from_value(cls, value: object) -> "AgentLane":
        if isinstance(value, str):
            lane_id = slugify(value, fallback="lane")
            return cls(id=lane_id, role=_safe_text_label(value, field="lane", max_length=80))
        if not isinstance(value, Mapping):
            raise ValueError("parallel lane must be a string or object")
        raw_role = str(value.get("role") or value.get("id") or "lane")
        lane_id = slugify(str(value.get("id") or raw_role), fallback="lane")
        return cls(
            id=lane_id,
            role=_safe_text_label(raw_role, field="lane role", max_length=80),
            objective=_optional_safe_text(
                value.get("objective") or value.get("instructions"),
                field="lane objective",
                max_length=240,
            )
            or "",
        )

    def as_dict(self) -> dict[str, str]:
        payload = {"id": self.id, "role": self.role}
        if self.objective:
            payload["objective"] = self.objective
        return payload


@dataclass(frozen=True)
class AgentSuiteCase:
    id: str
    prompt: str
    tags: tuple[str, ...] = ()

    @property
    def prompt_fingerprint(self) -> dict[str, object]:
        return _content_fingerprint(self.prompt, source_name=f"{self.id}.prompt.md")

    @property
    def case_hash(self) -> str:
        return _hash_text(f"case\0{self.id}\0{self.prompt}")

    def manifest_dict(self) -> dict[str, object]:
        return {
            "case_id": self.id,
            "case_hash": self.case_hash,
            "tags": list(self.tags),
            "prompt": self.prompt_fingerprint,
        }


@dataclass(frozen=True)
class AgentPipelineStage:
    id: str
    name: str
    lanes: tuple[AgentLane, ...]
    replicas: int
    mode: str
    depends_on: tuple[str, ...]
    min_success_ratio: float

    @property
    def strategy(self) -> str:
        return "variant-matrix" if self.mode == "matrix" else "lane-fanout"

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "lanes": [lane.as_dict() for lane in self.lanes],
            "replicas": self.replicas,
            "mode": self.mode,
            "depends_on": list(self.depends_on),
            "min_success_ratio": self.min_success_ratio,
        }


@dataclass(frozen=True)
class AgentRunResult:
    run_id: str
    experiment: str
    variant_id: str
    path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "experiment": self.experiment,
            "variant_id": self.variant_id,
            "path": str(self.path),
            "assignment": self.payload["assignment"],
            "selected_variant": self.payload["selected_variant"],
        }


@dataclass(frozen=True)
class AgentPlanResult:
    experiment: str
    plan_id: str
    path: Path
    report_path: Path
    runs: tuple[AgentRunResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "plan_id": self.plan_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "run_count": len(self.runs),
            "runs": [item.as_dict() for item in self.runs],
        }


@dataclass(frozen=True)
class AgentSuiteResult:
    experiment: str
    suite_id: str
    path: Path
    report_path: Path
    plans: tuple[AgentPlanResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        payload = {
            "experiment": self.experiment,
            "suite_id": self.suite_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "suite": self.payload["suite"],
            "case_count": self.payload["case_count"],
            "plan_count": self.payload["plan_count"],
            "run_count": self.payload["run_count"],
            "plans": self.payload["plans"],
        }
        if "curriculum" in self.payload:
            payload["curriculum"] = self.payload["curriculum"]
        return payload


@dataclass(frozen=True)
class AgentSuiteReportResult:
    experiment: str
    suite_id: str
    report_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "suite_id": self.suite_id,
            "report_id": self.report_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "baseline_variant_id": self.payload["baseline_variant_id"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "summary": self.payload["summary"],
            "efficiency_frontier": self.payload.get("efficiency_frontier", []),
            "pairwise": self.payload["pairwise"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentArenaResult:
    experiment: str
    arena_id: str
    plan_id: str | None
    path: Path
    report_path: Path
    plan_path: Path | None
    plan_report_path: Path | None
    runs: tuple[AgentRunResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "arena_id": self.arena_id,
            "plan_id": self.plan_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "plan_path": str(self.plan_path) if self.plan_path else None,
            "plan_report_path": str(self.plan_report_path) if self.plan_report_path else None,
            "arena_status": self.payload["arena_status"],
            "summary": self.payload["summary"],
            "run_count": len(self.runs),
            "match_count": self.payload["summary"]["scheduled_matches"],
        }


@dataclass(frozen=True)
class AgentArenaReportResult:
    experiment: str
    arena_id: str
    report_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "arena_id": self.arena_id,
            "report_id": self.report_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "report_status": self.payload["report_status"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "summary": self.payload["summary"],
            "variant_summaries": self.payload["variant_summaries"],
            "pairwise": self.payload["pairwise"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentJudgePanelResult:
    experiment: str
    panel_id: str
    plan_id: str | None
    path: Path
    report_path: Path
    plan_path: Path | None
    plan_report_path: Path | None
    runs: tuple[AgentRunResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "panel_id": self.panel_id,
            "plan_id": self.plan_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "plan_path": str(self.plan_path) if self.plan_path else None,
            "plan_report_path": str(self.plan_report_path) if self.plan_report_path else None,
            "panel_status": self.payload["panel_status"],
            "summary": self.payload["summary"],
            "run_count": len(self.runs),
            "target_count": self.payload["summary"]["target_count"],
        }


@dataclass(frozen=True)
class AgentJudgePanelReportResult:
    experiment: str
    panel_id: str
    report_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "panel_id": self.panel_id,
            "report_id": self.report_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "report_status": self.payload["report_status"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "winner_target_run_id": self.payload.get("winner_target_run_id"),
            "summary": self.payload["summary"],
            "target_summaries": self.payload["target_summaries"],
            "variant_summaries": self.payload["variant_summaries"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentPipelineResult:
    experiment: str
    pipeline_id: str
    path: Path
    report_path: Path
    plans: tuple[AgentPlanResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "pipeline_id": self.pipeline_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "pipeline_status": self.payload["pipeline_status"],
            "summary": self.payload["summary"],
            "plan_count": len(self.plans),
            "plans": self.payload["plans"],
            "stage_statuses": self.payload["stage_statuses"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentPipelineAdvanceResult:
    experiment: str
    pipeline_id: str
    advance_id: str
    path: Path
    report_path: Path
    plans: tuple[AgentPlanResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "pipeline_id": self.pipeline_id,
            "advance_id": self.advance_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "advance_status": self.payload["advance_status"],
            "summary": self.payload["summary"],
            "plan_count": len(self.plans),
            "plans": self.payload["plans"],
            "stage_statuses": self.payload["stage_statuses"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentMergeResult:
    experiment: str
    merge_id: str
    plan_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "merge_id": self.merge_id,
            "plan_id": self.plan_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "merge_status": self.payload["merge_status"],
            "recommended_run_id": self.payload.get("recommended_run_id"),
            "lane_summaries": self.payload["lane_summaries"],
        }


@dataclass(frozen=True)
class AgentClaimResult:
    experiment: str
    plan_id: str
    run_id: str
    claim_id: str
    path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "plan_id": self.plan_id,
            "run_id": self.run_id,
            "claim_id": self.claim_id,
            "path": str(self.path),
            "claim": self.payload["claim"],
            "run": self.payload["run"],
            "scheduler": self.payload.get("scheduler"),
        }


@dataclass(frozen=True)
class AgentDispatchResult:
    experiment: str
    plan_id: str
    dispatch_id: str
    path: Path
    report_path: Path
    claims: tuple[AgentClaimResult, ...]
    work_packets: tuple["AgentWorkPacketResult", ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "plan_id": self.plan_id,
            "dispatch_id": self.dispatch_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "dispatch_status": self.payload["dispatch_status"],
            "requested_count": self.payload["requested_count"],
            "claimed_count": self.payload["claimed_count"],
            "claim_strategy": self.payload.get("claim_strategy"),
            "work_packet_count": self.payload["work_packet_count"],
            "entries": self.payload["entries"],
        }


@dataclass(frozen=True)
class AgentHoldResult:
    experiment: str
    hold_id: str
    active: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "hold_id": self.hold_id,
            "active": self.active,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "action": self.payload["action"],
            "hold_status": self.payload["hold_status"],
            "scopes": self.payload["scopes"],
            "expires_at": self.payload.get("expires_at"),
            "released_hold_ids": self.payload.get("released_hold_ids", []),
            "active_holds": self.payload.get("active_holds", []),
        }


@dataclass(frozen=True)
class AgentQuarantineResult:
    experiment: str
    quarantine_id: str
    active: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "quarantine_id": self.quarantine_id,
            "active": self.active,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "action": self.payload["action"],
            "quarantine_status": self.payload["quarantine_status"],
            "target": self.payload["target"],
            "active_quarantines": self.payload.get("active_quarantines", []),
        }


@dataclass(frozen=True)
class AgentCircuitResult:
    experiment: str
    circuit_id: str
    tripped: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "circuit_id": self.circuit_id,
            "tripped": self.tripped,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "circuit_status": self.payload["circuit_status"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
            "actions": self.payload.get("actions", []),
        }


@dataclass(frozen=True)
class AgentOrchestrationResult:
    orchestration_id: str
    path: Path
    report_path: Path
    dispatches: tuple[AgentDispatchResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "orchestration_id": self.orchestration_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "orchestration_status": self.payload["orchestration_status"],
            "scope": self.payload["scope"],
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "dispatches": self.payload["dispatches"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentHeartbeatResult:
    experiment: str
    claim_id: str
    run_id: str
    heartbeat_id: str
    path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "claim_id": self.claim_id,
            "run_id": self.run_id,
            "heartbeat_id": self.heartbeat_id,
            "path": str(self.path),
            "heartbeat": self.payload["heartbeat"],
        }


@dataclass(frozen=True)
class AgentRetryResult:
    experiment: str
    retry_id: str
    original_run_id: str
    replacement_run_id: str
    path: Path
    report_path: Path
    run: AgentRunResult
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "retry_id": self.retry_id,
            "original_run_id": self.original_run_id,
            "replacement_run_id": self.replacement_run_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "replacement_run": self.run.as_dict(),
            "reason": self.payload["reason"],
        }


@dataclass(frozen=True)
class AgentRecoveryResult:
    recovery_id: str
    recovered: bool
    path: Path
    report_path: Path
    retries: tuple[AgentRetryResult, ...]
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "recovery_id": self.recovery_id,
            "recovered": self.recovered,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "recovery_status": self.payload["recovery_status"],
            "scope": self.payload["scope"],
            "summary": self.payload["summary"],
            "entries": self.payload["entries"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentGateResult:
    experiment: str
    plan_id: str
    gate_id: str
    passed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "plan_id": self.plan_id,
            "gate_id": self.gate_id,
            "passed": self.passed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "gate_status": self.payload["gate_status"],
            "findings": self.payload["findings"],
        }


@dataclass(frozen=True)
class AgentAdjudicationResult:
    experiment: str
    plan_id: str
    adjudication_id: str
    accepted: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "plan_id": self.plan_id,
            "adjudication_id": self.adjudication_id,
            "accepted": self.accepted,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "decision_status": self.payload["decision_status"],
            "recommended_run_id": self.payload.get("recommended_run_id"),
            "recommended_variant_id": self.payload.get("recommended_variant_id"),
            "consensus": self.payload["consensus"],
            "findings": self.payload["findings"],
        }


@dataclass(frozen=True)
class AgentQuorumResult:
    experiment: str
    plan_id: str
    quorum_id: str
    passed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "plan_id": self.plan_id,
            "quorum_id": self.quorum_id,
            "passed": self.passed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "quorum_status": self.payload["quorum_status"],
            "summary": self.payload["summary"],
            "consensus": self.payload["consensus"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentAuditResult:
    audit_id: str
    failed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "audit_id": self.audit_id,
            "failed": self.failed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
        }


@dataclass(frozen=True)
class AgentPreflightResult:
    preflight_id: str
    ready: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "preflight_id": self.preflight_id,
            "ready": self.ready,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "preflight_status": self.payload["preflight_status"],
            "scope": self.payload["scope"],
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "coverage": self.payload["coverage"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentTimelineResult:
    timeline_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "timeline_id": self.timeline_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "summary": self.payload["summary"],
            "events": self.payload["events"],
        }


@dataclass(frozen=True)
class AgentWatchdogResult:
    watchdog_id: str
    needs_attention: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "watchdog_id": self.watchdog_id,
            "needs_attention": self.needs_attention,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
        }


@dataclass(frozen=True)
class AgentCapacityResult:
    capacity_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "capacity_id": self.capacity_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "capacity_status": self.payload["capacity_status"],
            "scope": self.payload["scope"],
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentSloResult:
    slo_id: str
    passed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "slo_id": self.slo_id,
            "passed": self.passed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "slo_status": self.payload["slo_status"],
            "scope": self.payload["scope"],
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentMixResult:
    mix_id: str
    passed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "mix_id": self.mix_id,
            "passed": self.passed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "mix_status": self.payload["mix_status"],
            "experiment": self.payload["experiment"],
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentSnapshotResult:
    snapshot_id: str
    changed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "snapshot_id": self.snapshot_id,
            "changed": self.changed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "snapshot_status": self.payload["snapshot_status"],
            "experiment": self.payload["experiment"],
            "baseline_snapshot_id": self.payload.get("baseline_snapshot_id"),
            "content_sha256": self.payload["content_sha256"],
            "summary": self.payload["summary"],
            "changes": self.payload["changes"],
        }


@dataclass(frozen=True)
class AgentBudgetResult:
    budget_id: str
    over_budget: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "budget_id": self.budget_id,
            "over_budget": self.over_budget,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "budget_status": self.payload["budget_status"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
        }


@dataclass(frozen=True)
class AgentDriftResult:
    experiment: str
    drift_id: str
    drift_detected: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "drift_id": self.drift_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "drift_status": self.payload["drift_status"],
            "drift_detected": self.drift_detected,
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "windows": self.payload["windows"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentReadinessResult:
    experiment: str
    readiness_id: str
    ready: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "readiness_id": self.readiness_id,
            "ready": self.ready,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "readiness_status": self.payload["readiness_status"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
            "evidence": self.payload["evidence"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentRolloutResult:
    experiment: str
    rollout_id: str
    ready: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "rollout_id": self.rollout_id,
            "ready": self.ready,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "rollout_status": self.payload["rollout_status"],
            "champion_variant_id": self.payload.get("champion_variant_id"),
            "candidate_variant_id": self.payload.get("candidate_variant_id"),
            "summary": self.payload["summary"],
            "stages": self.payload["stages"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentRolloutCheckResult:
    experiment: str
    rollout_id: str
    check_id: str
    decision: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "rollout_id": self.rollout_id,
            "check_id": self.check_id,
            "decision": self.decision,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "check_status": self.payload["check_status"],
            "stage": self.payload["stage"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentEvolveResult:
    experiment: str
    evolve_id: str
    failed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "evolve_id": self.evolve_id,
            "failed": self.failed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "evolve_status": self.payload["evolve_status"],
            "summary": self.payload["summary"],
            "steps": self.payload["steps"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentDashboardResult:
    dashboard_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "dashboard_id": self.dashboard_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "scope": self.payload["scope"],
            "summary": self.payload["summary"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentStatusResult:
    status_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "status_id": self.status_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "summary": self.payload["summary"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentCycleResult:
    cycle_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "cycle_id": self.cycle_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "cycle_status": self.payload["cycle_status"],
            "scope": self.payload["scope"],
            "summary": self.payload["summary"],
            "artifacts": self.payload["artifacts"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentLoopResult:
    loop_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "loop_id": self.loop_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "loop_status": self.payload["loop_status"],
            "scope": self.payload["scope"],
            "summary": self.payload["summary"],
            "cycles": self.payload["cycles"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentMemoryResult:
    experiment: str
    memory_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "memory_id": self.memory_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "summary": self.payload["summary"],
            "lessons": self.payload["lessons"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentCurriculumResult:
    experiment: str
    curriculum_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "curriculum_id": self.curriculum_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "curriculum_status": self.payload["curriculum_status"],
            "summary": self.payload["summary"],
            "next_wave": self.payload["next_wave"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentRouteResult:
    experiment: str
    route_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "route_id": self.route_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "summary": self.payload["summary"],
            "lane_policies": self.payload["lane_policies"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentComparisonResult:
    experiment: str
    comparison_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "comparison_id": self.comparison_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "baseline_variant_id": self.payload["baseline_variant_id"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "summary": self.payload["summary"],
            "efficiency_frontier": self.payload.get("efficiency_frontier", []),
            "pairwise": self.payload["pairwise"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentDecisionResult:
    experiment: str
    decision_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "decision_id": self.decision_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "decision": self.payload["decision"],
            "decision_status": self.payload["decision_status"],
            "baseline_variant_id": self.payload["baseline_variant_id"],
            "candidate_variant_id": self.payload.get("candidate_variant_id"),
            "summary": self.payload["summary"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentBalanceResult:
    experiment: str
    balance_id: str
    balanced: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "balance_id": self.balance_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "balance_status": self.payload["balance_status"],
            "balanced": self.balanced,
            "scope": self.payload["scope"],
            "policy": self.payload["policy"],
            "summary": self.payload["summary"],
            "cells": self.payload["cells"],
            "findings": self.payload["findings"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentPowerResult:
    experiment: str
    power_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "power_id": self.power_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "power_status": self.payload["power_status"],
            "baseline_variant_id": self.payload["baseline_variant_id"],
            "summary": self.payload["summary"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentScheduleResult:
    experiment: str
    schedule_id: str
    plan_id: str | None
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "schedule_id": self.schedule_id,
            "plan_id": self.plan_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "schedule_status": self.payload["schedule_status"],
            "summary": self.payload["summary"],
            "plan_path": self.payload.get("plan_path"),
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentScheduleReportResult:
    experiment: str
    schedule_id: str
    report_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "schedule_id": self.schedule_id,
            "report_id": self.report_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "report_status": self.payload["report_status"],
            "summary": self.payload["summary"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentLeaderboardResult:
    experiment: str
    leaderboard_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "leaderboard_id": self.leaderboard_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "leaderboard_status": self.payload["leaderboard_status"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "summary": self.payload["summary"],
            "leaderboard": self.payload["leaderboard"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentConfigProposalResult:
    experiment: str
    config_id: str
    path: Path
    report_path: Path
    config_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "config_id": self.config_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "config_path": str(self.config_path),
            "config_status": self.payload["config_status"],
            "source": self.payload["source"],
            "summary": self.payload["summary"],
            "patch": self.payload["patch"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentManifestResult:
    manifest_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "manifest_id": self.manifest_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "scope": self.payload["scope"],
            "summary": self.payload["summary"],
            "content_sha256": self.payload["content_sha256"],
        }


@dataclass(frozen=True)
class AgentManifestVerificationResult:
    verification_id: str
    manifest_id: str
    verified: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "verification_id": self.verification_id,
            "manifest_id": self.manifest_id,
            "verified": self.verified,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "verification_status": self.payload["verification_status"],
            "summary": self.payload["summary"],
            "findings": self.payload["findings"],
        }


@dataclass(frozen=True)
class AgentOutcomeResult:
    run_id: str
    experiment: str
    variant_id: str
    path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "experiment": self.experiment,
            "variant_id": self.variant_id,
            "status": self.payload["status"],
            "metrics": self.payload["metrics"],
            "usage": self.payload.get("usage", {}),
            "path": str(self.path),
        }


@dataclass(frozen=True)
class AgentScorecardResult:
    run_id: str
    experiment: str
    variant_id: str
    scorecard_id: str
    path: Path
    report_path: Path
    outcome: AgentOutcomeResult
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "experiment": self.experiment,
            "variant_id": self.variant_id,
            "scorecard_id": self.scorecard_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "aggregate_metric": self.payload["aggregate_metric"],
            "aggregate_score": self.payload["aggregate_score"],
            "metrics": self.payload["metrics"],
            "outcome": self.outcome.as_dict(),
        }


@dataclass(frozen=True)
class AgentIngestResult:
    ingest_id: str
    failed: bool
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "ingest_id": self.ingest_id,
            "failed": self.failed,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "ingest_status": self.payload["ingest_status"],
            "summary": self.payload["summary"],
            "entries": self.payload["entries"],
            "errors": self.payload["errors"],
        }


@dataclass(frozen=True)
class AgentWorkPacketResult:
    experiment: str
    run_id: str
    packet_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "run_id": self.run_id,
            "packet_id": self.packet_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "variant": self.payload["variant"],
            "parallel": self.payload.get("parallel"),
            "claim": self.payload.get("claim"),
            "next_commands": self.payload["next_commands"],
        }


@dataclass(frozen=True)
class AgentImprovementResult:
    experiment: str
    loop_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "loop_id": self.loop_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "recommendations": self.payload["recommendations"],
            "next_config": self.payload["next_config"],
        }


@dataclass(frozen=True)
class AgentAllocationResult:
    experiment: str
    allocation_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "allocation_id": self.allocation_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "strategy": self.payload["strategy"],
            "winner_variant_id": self.payload.get("winner_variant_id"),
            "summary": self.payload["summary"],
            "allocations": self.payload["allocations"],
            "next_config": self.payload["next_config"],
            "recommendations": self.payload["recommendations"],
        }


@dataclass(frozen=True)
class AgentPromotionResult:
    experiment: str
    promotion_id: str
    path: Path
    report_path: Path
    payload: dict[str, object]

    @property
    def ready(self) -> bool:
        return bool(self.payload.get("ready"))

    def as_dict(self) -> dict[str, object]:
        return {
            "experiment": self.experiment,
            "promotion_id": self.promotion_id,
            "path": str(self.path),
            "report_path": str(self.report_path),
            "promotion_status": self.payload["promotion_status"],
            "ready": self.ready,
            "champion_variant_id": self.payload["champion_variant_id"],
            "candidate_variant_id": self.payload.get("candidate_variant_id"),
            "recommendations": self.payload["recommendations"],
            "patch": self.payload["patch"],
        }


def create_agent_run(
    vault_dir: Path,
    config_data: Mapping[str, object],
    *,
    subject_key: str,
    prompt_text: str | None = None,
    prompt_source_name: str | None = None,
) -> AgentRunResult:
    spec = ExperimentSpec.from_mapping(config_data)
    vault = ensure_vault(vault_dir)
    selected, bucket = assign_variant(spec, subject_key)
    return _write_agent_run(
        vault,
        spec,
        selected=selected,
        bucket=bucket,
        subject_key=subject_key,
        prompt_text=prompt_text,
        prompt_source_name=prompt_source_name,
    )


def create_agent_plan(
    vault_dir: Path,
    config_data: Mapping[str, object],
    *,
    subject_key: str,
    prompt_text: str | None = None,
    prompt_source_name: str | None = None,
    lanes: tuple[str, ...] | None = None,
    replicas: int | None = None,
) -> AgentPlanResult:
    return _create_parallel_agent_plan(
        vault_dir,
        config_data,
        subject_key=subject_key,
        prompt_text=prompt_text,
        prompt_source_name=prompt_source_name,
        lanes=lanes,
        replicas=replicas,
        strategy="lane-fanout",
    )


def create_agent_matrix_plan(
    vault_dir: Path,
    config_data: Mapping[str, object],
    *,
    subject_key: str,
    prompt_text: str | None = None,
    prompt_source_name: str | None = None,
    lanes: tuple[str, ...] | None = None,
    replicas: int | None = None,
) -> AgentPlanResult:
    return _create_parallel_agent_plan(
        vault_dir,
        config_data,
        subject_key=subject_key,
        prompt_text=prompt_text,
        prompt_source_name=prompt_source_name,
        lanes=lanes,
        replicas=replicas,
        strategy="variant-matrix",
    )


def create_agent_suite_plan(
    vault_dir: Path,
    config_data: Mapping[str, object],
    suite_data: Mapping[str, object],
    *,
    subject_prefix: str,
    lanes: tuple[str, ...] | None = None,
    replicas: int | None = None,
    mode: str = "matrix",
    variant_ids: tuple[str, ...] | None = None,
    curriculum_context: Mapping[str, object] | None = None,
) -> AgentSuiteResult:
    spec = ExperimentSpec.from_mapping(config_data)
    vault = ensure_vault(vault_dir)
    suite_name = _suite_name(suite_data)
    suite_slug = slugify(suite_name, fallback="agent-suite")
    cases = _suite_cases(suite_data)
    lane_specs = _parallel_lanes(config_data, lanes=lanes)
    replica_count = _parallel_replicas(config_data, replicas=replicas)
    suite_mode = _suite_mode(mode)
    matrix_variants = (
        _matrix_variant_choices(spec, variant_ids)
        if suite_mode == "matrix"
        else ()
    )
    matrix_variant_ids = tuple(variant.id for variant in matrix_variants) if matrix_variants else None
    variant_multiplier = len(matrix_variants) if suite_mode == "matrix" else 1
    runs_per_case = len(lane_specs) * replica_count * variant_multiplier
    total_runs = len(cases) * runs_per_case
    if total_runs > MAX_SUITE_RUNS:
        raise ValueError(f"agent suite exceeds {MAX_SUITE_RUNS} run limit")

    generated_at = _now()
    subject_hash = _hash_text(f"subject\0{subject_prefix}")
    suite_hash = _hash_json([case.manifest_dict() for case in cases])
    suite_id = _suite_id(
        generated_at=generated_at,
        experiment_slug=spec.slug,
        suite_slug=suite_slug,
        subject_hash=subject_hash,
        suite_hash=suite_hash,
    )
    strategy = "variant-matrix" if suite_mode == "matrix" else "lane-fanout"
    plans: list[AgentPlanResult] = []
    case_records: list[dict[str, object]] = []
    plan_records: list[dict[str, object]] = []
    for case in cases:
        suite_context = {
            "suite_id": suite_id,
            "suite_slug": suite_slug,
            "case_id": case.id,
            "case_hash": case.case_hash,
            "mode": suite_mode,
        }
        if curriculum_context:
            suite_context["curriculum_id"] = curriculum_context.get("curriculum_id")
            suite_context["curriculum_case_rank"] = _curriculum_case_rank(
                curriculum_context,
                case_id=case.id,
                case_hash=case.case_hash,
            )
        plan = _create_parallel_agent_plan(
            vault,
            config_data,
            subject_key=f"{subject_prefix}\0{suite_id}\0{case.id}",
            prompt_text=case.prompt,
            prompt_source_name=f"{case.id}.prompt.md",
            lanes=lanes,
            replicas=replicas,
            strategy=strategy,
            suite_context=suite_context,
            matrix_variant_ids=matrix_variant_ids,
        )
        plans.append(plan)
        case_record = case.manifest_dict()
        case_record.update(
            {
                "plan_id": plan.plan_id,
                "run_count": len(plan.runs),
                "plan_path": _relative_vault_path(vault, plan.path),
            }
        )
        case_records.append(case_record)
        plan_records.append(
            {
                "case_id": case.id,
                "case_hash": case.case_hash,
                "plan_id": plan.plan_id,
                "path": _relative_vault_path(vault, plan.path),
                "report_path": _relative_vault_path(vault, plan.report_path),
                "run_count": len(plan.runs),
                "runs": [
                    {
                        "run_id": run.run_id,
                        "variant_id": run.variant_id,
                        "path": _relative_vault_path(vault, run.path),
                    }
                    for run in plan.runs
                ],
            }
        )

    payload: dict[str, object] = {
        "schema": AGENT_SUITE_SCHEMA,
        "suite_id": suite_id,
        "generated_at": generated_at,
        "experiment": {
            "name": spec.name,
            "slug": spec.slug,
            "config_hash": _hash_json(spec.as_dict()),
            "description": spec.description,
            "primary_metric": spec.primary_metric.as_dict(),
            "rubric": spec.rubric.as_dict(),
            "traffic_salt": spec.traffic_salt,
            "guardrails": list(spec.guardrails),
            "min_trials_per_variant": spec.min_trials_per_variant,
        },
        "suite": {
            "name": suite_name,
            "slug": suite_slug,
            "suite_hash": suite_hash,
            "subject_hash": subject_hash,
            "mode": suite_mode,
        },
        "case_count": len(cases),
        "plan_count": len(plans),
        "run_count": total_runs,
        "runs_per_case": runs_per_case,
        "cases": case_records,
        "plans": plan_records,
        "variants": [item.as_dict() for item in spec.variants],
        "parallel": {
            "strategy": strategy,
            "replicas": replica_count,
            "lane_count": len(lane_specs),
            "variant_count": len(matrix_variants) if suite_mode == "matrix" else None,
            "matrix_variant_ids": [variant.id for variant in matrix_variants],
            "lanes": [item.as_dict() for item in lane_specs],
        },
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": [
                "subject_prefix",
                "prompt_text",
                "raw_transcript",
                "raw_output",
                "expected_answer",
            ],
        },
    }
    if curriculum_context:
        payload["curriculum"] = dict(curriculum_context)
    suite_path = safe_child(vault, "agent-runs", spec.slug, "suites", f"{suite_id}.json")
    report_path = safe_child(vault, "agent-runs", spec.slug, "suites", f"{suite_id}.md")
    suite_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(suite_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_suite_report(payload))
    return AgentSuiteResult(
        experiment=spec.slug,
        suite_id=suite_id,
        path=written_json,
        report_path=written_report,
        plans=tuple(plans),
        payload=payload,
    )


def create_agent_curriculum_plan(
    vault_dir: Path,
    config_data: Mapping[str, object],
    suite_data: Mapping[str, object],
    *,
    subject_prefix: str,
    curriculum_id: str | None = None,
    baseline_variant_id: str | None = None,
    variant_ids: tuple[str, ...] | None = None,
    lanes: tuple[str, ...] | None = None,
    replicas: int | None = None,
    max_cases: int | None = None,
) -> AgentSuiteResult:
    spec = ExperimentSpec.from_mapping(config_data)
    vault = ensure_vault(vault_dir)
    root = safe_child(vault, "agent-runs", spec.slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {spec.slug}")
    curriculum = _load_curriculum_record(root, curriculum_id=curriculum_id)
    hard_cases = curriculum.get("hard_cases") if isinstance(curriculum.get("hard_cases"), list) else []
    if not hard_cases:
        raise ValueError("curriculum has no hard cases to plan")
    selected_cases = _curriculum_suite_data(
        suite_data,
        hard_cases=hard_cases,
        max_cases=max_cases,
    )
    selected_variant_ids = _curriculum_plan_variant_ids(
        spec,
        curriculum,
        explicit_variant_ids=variant_ids,
        baseline_variant_id=baseline_variant_id,
    )
    selected_lanes = _curriculum_plan_lanes(curriculum, explicit_lanes=lanes)
    context = _curriculum_plan_context(
        curriculum,
        selected_cases,
        selected_variant_ids=selected_variant_ids,
        selected_lanes=selected_lanes,
    )
    return create_agent_suite_plan(
        vault,
        config_data,
        selected_cases,
        subject_prefix=subject_prefix,
        lanes=selected_lanes,
        replicas=replicas,
        mode="matrix",
        variant_ids=selected_variant_ids,
        curriculum_context=context,
    )


def report_agent_suite(
    vault_dir: Path,
    *,
    suite_id: str,
    baseline_variant_id: str | None = None,
    min_completed_ratio: float = 1.0,
) -> AgentSuiteReportResult:
    _safe_run_id(suite_id)
    completion_floor = _ratio(min_completed_ratio, field="min_completed_ratio")
    vault = ensure_vault(vault_dir)
    suite_path, suite = _load_suite_record(vault, suite_id)
    spec = _spec_from_suite(suite)
    root = suite_path.parent.parent
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    baseline = _safe_variant_id(
        baseline_variant_id,
        spec=spec,
        fallback=_current_champion_variant_id(spec),
    )
    case_summaries = _suite_case_summaries(
        suite,
        outcomes_by_run=outcomes_by_run,
        metric=spec.primary_metric,
        variants=spec.variants,
    )
    variant_summaries = _suite_report_variant_summaries(
        spec,
        suite,
        outcomes_by_run=outcomes_by_run,
        case_summaries=case_summaries,
    )
    pairwise = _suite_pairwise_comparisons(
        spec,
        case_summaries,
        baseline_variant_id=baseline,
    )
    frontier = _efficiency_frontier(
        variant_summaries,
        metric=spec.primary_metric,
        metric_key="case_metric_mean",
    )
    winner = _suite_report_winner(spec, variant_summaries)
    summary = _suite_report_summary(
        case_summaries,
        pairwise,
        min_completed_ratio=completion_floor,
    )
    recommendations = _suite_report_recommendations(
        summary,
        pairwise,
        baseline_variant_id=baseline,
        winner_variant_id=winner,
        metric=spec.primary_metric,
    )
    recommendations.extend(_efficiency_recommendations(frontier, metric=spec.primary_metric))
    generated_at = _now()
    report_id = _suite_report_id(generated_at, suite_id, baseline, case_summaries)
    payload: dict[str, object] = {
        "schema": AGENT_SUITE_REPORT_SCHEMA,
        "report_id": report_id,
        "suite_id": suite_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "suite": suite.get("suite") if isinstance(suite.get("suite"), dict) else {},
        "suite_path": _relative_vault_path(vault, suite_path),
        "primary_metric": spec.primary_metric.as_dict(),
        "baseline_variant_id": baseline,
        "winner_variant_id": winner,
        "policy": {
            "min_completed_ratio": completion_floor,
            "comparison": "paired-by-suite-case",
            "confidence_interval": "normal-approx-95",
        },
        "summary": summary,
        "variant_summaries": variant_summaries,
        "efficiency_frontier": frontier,
        "case_summaries": case_summaries,
        "pairwise": pairwise,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": [
                "subject_prefix",
                "prompt_text",
                "raw_transcript",
                "raw_output",
                "expected_answer",
                "error_message",
            ],
        },
    }
    report_path = safe_child(root, "suite-reports", f"{report_id}.json")
    markdown_path = safe_child(root, "suite-reports", f"{report_id}.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(report_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(markdown_path, _render_suite_report_report(payload))
    return AgentSuiteReportResult(
        experiment=spec.slug,
        suite_id=suite_id,
        report_id=report_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def create_agent_pipeline(
    vault_dir: Path,
    config_data: Mapping[str, object],
    pipeline_data: Mapping[str, object],
    *,
    subject_prefix: str,
    prompt_text: str | None = None,
    prompt_source_name: str | None = None,
    schedule_initial: bool = True,
) -> AgentPipelineResult:
    if not subject_prefix.strip():
        raise ValueError("subject_prefix is required")
    spec = ExperimentSpec.from_mapping(config_data)
    stages = _pipeline_stages(pipeline_data, config_data)
    vault = ensure_vault(vault_dir)
    generated_at = _now()
    pipeline_name = _pipeline_name(pipeline_data)
    pipeline_slug = slugify(pipeline_name, fallback="agent-pipeline")
    subject_hash = _hash_text(f"pipeline-subject\0{subject_prefix}")
    prompt = _content_fingerprint(prompt_text, source_name=prompt_source_name)
    pipeline_id = _pipeline_id(
        generated_at,
        spec.slug,
        pipeline_slug,
        subject_hash,
        [stage.as_dict() for stage in stages],
    )
    plans: list[AgentPlanResult] = []
    if schedule_initial:
        for index, stage in enumerate(stages, start=1):
            if stage.depends_on:
                continue
            plans.append(
                _create_pipeline_stage_plan(
                    vault,
                    spec,
                    stage,
                    pipeline_id=pipeline_id,
                    pipeline_slug=pipeline_slug,
                    stage_order=index,
                    subject_key=f"{subject_prefix}\0{pipeline_id}\0{stage.id}",
                    prompt_fingerprint=prompt,
                )
            )
    root = safe_child(vault, "agent-runs", spec.slug)
    stage_statuses = _pipeline_stage_statuses(root, pipeline_id, stages)
    summary = _pipeline_summary(stage_statuses, scheduled_count=len(plans))
    pipeline_status = _pipeline_status(summary)
    payload: dict[str, object] = {
        "schema": AGENT_PIPELINE_SCHEMA,
        "pipeline_id": pipeline_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "pipeline_status": pipeline_status,
        "pipeline": {
            "name": pipeline_name,
            "slug": pipeline_slug,
            "subject_hash": subject_hash,
            "stage_count": len(stages),
        },
        "prompt": prompt,
        "stages": [stage.as_dict() for stage in stages],
        "stage_statuses": stage_statuses,
        "plans": [_pipeline_plan_record(vault, plan) for plan in plans],
        "summary": summary,
        "recommendations": _pipeline_recommendations(pipeline_status, summary),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_prefix", "subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    pipeline_path = safe_child(root, "pipelines", f"{pipeline_id}.json")
    report_path = safe_child(root, "pipelines", f"{pipeline_id}.md")
    pipeline_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(pipeline_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_pipeline_report(payload))
    return AgentPipelineResult(
        experiment=spec.slug,
        pipeline_id=pipeline_id,
        path=written_json,
        report_path=written_report,
        plans=tuple(plans),
        payload=payload,
    )


def advance_agent_pipeline(
    vault_dir: Path,
    *,
    pipeline_id: str,
    max_stages: int | None = None,
) -> AgentPipelineAdvanceResult:
    safe_pipeline_id = _safe_run_id(pipeline_id)
    stage_limit = _optional_positive_int(max_stages, field="max_stages")
    vault = ensure_vault(vault_dir)
    pipeline_path, pipeline = _load_pipeline_record(vault, safe_pipeline_id)
    spec = ExperimentSpec.from_mapping(pipeline.get("experiment"))
    stages = _pipeline_stages_from_record(pipeline)
    root = pipeline_path.parent.parent
    prompt = (
        _safe_prompt_fingerprint(pipeline["prompt"])
        if isinstance(pipeline.get("prompt"), Mapping)
        else _content_fingerprint(None, source_name=None)
    )
    pipeline_meta = pipeline.get("pipeline") if isinstance(pipeline.get("pipeline"), dict) else {}
    pipeline_slug = slugify(str(pipeline_meta.get("slug") or pipeline_meta.get("name") or "agent-pipeline"), fallback="agent-pipeline")
    before_statuses = _pipeline_stage_statuses(root, safe_pipeline_id, stages)
    eligible = [
        stage
        for stage, status in zip(stages, before_statuses)
        if status.get("stage_status") == "ready"
    ]
    if stage_limit is not None:
        eligible = eligible[:stage_limit]
    plans: list[AgentPlanResult] = []
    stage_order = {stage.id: index for index, stage in enumerate(stages, start=1)}
    for stage in eligible:
        plans.append(
            _create_pipeline_stage_plan(
                vault,
                spec,
                stage,
                pipeline_id=safe_pipeline_id,
                pipeline_slug=pipeline_slug,
                stage_order=stage_order[stage.id],
                subject_key=f"pipeline\0{safe_pipeline_id}\0{stage.id}",
                prompt_fingerprint=prompt,
            )
        )
    stage_statuses = _pipeline_stage_statuses(root, safe_pipeline_id, stages)
    summary = _pipeline_summary(stage_statuses, scheduled_count=len(plans))
    advance_status = _pipeline_advance_status(summary, scheduled_count=len(plans))
    generated_at = _now()
    advance_id = _pipeline_advance_id(generated_at, safe_pipeline_id, summary, plans)
    payload: dict[str, object] = {
        "schema": AGENT_PIPELINE_ADVANCE_SCHEMA,
        "advance_id": advance_id,
        "pipeline_id": safe_pipeline_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "pipeline_path": _relative_vault_path(vault, pipeline_path),
        "advance_status": advance_status,
        "plans": [_pipeline_plan_record(vault, plan) for plan in plans],
        "stage_statuses": stage_statuses,
        "summary": summary,
        "recommendations": _pipeline_recommendations(advance_status, summary),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_prefix", "subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    advance_path = safe_child(root, "pipeline-advances", f"{advance_id}.json")
    report_path = safe_child(root, "pipeline-advances", f"{advance_id}.md")
    advance_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(advance_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_pipeline_advance_report(payload))
    return AgentPipelineAdvanceResult(
        experiment=spec.slug,
        pipeline_id=safe_pipeline_id,
        advance_id=advance_id,
        path=written_json,
        report_path=written_report,
        plans=tuple(plans),
        payload=payload,
    )


def create_agent_arena(
    vault_dir: Path,
    config_data: Mapping[str, object],
    *,
    subject_key: str,
    prompt_text: str | None = None,
    prompt_source_name: str | None = None,
    lanes: tuple[str, ...] | None = None,
    replicas: int | None = None,
    max_runs: int = MAX_ARENA_RUNS,
) -> AgentArenaResult:
    if not subject_key.strip():
        raise ValueError("subject_key is required")
    spec = ExperimentSpec.from_mapping(config_data)
    if len(spec.variants) < 2:
        raise ValueError("agent arena requires at least two variants")
    run_limit = _positive_int(max_runs, field="max_runs")
    if run_limit > MAX_ARENA_RUNS:
        raise ValueError(f"max_runs must be {MAX_ARENA_RUNS} or fewer")
    vault = ensure_vault(vault_dir)
    lane_specs = _parallel_lanes(config_data, lanes=lanes)
    replica_count = _parallel_replicas(config_data, replicas=replicas)
    pairs = _arena_variant_pairs(spec)
    requested_matches = len(pairs) * len(lane_specs) * replica_count
    requested_runs = requested_matches * 2
    generated_at = _now()
    subject_hash = _hash_text(f"subject\0{subject_key}")
    prompt = _content_fingerprint(prompt_text, source_name=prompt_source_name)
    arena_id = _arena_id(
        generated_at=generated_at,
        experiment_slug=spec.slug,
        subject_hash=subject_hash,
        variant_ids=[variant.id for variant in spec.variants],
        lane_ids=[lane.id for lane in lane_specs],
        replicas=replica_count,
    )
    plan_id = _plan_id(
        generated_at=generated_at,
        experiment_slug=spec.slug,
        subject_hash=_hash_text(f"arena\0{subject_key}\0{arena_id}"),
        prompt_sha256=prompt.get("sha256"),
    )
    runs: list[AgentRunResult] = []
    run_records: list[dict[str, object]] = []
    match_records: list[dict[str, object]] = []
    for pair_index, (variant_a, variant_b) in enumerate(pairs, start=1):
        for lane in lane_specs:
            for replica in range(1, replica_count + 1):
                if len(runs) + 2 > run_limit:
                    continue
                pair_id = _arena_pair_id(variant_a.id, variant_b.id)
                match_id = _arena_match_id(pair_id, lane.id, replica)
                block_id = match_id
                first, second = (
                    (variant_b, variant_a)
                    if (pair_index + replica) % 2 == 0
                    else (variant_a, variant_b)
                )
                match_runs: list[dict[str, object]] = []
                for arena_role, variant, opponent in (
                    ("a", first, second),
                    ("b", second, first),
                ):
                    child_subject = (
                        f"{subject_key}\0{arena_id}\0{plan_id}\0{match_id}\0"
                        f"{lane.id}\0{replica}\0{arena_role}\0{variant.id}"
                    )
                    context = {
                        "plan_id": plan_id,
                        "arena_id": arena_id,
                        "match_id": match_id,
                        "pair_id": pair_id,
                        "block_id": block_id,
                        "lane_id": lane.id,
                        "role": lane.role,
                        "replica": replica,
                        "merge_strategy": "arena-head-to-head",
                        "strategy": "arena-round-robin",
                        "arena_role": arena_role,
                        "opponent_variant_id": opponent.id,
                    }
                    if lane.objective:
                        context["objective"] = lane.objective
                    run = _write_agent_run(
                        vault,
                        spec,
                        selected=variant,
                        bucket=_matrix_assignment_bucket(spec, variant),
                        subject_key=child_subject,
                        prompt_text=None,
                        prompt_source_name=None,
                        prompt_fingerprint=prompt,
                        parallel_context=context,
                        assignment_strategy="arena-round-robin",
                    )
                    runs.append(run)
                    record = {
                        "run_id": run.run_id,
                        "lane_id": lane.id,
                        "role": lane.role,
                        "replica": replica,
                        "variant_id": run.variant_id,
                        "path": _relative_vault_path(vault, run.path),
                        "arena_id": arena_id,
                        "match_id": match_id,
                        "pair_id": pair_id,
                        "block_id": block_id,
                        "arena_role": arena_role,
                        "opponent_variant_id": opponent.id,
                    }
                    run_records.append(record)
                    match_runs.append(
                        {
                            "run_id": run.run_id,
                            "variant_id": run.variant_id,
                            "arena_role": arena_role,
                        }
                    )
                match_records.append(
                    {
                        "match_id": match_id,
                        "pair_id": pair_id,
                        "block_id": block_id,
                        "lane_id": lane.id,
                        "replica": replica,
                        "variant_a_id": first.id,
                        "variant_b_id": second.id,
                        "runs": match_runs,
                    }
                )
    scheduled_matches = len(match_records)
    scheduled_runs = len(runs)
    truncated = scheduled_runs < requested_runs
    arena_status = (
        "scheduled-partial"
        if truncated and scheduled_runs
        else "scheduled"
        if scheduled_runs
        else "no-runs"
    )
    root = safe_child(vault, "agent-runs", spec.slug)
    plan_path: Path | None = None
    plan_report_path: Path | None = None
    if scheduled_runs:
        plan_payload = _arena_plan_payload(
            spec,
            generated_at=generated_at,
            plan_id=plan_id,
            arena_id=arena_id,
            subject_hash=subject_hash,
            prompt=prompt,
            lanes=lane_specs,
            run_records=run_records,
            match_records=match_records,
        )
        plan_path = safe_child(root, "plans", f"{plan_id}.json")
        plan_report_path = safe_child(root, "plans", f"{plan_id}.md")
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path = write_unique_text(
            plan_path,
            json.dumps(plan_payload, indent=2, sort_keys=True) + "\n",
        )
        plan_report_path = write_unique_text(plan_report_path, _render_plan_report(plan_payload))
    summary = {
        "variant_count": len(spec.variants),
        "pair_count": len(pairs),
        "lane_count": len(lane_specs),
        "replicas": replica_count,
        "requested_matches": requested_matches,
        "scheduled_matches": scheduled_matches,
        "requested_runs": requested_runs,
        "scheduled_runs": scheduled_runs,
        "max_runs": run_limit,
        "truncated": truncated,
    }
    payload: dict[str, object] = {
        "schema": AGENT_ARENA_SCHEMA,
        "arena_id": arena_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "arena_status": arena_status,
        "plan_id": plan_id if scheduled_runs else None,
        "plan_path": _relative_vault_path(vault, plan_path) if plan_path else None,
        "plan_report_path": (
            _relative_vault_path(vault, plan_report_path) if plan_report_path else None
        ),
        "primary_metric": spec.primary_metric.as_dict(),
        "summary": summary,
        "policy": {
            "strategy": "round-robin-head-to-head",
            "replicas": replica_count,
            "max_runs": run_limit,
            "balanced_order": True,
        },
        "parallel": {
            "lanes": [lane.as_dict() for lane in lane_specs],
        },
        "variants": [variant.as_dict() for variant in spec.variants],
        "prompt": prompt,
        "matches": match_records,
        "runs": run_records,
        "recommendations": _arena_recommendations(arena_status, summary),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    arena_path = safe_child(root, "arenas", f"{arena_id}.json")
    report_path = safe_child(root, "arenas", f"{arena_id}.md")
    arena_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(arena_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_arena_report(payload))
    return AgentArenaResult(
        experiment=spec.slug,
        arena_id=arena_id,
        plan_id=plan_id if scheduled_runs else None,
        path=written_json,
        report_path=written_report,
        plan_path=plan_path,
        plan_report_path=plan_report_path,
        runs=tuple(runs),
        payload=payload,
    )


def report_agent_arena(
    vault_dir: Path,
    *,
    arena_id: str,
    min_completed_ratio: float = 1.0,
) -> AgentArenaReportResult:
    safe_arena_id = _safe_run_id(arena_id)
    completion_floor = _ratio(min_completed_ratio, field="min_completed_ratio")
    vault = ensure_vault(vault_dir)
    arena_path, arena = _load_arena_record(vault, safe_arena_id)
    spec = ExperimentSpec.from_mapping(arena.get("experiment"))
    root = arena_path.parent.parent
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    metric = spec.primary_metric
    match_results = _arena_report_matches(
        arena,
        outcomes_by_run=outcomes_by_run,
        metric=metric,
    )
    pairwise = _arena_report_pairwise(spec, match_results)
    variant_summaries = _arena_report_variant_summaries(
        spec,
        match_results,
        outcomes_by_run=outcomes_by_run,
        metric=metric,
    )
    winner = _arena_report_winner(spec, variant_summaries)
    summary = _arena_report_summary(
        arena,
        match_results,
        min_completed_ratio=completion_floor,
    )
    report_status = _arena_report_status(summary)
    recommendations = _arena_report_recommendations(
        summary,
        variant_summaries,
        winner_variant_id=winner,
    )
    generated_at = _now()
    report_id = _arena_report_id(generated_at, safe_arena_id, summary, variant_summaries)
    payload: dict[str, object] = {
        "schema": AGENT_ARENA_REPORT_SCHEMA,
        "report_id": report_id,
        "arena_id": safe_arena_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "arena_path": _relative_vault_path(vault, arena_path),
        "plan_id": arena.get("plan_id"),
        "report_status": report_status,
        "primary_metric": metric.as_dict(),
        "winner_variant_id": winner,
        "policy": {
            "min_completed_ratio": completion_floor,
            "comparison": "round-robin-head-to-head",
        },
        "summary": summary,
        "variant_summaries": variant_summaries,
        "pairwise": pairwise,
        "matches": match_results,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_path = safe_child(root, "arena-reports", f"{report_id}.json")
    markdown_path = safe_child(root, "arena-reports", f"{report_id}.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(report_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(markdown_path, _render_arena_report_report(payload))
    return AgentArenaReportResult(
        experiment=spec.slug,
        arena_id=safe_arena_id,
        report_id=report_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def create_agent_judge_panel(
    vault_dir: Path,
    config_data: Mapping[str, object],
    *,
    plan_id: str,
    metric_name: str = "judge_score",
    metric_direction: str = "maximize",
    judge_variants: tuple[str, ...] | None = None,
    replicas: int | None = None,
    include_pending_targets: bool = False,
    include_self_judges: bool = False,
    max_runs: int = MAX_JUDGE_PANEL_RUNS,
) -> AgentJudgePanelResult:
    _safe_plan_id(plan_id)
    spec = ExperimentSpec.from_mapping(config_data)
    metric = MetricSpec(
        name=_safe_label(metric_name),
        direction=_normalize_direction(metric_direction),
    )
    run_limit = _positive_int(max_runs, field="max_runs")
    if run_limit > MAX_JUDGE_PANEL_RUNS:
        raise ValueError(f"max_runs must be {MAX_JUDGE_PANEL_RUNS} or fewer")
    replica_count = _parallel_replicas(config_data, replicas=replicas)
    vault = ensure_vault(vault_dir)
    source_plan_path, source_plan = _load_plan_record(vault, plan_id)
    source_experiment = _plan_experiment(source_plan)
    if str(source_experiment["slug"]) != spec.slug:
        raise ValueError("judge panel config experiment must match the source plan")
    root = safe_child(vault, "agent-runs", spec.slug)
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    target_runs = _judge_panel_targets(
        root,
        source_plan,
        outcomes_by_run=outcomes_by_run,
        include_pending=include_pending_targets,
    )
    judges = _judge_panel_variants(spec, judge_variants)
    prompt = (
        source_plan.get("prompt")
        if isinstance(source_plan.get("prompt"), dict)
        else _content_fingerprint(None, source_name=None)
    )
    generated_at = _now()
    panel_id = _judge_panel_id(
        generated_at,
        spec.slug,
        plan_id,
        [str(item["run_id"]) for item in target_runs],
        [variant.id for variant in judges],
        metric.as_dict(),
    )
    judge_plan_id = _plan_id(
        generated_at=generated_at,
        experiment_slug=spec.slug,
        subject_hash=_hash_text(f"judge-panel\0{plan_id}\0{panel_id}"),
        prompt_sha256=prompt.get("sha256"),
    )
    runs: list[AgentRunResult] = []
    run_records: list[dict[str, object]] = []
    target_records: list[dict[str, object]] = []
    for target in target_runs:
        target_variant_id = str(target["variant_id"])
        target_outcome = outcomes_by_run.get(str(target["run_id"]))
        target_record = {
            "target_run_id": target["run_id"],
            "target_variant_id": target_variant_id,
            "source_lane_id": target.get("lane_id"),
            "source_role": target.get("role"),
            "source_replica": target.get("replica"),
            "outcome_id": target_outcome.get("outcome_id") if target_outcome else None,
            "outcome_status": target_outcome.get("status") if target_outcome else "pending",
            "output": (
                target_outcome.get("output")
                if isinstance(target_outcome, dict) and isinstance(target_outcome.get("output"), dict)
                else None
            ),
            "judge_runs": [],
        }
        for judge_variant in judges:
            if not include_self_judges and judge_variant.id == target_variant_id:
                continue
            for replica in range(1, replica_count + 1):
                if len(runs) >= run_limit:
                    continue
                child_subject = (
                    f"judge-panel\0{panel_id}\0{judge_plan_id}\0"
                    f"{target['run_id']}\0{judge_variant.id}\0{replica}"
                )
                context = {
                    "plan_id": judge_plan_id,
                    "judge_panel_id": panel_id,
                    "source_plan_id": plan_id,
                    "target_run_id": target["run_id"],
                    "target_variant_id": target_variant_id,
                    "judge_variant_id": judge_variant.id,
                    "lane_id": "judge",
                    "role": "judge",
                    "replica": replica,
                    "merge_strategy": "judge-panel",
                    "strategy": "judge-panel",
                    "metric": metric.as_dict(),
                }
                if target_record.get("outcome_id"):
                    context["target_outcome_id"] = target_record["outcome_id"]
                run = _write_agent_run(
                    vault,
                    spec,
                    selected=judge_variant,
                    bucket=_matrix_assignment_bucket(spec, judge_variant),
                    subject_key=child_subject,
                    prompt_text=None,
                    prompt_source_name=None,
                    prompt_fingerprint=prompt,
                    parallel_context=context,
                    assignment_strategy="judge-panel",
                )
                runs.append(run)
                record = {
                    "run_id": run.run_id,
                    "lane_id": "judge",
                    "role": "judge",
                    "replica": replica,
                    "variant_id": run.variant_id,
                    "path": _relative_vault_path(vault, run.path),
                    "judge_panel_id": panel_id,
                    "source_plan_id": plan_id,
                    "target_run_id": target["run_id"],
                    "target_variant_id": target_variant_id,
                    "judge_variant_id": judge_variant.id,
                }
                run_records.append(record)
                judge_runs = target_record.get("judge_runs")
                if isinstance(judge_runs, list):
                    judge_runs.append(
                        {
                            "run_id": run.run_id,
                            "judge_variant_id": judge_variant.id,
                            "replica": replica,
                        }
                    )
        target_records.append(target_record)
    scheduled_runs = len(runs)
    requested_runs = _judge_panel_requested_runs(
        target_runs,
        judges=judges,
        replicas=replica_count,
        include_self_judges=include_self_judges,
    )
    panel_status = (
        "scheduled-partial"
        if scheduled_runs < requested_runs and scheduled_runs
        else "scheduled"
        if scheduled_runs
        else "no-runs"
    )
    plan_path: Path | None = None
    plan_report_path: Path | None = None
    if scheduled_runs:
        plan_payload = _judge_panel_plan_payload(
            spec,
            generated_at=generated_at,
            plan_id=judge_plan_id,
            panel_id=panel_id,
            source_plan_id=plan_id,
            source_plan_path=_relative_vault_path(vault, source_plan_path),
            prompt=prompt,
            metric=metric,
            run_records=run_records,
        )
        plan_path = safe_child(root, "plans", f"{judge_plan_id}.json")
        plan_report_path = safe_child(root, "plans", f"{judge_plan_id}.md")
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path = write_unique_text(
            plan_path,
            json.dumps(plan_payload, indent=2, sort_keys=True) + "\n",
        )
        plan_report_path = write_unique_text(plan_report_path, _render_plan_report(plan_payload))
    summary = {
        "target_count": len(target_runs),
        "judge_variant_count": len(judges),
        "replicas": replica_count,
        "requested_runs": requested_runs,
        "scheduled_runs": scheduled_runs,
        "max_runs": run_limit,
        "include_pending_targets": bool(include_pending_targets),
        "include_self_judges": bool(include_self_judges),
        "truncated": scheduled_runs < requested_runs,
    }
    payload: dict[str, object] = {
        "schema": AGENT_JUDGE_PANEL_SCHEMA,
        "panel_id": panel_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "panel_status": panel_status,
        "source_plan_id": plan_id,
        "source_plan_path": _relative_vault_path(vault, source_plan_path),
        "plan_id": judge_plan_id if scheduled_runs else None,
        "plan_path": _relative_vault_path(vault, plan_path) if plan_path else None,
        "plan_report_path": (
            _relative_vault_path(vault, plan_report_path) if plan_report_path else None
        ),
        "judge_metric": metric.as_dict(),
        "summary": summary,
        "policy": {
            "strategy": "multi-judge-panel",
            "replicas": replica_count,
            "max_runs": run_limit,
            "include_pending_targets": bool(include_pending_targets),
            "include_self_judges": bool(include_self_judges),
        },
        "judge_variants": [variant.as_dict() for variant in judges],
        "targets": target_records,
        "runs": run_records,
        "recommendations": _judge_panel_recommendations(panel_status, summary),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    panel_path = safe_child(root, "judge-panels", f"{panel_id}.json")
    report_path = safe_child(root, "judge-panels", f"{panel_id}.md")
    panel_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(panel_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_judge_panel_report(payload))
    return AgentJudgePanelResult(
        experiment=spec.slug,
        panel_id=panel_id,
        plan_id=judge_plan_id if scheduled_runs else None,
        path=written_json,
        report_path=written_report,
        plan_path=plan_path,
        plan_report_path=plan_report_path,
        runs=tuple(runs),
        payload=payload,
    )


def report_agent_judge_panel(
    vault_dir: Path,
    *,
    panel_id: str,
    min_completed_ratio: float = 1.0,
) -> AgentJudgePanelReportResult:
    safe_panel_id = _safe_run_id(panel_id)
    completion_floor = _ratio(min_completed_ratio, field="min_completed_ratio")
    vault = ensure_vault(vault_dir)
    panel_path, panel = _load_judge_panel_record(vault, safe_panel_id)
    spec = ExperimentSpec.from_mapping(panel.get("experiment"))
    root = panel_path.parent.parent
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    metric = MetricSpec.from_value(panel.get("judge_metric"))
    target_summaries = _judge_panel_target_summaries(
        panel,
        outcomes_by_run=outcomes_by_run,
        metric=metric,
    )
    variant_summaries = _judge_panel_variant_summaries(
        spec,
        target_summaries,
        metric=metric,
    )
    judge_summaries = _judge_panel_judge_summaries(panel, outcomes_by_run=outcomes_by_run, metric=metric)
    winner_target = _judge_panel_winner_target(target_summaries, metric=metric)
    winner_variant = _judge_panel_winner_variant(variant_summaries, metric=metric)
    summary = _judge_panel_report_summary(
        panel,
        target_summaries,
        min_completed_ratio=completion_floor,
    )
    report_status = _judge_panel_report_status(summary)
    recommendations = _judge_panel_report_recommendations(
        summary,
        winner_variant_id=winner_variant,
    )
    generated_at = _now()
    report_id = _judge_panel_report_id(generated_at, safe_panel_id, summary, variant_summaries)
    payload: dict[str, object] = {
        "schema": AGENT_JUDGE_PANEL_REPORT_SCHEMA,
        "report_id": report_id,
        "panel_id": safe_panel_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "panel_path": _relative_vault_path(vault, panel_path),
        "source_plan_id": panel.get("source_plan_id"),
        "plan_id": panel.get("plan_id"),
        "report_status": report_status,
        "judge_metric": metric.as_dict(),
        "winner_target_run_id": winner_target.get("target_run_id") if winner_target else None,
        "winner_variant_id": winner_variant,
        "summary": summary,
        "target_summaries": target_summaries,
        "variant_summaries": variant_summaries,
        "judge_summaries": judge_summaries,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_path = safe_child(root, "judge-panel-reports", f"{report_id}.json")
    markdown_path = safe_child(root, "judge-panel-reports", f"{report_id}.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(report_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(markdown_path, _render_judge_panel_report_report(payload))
    return AgentJudgePanelReportResult(
        experiment=spec.slug,
        panel_id=safe_panel_id,
        report_id=report_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def _create_parallel_agent_plan(
    vault_dir: Path,
    config_data: Mapping[str, object],
    *,
    subject_key: str,
    prompt_text: str | None,
    prompt_source_name: str | None,
    lanes: tuple[str, ...] | None,
    replicas: int | None,
    strategy: str,
    prompt_fingerprint: Mapping[str, object] | None = None,
    suite_context: Mapping[str, object] | None = None,
    pipeline_context: Mapping[str, object] | None = None,
    matrix_variant_ids: tuple[str, ...] | None = None,
) -> AgentPlanResult:
    spec = ExperimentSpec.from_mapping(config_data)
    vault = ensure_vault(vault_dir)
    lane_specs = _parallel_lanes(config_data, lanes=lanes)
    replica_count = _parallel_replicas(config_data, replicas=replicas)
    matrix_mode = strategy == "variant-matrix"
    variant_choices: tuple[ModelVariant | None, ...] = (
        _matrix_variant_choices(spec, matrix_variant_ids)
        if matrix_mode
        else (None,)
    )
    run_count = len(lane_specs) * replica_count * len(variant_choices)
    if run_count > MAX_PARALLEL_RUNS:
        raise ValueError(f"parallel plan exceeds {MAX_PARALLEL_RUNS} run limit")

    generated_at = _now()
    subject_hash = _hash_text(f"subject\0{subject_key}")
    prompt = (
        _safe_prompt_fingerprint(prompt_fingerprint)
        if prompt_fingerprint is not None
        else _content_fingerprint(prompt_text, source_name=prompt_source_name)
    )
    config_hash = _hash_json(spec.as_dict())
    merge_strategy = _parallel_merge_strategy(config_data)
    plan_id = _plan_id(
        generated_at=generated_at,
        experiment_slug=spec.slug,
        subject_hash=subject_hash,
        prompt_sha256=prompt.get("sha256"),
    )
    runs: list[AgentRunResult] = []
    run_records: list[dict[str, object]] = []
    for lane in lane_specs:
        for replica in range(1, replica_count + 1):
            for forced_variant in variant_choices:
                variant_suffix = f"\0{forced_variant.id}" if forced_variant else ""
                child_subject = f"{subject_key}\0{plan_id}\0{lane.id}{variant_suffix}\0{replica}"
                if forced_variant is None:
                    selected, bucket = assign_variant(spec, child_subject)
                    assignment_strategy = "weighted-sha256"
                else:
                    selected = forced_variant
                    bucket = _matrix_assignment_bucket(spec, forced_variant)
                    assignment_strategy = "variant-matrix"
                context = {
                    "plan_id": plan_id,
                    "lane_id": lane.id,
                    "role": lane.role,
                    "replica": replica,
                    "merge_strategy": merge_strategy,
                    "strategy": strategy,
                }
                if forced_variant is not None:
                    context["matrix_cell"] = f"{lane.id}:{forced_variant.id}:{replica}"
                    context["forced_variant_id"] = forced_variant.id
                if lane.objective:
                    context["objective"] = lane.objective
                if suite_context:
                    context["suite_id"] = suite_context["suite_id"]
                    context["suite_slug"] = suite_context["suite_slug"]
                    context["case_id"] = suite_context["case_id"]
                    context["case_hash"] = suite_context["case_hash"]
                    if suite_context.get("curriculum_id"):
                        context["curriculum_id"] = suite_context["curriculum_id"]
                    if suite_context.get("curriculum_case_rank"):
                        context["curriculum_case_rank"] = suite_context["curriculum_case_rank"]
                if pipeline_context:
                    context["pipeline_id"] = pipeline_context["pipeline_id"]
                    context["pipeline_slug"] = pipeline_context["pipeline_slug"]
                    context["stage_id"] = pipeline_context["stage_id"]
                    context["stage_order"] = pipeline_context["stage_order"]
                run = _write_agent_run(
                    vault,
                    spec,
                    selected=selected,
                    bucket=bucket,
                    subject_key=child_subject,
                    prompt_text=prompt_text,
                    prompt_source_name=prompt_source_name,
                    prompt_fingerprint=prompt if prompt_fingerprint is not None else None,
                    parallel_context=context,
                    assignment_strategy=assignment_strategy,
                )
                runs.append(run)
                record = {
                    "run_id": run.run_id,
                    "lane_id": lane.id,
                    "role": lane.role,
                    "replica": replica,
                    "variant_id": run.variant_id,
                    "path": _relative_vault_path(vault, run.path),
                }
                if forced_variant is not None:
                    record["matrix_cell"] = context["matrix_cell"]
                run_records.append(record)
    payload: dict[str, object] = {
        "schema": AGENT_PLAN_SCHEMA,
        "plan_id": plan_id,
        "generated_at": generated_at,
        "experiment": {
            "name": spec.name,
            "slug": spec.slug,
            "config_hash": config_hash,
            "description": spec.description,
            "primary_metric": spec.primary_metric.as_dict(),
            "rubric": spec.rubric.as_dict(),
            "traffic_salt": spec.traffic_salt,
            "guardrails": list(spec.guardrails),
            "min_trials_per_variant": spec.min_trials_per_variant,
        },
        "parallel": {
            "strategy": strategy,
            "merge_strategy": merge_strategy,
            "replicas": replica_count,
            "lane_count": len(lane_specs),
            "variant_count": len(variant_choices) if matrix_mode else None,
            "matrix_variant_ids": [
                variant.id
                for variant in variant_choices
                if isinstance(variant, ModelVariant)
            ],
            "run_count": len(runs),
            "lanes": [item.as_dict() for item in lane_specs],
            "subject_hash": subject_hash,
        },
        "variants": [item.as_dict() for item in spec.variants],
        "prompt": prompt,
        "runs": run_records,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output"],
        },
    }
    if suite_context:
        payload["suite"] = dict(suite_context)
    if pipeline_context:
        payload["pipeline"] = dict(pipeline_context)
    if not matrix_mode:
        parallel_payload = payload["parallel"]
        if isinstance(parallel_payload, dict):
            parallel_payload.pop("variant_count", None)
    plan_path = safe_child(vault, "agent-runs", spec.slug, "plans", f"{plan_id}.json")
    report_path = safe_child(vault, "agent-runs", spec.slug, "plans", f"{plan_id}.md")
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(plan_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_plan_report(payload))
    return AgentPlanResult(
        experiment=spec.slug,
        plan_id=plan_id,
        path=written_json,
        report_path=written_report,
        runs=tuple(runs),
        payload=payload,
    )


def merge_agent_plan(vault_dir: Path, *, plan_id: str) -> AgentMergeResult:
    _safe_plan_id(plan_id)
    vault = ensure_vault(vault_dir)
    plan_path, plan = _load_plan_record(vault, plan_id)
    experiment = _plan_experiment(plan)
    experiment_slug = str(experiment["slug"])
    root = safe_child(vault, "agent-runs", experiment_slug)
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    metric = MetricSpec.from_value(experiment.get("primary_metric"))
    expected_runs = _effective_plan_runs(root, plan)
    lane_summaries = _plan_lane_summaries(
        plan,
        outcomes_by_run,
        primary_metric=metric,
        plan_runs=expected_runs,
    )
    recommended = _recommended_plan_run(lane_summaries, primary_metric=metric)
    generated_at = _now()
    merge_id = _merge_id(generated_at, plan_id, lane_summaries)
    completed = sum(1 for item in expected_runs if item["run_id"] in outcomes_by_run)
    if completed == 0:
        merge_status = "no-outcomes"
    elif completed == len(expected_runs):
        merge_status = "complete"
    else:
        merge_status = "partial"
    payload: dict[str, object] = {
        "schema": AGENT_MERGE_SCHEMA,
        "merge_id": merge_id,
        "plan_id": plan_id,
        "generated_at": generated_at,
        "experiment": experiment,
        "plan_path": _relative_vault_path(vault, plan_path),
        "merge_status": merge_status,
        "expected_runs": len(expected_runs),
        "completed_runs": completed,
        "primary_metric": metric.as_dict(),
        "lane_summaries": lane_summaries,
        "recommended_run_id": recommended["run_id"] if recommended else None,
        "recommended_variant_id": recommended["variant_id"] if recommended else None,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    merge_path = safe_child(root, "merges", f"{merge_id}.json")
    report_path = safe_child(root, "merges", f"{merge_id}.md")
    merge_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(merge_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_merge_report(payload))
    return AgentMergeResult(
        experiment=experiment_slug,
        merge_id=merge_id,
        plan_id=plan_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def claim_agent_run(
    vault_dir: Path,
    *,
    plan_id: str,
    client_id: str,
    lane_id: str | None = None,
    ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
    claim_strategy: str = DEFAULT_CLAIM_STRATEGY,
) -> AgentClaimResult:
    _safe_plan_id(plan_id)
    client = _safe_text_label(client_id, field="client_id", max_length=120)
    ttl = _bounded_ttl(ttl_seconds)
    requested_lane = slugify(lane_id, fallback="lane") if lane_id else None
    strategy = _claim_strategy(claim_strategy)
    vault = ensure_vault(vault_dir)
    plan_path, plan = _load_plan_record(vault, plan_id)
    experiment = _plan_experiment(plan)
    experiment_slug = str(experiment["slug"])
    root = safe_child(vault, "agent-runs", experiment_slug)
    with _agent_claim_lock(root, plan_id):
        _raise_for_active_holds(root, scopes=("dispatch",))
        outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
        run_records_by_id = {
            str(item.get("run_id")): item
            for item in _load_run_records(root)
            if isinstance(item.get("run_id"), str)
        }
        claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
        heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
        now = _utc_now()
        active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
        active_quarantines = _active_agent_quarantines(root, now=now)
        plan_runs = _effective_plan_runs(root, plan)
        candidate_pool = _claim_candidates(
            plan_runs,
            requested_lane=requested_lane,
            outcomes_by_run=outcomes_by_run,
            active_claims=active_claims,
            active_quarantines=[],
            run_records_by_id=run_records_by_id,
        )
        candidates = _claim_candidates(
            plan_runs,
            requested_lane=requested_lane,
            outcomes_by_run=outcomes_by_run,
            active_claims=active_claims,
            active_quarantines=active_quarantines,
            run_records_by_id=run_records_by_id,
        )
        candidate = _select_claim_candidate(
            plan_runs,
            candidates,
            requested_lane=requested_lane,
            outcomes_by_run=outcomes_by_run,
            active_claims=active_claims,
            strategy=strategy,
        )
        if candidate is None:
            raise FileNotFoundError("No unclaimed pending agent run is available for this plan")

        claimed_at_dt = _utc_now()
        expires_at_dt = claimed_at_dt + timedelta(seconds=ttl)
        claim_id = _claim_id(claimed_at_dt.isoformat(), plan_id, str(candidate["run_id"]), client)
        payload: dict[str, object] = {
            "schema": AGENT_CLAIM_SCHEMA,
            "claim_id": claim_id,
            "generated_at": claimed_at_dt.isoformat(),
            "plan_id": plan_id,
            "experiment": experiment,
            "plan_path": _relative_vault_path(vault, plan_path),
            "run": candidate,
            "claim": {
                "client_id": client,
                "claimed_at": claimed_at_dt.isoformat(),
                "expires_at": expires_at_dt.isoformat(),
                "ttl_seconds": ttl,
                "status": "active",
            },
            "scheduler": {
                "strategy": strategy,
                "lane_id": requested_lane,
                "candidate_count": len(candidates),
                "quarantined_candidate_count": len(candidate_pool) - len(candidates),
                "active_quarantine_count": len(active_quarantines),
            },
            "privacy": {
                "mode": "metadata-only",
                "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
            },
        }
        claim_path = safe_child(root, "claims", f"{claim_id}.json")
        claim_path.parent.mkdir(parents=True, exist_ok=True)
        written = write_unique_text(claim_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return AgentClaimResult(
        experiment=experiment_slug,
        plan_id=plan_id,
        run_id=str(candidate["run_id"]),
        claim_id=claim_id,
        path=written,
        payload=payload,
    )


def dispatch_agent_plan(
    vault_dir: Path,
    *,
    plan_id: str,
    client_prefix: str,
    count: int,
    lane_id: str | None = None,
    ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
    claim_strategy: str = DEFAULT_CLAIM_STRATEGY,
) -> AgentDispatchResult:
    _safe_plan_id(plan_id)
    requested_count = _positive_int(count, field="dispatch count")
    if requested_count > MAX_PARALLEL_RUNS:
        raise ValueError(f"dispatch count must be {MAX_PARALLEL_RUNS} or fewer")
    client = _safe_text_label(client_prefix, field="client_prefix", max_length=100)
    ttl = _bounded_ttl(ttl_seconds)
    requested_lane = slugify(lane_id, fallback="lane") if lane_id else None
    strategy = _claim_strategy(claim_strategy)
    vault = ensure_vault(vault_dir)
    plan_path, plan = _load_plan_record(vault, plan_id)
    experiment = _plan_experiment(plan)
    experiment_slug = str(experiment["slug"])
    root = safe_child(vault, "agent-runs", experiment_slug)
    claims: list[AgentClaimResult] = []
    packets: list[AgentWorkPacketResult] = []
    entries: list[dict[str, object]] = []
    for index in range(requested_count):
        worker_id = f"{client}-{index + 1:03d}"
        try:
            claim = claim_agent_run(
                vault,
                plan_id=plan_id,
                client_id=worker_id,
                lane_id=requested_lane,
                ttl_seconds=ttl,
                claim_strategy=strategy,
            )
        except FileNotFoundError:
            break
        packet = write_agent_work_packet(vault, claim_id=claim.claim_id)
        claims.append(claim)
        packets.append(packet)
        entries.append(_dispatch_entry(vault, claim, packet, worker_id=worker_id))
    if not entries:
        raise FileNotFoundError("No unclaimed pending agent runs are available for dispatch")

    generated_at = _now()
    dispatch_id = _dispatch_id(generated_at, plan_id, client, entries)
    dispatch_status = "complete" if len(entries) == requested_count else "partial"
    payload: dict[str, object] = {
        "schema": AGENT_DISPATCH_SCHEMA,
        "dispatch_id": dispatch_id,
        "generated_at": generated_at,
        "plan_id": plan_id,
        "experiment": experiment,
        "plan_path": _relative_vault_path(vault, plan_path),
        "dispatch_status": dispatch_status,
        "client_prefix": client,
        "lane_id": requested_lane,
        "ttl_seconds": ttl,
        "claim_strategy": strategy,
        "requested_count": requested_count,
        "claimed_count": len(claims),
        "work_packet_count": len(packets),
        "entries": entries,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    dispatch_path = safe_child(root, "dispatches", f"{dispatch_id}.json")
    report_path = safe_child(root, "dispatches", f"{dispatch_id}.md")
    dispatch_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        dispatch_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_dispatch_report(payload))
    return AgentDispatchResult(
        experiment=experiment_slug,
        plan_id=plan_id,
        dispatch_id=dispatch_id,
        path=written_json,
        report_path=written_report,
        claims=tuple(claims),
        work_packets=tuple(packets),
        payload=payload,
    )


def hold_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    reason: str,
    scopes: tuple[str, ...] | None = None,
    ttl_seconds: int | None = None,
    operator: str | None = None,
) -> AgentHoldResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    root.mkdir(parents=True, exist_ok=True)
    scope_list = _hold_scopes(scopes)
    reason_text = _safe_text_label(reason, field="hold reason", max_length=220)
    ttl = _hold_ttl(ttl_seconds)
    generated_at_dt = _utc_now()
    generated_at = generated_at_dt.isoformat()
    expires_at = (generated_at_dt + timedelta(seconds=ttl)).isoformat() if ttl else None
    hold_id = _hold_id(generated_at, experiment_slug, "hold", scope_list, reason_text)
    payload: dict[str, object] = {
        "schema": AGENT_HOLD_SCHEMA,
        "hold_id": hold_id,
        "generated_at": generated_at,
        "experiment": _hold_experiment_payload(root),
        "action": "hold",
        "hold_status": "active",
        "scopes": list(scope_list),
        "reason": reason_text,
        "expires_at": expires_at,
        "operator": _optional_safe_text(operator, field="operator", max_length=120),
        "released_hold_ids": [],
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    active_before = _active_agent_holds(root, scopes=scope_list, now=generated_at_dt)
    payload["active_holds"] = active_before + [_agent_hold_summary(payload, experiment=experiment_slug)]
    hold_path = safe_child(root, "holds", f"{hold_id}.json")
    report_path = safe_child(root, "holds", f"{hold_id}.md")
    hold_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(hold_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_hold_report(payload))
    return AgentHoldResult(
        experiment=experiment_slug,
        hold_id=hold_id,
        active=True,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def release_agent_hold(
    vault_dir: Path,
    *,
    experiment: str,
    reason: str = "operator release",
    hold_id: str | None = None,
    scopes: tuple[str, ...] | None = None,
    operator: str | None = None,
) -> AgentHoldResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    scope_list = _hold_scopes(scopes)
    reason_text = _safe_text_label(reason, field="release reason", max_length=220)
    safe_hold_id = _safe_run_id(hold_id) if hold_id else None
    generated_at_dt = _utc_now()
    generated_at = generated_at_dt.isoformat()
    active_before = _active_agent_holds(root, scopes=scope_list, now=generated_at_dt)
    if safe_hold_id:
        if not any(str(item.get("hold_id") or "") == safe_hold_id for item in active_before):
            raise FileNotFoundError(f"Active agent hold not found: {safe_hold_id}")
        released_hold_ids = [safe_hold_id]
    else:
        released_hold_ids = [str(item["hold_id"]) for item in active_before if item.get("hold_id")]
    release_id = _hold_id(generated_at, experiment_slug, "release", scope_list, reason_text)
    hold_status = "released" if released_hold_ids else "no-active-hold"
    payload: dict[str, object] = {
        "schema": AGENT_HOLD_SCHEMA,
        "hold_id": release_id,
        "generated_at": generated_at,
        "experiment": _hold_experiment_payload(root),
        "action": "release",
        "hold_status": hold_status,
        "scopes": list(scope_list),
        "reason": reason_text,
        "expires_at": None,
        "operator": _optional_safe_text(operator, field="operator", max_length=120),
        "released_hold_ids": released_hold_ids,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    payload["active_holds"] = [
        item for item in active_before if str(item.get("hold_id") or "") not in set(released_hold_ids)
    ]
    hold_path = safe_child(root, "holds", f"{release_id}.json")
    report_path = safe_child(root, "holds", f"{release_id}.md")
    hold_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(hold_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_hold_report(payload))
    return AgentHoldResult(
        experiment=experiment_slug,
        hold_id=release_id,
        active=bool(payload["active_holds"]),
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def quarantine_agent_slice(
    vault_dir: Path,
    *,
    experiment: str,
    reason: str,
    variant_ids: tuple[str, ...] | None = None,
    providers: tuple[str, ...] | None = None,
    lanes: tuple[str, ...] | None = None,
    ttl_seconds: int | None = None,
    operator: str | None = None,
) -> AgentQuarantineResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    target = _quarantine_target(
        variant_ids=variant_ids,
        providers=providers,
        lanes=lanes,
    )
    quarantine_reason = _safe_text_label(reason, field="quarantine reason", max_length=240)
    ttl = _quarantine_ttl(ttl_seconds)
    operator_label = _optional_safe_text(operator, field="operator", max_length=120)
    generated_at_dt = _utc_now()
    expires_at = (
        (generated_at_dt + timedelta(seconds=ttl)).isoformat()
        if ttl is not None
        else None
    )
    quarantine_id = _quarantine_id(
        generated_at_dt.isoformat(),
        experiment_slug,
        "quarantine",
        target,
        quarantine_reason,
    )
    payload: dict[str, object] = {
        "schema": AGENT_QUARANTINE_SCHEMA,
        "quarantine_id": quarantine_id,
        "generated_at": generated_at_dt.isoformat(),
        "experiment": _hold_experiment_payload(root),
        "action": "quarantine",
        "quarantine_status": "active",
        "target": target,
        "reason": quarantine_reason,
        "operator": operator_label,
        "expires_at": expires_at,
        "ttl_seconds": ttl,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    active_before = _active_agent_quarantines(root, now=generated_at_dt)
    payload["active_quarantines"] = active_before + [
        _agent_quarantine_summary(payload, experiment=experiment_slug)
    ]
    quarantine_path = safe_child(root, "quarantines", f"{quarantine_id}.json")
    report_path = safe_child(root, "quarantines", f"{quarantine_id}.md")
    quarantine_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(quarantine_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_quarantine_report(payload))
    return AgentQuarantineResult(
        experiment=experiment_slug,
        quarantine_id=quarantine_id,
        active=True,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def release_agent_quarantine(
    vault_dir: Path,
    *,
    experiment: str,
    reason: str = "operator release",
    quarantine_id: str | None = None,
    variant_ids: tuple[str, ...] | None = None,
    providers: tuple[str, ...] | None = None,
    lanes: tuple[str, ...] | None = None,
    operator: str | None = None,
) -> AgentQuarantineResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    safe_quarantine_id = _safe_run_id(quarantine_id) if quarantine_id else None
    target = _quarantine_target(
        variant_ids=variant_ids,
        providers=providers,
        lanes=lanes,
        require_non_empty=safe_quarantine_id is None,
    )
    release_reason = _safe_text_label(reason, field="quarantine release reason", max_length=240)
    operator_label = _optional_safe_text(operator, field="operator", max_length=120)
    generated_at_dt = _utc_now()
    active_before = _active_agent_quarantines(root, now=generated_at_dt)
    if safe_quarantine_id:
        released_ids = [
            str(item.get("quarantine_id"))
            for item in active_before
            if item.get("quarantine_id") == safe_quarantine_id
        ]
        if not released_ids:
            raise FileNotFoundError(f"Active agent quarantine not found: {safe_quarantine_id}")
    else:
        released_ids = [
            str(item.get("quarantine_id"))
            for item in active_before
            if _quarantine_targets_overlap(
                _quarantine_record_target(item),
                target,
            )
        ]
    release_id = _quarantine_id(
        generated_at_dt.isoformat(),
        experiment_slug,
        "release",
        target,
        release_reason,
    )
    payload: dict[str, object] = {
        "schema": AGENT_QUARANTINE_SCHEMA,
        "quarantine_id": release_id,
        "generated_at": generated_at_dt.isoformat(),
        "experiment": _hold_experiment_payload(root),
        "action": "release",
        "quarantine_status": "released",
        "target": target,
        "reason": release_reason,
        "operator": operator_label,
        "released_quarantine_ids": released_ids,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    payload["active_quarantines"] = [
        item
        for item in active_before
        if str(item.get("quarantine_id") or "") not in set(released_ids)
    ]
    quarantine_path = safe_child(root, "quarantines", f"{release_id}.json")
    report_path = safe_child(root, "quarantines", f"{release_id}.md")
    quarantine_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(quarantine_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_quarantine_report(payload))
    return AgentQuarantineResult(
        experiment=experiment_slug,
        quarantine_id=release_id,
        active=bool(payload["active_quarantines"]),
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def evaluate_agent_circuit(
    vault_dir: Path,
    *,
    experiment: str,
    group_by: str = "provider",
    min_outcomes: int = 3,
    recent_limit: int | None = None,
    max_failure_rate: float = 0.5,
    max_mean_latency_ms: float | None = None,
    max_mean_cost_usd: float | None = None,
    min_primary_metric: float | None = None,
    quarantine_on_trip: bool = False,
    quarantine_ttl_seconds: int | None = None,
    operator: str | None = None,
) -> AgentCircuitResult:
    group = _circuit_group(group_by)
    min_count = _positive_int(min_outcomes, field="min_outcomes")
    limit = _optional_positive_int(recent_limit, field="recent_limit")
    failure_ceiling = _ratio(max_failure_rate, field="max_failure_rate")
    latency_ceiling = _optional_non_negative_number(max_mean_latency_ms, field="max_mean_latency_ms")
    cost_ceiling = _optional_non_negative_number(max_mean_cost_usd, field="max_mean_cost_usd")
    metric_floor = _optional_finite(min_primary_metric, field="min_primary_metric")
    ttl = _quarantine_ttl(quarantine_ttl_seconds)
    operator_label = _optional_safe_text(operator, field="operator", max_length=120)
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    runs_by_id = {
        str(item.get("run_id")): item
        for item in runs
        if isinstance(item.get("run_id"), str)
    }
    latest_outcomes = list(_latest_outcomes_by_run(_load_outcome_records(root)).values())
    latest_outcomes.sort(key=lambda item: str(item.get("logged_at") or ""))
    scoped_outcomes = latest_outcomes[-limit:] if limit is not None else latest_outcomes
    rows = _circuit_group_rows(
        spec,
        scoped_outcomes,
        runs_by_id=runs_by_id,
        group_by=group,
        min_outcomes=min_count,
        max_failure_rate=failure_ceiling,
        max_mean_latency_ms=latency_ceiling,
        max_mean_cost_usd=cost_ceiling,
        min_primary_metric=metric_floor,
    )
    findings = _circuit_findings(rows)
    tripped_rows = [row for row in rows if row.get("circuit_state") == "tripped"]
    actions: list[dict[str, object]] = []
    if quarantine_on_trip:
        for row in tripped_rows:
            group_value = str(row.get("group") or "")
            if not group_value:
                continue
            try:
                quarantine = quarantine_agent_slice(
                    vault,
                    experiment=experiment_slug,
                    reason=f"circuit breaker tripped for {group} {group_value}",
                    variant_ids=(group_value,) if group == "variant" else None,
                    providers=(group_value,) if group == "provider" else None,
                    lanes=(group_value,) if group == "lane" else None,
                    ttl_seconds=ttl,
                    operator=operator_label,
                )
            except Exception as exc:
                actions.append(
                    {
                        "action": "quarantine",
                        "status": "failed",
                        "group_by": group,
                        "group": group_value,
                        "error": _safe_text_label(str(exc), field="circuit action error", max_length=220),
                    }
                )
                continue
            actions.append(
                {
                    "action": "quarantine",
                    "status": "written",
                    "group_by": group,
                    "group": group_value,
                    "quarantine_id": quarantine.quarantine_id,
                    "path": _relative_vault_path(vault, quarantine.path),
                    "report_path": _relative_vault_path(vault, quarantine.report_path),
                }
            )
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    circuit_status = (
        "tripped"
        if fail_count
        else "watch"
        if warn_count
        else "healthy"
    )
    generated_at = _now()
    summary = {
        "outcome_count": len(scoped_outcomes),
        "group_count": len(rows),
        "tripped_groups": len(tripped_rows),
        "action_count": len(actions),
        "fail": fail_count,
        "warn": warn_count,
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "findings": len(findings),
    }
    circuit_id = _circuit_id(generated_at, experiment_slug, group, summary, rows)
    payload: dict[str, object] = {
        "schema": AGENT_CIRCUIT_SCHEMA,
        "circuit_id": circuit_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "circuit_status": circuit_status,
        "tripped": bool(fail_count),
        "primary_metric": spec.primary_metric.as_dict(),
        "policy": {
            "group_by": group,
            "min_outcomes": min_count,
            "recent_limit": limit,
            "max_failure_rate": failure_ceiling,
            "max_mean_latency_ms": latency_ceiling,
            "max_mean_cost_usd": cost_ceiling,
            "min_primary_metric": metric_floor,
            "quarantine_on_trip": bool(quarantine_on_trip),
            "quarantine_ttl_seconds": ttl,
        },
        "summary": summary,
        "groups": rows,
        "findings": findings,
        "actions": actions,
        "recommendations": _circuit_recommendations(circuit_status, findings, actions),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    circuit_path = safe_child(root, "circuits", f"{circuit_id}.json")
    report_path = safe_child(root, "circuits", f"{circuit_id}.md")
    circuit_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(circuit_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_circuit_report(payload))
    return AgentCircuitResult(
        experiment=experiment_slug,
        circuit_id=circuit_id,
        tripped=bool(fail_count),
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def orchestrate_agent_dispatch(
    vault_dir: Path,
    *,
    plan_id: str | None = None,
    suite_id: str | None = None,
    client_prefix: str,
    max_concurrency: int,
    batch_size: int | None = None,
    lane_id: str | None = None,
    ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
    stale_after_seconds: int = 1800,
    claim_strategy: str = DEFAULT_CLAIM_STRATEGY,
) -> AgentOrchestrationResult:
    if bool(plan_id) == bool(suite_id):
        raise ValueError("provide exactly one of plan_id or suite_id")
    max_active = _positive_int(max_concurrency, field="max_concurrency")
    if max_active > MAX_PARALLEL_RUNS:
        raise ValueError(f"max_concurrency must be {MAX_PARALLEL_RUNS} or fewer")
    batch_limit = (
        _positive_int(batch_size, field="batch_size")
        if batch_size is not None
        else max_active
    )
    if batch_limit > MAX_PARALLEL_RUNS:
        raise ValueError(f"batch_size must be {MAX_PARALLEL_RUNS} or fewer")
    client = _safe_text_label(client_prefix, field="client_prefix", max_length=100)
    ttl = _bounded_ttl(ttl_seconds)
    stale_after = _positive_int(stale_after_seconds, field="stale_after_seconds")
    requested_lane = slugify(lane_id, fallback="lane") if lane_id else None
    strategy = _claim_strategy(claim_strategy)

    vault = ensure_vault(vault_dir)
    plan_refs = _orchestration_plan_refs(vault, plan_id=plan_id, suite_id=suite_id)
    generated_at = _now()
    now = _parse_datetime(generated_at) or _utc_now()
    before_plans = [
        _orchestration_plan_summary(
            vault,
            ref,
            lane_id=requested_lane,
            now=now,
            stale_after_seconds=stale_after,
        )
        for ref in plan_refs
    ]
    before_summary = _orchestration_totals(before_plans)
    active_holds = _active_holds_for_plan_refs(plan_refs, scopes=("dispatch",), now=now)
    capacity = 0 if active_holds else max(0, max_active - int(before_summary["active_claims"]))
    dispatches: list[AgentDispatchResult] = []

    for ref, summary in zip(plan_refs, before_plans):
        if capacity <= 0:
            break
        pending = int(summary.get("pending_runs") or 0)
        if pending <= 0:
            continue
        requested_count = min(batch_limit, capacity, pending)
        if requested_count <= 0:
            continue
        dispatch = dispatch_agent_plan(
            vault,
            plan_id=str(ref["plan_id"]),
            client_prefix=f"{client}-{len(dispatches) + 1:03d}",
            count=requested_count,
            lane_id=requested_lane,
            ttl_seconds=ttl,
            claim_strategy=strategy,
        )
        dispatches.append(dispatch)
        claimed = int(dispatch.payload.get("claimed_count") or 0)
        capacity = max(0, capacity - claimed)

    after_now = _utc_now()
    after_plans = [
        _orchestration_plan_summary(
            vault,
            ref,
            lane_id=requested_lane,
            now=after_now,
            stale_after_seconds=stale_after,
        )
        for ref in plan_refs
    ]
    after_summary = _orchestration_totals(after_plans)
    dispatch_records = [
        {
            "dispatch_id": item.dispatch_id,
            "experiment": item.experiment,
            "plan_id": item.plan_id,
            "path": _relative_vault_path(vault, item.path),
            "report_path": _relative_vault_path(vault, item.report_path),
            "dispatch_status": item.payload["dispatch_status"],
            "requested_count": item.payload["requested_count"],
            "claimed_count": item.payload["claimed_count"],
            "work_packet_count": item.payload["work_packet_count"],
        }
        for item in dispatches
    ]
    scope = _orchestration_scope(plan_id=plan_id, suite_id=suite_id, plan_refs=plan_refs)
    status = _orchestration_status(
        before_summary=before_summary,
        after_summary=after_summary,
        dispatch_count=len(dispatches),
        max_concurrency=max_active,
        active_holds=active_holds,
    )
    summary = dict(after_summary)
    summary.update(
        {
            "dispatch_count": len(dispatches),
            "claimed_count": sum(int(item.payload.get("claimed_count") or 0) for item in dispatches),
            "work_packet_count": sum(
                int(item.payload.get("work_packet_count") or 0) for item in dispatches
            ),
            "active_before": before_summary["active_claims"],
            "pending_before": before_summary["pending_runs"],
            "capacity_before": 0 if active_holds else max(0, max_active - int(before_summary["active_claims"])),
            "remaining_capacity": max(0, max_active - int(after_summary["active_claims"])),
            "active_holds": len(active_holds),
        }
    )
    recommendations = _orchestration_recommendations(status, summary)
    orchestration_id = _orchestration_id(
        generated_at,
        scope=scope,
        plan_ids=[str(item["plan_id"]) for item in plan_refs],
        summary=summary,
        dispatches=dispatch_records,
    )
    payload: dict[str, object] = {
        "schema": AGENT_ORCHESTRATION_SCHEMA,
        "orchestration_id": orchestration_id,
        "generated_at": generated_at,
        "scope": scope,
        "orchestration_status": status,
        "policy": {
            "scheduler": "oldest-plan-first",
            "max_concurrency": max_active,
            "batch_size": batch_limit,
            "lane_id": requested_lane,
            "ttl_seconds": ttl,
            "stale_after_seconds": stale_after,
            "client_prefix": client,
            "claim_strategy": strategy,
        },
        "summary": summary,
        "plans_before": before_plans,
        "plans": after_plans,
        "dispatches": dispatch_records,
        "active_holds": active_holds,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    orchestration_path = report_root / f"{orchestration_id}.json"
    report_path = report_root / f"{orchestration_id}.md"
    written_json = write_unique_text(
        orchestration_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_orchestration_report(payload))
    return AgentOrchestrationResult(
        orchestration_id=orchestration_id,
        path=written_json,
        report_path=written_report,
        dispatches=tuple(dispatches),
        payload=payload,
    )


def heartbeat_agent_claim(
    vault_dir: Path,
    *,
    claim_id: str,
    client_id: str,
    ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
) -> AgentHeartbeatResult:
    _safe_run_id(claim_id)
    client = _safe_text_label(client_id, field="client_id", max_length=120)
    ttl = _bounded_ttl(ttl_seconds)
    vault = ensure_vault(vault_dir)
    claim_path, claim = _load_claim_record(vault, claim_id)
    experiment = claim.get("experiment") if isinstance(claim.get("experiment"), dict) else {}
    experiment_slug = str(experiment.get("slug") or "")
    if not experiment_slug:
        raise ValueError("agent claim record is missing experiment slug")
    claim_body = claim.get("claim") if isinstance(claim.get("claim"), dict) else {}
    if claim_body.get("client_id") != client:
        raise ValueError("claim client_id does not match heartbeat client_id")
    run = claim.get("run") if isinstance(claim.get("run"), dict) else {}
    run_id = str(run.get("run_id") or "")
    _safe_run_id(run_id)
    generated_at_dt = _utc_now()
    expires_at_dt = generated_at_dt + timedelta(seconds=ttl)
    heartbeat_id = _heartbeat_id(generated_at_dt.isoformat(), claim_id, client)
    payload: dict[str, object] = {
        "schema": AGENT_HEARTBEAT_SCHEMA,
        "heartbeat_id": heartbeat_id,
        "generated_at": generated_at_dt.isoformat(),
        "experiment": experiment,
        "plan_id": claim.get("plan_id"),
        "claim_id": claim_id,
        "claim_path": _relative_vault_path(vault, claim_path),
        "run_id": run_id,
        "heartbeat": {
            "client_id": client,
            "heartbeat_at": generated_at_dt.isoformat(),
            "expires_at": expires_at_dt.isoformat(),
            "ttl_seconds": ttl,
            "status": "active",
        },
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    heartbeat_path = safe_child(
        vault,
        "agent-runs",
        experiment_slug,
        "heartbeats",
        f"{heartbeat_id}.json",
    )
    heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
    written = write_unique_text(
        heartbeat_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    return AgentHeartbeatResult(
        experiment=experiment_slug,
        claim_id=claim_id,
        run_id=run_id,
        heartbeat_id=heartbeat_id,
        path=written,
        payload=payload,
    )


def retry_agent_run(
    vault_dir: Path,
    *,
    run_id: str,
    reason: str = "manual",
    variant_id: str | None = None,
) -> AgentRetryResult:
    _safe_run_id(run_id)
    vault = ensure_vault(vault_dir)
    run_path, original = _load_run_record(vault, run_id)
    experiment = _run_experiment(original)
    experiment_slug = str(experiment["slug"])
    spec = _spec_from_run(original)
    selected = _retry_variant(original, spec=spec, variant_id=variant_id)
    parallel = original.get("parallel") if isinstance(original.get("parallel"), dict) else {}
    plan_id = parallel.get("plan_id") if isinstance(parallel.get("plan_id"), str) else None
    generated_at = _now()
    retry_reason = _safe_text_label(reason, field="retry reason", max_length=160)
    parallel_context = dict(parallel)
    parallel_context["retry_of_run_id"] = run_id
    parallel_context["retry_reason"] = retry_reason
    replacement = _write_agent_run(
        vault,
        spec,
        selected=selected,
        bucket=_retry_assignment_bucket(spec, selected),
        subject_key=f"retry\0{run_id}\0{generated_at}",
        prompt_text=None,
        prompt_source_name=None,
        prompt_fingerprint=original.get("prompt") if isinstance(original.get("prompt"), dict) else None,
        parallel_context=parallel_context,
        assignment_strategy="retry",
    )
    retry_id = _retry_id(generated_at, run_id, replacement.run_id)
    payload: dict[str, object] = {
        "schema": AGENT_RETRY_SCHEMA,
        "retry_id": retry_id,
        "generated_at": generated_at,
        "experiment": experiment,
        "plan_id": plan_id,
        "reason": retry_reason,
        "replacement_policy": "supersede-original",
        "original_run_id": run_id,
        "original_run_path": _relative_vault_path(vault, run_path),
        "replacement_run": {
            "run_id": replacement.run_id,
            "lane_id": parallel.get("lane_id"),
            "role": parallel.get("role"),
            "replica": parallel.get("replica", 1),
            "variant_id": replacement.variant_id,
            "path": _relative_vault_path(vault, replacement.path),
            "retry_of_run_id": run_id,
        },
        "variant": selected.as_dict(),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    root = safe_child(vault, "agent-runs", experiment_slug)
    retry_path = safe_child(root, "retries", f"{retry_id}.json")
    report_path = safe_child(root, "retries", f"{retry_id}.md")
    retry_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(retry_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_retry_report(payload))
    return AgentRetryResult(
        experiment=experiment_slug,
        retry_id=retry_id,
        original_run_id=run_id,
        replacement_run_id=replacement.run_id,
        path=written_json,
        report_path=written_report,
        run=replacement,
        payload=payload,
    )


def recover_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    max_retries: int = 8,
    stale_after_seconds: int = 1800,
    include_failed: bool = True,
    include_stale: bool = True,
    include_expired: bool = True,
    variant_id: str | None = None,
) -> AgentRecoveryResult:
    limit = _non_negative_int(max_retries, field="max_retries")
    stale_after = _positive_int(stale_after_seconds, field="stale_after_seconds")
    if not (include_failed or include_stale or include_expired):
        raise ValueError("at least one recovery source must be enabled")
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    generated_at = _now()
    now = _parse_datetime(generated_at) or _utc_now()
    candidates: list[dict[str, object]] = []
    for root in roots:
        candidates.extend(
            _recovery_candidates(
                root,
                now=now,
                stale_after_seconds=stale_after,
                include_failed=include_failed,
                include_stale=include_stale,
                include_expired=include_expired,
            )
        )
    selected = candidates[:limit] if limit else []
    retries: list[AgentRetryResult] = []
    entries: list[dict[str, object]] = []
    errors: list[dict[str, object]] = []
    for candidate in selected:
        run_id = str(candidate.get("run_id") or "")
        reason = str(candidate.get("reason") or "recovery")
        try:
            retry = retry_agent_run(
                vault,
                run_id=run_id,
                reason=reason,
                variant_id=variant_id,
            )
        except (FileExistsError, FileNotFoundError, ValueError) as exc:
            errors.append(_recovery_error(candidate, exc))
            continue
        retries.append(retry)
        entries.append(_recovery_entry(vault, candidate, retry))
    scope = slugify(experiment, fallback="all") if experiment else "all"
    status = _recovery_status(
        candidates=len(candidates),
        selected=len(selected),
        retries=len(retries),
        errors=len(errors),
    )
    payload: dict[str, object] = {
        "schema": AGENT_RECOVERY_SCHEMA,
        "recovery_id": _recovery_id(generated_at, scope, selected, entries, errors),
        "generated_at": generated_at,
        "scope": scope,
        "recovery_status": status,
        "policy": {
            "max_retries": limit,
            "stale_after_seconds": stale_after,
            "include_failed": include_failed,
            "include_stale": include_stale,
            "include_expired": include_expired,
            "variant_id": slugify(variant_id, fallback="") if variant_id else None,
        },
        "summary": {
            "experiments": len(roots),
            "candidate_count": len(candidates),
            "selected_count": len(selected),
            "retry_count": len(retries),
            "error_count": len(errors),
            "remaining_candidates": max(0, len(candidates) - len(selected)),
        },
        "candidates": candidates,
        "entries": entries,
        "errors": errors,
        "recommendations": _recovery_recommendations(status, len(candidates), len(selected), len(retries)),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    recovery_path = report_root / f"{payload['recovery_id']}.json"
    report_path = report_root / f"{payload['recovery_id']}.md"
    written_json = write_unique_text(
        recovery_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_recovery_report(payload))
    return AgentRecoveryResult(
        recovery_id=str(payload["recovery_id"]),
        recovered=bool(retries),
        path=written_json,
        report_path=written_report,
        retries=tuple(retries),
        payload=payload,
    )


def cycle_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    plan_id: str | None = None,
    suite_id: str | None = None,
    client_prefix: str = "cycle-worker",
    max_concurrency: int = 8,
    batch_size: int | None = None,
    lane_id: str | None = None,
    ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
    stale_after_seconds: int = 1800,
    claim_strategy: str = DEFAULT_CLAIM_STRATEGY,
    max_retries: int = 8,
    skip_recovery: bool = False,
    skip_orchestration: bool = False,
    dashboard_limit: int | None = 80,
) -> AgentCycleResult:
    if bool(plan_id) and bool(suite_id):
        raise ValueError("provide at most one of plan_id or suite_id")
    vault = ensure_vault(vault_dir)
    scope = _cycle_scope(experiment=experiment, plan_id=plan_id, suite_id=suite_id)
    generated_at = _now()
    strategy = _claim_strategy(claim_strategy)
    artifacts: dict[str, object] = {}
    recovery = None
    orchestration = None
    if not skip_recovery:
        recovery = recover_agent_harness(
            vault,
            experiment=experiment,
            max_retries=max_retries,
            stale_after_seconds=stale_after_seconds,
        )
        artifacts["recovery"] = _cycle_artifact_ref(
            vault,
            "recovery",
            recovery.recovery_id,
            recovery.path,
            recovery.report_path,
            status=str(recovery.payload["recovery_status"]),
            summary=recovery.payload["summary"],
        )
    if not skip_orchestration and (plan_id or suite_id):
        try:
            orchestration = orchestrate_agent_dispatch(
                vault,
                plan_id=plan_id,
                suite_id=suite_id,
                client_prefix=client_prefix,
                max_concurrency=max_concurrency,
                batch_size=batch_size,
                lane_id=lane_id,
                ttl_seconds=ttl_seconds,
                stale_after_seconds=stale_after_seconds,
                claim_strategy=strategy,
            )
        except FileNotFoundError as exc:
            artifacts["orchestration"] = {
                "artifact": "orchestration",
                "status": "no-dispatch",
                "message": _safe_text_label(str(exc), field="cycle orchestration", max_length=220),
            }
        else:
            artifacts["orchestration"] = _cycle_artifact_ref(
                vault,
                "orchestration",
                orchestration.orchestration_id,
                orchestration.path,
                orchestration.report_path,
                status=str(orchestration.payload["orchestration_status"]),
                summary=orchestration.payload["summary"],
            )
    watchdog = watchdog_agent_harness(
        vault,
        experiment=experiment,
        stale_after_seconds=stale_after_seconds,
    )
    artifacts["watchdog"] = _cycle_artifact_ref(
        vault,
        "watchdog",
        watchdog.watchdog_id,
        watchdog.path,
        watchdog.report_path,
        status="attention" if watchdog.needs_attention else "ok",
        summary=watchdog.payload["summary"],
    )
    status = summarize_agent_harness(vault, experiment=experiment)
    artifacts["status"] = _cycle_artifact_ref(
        vault,
        "status",
        status.status_id,
        status.path,
        status.report_path,
        summary=status.payload["summary"],
    )
    timeline = timeline_agent_harness(vault, experiment=experiment, limit=dashboard_limit)
    artifacts["timeline"] = _cycle_artifact_ref(
        vault,
        "timeline",
        timeline.timeline_id,
        timeline.path,
        timeline.report_path,
        summary=timeline.payload["summary"],
    )
    dashboard = write_agent_dashboard(vault, experiment=experiment, limit=dashboard_limit)
    artifacts["dashboard"] = _cycle_artifact_ref(
        vault,
        "dashboard",
        dashboard.dashboard_id,
        dashboard.path,
        dashboard.report_path,
        summary=dashboard.payload["summary"],
    )
    summary = _cycle_summary(
        recovery=recovery,
        orchestration=orchestration,
        watchdog=watchdog,
        status=status,
    )
    cycle_status = _cycle_status(summary)
    cycle_id = _cycle_id(generated_at, scope, summary, artifacts)
    payload: dict[str, object] = {
        "schema": AGENT_CYCLE_SCHEMA,
        "cycle_id": cycle_id,
        "generated_at": generated_at,
        "scope": scope,
        "cycle_status": cycle_status,
        "policy": {
            "client_prefix": _safe_text_label(client_prefix, field="client_prefix", max_length=100),
            "max_concurrency": _positive_int(max_concurrency, field="max_concurrency"),
            "batch_size": _optional_positive_int(batch_size, field="batch_size"),
            "lane_id": slugify(lane_id, fallback="lane") if lane_id else None,
            "ttl_seconds": _bounded_ttl(ttl_seconds),
            "stale_after_seconds": _positive_int(stale_after_seconds, field="stale_after_seconds"),
            "claim_strategy": strategy,
            "max_retries": _non_negative_int(max_retries, field="max_retries"),
            "skip_recovery": skip_recovery,
            "skip_orchestration": skip_orchestration,
            "dashboard_limit": _optional_positive_int(dashboard_limit, field="dashboard_limit"),
        },
        "summary": summary,
        "artifacts": artifacts,
        "recommendations": _cycle_recommendations(cycle_status, summary, bool(plan_id or suite_id)),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    cycle_path = report_root / f"{cycle_id}.json"
    report_path = report_root / f"{cycle_id}.md"
    written_json = write_unique_text(cycle_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_cycle_report(payload))
    return AgentCycleResult(
        cycle_id=cycle_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def loop_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    plan_id: str | None = None,
    suite_id: str | None = None,
    client_prefix: str = "loop-worker",
    max_concurrency: int = 8,
    batch_size: int | None = None,
    lane_id: str | None = None,
    ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
    stale_after_seconds: int = 1800,
    claim_strategy: str = DEFAULT_CLAIM_STRATEGY,
    max_retries: int = 8,
    max_cycles: int = 3,
    stop_after_idle_cycles: int = 1,
    skip_recovery: bool = False,
    skip_orchestration: bool = False,
    dashboard_limit: int | None = 80,
) -> AgentLoopResult:
    if bool(plan_id) and bool(suite_id):
        raise ValueError("provide at most one of plan_id or suite_id")
    cycle_limit = _bounded_loop_cycles(max_cycles)
    idle_limit = _non_negative_int(
        stop_after_idle_cycles,
        field="stop_after_idle_cycles",
    )
    client = _safe_text_label(client_prefix, field="client_prefix", max_length=88)
    vault = ensure_vault(vault_dir)
    generated_at = _now()
    strategy = _claim_strategy(claim_strategy)
    scope = _cycle_scope(experiment=experiment, plan_id=plan_id, suite_id=suite_id)
    cycles: list[dict[str, object]] = []
    idle_streak = 0
    stop_reason = "max-cycles"
    for index in range(1, cycle_limit + 1):
        cycle = cycle_agent_harness(
            vault,
            experiment=experiment,
            plan_id=plan_id,
            suite_id=suite_id,
            client_prefix=f"{client}-{index:03d}",
            max_concurrency=max_concurrency,
            batch_size=batch_size,
            lane_id=lane_id,
            ttl_seconds=ttl_seconds,
            stale_after_seconds=stale_after_seconds,
            claim_strategy=strategy,
            max_retries=max_retries,
            skip_recovery=skip_recovery,
            skip_orchestration=skip_orchestration,
            dashboard_limit=dashboard_limit,
        )
        cycles.append(_loop_cycle_ref(vault, index, cycle))
        if cycle.payload["cycle_status"] == "acted":
            idle_streak = 0
        else:
            idle_streak += 1
        if idle_limit and idle_streak >= idle_limit:
            stop_reason = "idle-threshold"
            break

    summary = _loop_summary(cycles, requested_cycles=cycle_limit, stop_reason=stop_reason)
    loop_status = _loop_status(summary)
    loop_id = _agent_loop_id(generated_at, scope, summary, cycles)
    payload: dict[str, object] = {
        "schema": AGENT_LOOP_SCHEMA,
        "loop_id": loop_id,
        "generated_at": generated_at,
        "scope": scope,
        "loop_status": loop_status,
        "policy": {
            "client_prefix": client,
            "max_concurrency": _positive_int(max_concurrency, field="max_concurrency"),
            "batch_size": _optional_positive_int(batch_size, field="batch_size"),
            "lane_id": slugify(lane_id, fallback="lane") if lane_id else None,
            "ttl_seconds": _bounded_ttl(ttl_seconds),
            "stale_after_seconds": _positive_int(stale_after_seconds, field="stale_after_seconds"),
            "claim_strategy": strategy,
            "max_retries": _non_negative_int(max_retries, field="max_retries"),
            "max_cycles": cycle_limit,
            "stop_after_idle_cycles": idle_limit,
            "skip_recovery": skip_recovery,
            "skip_orchestration": skip_orchestration,
            "dashboard_limit": _optional_positive_int(dashboard_limit, field="dashboard_limit"),
        },
        "summary": summary,
        "cycles": cycles,
        "recommendations": _loop_recommendations(loop_status, summary, bool(plan_id or suite_id)),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    loop_path = report_root / f"{loop_id}.json"
    report_path = report_root / f"{loop_id}.md"
    written_json = write_unique_text(loop_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_loop_report(payload))
    return AgentLoopResult(
        loop_id=loop_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def gate_agent_plan(
    vault_dir: Path,
    *,
    plan_id: str,
    min_completed_ratio: float = 1.0,
    max_failures: int = 0,
    metric_threshold: float | None = None,
    required_lanes: tuple[str, ...] = (),
) -> AgentGateResult:
    _safe_plan_id(plan_id)
    completion_floor = _ratio(min_completed_ratio, field="min_completed_ratio")
    failure_ceiling = _non_negative_int(max_failures, field="max_failures")
    threshold = _optional_finite(metric_threshold, field="metric_threshold")
    lane_requirements = tuple(slugify(item, fallback="lane") for item in required_lanes)

    vault = ensure_vault(vault_dir)
    plan_path, plan = _load_plan_record(vault, plan_id)
    experiment = _plan_experiment(plan)
    experiment_slug = str(experiment["slug"])
    root = safe_child(vault, "agent-runs", experiment_slug)
    outcomes = _load_outcome_records(root)
    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    now = _utc_now()
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
    metric = MetricSpec.from_value(experiment.get("primary_metric"))
    runs = _effective_plan_runs(root, plan)
    lane_summaries = _plan_lane_summaries(
        plan,
        outcomes_by_run,
        primary_metric=metric,
        plan_runs=runs,
    )
    recommended = _recommended_plan_run(lane_summaries, primary_metric=metric)
    completed = sum(1 for item in runs if item["run_id"] in outcomes_by_run)
    failed = sum(
        1
        for item in runs
        if item["run_id"] in outcomes_by_run
        and outcomes_by_run[str(item["run_id"])].get("status") == "failed"
    )
    claimed = sum(
        1
        for item in runs
        if item["run_id"] not in outcomes_by_run and item["run_id"] in active_claims
    )
    pending = len(runs) - completed - claimed
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
    expired_claims = sum(
        1 for item in claims if _claim_is_expired(item, heartbeats_by_claim=heartbeats_by_claim, now=now)
    )
    completed_ratio = completed / len(runs) if runs else 0.0
    findings = _gate_findings(
        lane_summaries=lane_summaries,
        metric=metric,
        recommended=recommended,
        completed_ratio=completed_ratio,
        min_completed_ratio=completion_floor,
        failed=failed,
        max_failures=failure_ceiling,
        metric_threshold=threshold,
        required_lanes=lane_requirements,
        pending=pending,
        claimed=claimed,
        expired_claims=expired_claims,
    )
    passed = not any(item["severity"] == "fail" for item in findings)
    generated_at = _now()
    gate_id = _gate_id(generated_at, plan_id, findings)
    payload: dict[str, object] = {
        "schema": AGENT_GATE_SCHEMA,
        "gate_id": gate_id,
        "generated_at": generated_at,
        "plan_id": plan_id,
        "experiment": experiment,
        "plan_path": _relative_vault_path(vault, plan_path),
        "gate_status": "pass" if passed else "fail",
        "policy": {
            "min_completed_ratio": completion_floor,
            "max_failures": failure_ceiling,
            "metric_threshold": threshold,
            "required_lanes": list(lane_requirements),
        },
        "summary": {
            "expected_runs": len(runs),
            "completed_runs": completed,
            "completed_ratio": round(completed_ratio, 6),
            "failed_runs": failed,
            "claimed_runs": claimed,
            "pending_runs": pending,
            "expired_claims": expired_claims,
        },
        "primary_metric": metric.as_dict(),
        "recommended_run_id": recommended["run_id"] if recommended else None,
        "recommended_variant_id": recommended["variant_id"] if recommended else None,
        "recommended_metric": recommended["metric"] if recommended else None,
        "lane_summaries": lane_summaries,
        "findings": findings,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    gate_path = safe_child(root, "gates", f"{gate_id}.json")
    report_path = safe_child(root, "gates", f"{gate_id}.md")
    gate_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(gate_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_gate_report(payload))
    return AgentGateResult(
        experiment=experiment_slug,
        plan_id=plan_id,
        gate_id=gate_id,
        passed=passed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def adjudicate_agent_plan(
    vault_dir: Path,
    *,
    plan_id: str,
    min_completed_ratio: float = 1.0,
    min_consensus_ratio: float = 0.5,
) -> AgentAdjudicationResult:
    _safe_plan_id(plan_id)
    completion_floor = _ratio(min_completed_ratio, field="min_completed_ratio")
    consensus_floor = _ratio(min_consensus_ratio, field="min_consensus_ratio")
    vault = ensure_vault(vault_dir)
    plan_path, plan = _load_plan_record(vault, plan_id)
    experiment = _plan_experiment(plan)
    experiment_slug = str(experiment["slug"])
    root = safe_child(vault, "agent-runs", experiment_slug)
    outcomes = _load_outcome_records(root)
    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    metric = MetricSpec.from_value(experiment.get("primary_metric"))
    runs = _effective_plan_runs(root, plan)
    lane_summaries = _plan_lane_summaries(
        plan,
        outcomes_by_run,
        primary_metric=metric,
        plan_runs=runs,
    )
    recommended = _recommended_plan_run(lane_summaries, primary_metric=metric)
    lane_decisions = _adjudication_lane_decisions(lane_summaries)
    completed = sum(1 for item in runs if item["run_id"] in outcomes_by_run)
    completed_ratio = completed / len(runs) if runs else 0.0
    consensus = _adjudication_consensus(lane_decisions, recommended)
    latest_merge = _latest_schema_record(root, "merges", AGENT_MERGE_SCHEMA)
    latest_gate = _latest_schema_record(root, "gates", AGENT_GATE_SCHEMA)
    findings = _adjudication_findings(
        recommended=recommended,
        completed_ratio=completed_ratio,
        min_completed_ratio=completion_floor,
        consensus=consensus,
        min_consensus_ratio=consensus_floor,
        latest_gate=latest_gate,
    )
    accepted = not any(item["severity"] == "fail" for item in findings)
    generated_at = _now()
    adjudication_id = _adjudication_id(generated_at, plan_id, findings)
    payload: dict[str, object] = {
        "schema": AGENT_ADJUDICATION_SCHEMA,
        "adjudication_id": adjudication_id,
        "generated_at": generated_at,
        "plan_id": plan_id,
        "experiment": experiment,
        "plan_path": _relative_vault_path(vault, plan_path),
        "decision_status": "accepted" if accepted else "needs-review",
        "accepted": accepted,
        "policy": {
            "min_completed_ratio": completion_floor,
            "min_consensus_ratio": consensus_floor,
        },
        "summary": {
            "expected_runs": len(runs),
            "completed_runs": completed,
            "completed_ratio": round(completed_ratio, 6),
            "lane_count": len(lane_decisions),
            "decided_lanes": consensus["decided_lanes"],
        },
        "primary_metric": metric.as_dict(),
        "recommended_run_id": recommended["run_id"] if recommended else None,
        "recommended_variant_id": recommended["variant_id"] if recommended else None,
        "recommended_metric": recommended["metric"] if recommended else None,
        "consensus": consensus,
        "lane_decisions": lane_decisions,
        "latest_merge": _adjudication_reference(latest_merge, "merge_id", "merge_status"),
        "latest_gate": _adjudication_reference(latest_gate, "gate_id", "gate_status"),
        "findings": findings,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    adjudication_path = safe_child(
        root,
        "adjudications",
        f"{adjudication_id}.json",
    )
    report_path = safe_child(root, "adjudications", f"{adjudication_id}.md")
    adjudication_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        adjudication_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_adjudication_report(payload))
    return AgentAdjudicationResult(
        experiment=experiment_slug,
        plan_id=plan_id,
        adjudication_id=adjudication_id,
        accepted=accepted,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def quorum_agent_plan(
    vault_dir: Path,
    *,
    plan_id: str,
    min_completed_ratio: float = 1.0,
    min_agreement_ratio: float = 0.5,
) -> AgentQuorumResult:
    _safe_plan_id(plan_id)
    completion_floor = _ratio(min_completed_ratio, field="min_completed_ratio")
    agreement_floor = _ratio(min_agreement_ratio, field="min_agreement_ratio")
    vault = ensure_vault(vault_dir)
    plan_path, plan = _load_plan_record(vault, plan_id)
    experiment = _plan_experiment(plan)
    experiment_slug = str(experiment["slug"])
    root = safe_child(vault, "agent-runs", experiment_slug)
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    metric = MetricSpec.from_value(experiment.get("primary_metric"))
    runs = _effective_plan_runs(root, plan)
    lane_summaries = _plan_lane_summaries(
        plan,
        outcomes_by_run,
        primary_metric=metric,
        plan_runs=runs,
    )
    recommended = _recommended_plan_run(lane_summaries, primary_metric=metric)
    lane_votes = _quorum_lane_votes(lane_summaries)
    consensus = _quorum_consensus(lane_votes, recommended)
    completed = sum(1 for item in runs if item["run_id"] in outcomes_by_run)
    completed_ratio = completed / len(runs) if runs else 0.0
    findings = _quorum_findings(
        completed_ratio=completed_ratio,
        min_completed_ratio=completion_floor,
        consensus=consensus,
        min_agreement_ratio=agreement_floor,
    )
    passed = not any(item["severity"] == "fail" for item in findings)
    quorum_status = _quorum_status(passed, completed_ratio, completion_floor, consensus)
    generated_at = _now()
    quorum_id = _quorum_id(generated_at, plan_id, consensus, findings)
    payload: dict[str, object] = {
        "schema": AGENT_QUORUM_SCHEMA,
        "quorum_id": quorum_id,
        "generated_at": generated_at,
        "plan_id": plan_id,
        "experiment": experiment,
        "plan_path": _relative_vault_path(vault, plan_path),
        "quorum_status": quorum_status,
        "passed": passed,
        "policy": {
            "min_completed_ratio": completion_floor,
            "min_agreement_ratio": agreement_floor,
            "vote_basis": "best-primary-metric-per-lane",
        },
        "summary": {
            "expected_runs": len(runs),
            "completed_runs": completed,
            "completed_ratio": round(completed_ratio, 6),
            "lane_count": len(lane_votes),
            "decided_lanes": consensus["decided_lanes"],
            "agreement_ratio": consensus["agreement_ratio"],
            "split_brain": consensus["split_brain"],
        },
        "primary_metric": metric.as_dict(),
        "recommended_run_id": recommended["run_id"] if recommended else None,
        "recommended_variant_id": recommended["variant_id"] if recommended else None,
        "recommended_metric": recommended["metric"] if recommended else None,
        "consensus": consensus,
        "lane_votes": lane_votes,
        "findings": findings,
        "recommendations": _quorum_recommendations(quorum_status, consensus),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    quorum_path = safe_child(root, "quorums", f"{quorum_id}.json")
    report_path = safe_child(root, "quorums", f"{quorum_id}.md")
    quorum_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        quorum_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_quorum_report(payload))
    return AgentQuorumResult(
        experiment=experiment_slug,
        plan_id=plan_id,
        quorum_id=quorum_id,
        passed=passed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def summarize_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
) -> AgentStatusResult:
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    generated_at = _now()
    status_id = _status_id(generated_at, experiment or "all")
    scope = slugify(experiment, fallback="all") if experiment else "all"
    experiments = [_experiment_status(vault, root) for root in roots]
    recommendations = _status_recommendations(experiments)
    budget_reports = _status_budget_reports(vault, scope)
    capacity_reports = _status_capacity_reports(vault, scope)
    slo_reports = _status_slo_reports(vault, scope)
    dashboard_reports = _status_dashboard_reports(vault, scope)
    ingest_reports = _status_ingest_reports(vault, scope)
    orchestration_reports = _status_orchestration_reports(vault, scope)
    recovery_reports = _status_recovery_reports(vault, scope)
    cycle_reports = _status_cycle_reports(vault, scope)
    loop_reports = _status_loop_reports(vault, scope)
    payload: dict[str, object] = {
        "schema": AGENT_STATUS_SCHEMA,
        "status_id": status_id,
        "generated_at": generated_at,
        "scope": scope,
        "summary": _agent_scope_summary(
            experiments,
            budget_report_count=len(budget_reports),
            capacity_report_count=len(capacity_reports),
            slo_report_count=len(slo_reports),
            dashboard_report_count=len(dashboard_reports),
            ingest_report_count=len(ingest_reports),
            orchestration_report_count=len(orchestration_reports),
            recovery_report_count=len(recovery_reports),
            cycle_report_count=len(cycle_reports),
            loop_report_count=len(loop_reports),
        ),
        "experiments": experiments,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    status_path = report_root / f"{status_id}.json"
    report_path = report_root / f"{status_id}.md"
    written_json = write_unique_text(status_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_status_report(payload))
    return AgentStatusResult(
        status_id=status_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def write_agent_dashboard(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    limit: int | None = 80,
) -> AgentDashboardResult:
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    event_limit = _optional_positive_int(limit, field="dashboard event limit")
    generated_at = _now()
    scope = slugify(experiment, fallback="all") if experiment else "all"
    dashboard_id = _dashboard_id(generated_at, scope)
    experiments = [_experiment_status(vault, root) for root in roots]
    recommendations = _status_recommendations(experiments)
    budget_reports = _status_budget_reports(vault, scope)
    capacity_reports = _status_capacity_reports(vault, scope)
    slo_reports = _status_slo_reports(vault, scope)
    dashboard_reports = _status_dashboard_reports(vault, scope)
    ingest_reports = _status_ingest_reports(vault, scope)
    orchestration_reports = _status_orchestration_reports(vault, scope)
    recovery_reports = _status_recovery_reports(vault, scope)
    cycle_reports = _status_cycle_reports(vault, scope)
    loop_reports = _status_loop_reports(vault, scope)
    events = [
        event
        for root in roots
        for event in _timeline_experiment(vault, root)
    ]
    events.extend(_timeline_report_events(vault, roots=roots, experiment=experiment))
    events.sort(key=lambda item: (str(item.get("timestamp") or ""), str(item.get("event_id") or "")))
    recent_events = events[-event_limit:] if event_limit is not None else events
    payload: dict[str, object] = {
        "schema": AGENT_DASHBOARD_SCHEMA,
        "dashboard_id": dashboard_id,
        "generated_at": generated_at,
        "scope": scope,
        "summary": _agent_scope_summary(
            experiments,
            budget_report_count=len(budget_reports),
            capacity_report_count=len(capacity_reports),
            slo_report_count=len(slo_reports),
            dashboard_report_count=len(dashboard_reports),
            ingest_report_count=len(ingest_reports),
            orchestration_report_count=len(orchestration_reports),
            recovery_report_count=len(recovery_reports),
            cycle_report_count=len(cycle_reports),
            loop_report_count=len(loop_reports),
        ),
        "experiments": experiments,
        "recommendations": recommendations,
        "events": recent_events,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    report_path = report_root / f"{dashboard_id}.json"
    dashboard_path = safe_child(vault, "dashboards", f"{dashboard_id}.html")
    written_report = write_unique_text(
        report_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_dashboard = write_unique_dashboard(dashboard_path, _render_agent_dashboard_html(payload))
    return AgentDashboardResult(
        dashboard_id=dashboard_id,
        path=written_dashboard,
        report_path=written_report,
        payload=payload,
    )


def audit_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
) -> AgentAuditResult:
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    generated_at = _now()
    audit_id = _audit_id(generated_at, experiment or "all")
    experiment_reports = [_audit_experiment(vault, root) for root in roots]
    findings = [
        finding
        for report in experiment_reports
        for finding in report["findings"]
        if isinstance(finding, dict)
    ]
    summary = {
        "experiments": len(experiment_reports),
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "warn": sum(1 for item in findings if item.get("severity") == "warn"),
        "fail": sum(1 for item in findings if item.get("severity") == "fail"),
        "findings": len(findings),
    }
    if not experiment_reports:
        findings.append(
            _audit_finding(
                "warn",
                "no-experiments",
                "all",
                "No agent experiments were found.",
            )
        )
        summary["warn"] = int(summary["warn"]) + 1
        summary["findings"] = int(summary["findings"]) + 1
    failed = int(summary["fail"]) > 0
    payload: dict[str, object] = {
        "schema": AGENT_AUDIT_SCHEMA,
        "audit_id": audit_id,
        "generated_at": generated_at,
        "scope": slugify(experiment, fallback="all") if experiment else "all",
        "summary": summary,
        "experiments": experiment_reports,
        "findings": findings,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    audit_path = report_root / f"{audit_id}.json"
    report_path = report_root / f"{audit_id}.md"
    written_json = write_unique_text(audit_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_audit_report(payload))
    return AgentAuditResult(
        audit_id=audit_id,
        failed=failed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def write_agent_manifest(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    include_reports: bool = False,
    max_artifacts: int = MAX_AGENT_MANIFEST_ARTIFACTS,
) -> AgentManifestResult:
    artifact_limit = _positive_int(max_artifacts, field="max_artifacts")
    vault = ensure_vault(vault_dir)
    scope_slug = slugify(experiment, fallback="all") if experiment else "all"
    files = _agent_manifest_files(vault, experiment=experiment, include_reports=include_reports)
    if len(files) > artifact_limit:
        raise ValueError(f"agent manifest exceeds {artifact_limit} artifact limit")
    artifacts = [_agent_manifest_artifact(vault, path) for path in files]
    artifacts.sort(key=lambda item: str(item.get("path") or ""))
    schema_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    total_bytes = 0
    for artifact in artifacts:
        schema = str(artifact.get("schema") or "unknown")
        artifact_type = str(artifact.get("artifact_type") or "unknown")
        schema_counts[schema] = schema_counts.get(schema, 0) + 1
        type_counts[artifact_type] = type_counts.get(artifact_type, 0) + 1
        total_bytes += int(artifact.get("bytes") or 0)
    scope = {
        "experiment": scope_slug,
        "include_reports": bool(include_reports),
    }
    content_sha256 = _hash_json(
        {
            "schema": AGENT_MANIFEST_SCHEMA,
            "scope": scope,
            "artifacts": artifacts,
        }
    )
    generated_at = _now()
    manifest_id = _agent_manifest_id(generated_at, scope_slug, content_sha256)
    payload: dict[str, object] = {
        "schema": AGENT_MANIFEST_SCHEMA,
        "manifest_id": manifest_id,
        "generated_at": generated_at,
        "scope": scope,
        "content_sha256": content_sha256,
        "summary": {
            "artifact_count": len(artifacts),
            "total_bytes": total_bytes,
            "schema_counts": schema_counts,
            "artifact_type_counts": type_counts,
        },
        "artifacts": artifacts,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    manifest_path = report_root / f"{manifest_id}.json"
    report_path = report_root / f"{manifest_id}.md"
    written_json = write_unique_text(
        manifest_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_manifest_report(payload))
    return AgentManifestResult(
        manifest_id=manifest_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def verify_agent_manifest(
    vault_dir: Path,
    *,
    manifest_id: str | None = None,
    fail_on_extra: bool = False,
) -> AgentManifestVerificationResult:
    vault = ensure_vault(vault_dir)
    manifest_path, manifest = _load_agent_manifest(vault, manifest_id=manifest_id)
    safe_manifest_id = str(manifest.get("manifest_id") or manifest_path.stem)
    scope = manifest.get("scope") if isinstance(manifest.get("scope"), dict) else {}
    experiment = str(scope.get("experiment") or "all")
    include_reports = bool(scope.get("include_reports"))
    artifacts = manifest.get("artifacts") if isinstance(manifest.get("artifacts"), list) else []
    expected_by_path = {
        str(item.get("path")): item
        for item in artifacts
        if isinstance(item, dict) and isinstance(item.get("path"), str)
    }
    findings: list[dict[str, object]] = []
    checked = 0
    missing = 0
    changed = 0
    for path_value, artifact in sorted(expected_by_path.items()):
        checked += 1
        try:
            target = _agent_manifest_target(vault, path_value)
        except ValueError as exc:
            changed += 1
            findings.append(
                _manifest_finding(
                    "fail",
                    "artifact-path",
                    path_value,
                    str(exc),
                )
            )
            continue
        if target.is_symlink():
            changed += 1
            findings.append(
                _manifest_finding(
                    "fail",
                    "artifact-symlink",
                    path_value,
                    "Manifest artifact path is a symlink.",
                )
            )
            continue
        if not target.exists():
            missing += 1
            findings.append(
                _manifest_finding(
                    "fail",
                    "artifact-missing",
                    path_value,
                    "Manifest artifact is missing.",
                )
            )
            continue
        if not target.is_file():
            changed += 1
            findings.append(
                _manifest_finding(
                    "fail",
                    "artifact-not-file",
                    path_value,
                    "Manifest artifact path is not a regular file.",
                )
            )
            continue
        actual_size = target.stat().st_size
        actual_hash = _sha256_file(target)
        if int(artifact.get("bytes") or -1) != actual_size:
            changed += 1
            findings.append(
                _manifest_finding(
                    "fail",
                    "artifact-size",
                    path_value,
                    "Manifest artifact byte count changed.",
                )
            )
        if str(artifact.get("sha256") or "") != actual_hash:
            changed += 1
            findings.append(
                _manifest_finding(
                    "fail",
                    "artifact-sha256",
                    path_value,
                    "Manifest artifact SHA-256 changed.",
                )
            )
    current_experiment = None if experiment == "all" else experiment
    current_paths = {
        _relative_vault_path(vault, path)
        for path in _agent_manifest_files(
            vault,
            experiment=current_experiment,
            include_reports=include_reports,
        )
    }
    extra_paths = sorted(path for path in current_paths if path not in expected_by_path)
    extra_severity = "fail" if fail_on_extra else "warn"
    for path in extra_paths:
        findings.append(
            _manifest_finding(
                extra_severity,
                "artifact-extra",
                path,
                "Artifact was created after the manifest snapshot.",
            )
        )
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    verified = fail_count == 0
    if not findings:
        findings.append(
            _manifest_finding(
                "pass",
                "manifest-verified",
                _relative_vault_path(vault, manifest_path),
                "All manifest artifacts match the recorded hashes.",
            )
        )
    generated_at = _now()
    verification_id = _agent_manifest_verification_id(generated_at, safe_manifest_id, findings)
    payload: dict[str, object] = {
        "schema": AGENT_MANIFEST_VERIFICATION_SCHEMA,
        "verification_id": verification_id,
        "manifest_id": safe_manifest_id,
        "generated_at": generated_at,
        "manifest_path": _relative_vault_path(vault, manifest_path),
        "verification_status": "verified" if verified else "failed",
        "verified": verified,
        "policy": {
            "fail_on_extra": bool(fail_on_extra),
        },
        "scope": scope,
        "summary": {
            "checked_artifacts": checked,
            "missing_artifacts": missing,
            "changed_artifacts": changed,
            "extra_artifacts": len(extra_paths),
            "fail": fail_count,
            "warn": warn_count,
            "pass": sum(1 for item in findings if item.get("severity") == "pass"),
            "findings": len(findings),
        },
        "findings": findings,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    verification_path = report_root / f"{verification_id}.json"
    report_path = report_root / f"{verification_id}.md"
    written_json = write_unique_text(
        verification_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_manifest_verification_report(payload))
    return AgentManifestVerificationResult(
        verification_id=verification_id,
        manifest_id=safe_manifest_id,
        verified=verified,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def preflight_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    plan_id: str | None = None,
    suite_id: str | None = None,
    min_pending_runs: int = 1,
    max_active_claims: int | None = None,
    stale_after_seconds: int = 1800,
    require_cross_model: bool = False,
    require_lane_coverage: bool = False,
    require_variant_coverage: bool = False,
    max_pending_skew: int | None = None,
    block_failed_outcomes: bool = False,
) -> AgentPreflightResult:
    if bool(plan_id) and bool(suite_id):
        raise ValueError("provide at most one of plan_id or suite_id")
    min_pending = _non_negative_int(min_pending_runs, field="min_pending_runs")
    max_active = (
        _non_negative_int(max_active_claims, field="max_active_claims")
        if max_active_claims is not None
        else None
    )
    stale_after = _positive_int(stale_after_seconds, field="stale_after_seconds")
    skew_limit = (
        _non_negative_int(max_pending_skew, field="max_pending_skew")
        if max_pending_skew is not None
        else None
    )
    vault = ensure_vault(vault_dir)
    generated_at = _now()
    now = _parse_datetime(generated_at) or _utc_now()
    scope, scoped_plans = _preflight_scope(
        vault,
        experiment=experiment,
        plan_id=plan_id,
        suite_id=suite_id,
    )
    policy = {
        "min_pending_runs": min_pending,
        "max_active_claims": max_active,
        "stale_after_seconds": stale_after,
        "require_cross_model": bool(require_cross_model),
        "require_lane_coverage": bool(require_lane_coverage),
        "require_variant_coverage": bool(require_variant_coverage),
        "max_pending_skew": skew_limit,
        "block_failed_outcomes": bool(block_failed_outcomes),
    }
    experiment_reports = [
        _preflight_experiment(
            vault,
            root,
            plans,
            now=now,
            policy=policy,
        )
        for root, plans in scoped_plans
    ]
    findings = [
        finding
        for report in experiment_reports
        for finding in report["findings"]
        if isinstance(finding, dict)
    ]
    if not experiment_reports:
        findings.append(
            _preflight_finding(
                "fail",
                "no-experiments",
                "all",
                "No agent experiments were found for this preflight scope.",
            )
        )
    summary = _preflight_summary(experiment_reports, findings)
    ready = int(summary["fail"]) == 0
    preflight_status = "ready" if ready and int(summary["warn"]) == 0 else "ready-with-warnings" if ready else "blocked"
    preflight_id = _preflight_id(generated_at, scope, policy, summary)
    coverage = _preflight_scope_coverage(experiment_reports)
    payload: dict[str, object] = {
        "schema": AGENT_PREFLIGHT_SCHEMA,
        "preflight_id": preflight_id,
        "generated_at": generated_at,
        "scope": scope,
        "preflight_status": preflight_status,
        "ready": ready,
        "policy": policy,
        "summary": summary,
        "coverage": coverage,
        "experiments": experiment_reports,
        "findings": findings,
        "recommendations": _preflight_recommendations(findings, summary),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    preflight_path = report_root / f"{preflight_id}.json"
    report_path = report_root / f"{preflight_id}.md"
    written_json = write_unique_text(preflight_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_preflight_report(payload))
    return AgentPreflightResult(
        preflight_id=preflight_id,
        ready=ready,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def timeline_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    limit: int | None = None,
) -> AgentTimelineResult:
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    event_limit = _optional_positive_int(limit, field="timeline limit")
    generated_at = _now()
    timeline_id = _timeline_id(generated_at, experiment or "all")
    all_events = [
        event
        for root in roots
        for event in _timeline_experiment(vault, root)
    ]
    all_events.extend(_timeline_report_events(vault, roots=roots, experiment=experiment))
    all_events.sort(key=lambda item: (str(item.get("timestamp") or ""), str(item.get("event_id") or "")))
    events = all_events[-event_limit:] if event_limit is not None else all_events
    event_types: dict[str, int] = {}
    for event in events:
        event_type = str(event.get("event_type") or "unknown")
        event_types[event_type] = event_types.get(event_type, 0) + 1
    payload: dict[str, object] = {
        "schema": AGENT_TIMELINE_SCHEMA,
        "timeline_id": timeline_id,
        "generated_at": generated_at,
        "scope": slugify(experiment, fallback="all") if experiment else "all",
        "summary": {
            "experiments": len(roots),
            "events": len(events),
            "total_events": len(all_events),
            "limit": event_limit,
            "event_types": event_types,
        },
        "events": events,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    timeline_path = report_root / f"{timeline_id}.json"
    report_path = report_root / f"{timeline_id}.md"
    written_json = write_unique_text(timeline_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_timeline_report(payload))
    return AgentTimelineResult(
        timeline_id=timeline_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def watchdog_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    stale_after_seconds: int = 1800,
) -> AgentWatchdogResult:
    stale_after = _positive_int(stale_after_seconds, field="stale_after_seconds")
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    generated_at = _now()
    now = _parse_datetime(generated_at) or _utc_now()
    watchdog_id = _watchdog_id(generated_at, experiment or "all")
    experiment_reports = [
        _watchdog_experiment(vault, root, now=now, stale_after_seconds=stale_after)
        for root in roots
    ]
    findings = [
        finding
        for report in experiment_reports
        for finding in report["findings"]
        if isinstance(finding, dict)
    ]
    if not experiment_reports:
        findings.append(
            _watchdog_finding(
                "warn",
                "no-experiments",
                "all",
                "No agent experiments were found.",
            )
        )
    needs_attention = any(item.get("severity") in {"warn", "fail"} for item in findings)
    payload: dict[str, object] = {
        "schema": AGENT_WATCHDOG_SCHEMA,
        "watchdog_id": watchdog_id,
        "generated_at": generated_at,
        "scope": slugify(experiment, fallback="all") if experiment else "all",
        "policy": {"stale_after_seconds": stale_after},
        "summary": {
            "experiments": len(experiment_reports),
            "plans": sum(int(item["counts"]["plans"]) for item in experiment_reports),
            "pending_runs": sum(int(item["counts"]["pending_runs"]) for item in experiment_reports),
            "active_claims": sum(int(item["counts"]["active_claims"]) for item in experiment_reports),
            "stale_claims": sum(int(item["counts"]["stale_claims"]) for item in experiment_reports),
            "expired_claims": sum(int(item["counts"]["expired_claims"]) for item in experiment_reports),
            "failed_outcomes": sum(int(item["counts"]["failed_outcomes"]) for item in experiment_reports),
            "findings": len(findings),
            "needs_attention": needs_attention,
        },
        "experiments": experiment_reports,
        "findings": findings,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    watchdog_path = report_root / f"{watchdog_id}.json"
    report_path = report_root / f"{watchdog_id}.md"
    written_json = write_unique_text(
        watchdog_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_watchdog_report(payload))
    return AgentWatchdogResult(
        watchdog_id=watchdog_id,
        needs_attention=needs_attention,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def plan_agent_capacity(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    plan_id: str | None = None,
    suite_id: str | None = None,
    max_concurrency: int = 8,
    batch_size: int | None = None,
    target_utilization: float = 0.85,
    min_batch_size: int = 1,
    stale_after_seconds: int = 1800,
    latency_window: int = 20,
) -> AgentCapacityResult:
    concurrency_limit = _positive_int(max_concurrency, field="max_concurrency")
    requested_batch = _optional_positive_int(batch_size, field="batch_size")
    min_batch = _positive_int(min_batch_size, field="min_batch_size")
    if min_batch > concurrency_limit:
        raise ValueError("min_batch_size must be less than or equal to max_concurrency")
    utilization = _ratio(target_utilization, field="target_utilization")
    if utilization <= 0:
        raise ValueError("target_utilization must be greater than 0")
    stale_after = _positive_int(stale_after_seconds, field="stale_after_seconds")
    window = _positive_int(latency_window, field="latency_window")
    vault = ensure_vault(vault_dir)
    scope, scoped = _preflight_scope(vault, experiment=experiment, plan_id=plan_id, suite_id=suite_id)
    generated_at = _now()
    now = _parse_datetime(generated_at) or _utc_now()
    preflight_policy = {
        "min_pending_runs": 0,
        "max_active_claims": None,
        "stale_after_seconds": stale_after,
        "require_cross_model": False,
        "require_lane_coverage": False,
        "require_variant_coverage": False,
        "max_pending_skew": None,
        "block_failed_outcomes": False,
    }
    policy = {
        "max_concurrency": concurrency_limit,
        "batch_size": requested_batch,
        "target_utilization": utilization,
        "min_batch_size": min_batch,
        "stale_after_seconds": stale_after,
        "latency_window": window,
    }
    experiment_reports = [
        _capacity_experiment(
            vault,
            root,
            _preflight_experiment(vault, root, plans, now=now, policy=preflight_policy),
            max_concurrency=concurrency_limit,
            batch_size=requested_batch,
            target_utilization=utilization,
            min_batch_size=min_batch,
            latency_window=window,
        )
        for root, plans in scoped
    ]
    summary = _capacity_scope_summary(experiment_reports)
    capacity_status = _capacity_scope_status(summary)
    recommendations = _capacity_scope_recommendations(capacity_status, summary, experiment_reports)
    capacity_id = _capacity_id(generated_at, scope, policy, summary)
    payload: dict[str, object] = {
        "schema": AGENT_CAPACITY_SCHEMA,
        "capacity_id": capacity_id,
        "generated_at": generated_at,
        "scope": scope,
        "capacity_status": capacity_status,
        "policy": policy,
        "summary": summary,
        "experiments": experiment_reports,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    capacity_path = report_root / f"{capacity_id}.json"
    report_path = report_root / f"{capacity_id}.md"
    written_json = write_unique_text(
        capacity_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_capacity_report(payload))
    return AgentCapacityResult(
        capacity_id=capacity_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def evaluate_agent_slo(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    plan_id: str | None = None,
    suite_id: str | None = None,
    min_completion_rate: float = 0.0,
    max_failure_rate: float = 0.1,
    max_stale_claims: int = 0,
    max_expired_claims: int = 0,
    max_active_claims: int | None = None,
    max_quarantined_pending_runs: int | None = None,
    max_mean_latency_ms: float | None = None,
    require_no_active_holds: bool = True,
    require_no_active_quarantines: bool = False,
    stale_after_seconds: int = 1800,
) -> AgentSloResult:
    completion_floor = _ratio(min_completion_rate, field="min_completion_rate")
    failure_ceiling = _ratio(max_failure_rate, field="max_failure_rate")
    stale_ceiling = _non_negative_int(max_stale_claims, field="max_stale_claims")
    expired_ceiling = _non_negative_int(max_expired_claims, field="max_expired_claims")
    active_ceiling = _optional_non_negative_int(max_active_claims, field="max_active_claims")
    quarantined_ceiling = _optional_non_negative_int(
        max_quarantined_pending_runs,
        field="max_quarantined_pending_runs",
    )
    latency_ceiling = _optional_non_negative_number(max_mean_latency_ms, field="max_mean_latency_ms")
    stale_after = _positive_int(stale_after_seconds, field="stale_after_seconds")
    vault = ensure_vault(vault_dir)
    scope, scoped = _preflight_scope(vault, experiment=experiment, plan_id=plan_id, suite_id=suite_id)
    generated_at = _now()
    now = _parse_datetime(generated_at) or _utc_now()
    preflight_policy = {
        "min_pending_runs": 0,
        "max_active_claims": None,
        "stale_after_seconds": stale_after,
        "require_cross_model": False,
        "require_lane_coverage": False,
        "require_variant_coverage": False,
        "max_pending_skew": None,
        "block_failed_outcomes": False,
    }
    policy = {
        "min_completion_rate": completion_floor,
        "max_failure_rate": failure_ceiling,
        "max_stale_claims": stale_ceiling,
        "max_expired_claims": expired_ceiling,
        "max_active_claims": active_ceiling,
        "max_quarantined_pending_runs": quarantined_ceiling,
        "max_mean_latency_ms": latency_ceiling,
        "require_no_active_holds": bool(require_no_active_holds),
        "require_no_active_quarantines": bool(require_no_active_quarantines),
        "stale_after_seconds": stale_after,
    }
    experiment_reports = [
        _slo_experiment(
            vault,
            root,
            plans,
            _preflight_experiment(vault, root, plans, now=now, policy=preflight_policy),
            policy=policy,
        )
        for root, plans in scoped
    ]
    findings = [
        finding
        for report in experiment_reports
        for finding in report.get("findings", [])
        if isinstance(finding, dict)
    ]
    if not experiment_reports:
        findings.append(
            _slo_finding(
                "fail",
                "no-experiments",
                "all",
                "No agent experiments were found for this SLO scope.",
            )
        )
    summary = _slo_scope_summary(experiment_reports, findings)
    slo_status = _slo_status(summary)
    recommendations = _slo_recommendations(slo_status, summary, findings)
    slo_id = _slo_id(generated_at, scope, policy, summary)
    payload: dict[str, object] = {
        "schema": AGENT_SLO_SCHEMA,
        "slo_id": slo_id,
        "generated_at": generated_at,
        "scope": scope,
        "slo_status": slo_status,
        "passed": slo_status in {"pass", "pass-with-warnings"},
        "policy": policy,
        "summary": summary,
        "experiments": experiment_reports,
        "findings": findings,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    slo_path = report_root / f"{slo_id}.json"
    report_path = report_root / f"{slo_id}.md"
    written_json = write_unique_text(
        slo_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_slo_report(payload))
    return AgentSloResult(
        slo_id=slo_id,
        passed=bool(payload["passed"]),
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def evaluate_agent_mix(
    vault_dir: Path,
    *,
    experiment: str,
    min_provider_count: int = 2,
    min_variant_count: int = 2,
    max_provider_weight_share: float = 0.8,
    max_scheduled_provider_share: float = 0.85,
    max_completed_provider_share: float = 0.9,
    require_local_provider: bool = False,
) -> AgentMixResult:
    provider_floor = _positive_int(min_provider_count, field="min_provider_count")
    variant_floor = _positive_int(min_variant_count, field="min_variant_count")
    weight_share_ceiling = _ratio(max_provider_weight_share, field="max_provider_weight_share")
    scheduled_share_ceiling = _ratio(max_scheduled_provider_share, field="max_scheduled_provider_share")
    completed_share_ceiling = _ratio(max_completed_provider_share, field="max_completed_provider_share")
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    outcomes = _load_outcome_records(root)
    provider_mix = _provider_mix_summary(spec, runs, outcomes)
    lane_mix = _lane_provider_mix(runs, outcomes)
    policy = {
        "min_provider_count": provider_floor,
        "min_variant_count": variant_floor,
        "max_provider_weight_share": weight_share_ceiling,
        "max_scheduled_provider_share": scheduled_share_ceiling,
        "max_completed_provider_share": completed_share_ceiling,
        "require_local_provider": bool(require_local_provider),
    }
    findings = _mix_findings(
        experiment_slug,
        provider_mix,
        policy=policy,
    )
    passed = not any(item.get("severity") == "fail" for item in findings)
    mix_status = "pass" if passed and not any(item.get("severity") == "warn" for item in findings) else "warn" if passed else "fail"
    summary = _mix_summary(provider_mix, lane_mix, findings)
    recommendations = _mix_recommendations(
        provider_mix,
        lane_mix,
        findings,
        policy=policy,
    )
    generated_at = _now()
    mix_id = _mix_id(generated_at, experiment_slug, policy, summary)
    payload: dict[str, object] = {
        "schema": AGENT_MIX_SCHEMA,
        "mix_id": mix_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "mix_status": mix_status,
        "passed": passed,
        "policy": policy,
        "summary": summary,
        "providers": provider_mix,
        "lanes": lane_mix,
        "findings": findings,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    mix_dir = safe_child(root, "mix")
    mix_dir.mkdir(parents=True, exist_ok=True)
    mix_path = mix_dir / f"{mix_id}.json"
    report_path = mix_dir / f"{mix_id}.md"
    written_json = write_unique_text(mix_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_mix_report(payload))
    return AgentMixResult(
        mix_id=mix_id,
        passed=passed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def write_agent_snapshot(
    vault_dir: Path,
    *,
    experiment: str,
    baseline_snapshot_id: str | None = None,
) -> AgentSnapshotResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    baseline_record: dict[str, object] | None = None
    if baseline_snapshot_id:
        baseline_record = _load_agent_snapshot(root, baseline_snapshot_id)
    else:
        baseline_record = _latest_agent_snapshot(root)
    state = _experiment_snapshot_state(vault, root)
    section_hashes = _snapshot_section_hashes(state)
    content_sha256 = _hash_json(
        {
            "schema": AGENT_SNAPSHOT_SCHEMA,
            "experiment": experiment_slug,
            "section_hashes": section_hashes,
        }
    )
    baseline_state = (
        baseline_record.get("state")
        if isinstance(baseline_record, Mapping) and isinstance(baseline_record.get("state"), Mapping)
        else None
    )
    baseline_hashes = (
        baseline_record.get("section_hashes")
        if isinstance(baseline_record, Mapping) and isinstance(baseline_record.get("section_hashes"), Mapping)
        else _snapshot_section_hashes(baseline_state) if isinstance(baseline_state, Mapping) else None
    )
    changes = _snapshot_changes(section_hashes, baseline_hashes) if baseline_hashes is not None else []
    changed = bool(changes)
    generated_at = _now()
    snapshot_id = _snapshot_id(generated_at, experiment_slug, content_sha256)
    summary = _snapshot_summary(state, changes, baseline_record)
    payload: dict[str, object] = {
        "schema": AGENT_SNAPSHOT_SCHEMA,
        "snapshot_id": snapshot_id,
        "generated_at": generated_at,
        "experiment": {
            "slug": experiment_slug,
            "path": _relative_vault_path(vault, root),
        },
        "snapshot_status": "baseline" if baseline_record is None else "changed" if changed else "unchanged",
        "changed": changed,
        "baseline_snapshot_id": (
            baseline_record.get("snapshot_id")
            if isinstance(baseline_record, Mapping)
            else None
        ),
        "baseline_content_sha256": (
            baseline_record.get("content_sha256")
            if isinstance(baseline_record, Mapping)
            else None
        ),
        "content_sha256": content_sha256,
        "section_hashes": section_hashes,
        "summary": summary,
        "changes": changes,
        "state": state,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": [
                "subject_key",
                "prompt_text",
                "raw_transcript",
                "raw_output",
                "error_message",
                "lane_objective",
                "guardrail_text",
            ],
        },
    }
    snapshot_dir = safe_child(root, "snapshots")
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = snapshot_dir / f"{snapshot_id}.json"
    report_path = snapshot_dir / f"{snapshot_id}.md"
    written_json = write_unique_text(
        snapshot_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_snapshot_report(payload))
    return AgentSnapshotResult(
        snapshot_id=snapshot_id,
        changed=changed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def budget_agent_harness(
    vault_dir: Path,
    *,
    experiment: str | None = None,
    max_cost_usd: float | None = None,
    max_total_tokens: int | None = None,
    max_mean_latency_ms: float | None = None,
    max_run_cost_usd: float | None = None,
    max_run_tokens: int | None = None,
    max_run_latency_ms: float | None = None,
) -> AgentBudgetResult:
    policy = _budget_policy(
        max_cost_usd=max_cost_usd,
        max_total_tokens=max_total_tokens,
        max_mean_latency_ms=max_mean_latency_ms,
        max_run_cost_usd=max_run_cost_usd,
        max_run_tokens=max_run_tokens,
        max_run_latency_ms=max_run_latency_ms,
    )
    vault = ensure_vault(vault_dir)
    roots = _experiment_roots(vault, experiment=experiment)
    generated_at = _now()
    budget_id = _budget_id(generated_at, experiment or "all", policy)
    experiment_reports = [
        _budget_experiment(root, policy=policy)
        for root in roots
    ]
    summary = _budget_scope_summary(experiment_reports)
    findings = _budget_scope_findings(
        scope=slugify(experiment, fallback="all") if experiment else "all",
        summary=summary,
        policy=policy,
    )
    for report in experiment_reports:
        report_findings = report.get("findings")
        if isinstance(report_findings, list):
            findings.extend(item for item in report_findings if isinstance(item, dict))
    if not experiment_reports:
        findings.append(
            _budget_finding(
                "warn",
                "no-experiments",
                "all",
                "No agent experiments were found.",
            )
        )
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    over_budget = fail_count > 0
    summary["findings"] = len(findings)
    summary["fail"] = fail_count
    summary["warn"] = warn_count
    summary["over_budget"] = over_budget
    payload: dict[str, object] = {
        "schema": AGENT_BUDGET_SCHEMA,
        "budget_id": budget_id,
        "generated_at": generated_at,
        "scope": slugify(experiment, fallback="all") if experiment else "all",
        "budget_status": "over-budget" if over_budget else "within-budget",
        "over_budget": over_budget,
        "policy": policy,
        "summary": summary,
        "experiments": experiment_reports,
        "findings": findings,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    budget_path = report_root / f"{budget_id}.json"
    report_path = report_root / f"{budget_id}.md"
    written_json = write_unique_text(
        budget_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_budget_report(payload))
    return AgentBudgetResult(
        budget_id=budget_id,
        over_budget=over_budget,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def detect_agent_drift(
    vault_dir: Path,
    *,
    experiment: str,
    metric_name: str | None = None,
    baseline_window: int = 5,
    recent_window: int = 5,
    min_samples: int = 2,
    max_metric_drop: float = 0.05,
    max_cost_increase_ratio: float | None = None,
    max_latency_increase_ratio: float | None = None,
) -> AgentDriftResult:
    baseline_count = _positive_int(baseline_window, field="baseline_window")
    recent_count = _positive_int(recent_window, field="recent_window")
    sample_floor = _positive_int(min_samples, field="min_samples")
    metric_drop = _non_negative_number(max_metric_drop, field="max_metric_drop")
    cost_ratio = (
        _non_negative_number(max_cost_increase_ratio, field="max_cost_increase_ratio")
        if max_cost_increase_ratio is not None
        else None
    )
    latency_ratio = (
        _non_negative_number(max_latency_increase_ratio, field="max_latency_increase_ratio")
        if max_latency_increase_ratio is not None
        else None
    )
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    metric = _safe_label(metric_name or spec.primary_metric.name)
    outcomes = _load_outcome_records(root)
    windows = _drift_windows(
        spec,
        outcomes,
        runs_by_id={
            str(run.get("run_id")): run
            for run in runs
            if isinstance(run.get("run_id"), str)
        },
        metric_name=metric,
        baseline_window=baseline_count,
        recent_window=recent_count,
        min_samples=sample_floor,
        max_metric_drop=metric_drop,
        max_cost_increase_ratio=cost_ratio,
        max_latency_increase_ratio=latency_ratio,
    )
    findings = _drift_findings(windows)
    if not findings:
        findings.append(
            _drift_finding(
                "pass",
                "drift-stable",
                "all",
                "No metric, cost, or latency drift exceeded the configured thresholds.",
            )
        )
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    drift_detected = fail_count > 0
    drift_status = (
        "drift-detected"
        if drift_detected
        else "stable-with-warnings"
        if warn_count
        else "stable"
    )
    summary = {
        "outcome_count": len(outcomes),
        "window_count": len(windows),
        "fail": fail_count,
        "warn": warn_count,
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "findings": len(findings),
        "drift_detected": drift_detected,
    }
    policy = {
        "metric_name": metric,
        "baseline_window": baseline_count,
        "recent_window": recent_count,
        "min_samples": sample_floor,
        "max_metric_drop": metric_drop,
        "max_cost_increase_ratio": cost_ratio,
        "max_latency_increase_ratio": latency_ratio,
    }
    generated_at = _now()
    drift_id = _drift_id(generated_at, experiment_slug, policy, summary)
    payload: dict[str, object] = {
        "schema": AGENT_DRIFT_SCHEMA,
        "drift_id": drift_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "drift_status": drift_status,
        "drift_detected": drift_detected,
        "primary_metric": spec.primary_metric.as_dict(),
        "policy": policy,
        "summary": summary,
        "windows": windows,
        "findings": findings,
        "recommendations": _drift_recommendations(findings, drift_status),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    drift_path = safe_child(root, "drift", f"{drift_id}.json")
    report_path = safe_child(root, "drift", f"{drift_id}.md")
    drift_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(drift_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_drift_report(payload))
    return AgentDriftResult(
        experiment=experiment_slug,
        drift_id=drift_id,
        drift_detected=drift_detected,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def assess_agent_readiness(
    vault_dir: Path,
    *,
    experiment: str,
    min_outcomes: int = 1,
    max_failed_outcomes: int = 0,
    require_comparison: bool = False,
    require_budget: bool = False,
    require_route: bool = False,
    require_memory: bool = False,
    require_quorum: bool = False,
    require_promotion: bool = False,
    require_balance: bool = False,
    require_drift: bool = False,
) -> AgentReadinessResult:
    min_count = _non_negative_int(min_outcomes, field="min_outcomes")
    failed_ceiling = _non_negative_int(max_failed_outcomes, field="max_failed_outcomes")
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")

    runs = _load_run_records(root)
    outcomes = _load_outcome_records(root)
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    comparisons = _load_schema_records(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    allocations = _load_schema_records(root, "allocations", AGENT_ALLOCATION_SCHEMA)
    routes = _load_schema_records(root, "routes", AGENT_ROUTE_SCHEMA)
    memories = _load_schema_records(root, "memories", AGENT_MEMORY_SCHEMA)
    quorums = _load_schema_records(root, "quorums", AGENT_QUORUM_SCHEMA)
    gates = _load_schema_records(root, "gates", AGENT_GATE_SCHEMA)
    promotions = _load_schema_records(root, "promotions", AGENT_PROMOTION_SCHEMA)
    suite_reports = _load_schema_records(root, "suite-reports", AGENT_SUITE_REPORT_SCHEMA)
    balances = _load_schema_records(root, "balances", AGENT_BALANCE_SCHEMA)
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    spec = _spec_from_run(runs[-1]) if runs else None
    variant_summaries = _variant_summaries(spec, outcomes) if spec else []
    plan_summary = _readiness_plan_summary(root, plans, claims, heartbeats, outcomes)
    policy = {
        "min_outcomes": min_count,
        "max_failed_outcomes": failed_ceiling,
        "require_comparison": bool(require_comparison),
        "require_budget": bool(require_budget),
        "require_route": bool(require_route),
        "require_memory": bool(require_memory),
        "require_quorum": bool(require_quorum),
        "require_promotion": bool(require_promotion),
        "require_balance": bool(require_balance),
        "require_drift": bool(require_drift),
    }
    latest_comparison = comparisons[-1] if comparisons else None
    latest_budget = budget_reports[-1] if budget_reports else None
    latest_route = routes[-1] if routes else None
    latest_memory = memories[-1] if memories else None
    latest_quorum = quorums[-1] if quorums else None
    latest_gate = gates[-1] if gates else None
    latest_promotion = promotions[-1] if promotions else None
    latest_suite_report = suite_reports[-1] if suite_reports else None
    latest_allocation = allocations[-1] if allocations else None
    latest_drift = (
        max(drift_reports, key=lambda item: str(item.get("generated_at") or ""))
        if drift_reports
        else None
    )
    latest_balance = (
        max(balances, key=lambda item: str(item.get("generated_at") or ""))
        if balances
        else None
    )
    evidence = {
        "latest_comparison": _promotion_comparison_summary(latest_comparison),
        "latest_budget": _promotion_budget_summary(latest_budget),
        "latest_route": _readiness_route_summary(latest_route),
        "latest_memory": _readiness_memory_summary(latest_memory),
        "latest_quorum": _readiness_quorum_summary(latest_quorum),
        "latest_gate": _promotion_gate_summary(latest_gate),
        "latest_promotion": _readiness_promotion_summary(latest_promotion),
        "latest_suite_report": _promotion_suite_report_summary(latest_suite_report),
        "latest_allocation": _readiness_allocation_summary(latest_allocation),
        "latest_drift": _agent_drift_summary(latest_drift),
        "latest_balance": _agent_balance_summary(latest_balance),
    }
    summary = _readiness_summary(
        spec,
        outcomes=outcomes,
        runs=runs,
        plans=plans,
        variant_summaries=variant_summaries,
        plan_summary=plan_summary,
        evidence=evidence,
    )
    findings = _readiness_findings(
        experiment_slug,
        summary=summary,
        policy=policy,
        evidence=evidence,
    )
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    pass_count = sum(1 for item in findings if item.get("severity") == "pass")
    ready = fail_count == 0
    readiness_status = _readiness_status(ready=ready, warn_count=warn_count)
    summary["findings"] = len(findings)
    summary["fail"] = fail_count
    summary["warn"] = warn_count
    summary["pass"] = pass_count
    summary["ready"] = ready
    generated_at = _now()
    readiness_id = _readiness_id(generated_at, experiment_slug, policy, findings)
    payload: dict[str, object] = {
        "schema": AGENT_READINESS_SCHEMA,
        "readiness_id": readiness_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict() if spec else {"name": experiment_slug, "slug": experiment_slug},
        "readiness_status": readiness_status,
        "ready": ready,
        "policy": policy,
        "summary": summary,
        "variant_summaries": variant_summaries,
        "plan_summary": plan_summary,
        "evidence": evidence,
        "findings": findings,
        "recommendations": _readiness_recommendations(findings, readiness_status),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    readiness_path = safe_child(root, "readiness", f"{readiness_id}.json")
    report_path = safe_child(root, "readiness", f"{readiness_id}.md")
    readiness_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        readiness_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_readiness_report(payload))
    return AgentReadinessResult(
        experiment=experiment_slug,
        readiness_id=readiness_id,
        ready=ready,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def plan_agent_rollout(
    vault_dir: Path,
    *,
    experiment: str,
    candidate_variant_id: str | None = None,
    champion_variant_id: str | None = None,
    stages: tuple[float, ...] = DEFAULT_ROLLOUT_STAGES,
    min_observation_runs: int = 3,
    max_stage_failed_outcomes: int = 0,
    require_readiness: bool = False,
    require_promotion: bool = False,
    require_budget: bool = False,
    require_drift: bool = False,
) -> AgentRolloutResult:
    stage_ratios = _rollout_stage_ratios(stages)
    observation_floor = _positive_int(min_observation_runs, field="min_observation_runs")
    failure_ceiling = _non_negative_int(
        max_stage_failed_outcomes,
        field="max_stage_failed_outcomes",
    )
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    _raise_for_active_holds(root, scopes=("rollout",))

    spec = _spec_from_run(runs[-1])
    known_variants = {variant.id for variant in spec.variants}
    champion = (
        _safe_label(champion_variant_id)
        if champion_variant_id
        else _current_champion_variant_id(spec)
    )
    if champion not in known_variants:
        raise ValueError(f"champion variant is not in experiment config: {champion}")

    promotions = _load_schema_records(root, "promotions", AGENT_PROMOTION_SCHEMA)
    readiness_reports = _load_schema_records(root, "readiness", AGENT_READINESS_SCHEMA)
    comparisons = _load_schema_records(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    allocations = _load_schema_records(root, "allocations", AGENT_ALLOCATION_SCHEMA)
    routes = _load_schema_records(root, "routes", AGENT_ROUTE_SCHEMA)
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    latest_promotion = promotions[-1] if promotions else None
    latest_readiness = readiness_reports[-1] if readiness_reports else None
    latest_comparison = comparisons[-1] if comparisons else None
    latest_allocation = allocations[-1] if allocations else None
    latest_route = routes[-1] if routes else None
    latest_budget = budget_reports[-1] if budget_reports else None
    latest_drift = (
        max(drift_reports, key=lambda item: str(item.get("generated_at") or ""))
        if drift_reports
        else None
    )
    candidate = _rollout_candidate_variant(
        candidate_variant_id,
        latest_promotion=latest_promotion,
        latest_comparison=latest_comparison,
        latest_allocation=latest_allocation,
    )
    if candidate and candidate not in known_variants:
        raise ValueError(f"candidate variant is not in experiment config: {candidate}")
    evidence = {
        "latest_readiness": _rollout_readiness_summary(latest_readiness),
        "latest_promotion": _readiness_promotion_summary(latest_promotion),
        "latest_budget": _promotion_budget_summary(latest_budget),
        "latest_drift": _agent_drift_summary(latest_drift),
        "latest_comparison": _promotion_comparison_summary(latest_comparison),
        "latest_allocation": _readiness_allocation_summary(latest_allocation),
        "latest_route": _readiness_route_summary(latest_route),
    }
    policy = {
        "stages": stage_ratios,
        "min_observation_runs": observation_floor,
        "max_stage_failed_outcomes": failure_ceiling,
        "require_readiness": bool(require_readiness),
        "require_promotion": bool(require_promotion),
        "require_budget": bool(require_budget),
        "require_drift": bool(require_drift),
    }
    findings = _rollout_findings(
        experiment_slug,
        champion_variant_id=champion,
        candidate_variant_id=candidate,
        policy=policy,
        evidence=evidence,
    )
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    ready = fail_count == 0
    rollout_status = _rollout_status(ready=ready, warn_count=warn_count)
    stage_entries = _rollout_stage_entries(
        stage_ratios,
        champion_variant_id=champion,
        candidate_variant_id=candidate,
        min_observation_runs=observation_floor,
        max_stage_failed_outcomes=failure_ceiling,
    )
    summary = {
        "stage_count": len(stage_entries),
        "final_candidate_share": stage_entries[-1]["candidate_share"] if stage_entries else None,
        "run_count": len(runs),
        "outcome_count": len(_load_outcome_records(root)),
        "findings": len(findings),
        "fail": fail_count,
        "warn": warn_count,
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "ready": ready,
    }
    generated_at = _now()
    rollout_id = _rollout_id(generated_at, experiment_slug, champion, candidate, policy, findings)
    payload: dict[str, object] = {
        "schema": AGENT_ROLLOUT_SCHEMA,
        "rollout_id": rollout_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "rollout_status": rollout_status,
        "ready": ready,
        "champion_variant_id": champion,
        "candidate_variant_id": candidate,
        "policy": policy,
        "summary": summary,
        "evidence": evidence,
        "stages": stage_entries,
        "rollback_policy": _rollout_rollback_policy(failure_ceiling),
        "findings": findings,
        "recommendations": _rollout_recommendations(findings, rollout_status),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    rollout_path = safe_child(root, "rollouts", f"{rollout_id}.json")
    report_path = safe_child(root, "rollouts", f"{rollout_id}.md")
    rollout_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        rollout_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_rollout_report(payload))
    return AgentRolloutResult(
        experiment=experiment_slug,
        rollout_id=rollout_id,
        ready=ready,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def check_agent_rollout_stage(
    vault_dir: Path,
    *,
    rollout_id: str,
    stage_index: int = 1,
    min_stage_outcomes: int | None = None,
    max_stage_failed_outcomes: int | None = None,
    max_share_deviation: float = 0.5,
    min_metric_delta: float | None = None,
    require_budget: bool = False,
    require_readiness: bool = False,
    require_drift: bool = False,
) -> AgentRolloutCheckResult:
    _safe_run_id(rollout_id)
    stage_number = _positive_int(stage_index, field="stage_index")
    stage_min = (
        _positive_int(min_stage_outcomes, field="min_stage_outcomes")
        if min_stage_outcomes is not None
        else None
    )
    failed_ceiling = (
        _non_negative_int(max_stage_failed_outcomes, field="max_stage_failed_outcomes")
        if max_stage_failed_outcomes is not None
        else None
    )
    share_ceiling = _ratio(max_share_deviation, field="max_share_deviation")
    delta_floor = (
        _optional_finite(min_metric_delta, field="min_metric_delta")
        if min_metric_delta is not None
        else None
    )
    vault = ensure_vault(vault_dir)
    rollout_path, rollout = _load_rollout_record(vault, rollout_id)
    experiment = rollout.get("experiment") if isinstance(rollout.get("experiment"), dict) else {}
    experiment_slug = slugify(str(experiment.get("slug") or experiment.get("name") or "agent-experiment"), fallback="agent-experiment")
    root = rollout_path.parent.parent
    if root.name != experiment_slug:
        experiment_slug = root.name
    _raise_for_active_holds(root, scopes=("rollout",))
    stages = rollout.get("stages") if isinstance(rollout.get("stages"), list) else []
    stage = _rollout_stage_by_index(stages, stage_number)
    policy = rollout.get("policy") if isinstance(rollout.get("policy"), dict) else {}
    stage_min = stage_min if stage_min is not None else int(stage.get("min_observation_runs") or 1)
    failed_ceiling = (
        failed_ceiling
        if failed_ceiling is not None
        else int(stage.get("max_failed_outcomes") or policy.get("max_stage_failed_outcomes") or 0)
    )
    previous_check = _latest_rollout_stage_check(root, rollout_id, before_stage_index=stage_number)
    window_start = _rollout_check_window_start(rollout, previous_check=previous_check)
    outcomes = _rollout_stage_outcomes(
        _load_outcome_records(root),
        generated_after=window_start,
        candidate_variant_id=str(rollout.get("candidate_variant_id") or ""),
        champion_variant_id=str(rollout.get("champion_variant_id") or ""),
    )
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    readiness_reports = _load_schema_records(root, "readiness", AGENT_READINESS_SCHEMA)
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    latest_budget = budget_reports[-1] if budget_reports else None
    latest_readiness = readiness_reports[-1] if readiness_reports else None
    latest_drift = (
        max(drift_reports, key=lambda item: str(item.get("generated_at") or ""))
        if drift_reports
        else None
    )
    stage_summary = _rollout_stage_check_summary(
        rollout,
        stage,
        outcomes=outcomes,
        primary_metric=MetricSpec.from_value(experiment.get("primary_metric")),
    )
    check_policy = {
        "stage_index": stage_number,
        "min_stage_outcomes": stage_min,
        "max_stage_failed_outcomes": failed_ceiling,
        "max_share_deviation": share_ceiling,
        "min_metric_delta": delta_floor,
        "require_budget": bool(require_budget),
        "require_readiness": bool(require_readiness),
        "require_drift": bool(require_drift),
    }
    evidence = {
        "rollout": _rollout_check_rollout_summary(rollout),
        "previous_check": _rollout_check_summary(previous_check),
        "latest_budget": _promotion_budget_summary(latest_budget),
        "latest_readiness": _rollout_readiness_summary(latest_readiness),
        "latest_drift": _agent_drift_summary(latest_drift),
    }
    findings = _rollout_check_findings(
        experiment_slug,
        rollout=rollout,
        stage=stage,
        summary=stage_summary,
        policy=check_policy,
        evidence=evidence,
    )
    decision = _rollout_check_decision(findings)
    check_status = decision
    fail_count = sum(1 for item in findings if item.get("severity") == "fail")
    warn_count = sum(1 for item in findings if item.get("severity") == "warn")
    pass_count = sum(1 for item in findings if item.get("severity") == "pass")
    stage_summary["findings"] = len(findings)
    stage_summary["fail"] = fail_count
    stage_summary["warn"] = warn_count
    stage_summary["pass"] = pass_count
    generated_at = _now()
    check_id = _rollout_check_id(generated_at, rollout_id, stage_number, decision, findings)
    payload: dict[str, object] = {
        "schema": AGENT_ROLLOUT_CHECK_SCHEMA,
        "check_id": check_id,
        "rollout_id": rollout_id,
        "generated_at": generated_at,
        "experiment": experiment,
        "check_status": check_status,
        "decision": decision,
        "stage": stage,
        "policy": check_policy,
        "summary": stage_summary,
        "evidence": evidence,
        "window": {
            "started_at": window_start.isoformat(),
            "ended_at": generated_at,
            "basis": "metadata-only-outcomes",
        },
        "findings": findings,
        "recommendations": _rollout_check_recommendations(decision, findings),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    check_path = safe_child(root, "rollout-checks", f"{check_id}.json")
    report_path = safe_child(root, "rollout-checks", f"{check_id}.md")
    check_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        check_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_rollout_check_report(payload))
    return AgentRolloutCheckResult(
        experiment=experiment_slug,
        rollout_id=rollout_id,
        check_id=check_id,
        decision=decision,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def evolve_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    min_trials_per_variant: int | None = None,
    min_samples_per_variant: int | None = None,
    max_lessons: int = 12,
    allocation_strategy: str = "ucb1",
    route_strategy: str = "ucb1",
    exploration_floor: float = 0.05,
    max_share: float = 0.85,
    cost_penalty: float = 0.0,
    champion_variant_id: str | None = None,
    min_delta: float = 0.0,
    max_cost_usd: float | None = None,
    max_total_tokens: int | None = None,
    max_mean_latency_ms: float | None = None,
    require_budget: bool = False,
    require_route: bool = False,
    require_drift: bool = False,
    plan_rollout: bool = False,
    rollout_stages: tuple[float, ...] = DEFAULT_ROLLOUT_STAGES,
) -> AgentEvolveResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    _raise_for_active_holds(root, scopes=("evolve",))

    spec = _spec_from_run(runs[-1])
    min_trials = (
        _positive_int(min_trials_per_variant, field="min_trials_per_variant")
        if min_trials_per_variant is not None
        else spec.min_trials_per_variant
    )
    min_samples = (
        _positive_int(min_samples_per_variant, field="min_samples_per_variant")
        if min_samples_per_variant is not None
        else min_trials
    )
    lesson_limit = _positive_int(max_lessons, field="max_lessons")
    delta_floor = _non_negative_number(min_delta, field="min_delta")
    budget_requested = (
        require_budget
        or max_cost_usd is not None
        or max_total_tokens is not None
        or max_mean_latency_ms is not None
    )
    stage_ratios = _rollout_stage_ratios(rollout_stages) if plan_rollout else []
    steps: list[dict[str, object]] = []

    comparison_result = None
    improvement_result = None
    memory_result = None
    allocation_result = None
    route_result = None
    budget_result = None
    drift_result = None
    promotion_result = None
    readiness_result = None
    rollout_result = None

    def record_step(name: str, result: object, *, artifact_type: str, artifact_id: str) -> None:
        steps.append(
            _evolve_step_record(
                vault,
                name,
                "written",
                artifact_type=artifact_type,
                artifact_id=artifact_id,
                artifact_status=_evolve_artifact_status(getattr(result, "payload", None)),
                path=getattr(result, "path", None),
                report_path=getattr(result, "report_path", None),
            )
        )

    def record_error(name: str, exc: Exception) -> None:
        steps.append(_evolve_error_step(name, exc))

    try:
        comparison_result = compare_agent_experiment(
            vault,
            experiment=experiment_slug,
            min_samples_per_variant=min_samples,
        )
        record_step(
            "compare",
            comparison_result,
            artifact_type="comparison",
            artifact_id=comparison_result.comparison_id,
        )
    except Exception as exc:
        record_error("compare", exc)
    try:
        improvement_result = improve_agent_experiment(
            vault,
            experiment=experiment_slug,
            min_trials_per_variant=min_trials,
        )
        record_step(
            "improve",
            improvement_result,
            artifact_type="improvement",
            artifact_id=improvement_result.loop_id,
        )
    except Exception as exc:
        record_error("improve", exc)
    try:
        memory_result = remember_agent_experiment(
            vault,
            experiment=experiment_slug,
            min_trials_per_variant=min_trials,
            max_lessons=lesson_limit,
        )
        record_step(
            "memory",
            memory_result,
            artifact_type="memory",
            artifact_id=memory_result.memory_id,
        )
    except Exception as exc:
        record_error("memory", exc)
    try:
        allocation_result = allocate_agent_traffic(
            vault,
            experiment=experiment_slug,
            strategy=allocation_strategy,
            exploration_floor=exploration_floor,
            max_share=max_share,
            min_trials_per_variant=min_trials,
            cost_penalty=cost_penalty,
        )
        record_step(
            "allocate",
            allocation_result,
            artifact_type="allocation",
            artifact_id=allocation_result.allocation_id,
        )
    except Exception as exc:
        record_error("allocate", exc)
    try:
        route_result = route_agent_lanes(
            vault,
            experiment=experiment_slug,
            strategy=route_strategy,
            exploration_floor=exploration_floor,
            max_share=max_share,
            min_trials_per_lane_variant=min_trials,
            cost_penalty=cost_penalty,
        )
        record_step(
            "route",
            route_result,
            artifact_type="route",
            artifact_id=route_result.route_id,
        )
    except Exception as exc:
        record_error("route", exc)
    if budget_requested:
        try:
            budget_result = budget_agent_harness(
                vault,
                experiment=experiment_slug,
                max_cost_usd=max_cost_usd,
                max_total_tokens=max_total_tokens,
                max_mean_latency_ms=max_mean_latency_ms,
            )
            record_step(
                "budget",
                budget_result,
                artifact_type="budget",
                artifact_id=budget_result.budget_id,
            )
        except Exception as exc:
            record_error("budget", exc)
    if require_drift:
        try:
            drift_result = detect_agent_drift(
                vault,
                experiment=experiment_slug,
            )
            record_step(
                "drift",
                drift_result,
                artifact_type="drift",
                artifact_id=drift_result.drift_id,
            )
        except Exception as exc:
            record_error("drift", exc)
    try:
        promotion_result = promote_agent_experiment(
            vault,
            experiment=experiment_slug,
            champion_variant_id=champion_variant_id,
            min_trials_per_variant=min_trials,
            min_delta=delta_floor,
            require_budget=require_budget,
            require_drift=require_drift,
        )
        record_step(
            "promote",
            promotion_result,
            artifact_type="promotion",
            artifact_id=promotion_result.promotion_id,
        )
    except Exception as exc:
        record_error("promote", exc)
    try:
        readiness_result = assess_agent_readiness(
            vault,
            experiment=experiment_slug,
            min_outcomes=min_samples,
            require_comparison=True,
            require_budget=require_budget,
            require_route=require_route and route_result is not None,
            require_memory=memory_result is not None,
            require_promotion=promotion_result is not None,
            require_drift=require_drift,
        )
        record_step(
            "readiness",
            readiness_result,
            artifact_type="readiness",
            artifact_id=readiness_result.readiness_id,
        )
    except Exception as exc:
        record_error("readiness", exc)
    if plan_rollout:
        try:
            rollout_result = plan_agent_rollout(
                vault,
                experiment=experiment_slug,
                champion_variant_id=champion_variant_id,
                stages=tuple(stage_ratios),
                min_observation_runs=min_samples,
                require_readiness=readiness_result is not None,
                require_promotion=promotion_result is not None,
                require_budget=require_budget,
                require_drift=require_drift,
            )
            record_step(
                "rollout",
                rollout_result,
                artifact_type="rollout",
                artifact_id=rollout_result.rollout_id,
            )
        except Exception as exc:
            record_error("rollout", exc)

    generated_at = _now()
    summary = _evolve_summary(steps)
    failed = int(summary["failed_steps"]) > 0
    evolve_status = (
        "blocked"
        if failed
        else "needs-review"
        if int(summary["attention_steps"]) > 0
        else "complete"
    )
    evolve_id = _evolve_id(generated_at, experiment_slug, steps)
    payload: dict[str, object] = {
        "schema": AGENT_EVOLVE_SCHEMA,
        "evolve_id": evolve_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "evolve_status": evolve_status,
        "summary": summary,
        "policy": {
            "min_trials_per_variant": min_trials,
            "min_samples_per_variant": min_samples,
            "max_lessons": lesson_limit,
            "allocation_strategy": allocation_strategy,
            "route_strategy": route_strategy,
            "exploration_floor": exploration_floor,
            "max_share": max_share,
            "cost_penalty": cost_penalty,
            "min_delta": delta_floor,
            "require_budget": require_budget,
            "require_route": require_route,
            "require_drift": require_drift,
            "plan_rollout": plan_rollout,
            "rollout_stages": stage_ratios,
        },
        "steps": steps,
        "recommendations": _evolve_recommendations(steps, evolve_status),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    evolve_path = safe_child(root, "evolutions", f"{evolve_id}.json")
    report_path = safe_child(root, "evolutions", f"{evolve_id}.md")
    evolve_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        evolve_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_evolve_report(payload))
    return AgentEvolveResult(
        experiment=experiment_slug,
        evolve_id=evolve_id,
        failed=failed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def compare_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    baseline_variant_id: str | None = None,
    min_samples_per_variant: int | None = None,
) -> AgentComparisonResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    baseline = _safe_variant_id(
        baseline_variant_id,
        spec=spec,
        fallback=_current_champion_variant_id(spec),
    )
    min_samples = (
        _positive_int(min_samples_per_variant, field="min samples per variant")
        if min_samples_per_variant is not None
        else spec.min_trials_per_variant
    )
    outcomes = _load_outcome_records(root)
    values_by_variant = _metric_values_by_variant(spec, outcomes)
    summaries = _comparison_variant_summaries(spec, outcomes, values_by_variant)
    winner = _comparison_winner(
        spec,
        summaries,
        min_samples=min_samples,
    )
    pairwise = _pairwise_comparisons(
        spec,
        summaries,
        baseline_variant_id=baseline,
        min_samples=min_samples,
    )
    frontier = _efficiency_frontier(
        summaries,
        metric=spec.primary_metric,
        metric_key="primary_metric_mean",
    )
    summary = _comparison_summary(
        spec,
        summaries,
        pairwise,
        min_samples=min_samples,
    )
    recommendations = _comparison_recommendations(
        summaries,
        pairwise,
        baseline_variant_id=baseline,
        winner_variant_id=winner,
        metric=spec.primary_metric,
        min_samples=min_samples,
    )
    recommendations.extend(_efficiency_recommendations(frontier, metric=spec.primary_metric))
    generated_at = _now()
    comparison_id = _comparison_id(generated_at, experiment_slug, baseline, summaries)
    payload: dict[str, object] = {
        "schema": AGENT_COMPARISON_SCHEMA,
        "comparison_id": comparison_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "outcome_count": len(outcomes),
        "primary_metric": spec.primary_metric.as_dict(),
        "baseline_variant_id": baseline,
        "winner_variant_id": winner,
        "policy": {
            "min_samples_per_variant": min_samples,
            "confidence_interval": "normal-approx-95",
        },
        "summary": summary,
        "variant_summaries": summaries,
        "efficiency_frontier": frontier,
        "pairwise": pairwise,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    comparison_path = safe_child(root, "comparisons", f"{comparison_id}.json")
    report_path = safe_child(root, "comparisons", f"{comparison_id}.md")
    comparison_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        comparison_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(
        report_path, _render_comparison_report(payload, duplicate_run_warning=_duplicate_run_warning(outcomes))
    )
    return AgentComparisonResult(
        experiment=experiment_slug,
        comparison_id=comparison_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def balance_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    suite_id: str | None = None,
    plan_id: str | None = None,
    dimensions: tuple[str, ...] = ("variant", "lane"),
    min_count_per_cell: int = 1,
    max_skew: int = 1,
) -> AgentBalanceResult:
    if bool(suite_id) and bool(plan_id):
        raise ValueError("provide at most one of suite_id or plan_id")
    dims = _balance_dimensions(dimensions)
    min_count = _positive_int(min_count_per_cell, field="min_count_per_cell")
    skew_limit = _non_negative_int(max_skew, field="max_skew")
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    scoped_runs = _balance_scope_runs(
        runs,
        suite_id=suite_id,
        plan_id=plan_id,
    )
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    cells = _balance_cells(scoped_runs, outcomes_by_run=outcomes_by_run, dimensions=dims)
    summary = _balance_summary(cells)
    findings = _balance_findings(
        summary,
        min_count_per_cell=min_count,
        max_skew=skew_limit,
    )
    balance_status = _balance_status(summary, min_count_per_cell=min_count, max_skew=skew_limit)
    balanced = balance_status == "balanced"
    generated_at = _now()
    scope = _balance_scope(
        experiment_slug,
        suite_id=suite_id,
        plan_id=plan_id,
    )
    balance_id = _balance_id(generated_at, experiment_slug, scope, summary, dims)
    payload: dict[str, object] = {
        "schema": AGENT_BALANCE_SCHEMA,
        "balance_id": balance_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "scope": scope,
        "balance_status": balance_status,
        "balanced": balanced,
        "policy": {
            "dimensions": list(dims),
            "min_count_per_cell": min_count,
            "max_skew": skew_limit,
        },
        "summary": summary,
        "cells": cells,
        "findings": findings,
        "recommendations": _balance_recommendations(balance_status, summary, dims),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    balance_path = safe_child(root, "balances", f"{balance_id}.json")
    report_path = safe_child(root, "balances", f"{balance_id}.md")
    balance_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        balance_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_balance_report(payload))
    return AgentBalanceResult(
        experiment=experiment_slug,
        balance_id=balance_id,
        balanced=balanced,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def decide_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    baseline_variant_id: str | None = None,
    candidate_variant_id: str | None = None,
    min_samples_per_variant: int | None = None,
    min_delta: float = 0.0,
    confidence_threshold: float = 0.8,
    max_cost_usd: float | None = None,
    max_total_tokens: int | None = None,
    candidate_metric_floor: float | None = None,
) -> AgentDecisionResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    baseline = _safe_variant_id(
        baseline_variant_id,
        spec=spec,
        fallback=_current_champion_variant_id(spec),
    )
    min_samples = (
        _positive_int(min_samples_per_variant, field="min samples per variant")
        if min_samples_per_variant is not None
        else spec.min_trials_per_variant
    )
    delta_floor = _non_negative_number(min_delta, field="min_delta")
    confidence_floor = _probability_open_unit(confidence_threshold, field="confidence_threshold")
    cost_limit = _optional_non_negative_number(max_cost_usd, field="max_cost_usd")
    token_limit = _optional_non_negative_int(max_total_tokens, field="max_total_tokens")
    metric_floor = _optional_finite(candidate_metric_floor, field="candidate_metric_floor")
    outcomes = _load_outcome_records(root)
    values_by_variant = _metric_values_by_variant(spec, outcomes)
    summaries = _comparison_variant_summaries(spec, outcomes, values_by_variant)
    candidate = (
        _safe_variant_id(candidate_variant_id, spec=spec, fallback=baseline)
        if candidate_variant_id
        else _decision_candidate_variant_id(
            spec,
            summaries,
            baseline_variant_id=baseline,
        )
    )
    if candidate == baseline and candidate_variant_id:
        raise ValueError("candidate_variant_id must differ from baseline_variant_id")
    if candidate == baseline and len(spec.variants) > 1:
        candidate = _decision_candidate_variant_id(
            spec,
            summaries,
            baseline_variant_id=baseline,
        )
    by_variant = {
        str(item["variant_id"]): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    baseline_summary = by_variant.get(baseline)
    candidate_summary = by_variant.get(candidate) if candidate else None
    comparison = (
        _decision_comparison(
            spec,
            baseline_variant_id=baseline,
            candidate_variant_id=candidate,
            baseline=baseline_summary,
            candidate=candidate_summary,
            min_samples=min_samples,
            min_delta=delta_floor,
            confidence_threshold=confidence_floor,
        )
        if candidate
        else _empty_decision_comparison(
            baseline_variant_id=baseline,
            min_samples=min_samples,
            min_delta=delta_floor,
            confidence_threshold=confidence_floor,
        )
    )
    compared_outcomes = _decision_outcomes(
        outcomes,
        baseline_variant_id=baseline,
        candidate_variant_id=candidate,
    )
    guardrails = _decision_guardrails(
        spec,
        compared_outcomes,
        candidate_summary=candidate_summary,
        max_cost_usd=cost_limit,
        max_total_tokens=token_limit,
        candidate_metric_floor=metric_floor,
    )
    decision, decision_status = _decision_result(
        comparison,
        guardrails,
    )
    summary = _decision_summary(
        comparison,
        guardrails,
        outcome_count=len(outcomes),
        compared_outcome_count=len(compared_outcomes),
    )
    recommendations = _decision_recommendations(
        decision=decision,
        decision_status=decision_status,
        comparison=comparison,
        guardrails=guardrails,
        baseline_variant_id=baseline,
        candidate_variant_id=candidate,
        metric=spec.primary_metric,
    )
    generated_at = _now()
    decision_id = _decision_id(
        generated_at,
        experiment_slug,
        baseline,
        candidate,
        summary,
    )
    payload: dict[str, object] = {
        "schema": AGENT_DECISION_SCHEMA,
        "decision_id": decision_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "decision": decision,
        "decision_status": decision_status,
        "primary_metric": spec.primary_metric.as_dict(),
        "baseline_variant_id": baseline,
        "candidate_variant_id": candidate,
        "policy": {
            "min_samples_per_variant": min_samples,
            "min_delta": delta_floor,
            "confidence_threshold": confidence_floor,
            "max_cost_usd": cost_limit,
            "max_total_tokens": token_limit,
            "candidate_metric_floor": metric_floor,
            "test": "sequential-one-sided-normal-approximation",
        },
        "summary": summary,
        "variant_evidence": {
            "baseline": _decision_variant_evidence(baseline_summary),
            "candidate": _decision_variant_evidence(candidate_summary),
        },
        "comparison": comparison,
        "guardrails": guardrails,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    decision_path = safe_child(root, "decisions", f"{decision_id}.json")
    report_path = safe_child(root, "decisions", f"{decision_id}.md")
    decision_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        decision_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(
        report_path, _render_decision_report(payload, duplicate_run_warning=_duplicate_run_warning(compared_outcomes))
    )
    return AgentDecisionResult(
        experiment=experiment_slug,
        decision_id=decision_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def plan_agent_power(
    vault_dir: Path,
    *,
    experiment: str,
    baseline_variant_id: str | None = None,
    min_detectable_effect: float = 0.05,
    alpha: float = 0.05,
    power: float = 0.8,
    fallback_stddev: float | None = None,
    max_cost_usd: float | None = None,
    max_total_tokens: int | None = None,
) -> AgentPowerResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    baseline = _safe_variant_id(
        baseline_variant_id,
        spec=spec,
        fallback=_current_champion_variant_id(spec),
    )
    mde = _positive_number(min_detectable_effect, field="min_detectable_effect")
    alpha_value = _probability_open_unit(alpha, field="alpha")
    power_value = _probability_open_unit(power, field="power")
    fallback_sigma = (
        _positive_number(fallback_stddev, field="fallback_stddev")
        if fallback_stddev is not None
        else None
    )
    cost_limit = _optional_non_negative_number(max_cost_usd, field="max_cost_usd")
    token_limit = _optional_non_negative_int(max_total_tokens, field="max_total_tokens")
    outcomes = _load_outcome_records(root)
    values_by_variant = _metric_values_by_variant(spec, outcomes)
    summaries = _comparison_variant_summaries(spec, outcomes, values_by_variant)
    usage_means = _power_usage_means(spec, outcomes)
    variants = _power_variant_plans(
        spec,
        summaries,
        values_by_variant,
        usage_means=usage_means,
        baseline_variant_id=baseline,
        min_detectable_effect=mde,
        alpha=alpha_value,
        power=power_value,
        fallback_stddev=fallback_sigma,
        max_cost_usd=cost_limit,
        max_total_tokens=token_limit,
    )
    summary = _power_summary(variants)
    power_status = _power_status(variants)
    generated_at = _now()
    power_id = _power_id(generated_at, experiment_slug, baseline, mde, summary)
    payload: dict[str, object] = {
        "schema": AGENT_POWER_SCHEMA,
        "power_id": power_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "power_status": power_status,
        "baseline_variant_id": baseline,
        "primary_metric": spec.primary_metric.as_dict(),
        "policy": {
            "min_detectable_effect": mde,
            "alpha": alpha_value,
            "power": power_value,
            "fallback_stddev": fallback_sigma,
            "max_cost_usd": cost_limit,
            "max_total_tokens": token_limit,
            "test": "two-sample-normal-approximation",
            "tail": "two-sided",
        },
        "summary": summary,
        "variant_plans": variants,
        "recommendations": _power_recommendations(variants, power_status),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    power_path = safe_child(root, "power", f"{power_id}.json")
    report_path = safe_child(root, "power", f"{power_id}.md")
    power_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        power_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_power_report(payload))
    return AgentPowerResult(
        experiment=experiment_slug,
        power_id=power_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def schedule_agent_batch(
    vault_dir: Path,
    *,
    experiment: str,
    subject_key: str,
    lanes: tuple[str, ...] | None = None,
    max_runs: int = 24,
    power_id: str | None = None,
    include_budget_limited: bool = False,
    paired: bool = True,
) -> AgentScheduleResult:
    if not subject_key.strip():
        raise ValueError("subject_key is required")
    run_limit = _positive_int(max_runs, field="max_runs")
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    power_path, power = _load_power_record(vault, experiment_slug=experiment_slug, power_id=power_id)
    lane_specs = _schedule_lanes(root, lanes=lanes)
    generated_at = _now()
    subject_hash = _hash_text(f"subject\0{subject_key}")
    prompt = _content_fingerprint(None, source_name=None)
    assignments, candidate_notes, requested_runs, limited_quotas, truncated = _schedule_assignments(
        power,
        lanes=lane_specs,
        max_runs=run_limit,
        include_budget_limited=include_budget_limited,
        paired=paired,
    )
    scheduled_runs = len(assignments)
    schedule_id = _schedule_id(
        generated_at,
        experiment_slug,
        str(power.get("power_id") or ""),
        limited_quotas,
    )
    plan_id: str | None = None
    plan_path: Path | None = None
    plan_report_path: Path | None = None
    run_results: list[AgentRunResult] = []
    run_records: list[dict[str, object]] = []
    if scheduled_runs:
        plan_id = _plan_id(
            generated_at=generated_at,
            experiment_slug=spec.slug,
            subject_hash=subject_hash,
            prompt_sha256=prompt.get("sha256"),
        )
        run_results, run_records = _write_scheduled_runs(
            vault,
            spec,
            plan_id=plan_id,
            schedule_id=schedule_id,
            power_id=str(power.get("power_id") or ""),
            subject_key=subject_key,
            lanes=lane_specs,
            assignments=assignments,
        )
        plan_payload = _scheduled_plan_payload(
            spec,
            generated_at=generated_at,
            plan_id=plan_id,
            schedule_id=schedule_id,
            power_id=str(power.get("power_id") or ""),
            subject_hash=subject_hash,
            prompt=prompt,
            lanes=lane_specs,
            run_records=run_records,
            paired=paired,
        )
        plan_path = safe_child(root, "plans", f"{plan_id}.json")
        plan_report_path = safe_child(root, "plans", f"{plan_id}.md")
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path = write_unique_text(
            plan_path,
            json.dumps(plan_payload, indent=2, sort_keys=True) + "\n",
        )
        plan_report_path = write_unique_text(plan_report_path, _render_plan_report(plan_payload))
    schedule_status = (
        "scheduled-partial"
        if truncated and scheduled_runs
        else "scheduled"
        if scheduled_runs
        else "no-runs"
    )
    summary = {
        "candidate_count": len(candidate_notes),
        "requested_runs": requested_runs,
        "scheduled_runs": scheduled_runs,
        "max_runs": run_limit,
        "truncated": truncated,
        "paired": paired,
        "block_count": len(_schedule_blocks_from_records(run_records)),
        "lane_count": len(lane_specs),
        "variant_count": len([count for count in limited_quotas.values() if count > 0]),
    }
    payload: dict[str, object] = {
        "schema": AGENT_SCHEDULE_SCHEMA,
        "schedule_id": schedule_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "schedule_status": schedule_status,
        "power_id": power.get("power_id"),
        "power_path": _relative_vault_path(vault, power_path),
        "plan_id": plan_id,
        "plan_path": _relative_vault_path(vault, plan_path) if plan_path else None,
        "plan_report_path": (
            _relative_vault_path(vault, plan_report_path) if plan_report_path else None
        ),
        "summary": summary,
        "policy": {
            "max_runs": run_limit,
            "include_budget_limited": bool(include_budget_limited),
            "strategy": "power-schedule",
            "paired": paired,
        },
        "quotas": [
            {"variant_id": variant_id, "scheduled_runs": count}
            for variant_id, count in sorted(limited_quotas.items())
            if count > 0
        ],
        "candidate_plans": candidate_notes,
        "blocks": _schedule_blocks_from_records(run_records),
        "runs": [
            {
                "run_id": run.run_id,
                "variant_id": run.variant_id,
                "path": _relative_vault_path(vault, run.path),
            }
            for run in run_results
        ],
        "recommendations": _schedule_recommendations(schedule_status, summary),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    schedule_path = safe_child(root, "schedules", f"{schedule_id}.json")
    report_path = safe_child(root, "schedules", f"{schedule_id}.md")
    schedule_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        schedule_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_schedule_report(payload))
    return AgentScheduleResult(
        experiment=experiment_slug,
        schedule_id=schedule_id,
        plan_id=plan_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def report_agent_schedule(
    vault_dir: Path,
    *,
    schedule_id: str,
    min_completed_blocks_ratio: float = 1.0,
) -> AgentScheduleReportResult:
    safe_schedule_id = _safe_run_id(schedule_id)
    completion_floor = _ratio(min_completed_blocks_ratio, field="min_completed_blocks_ratio")
    vault = ensure_vault(vault_dir)
    schedule_path, schedule = _load_schedule_record(vault, safe_schedule_id)
    experiment = schedule.get("experiment") if isinstance(schedule.get("experiment"), dict) else {}
    spec = ExperimentSpec.from_mapping(experiment)
    root = schedule_path.parent.parent
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    metric = spec.primary_metric
    block_summaries = _schedule_report_blocks(
        schedule,
        outcomes_by_run=outcomes_by_run,
        metric=metric,
    )
    baseline = _schedule_report_baseline(block_summaries, spec=spec)
    pairwise = _schedule_report_pairwise(
        spec,
        block_summaries,
        baseline_variant_id=baseline,
    )
    lane_summaries = _schedule_report_lane_summaries(pairwise)
    winner = _schedule_report_winner(pairwise)
    summary = _schedule_report_summary(
        block_summaries,
        pairwise,
        min_completed_blocks_ratio=completion_floor,
    )
    report_status = _schedule_report_status(summary)
    recommendations = _schedule_report_recommendations(
        summary,
        pairwise,
        baseline_variant_id=baseline,
        winner_variant_id=winner,
    )
    generated_at = _now()
    report_id = _schedule_report_id(generated_at, safe_schedule_id, summary, pairwise)
    payload: dict[str, object] = {
        "schema": AGENT_SCHEDULE_REPORT_SCHEMA,
        "report_id": report_id,
        "schedule_id": safe_schedule_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "schedule_path": _relative_vault_path(vault, schedule_path),
        "plan_id": schedule.get("plan_id"),
        "power_id": schedule.get("power_id"),
        "report_status": report_status,
        "primary_metric": metric.as_dict(),
        "baseline_variant_id": baseline,
        "winner_variant_id": winner,
        "policy": {
            "min_completed_blocks_ratio": completion_floor,
            "comparison": "paired-by-schedule-block",
            "confidence_interval": "normal-approx-95",
        },
        "summary": summary,
        "blocks": block_summaries,
        "pairwise": pairwise,
        "lane_summaries": lane_summaries,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_path = safe_child(root, "schedule-reports", f"{report_id}.json")
    markdown_path = safe_child(root, "schedule-reports", f"{report_id}.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        report_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(markdown_path, _render_schedule_report_report(payload))
    return AgentScheduleReportResult(
        experiment=spec.slug,
        schedule_id=safe_schedule_id,
        report_id=report_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def write_agent_leaderboard(
    vault_dir: Path,
    *,
    experiment: str,
    baseline_variant_id: str | None = None,
    min_samples_per_variant: int | None = None,
) -> AgentLeaderboardResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    baseline = _safe_variant_id(
        baseline_variant_id,
        spec=spec,
        fallback=_current_champion_variant_id(spec),
    )
    min_samples = (
        _positive_int(min_samples_per_variant, field="min_samples_per_variant")
        if min_samples_per_variant is not None
        else spec.min_trials_per_variant
    )
    outcomes = _load_outcome_records(root)
    values_by_variant = _metric_values_by_variant(spec, outcomes)
    summaries = _comparison_variant_summaries(spec, outcomes, values_by_variant)
    evidence_records = _leaderboard_evidence_records(vault, root, experiment_slug)
    leaderboard = _leaderboard_rows(
        spec,
        summaries,
        evidence_records,
        baseline_variant_id=baseline,
        min_samples=min_samples,
    )
    winner = _leaderboard_winner(leaderboard)
    source_artifacts = _leaderboard_source_artifacts(evidence_records)
    summary = _leaderboard_summary(
        leaderboard,
        outcomes=outcomes,
        source_artifacts=source_artifacts,
        min_samples=min_samples,
    )
    leaderboard_status = _leaderboard_status(summary)
    recommendations = _leaderboard_recommendations(
        summary,
        source_artifacts=source_artifacts,
        baseline_variant_id=baseline,
        winner_variant_id=winner,
    )
    generated_at = _now()
    leaderboard_id = _leaderboard_id(generated_at, experiment_slug, summary, leaderboard)
    payload: dict[str, object] = {
        "schema": AGENT_LEADERBOARD_SCHEMA,
        "leaderboard_id": leaderboard_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "leaderboard_status": leaderboard_status,
        "primary_metric": spec.primary_metric.as_dict(),
        "baseline_variant_id": baseline,
        "winner_variant_id": winner,
        "policy": {
            "min_samples_per_variant": min_samples,
            "ranking": "cross-evidence-points",
            "evidence": [
                "outcome-primary-metric",
                "comparison-pairwise",
                "suite-pairwise",
                "schedule-pairwise",
                "allocation-share",
                "lane-route-wins",
                "promotion-status",
            ],
        },
        "summary": summary,
        "source_artifacts": source_artifacts,
        "leaderboard": leaderboard,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    leaderboard_path = safe_child(root, "leaderboards", f"{leaderboard_id}.json")
    report_path = safe_child(root, "leaderboards", f"{leaderboard_id}.md")
    leaderboard_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        leaderboard_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(
        report_path, _render_leaderboard_report(payload, duplicate_run_warning=_duplicate_run_warning(outcomes))
    )
    return AgentLeaderboardResult(
        experiment=experiment_slug,
        leaderboard_id=leaderboard_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def propose_agent_config(
    vault_dir: Path,
    *,
    experiment: str,
    source: str = "auto",
    exploration_floor: float = 0.05,
    max_share: float = 0.85,
) -> AgentConfigProposalResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    source_name = _config_source(source)
    floor = _allocation_floor(exploration_floor)
    share_ceiling = _allocation_max_share(max_share)
    records = _config_source_records(vault, root, experiment_slug)
    proposal = _select_config_proposal(
        spec,
        records,
        source=source_name,
        exploration_floor=floor,
        max_share=share_ceiling,
    )
    proposed_config = proposal["proposed_config"]
    if not isinstance(proposed_config, Mapping):
        raise ValueError("selected config source did not produce a config object")
    patch = _config_patch(spec.as_dict(), proposed_config)
    summary = _config_proposal_summary(spec.as_dict(), proposed_config, patch)
    config_status = _config_proposal_status(proposal, patch)
    recommendations = _config_proposal_recommendations(
        config_status,
        proposal,
        patch=patch,
    )
    generated_at = _now()
    config_id = _config_proposal_id(generated_at, experiment_slug, proposal, patch)
    payload: dict[str, object] = {
        "schema": AGENT_CONFIG_PROPOSAL_SCHEMA,
        "config_id": config_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "config_status": config_status,
        "source": {
            "requested": source_name,
            "selected": proposal["source"],
            "artifact": proposal.get("artifact"),
            "reason": proposal.get("reason"),
        },
        "policy": {
            "exploration_floor": floor,
            "max_share": share_ceiling,
            "mode": "review-only",
        },
        "summary": summary,
        "proposed_config": dict(proposed_config),
        "patch": patch,
        "recommendations": recommendations,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    proposal_dir = safe_child(root, "config-proposals")
    proposal_dir.mkdir(parents=True, exist_ok=True)
    config_path = proposal_dir / f"{config_id}.experiment.json"
    ledger_path = proposal_dir / f"{config_id}.json"
    report_path = proposal_dir / f"{config_id}.md"
    written_config = write_unique_text(
        config_path,
        json.dumps(proposed_config, indent=2, sort_keys=True) + "\n",
    )
    payload["config_path"] = _relative_vault_path(vault, written_config)
    written_json = write_unique_text(
        ledger_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_config_proposal_report(payload))
    return AgentConfigProposalResult(
        experiment=experiment_slug,
        config_id=config_id,
        path=written_json,
        report_path=written_report,
        config_path=written_config,
        payload=payload,
    )


def _write_agent_run(
    vault: Path,
    spec: ExperimentSpec,
    *,
    selected: ModelVariant,
    bucket: float,
    subject_key: str,
    prompt_text: str | None,
    prompt_source_name: str | None,
    prompt_fingerprint: Mapping[str, object] | None = None,
    parallel_context: Mapping[str, object] | None = None,
    assignment_strategy: str = "weighted-sha256",
) -> AgentRunResult:
    generated_at = _now()
    subject_hash = _hash_text(f"subject\0{subject_key}")
    prompt = (
        _safe_prompt_fingerprint(prompt_fingerprint)
        if prompt_fingerprint is not None
        else _content_fingerprint(prompt_text, source_name=prompt_source_name)
    )
    config_hash = _hash_json(spec.as_dict())
    run_id = _run_id(
        generated_at=generated_at,
        experiment_slug=spec.slug,
        variant_id=selected.id,
        subject_hash=subject_hash,
        prompt_sha256=prompt.get("sha256"),
    )
    payload: dict[str, object] = {
        "schema": AGENT_RUN_SCHEMA,
        "run_id": run_id,
        "generated_at": generated_at,
        "experiment": {
            "name": spec.name,
            "slug": spec.slug,
            "config_hash": config_hash,
            "description": spec.description,
            "primary_metric": spec.primary_metric.as_dict(),
            "rubric": spec.rubric.as_dict(),
            "traffic_salt": spec.traffic_salt,
            "guardrails": list(spec.guardrails),
            "min_trials_per_variant": spec.min_trials_per_variant,
        },
        "variants": [item.as_dict() for item in spec.variants],
        "selected_variant": selected.as_dict(),
        "assignment": {
            "strategy": _safe_label(assignment_strategy),
            "bucket": bucket,
            "subject_hash": subject_hash,
        },
        "prompt": prompt,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output"],
        },
    }
    if assignment_strategy != "weighted-sha256":
        payload["assignment"]["forced_variant_id"] = selected.id
    if parallel_context:
        payload["parallel"] = dict(parallel_context)
    run_path = safe_child(vault, "agent-runs", spec.slug, "runs", f"{run_id}.json")
    run_path.parent.mkdir(parents=True, exist_ok=True)
    written = write_unique_text(run_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return AgentRunResult(
        run_id=run_id,
        experiment=spec.slug,
        variant_id=selected.id,
        path=written,
        payload=payload,
    )


def assign_variant(spec: ExperimentSpec, subject_key: str) -> tuple[ModelVariant, float]:
    if not subject_key.strip():
        raise ValueError("subject key is required for deterministic assignment")
    digest = hashlib.sha256(
        f"{spec.traffic_salt}\0{spec.slug}\0{subject_key}".encode("utf-8")
    ).hexdigest()
    bucket = int(digest[:16], 16) / float(16**16)
    total = sum(item.weight for item in spec.variants)
    threshold = bucket * total
    cumulative = 0.0
    for variant in spec.variants:
        cumulative += variant.weight
        if threshold < cumulative:
            return variant, round(bucket, 12)
    return spec.variants[-1], round(bucket, 12)


def _matrix_assignment_bucket(spec: ExperimentSpec, variant: ModelVariant) -> float:
    variant_ids = [item.id for item in spec.variants]
    try:
        index = variant_ids.index(variant.id)
    except ValueError as exc:
        raise ValueError(f"matrix variant is not part of experiment: {variant.id}") from exc
    return round((index + 0.5) / len(spec.variants), 12)


def _retry_assignment_bucket(spec: ExperimentSpec, variant: ModelVariant) -> float:
    return _matrix_assignment_bucket(spec, variant)


def log_agent_outcome(
    vault_dir: Path,
    *,
    run_id: str,
    status: str,
    metrics: Mapping[str, object],
    usage: Mapping[str, object] | None = None,
    output_text: str | None = None,
    output_source_name: str | None = None,
    output_fingerprint: Mapping[str, object] | None = None,
    failure_code: str | None = None,
) -> AgentOutcomeResult:
    _safe_run_id(run_id)
    vault = ensure_vault(vault_dir)
    _run_path, run = _load_run_record(vault, run_id)
    experiment = _run_experiment(run)
    selected = _run_selected_variant(run)
    normalized_status = _normalize_status(status)
    normalized_metrics = _normalize_metrics(metrics)
    normalized_usage = _normalize_usage(usage)
    output = (
        _safe_output_fingerprint(output_fingerprint)
        if output_fingerprint is not None
        else _content_fingerprint(output_text, source_name=output_source_name)
    )
    outcome_id = _outcome_id(run_id, normalized_status, normalized_metrics)
    payload: dict[str, object] = {
        "schema": AGENT_OUTCOME_SCHEMA,
        "outcome_id": outcome_id,
        "run_id": run_id,
        "logged_at": _now(),
        "experiment": experiment,
        "variant": selected,
        "status": normalized_status,
        "metrics": normalized_metrics,
        "usage": normalized_usage,
        "output": output,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    if failure_code:
        payload["failure_code"] = _safe_label(failure_code)
    outcome_path = safe_child(
        vault,
        "agent-runs",
        str(experiment["slug"]),
        "outcomes",
        f"{outcome_id}.json",
    )
    outcome_path.parent.mkdir(parents=True, exist_ok=True)
    written = write_unique_text(outcome_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return AgentOutcomeResult(
        run_id=run_id,
        experiment=str(experiment["slug"]),
        variant_id=str(selected["id"]),
        path=written,
        payload=payload,
    )


def score_agent_run(
    vault_dir: Path,
    *,
    run_id: str,
    scores: Mapping[str, object],
    status: str = "succeeded",
    usage: Mapping[str, object] | None = None,
    output_text: str | None = None,
    output_source_name: str | None = None,
    output_fingerprint: Mapping[str, object] | None = None,
    failure_code: str | None = None,
) -> AgentScorecardResult:
    _safe_run_id(run_id)
    vault = ensure_vault(vault_dir)
    _run_path, run = _load_run_record(vault, run_id)
    experiment = _run_experiment(run)
    selected = _run_selected_variant(run)
    spec = _spec_from_run(run)
    normalized_status = _normalize_status(status)
    scored = _score_rubric(spec.rubric, scores)
    metrics = _scorecard_metrics(scored)
    outcome = log_agent_outcome(
        vault,
        run_id=run_id,
        status=normalized_status,
        metrics=metrics,
        usage=usage,
        output_text=output_text,
        output_source_name=output_source_name,
        output_fingerprint=output_fingerprint,
        failure_code=failure_code,
    )
    generated_at = _now()
    scorecard_id = _scorecard_id(
        generated_at,
        run_id,
        str(scored["aggregate_metric"]),
        float(scored["aggregate_score"]),
    )
    payload: dict[str, object] = {
        "schema": AGENT_SCORECARD_SCHEMA,
        "scorecard_id": scorecard_id,
        "generated_at": generated_at,
        "run_id": run_id,
        "experiment": experiment,
        "variant": selected,
        "rubric": spec.rubric.as_dict(),
        "status": normalized_status,
        "aggregate_metric": scored["aggregate_metric"],
        "aggregate_score": scored["aggregate_score"],
        "criteria": scored["criteria"],
        "metrics": metrics,
        "usage": outcome.payload.get("usage", {}),
        "outcome": {
            "outcome_id": outcome.payload["outcome_id"],
            "path": _relative_vault_path(vault, outcome.path),
        },
        "output": outcome.payload.get("output", {}),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    if failure_code:
        payload["failure_code"] = _safe_label(failure_code)
    scorecard_path = safe_child(
        vault,
        "agent-runs",
        str(experiment["slug"]),
        "scorecards",
        f"{scorecard_id}.json",
    )
    report_path = safe_child(
        vault,
        "agent-runs",
        str(experiment["slug"]),
        "scorecards",
        f"{scorecard_id}.md",
    )
    scorecard_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        scorecard_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_scorecard_report(payload))
    return AgentScorecardResult(
        run_id=run_id,
        experiment=str(experiment["slug"]),
        variant_id=str(selected["id"]),
        scorecard_id=scorecard_id,
        path=written_json,
        report_path=written_report,
        outcome=outcome,
        payload=payload,
    )


def ingest_agent_results(
    vault_dir: Path,
    results_data: Mapping[str, object],
    *,
    source_name: str | None = None,
) -> AgentIngestResult:
    vault = ensure_vault(vault_dir)
    items = _ingest_items(results_data)
    generated_at = _now()
    entries: list[dict[str, object]] = []
    errors: list[dict[str, object]] = []
    outcome_count = 0
    scorecard_count = 0
    experiments: set[str] = set()
    for index, item in enumerate(items):
        try:
            result = _ingest_one_result(vault, item)
        except (FileExistsError, FileNotFoundError, ValueError) as exc:
            errors.append(_ingest_error(index, item, exc))
            continue
        entries.append(result)
        experiment = result.get("experiment")
        if isinstance(experiment, str):
            experiments.add(experiment)
        if result.get("outcome_id"):
            outcome_count += 1
        if result.get("scorecard_id"):
            scorecard_count += 1
    failed = bool(errors)
    scope = sorted(experiments)
    ingest_id = _ingest_id(generated_at, scope, len(items), entries, errors)
    payload: dict[str, object] = {
        "schema": AGENT_INGEST_SCHEMA,
        "ingest_id": ingest_id,
        "generated_at": generated_at,
        "scope": scope[0] if len(scope) == 1 else "multi" if scope else "none",
        "source": {
            "source_name": _safe_source_name(source_name),
            "result_count": len(items),
        },
        "ingest_status": "failed" if failed else "complete",
        "summary": {
            "requested_count": len(items),
            "ingested_count": len(entries),
            "error_count": len(errors),
            "outcome_count": outcome_count,
            "scorecard_count": scorecard_count,
            "experiments": len(scope),
        },
        "entries": entries,
        "errors": errors,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    report_root = safe_child(vault, "agent-runs", "_reports")
    report_root.mkdir(parents=True, exist_ok=True)
    ingest_path = report_root / f"{ingest_id}.json"
    report_path = report_root / f"{ingest_id}.md"
    written_json = write_unique_text(
        ingest_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_ingest_report(payload))
    return AgentIngestResult(
        ingest_id=ingest_id,
        failed=failed,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def write_agent_work_packet(
    vault_dir: Path,
    *,
    run_id: str | None = None,
    claim_id: str | None = None,
) -> AgentWorkPacketResult:
    if bool(run_id) == bool(claim_id):
        raise ValueError("provide exactly one of run_id or claim_id")
    vault = ensure_vault(vault_dir)
    claim_payload = None
    claim_path = None
    if claim_id:
        claim_path, claim_payload = _load_claim_record(vault, claim_id)
        run = claim_payload.get("run")
        if not isinstance(run, dict) or not isinstance(run.get("run_id"), str):
            raise ValueError("agent claim record is missing run metadata")
        run_id = str(run["run_id"])
    assert run_id is not None
    _safe_run_id(run_id)
    run_path, run_payload = _load_run_record(vault, run_id)
    experiment = _run_experiment(run_payload)
    selected = _run_selected_variant(run_payload)
    spec = _spec_from_run(run_payload)
    generated_at = _now()
    packet_id = _work_packet_id(generated_at, run_id, claim_id)
    relative_run_path = _relative_vault_path(vault, run_path)
    claim_summary = (
        _claim_summary(vault, claim_path, claim_payload)
        if claim_payload is not None and claim_path is not None
        else None
    )
    payload: dict[str, object] = {
        "schema": AGENT_WORK_PACKET_SCHEMA,
        "packet_id": packet_id,
        "generated_at": generated_at,
        "run_id": run_id,
        "run_path": relative_run_path,
        "experiment": experiment,
        "variant": selected,
        "parallel": _work_parallel_context(run_payload),
        "prompt": run_payload.get("prompt") if isinstance(run_payload.get("prompt"), dict) else {},
        "rubric": spec.rubric.as_dict(),
        "guardrails": list(spec.guardrails),
        "instructions": _work_packet_instructions(),
        "next_commands": _work_packet_commands(run_id, spec.rubric),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    if claim_summary:
        payload["claim"] = claim_summary
    work_path = safe_child(
        vault,
        "agent-runs",
        str(experiment["slug"]),
        "work-packets",
        f"{packet_id}.json",
    )
    report_path = safe_child(
        vault,
        "agent-runs",
        str(experiment["slug"]),
        "work-packets",
        f"{packet_id}.md",
    )
    work_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(work_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    written_report = write_unique_text(report_path, _render_work_packet_report(payload))
    return AgentWorkPacketResult(
        experiment=str(experiment["slug"]),
        run_id=run_id,
        packet_id=packet_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def improve_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    min_trials_per_variant: int | None = None,
) -> AgentImprovementResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    min_trials = (
        min_trials_per_variant
        if min_trials_per_variant is not None
        else spec.min_trials_per_variant
    )
    if min_trials <= 0:
        raise ValueError("min_trials_per_variant must be a positive integer")
    outcomes = _load_outcome_records(root)
    summaries = _variant_summaries(spec, outcomes)
    winner = _winner_variant_id(spec, summaries)
    enough_data = bool(outcomes) and all(item["trials"] >= min_trials for item in summaries)
    next_config = _next_config(spec, winner_variant_id=winner, enough_data=enough_data)
    recommendations = _recommendations(
        summaries,
        primary_metric=spec.primary_metric,
        winner_variant_id=winner,
        min_trials=min_trials,
        enough_data=enough_data,
    )
    generated_at = _now()
    loop_id = _loop_id(generated_at, experiment_slug, summaries)
    payload: dict[str, object] = {
        "schema": AGENT_IMPROVEMENT_SCHEMA,
        "loop_id": loop_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "outcome_count": len(outcomes),
        "primary_metric": spec.primary_metric.as_dict(),
        "variant_summaries": summaries,
        "winner_variant_id": winner,
        "recommendations": recommendations,
        "next_config": next_config,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    improvement_path = safe_child(root, "improvements", f"{loop_id}.json")
    report_path = safe_child(root, "improvements", f"{loop_id}.md")
    improvement_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        improvement_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_improvement_report(payload))
    return AgentImprovementResult(
        experiment=experiment_slug,
        loop_id=loop_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def remember_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    min_trials_per_variant: int | None = None,
    max_lessons: int = 12,
) -> AgentMemoryResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    min_trials = (
        _positive_int(min_trials_per_variant, field="min_trials_per_variant")
        if min_trials_per_variant is not None
        else spec.min_trials_per_variant
    )
    lesson_limit = _positive_int(max_lessons, field="max_lessons")
    outcomes = _load_outcome_records(root)
    summaries = _variant_summaries(spec, outcomes)
    failure_modes = _memory_failure_modes(outcomes)
    source_artifacts = _memory_source_artifacts(vault, root, experiment_slug)
    lessons = _memory_lessons(
        spec,
        summaries=summaries,
        outcomes=outcomes,
        failure_modes=failure_modes,
        source_artifacts=source_artifacts,
        min_trials=min_trials,
    )[:lesson_limit]
    generated_at = _now()
    memory_id = _memory_id(generated_at, experiment_slug, lessons)
    payload: dict[str, object] = {
        "schema": AGENT_MEMORY_SCHEMA,
        "memory_id": memory_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "policy": {
            "min_trials_per_variant": min_trials,
            "max_lessons": lesson_limit,
            "source": "metadata-only-outcomes-and-harness-reports",
        },
        "summary": _memory_summary(
            summaries,
            outcomes=outcomes,
            failure_modes=failure_modes,
            lessons=lessons,
        ),
        "variant_summaries": summaries,
        "failure_modes": failure_modes,
        "source_artifacts": source_artifacts,
        "lessons": lessons,
        "recommendations": _memory_recommendations(lessons, summaries, min_trials=min_trials),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    memory_path = safe_child(root, "memories", f"{memory_id}.json")
    report_path = safe_child(root, "memories", f"{memory_id}.md")
    memory_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        memory_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_memory_report(payload))
    return AgentMemoryResult(
        experiment=experiment_slug,
        memory_id=memory_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def curate_agent_curriculum(
    vault_dir: Path,
    *,
    experiment: str,
    metric_threshold: float | None = None,
    max_cases: int = 12,
    include_failed: bool = True,
    include_low_metric: bool = True,
) -> AgentCurriculumResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    case_limit = _positive_int(max_cases, field="max_cases")
    threshold_override = _optional_finite(metric_threshold, field="metric_threshold")
    outcomes = _load_outcome_records(root)
    latest_outcomes = list(_latest_outcomes_by_run(outcomes).values())
    run_by_id = {
        str(run.get("run_id")): run
        for run in runs
        if isinstance(run.get("run_id"), str)
    }
    values_by_variant = _metric_values_by_variant(spec, latest_outcomes)
    summaries = _comparison_variant_summaries(spec, latest_outcomes, values_by_variant)
    threshold, threshold_source = _curriculum_metric_threshold(
        spec,
        latest_outcomes,
        explicit_threshold=threshold_override,
    )
    hard_cases = _curriculum_hard_cases(
        spec,
        latest_outcomes,
        run_by_id=run_by_id,
        threshold=threshold,
        include_failed=include_failed,
        include_low_metric=include_low_metric,
    )[:case_limit]
    weak_variants = _curriculum_variant_focus(spec, hard_cases, summaries=summaries)
    weak_lanes = _curriculum_lane_focus(hard_cases)
    next_wave = _curriculum_next_wave(weak_variants, weak_lanes, case_limit=case_limit)
    source_artifacts = _curriculum_source_artifacts(vault, root, experiment_slug)
    summary = _curriculum_summary(
        hard_cases,
        outcomes=latest_outcomes,
        summaries=summaries,
        threshold=threshold,
        threshold_source=threshold_source,
    )
    status = _curriculum_status(summary)
    generated_at = _now()
    curriculum_id = _curriculum_id(generated_at, experiment_slug, summary, hard_cases)
    payload: dict[str, object] = {
        "schema": AGENT_CURRICULUM_SCHEMA,
        "curriculum_id": curriculum_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "curriculum_status": status,
        "primary_metric": spec.primary_metric.as_dict(),
        "policy": {
            "metric_threshold": threshold,
            "metric_threshold_source": threshold_source,
            "max_cases": case_limit,
            "include_failed": bool(include_failed),
            "include_low_metric": bool(include_low_metric),
            "source": "metadata-only-latest-outcomes",
        },
        "summary": summary,
        "hard_cases": hard_cases,
        "weak_variants": weak_variants,
        "weak_lanes": weak_lanes,
        "next_wave": next_wave,
        "source_artifacts": source_artifacts,
        "recommendations": _curriculum_recommendations(status, weak_variants, weak_lanes, spec.primary_metric),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    curriculum_path = safe_child(root, "curricula", f"{curriculum_id}.json")
    report_path = safe_child(root, "curricula", f"{curriculum_id}.md")
    curriculum_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        curriculum_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_curriculum_report(payload))
    return AgentCurriculumResult(
        experiment=experiment_slug,
        curriculum_id=curriculum_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def allocate_agent_traffic(
    vault_dir: Path,
    *,
    experiment: str,
    strategy: str = "ucb1",
    exploration_floor: float = 0.05,
    max_share: float = 0.85,
    min_trials_per_variant: int | None = None,
    cost_penalty: float = 0.0,
) -> AgentAllocationResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    strategy_name = _allocation_strategy(strategy)
    floor = _allocation_floor(exploration_floor)
    share_ceiling = _allocation_max_share(max_share)
    min_trials = (
        min_trials_per_variant
        if min_trials_per_variant is not None
        else spec.min_trials_per_variant
    )
    if min_trials <= 0:
        raise ValueError("min_trials_per_variant must be a positive integer")
    penalty = _non_negative_number(cost_penalty, field="cost_penalty")
    outcomes = _load_outcome_records(root)
    summaries = _variant_summaries(spec, outcomes)
    allocations = _allocation_entries(
        spec,
        summaries,
        strategy=strategy_name,
        exploration_floor=floor,
        max_share=share_ceiling,
        min_trials=min_trials,
        cost_penalty=penalty,
    )
    winner = _allocation_winner(allocations)
    next_config = _allocation_next_config(spec, allocations, generated_suffix=strategy_name)
    recommendations = _allocation_recommendations(
        allocations,
        metric=spec.primary_metric,
        min_trials=min_trials,
        strategy=strategy_name,
        cost_penalty=penalty,
    )
    generated_at = _now()
    allocation_id = _allocation_id(generated_at, experiment_slug, strategy_name, allocations)
    next_config["traffic_salt"] = f"{spec.traffic_salt}:allocation:{_compact_timestamp(generated_at)}"
    payload: dict[str, object] = {
        "schema": AGENT_ALLOCATION_SCHEMA,
        "allocation_id": allocation_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "strategy": strategy_name,
        "policy": {
            "exploration_floor": floor,
            "max_share": share_ceiling,
            "min_trials_per_variant": min_trials,
            "cost_penalty": penalty,
            "reward": "directional-primary-metric-minus-cost-penalty",
        },
        "outcome_count": len(outcomes),
        "primary_metric": spec.primary_metric.as_dict(),
        "variant_summaries": summaries,
        "allocations": allocations,
        "winner_variant_id": winner,
        "summary": _allocation_summary(allocations, outcome_count=len(outcomes)),
        "recommendations": recommendations,
        "next_config": next_config,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    allocation_path = safe_child(root, "allocations", f"{allocation_id}.json")
    report_path = safe_child(root, "allocations", f"{allocation_id}.md")
    allocation_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        allocation_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_allocation_report(payload))
    return AgentAllocationResult(
        experiment=experiment_slug,
        allocation_id=allocation_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def route_agent_lanes(
    vault_dir: Path,
    *,
    experiment: str,
    strategy: str = "ucb1",
    exploration_floor: float = 0.05,
    max_share: float = 0.85,
    min_trials_per_lane_variant: int | None = None,
    cost_penalty: float = 0.0,
) -> AgentRouteResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    spec = _spec_from_run(runs[-1])
    strategy_name = _allocation_strategy(strategy)
    floor = _allocation_floor(exploration_floor)
    share_ceiling = _allocation_max_share(max_share)
    min_trials = (
        _positive_int(min_trials_per_lane_variant, field="min_trials_per_lane_variant")
        if min_trials_per_lane_variant is not None
        else spec.min_trials_per_variant
    )
    penalty = _non_negative_number(cost_penalty, field="cost_penalty")
    outcomes = _load_outcome_records(root)
    lane_contexts = _route_lane_contexts(runs, outcomes)
    lane_policies = [
        _route_lane_policy(
            spec,
            lane,
            outcomes=outcomes,
            runs_by_id={str(run.get("run_id")): run for run in runs if isinstance(run.get("run_id"), str)},
            strategy=strategy_name,
            exploration_floor=floor,
            max_share=share_ceiling,
            min_trials=min_trials,
            cost_penalty=penalty,
        )
        for lane in lane_contexts
    ]
    generated_at = _now()
    route_id = _route_id(generated_at, experiment_slug, lane_policies)
    payload: dict[str, object] = {
        "schema": AGENT_ROUTE_SCHEMA,
        "route_id": route_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "primary_metric": spec.primary_metric.as_dict(),
        "policy": {
            "strategy": strategy_name,
            "exploration_floor": floor,
            "max_share": share_ceiling,
            "min_trials_per_lane_variant": min_trials,
            "cost_penalty": penalty,
            "reward": "lane-primary-metric-minus-cost-penalty",
        },
        "outcome_count": len(outcomes),
        "summary": _route_summary(lane_policies, outcome_count=len(outcomes)),
        "lane_policies": lane_policies,
        "next_config": _route_next_config(spec, lane_policies, generated_at=generated_at),
        "recommendations": _route_recommendations(lane_policies, min_trials=min_trials),
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    route_path = safe_child(root, "routes", f"{route_id}.json")
    report_path = safe_child(root, "routes", f"{route_id}.md")
    route_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        route_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_route_report(payload))
    return AgentRouteResult(
        experiment=experiment_slug,
        route_id=route_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def promote_agent_experiment(
    vault_dir: Path,
    *,
    experiment: str,
    champion_variant_id: str | None = None,
    min_trials_per_variant: int | None = None,
    min_delta: float = 0.0,
    require_passing_gate: bool = False,
    require_suite_report: bool = False,
    require_pareto: bool = False,
    require_budget: bool = False,
    require_balance: bool = False,
    require_drift: bool = False,
) -> AgentPromotionResult:
    vault = ensure_vault(vault_dir)
    experiment_slug = slugify(experiment, fallback="agent-experiment")
    root = safe_child(vault, "agent-runs", experiment_slug)
    if not root.exists():
        raise FileNotFoundError(f"Agent experiment does not exist: {experiment_slug}")
    runs = _load_run_records(root)
    if not runs:
        raise FileNotFoundError(f"Agent experiment has no run records: {experiment_slug}")
    _raise_for_active_holds(root, scopes=("promotion",))

    spec = _spec_from_run(runs[-1])
    min_trials = (
        min_trials_per_variant
        if min_trials_per_variant is not None
        else spec.min_trials_per_variant
    )
    if min_trials <= 0:
        raise ValueError("min_trials_per_variant must be a positive integer")
    delta_floor = _non_negative_number(min_delta, field="min_delta")
    champion = (
        _safe_label(champion_variant_id)
        if champion_variant_id
        else _current_champion_variant_id(spec)
    )
    known_variants = {variant.id for variant in spec.variants}
    if champion not in known_variants:
        raise ValueError(f"champion variant is not in experiment config: {champion}")

    outcomes = _load_outcome_records(root)
    summaries = _variant_summaries(spec, outcomes)
    winner = _winner_variant_id(spec, summaries)
    gates = _load_schema_records(root, "gates", AGENT_GATE_SCHEMA)
    latest_gate = gates[-1] if gates else None
    suite_reports = _load_schema_records(root, "suite-reports", AGENT_SUITE_REPORT_SCHEMA)
    latest_suite_report = suite_reports[-1] if suite_reports else None
    comparisons = _load_schema_records(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    latest_comparison = comparisons[-1] if comparisons else None
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    latest_budget = budget_reports[-1] if budget_reports else None
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    latest_drift = (
        max(drift_reports, key=lambda item: str(item.get("generated_at") or ""))
        if drift_reports
        else None
    )
    balances = _load_schema_records(root, "balances", AGENT_BALANCE_SCHEMA)
    latest_balance = (
        max(balances, key=lambda item: str(item.get("generated_at") or ""))
        if balances
        else None
    )
    decision = _promotion_decision(
        spec=spec,
        summaries=summaries,
        champion_variant_id=champion,
        candidate_variant_id=winner,
        min_trials=min_trials,
        min_delta=delta_floor,
        require_passing_gate=require_passing_gate,
        require_suite_report=require_suite_report,
        require_pareto=require_pareto,
        require_budget=require_budget,
        require_balance=require_balance,
        require_drift=require_drift,
        latest_gate=latest_gate,
        latest_suite_report=latest_suite_report,
        latest_comparison=latest_comparison,
        latest_budget=latest_budget,
        latest_balance=latest_balance,
        latest_drift=latest_drift,
    )
    promoted_variant_id = winner if decision["ready"] else None
    candidate_config = _promotion_config(spec, promoted_variant_id=promoted_variant_id)
    patch = _promotion_patch(spec, candidate_config)
    recommendations = _promotion_recommendations(decision, spec.primary_metric)
    generated_at = _now()
    promotion_id = _promotion_id(generated_at, experiment_slug, champion, winner, decision)
    payload: dict[str, object] = {
        "schema": AGENT_PROMOTION_SCHEMA,
        "promotion_id": promotion_id,
        "generated_at": generated_at,
        "experiment": spec.as_dict(),
        "outcome_count": len(outcomes),
        "primary_metric": spec.primary_metric.as_dict(),
        "champion_variant_id": champion,
        "candidate_variant_id": winner,
        "promotion_status": decision["status"],
        "ready": decision["ready"],
        "policy": {
            "min_trials_per_variant": min_trials,
            "min_delta": delta_floor,
            "require_passing_gate": require_passing_gate,
            "require_suite_report": require_suite_report,
            "require_pareto": require_pareto,
            "require_budget": require_budget,
            "require_balance": require_balance,
            "require_drift": require_drift,
        },
        "evidence": decision["evidence"],
        "variant_summaries": summaries,
        "recommendations": recommendations,
        "candidate_config": candidate_config,
        "patch": patch,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["prompt_text", "raw_transcript", "raw_output", "error_message"],
        },
    }
    promotion_path = safe_child(root, "promotions", f"{promotion_id}.json")
    report_path = safe_child(root, "promotions", f"{promotion_id}.md")
    promotion_path.parent.mkdir(parents=True, exist_ok=True)
    written_json = write_unique_text(
        promotion_path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )
    written_report = write_unique_text(report_path, _render_promotion_report(payload))
    return AgentPromotionResult(
        experiment=experiment_slug,
        promotion_id=promotion_id,
        path=written_json,
        report_path=written_report,
        payload=payload,
    )


def _parallel_lanes(
    config_data: Mapping[str, object],
    *,
    lanes: tuple[str, ...] | None,
) -> tuple[AgentLane, ...]:
    raw_lanes: list[object]
    if lanes:
        raw_lanes = list(lanes)
    else:
        parallel = config_data.get("parallel")
        if isinstance(parallel, Mapping) and isinstance(parallel.get("lanes"), list):
            raw_lanes = list(parallel["lanes"])
        else:
            raw_lanes = list(DEFAULT_PARALLEL_LANES)
    parsed = tuple(AgentLane.from_value(item) for item in raw_lanes)
    if not parsed:
        raise ValueError("parallel plan must include at least one lane")
    lane_ids = [item.id for item in parsed]
    duplicates = sorted({item for item in lane_ids if lane_ids.count(item) > 1})
    if duplicates:
        raise ValueError(f"parallel lane ids must be unique: {', '.join(duplicates)}")
    return parsed


def _parallel_replicas(config_data: Mapping[str, object], *, replicas: int | None) -> int:
    if replicas is not None:
        return _positive_int(replicas, field="parallel replicas")
    parallel = config_data.get("parallel")
    if isinstance(parallel, Mapping) and parallel.get("replicas") is not None:
        return _positive_int(parallel.get("replicas"), field="parallel replicas")
    return 1


def _parallel_merge_strategy(config_data: Mapping[str, object]) -> str:
    parallel = config_data.get("parallel")
    if isinstance(parallel, Mapping) and parallel.get("merge_strategy") is not None:
        return _safe_label(str(parallel["merge_strategy"]))
    return DEFAULT_MERGE_STRATEGY


def _matrix_variant_choices(
    spec: ExperimentSpec,
    variant_ids: tuple[str, ...] | None,
) -> tuple[ModelVariant, ...]:
    if not variant_ids:
        return spec.variants
    known = {variant.id: variant for variant in spec.variants}
    choices: list[ModelVariant] = []
    seen: set[str] = set()
    for value in variant_ids:
        variant_id = slugify(str(value), fallback="variant")
        if variant_id in seen:
            continue
        if variant_id not in known:
            raise ValueError(f"unknown matrix variant id: {variant_id}")
        choices.append(known[variant_id])
        seen.add(variant_id)
    if not choices:
        raise ValueError("matrix variant filter must include at least one known variant")
    return tuple(choices)


def _suite_name(suite_data: Mapping[str, object]) -> str:
    if not isinstance(suite_data, Mapping):
        raise ValueError("agent suite must be a JSON object")
    return _safe_text_label(
        str(suite_data.get("suite") or suite_data.get("name") or "agent-suite"),
        field="suite name",
        max_length=80,
    )


def _suite_mode(value: str) -> str:
    mode = value.strip().lower()
    if mode not in {"matrix", "weighted"}:
        raise ValueError("agent suite mode must be matrix or weighted")
    return mode


def _suite_cases(suite_data: Mapping[str, object]) -> tuple[AgentSuiteCase, ...]:
    if not isinstance(suite_data, Mapping):
        raise ValueError("agent suite must be a JSON object")
    raw_cases = suite_data.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("agent suite must include at least one case")
    if len(raw_cases) > MAX_SUITE_CASES:
        raise ValueError(f"agent suite must include {MAX_SUITE_CASES} cases or fewer")
    cases: list[AgentSuiteCase] = []
    for index, raw_case in enumerate(raw_cases, start=1):
        if not isinstance(raw_case, Mapping):
            raise ValueError("agent suite cases must be JSON objects")
        prompt = raw_case.get("prompt") or raw_case.get("input")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("agent suite case prompt is required")
        cases.append(
            AgentSuiteCase(
                id=_safe_case_id(raw_case.get("id"), index=index),
                prompt=prompt,
                tags=_safe_case_tags(raw_case.get("tags")),
            )
        )
    case_ids = [item.id for item in cases]
    duplicates = sorted({item for item in case_ids if case_ids.count(item) > 1})
    if duplicates:
        raise ValueError(f"agent suite case ids must be unique: {', '.join(duplicates)}")
    return tuple(cases)


def _safe_case_id(value: object, *, index: int) -> str:
    raw = _safe_text_label(
        str(value or f"case-{index:03d}"),
        field="case id",
        max_length=80,
    )
    slug = slugify(raw, fallback=f"case-{index:03d}", max_length=64)
    if not slug[0].isalpha():
        slug = f"case-{slug}"
    return _safe_label(slug)


def _safe_case_tags(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError("agent suite case tags must be a list")
    tags: list[str] = []
    for item in value:
        raw = _safe_text_label(str(item), field="case tag", max_length=80)
        tag = slugify(raw, fallback="tag", max_length=40)
        if not tag[0].isalpha():
            tag = f"tag-{tag}"
        tags.append(_safe_label(tag))
    return tuple(tags)


def _pipeline_name(pipeline_data: Mapping[str, object]) -> str:
    if not isinstance(pipeline_data, Mapping):
        raise ValueError("agent pipeline must be a JSON object")
    return _safe_text_label(
        str(pipeline_data.get("pipeline") or pipeline_data.get("name") or "agent-pipeline"),
        field="pipeline name",
        max_length=80,
    )


def _pipeline_stages(
    pipeline_data: Mapping[str, object],
    config_data: Mapping[str, object],
) -> tuple[AgentPipelineStage, ...]:
    if not isinstance(pipeline_data, Mapping):
        raise ValueError("agent pipeline must be a JSON object")
    raw_stages = pipeline_data.get("stages")
    if not isinstance(raw_stages, list) or not raw_stages:
        raise ValueError("agent pipeline must include at least one stage")
    if len(raw_stages) > MAX_PIPELINE_STAGES:
        raise ValueError(f"agent pipeline must include {MAX_PIPELINE_STAGES} stages or fewer")
    stages = tuple(
        _pipeline_stage_from_mapping(raw_stage, index=index, config_data=config_data)
        for index, raw_stage in enumerate(raw_stages, start=1)
    )
    _validate_pipeline_stages(stages)
    return stages


def _pipeline_stages_from_record(pipeline: Mapping[str, object]) -> tuple[AgentPipelineStage, ...]:
    raw_stages = pipeline.get("stages")
    if not isinstance(raw_stages, list) or not raw_stages:
        raise ValueError("agent pipeline record is missing stages")
    stages = tuple(
        _pipeline_stage_from_record(raw_stage, index=index)
        for index, raw_stage in enumerate(raw_stages, start=1)
    )
    _validate_pipeline_stages(stages)
    return stages


def _pipeline_stage_from_mapping(
    raw_stage: object,
    *,
    index: int,
    config_data: Mapping[str, object],
) -> AgentPipelineStage:
    if not isinstance(raw_stage, Mapping):
        raise ValueError("agent pipeline stages must be JSON objects")
    stage_id = _safe_stage_id(raw_stage.get("id") or raw_stage.get("name"), index=index)
    name = _safe_text_label(str(raw_stage.get("name") or stage_id), field="stage name", max_length=80)
    mode = _pipeline_mode(str(raw_stage.get("mode") or raw_stage.get("strategy") or "weighted"))
    replicas = (
        _positive_int(raw_stage.get("replicas"), field=f"{stage_id} replicas")
        if raw_stage.get("replicas") is not None
        else _parallel_replicas(config_data, replicas=None)
    )
    return AgentPipelineStage(
        id=stage_id,
        name=name,
        lanes=_pipeline_stage_lanes(raw_stage.get("lanes"), config_data=config_data),
        replicas=replicas,
        mode=mode,
        depends_on=_pipeline_depends_on(raw_stage.get("depends_on") or raw_stage.get("after")),
        min_success_ratio=_ratio(raw_stage.get("min_success_ratio", 1.0), field=f"{stage_id} min_success_ratio"),
    )


def _pipeline_stage_from_record(raw_stage: object, *, index: int) -> AgentPipelineStage:
    if not isinstance(raw_stage, Mapping):
        raise ValueError("agent pipeline stage record must be an object")
    stage_id = _safe_stage_id(raw_stage.get("id") or raw_stage.get("name"), index=index)
    name = _safe_text_label(str(raw_stage.get("name") or stage_id), field="stage name", max_length=80)
    raw_lanes = raw_stage.get("lanes")
    if not isinstance(raw_lanes, list) or not raw_lanes:
        raise ValueError("agent pipeline stage record is missing lanes")
    return AgentPipelineStage(
        id=stage_id,
        name=name,
        lanes=tuple(AgentLane.from_value(item) for item in raw_lanes),
        replicas=_positive_int(raw_stage.get("replicas", 1), field=f"{stage_id} replicas"),
        mode=_pipeline_mode(str(raw_stage.get("mode") or "weighted")),
        depends_on=_pipeline_depends_on(raw_stage.get("depends_on")),
        min_success_ratio=_ratio(raw_stage.get("min_success_ratio", 1.0), field=f"{stage_id} min_success_ratio"),
    )


def _safe_stage_id(value: object, *, index: int) -> str:
    raw = _safe_text_label(str(value or f"stage-{index:03d}"), field="stage id", max_length=80)
    slug = slugify(raw, fallback=f"stage-{index:03d}", max_length=64)
    if not slug[0].isalpha():
        slug = f"stage-{slug}"
    return _safe_label(slug)


def _pipeline_mode(value: str) -> str:
    mode = value.strip().lower()
    if mode in {"fanout", "lane-fanout"}:
        return "weighted"
    if mode not in {"matrix", "weighted"}:
        raise ValueError("agent pipeline stage mode must be matrix or weighted")
    return mode


def _pipeline_stage_lanes(
    value: object,
    *,
    config_data: Mapping[str, object],
) -> tuple[AgentLane, ...]:
    if value is None:
        return _parallel_lanes(config_data, lanes=None)
    if isinstance(value, str):
        items: list[object] = [item.strip() for item in value.split(",") if item.strip()]
    elif isinstance(value, list):
        items = list(value)
    else:
        raise ValueError("agent pipeline stage lanes must be a list or comma-separated string")
    lanes = tuple(AgentLane.from_value(item) for item in items)
    if not lanes:
        raise ValueError("agent pipeline stage must include at least one lane")
    lane_ids = [lane.id for lane in lanes]
    duplicates = sorted({item for item in lane_ids if lane_ids.count(item) > 1})
    if duplicates:
        raise ValueError(f"agent pipeline stage lane ids must be unique: {', '.join(duplicates)}")
    return lanes


def _pipeline_depends_on(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    raw_items: list[object]
    if isinstance(value, str):
        raw_items = [item.strip() for item in value.split(",") if item.strip()]
    elif isinstance(value, list):
        raw_items = list(value)
    else:
        raise ValueError("agent pipeline depends_on must be a list or comma-separated string")
    deps = tuple(_safe_stage_id(item, index=1) for item in raw_items)
    duplicates = sorted({item for item in deps if deps.count(item) > 1})
    if duplicates:
        raise ValueError(f"agent pipeline dependencies must be unique per stage: {', '.join(duplicates)}")
    return deps


def _validate_pipeline_stages(stages: tuple[AgentPipelineStage, ...]) -> None:
    stage_ids = [stage.id for stage in stages]
    duplicates = sorted({item for item in stage_ids if stage_ids.count(item) > 1})
    if duplicates:
        raise ValueError(f"agent pipeline stage ids must be unique: {', '.join(duplicates)}")
    seen: set[str] = set()
    for stage in stages:
        missing = [dep for dep in stage.depends_on if dep not in stage_ids]
        if missing:
            raise ValueError(f"agent pipeline stage {stage.id} has unknown dependencies: {', '.join(missing)}")
        forward = [dep for dep in stage.depends_on if dep not in seen]
        if forward:
            raise ValueError(f"agent pipeline dependencies must reference earlier stages: {stage.id} -> {', '.join(forward)}")
        seen.add(stage.id)


def _create_pipeline_stage_plan(
    vault: Path,
    spec: ExperimentSpec,
    stage: AgentPipelineStage,
    *,
    pipeline_id: str,
    pipeline_slug: str,
    stage_order: int,
    subject_key: str,
    prompt_fingerprint: Mapping[str, object],
) -> AgentPlanResult:
    stage_config = spec.as_dict()
    stage_config["parallel"] = {
        "merge_strategy": "scoreboard",
        "replicas": stage.replicas,
        "lanes": [lane.as_dict() for lane in stage.lanes],
    }
    pipeline_context = {
        "pipeline_id": pipeline_id,
        "pipeline_slug": pipeline_slug,
        "stage_id": stage.id,
        "stage_name": stage.name,
        "stage_order": stage_order,
        "depends_on": list(stage.depends_on),
        "mode": stage.mode,
        "min_success_ratio": stage.min_success_ratio,
    }
    return _create_parallel_agent_plan(
        vault,
        stage_config,
        subject_key=subject_key,
        prompt_text=None,
        prompt_source_name=None,
        lanes=None,
        replicas=None,
        strategy=stage.strategy,
        prompt_fingerprint=prompt_fingerprint,
        pipeline_context=pipeline_context,
    )


def _pipeline_plan_record(vault: Path, plan: AgentPlanResult) -> dict[str, object]:
    pipeline = plan.payload.get("pipeline") if isinstance(plan.payload.get("pipeline"), dict) else {}
    return {
        "plan_id": plan.plan_id,
        "path": _relative_vault_path(vault, plan.path),
        "report_path": _relative_vault_path(vault, plan.report_path),
        "run_count": len(plan.runs),
        "stage_id": pipeline.get("stage_id"),
        "stage_order": pipeline.get("stage_order"),
        "runs": [
            {
                "run_id": run.run_id,
                "variant_id": run.variant_id,
                "path": _relative_vault_path(vault, run.path),
            }
            for run in plan.runs
        ],
    }


def _pipeline_plan_for_stage(
    plans: list[dict[str, object]],
    *,
    pipeline_id: str,
    stage_id: str,
) -> dict[str, object] | None:
    matches: list[dict[str, object]] = []
    for plan in plans:
        pipeline = plan.get("pipeline") if isinstance(plan.get("pipeline"), dict) else {}
        if pipeline.get("pipeline_id") == pipeline_id and pipeline.get("stage_id") == stage_id:
            matches.append(plan)
    return matches[-1] if matches else None


def _pipeline_stage_statuses(
    root: Path,
    pipeline_id: str,
    stages: tuple[AgentPipelineStage, ...],
) -> list[dict[str, object]]:
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=_utc_now())
    statuses: list[dict[str, object]] = []
    by_stage: dict[str, dict[str, object]] = {}
    for stage in stages:
        plan = _pipeline_plan_for_stage(plans, pipeline_id=pipeline_id, stage_id=stage.id)
        if plan is None:
            dep_statuses = [by_stage.get(dep, {}) for dep in stage.depends_on]
            failed_dep = next(
                (dep for dep, status in zip(stage.depends_on, dep_statuses) if status.get("gate_status") == "fail"),
                None,
            )
            ready = all(status.get("gate_status") == "pass" for status in dep_statuses)
            stage_status = "blocked" if failed_dep else "ready" if ready else "waiting"
            record = {
                "stage_id": stage.id,
                "stage_name": stage.name,
                "stage_status": stage_status,
                "gate_status": "not-run",
                "depends_on": list(stage.depends_on),
                "blocking_dependency": failed_dep,
                "plan_id": None,
                "expected_runs": len(stage.lanes) * stage.replicas,
                "completed_runs": 0,
                "succeeded_runs": 0,
                "failed_runs": 0,
                "claimed_runs": 0,
                "pending_runs": 0,
                "success_ratio": None,
                "min_success_ratio": stage.min_success_ratio,
            }
            statuses.append(record)
            by_stage[stage.id] = record
            continue
        plan_status = _plan_status(
            plan,
            outcomes_by_run=outcomes_by_run,
            active_claims=active_claims,
            plan_runs=_effective_plan_runs(root, plan),
        )
        run_ids = [
            str(item["run_id"])
            for item in _effective_plan_runs(root, plan)
        ]
        completed_outcomes = [
            outcomes_by_run[run_id]
            for run_id in run_ids
            if run_id in outcomes_by_run
        ]
        succeeded = sum(1 for outcome in completed_outcomes if outcome.get("status") == "succeeded")
        expected = int(plan_status.get("expected_runs") or 0)
        success_ratio = succeeded / expected if expected else 0.0
        complete = plan_status.get("status") == "complete"
        gate_status = (
            "pass"
            if complete and success_ratio >= stage.min_success_ratio
            else "fail"
            if complete
            else "pending"
        )
        record = {
            "stage_id": stage.id,
            "stage_name": stage.name,
            "stage_status": (
                "passed"
                if gate_status == "pass"
                else "failed"
                if gate_status == "fail"
                else str(plan_status.get("status") or "planned")
            ),
            "gate_status": gate_status,
            "depends_on": list(stage.depends_on),
            "blocking_dependency": None,
            "plan_id": plan.get("plan_id"),
            "expected_runs": expected,
            "completed_runs": int(plan_status.get("completed_runs") or 0),
            "succeeded_runs": succeeded,
            "failed_runs": int(plan_status.get("failed_runs") or 0),
            "claimed_runs": int(plan_status.get("claimed_runs") or 0),
            "pending_runs": int(plan_status.get("pending_runs") or 0),
            "success_ratio": round(success_ratio, 6) if expected else None,
            "min_success_ratio": stage.min_success_ratio,
        }
        statuses.append(record)
        by_stage[stage.id] = record
    return statuses


def _pipeline_summary(stage_statuses: list[dict[str, object]], *, scheduled_count: int) -> dict[str, object]:
    return {
        "stage_count": len(stage_statuses),
        "planned_stages": sum(1 for item in stage_statuses if item.get("plan_id")),
        "ready_stages": sum(1 for item in stage_statuses if item.get("stage_status") == "ready"),
        "waiting_stages": sum(1 for item in stage_statuses if item.get("stage_status") == "waiting"),
        "blocked_stages": sum(1 for item in stage_statuses if item.get("stage_status") == "blocked"),
        "passed_stages": sum(1 for item in stage_statuses if item.get("stage_status") == "passed"),
        "failed_stages": sum(1 for item in stage_statuses if item.get("stage_status") == "failed"),
        "scheduled_now": scheduled_count,
        "expected_runs": sum(int(item.get("expected_runs") or 0) for item in stage_statuses),
        "completed_runs": sum(int(item.get("completed_runs") or 0) for item in stage_statuses),
        "pending_runs": sum(int(item.get("pending_runs") or 0) for item in stage_statuses),
        "claimed_runs": sum(int(item.get("claimed_runs") or 0) for item in stage_statuses),
    }


def _pipeline_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("failed_stages") or 0) or int(summary.get("blocked_stages") or 0):
        return "blocked"
    if int(summary.get("passed_stages") or 0) == int(summary.get("stage_count") or 0):
        return "complete"
    if int(summary.get("scheduled_now") or 0):
        return "scheduled"
    if int(summary.get("ready_stages") or 0):
        return "ready"
    return "running"


def _pipeline_advance_status(summary: Mapping[str, object], *, scheduled_count: int) -> str:
    if scheduled_count:
        return "advanced"
    return _pipeline_status(summary)


def _pipeline_recommendations(status: str, summary: Mapping[str, object]) -> list[str]:
    if status in {"scheduled", "advanced"}:
        return ["Dispatch pipeline stage plan runs, log outcomes, then run agent-pipeline-advance."]
    if status == "ready":
        return ["Run agent-pipeline-advance to schedule dependency-unblocked stages."]
    if status == "blocked":
        return ["Inspect failed dependency stages, recover or retry runs, then advance the pipeline again."]
    if status == "complete":
        return ["Run agent-leaderboard, agent-config, or agent-promote using the completed pipeline evidence."]
    if int(summary.get("claimed_runs") or 0):
        return ["Monitor active claims and log stage outcomes before their TTL expires."]
    return ["Finish current stage outcomes, then run agent-pipeline-advance."]


def _load_pipeline_record(vault: Path, pipeline_id: str) -> tuple[Path, dict[str, object]]:
    safe_pipeline_id = _safe_run_id(pipeline_id)
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent pipelines have been recorded")
    matches = sorted(root.glob(f"*/pipelines/{safe_pipeline_id}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent pipeline not found: {safe_pipeline_id}")
    if len(matches) > 1:
        raise ValueError(f"Agent pipeline id is ambiguous: {safe_pipeline_id}")
    record = _read_json_object(matches[0])
    if record.get("schema") != AGENT_PIPELINE_SCHEMA:
        raise ValueError(f"Agent pipeline has invalid schema: {safe_pipeline_id}")
    return matches[0], record


def _arena_variant_pairs(spec: ExperimentSpec) -> list[tuple[ModelVariant, ModelVariant]]:
    variants = list(spec.variants)
    return [
        (left, right)
        for index, left in enumerate(variants)
        for right in variants[index + 1 :]
    ]


def _arena_pair_id(left_variant_id: str, right_variant_id: str) -> str:
    left, right = sorted((left_variant_id, right_variant_id))
    return _safe_text_label(
        f"pair-{slugify(left, fallback='left')}-vs-{slugify(right, fallback='right')}",
        field="arena pair id",
        max_length=120,
    )


def _arena_match_id(pair_id: str, lane_id: str, replica: int) -> str:
    return _safe_text_label(
        f"match-{slugify(pair_id, fallback='pair')}-{slugify(lane_id, fallback='lane')}-{replica:03d}",
        field="arena match id",
        max_length=140,
    )


def _arena_plan_payload(
    spec: ExperimentSpec,
    *,
    generated_at: str,
    plan_id: str,
    arena_id: str,
    subject_hash: str,
    prompt: Mapping[str, object],
    lanes: tuple[AgentLane, ...],
    run_records: list[dict[str, object]],
    match_records: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "schema": AGENT_PLAN_SCHEMA,
        "plan_id": plan_id,
        "generated_at": generated_at,
        "experiment": {
            "name": spec.name,
            "slug": spec.slug,
            "config_hash": _hash_json(spec.as_dict()),
            "description": spec.description,
            "primary_metric": spec.primary_metric.as_dict(),
            "rubric": spec.rubric.as_dict(),
            "traffic_salt": spec.traffic_salt,
            "guardrails": list(spec.guardrails),
            "min_trials_per_variant": spec.min_trials_per_variant,
        },
        "parallel": {
            "strategy": "arena-round-robin",
            "merge_strategy": "arena-head-to-head",
            "replicas": max(
                [int(item.get("replica") or 0) for item in run_records] or [0]
            ),
            "lane_count": len(lanes),
            "variant_count": len({str(item.get("variant_id")) for item in run_records}),
            "run_count": len(run_records),
            "lanes": [item.as_dict() for item in lanes],
            "subject_hash": subject_hash,
        },
        "arena": {
            "arena_id": arena_id,
            "strategy": "round-robin-head-to-head",
            "match_count": len(match_records),
            "matches": match_records,
        },
        "variants": [item.as_dict() for item in spec.variants],
        "prompt": dict(prompt),
        "runs": run_records,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output"],
        },
    }


def _arena_recommendations(arena_status: str, summary: Mapping[str, object]) -> list[str]:
    if arena_status == "no-runs":
        return ["No arena matches were scheduled; raise --max-runs or reduce variants, lanes, or replicas."]
    if arena_status == "scheduled-partial":
        return [
            f"Dispatch the {int(summary.get('scheduled_runs') or 0)} scheduled arena run(s), then rerun agent-arena for the remaining pairs."
        ]
    return ["Dispatch arena work packets, log metadata-only outcomes, then run agent-arena-report."]


def _load_arena_record(vault: Path, arena_id: str) -> tuple[Path, dict[str, object]]:
    arena = _safe_run_id(arena_id)
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent arenas have been recorded")
    matches = sorted(root.glob(f"*/arenas/{arena}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent arena not found: {arena}")
    if len(matches) > 1:
        raise ValueError(f"Agent arena id is ambiguous: {arena}")
    record = _read_json_object(matches[0])
    if record.get("schema") != AGENT_ARENA_SCHEMA:
        raise ValueError(f"Agent arena has invalid schema: {arena}")
    return matches[0], record


def _judge_panel_targets(
    root: Path,
    source_plan: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    include_pending: bool,
) -> list[dict[str, object]]:
    targets: list[dict[str, object]] = []
    for run in _effective_plan_runs(root, source_plan):
        run_id = str(run.get("run_id") or "")
        if not run_id:
            continue
        outcome = outcomes_by_run.get(run_id)
        if outcome is None and not include_pending:
            continue
        targets.append(
            {
                "run_id": run_id,
                "variant_id": slugify(str(run.get("variant_id") or "variant"), fallback="variant"),
                "lane_id": run.get("lane_id"),
                "role": run.get("role"),
                "replica": run.get("replica"),
            }
        )
    return targets


def _judge_panel_variants(
    spec: ExperimentSpec,
    requested: tuple[str, ...] | None,
) -> tuple[ModelVariant, ...]:
    if not requested:
        return spec.variants
    seen: set[str] = set()
    variants: list[ModelVariant] = []
    for item in requested:
        variant_id = _safe_variant_id(item, spec=spec, fallback=item)
        if variant_id in seen:
            continue
        seen.add(variant_id)
        variants.extend(variant for variant in spec.variants if variant.id == variant_id)
    if not variants:
        raise ValueError("judge panel requires at least one judge variant")
    return tuple(variants)


def _judge_panel_requested_runs(
    targets: list[dict[str, object]],
    *,
    judges: tuple[ModelVariant, ...],
    replicas: int,
    include_self_judges: bool,
) -> int:
    total = 0
    for target in targets:
        target_variant_id = str(target.get("variant_id") or "")
        total += sum(
            replicas
            for judge in judges
            if include_self_judges or judge.id != target_variant_id
        )
    return total


def _judge_panel_plan_payload(
    spec: ExperimentSpec,
    *,
    generated_at: str,
    plan_id: str,
    panel_id: str,
    source_plan_id: str,
    source_plan_path: str,
    prompt: Mapping[str, object],
    metric: MetricSpec,
    run_records: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "schema": AGENT_PLAN_SCHEMA,
        "plan_id": plan_id,
        "generated_at": generated_at,
        "experiment": {
            "name": spec.name,
            "slug": spec.slug,
            "config_hash": _hash_json(spec.as_dict()),
            "description": spec.description,
            "primary_metric": spec.primary_metric.as_dict(),
            "rubric": spec.rubric.as_dict(),
            "traffic_salt": spec.traffic_salt,
            "guardrails": list(spec.guardrails),
            "min_trials_per_variant": spec.min_trials_per_variant,
        },
        "parallel": {
            "strategy": "judge-panel",
            "merge_strategy": "judge-panel",
            "replicas": max([int(item.get("replica") or 0) for item in run_records] or [0]),
            "lane_count": 1,
            "variant_count": len({str(item.get("variant_id")) for item in run_records}),
            "run_count": len(run_records),
            "lanes": [{"id": "judge", "role": "judge"}],
            "subject_hash": _hash_text(f"judge-panel\0{panel_id}"),
        },
        "judge_panel": {
            "panel_id": panel_id,
            "source_plan_id": source_plan_id,
            "source_plan_path": source_plan_path,
            "metric": metric.as_dict(),
        },
        "variants": [item.as_dict() for item in spec.variants],
        "prompt": dict(prompt),
        "runs": run_records,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output"],
        },
    }


def _judge_panel_recommendations(
    panel_status: str,
    summary: Mapping[str, object],
) -> list[str]:
    if int(summary.get("target_count") or 0) == 0:
        return ["No completed target runs were available; log source plan outcomes or pass --include-pending-targets."]
    if panel_status == "no-runs":
        return ["No judge runs were scheduled; add judge variants or allow self-judges for single-variant target sets."]
    if panel_status == "scheduled-partial":
        return [f"Dispatch the {int(summary.get('scheduled_runs') or 0)} scheduled judge run(s), then rerun agent-judge-panel for remaining targets."]
    return ["Dispatch judge work packets, log judge_score outcomes, then run agent-judge-report."]


def _load_judge_panel_record(vault: Path, panel_id: str) -> tuple[Path, dict[str, object]]:
    panel = _safe_run_id(panel_id)
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent judge panels have been recorded")
    matches = sorted(root.glob(f"*/judge-panels/{panel}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent judge panel not found: {panel}")
    if len(matches) > 1:
        raise ValueError(f"Agent judge panel id is ambiguous: {panel}")
    record = _read_json_object(matches[0])
    if record.get("schema") != AGENT_JUDGE_PANEL_SCHEMA:
        raise ValueError(f"Agent judge panel has invalid schema: {panel}")
    return matches[0], record


def _judge_panel_target_summaries(
    panel: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> list[dict[str, object]]:
    targets = panel.get("targets") if isinstance(panel.get("targets"), list) else []
    summaries: list[dict[str, object]] = []
    for target in targets:
        if not isinstance(target, dict):
            continue
        judge_runs = target.get("judge_runs") if isinstance(target.get("judge_runs"), list) else []
        judgements = [
            _judge_panel_judgement(run_ref, outcomes_by_run=outcomes_by_run, metric=metric)
            for run_ref in judge_runs
            if isinstance(run_ref, dict)
        ]
        scores = [
            float(item["score"])
            for item in judgements
            if isinstance(item.get("score"), (int, float))
        ]
        mean = sum(scores) / len(scores) if scores else None
        stddev = _sample_stddev(scores, mean=mean) if mean is not None else None
        summaries.append(
            {
                "target_run_id": target.get("target_run_id"),
                "target_variant_id": target.get("target_variant_id"),
                "source_lane_id": target.get("source_lane_id"),
                "outcome_id": target.get("outcome_id"),
                "outcome_status": target.get("outcome_status"),
                "judge_run_count": len(judge_runs),
                "completed_judgements": len(scores),
                "score_mean": round(mean, 6) if mean is not None else None,
                "score_stddev": round(stddev, 6) if stddev is not None else None,
                "score_stderr": (
                    round(stddev / math.sqrt(len(scores)), 6)
                    if stddev is not None and scores
                    else None
                ),
                "score_ci95": _confidence_interval(
                    round(mean, 6) if mean is not None else None,
                    round(stddev / math.sqrt(len(scores)), 6)
                    if stddev is not None and scores
                    else None,
                ),
                "judgements": judgements,
                "status": _judge_panel_target_status(len(scores), len(judge_runs)),
            }
        )
    return summaries


def _judge_panel_judgement(
    run_ref: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> dict[str, object]:
    run_id = str(run_ref.get("run_id") or "")
    outcome = outcomes_by_run.get(run_id)
    score = None
    status = "pending"
    outcome_id = None
    if outcome is not None:
        status = str(outcome.get("status") or "unknown")
        outcome_id = outcome.get("outcome_id")
        metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), dict) else {}
        value = metrics.get(metric.name) if isinstance(metrics, dict) else None
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            score = round(float(value), 6)
    return {
        "run_id": run_id or None,
        "judge_variant_id": run_ref.get("judge_variant_id"),
        "replica": run_ref.get("replica"),
        "status": status,
        "outcome_id": outcome_id,
        "score": score,
    }


def _judge_panel_target_status(completed: int, expected: int) -> str:
    if expected == 0:
        return "no-judges"
    if completed == 0:
        return "no-outcomes"
    if completed == expected:
        return "complete"
    return "partial"


def _judge_panel_variant_summaries(
    spec: ExperimentSpec,
    target_summaries: list[dict[str, object]],
    *,
    metric: MetricSpec,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for variant in spec.variants:
        targets = [
            item for item in target_summaries if item.get("target_variant_id") == variant.id
        ]
        scores = [
            float(item["score_mean"])
            for item in targets
            if isinstance(item.get("score_mean"), (int, float))
        ]
        mean = sum(scores) / len(scores) if scores else None
        rows.append(
            {
                "rank": 0,
                "variant_id": variant.id,
                "provider": variant.provider,
                "model": variant.model,
                "target_count": len(targets),
                "judged_target_count": len(scores),
                "score_mean": round(mean, 6) if mean is not None else None,
                "completed_judgements": sum(int(item.get("completed_judgements") or 0) for item in targets),
            }
        )
    rows.sort(
        key=lambda item: (
            _metric_sort_value(item.get("score_mean"), metric=metric),
            -int(item.get("judged_target_count") or 0),
            str(item.get("variant_id") or ""),
        )
    )
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows


def _judge_panel_judge_summaries(
    panel: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> list[dict[str, object]]:
    runs = panel.get("runs") if isinstance(panel.get("runs"), list) else []
    by_judge: dict[str, list[dict[str, object]]] = {}
    for run in runs:
        if not isinstance(run, dict):
            continue
        judge_variant_id = str(run.get("judge_variant_id") or run.get("variant_id") or "")
        by_judge.setdefault(judge_variant_id, []).append(run)
    summaries: list[dict[str, object]] = []
    for judge_variant_id, run_refs in sorted(by_judge.items()):
        judgements = [
            _judge_panel_judgement(run_ref, outcomes_by_run=outcomes_by_run, metric=metric)
            for run_ref in run_refs
        ]
        scores = [
            float(item["score"])
            for item in judgements
            if isinstance(item.get("score"), (int, float))
        ]
        mean = sum(scores) / len(scores) if scores else None
        summaries.append(
            {
                "judge_variant_id": judge_variant_id,
                "judge_run_count": len(run_refs),
                "completed_judgements": len(scores),
                "score_mean": round(mean, 6) if mean is not None else None,
            }
        )
    return summaries


def _metric_sort_value(value: object, *, metric: MetricSpec) -> float:
    if not isinstance(value, (int, float)):
        return math.inf
    number = float(value)
    return -number if metric.direction == "maximize" else number


def _judge_panel_winner_target(
    target_summaries: list[dict[str, object]],
    *,
    metric: MetricSpec,
) -> dict[str, object] | None:
    candidates = [
        item for item in target_summaries if isinstance(item.get("score_mean"), (int, float))
    ]
    if not candidates:
        return None
    return sorted(
        candidates,
        key=lambda item: (
            _metric_sort_value(item.get("score_mean"), metric=metric),
            str(item.get("target_run_id") or ""),
        ),
    )[0]


def _judge_panel_winner_variant(
    variant_summaries: list[dict[str, object]],
    *,
    metric: MetricSpec,
) -> str | None:
    candidates = [
        item for item in variant_summaries if isinstance(item.get("score_mean"), (int, float))
    ]
    if not candidates:
        return None
    return str(
        sorted(
            candidates,
            key=lambda item: (
                _metric_sort_value(item.get("score_mean"), metric=metric),
                str(item.get("variant_id") or ""),
            ),
        )[0].get("variant_id")
    )


def _judge_panel_report_summary(
    panel: Mapping[str, object],
    target_summaries: list[dict[str, object]],
    *,
    min_completed_ratio: float,
) -> dict[str, object]:
    runs = panel.get("runs") if isinstance(panel.get("runs"), list) else []
    expected = len(runs)
    completed = sum(int(item.get("completed_judgements") or 0) for item in target_summaries)
    complete_targets = sum(1 for item in target_summaries if item.get("status") == "complete")
    completion_ratio = completed / expected if expected else 0.0
    return {
        "target_count": len(target_summaries),
        "complete_targets": complete_targets,
        "judge_run_count": expected,
        "completed_judgements": completed,
        "completion_ratio": round(completion_ratio, 6),
        "min_completed_ratio": min_completed_ratio,
        "passes_completion_floor": completion_ratio >= min_completed_ratio if expected else False,
    }


def _judge_panel_report_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("completed_judgements") or 0) == 0:
        return "no-outcomes"
    if bool(summary.get("passes_completion_floor")):
        return "complete"
    return "partial"


def _judge_panel_report_recommendations(
    summary: Mapping[str, object],
    *,
    winner_variant_id: str | None,
) -> list[str]:
    recommendations: list[str] = []
    if winner_variant_id:
        recommendations.append(f"Use judge-panel winner {winner_variant_id} as review evidence before promotion.")
    else:
        recommendations.append("Complete judge panel outcomes before using this report as review evidence.")
    if not bool(summary.get("passes_completion_floor")):
        recommendations.append("Dispatch or recover missing judge runs, then rerun agent-judge-report.")
    return recommendations


def _arena_report_matches(
    arena: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> list[dict[str, object]]:
    raw_matches = arena.get("matches") if isinstance(arena.get("matches"), list) else []
    results: list[dict[str, object]] = []
    for raw_match in raw_matches:
        if not isinstance(raw_match, dict):
            continue
        runs = raw_match.get("runs") if isinstance(raw_match.get("runs"), list) else []
        run_results = [
            _arena_report_run_result(run_ref, outcomes_by_run=outcomes_by_run, metric=metric)
            for run_ref in runs
            if isinstance(run_ref, dict)
        ]
        if len(run_results) < 2:
            run_results.extend(
                {
                    "run_id": None,
                    "variant_id": None,
                    "arena_role": "missing",
                    "status": "missing-run",
                    "outcome_id": None,
                    "metric": None,
                }
                for _ in range(2 - len(run_results))
            )
        left, right = run_results[0], run_results[1]
        winner = _arena_match_winner(left, right, metric=metric)
        metric_delta = None
        directional_delta = None
        if isinstance(left.get("metric"), (int, float)) and isinstance(right.get("metric"), (int, float)):
            metric_delta = round(float(left["metric"]) - float(right["metric"]), 6)
            directional_delta = (
                metric_delta
                if metric.direction == "maximize"
                else round(-metric_delta, 6)
            )
        results.append(
            {
                "match_id": raw_match.get("match_id"),
                "pair_id": raw_match.get("pair_id"),
                "block_id": raw_match.get("block_id"),
                "lane_id": raw_match.get("lane_id"),
                "replica": raw_match.get("replica"),
                "variant_a_id": left.get("variant_id"),
                "variant_b_id": right.get("variant_id"),
                "winner_variant_id": winner,
                "match_status": _arena_match_status(left, right),
                "metric_delta": metric_delta,
                "directional_delta": directional_delta,
                "runs": run_results[:2],
            }
        )
    return results


def _arena_report_run_result(
    run_ref: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> dict[str, object]:
    run_id = str(run_ref.get("run_id") or "")
    variant_id = slugify(str(run_ref.get("variant_id") or "variant"), fallback="variant")
    outcome = outcomes_by_run.get(run_id)
    if outcome is None:
        return {
            "run_id": run_id or None,
            "variant_id": variant_id,
            "arena_role": str(run_ref.get("arena_role") or ""),
            "status": "pending",
            "outcome_id": None,
            "metric": None,
        }
    metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), dict) else {}
    value = metrics.get(metric.name) if isinstance(metrics, dict) else None
    metric_value = (
        round(float(value), 6)
        if isinstance(value, (int, float)) and math.isfinite(float(value))
        else None
    )
    return {
        "run_id": run_id or None,
        "variant_id": variant_id,
        "arena_role": str(run_ref.get("arena_role") or ""),
        "status": str(outcome.get("status") or "unknown"),
        "outcome_id": outcome.get("outcome_id"),
        "metric": metric_value,
    }


def _arena_match_status(
    left: Mapping[str, object],
    right: Mapping[str, object],
) -> str:
    if isinstance(left.get("metric"), (int, float)) and isinstance(right.get("metric"), (int, float)):
        return "complete"
    statuses = {str(left.get("status") or ""), str(right.get("status") or "")}
    if statuses <= {"pending", "missing-run", ""}:
        return "no-outcomes"
    return "partial"


def _arena_match_winner(
    left: Mapping[str, object],
    right: Mapping[str, object],
    *,
    metric: MetricSpec,
) -> str | None:
    left_metric = left.get("metric")
    right_metric = right.get("metric")
    if not isinstance(left_metric, (int, float)) or not isinstance(right_metric, (int, float)):
        return None
    if float(left_metric) == float(right_metric):
        return None
    left_wins = (
        float(left_metric) > float(right_metric)
        if metric.direction == "maximize"
        else float(left_metric) < float(right_metric)
    )
    return str(left.get("variant_id") if left_wins else right.get("variant_id"))


def _arena_report_pairwise(
    spec: ExperimentSpec,
    matches: list[dict[str, object]],
) -> list[dict[str, object]]:
    variant_ids = {variant.id for variant in spec.variants}
    pair_order = {
        _arena_pair_id(left.id, right.id): (left.id, right.id)
        for left, right in _arena_variant_pairs(spec)
    }
    rows: list[dict[str, object]] = []
    for pair_id, (left_id, right_id) in sorted(pair_order.items()):
        pair_matches = [
            match
            for match in matches
            if str(match.get("pair_id") or "") == pair_id
            and match.get("variant_a_id") in variant_ids
            and match.get("variant_b_id") in variant_ids
        ]
        completed = [match for match in pair_matches if match.get("match_status") == "complete"]
        wins_left = sum(1 for match in completed if match.get("winner_variant_id") == left_id)
        wins_right = sum(1 for match in completed if match.get("winner_variant_id") == right_id)
        ties = sum(1 for match in completed if match.get("winner_variant_id") is None)
        deltas: list[float] = []
        for match in completed:
            runs = match.get("runs") if isinstance(match.get("runs"), list) else []
            metrics = {
                str(run.get("variant_id")): run.get("metric")
                for run in runs
                if isinstance(run, dict) and isinstance(run.get("metric"), (int, float))
            }
            left_metric = metrics.get(left_id)
            right_metric = metrics.get(right_id)
            if isinstance(left_metric, (int, float)) and isinstance(right_metric, (int, float)):
                raw_delta = float(left_metric) - float(right_metric)
                deltas.append(raw_delta if spec.primary_metric.direction == "maximize" else -raw_delta)
        mean = sum(deltas) / len(deltas) if deltas else None
        stddev = _sample_stddev(deltas, mean=mean) if mean is not None else None
        stderr = stddev / math.sqrt(len(deltas)) if stddev is not None and deltas else None
        ci = _confidence_interval(mean, stderr)
        rows.append(
            {
                "pair_id": pair_id,
                "left_variant_id": left_id,
                "right_variant_id": right_id,
                "scheduled_matches": len(pair_matches),
                "completed_matches": len(completed),
                "left_wins": wins_left,
                "right_wins": wins_right,
                "ties": ties,
                "mean_directional_delta_left": round(mean, 6) if mean is not None else None,
                "delta_ci95": ci,
                "winner_variant_id": (
                    left_id
                    if wins_left > wins_right
                    else right_id
                    if wins_right > wins_left
                    else None
                ),
                "status": _arena_pair_status(wins_left, wins_right, ties, len(completed)),
                "match_ids": [
                    str(match.get("match_id"))
                    for match in completed
                    if isinstance(match.get("match_id"), str)
                ],
            }
        )
    return rows


def _arena_pair_status(left_wins: int, right_wins: int, ties: int, completed: int) -> str:
    if completed == 0:
        return "insufficient-data"
    if left_wins > right_wins:
        return "left-leading"
    if right_wins > left_wins:
        return "right-leading"
    if ties == completed:
        return "tied"
    return "split"


def _arena_report_variant_summaries(
    spec: ExperimentSpec,
    matches: list[dict[str, object]],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> list[dict[str, object]]:
    arena_run_ids = {
        str(run.get("run_id"))
        for match in matches
        for run in (match.get("runs") if isinstance(match.get("runs"), list) else [])
        if isinstance(run, dict) and isinstance(run.get("run_id"), str)
    }
    arena_outcomes = [
        outcome
        for run_id, outcome in outcomes_by_run.items()
        if run_id in arena_run_ids
    ]
    usage_by_variant = {
        variant.id: _usage_summary(
            [outcome for outcome in arena_outcomes if _outcome_variant_id(outcome) == variant.id]
        )
        for variant in spec.variants
    }
    rows: list[dict[str, object]] = []
    for variant in spec.variants:
        scheduled = [
            match
            for match in matches
            if variant.id
            in {
                str(run.get("variant_id"))
                for run in (match.get("runs") if isinstance(match.get("runs"), list) else [])
                if isinstance(run, dict)
            }
        ]
        completed = [match for match in scheduled if match.get("match_status") == "complete"]
        wins = sum(1 for match in completed if match.get("winner_variant_id") == variant.id)
        ties = sum(1 for match in completed if match.get("winner_variant_id") is None)
        losses = len(completed) - wins - ties
        values = [
            float(run["metric"])
            for match in completed
            for run in (match.get("runs") if isinstance(match.get("runs"), list) else [])
            if isinstance(run, dict)
            and run.get("variant_id") == variant.id
            and isinstance(run.get("metric"), (int, float))
        ]
        mean = sum(values) / len(values) if values else None
        score = wins + (0.5 * ties)
        row: dict[str, object] = {
            "rank": 0,
            "variant_id": variant.id,
            "provider": variant.provider,
            "model": variant.model,
            "scheduled_matches": len(scheduled),
            "completed_matches": len(completed),
            "wins": wins,
            "losses": losses,
            "ties": ties,
            "arena_points": round(score, 6),
            "win_rate": round(score / len(completed), 6) if completed else None,
            "metric_count": len(values),
            "metric_mean": round(mean, 6) if mean is not None else None,
            "arena_rating": round(1000 + (32 * (wins - losses)) + (8 * ties), 6),
        }
        usage = usage_by_variant.get(variant.id, {})
        if usage:
            row["usage"] = usage
        rows.append(row)
    reverse_metric = metric.direction == "maximize"
    rows.sort(
        key=lambda item: (
            -float(item.get("arena_points") or 0.0),
            -float(item.get("win_rate") or 0.0),
            (
                -float(item.get("metric_mean") or 0.0)
                if reverse_metric
                else float(item.get("metric_mean") or 0.0)
            ),
            str(item.get("variant_id") or ""),
        )
    )
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows


def _arena_report_winner(
    spec: ExperimentSpec,
    variant_summaries: list[dict[str, object]],
) -> str | None:
    del spec
    if not variant_summaries:
        return None
    leader = variant_summaries[0]
    if int(leader.get("completed_matches") or 0) == 0:
        return None
    return str(leader.get("variant_id"))


def _arena_report_summary(
    arena: Mapping[str, object],
    matches: list[dict[str, object]],
    *,
    min_completed_ratio: float,
) -> dict[str, object]:
    complete_matches = sum(1 for match in matches if match.get("match_status") == "complete")
    partial_matches = sum(1 for match in matches if match.get("match_status") == "partial")
    scheduled_matches = len(matches)
    raw_runs = arena.get("runs") if isinstance(arena.get("runs"), list) else []
    completed_run_ids = {
        str(run.get("run_id"))
        for match in matches
        for run in (match.get("runs") if isinstance(match.get("runs"), list) else [])
        if isinstance(run, dict) and isinstance(run.get("outcome_id"), str)
    }
    completion_ratio = complete_matches / scheduled_matches if scheduled_matches else 0.0
    return {
        "scheduled_matches": scheduled_matches,
        "complete_matches": complete_matches,
        "partial_matches": partial_matches,
        "scheduled_runs": len(raw_runs),
        "completed_runs": len(completed_run_ids),
        "variant_count": int((arena.get("summary") if isinstance(arena.get("summary"), dict) else {}).get("variant_count") or 0),
        "pair_count": int((arena.get("summary") if isinstance(arena.get("summary"), dict) else {}).get("pair_count") or 0),
        "completion_ratio": round(completion_ratio, 6),
        "min_completed_ratio": min_completed_ratio,
        "passes_completion_floor": completion_ratio >= min_completed_ratio if scheduled_matches else False,
    }


def _arena_report_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("complete_matches") or 0) == 0:
        return "no-outcomes"
    if bool(summary.get("passes_completion_floor")):
        return "complete"
    return "partial"


def _arena_report_recommendations(
    summary: Mapping[str, object],
    variant_summaries: list[dict[str, object]],
    *,
    winner_variant_id: str | None,
) -> list[str]:
    recommendations: list[str] = []
    if not winner_variant_id:
        recommendations.append("Complete arena match outcomes before declaring an arena champion.")
    else:
        recommendations.append(f"Review leaderboard and promotion controls for arena champion {winner_variant_id}.")
    if not bool(summary.get("passes_completion_floor")):
        recommendations.append("Finish or recover missing arena matches before using this report as promotion evidence.")
    under_sampled = [
        str(item.get("variant_id"))
        for item in variant_summaries
        if int(item.get("completed_matches") or 0) == 0
    ]
    if under_sampled:
        recommendations.append("Collect arena outcomes for unsampled variant(s): " + ", ".join(under_sampled) + ".")
    return recommendations


def _experiment_roots(vault: Path, *, experiment: str | None) -> list[Path]:
    agent_root = safe_child(vault, "agent-runs")
    if experiment:
        root = safe_child(agent_root, slugify(experiment, fallback="agent-experiment"))
        if not root.exists():
            raise FileNotFoundError(f"Agent experiment does not exist: {root.name}")
        return [root]
    if not agent_root.exists():
        return []
    roots = []
    for root in sorted(agent_root.iterdir()):
        if root.name.startswith("_") or not root.is_dir() or root.is_symlink():
            continue
        if any((root / name).is_dir() for name in ("runs", "plans", "suites", "pipelines", "outcomes", "merges", "holds", "quarantines", "circuits", "mix", "snapshots")):
            roots.append(root)
    return roots


def _experiment_status(vault: Path, root: Path) -> dict[str, object]:
    runs = _load_run_records(root)
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    suites = _load_schema_records(root, "suites", AGENT_SUITE_SCHEMA)
    suite_reports = _load_schema_records(root, "suite-reports", AGENT_SUITE_REPORT_SCHEMA)
    arenas = _load_schema_records(root, "arenas", AGENT_ARENA_SCHEMA)
    arena_reports = _load_schema_records(root, "arena-reports", AGENT_ARENA_REPORT_SCHEMA)
    judge_panels = _load_schema_records(root, "judge-panels", AGENT_JUDGE_PANEL_SCHEMA)
    judge_reports = _load_schema_records(root, "judge-panel-reports", AGENT_JUDGE_PANEL_REPORT_SCHEMA)
    pipelines = _load_schema_records(root, "pipelines", AGENT_PIPELINE_SCHEMA)
    pipeline_advances = _load_schema_records(root, "pipeline-advances", AGENT_PIPELINE_ADVANCE_SCHEMA)
    budget_reports = _budget_reports_for_experiment(vault, root.name)
    dashboard_reports = _dashboard_reports_for_experiment(vault, root.name)
    orchestration_reports = _orchestration_reports_for_experiment(vault, root.name)
    raw_outcomes = _load_outcome_records(root)
    merges = _load_schema_records(root, "merges", AGENT_MERGE_SCHEMA)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    dispatches = _load_schema_records(root, "dispatches", AGENT_DISPATCH_SCHEMA)
    holds = _load_schema_records(root, "holds", AGENT_HOLD_SCHEMA)
    quarantines = _load_schema_records(root, "quarantines", AGENT_QUARANTINE_SCHEMA)
    circuits = _load_schema_records(root, "circuits", AGENT_CIRCUIT_SCHEMA)
    gates = _load_schema_records(root, "gates", AGENT_GATE_SCHEMA)
    improvements = _load_schema_records(root, "improvements", AGENT_IMPROVEMENT_SCHEMA)
    memories = _load_schema_records(root, "memories", AGENT_MEMORY_SCHEMA)
    curricula = _load_schema_records(root, "curricula", AGENT_CURRICULUM_SCHEMA)
    allocations = _load_schema_records(root, "allocations", AGENT_ALLOCATION_SCHEMA)
    routes = _load_schema_records(root, "routes", AGENT_ROUTE_SCHEMA)
    readiness = _load_schema_records(root, "readiness", AGENT_READINESS_SCHEMA)
    rollouts = _load_schema_records(root, "rollouts", AGENT_ROLLOUT_SCHEMA)
    rollout_checks = _load_schema_records(root, "rollout-checks", AGENT_ROLLOUT_CHECK_SCHEMA)
    evolutions = _load_schema_records(root, "evolutions", AGENT_EVOLVE_SCHEMA)
    power_reports = _load_schema_records(root, "power", AGENT_POWER_SCHEMA)
    schedules = _load_schema_records(root, "schedules", AGENT_SCHEDULE_SCHEMA)
    schedule_reports = _load_schema_records(root, "schedule-reports", AGENT_SCHEDULE_REPORT_SCHEMA)
    leaderboards = _load_schema_records(root, "leaderboards", AGENT_LEADERBOARD_SCHEMA)
    config_proposals = _load_schema_records(root, "config-proposals", AGENT_CONFIG_PROPOSAL_SCHEMA)
    mix_reports = _load_schema_records(root, "mix", AGENT_MIX_SCHEMA)
    snapshots = _load_schema_records(root, "snapshots", AGENT_SNAPSHOT_SCHEMA)
    promotions = _load_schema_records(root, "promotions", AGENT_PROMOTION_SCHEMA)
    comparisons = _load_schema_records(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    decisions = _load_schema_records(root, "decisions", AGENT_DECISION_SCHEMA)
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    balances = _load_schema_records(root, "balances", AGENT_BALANCE_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    retries = _load_schema_records(root, "retries", AGENT_RETRY_SCHEMA)
    scorecards = _load_schema_records(root, "scorecards", AGENT_SCORECARD_SCHEMA)
    work_packets = _load_schema_records(root, "work-packets", AGENT_WORK_PACKET_SCHEMA)
    adjudications = _load_schema_records(root, "adjudications", AGENT_ADJUDICATION_SCHEMA)
    latest_run = runs[-1] if runs else None
    spec = _spec_from_run(latest_run) if latest_run is not None else None
    outcomes_by_run = _latest_outcomes_by_run(raw_outcomes)
    outcomes = list(outcomes_by_run.values())
    now = _utc_now()
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
    active_holds = _active_agent_holds(root, scopes=("all",), now=now)
    active_quarantines = _active_agent_quarantines(root, now=now)
    plan_statuses = [
        _plan_status(
            plan,
            outcomes_by_run=outcomes_by_run,
            active_claims=active_claims,
            plan_runs=_effective_plan_runs(root, plan),
        )
        for plan in plans
    ]
    variant_summaries = _variant_summaries(spec, outcomes) if spec else []
    if len(outcomes) != len(raw_outcomes):
        # Usage accounts for every logged event, even when a later observation supersedes it.
        for summary in variant_summaries:
            usage = _usage_summary(
                [row for row in raw_outcomes if _outcome_variant_id(row) == summary["variant_id"]]
            )
            if usage:
                summary["usage"] = usage
    pending = sum(int(item["pending_runs"]) for item in plan_statuses)
    claimed = sum(int(item["claimed_runs"]) for item in plan_statuses)
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
    expired_claims = sum(
        1 for item in claims if _claim_is_expired(item, heartbeats_by_claim=heartbeats_by_claim, now=now)
    )
    failed = sum(1 for item in outcomes if item.get("status") == "failed")
    latest_merge = merges[-1] if merges else None
    latest_gate = gates[-1] if gates else None
    latest_allocation = allocations[-1] if allocations else None
    latest_readiness = readiness[-1] if readiness else None
    latest_rollout = rollouts[-1] if rollouts else None
    latest_rollout_check = rollout_checks[-1] if rollout_checks else None
    latest_evolution = evolutions[-1] if evolutions else None
    latest_power = power_reports[-1] if power_reports else None
    latest_arena = arenas[-1] if arenas else None
    latest_arena_report = arena_reports[-1] if arena_reports else None
    latest_judge_panel = judge_panels[-1] if judge_panels else None
    latest_judge_report = judge_reports[-1] if judge_reports else None
    latest_pipeline = pipelines[-1] if pipelines else None
    latest_pipeline_advance = pipeline_advances[-1] if pipeline_advances else None
    latest_schedule = schedules[-1] if schedules else None
    latest_schedule_report = schedule_reports[-1] if schedule_reports else None
    latest_leaderboard = leaderboards[-1] if leaderboards else None
    latest_config_proposal = config_proposals[-1] if config_proposals else None
    latest_mix = mix_reports[-1] if mix_reports else None
    latest_snapshot = _latest_agent_snapshot(root)
    latest_curriculum = curricula[-1] if curricula else None
    latest_promotion = promotions[-1] if promotions else None
    latest_comparison = comparisons[-1] if comparisons else None
    latest_decision = decisions[-1] if decisions else None
    latest_drift = drift_reports[-1] if drift_reports else None
    latest_balance = (
        max(balances, key=lambda item: str(item.get("generated_at") or ""))
        if balances
        else None
    )
    latest_hold = holds[-1] if holds else None
    latest_quarantine = quarantines[-1] if quarantines else None
    latest_circuit = circuits[-1] if circuits else None
    latest_adjudication = adjudications[-1] if adjudications else None
    return {
        "experiment": root.name,
        "path": _relative_vault_path(vault, root),
        "run_count": len(runs),
        "plan_count": len(plans),
        "suite_count": len(suites),
        "suite_report_count": len(suite_reports),
        "arena_count": len(arenas),
        "arena_report_count": len(arena_reports),
        "judge_panel_count": len(judge_panels),
        "judge_report_count": len(judge_reports),
        "pipeline_count": len(pipelines),
        "pipeline_advance_count": len(pipeline_advances),
        "budget_report_count": len(budget_reports),
        "dashboard_report_count": len(dashboard_reports),
        "orchestration_report_count": len(orchestration_reports),
        "outcome_count": len(outcomes),
        "raw_outcome_count": len(raw_outcomes),
        "merge_count": len(merges),
        "claim_count": len(claims),
        "dispatch_count": len(dispatches),
        "hold_count": len(holds),
        "active_hold_count": len(active_holds),
        "quarantine_count": len(quarantines),
        "active_quarantine_count": len(active_quarantines),
        "circuit_count": len(circuits),
        "heartbeat_count": len(heartbeats),
        "retry_count": len(retries),
        "gate_count": len(gates),
        "failed_gates": sum(1 for item in gates if item.get("gate_status") == "fail"),
        "quorum_count": len(_load_schema_records(root, "quorums", AGENT_QUORUM_SCHEMA)),
        "improvement_count": len(improvements),
        "memory_count": len(memories),
        "curriculum_count": len(curricula),
        "allocation_count": len(allocations),
        "route_count": len(routes),
        "readiness_count": len(readiness),
        "rollout_count": len(rollouts),
        "rollout_check_count": len(rollout_checks),
        "evolution_count": len(evolutions),
        "power_count": len(power_reports),
        "latest_arena_status": latest_arena.get("arena_status") if latest_arena else None,
        "latest_arena_id": latest_arena.get("arena_id") if latest_arena else None,
        "latest_arena_report_status": (
            latest_arena_report.get("report_status") if latest_arena_report else None
        ),
        "latest_arena_report_id": (
            latest_arena_report.get("report_id") if latest_arena_report else None
        ),
        "latest_arena_winner": (
            latest_arena_report.get("winner_variant_id") if latest_arena_report else None
        ),
        "latest_judge_panel_status": (
            latest_judge_panel.get("panel_status") if latest_judge_panel else None
        ),
        "latest_judge_panel_id": (
            latest_judge_panel.get("panel_id") if latest_judge_panel else None
        ),
        "latest_judge_report_status": (
            latest_judge_report.get("report_status") if latest_judge_report else None
        ),
        "latest_judge_report_id": (
            latest_judge_report.get("report_id") if latest_judge_report else None
        ),
        "latest_judge_winner": (
            latest_judge_report.get("winner_variant_id") if latest_judge_report else None
        ),
        "latest_pipeline_status": (
            latest_pipeline.get("pipeline_status") if latest_pipeline else None
        ),
        "latest_pipeline_id": (
            latest_pipeline.get("pipeline_id") if latest_pipeline else None
        ),
        "latest_pipeline_advance_status": (
            latest_pipeline_advance.get("advance_status") if latest_pipeline_advance else None
        ),
        "latest_pipeline_advance_id": (
            latest_pipeline_advance.get("advance_id") if latest_pipeline_advance else None
        ),
        "schedule_count": len(schedules),
        "schedule_report_count": len(schedule_reports),
        "leaderboard_count": len(leaderboards),
        "config_proposal_count": len(config_proposals),
        "mix_count": len(mix_reports),
        "snapshot_count": len(snapshots),
        "promotion_count": len(promotions),
        "comparison_count": len(comparisons),
        "decision_count": len(decisions),
        "drift_count": len(drift_reports),
        "balance_count": len(balances),
        "scorecard_count": len(scorecards),
        "work_packet_count": len(work_packets),
        "adjudication_count": len(adjudications),
        "accepted_adjudications": sum(1 for item in adjudications if item.get("accepted") is True),
        "pending_plan_runs": pending,
        "claimed_plan_runs": claimed,
        "expired_claims": expired_claims,
        "failed_outcomes": failed,
        "latest_merge_status": latest_merge.get("merge_status") if latest_merge else None,
        "latest_merge_id": latest_merge.get("merge_id") if latest_merge else None,
        "latest_gate_status": latest_gate.get("gate_status") if latest_gate else None,
        "latest_gate_id": latest_gate.get("gate_id") if latest_gate else None,
        "latest_allocation_id": (
            latest_allocation.get("allocation_id") if latest_allocation else None
        ),
        "latest_allocation_winner": (
            latest_allocation.get("winner_variant_id") if latest_allocation else None
        ),
        "latest_readiness_status": (
            latest_readiness.get("readiness_status") if latest_readiness else None
        ),
        "latest_readiness_id": (
            latest_readiness.get("readiness_id") if latest_readiness else None
        ),
        "latest_rollout_status": (
            latest_rollout.get("rollout_status") if latest_rollout else None
        ),
        "latest_rollout_id": latest_rollout.get("rollout_id") if latest_rollout else None,
        "latest_rollout_check_decision": (
            latest_rollout_check.get("decision") if latest_rollout_check else None
        ),
        "latest_rollout_check_id": (
            latest_rollout_check.get("check_id") if latest_rollout_check else None
        ),
        "latest_evolve_status": (
            latest_evolution.get("evolve_status") if latest_evolution else None
        ),
        "latest_evolve_id": latest_evolution.get("evolve_id") if latest_evolution else None,
        "latest_power_status": (
            latest_power.get("power_status") if latest_power else None
        ),
        "latest_power_id": latest_power.get("power_id") if latest_power else None,
        "latest_schedule_status": (
            latest_schedule.get("schedule_status") if latest_schedule else None
        ),
        "latest_schedule_id": latest_schedule.get("schedule_id") if latest_schedule else None,
        "latest_schedule_report_status": (
            latest_schedule_report.get("report_status") if latest_schedule_report else None
        ),
        "latest_schedule_report_id": (
            latest_schedule_report.get("report_id") if latest_schedule_report else None
        ),
        "latest_leaderboard_status": (
            latest_leaderboard.get("leaderboard_status") if latest_leaderboard else None
        ),
        "latest_leaderboard_id": (
            latest_leaderboard.get("leaderboard_id") if latest_leaderboard else None
        ),
        "latest_leaderboard_winner": (
            latest_leaderboard.get("winner_variant_id") if latest_leaderboard else None
        ),
        "latest_config_status": (
            latest_config_proposal.get("config_status") if latest_config_proposal else None
        ),
        "latest_config_id": (
            latest_config_proposal.get("config_id") if latest_config_proposal else None
        ),
        "latest_mix_status": latest_mix.get("mix_status") if latest_mix else None,
        "latest_mix_id": latest_mix.get("mix_id") if latest_mix else None,
        "latest_snapshot_status": (
            latest_snapshot.get("snapshot_status") if latest_snapshot else None
        ),
        "latest_snapshot_id": latest_snapshot.get("snapshot_id") if latest_snapshot else None,
        "latest_snapshot_changed": latest_snapshot.get("changed") if latest_snapshot else None,
        "latest_curriculum_status": (
            latest_curriculum.get("curriculum_status") if latest_curriculum else None
        ),
        "latest_curriculum_id": (
            latest_curriculum.get("curriculum_id") if latest_curriculum else None
        ),
        "latest_curriculum_hard_cases": (
            (latest_curriculum.get("summary") if isinstance(latest_curriculum.get("summary"), dict) else {}).get("hard_case_count")
            if latest_curriculum
            else None
        ),
        "latest_promotion_status": (
            latest_promotion.get("promotion_status") if latest_promotion else None
        ),
        "latest_promotion_id": latest_promotion.get("promotion_id") if latest_promotion else None,
        "latest_comparison_id": (
            latest_comparison.get("comparison_id") if latest_comparison else None
        ),
        "latest_comparison_winner": (
            latest_comparison.get("winner_variant_id") if latest_comparison else None
        ),
        "latest_decision_status": (
            latest_decision.get("decision_status") if latest_decision else None
        ),
        "latest_decision": latest_decision.get("decision") if latest_decision else None,
        "latest_decision_id": latest_decision.get("decision_id") if latest_decision else None,
        "latest_decision_candidate": (
            latest_decision.get("candidate_variant_id") if latest_decision else None
        ),
        "latest_drift_status": latest_drift.get("drift_status") if latest_drift else None,
        "latest_drift_id": latest_drift.get("drift_id") if latest_drift else None,
        "latest_balance_status": (
            latest_balance.get("balance_status") if latest_balance else None
        ),
        "latest_balance_id": latest_balance.get("balance_id") if latest_balance else None,
        "latest_hold_status": latest_hold.get("hold_status") if latest_hold else None,
        "latest_hold_id": latest_hold.get("hold_id") if latest_hold else None,
        "latest_quarantine_status": (
            latest_quarantine.get("quarantine_status") if latest_quarantine else None
        ),
        "latest_quarantine_id": (
            latest_quarantine.get("quarantine_id") if latest_quarantine else None
        ),
        "latest_circuit_status": latest_circuit.get("circuit_status") if latest_circuit else None,
        "latest_circuit_id": latest_circuit.get("circuit_id") if latest_circuit else None,
        "latest_adjudication_status": (
            latest_adjudication.get("decision_status") if latest_adjudication else None
        ),
        "latest_adjudication_id": (
            latest_adjudication.get("adjudication_id") if latest_adjudication else None
        ),
        "primary_metric": spec.primary_metric.as_dict() if spec else None,
        "variant_summaries": variant_summaries,
        "plans": plan_statuses,
    }


def _agent_scope_summary(
    experiments: list[dict[str, object]],
    *,
    budget_report_count: int,
    capacity_report_count: int,
    slo_report_count: int,
    dashboard_report_count: int,
    ingest_report_count: int,
    orchestration_report_count: int,
    recovery_report_count: int,
    cycle_report_count: int,
    loop_report_count: int,
) -> dict[str, object]:
    return {
        "experiments": len(experiments),
        "runs": sum(int(item["run_count"]) for item in experiments),
        "plans": sum(int(item["plan_count"]) for item in experiments),
        "suites": sum(int(item["suite_count"]) for item in experiments),
        "suite_reports": sum(int(item["suite_report_count"]) for item in experiments),
        "arenas": sum(int(item["arena_count"]) for item in experiments),
        "arena_reports": sum(int(item["arena_report_count"]) for item in experiments),
        "judge_panels": sum(int(item["judge_panel_count"]) for item in experiments),
        "judge_reports": sum(int(item["judge_report_count"]) for item in experiments),
        "pipelines": sum(int(item["pipeline_count"]) for item in experiments),
        "pipeline_advances": sum(int(item["pipeline_advance_count"]) for item in experiments),
        "outcomes": sum(int(item["outcome_count"]) for item in experiments),
        "raw_outcomes": sum(int(item["raw_outcome_count"]) for item in experiments),
        "merges": sum(int(item["merge_count"]) for item in experiments),
        "claims": sum(int(item["claim_count"]) for item in experiments),
        "dispatches": sum(int(item["dispatch_count"]) for item in experiments),
        "holds": sum(int(item.get("hold_count") or 0) for item in experiments),
        "active_holds": sum(int(item.get("active_hold_count") or 0) for item in experiments),
        "quarantines": sum(int(item.get("quarantine_count") or 0) for item in experiments),
        "active_quarantines": sum(int(item.get("active_quarantine_count") or 0) for item in experiments),
        "circuits": sum(int(item.get("circuit_count") or 0) for item in experiments),
        "heartbeats": sum(int(item["heartbeat_count"]) for item in experiments),
        "retries": sum(int(item["retry_count"]) for item in experiments),
        "gates": sum(int(item["gate_count"]) for item in experiments),
        "failed_gates": sum(int(item["failed_gates"]) for item in experiments),
        "quorums": sum(int(item["quorum_count"]) for item in experiments),
        "promotions": sum(int(item["promotion_count"]) for item in experiments),
        "allocations": sum(int(item["allocation_count"]) for item in experiments),
        "routes": sum(int(item["route_count"]) for item in experiments),
        "readiness": sum(int(item["readiness_count"]) for item in experiments),
        "rollouts": sum(int(item["rollout_count"]) for item in experiments),
        "rollout_checks": sum(int(item["rollout_check_count"]) for item in experiments),
        "evolutions": sum(int(item["evolution_count"]) for item in experiments),
        "power_reports": sum(int(item["power_count"]) for item in experiments),
        "schedules": sum(int(item["schedule_count"]) for item in experiments),
        "schedule_reports": sum(int(item["schedule_report_count"]) for item in experiments),
        "leaderboards": sum(int(item["leaderboard_count"]) for item in experiments),
        "config_proposals": sum(int(item["config_proposal_count"]) for item in experiments),
        "mix_reports": sum(int(item["mix_count"]) for item in experiments),
        "snapshots": sum(int(item["snapshot_count"]) for item in experiments),
        "comparisons": sum(int(item["comparison_count"]) for item in experiments),
        "decisions": sum(int(item["decision_count"]) for item in experiments),
        "drift_reports": sum(int(item["drift_count"]) for item in experiments),
        "balances": sum(int(item["balance_count"]) for item in experiments),
        "memories": sum(int(item["memory_count"]) for item in experiments),
        "curricula": sum(int(item["curriculum_count"]) for item in experiments),
        "budget_reports": budget_report_count,
        "capacity_reports": capacity_report_count,
        "slo_reports": slo_report_count,
        "dashboard_reports": dashboard_report_count,
        "ingest_reports": ingest_report_count,
        "orchestration_reports": orchestration_report_count,
        "recovery_reports": recovery_report_count,
        "cycle_reports": cycle_report_count,
        "loop_reports": loop_report_count,
        "scorecards": sum(int(item["scorecard_count"]) for item in experiments),
        "work_packets": sum(int(item["work_packet_count"]) for item in experiments),
        "adjudications": sum(int(item["adjudication_count"]) for item in experiments),
        "accepted_adjudications": sum(
            int(item["accepted_adjudications"]) for item in experiments
        ),
        "pending_plan_runs": sum(int(item["pending_plan_runs"]) for item in experiments),
        "claimed_plan_runs": sum(int(item["claimed_plan_runs"]) for item in experiments),
        "expired_claims": sum(int(item["expired_claims"]) for item in experiments),
        "failed_outcomes": sum(int(item["failed_outcomes"]) for item in experiments),
    }


def _plan_status(
    plan: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    active_claims: Mapping[str, dict[str, object]],
    plan_runs: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    runs = plan_runs if plan_runs is not None else _plan_runs(plan)
    completed = sum(1 for item in runs if item["run_id"] in outcomes_by_run)
    claimed = sum(
        1
        for item in runs
        if item["run_id"] not in outcomes_by_run and item["run_id"] in active_claims
    )
    pending = len(runs) - completed - claimed
    failed = sum(
        1
        for item in runs
        if item["run_id"] in outcomes_by_run
        and outcomes_by_run[str(item["run_id"])].get("status") == "failed"
    )
    if completed == 0:
        status = "claimed" if claimed else "no-outcomes"
    elif pending:
        status = "partial"
    elif claimed:
        status = "claimed"
    else:
        status = "complete"
    return {
        "plan_id": plan.get("plan_id"),
        "status": status,
        "expected_runs": len(runs),
        "completed_runs": completed,
        "claimed_runs": claimed,
        "pending_runs": pending,
        "failed_runs": failed,
    }


def _status_recommendations(experiments: list[dict[str, object]]) -> list[str]:
    recommendations: list[str] = []
    if not experiments:
        return ["Create an agent run or parallel plan before requesting status."]
    for experiment in experiments:
        name = str(experiment["experiment"])
        if experiment["raw_outcome_count"] != experiment["outcome_count"]:
            recommendations.append(
                f"{name} has {experiment['raw_outcome_count']} logged outcomes for "
                f"{experiment['outcome_count']} distinct runs. Status uses the latest result per run. "
                "Check repeated run IDs before relying on a comparison winner."
            )
        if int(experiment.get("active_hold_count") or 0):
            recommendations.append(f"{name}: release active agent holds before dispatch, promotion, or rollout.")
        if int(experiment.get("active_quarantine_count") or 0):
            recommendations.append(f"{name}: review active quarantines before trusting model coverage or promotion evidence.")
        if experiment.get("latest_circuit_status") == "tripped":
            recommendations.append(f"{name}: circuit breaker is tripped; keep failed slices quarantined until recovery evidence is fresh.")
        if int(experiment.get("pending_plan_runs") or 0):
            recommendations.append(
                f"{name}: run agent-orchestrate or agent-dispatch for {experiment['pending_plan_runs']} queued plan run(s)."
            )
        if int(experiment.get("pending_plan_runs") or 0) and int(experiment.get("orchestration_report_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-orchestrate to fill worker capacity without over-claiming.")
        if int(experiment.get("claimed_plan_runs") or 0):
            recommendations.append(
                f"{name}: monitor {experiment['claimed_plan_runs']} active claim(s) and log outcomes before TTL expiry."
            )
        if int(experiment.get("claimed_plan_runs") or 0) and int(experiment.get("work_packet_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-work for claimed runs before dispatching workers.")
        if int(experiment.get("expired_claims") or 0):
            recommendations.append(
                f"{name}: run agent-recover or investigate {experiment['expired_claims']} expired claim(s)."
            )
        if int(experiment.get("failed_outcomes") or 0):
            recommendations.append(
                f"{name}: run agent-recover after inspecting adapter or prompt constraints for {experiment['failed_outcomes']} failed outcome(s)."
            )
        if int(experiment.get("run_count") or 0) and int(experiment.get("scorecard_count") or 0) == 0:
            recommendations.append(f"{name}: use agent-score to turn rubric evidence into comparable metrics.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("comparison_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-compare to produce statistical model evidence.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("decision_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-decision to decide whether to stop, promote, or continue the A/B test.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("drift_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-drift to catch recent regressions before promotion or rollout.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("balance_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-balance to verify sample coverage before trusting A/B decisions.")
        if experiment.get("latest_balance_status") in {"insufficient", "imbalanced", "no-outcomes"}:
            recommendations.append(f"{name}: resolve agent-balance coverage gaps before promotion.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("power_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-power to size the next cross-model experiment.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("allocation_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-allocate to produce adaptive traffic weights.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("route_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-route to learn lane-specific model routing.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("memory_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-memory to persist metadata-only lessons for the next loop.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("curriculum_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-curriculum to mine hard cases for the next focused suite or matrix wave.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("budget_report_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-budget before expensive promotion loops.")
        if int(experiment.get("run_count") or 0) and int(experiment.get("mix_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-mix to verify provider diversity before cross-model claims.")
        if experiment.get("latest_mix_status") == "fail":
            recommendations.append(f"{name}: fix failed agent-mix provider concentration before promotion or rollout.")
        if int(experiment.get("run_count") or 0) and int(experiment.get("snapshot_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-snapshot to pin reproducibility-critical experiment state.")
        if experiment.get("latest_snapshot_status") == "changed":
            recommendations.append(f"{name}: review the latest agent-snapshot diff before comparing new results.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("evolution_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-evolve to execute the metadata-only improvement loop.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("readiness_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-readiness before scaling traffic or workers.")
        if int(experiment.get("suite_count") or 0) and int(experiment.get("suite_report_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-suite-report to produce paired case evidence.")
        if int(experiment.get("arena_count") or 0) and int(experiment.get("arena_report_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-arena-report to produce round-robin head-to-head evidence.")
        if experiment.get("latest_arena_report_status") in {"no-outcomes", "partial"}:
            recommendations.append(f"{name}: finish arena match outcomes and rerun agent-arena-report.")
        if int(experiment.get("judge_panel_count") or 0) and int(experiment.get("judge_report_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-judge-report to aggregate independent judge evidence.")
        if experiment.get("latest_judge_report_status") in {"no-outcomes", "partial"}:
            recommendations.append(f"{name}: finish judge panel outcomes and rerun agent-judge-report.")
        if experiment.get("latest_pipeline_status") in {"ready", "scheduled", "running"}:
            recommendations.append(f"{name}: run agent-pipeline-advance after current dependency stages complete.")
        if experiment.get("latest_pipeline_advance_status") in {"ready", "running"}:
            recommendations.append(f"{name}: continue pipeline stage outcomes, then rerun agent-pipeline-advance.")
        if experiment.get("latest_pipeline_status") == "blocked" or experiment.get("latest_pipeline_advance_status") == "blocked":
            recommendations.append(f"{name}: inspect blocked pipeline stages, retry or recover failed runs, then advance again.")
        if int(experiment.get("plan_count") or 0) and int(experiment.get("merge_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-merge for completed or partial plans.")
        if int(experiment.get("merge_count") or 0) and int(experiment.get("gate_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-gate before promoting a merged result.")
        if int(experiment.get("plan_count") or 0) and int(experiment.get("quorum_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-quorum to detect split-brain lane votes before adjudication.")
        if int(experiment.get("gate_count") or 0) and int(experiment.get("adjudication_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-adjudicate to create a decision ledger for the plan.")
        if int(experiment.get("failed_gates") or 0):
            recommendations.append(f"{name}: review failed gate evidence before promotion.")
        if experiment.get("latest_adjudication_status") == "needs-review":
            recommendations.append(f"{name}: review the latest split or incomplete adjudication before promotion.")
        if int(experiment.get("improvement_count") or 0) and int(experiment.get("promotion_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-promote to turn improvement evidence into a promotion proposal.")
        if experiment.get("latest_promotion_status") == "ready":
            recommendations.append(f"{name}: review the ready agent-promote JSON patch before changing traffic weights.")
        if experiment.get("latest_readiness_status") == "blocked":
            recommendations.append(f"{name}: resolve blocked agent-readiness findings before scale-up.")
        if experiment.get("latest_readiness_status") == "ready-with-warnings":
            recommendations.append(f"{name}: review agent-readiness warnings before increasing worker count.")
        if experiment.get("latest_readiness_status") in {"ready", "ready-with-warnings"} and int(experiment.get("rollout_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-rollout to stage the next traffic change.")
        if experiment.get("latest_rollout_status") == "blocked":
            recommendations.append(f"{name}: resolve blocked agent-rollout findings before beginning stage 1.")
        if experiment.get("latest_rollout_status") == "ready-with-warnings":
            recommendations.append(f"{name}: review agent-rollout warnings before beginning stage 1.")
        if experiment.get("latest_rollout_status") in {"ready", "ready-with-warnings"} and int(experiment.get("rollout_check_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-rollout-check after stage outcomes are logged.")
        if experiment.get("latest_rollout_check_decision") == "hold":
            recommendations.append(f"{name}: continue the current rollout stage until checks can advance.")
        if experiment.get("latest_rollout_check_decision") == "rollback":
            recommendations.append(f"{name}: rollback the current rollout stage and inspect stage evidence.")
        if experiment.get("latest_evolve_status") == "blocked":
            recommendations.append(f"{name}: review failed agent-evolve steps before the next loop.")
        if experiment.get("latest_evolve_status") == "needs-review":
            recommendations.append(f"{name}: review non-passing agent-evolve child artifacts before scaling traffic.")
        if experiment.get("latest_power_status") in {"budget-limited", "budget-unknown", "insufficient-data"}:
            recommendations.append(f"{name}: resolve agent-power sampling or budget findings before expensive matrix runs.")
        if experiment.get("latest_power_status") == "needs-samples" and int(experiment.get("schedule_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-schedule to turn the latest power gap into a dispatchable plan.")
        if experiment.get("latest_schedule_status") == "scheduled-partial":
            recommendations.append(f"{name}: dispatch the partial schedule, then rerun agent-schedule for remaining samples.")
        if int(experiment.get("schedule_count") or 0) and int(experiment.get("schedule_report_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-schedule-report after scheduled outcomes are logged.")
        if experiment.get("latest_schedule_report_status") in {"no-outcomes", "partial"}:
            recommendations.append(f"{name}: finish scheduled block outcomes and rerun agent-schedule-report.")
        if int(experiment.get("outcome_count") or 0) and int(experiment.get("leaderboard_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-leaderboard to consolidate cross-model evidence.")
        if experiment.get("latest_leaderboard_status") in {"needs-evidence", "needs-samples", "inconclusive"}:
            recommendations.append(f"{name}: follow the latest agent-leaderboard recommendations before promotion.")
        if experiment.get("latest_decision_status") in {"insufficient-data", "inconclusive", "guardrail-unknown"}:
            recommendations.append(f"{name}: follow the latest agent-decision recommendation before stopping the experiment.")
        if experiment.get("latest_decision") == "stop-promote":
            recommendations.append(f"{name}: review promotion and rollout controls for agent-decision candidate {experiment.get('latest_decision_candidate')}.")
        if experiment.get("latest_decision") == "stop-baseline":
            recommendations.append(f"{name}: keep baseline routing and retire or revise the latest decision challenger.")
        if experiment.get("latest_decision_status") == "blocked-by-guardrail":
            recommendations.append(f"{name}: resolve failed agent-decision guardrails before promotion.")
        if experiment.get("latest_drift_status") == "drift-detected":
            recommendations.append(f"{name}: resolve agent-drift regressions before promotion or rollout.")
        if int(experiment.get("leaderboard_count") or 0) and int(experiment.get("config_proposal_count") or 0) == 0:
            recommendations.append(f"{name}: run agent-config to produce a reviewable next experiment config.")
        if experiment.get("latest_config_status") == "needs-review":
            recommendations.append(f"{name}: review the latest agent-config proposal before using it as --config-file.")
        if experiment.get("latest_curriculum_status") == "ready":
            recommendations.append(f"{name}: use agent-curriculum hard cases before the next broad promotion loop.")
        variants = experiment.get("variant_summaries")
        if isinstance(variants, list) and variants:
            ready = all(int(item.get("trials") or 0) > 0 for item in variants if isinstance(item, dict))
            if ready and int(experiment.get("improvement_count") or 0) == 0:
                recommendations.append(f"{name}: run agent-improve to convert outcome evidence into next weights.")
    return recommendations or ["No immediate metadata-only action required."]


def _audit_experiment(vault: Path, root: Path) -> dict[str, object]:
    runs = _load_run_records(root)
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    suites = _load_schema_records(root, "suites", AGENT_SUITE_SCHEMA)
    suite_reports = _load_schema_records(root, "suite-reports", AGENT_SUITE_REPORT_SCHEMA)
    arenas = _load_schema_records(root, "arenas", AGENT_ARENA_SCHEMA)
    arena_reports = _load_schema_records(root, "arena-reports", AGENT_ARENA_REPORT_SCHEMA)
    judge_panels = _load_schema_records(root, "judge-panels", AGENT_JUDGE_PANEL_SCHEMA)
    judge_reports = _load_schema_records(root, "judge-panel-reports", AGENT_JUDGE_PANEL_REPORT_SCHEMA)
    pipelines = _load_schema_records(root, "pipelines", AGENT_PIPELINE_SCHEMA)
    pipeline_advances = _load_schema_records(root, "pipeline-advances", AGENT_PIPELINE_ADVANCE_SCHEMA)
    outcomes = _load_outcome_records(root)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    dispatches = _load_schema_records(root, "dispatches", AGENT_DISPATCH_SCHEMA)
    holds = _load_schema_records(root, "holds", AGENT_HOLD_SCHEMA)
    quarantines = _load_schema_records(root, "quarantines", AGENT_QUARANTINE_SCHEMA)
    circuits = _load_schema_records(root, "circuits", AGENT_CIRCUIT_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    retries = _load_schema_records(root, "retries", AGENT_RETRY_SCHEMA)
    scorecards = _load_schema_records(root, "scorecards", AGENT_SCORECARD_SCHEMA)
    work_packets = _load_schema_records(root, "work-packets", AGENT_WORK_PACKET_SCHEMA)
    merges = _load_schema_records(root, "merges", AGENT_MERGE_SCHEMA)
    gates = _load_schema_records(root, "gates", AGENT_GATE_SCHEMA)
    quorums = _load_schema_records(root, "quorums", AGENT_QUORUM_SCHEMA)
    adjudications = _load_schema_records(root, "adjudications", AGENT_ADJUDICATION_SCHEMA)
    promotions = _load_schema_records(root, "promotions", AGENT_PROMOTION_SCHEMA)
    improvements = _load_schema_records(root, "improvements", AGENT_IMPROVEMENT_SCHEMA)
    memories = _load_schema_records(root, "memories", AGENT_MEMORY_SCHEMA)
    curricula = _load_schema_records(root, "curricula", AGENT_CURRICULUM_SCHEMA)
    allocations = _load_schema_records(root, "allocations", AGENT_ALLOCATION_SCHEMA)
    routes = _load_schema_records(root, "routes", AGENT_ROUTE_SCHEMA)
    readiness = _load_schema_records(root, "readiness", AGENT_READINESS_SCHEMA)
    rollouts = _load_schema_records(root, "rollouts", AGENT_ROLLOUT_SCHEMA)
    rollout_checks = _load_schema_records(root, "rollout-checks", AGENT_ROLLOUT_CHECK_SCHEMA)
    evolutions = _load_schema_records(root, "evolutions", AGENT_EVOLVE_SCHEMA)
    power_reports = _load_schema_records(root, "power", AGENT_POWER_SCHEMA)
    schedules = _load_schema_records(root, "schedules", AGENT_SCHEDULE_SCHEMA)
    schedule_reports = _load_schema_records(root, "schedule-reports", AGENT_SCHEDULE_REPORT_SCHEMA)
    leaderboards = _load_schema_records(root, "leaderboards", AGENT_LEADERBOARD_SCHEMA)
    config_proposals = _load_schema_records(root, "config-proposals", AGENT_CONFIG_PROPOSAL_SCHEMA)
    mix_reports = _load_schema_records(root, "mix", AGENT_MIX_SCHEMA)
    snapshots = _load_schema_records(root, "snapshots", AGENT_SNAPSHOT_SCHEMA)
    comparisons = _load_schema_records(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    decisions = _load_schema_records(root, "decisions", AGENT_DECISION_SCHEMA)
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    findings: list[dict[str, object]] = []
    experiment = root.name
    run_ids = {str(item.get("run_id")) for item in runs if isinstance(item.get("run_id"), str)}
    plan_ids = {str(item.get("plan_id")) for item in plans if isinstance(item.get("plan_id"), str)}
    suite_ids = {str(item.get("suite_id")) for item in suites if isinstance(item.get("suite_id"), str)}
    arena_ids = {str(item.get("arena_id")) for item in arenas if isinstance(item.get("arena_id"), str)}
    judge_panel_ids = {
        str(item.get("panel_id")) for item in judge_panels if isinstance(item.get("panel_id"), str)
    }
    pipeline_ids = {
        str(item.get("pipeline_id")) for item in pipelines if isinstance(item.get("pipeline_id"), str)
    }
    schedule_ids = {
        str(item.get("schedule_id"))
        for item in schedules
        if isinstance(item.get("schedule_id"), str)
    }
    outcome_ids = {
        str(item.get("outcome_id"))
        for item in outcomes
        if isinstance(item.get("outcome_id"), str)
    }
    accepted_adjudications = [
        item for item in adjudications if item.get("accepted") is True
    ]

    artifact_groups = (
        ("run", runs),
        ("plan", plans),
        ("suite", suites),
        ("suite-report", suite_reports),
        ("arena", arenas),
        ("arena-report", arena_reports),
        ("judge-panel", judge_panels),
        ("judge-report", judge_reports),
        ("pipeline", pipelines),
        ("pipeline-advance", pipeline_advances),
        ("outcome", outcomes),
        ("claim", claims),
        ("dispatch", dispatches),
        ("hold", holds),
        ("quarantine", quarantines),
        ("circuit", circuits),
        ("heartbeat", heartbeats),
        ("retry", retries),
        ("scorecard", scorecards),
        ("work-packet", work_packets),
        ("merge", merges),
        ("gate", gates),
        ("quorum", quorums),
        ("adjudication", adjudications),
        ("promotion", promotions),
        ("improvement", improvements),
        ("memory", memories),
        ("curriculum", curricula),
        ("allocation", allocations),
        ("route", routes),
        ("readiness", readiness),
        ("rollout", rollouts),
        ("rollout-check", rollout_checks),
        ("evolve", evolutions),
        ("power", power_reports),
        ("schedule", schedules),
        ("schedule-report", schedule_reports),
        ("leaderboard", leaderboards),
        ("config-proposal", config_proposals),
        ("mix", mix_reports),
        ("snapshot", snapshots),
        ("comparison", comparisons),
        ("decision", decisions),
        ("drift", drift_reports),
    )
    for artifact_type, records in artifact_groups:
        for record in records:
            findings.extend(_audit_record_privacy(experiment, artifact_type, record))

    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    conflicts: set[str] = set()
    for outcome in outcomes:
        run_id = outcome.get("run_id")
        if not isinstance(run_id, str) or run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "outcome-run-missing",
                    experiment,
                    f"Outcome references an unknown run: {run_id}",
                )
            )
            continue
        latest = outcomes_by_run.get(run_id)
        if latest and any(outcome.get(field) != latest.get(field) for field in ("status", "metrics")):
            conflicts.add(run_id)
    if conflicts:
        findings.append(
            _audit_finding(
                "warn",
                "outcome-conflict",
                experiment,
                f"{len(conflicts)} run(s) have conflicting statuses or metrics. Status uses the latest result.",
            )
        )
    for suite in suites:
        plan_refs = suite.get("plans")
        if not isinstance(plan_refs, list):
            plan_refs = []
        for plan_ref in plan_refs:
            if not isinstance(plan_ref, dict):
                findings.append(
                    _audit_finding(
                        "fail",
                        "suite-plan-invalid",
                        experiment,
                        "Suite contains a non-object plan reference.",
                    )
                )
                continue
            plan_id = plan_ref.get("plan_id")
            if not isinstance(plan_id, str) or plan_id not in plan_ids:
                findings.append(
                    _audit_finding(
                        "fail",
                        "suite-plan-missing",
                        experiment,
                        f"Suite references an unknown plan: {plan_id}",
                    )
                )
    for report in suite_reports:
        report_suite_id = report.get("suite_id")
        if not isinstance(report_suite_id, str) or report_suite_id not in suite_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "suite-report-suite-missing",
                    experiment,
                    f"Suite report references an unknown suite: {report_suite_id}",
                )
            )
    for report in arena_reports:
        report_arena_id = report.get("arena_id")
        if not isinstance(report_arena_id, str) or report_arena_id not in arena_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "arena-report-arena-missing",
                    experiment,
                    f"Arena report references an unknown arena: {report_arena_id}",
                )
            )
    for report in judge_reports:
        report_panel_id = report.get("panel_id")
        if not isinstance(report_panel_id, str) or report_panel_id not in judge_panel_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "judge-report-panel-missing",
                    experiment,
                    f"Judge report references an unknown judge panel: {report_panel_id}",
                )
            )
    for advance in pipeline_advances:
        advance_pipeline_id = advance.get("pipeline_id")
        if not isinstance(advance_pipeline_id, str) or advance_pipeline_id not in pipeline_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "pipeline-advance-pipeline-missing",
                    experiment,
                    f"Pipeline advance references an unknown pipeline: {advance_pipeline_id}",
                )
            )
        plan_refs = advance.get("plans") if isinstance(advance.get("plans"), list) else []
        for plan_ref in plan_refs:
            plan_id = plan_ref.get("plan_id") if isinstance(plan_ref, dict) else None
            if not isinstance(plan_id, str) or plan_id not in plan_ids:
                findings.append(
                    _audit_finding(
                        "fail",
                        "pipeline-advance-plan-missing",
                        experiment,
                        f"Pipeline advance references an unknown plan: {plan_id}",
                    )
                )
    for report in schedule_reports:
        report_schedule_id = report.get("schedule_id")
        if not isinstance(report_schedule_id, str) or report_schedule_id not in schedule_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "schedule-report-schedule-missing",
                    experiment,
                    f"Schedule report references an unknown schedule: {report_schedule_id}",
                )
            )
    for scorecard in scorecards:
        run_id = scorecard.get("run_id")
        if not isinstance(run_id, str) or run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "scorecard-run-missing",
                    experiment,
                    f"Scorecard references an unknown run: {run_id}",
                )
            )
        outcome = scorecard.get("outcome")
        outcome_id = outcome.get("outcome_id") if isinstance(outcome, dict) else None
        if not isinstance(outcome_id, str) or outcome_id not in outcome_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "scorecard-outcome-missing",
                    experiment,
                    f"Scorecard references an unknown outcome: {outcome_id}",
                )
            )
    claim_ids = {item.get("claim_id") for item in claims}
    packet_ids = {item.get("packet_id") for item in work_packets}
    for claim in claims:
        if claim.get("plan_id") not in plan_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "claim-plan-missing",
                    experiment,
                    f"Claim references an unknown plan: {claim.get('plan_id')}",
                )
            )
        run = claim.get("run")
        run_id = run.get("run_id") if isinstance(run, dict) else None
        if not isinstance(run_id, str) or run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "claim-run-missing",
                    experiment,
                    f"Claim references an unknown run: {run_id}",
                )
            )
        heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
        if _claim_is_expired(claim, heartbeats_by_claim=heartbeats_by_claim, now=_utc_now()):
            findings.append(
                _audit_finding(
                    "warn",
                    "claim-expired",
                    experiment,
                    f"Claim is expired: {claim.get('claim_id')}",
                )
            )
    for dispatch in dispatches:
        if dispatch.get("plan_id") not in plan_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "dispatch-plan-missing",
                    experiment,
                    f"Dispatch references an unknown plan: {dispatch.get('plan_id')}",
                )
            )
        entries = dispatch.get("entries")
        if not isinstance(entries, list):
            findings.append(
                _audit_finding(
                    "fail",
                    "dispatch-entries-invalid",
                    experiment,
                    f"Dispatch entries are invalid: {dispatch.get('dispatch_id')}",
                )
            )
            entries = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            claim_id = entry.get("claim_id")
            if claim_id not in claim_ids:
                findings.append(
                    _audit_finding(
                        "fail",
                        "dispatch-claim-missing",
                        experiment,
                        f"Dispatch references an unknown claim: {claim_id}",
                    )
                )
            packet_id = entry.get("work_packet_id")
            if packet_id not in packet_ids:
                findings.append(
                    _audit_finding(
                        "fail",
                        "dispatch-work-packet-missing",
                        experiment,
                        f"Dispatch references an unknown work packet: {packet_id}",
                    )
                )
    for heartbeat in heartbeats:
        if heartbeat.get("claim_id") not in claim_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "heartbeat-claim-missing",
                    experiment,
                    f"Heartbeat references an unknown claim: {heartbeat.get('claim_id')}",
                )
            )
        run_id = heartbeat.get("run_id")
        if not isinstance(run_id, str) or run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "heartbeat-run-missing",
                    experiment,
                    f"Heartbeat references an unknown run: {run_id}",
                )
            )
    for retry in retries:
        original_run_id = retry.get("original_run_id")
        if not isinstance(original_run_id, str) or original_run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "retry-original-run-missing",
                    experiment,
                    f"Retry references an unknown original run: {original_run_id}",
                )
            )
        replacement = retry.get("replacement_run")
        replacement_run_id = replacement.get("run_id") if isinstance(replacement, dict) else None
        if not isinstance(replacement_run_id, str) or replacement_run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "retry-replacement-run-missing",
                    experiment,
                    f"Retry references an unknown replacement run: {replacement_run_id}",
                )
            )
    for packet in work_packets:
        run_id = packet.get("run_id")
        if not isinstance(run_id, str) or run_id not in run_ids:
            findings.append(
                _audit_finding(
                    "fail",
                    "work-packet-run-missing",
                    experiment,
                    f"Work packet references an unknown run: {run_id}",
                )
            )
        claim = packet.get("claim")
        if isinstance(claim, dict) and claim.get("claim_id"):
            known_claims = {item.get("claim_id") for item in claims}
            if claim.get("claim_id") not in known_claims:
                findings.append(
                    _audit_finding(
                        "fail",
                        "work-packet-claim-missing",
                        experiment,
                        f"Work packet references an unknown claim: {claim.get('claim_id')}",
                    )
                )
    for record_type, records in (("merge", merges), ("gate", gates), ("adjudication", adjudications)):
        for record in records:
            if record.get("plan_id") not in plan_ids:
                findings.append(
                    _audit_finding(
                        "fail",
                        f"{record_type}-plan-missing",
                        experiment,
                        f"{record_type} references an unknown plan: {record.get('plan_id')}",
                    )
                )

    for plan in plans:
        plan_id = str(plan.get("plan_id") or "")
        try:
            plan_runs = _effective_plan_runs(root, plan)
        except ValueError as exc:
            findings.append(_audit_finding("fail", "plan-invalid", experiment, str(exc)))
            continue
        completed = sum(1 for item in plan_runs if item["run_id"] in outcomes_by_run)
        if completed < len(plan_runs):
            findings.append(
                _audit_finding(
                    "warn",
                    "plan-incomplete",
                    experiment,
                    f"Plan {plan_id} has {len(plan_runs) - completed} pending run(s).",
                )
            )
            continue
        if not any(item.get("plan_id") == plan_id for item in merges):
            findings.append(
                _audit_finding("warn", "plan-merge-missing", experiment, f"Plan {plan_id} has no merge artifact.")
            )
        if not any(item.get("plan_id") == plan_id for item in gates):
            findings.append(
                _audit_finding("warn", "plan-gate-missing", experiment, f"Plan {plan_id} has no gate artifact.")
            )
        if not any(item.get("plan_id") == plan_id for item in adjudications):
            findings.append(
                _audit_finding(
                    "warn",
                    "plan-adjudication-missing",
                    experiment,
                    f"Plan {plan_id} has no adjudication artifact.",
                )
            )
    for promotion in promotions:
        if promotion.get("ready") is True and not accepted_adjudications:
            findings.append(
                _audit_finding(
                    "fail",
                    "promotion-without-adjudication",
                    experiment,
                    f"Ready promotion lacks an accepted adjudication: {promotion.get('promotion_id')}",
                )
            )
    if not any(item.get("severity") == "fail" for item in findings):
        findings.append(
            _audit_finding(
                "pass",
                "artifact-graph-consistent",
                experiment,
                "No broken agent artifact references were found.",
            )
        )
    return {
        "experiment": experiment,
        "path": _relative_vault_path(vault, root),
        "counts": {
            "runs": len(runs),
            "plans": len(plans),
            "suites": len(suites),
            "suite_reports": len(suite_reports),
            "arenas": len(arenas),
            "arena_reports": len(arena_reports),
            "judge_panels": len(judge_panels),
            "judge_reports": len(judge_reports),
            "pipelines": len(pipelines),
            "pipeline_advances": len(pipeline_advances),
            "outcomes": len(outcomes),
            "claims": len(claims),
            "dispatches": len(dispatches),
            "holds": len(holds),
            "quarantines": len(quarantines),
            "circuits": len(circuits),
            "heartbeats": len(heartbeats),
            "scorecards": len(scorecards),
            "work_packets": len(work_packets),
            "merges": len(merges),
            "gates": len(gates),
            "adjudications": len(adjudications),
            "promotions": len(promotions),
            "improvements": len(improvements),
            "curricula": len(curricula),
            "allocations": len(allocations),
            "routes": len(routes),
            "readiness": len(readiness),
            "rollouts": len(rollouts),
            "rollout_checks": len(rollout_checks),
            "evolutions": len(evolutions),
            "power": len(power_reports),
            "schedules": len(schedules),
            "schedule_reports": len(schedule_reports),
            "leaderboards": len(leaderboards),
            "config_proposals": len(config_proposals),
            "mix": len(mix_reports),
            "snapshots": len(snapshots),
            "comparisons": len(comparisons),
            "decisions": len(decisions),
            "drift": len(drift_reports),
            "retries": len(retries),
        },
        "findings": findings,
    }


def _audit_record_privacy(
    experiment: str,
    artifact_type: str,
    record: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    privacy = record.get("privacy")
    if not isinstance(privacy, dict) or privacy.get("mode") != "metadata-only":
        findings.append(
            _audit_finding(
                "fail",
                "privacy-mode-missing",
                experiment,
                f"{artifact_type} artifact is missing metadata-only privacy marker.",
            )
        )
    encoded = json.dumps(record, sort_keys=True)
    if "/Users/" in encoded or _OPENAI_STYLE_KEY_RE.search(encoded):
        findings.append(
            _audit_finding(
                "fail",
                "privacy-leak-pattern",
                experiment,
                f"{artifact_type} artifact contains a private-path or secret-like pattern.",
            )
        )
    return findings


def _audit_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
) -> dict[str, object]:
    return {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }


def _preflight_scope(
    vault: Path,
    *,
    experiment: str | None,
    plan_id: str | None,
    suite_id: str | None,
) -> tuple[dict[str, object], list[tuple[Path, list[dict[str, object]]]]]:
    if plan_id:
        safe_plan = _safe_plan_id(plan_id)
        plan_path, plan = _load_plan_record(vault, safe_plan)
        root = plan_path.parent.parent
        plan_experiment = _plan_experiment(plan)
        return (
            {
                "mode": "plan",
                "experiment": plan_experiment["slug"],
                "plan_id": safe_plan,
            },
            [(root, [plan])],
        )
    if suite_id:
        safe_suite = _safe_run_id(suite_id)
        suite_path, suite = _load_suite_record(vault, safe_suite)
        root = suite_path.parent.parent
        suite_experiment = _suite_experiment(suite)
        plans: list[dict[str, object]] = []
        plan_refs = suite.get("plans") if isinstance(suite.get("plans"), list) else []
        for item in plan_refs:
            if not isinstance(item, Mapping):
                continue
            raw_plan_id = item.get("plan_id")
            if not isinstance(raw_plan_id, str):
                continue
            plan_path, plan = _load_plan_record(vault, raw_plan_id)
            if plan_path.parent.parent != root:
                raise ValueError(f"suite references a plan in another experiment: {raw_plan_id}")
            plans.append(plan)
        return (
            {
                "mode": "suite",
                "experiment": suite_experiment["slug"],
                "suite_id": safe_suite,
            },
            [(root, plans)],
        )
    roots = _experiment_roots(vault, experiment=experiment)
    scoped = [(root, _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)) for root in roots]
    return (
        {
            "mode": "experiment" if experiment else "all",
            "experiment": slugify(experiment, fallback="agent-experiment") if experiment else None,
        },
        scoped,
    )


def _preflight_experiment(
    vault: Path,
    root: Path,
    plans: list[dict[str, object]],
    *,
    now: datetime,
    policy: Mapping[str, object],
) -> dict[str, object]:
    experiment = root.name
    runs = _load_run_records(root)
    runs_by_id = {str(item.get("run_id")): item for item in runs if isinstance(item.get("run_id"), str)}
    outcomes = _load_outcome_records(root)
    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
    active_holds = _active_agent_holds(root, scopes=("dispatch",), now=now)
    active_quarantines = _active_agent_quarantines(root, now=now)
    latest_claims = _latest_claims_by_run(claims)
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
    findings: list[dict[str, object]] = []
    scheduled: list[dict[str, object]] = []
    pending: list[dict[str, object]] = []
    quarantined_pending: list[dict[str, object]] = []
    active_count = 0
    stale_count = 0
    expired_count = 0
    completed_count = 0
    failed_count = 0
    if not plans:
        findings.append(
            _preflight_finding(
                "fail",
                "no-plans",
                experiment,
                "No plans were found for this preflight scope.",
            )
        )
    for plan in plans:
        plan_id = str(plan.get("plan_id") or "")
        try:
            plan_runs = _effective_plan_runs(root, plan)
        except ValueError as exc:
            findings.append(_preflight_finding("fail", "plan-invalid", experiment, str(exc)))
            continue
        for run in plan_runs:
            run_id = str(run["run_id"])
            run_record = runs_by_id.get(run_id)
            selected = _run_selected_variant(run_record) if isinstance(run_record, Mapping) else {}
            entry = _preflight_run_entry(plan_id, run, selected)
            scheduled.append(entry)
            outcome = outcomes_by_run.get(run_id)
            if outcome is not None:
                completed_count += 1
                if outcome.get("status") == "failed":
                    failed_count += 1
                continue
            active_claim = active_claims.get(run_id)
            if active_claim is not None:
                active_count += 1
                if _claim_is_stale(
                    active_claim,
                    heartbeats_by_claim=heartbeats_by_claim,
                    now=now,
                    stale_after_seconds=int(policy.get("stale_after_seconds") or 0),
                ):
                    stale_count += 1
                continue
            latest_claim = latest_claims.get(run_id)
            pending_entry = dict(entry)
            if latest_claim and _claim_is_expired(latest_claim, heartbeats_by_claim=heartbeats_by_claim, now=now):
                expired_count += 1
                pending_entry["claim_status"] = "expired"
            else:
                pending_entry["claim_status"] = "unclaimed"
            matching_quarantines = _run_quarantine_summaries(
                run,
                selected,
                active_quarantines,
            )
            if matching_quarantines:
                pending_entry["claim_status"] = "quarantined"
                pending_entry["quarantine_ids"] = [
                    item.get("quarantine_id")
                    for item in matching_quarantines
                    if item.get("quarantine_id")
                ]
                quarantined_pending.append(pending_entry)
                continue
            pending.append(pending_entry)
            if not run_record:
                findings.append(
                    _preflight_finding(
                        "fail",
                        "run-record-missing",
                        experiment,
                        f"Plan references an unknown run: {run_id}",
                        plan_id=plan_id,
                        run_id=run_id,
                    )
                )
    coverage = _preflight_coverage(scheduled, pending)
    findings.extend(
        _preflight_policy_findings(
            experiment,
            policy=policy,
            counts={
                "pending_runs": len(pending),
                "active_claims": active_count,
                "stale_claims": stale_count,
            "expired_claims": expired_count,
            "failed_outcomes": failed_count,
            "active_holds": len(active_holds),
            "active_quarantines": len(active_quarantines),
            "quarantined_pending_runs": len(quarantined_pending),
        },
        coverage=coverage,
    )
    )
    if not any(item.get("severity") == "fail" for item in findings):
        findings.append(
            _preflight_finding(
                "pass",
                "preflight-ready",
                experiment,
                "Worker scope meets the configured preflight policy.",
            )
        )
    return {
        "experiment": experiment,
        "path": _relative_vault_path(vault, root),
        "counts": {
            "plans": len(plans),
            "scheduled_runs": len(scheduled),
            "pending_runs": len(pending),
            "completed_runs": completed_count,
            "active_claims": active_count,
            "stale_claims": stale_count,
            "expired_claims": expired_count,
            "failed_outcomes": failed_count,
            "active_holds": len(active_holds),
            "active_quarantines": len(active_quarantines),
            "quarantined_pending_runs": len(quarantined_pending),
        },
        "coverage": coverage,
        "active_holds": active_holds,
        "active_quarantines": active_quarantines,
        "pending_runs": pending[:50],
        "quarantined_runs": quarantined_pending[:50],
        "findings": findings,
    }


def _preflight_run_entry(
    plan_id: str,
    run: Mapping[str, object],
    selected: Mapping[str, object],
) -> dict[str, object]:
    entry: dict[str, object] = {
        "plan_id": plan_id,
        "run_id": run.get("run_id"),
        "lane_id": run.get("lane_id"),
        "variant_id": run.get("variant_id") or selected.get("id"),
        "provider": selected.get("provider"),
        "model": selected.get("model"),
        "adapter": selected.get("adapter"),
    }
    return {key: value for key, value in entry.items() if value is not None}


def _preflight_coverage(
    scheduled: list[dict[str, object]],
    pending: list[dict[str, object]],
) -> dict[str, object]:
    scheduled_lanes = sorted({str(item.get("lane_id")) for item in scheduled if item.get("lane_id")})
    scheduled_variants = sorted({str(item.get("variant_id")) for item in scheduled if item.get("variant_id")})
    pending_lanes = sorted({str(item.get("lane_id")) for item in pending if item.get("lane_id")})
    pending_variants = sorted({str(item.get("variant_id")) for item in pending if item.get("variant_id")})
    pending_providers = sorted({str(item.get("provider")) for item in pending if item.get("provider")})
    pending_adapters = sorted(
        {str(item.get("adapter") or item.get("provider")) for item in pending if item.get("adapter") or item.get("provider")}
    )
    cell_counts: dict[str, int] = {}
    for item in pending:
        lane_id = str(item.get("lane_id") or "unlaned")
        variant_id = str(item.get("variant_id") or "unknown")
        cell = f"{lane_id}/{variant_id}"
        cell_counts[cell] = cell_counts.get(cell, 0) + 1
    counts = list(cell_counts.values())
    sample_skew = max(counts) - min(counts) if counts else 0
    return {
        "scheduled_lanes": scheduled_lanes,
        "scheduled_variants": scheduled_variants,
        "pending_lanes": pending_lanes,
        "pending_variants": pending_variants,
        "pending_providers": pending_providers,
        "pending_adapters": pending_adapters,
        "pending_cell_counts": dict(sorted(cell_counts.items())),
        "pending_cell_count": len(cell_counts),
        "pending_sample_skew": sample_skew,
        "cross_model": len(pending_variants) >= 2 and len(pending_providers) >= 2,
    }


def _preflight_policy_findings(
    experiment: str,
    *,
    policy: Mapping[str, object],
    counts: Mapping[str, object],
    coverage: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    pending_runs = int(counts.get("pending_runs") or 0)
    min_pending = int(policy.get("min_pending_runs") or 0)
    if pending_runs < min_pending:
        findings.append(
            _preflight_finding(
                "fail",
                "pending-run-count",
                experiment,
                f"{pending_runs} pending run(s) found, required {min_pending}.",
            )
        )
    if int(counts.get("stale_claims") or 0):
        findings.append(
            _preflight_finding(
                "fail",
                "stale-claims",
                experiment,
                f"{int(counts.get('stale_claims') or 0)} active claim(s) are stale.",
            )
        )
    max_active = policy.get("max_active_claims")
    if max_active is not None and int(counts.get("active_claims") or 0) > int(max_active):
        findings.append(
            _preflight_finding(
                "fail",
                "active-claim-limit",
                experiment,
                f"{int(counts.get('active_claims') or 0)} active claim(s) exceeds allowed {int(max_active)}.",
            )
        )
    if int(counts.get("expired_claims") or 0):
        findings.append(
            _preflight_finding(
                "warn",
                "expired-claims",
                experiment,
                f"{int(counts.get('expired_claims') or 0)} expired claim(s) will be reclaimed by the next dispatch.",
            )
        )
    if int(counts.get("failed_outcomes") or 0):
        findings.append(
            _preflight_finding(
                "fail" if policy.get("block_failed_outcomes") else "warn",
                "failed-outcomes",
                experiment,
                f"{int(counts.get('failed_outcomes') or 0)} failed outcome(s) exist in this scope.",
            )
        )
    if int(counts.get("active_holds") or 0):
        findings.append(
            _preflight_finding(
                "fail",
                "active-hold",
                experiment,
                f"{int(counts.get('active_holds') or 0)} active hold(s) block new dispatch claims.",
            )
        )
    if int(counts.get("active_quarantines") or 0):
        findings.append(
            _preflight_finding(
                "warn",
                "active-quarantine",
                experiment,
                f"{int(counts.get('active_quarantines') or 0)} active quarantine(s) are filtering claimable work.",
            )
        )
    if int(counts.get("quarantined_pending_runs") or 0):
        findings.append(
            _preflight_finding(
                "warn",
                "quarantined-pending-runs",
                experiment,
                f"{int(counts.get('quarantined_pending_runs') or 0)} pending run(s) are quarantined.",
            )
        )
    if policy.get("require_cross_model") and coverage.get("cross_model") is not True:
        findings.append(
            _preflight_finding(
                "fail",
                "cross-model-coverage",
                experiment,
                "Pending work does not include at least two variants across at least two providers.",
            )
        )
    if policy.get("require_lane_coverage"):
        scheduled = set(coverage.get("scheduled_lanes") or [])
        pending = set(coverage.get("pending_lanes") or [])
        missing = sorted(scheduled - pending)
        if missing:
            findings.append(
                _preflight_finding(
                    "fail",
                    "lane-coverage",
                    experiment,
                    f"Pending work is missing scheduled lane(s): {', '.join(missing)}.",
                )
            )
    if policy.get("require_variant_coverage"):
        scheduled = set(coverage.get("scheduled_variants") or [])
        pending = set(coverage.get("pending_variants") or [])
        missing = sorted(scheduled - pending)
        if missing:
            findings.append(
                _preflight_finding(
                    "fail",
                    "variant-coverage",
                    experiment,
                    f"Pending work is missing scheduled variant(s): {', '.join(missing)}.",
                )
            )
    skew_limit = policy.get("max_pending_skew")
    if skew_limit is not None and int(coverage.get("pending_sample_skew") or 0) > int(skew_limit):
        findings.append(
            _preflight_finding(
                "fail",
                "pending-sample-skew",
                experiment,
                f"Pending lane/variant sample skew exceeds allowed max_pending_skew={int(skew_limit)}.",
            )
        )
    return findings


def _preflight_summary(
    experiment_reports: list[dict[str, object]],
    findings: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "experiments": len(experiment_reports),
        "plans": sum(int(item["counts"]["plans"]) for item in experiment_reports),
        "scheduled_runs": sum(int(item["counts"]["scheduled_runs"]) for item in experiment_reports),
        "pending_runs": sum(int(item["counts"]["pending_runs"]) for item in experiment_reports),
        "completed_runs": sum(int(item["counts"]["completed_runs"]) for item in experiment_reports),
        "active_claims": sum(int(item["counts"]["active_claims"]) for item in experiment_reports),
        "stale_claims": sum(int(item["counts"]["stale_claims"]) for item in experiment_reports),
        "expired_claims": sum(int(item["counts"]["expired_claims"]) for item in experiment_reports),
        "failed_outcomes": sum(int(item["counts"]["failed_outcomes"]) for item in experiment_reports),
        "active_holds": sum(int(item["counts"].get("active_holds") or 0) for item in experiment_reports),
        "active_quarantines": sum(int(item["counts"].get("active_quarantines") or 0) for item in experiment_reports),
        "quarantined_pending_runs": sum(int(item["counts"].get("quarantined_pending_runs") or 0) for item in experiment_reports),
        "findings": len(findings),
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "warn": sum(1 for item in findings if item.get("severity") == "warn"),
        "fail": sum(1 for item in findings if item.get("severity") == "fail"),
    }


def _preflight_scope_coverage(experiment_reports: list[dict[str, object]]) -> dict[str, object]:
    lanes: set[str] = set()
    variants: set[str] = set()
    providers: set[str] = set()
    adapters: set[str] = set()
    max_skew = 0
    for report in experiment_reports:
        coverage = report.get("coverage") if isinstance(report.get("coverage"), Mapping) else {}
        lanes.update(str(item) for item in coverage.get("pending_lanes") or [])
        variants.update(str(item) for item in coverage.get("pending_variants") or [])
        providers.update(str(item) for item in coverage.get("pending_providers") or [])
        adapters.update(str(item) for item in coverage.get("pending_adapters") or [])
        max_skew = max(max_skew, int(coverage.get("pending_sample_skew") or 0))
    return {
        "pending_lanes": sorted(lanes),
        "pending_variants": sorted(variants),
        "pending_providers": sorted(providers),
        "pending_adapters": sorted(adapters),
        "pending_sample_skew": max_skew,
        "cross_model": len(variants) >= 2 and len(providers) >= 2,
    }


def _preflight_recommendations(
    findings: list[dict[str, object]],
    summary: Mapping[str, object],
) -> list[str]:
    codes = {str(item.get("code") or "") for item in findings}
    if not any(item.get("severity") == "fail" for item in findings):
        recommendations = ["Dispatch or orchestrate this scope, then require workers to log metadata-only outcomes."]
        if "expired-claims" in codes:
            recommendations.append("Expired claims are safe to reclaim; monitor worker logs for duplicated external work.")
        if "failed-outcomes" in codes:
            recommendations.append("Failed outcomes are present; run agent-recover after this wave if failures are still relevant.")
        if "active-quarantine" in codes:
            recommendations.append("Active quarantines are filtering risky variants, providers, or lanes from worker claims.")
        return recommendations
    recommendations: list[str] = []
    if "no-experiments" in codes or "no-plans" in codes:
        recommendations.append("Create an agent plan, matrix, suite, pipeline advance, or schedule before launching workers.")
    if "pending-run-count" in codes:
        recommendations.append("Schedule more pending work or lower --min-pending-runs for this launch gate.")
    if "stale-claims" in codes:
        recommendations.append("Run agent-watchdog and heartbeat, recover, or let stale workers expire before launching more capacity.")
    if "active-claim-limit" in codes:
        recommendations.append("Wait for active workers to finish or raise --max-active-claims intentionally.")
    if "cross-model-coverage" in codes:
        recommendations.append("Use agent-matrix, agent-suite --mode matrix, or balanced scheduling before a cross-model comparison wave.")
    if "lane-coverage" in codes or "variant-coverage" in codes or "pending-sample-skew" in codes:
        recommendations.append("Use lane-variant-balanced claims or schedule a balanced matrix before dispatch.")
    if "failed-outcomes" in codes:
        recommendations.append("Run agent-recover or clear the failure policy before launching a new worker wave.")
    if "active-quarantine" in codes or "quarantined-pending-runs" in codes:
        recommendations.append("Review active quarantines, then release or schedule alternate model capacity when the incident is resolved.")
    return recommendations or [f"Resolve {int(summary.get('fail') or 0)} preflight finding(s) before dispatch."]


def _preflight_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
    *,
    plan_id: str | None = None,
    run_id: str | None = None,
) -> dict[str, object]:
    finding: dict[str, object] = {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }
    if plan_id:
        finding["plan_id"] = _safe_text_label(plan_id, field="plan_id", max_length=160)
    if run_id:
        finding["run_id"] = _safe_text_label(run_id, field="run_id", max_length=160)
    return finding


def _watchdog_experiment(
    vault: Path,
    root: Path,
    *,
    now: datetime,
    stale_after_seconds: int,
) -> dict[str, object]:
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    outcomes = _load_outcome_records(root)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    dispatches = _load_schema_records(root, "dispatches", AGENT_DISPATCH_SCHEMA)
    holds = _load_schema_records(root, "holds", AGENT_HOLD_SCHEMA)
    quarantines = _load_schema_records(root, "quarantines", AGENT_QUARANTINE_SCHEMA)
    circuits = _load_schema_records(root, "circuits", AGENT_CIRCUIT_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
    latest_claims = _latest_claims_by_run(claims)
    findings: list[dict[str, object]] = []
    pending_runs = 0
    active_claim_count = 0
    stale_claim_count = 0
    expired_claim_count = 0
    experiment = root.name
    for plan in plans:
        plan_id = str(plan.get("plan_id") or "")
        for run in _effective_plan_runs(root, plan):
            run_id = str(run["run_id"])
            if run_id in outcomes_by_run:
                continue
            active_claim = active_claims.get(run_id)
            if active_claim:
                active_claim_count += 1
                if _claim_is_stale(
                    active_claim,
                    heartbeats_by_claim=heartbeats_by_claim,
                    now=now,
                    stale_after_seconds=stale_after_seconds,
                ):
                    stale_claim_count += 1
                    findings.append(
                        _watchdog_finding(
                            "warn",
                            "claim-stale",
                            experiment,
                            f"Claim has not heartbeated recently for run {run_id}.",
                            plan_id=plan_id,
                            run_id=run_id,
                            claim_id=str(active_claim.get("claim_id") or ""),
                        )
                    )
                continue
            latest_claim = latest_claims.get(run_id)
            if latest_claim and _claim_is_expired(
                latest_claim,
                heartbeats_by_claim=heartbeats_by_claim,
                now=now,
            ):
                expired_claim_count += 1
                findings.append(
                    _watchdog_finding(
                        "warn",
                        "claim-expired",
                        experiment,
                        f"Expired claim can be reclaimed for run {run_id}.",
                        plan_id=plan_id,
                        run_id=run_id,
                        claim_id=str(latest_claim.get("claim_id") or ""),
                    )
                )
            else:
                pending_runs += 1
                findings.append(
                    _watchdog_finding(
                        "info",
                        "run-unclaimed",
                        experiment,
                        f"Run is pending and unclaimed: {run_id}.",
                        plan_id=plan_id,
                        run_id=run_id,
                    )
                )
    failed_outcomes = [item for item in outcomes if item.get("status") == "failed"]
    for outcome in failed_outcomes:
        findings.append(
            _watchdog_finding(
                "warn",
                "outcome-failed",
                experiment,
                f"Run has failed outcome metadata: {outcome.get('run_id')}.",
                run_id=str(outcome.get("run_id") or ""),
            )
        )
    if not findings:
        findings.append(
            _watchdog_finding(
                "pass",
                "worker-graph-healthy",
                experiment,
                "No stale claims, expired claims, unclaimed runs, or failed outcomes were found.",
            )
        )
    return {
        "experiment": experiment,
        "path": _relative_vault_path(vault, root),
        "counts": {
            "plans": len(plans),
            "claims": len(claims),
            "heartbeats": len(heartbeats),
            "pending_runs": pending_runs,
            "active_claims": active_claim_count,
            "stale_claims": stale_claim_count,
            "expired_claims": expired_claim_count,
            "failed_outcomes": len(failed_outcomes),
        },
        "findings": findings,
    }


def _watchdog_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
    *,
    plan_id: str | None = None,
    run_id: str | None = None,
    claim_id: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }
    for key, value in (("plan_id", plan_id), ("run_id", run_id), ("claim_id", claim_id)):
        if value:
            payload[key] = _safe_text_label(str(value), field=key, max_length=160)
    return payload


def _capacity_experiment(
    vault: Path,
    root: Path,
    preflight: Mapping[str, object],
    *,
    max_concurrency: int,
    batch_size: int | None,
    target_utilization: float,
    min_batch_size: int,
    latency_window: int,
) -> dict[str, object]:
    counts = preflight.get("counts") if isinstance(preflight.get("counts"), Mapping) else {}
    coverage = preflight.get("coverage") if isinstance(preflight.get("coverage"), Mapping) else {}
    pending_runs = int(counts.get("pending_runs") or 0)
    active_claims = int(counts.get("active_claims") or 0)
    stale_claims = int(counts.get("stale_claims") or 0)
    expired_claims = int(counts.get("expired_claims") or 0)
    failed_outcomes = int(counts.get("failed_outcomes") or 0)
    active_holds = int(counts.get("active_holds") or 0)
    active_quarantines = int(counts.get("active_quarantines") or 0)
    quarantined_pending = int(counts.get("quarantined_pending_runs") or 0)
    target_active = min(max_concurrency, max(1, math.ceil(max_concurrency * target_utilization)))
    available_slots = max(0, target_active - active_claims)
    launch_blocked = active_holds > 0 or stale_claims > 0
    recommended_batch = _capacity_batch_size(
        pending_runs=pending_runs,
        available_slots=available_slots,
        requested_batch=batch_size,
        min_batch_size=min_batch_size,
        max_concurrency=max_concurrency,
        blocked=launch_blocked,
    )
    outcomes = _recent_outcomes_for_capacity(_load_outcome_records(root), limit=latency_window)
    latency_values = _usage_values(outcomes, "latency_ms")
    mean_latency_ms = _rounded_mean(latency_values)
    recommended_ttl = _capacity_claim_ttl(mean_latency_ms)
    status = _capacity_experiment_status(
        pending_runs=pending_runs,
        active_claims=active_claims,
        stale_claims=stale_claims,
        active_holds=active_holds,
        available_slots=available_slots,
        recommended_batch=recommended_batch,
    )
    pending = preflight.get("pending_runs") if isinstance(preflight.get("pending_runs"), list) else []
    quarantined = preflight.get("quarantined_runs") if isinstance(preflight.get("quarantined_runs"), list) else []
    backlogs = {
        "by_lane": _capacity_counts_by(pending, "lane_id"),
        "by_variant": _capacity_counts_by(pending, "variant_id"),
        "by_provider": _capacity_counts_by(pending, "provider"),
        "quarantined_by_provider": _capacity_counts_by(quarantined, "provider"),
    }
    recommendation = {
        "max_concurrency": max_concurrency,
        "target_active_claims": target_active,
        "available_slots": available_slots,
        "batch_size": recommended_batch,
        "claim_strategy": _capacity_claim_strategy(coverage),
        "claim_ttl_seconds": recommended_ttl,
        "heartbeat_after_seconds": max(60, min(recommended_ttl // 3, 900)),
    }
    return {
        "experiment": root.name,
        "path": _relative_vault_path(vault, root),
        "capacity_status": status,
        "counts": {
            "plans": int(counts.get("plans") or 0),
            "scheduled_runs": int(counts.get("scheduled_runs") or 0),
            "pending_runs": pending_runs,
            "completed_runs": int(counts.get("completed_runs") or 0),
            "active_claims": active_claims,
            "stale_claims": stale_claims,
            "expired_claims": expired_claims,
            "failed_outcomes": failed_outcomes,
            "active_holds": active_holds,
            "active_quarantines": active_quarantines,
            "quarantined_pending_runs": quarantined_pending,
        },
        "coverage": dict(coverage),
        "recent_latency": {
            "window": latency_window,
            "sample_count": len(latency_values),
            "mean_latency_ms": mean_latency_ms,
            "max_latency_ms": _rounded_max(latency_values),
        },
        "backlog": backlogs,
        "recommendation": recommendation,
        "bottlenecks": _capacity_bottlenecks(
            status=status,
            counts=counts,
            coverage=coverage,
            available_slots=available_slots,
        ),
    }


def _capacity_batch_size(
    *,
    pending_runs: int,
    available_slots: int,
    requested_batch: int | None,
    min_batch_size: int,
    max_concurrency: int,
    blocked: bool,
) -> int:
    if blocked or pending_runs <= 0 or available_slots <= 0:
        return 0
    ceiling = min(max_concurrency, available_slots, pending_runs)
    if requested_batch is not None:
        ceiling = min(ceiling, requested_batch)
    if ceiling <= 0:
        return 0
    if pending_runs >= min_batch_size and available_slots >= min_batch_size:
        return max(min_batch_size, ceiling)
    return ceiling


def _recent_outcomes_for_capacity(outcomes: list[dict[str, object]], *, limit: int) -> list[dict[str, object]]:
    parsed: list[tuple[datetime, dict[str, object]]] = []
    for outcome in outcomes:
        logged_at = outcome.get("logged_at")
        if not isinstance(logged_at, str):
            continue
        timestamp = _parse_datetime(logged_at)
        if timestamp is None:
            continue
        parsed.append((timestamp, outcome))
    parsed.sort(key=lambda item: item[0])
    return [item[1] for item in parsed[-limit:]]


def _capacity_claim_ttl(mean_latency_ms: float | None) -> int:
    if mean_latency_ms is None:
        return DEFAULT_CLAIM_TTL_SECONDS
    seconds = int(math.ceil((mean_latency_ms / 1000.0) * 3))
    return min(MAX_CLAIM_TTL_SECONDS, max(300, seconds))


def _capacity_experiment_status(
    *,
    pending_runs: int,
    active_claims: int,
    stale_claims: int,
    active_holds: int,
    available_slots: int,
    recommended_batch: int,
) -> str:
    if active_holds:
        return "held"
    if stale_claims:
        return "attention"
    if recommended_batch > 0:
        return "dispatch"
    if pending_runs > 0 and available_slots <= 0:
        return "saturated"
    if active_claims > 0:
        return "draining"
    return "idle"


def _capacity_counts_by(items: list[object], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        if not isinstance(item, Mapping):
            continue
        raw = item.get(key)
        label = slugify(str(raw or "unknown"), fallback="unknown")
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items()))


def _capacity_claim_strategy(coverage: Mapping[str, object]) -> str:
    lanes = coverage.get("pending_lanes") if isinstance(coverage.get("pending_lanes"), list) else []
    variants = coverage.get("pending_variants") if isinstance(coverage.get("pending_variants"), list) else []
    if len(lanes) > 1 and len(variants) > 1:
        return "lane-variant-balanced"
    if len(lanes) > 1:
        return "lane-balanced"
    if len(variants) > 1:
        return "variant-balanced"
    return "fifo"


def _capacity_bottlenecks(
    *,
    status: str,
    counts: Mapping[str, object],
    coverage: Mapping[str, object],
    available_slots: int,
) -> list[dict[str, object]]:
    bottlenecks: list[dict[str, object]] = []
    for key, code, message in (
        ("active_holds", "active-hold", "Active holds block launch capacity."),
        ("stale_claims", "stale-claims", "Stale claims should be heartbeated or recovered before increasing capacity."),
        ("active_quarantines", "active-quarantine", "Active quarantines are reducing claimable work."),
        ("quarantined_pending_runs", "quarantined-pending", "Some pending runs are quarantined and cannot be claimed."),
        ("failed_outcomes", "failed-outcomes", "Failed outcomes should be recovered or reviewed before scaling."),
    ):
        count = int(counts.get(key) or 0)
        if count:
            bottlenecks.append({"code": code, "count": count, "message": message})
    if status == "saturated":
        bottlenecks.append(
            {
                "code": "capacity-saturated",
                "count": int(counts.get("active_claims") or 0),
                "message": "Active claims already fill the target capacity.",
            }
        )
    if int(coverage.get("pending_sample_skew") or 0) > 0:
        bottlenecks.append(
            {
                "code": "pending-skew",
                "count": int(coverage.get("pending_sample_skew") or 0),
                "message": "Pending lane or variant cells are uneven; use balanced claiming.",
            }
        )
    if int(counts.get("pending_runs") or 0) and available_slots <= 0:
        bottlenecks.append(
            {
                "code": "no-open-slots",
                "count": int(counts.get("pending_runs") or 0),
                "message": "Pending work exists but no launch slots are open.",
            }
        )
    return bottlenecks


def _capacity_scope_summary(experiments: list[dict[str, object]]) -> dict[str, object]:
    recommendations = [
        item.get("recommendation")
        for item in experiments
        if isinstance(item.get("recommendation"), Mapping)
    ]
    counts = [
        item.get("counts")
        for item in experiments
        if isinstance(item.get("counts"), Mapping)
    ]
    latency_samples = [
        item.get("recent_latency")
        for item in experiments
        if isinstance(item.get("recent_latency"), Mapping)
    ]
    return {
        "experiments": len(experiments),
        "plans": sum(int(item.get("plans") or 0) for item in counts),
        "pending_runs": sum(int(item.get("pending_runs") or 0) for item in counts),
        "active_claims": sum(int(item.get("active_claims") or 0) for item in counts),
        "stale_claims": sum(int(item.get("stale_claims") or 0) for item in counts),
        "expired_claims": sum(int(item.get("expired_claims") or 0) for item in counts),
        "failed_outcomes": sum(int(item.get("failed_outcomes") or 0) for item in counts),
        "active_holds": sum(int(item.get("active_holds") or 0) for item in counts),
        "active_quarantines": sum(int(item.get("active_quarantines") or 0) for item in counts),
        "quarantined_pending_runs": sum(int(item.get("quarantined_pending_runs") or 0) for item in counts),
        "target_active_claims": sum(int(item.get("target_active_claims") or 0) for item in recommendations),
        "available_slots": sum(int(item.get("available_slots") or 0) for item in recommendations),
        "recommended_batch_size": sum(int(item.get("batch_size") or 0) for item in recommendations),
        "latency_sample_count": sum(int(item.get("sample_count") or 0) for item in latency_samples),
        "bottlenecks": sum(
            len(item.get("bottlenecks") if isinstance(item.get("bottlenecks"), list) else [])
            for item in experiments
        ),
    }


def _capacity_scope_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("active_holds") or 0) or int(summary.get("stale_claims") or 0):
        return "attention"
    if int(summary.get("recommended_batch_size") or 0) > 0:
        return "dispatch"
    if int(summary.get("pending_runs") or 0) > 0 and int(summary.get("available_slots") or 0) <= 0:
        return "saturated"
    if int(summary.get("active_claims") or 0) > 0:
        return "draining"
    return "idle"


def _capacity_scope_recommendations(
    status: str,
    summary: Mapping[str, object],
    experiments: list[dict[str, object]],
) -> list[str]:
    recommendations: list[str] = []
    if not experiments:
        return ["Create an agent plan, matrix, suite, or pipeline before capacity planning."]
    if status == "dispatch":
        recommendations.append(
            f"Launch up to {int(summary.get('recommended_batch_size') or 0)} new claim(s) with agent-orchestrate or agent-dispatch."
        )
    if int(summary.get("active_holds") or 0):
        recommendations.append("Release active holds before launching additional workers.")
    if int(summary.get("stale_claims") or 0):
        recommendations.append("Heartbeat or recover stale claims before increasing concurrency.")
    if int(summary.get("active_quarantines") or 0):
        recommendations.append("Keep quarantined slices out of new dispatches until circuit recovery evidence is fresh.")
    if status == "saturated":
        recommendations.append("Wait for active claims to complete or raise max concurrency after checking worker health.")
    if status == "draining":
        recommendations.append("Wait for claimed work to finish before launching more capacity.")
    if status == "idle":
        recommendations.append("No pending claimable work needs launch capacity.")
    if any(
        (item.get("recommendation") if isinstance(item.get("recommendation"), Mapping) else {}).get("claim_strategy")
        == "lane-variant-balanced"
        for item in experiments
    ):
        recommendations.append("Use lane-variant-balanced claiming to preserve cross-model lane coverage.")
    return recommendations


def _slo_experiment(
    vault: Path,
    root: Path,
    plans: list[dict[str, object]],
    preflight: Mapping[str, object],
    *,
    policy: Mapping[str, object],
) -> dict[str, object]:
    counts = preflight.get("counts") if isinstance(preflight.get("counts"), Mapping) else {}
    outcomes = _slo_scoped_outcomes(root, plans)
    latency_values = _usage_values(outcomes, "latency_ms")
    scheduled = int(counts.get("scheduled_runs") or 0)
    completed = int(counts.get("completed_runs") or 0)
    failed = int(counts.get("failed_outcomes") or 0)
    completion_rate = round(completed / scheduled, 6) if scheduled else None
    failure_rate = round(failed / completed, 6) if completed else 0.0
    metrics = {
        "scheduled_runs": scheduled,
        "completed_runs": completed,
        "pending_runs": int(counts.get("pending_runs") or 0),
        "active_claims": int(counts.get("active_claims") or 0),
        "stale_claims": int(counts.get("stale_claims") or 0),
        "expired_claims": int(counts.get("expired_claims") or 0),
        "failed_outcomes": failed,
        "active_holds": int(counts.get("active_holds") or 0),
        "active_quarantines": int(counts.get("active_quarantines") or 0),
        "quarantined_pending_runs": int(counts.get("quarantined_pending_runs") or 0),
        "completion_rate": completion_rate,
        "failure_rate": failure_rate,
        "latency_sample_count": len(latency_values),
        "mean_latency_ms": _rounded_mean(latency_values),
    }
    findings = _slo_findings(root.name, metrics, policy)
    return {
        "experiment": root.name,
        "path": _relative_vault_path(vault, root),
        "slo_status": _slo_status(
            {
                "fail": sum(1 for item in findings if item.get("severity") == "fail"),
                "warn": sum(1 for item in findings if item.get("severity") == "warn"),
            }
        ),
        "metrics": metrics,
        "findings": findings,
    }


def _slo_scoped_outcomes(root: Path, plans: list[dict[str, object]]) -> list[dict[str, object]]:
    run_ids: set[str] = set()
    for plan in plans:
        try:
            plan_runs = _effective_plan_runs(root, plan)
        except ValueError:
            continue
        run_ids.update(str(run.get("run_id")) for run in plan_runs if run.get("run_id"))
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    if not run_ids:
        return list(outcomes_by_run.values())
    return [outcome for run_id, outcome in outcomes_by_run.items() if run_id in run_ids]


def _slo_findings(
    experiment: str,
    metrics: Mapping[str, object],
    policy: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    scheduled = int(metrics.get("scheduled_runs") or 0)
    if not scheduled:
        findings.append(
            _slo_finding(
                "fail",
                "no-scheduled-work",
                experiment,
                "No scheduled plan work was found for this SLO scope.",
            )
        )
    completion_rate = metrics.get("completion_rate")
    completion_floor = float(policy.get("min_completion_rate") or 0.0)
    if completion_rate is not None and float(completion_rate) < completion_floor:
        findings.append(
            _slo_finding(
                "fail",
                "completion-rate",
                experiment,
                "Completion rate is below the configured SLO.",
                actual=float(completion_rate),
                limit=completion_floor,
            )
        )
    failure_rate = float(metrics.get("failure_rate") or 0.0)
    failure_ceiling = float(policy.get("max_failure_rate") or 0.0)
    if failure_rate > failure_ceiling:
        findings.append(
            _slo_finding(
                "fail",
                "failure-rate",
                experiment,
                "Failure rate exceeds the configured SLO.",
                actual=failure_rate,
                limit=failure_ceiling,
            )
        )
    for key, code, label in (
        ("stale_claims", "stale-claims", "stale claims"),
        ("expired_claims", "expired-claims", "expired claims"),
    ):
        actual = int(metrics.get(key) or 0)
        limit = int(policy.get(f"max_{key}") or 0)
        if actual > limit:
            findings.append(
                _slo_finding(
                    "fail",
                    code,
                    experiment,
                    f"{label.capitalize()} exceed the configured SLO.",
                    actual=actual,
                    limit=limit,
                )
            )
    active_limit = policy.get("max_active_claims")
    if active_limit is not None and int(metrics.get("active_claims") or 0) > int(active_limit):
        findings.append(
            _slo_finding(
                "fail",
                "active-claims",
                experiment,
                "Active claims exceed the configured SLO.",
                actual=int(metrics.get("active_claims") or 0),
                limit=int(active_limit),
            )
        )
    quarantined_limit = policy.get("max_quarantined_pending_runs")
    if quarantined_limit is not None and int(metrics.get("quarantined_pending_runs") or 0) > int(quarantined_limit):
        findings.append(
            _slo_finding(
                "fail",
                "quarantined-pending-runs",
                experiment,
                "Quarantined pending runs exceed the configured SLO.",
                actual=int(metrics.get("quarantined_pending_runs") or 0),
                limit=int(quarantined_limit),
            )
        )
    if bool(policy.get("require_no_active_holds")) and int(metrics.get("active_holds") or 0):
        findings.append(
            _slo_finding(
                "fail",
                "active-holds",
                experiment,
                "Active holds violate the SLO gate.",
                actual=int(metrics.get("active_holds") or 0),
                limit=0,
            )
        )
    if bool(policy.get("require_no_active_quarantines")) and int(metrics.get("active_quarantines") or 0):
        findings.append(
            _slo_finding(
                "fail",
                "active-quarantines",
                experiment,
                "Active quarantines violate the SLO gate.",
                actual=int(metrics.get("active_quarantines") or 0),
                limit=0,
            )
        )
    latency_limit = policy.get("max_mean_latency_ms")
    mean_latency = metrics.get("mean_latency_ms")
    if latency_limit is not None:
        if mean_latency is None:
            findings.append(
                _slo_finding(
                    "warn",
                    "latency-missing",
                    experiment,
                    "No latency usage samples were available for this SLO scope.",
                )
            )
        elif float(mean_latency) > float(latency_limit):
            findings.append(
                _slo_finding(
                    "fail",
                    "mean-latency",
                    experiment,
                    "Mean latency exceeds the configured SLO.",
                    actual=float(mean_latency),
                    limit=float(latency_limit),
                )
            )
    if not findings:
        findings.append(
            _slo_finding(
                "pass",
                "slo-passed",
                experiment,
                "All configured agent SLO checks passed.",
            )
        )
    return findings


def _slo_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
    *,
    actual: float | int | None = None,
    limit: float | int | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }
    if actual is not None:
        payload["actual"] = actual
    if limit is not None:
        payload["limit"] = limit
    return payload


def _slo_scope_summary(
    experiments: list[dict[str, object]],
    findings: list[dict[str, object]],
) -> dict[str, object]:
    metrics = [
        item.get("metrics")
        for item in experiments
        if isinstance(item.get("metrics"), Mapping)
    ]
    return {
        "experiments": len(experiments),
        "scheduled_runs": sum(int(item.get("scheduled_runs") or 0) for item in metrics),
        "completed_runs": sum(int(item.get("completed_runs") or 0) for item in metrics),
        "pending_runs": sum(int(item.get("pending_runs") or 0) for item in metrics),
        "active_claims": sum(int(item.get("active_claims") or 0) for item in metrics),
        "stale_claims": sum(int(item.get("stale_claims") or 0) for item in metrics),
        "expired_claims": sum(int(item.get("expired_claims") or 0) for item in metrics),
        "failed_outcomes": sum(int(item.get("failed_outcomes") or 0) for item in metrics),
        "active_holds": sum(int(item.get("active_holds") or 0) for item in metrics),
        "active_quarantines": sum(int(item.get("active_quarantines") or 0) for item in metrics),
        "quarantined_pending_runs": sum(int(item.get("quarantined_pending_runs") or 0) for item in metrics),
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "warn": sum(1 for item in findings if item.get("severity") == "warn"),
        "fail": sum(1 for item in findings if item.get("severity") == "fail"),
        "findings": len(findings),
    }


def _slo_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("fail") or 0):
        return "fail"
    if int(summary.get("warn") or 0):
        return "pass-with-warnings"
    return "pass"


def _slo_recommendations(
    slo_status: str,
    summary: Mapping[str, object],
    findings: list[dict[str, object]],
) -> list[str]:
    if slo_status == "pass":
        return ["Agent SLOs are passing for the selected scope."]
    codes = {str(item.get("code") or "") for item in findings if item.get("severity") == "fail"}
    recommendations: list[str] = []
    if "completion-rate" in codes:
        recommendations.append("Let active workers finish or run agent-capacity and agent-orchestrate to drain pending work.")
    if "failure-rate" in codes:
        recommendations.append("Run agent-circuit and agent-recover before scaling or promoting the affected slice.")
    if "stale-claims" in codes or "expired-claims" in codes:
        recommendations.append("Run agent-watchdog, heartbeat live workers, or recover stale and expired claims.")
    if "active-holds" in codes:
        recommendations.append("Release active holds only after the operator verifies the incident has cleared.")
    if "active-quarantines" in codes or "quarantined-pending-runs" in codes:
        recommendations.append("Keep quarantines active until fresh recovery evidence is available, then unquarantine deliberately.")
    if "mean-latency" in codes:
        recommendations.append("Reduce concurrency, switch routing, or investigate provider latency before another large wave.")
    if int(summary.get("warn") or 0) and not recommendations:
        recommendations.append("Review SLO warnings before relying on this gate for rollout or promotion.")
    return recommendations or ["Resolve failing SLO findings before launch, promotion, or rollout."]


def _recovery_candidates(
    root: Path,
    *,
    now: datetime,
    stale_after_seconds: int,
    include_failed: bool,
    include_stale: bool,
    include_expired: bool,
) -> list[dict[str, object]]:
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
    latest_claims = _latest_claims_by_run(claims)
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
    candidates: list[dict[str, object]] = []
    seen: set[str] = set()
    for plan in plans:
        plan_id = str(plan.get("plan_id") or "")
        for run in _effective_plan_runs(root, plan):
            run_id = str(run["run_id"])
            if run_id in seen:
                continue
            outcome = outcomes_by_run.get(run_id)
            if include_failed and outcome and outcome.get("status") == "failed":
                candidates.append(
                    _recovery_candidate(
                        root.name,
                        plan_id=plan_id,
                        run=run,
                        reason="failed_outcome",
                        outcome=outcome,
                    )
                )
                seen.add(run_id)
                continue
            if outcome:
                continue
            active_claim = active_claims.get(run_id)
            if (
                include_stale
                and active_claim
                and _claim_is_stale(
                    active_claim,
                    heartbeats_by_claim=heartbeats_by_claim,
                    now=now,
                    stale_after_seconds=stale_after_seconds,
                )
            ):
                candidates.append(
                    _recovery_candidate(
                        root.name,
                        plan_id=plan_id,
                        run=run,
                        reason="stale_claim",
                        claim=active_claim,
                    )
                )
                seen.add(run_id)
                continue
            latest_claim = latest_claims.get(run_id)
            if (
                include_expired
                and latest_claim
                and _claim_is_expired(
                    latest_claim,
                    heartbeats_by_claim=heartbeats_by_claim,
                    now=now,
                )
            ):
                candidates.append(
                    _recovery_candidate(
                        root.name,
                        plan_id=plan_id,
                        run=run,
                        reason="expired_claim",
                        claim=latest_claim,
                    )
                )
                seen.add(run_id)
    return candidates


def _recovery_candidate(
    experiment: str,
    *,
    plan_id: str,
    run: Mapping[str, object],
    reason: str,
    claim: Mapping[str, object] | None = None,
    outcome: Mapping[str, object] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "experiment": experiment,
        "plan_id": _safe_plan_id(plan_id),
        "run_id": _safe_run_id(str(run.get("run_id") or "")),
        "reason": _safe_label(reason),
        "lane_id": run.get("lane_id"),
        "role": run.get("role"),
        "replica": run.get("replica"),
        "variant_id": run.get("variant_id"),
    }
    if claim is not None:
        payload["claim_id"] = claim.get("claim_id")
    if outcome is not None:
        payload["outcome_id"] = outcome.get("outcome_id")
        if isinstance(outcome.get("failure_code"), str):
            payload["failure_code"] = outcome.get("failure_code")
    return {key: value for key, value in payload.items() if value is not None}


def _recovery_entry(
    vault: Path,
    candidate: Mapping[str, object],
    retry: AgentRetryResult,
) -> dict[str, object]:
    return {
        "experiment": retry.experiment,
        "plan_id": candidate.get("plan_id"),
        "reason": candidate.get("reason"),
        "original_run_id": retry.original_run_id,
        "replacement_run_id": retry.replacement_run_id,
        "retry_id": retry.retry_id,
        "retry_path": _relative_vault_path(vault, retry.path),
        "retry_report_path": _relative_vault_path(vault, retry.report_path),
        "replacement_run_path": _relative_vault_path(vault, retry.run.path),
        "variant_id": retry.run.variant_id,
    }


def _recovery_error(candidate: Mapping[str, object], exc: BaseException) -> dict[str, object]:
    payload = {
        "run_id": candidate.get("run_id"),
        "reason": candidate.get("reason"),
        "code": _safe_label(exc.__class__.__name__),
        "message": _safe_text_label(str(exc), field="recovery error", max_length=220),
    }
    return {key: value for key, value in payload.items() if value is not None}


def _recovery_status(
    *,
    candidates: int,
    selected: int,
    retries: int,
    errors: int,
) -> str:
    if errors and retries:
        return "partial"
    if errors:
        return "failed"
    if retries and selected < candidates:
        return "recovered-partial"
    if retries:
        return "recovered"
    if candidates:
        return "capped-at-zero"
    return "clean"


def _recovery_recommendations(
    status: str,
    candidate_count: int,
    selected_count: int,
    retry_count: int,
) -> list[str]:
    if status == "clean":
        return ["No failed, stale, or expired plan work required recovery."]
    recommendations = []
    if retry_count:
        recommendations.append("Run agent-orchestrate or agent-dispatch to hand replacement runs to workers.")
    if selected_count < candidate_count:
        recommendations.append("Increase --max-retries or run agent-recover again to process remaining candidates.")
    if status in {"failed", "partial"}:
        recommendations.append("Inspect recovery errors before launching more worker capacity.")
    return recommendations or ["Review recovery candidates before retrying work."]


def _cycle_scope(
    *,
    experiment: str | None,
    plan_id: str | None,
    suite_id: str | None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "experiment": slugify(experiment, fallback="all") if experiment else "all",
    }
    if plan_id:
        payload["plan_id"] = _safe_plan_id(plan_id)
    if suite_id:
        payload["suite_id"] = _safe_run_id(suite_id)
    return payload


def _cycle_artifact_ref(
    vault: Path,
    artifact: str,
    artifact_id: str,
    path: Path,
    report_path: Path,
    *,
    status: str | None = None,
    summary: Mapping[str, object] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "artifact": _safe_label(artifact),
        "artifact_id": _safe_text_label(artifact_id, field="artifact_id", max_length=160),
        "path": _relative_vault_path(vault, path),
        "report_path": _relative_vault_path(vault, report_path),
    }
    if status:
        payload["status"] = _safe_text_label(status, field="artifact status", max_length=80)
    if summary is not None:
        payload["summary"] = dict(summary)
    return payload


def _cycle_summary(
    *,
    recovery: AgentRecoveryResult | None,
    orchestration: AgentOrchestrationResult | None,
    watchdog: AgentWatchdogResult,
    status: AgentStatusResult,
) -> dict[str, object]:
    status_summary = status.payload["summary"] if isinstance(status.payload.get("summary"), dict) else {}
    watchdog_summary = watchdog.payload["summary"] if isinstance(watchdog.payload.get("summary"), dict) else {}
    recovery_summary = (
        recovery.payload["summary"]
        if recovery is not None and isinstance(recovery.payload.get("summary"), dict)
        else {}
    )
    orchestration_summary = (
        orchestration.payload["summary"]
        if orchestration is not None and isinstance(orchestration.payload.get("summary"), dict)
        else {}
    )
    return {
        "recovered_runs": int(recovery_summary.get("retry_count") or 0),
        "recovery_candidates": int(recovery_summary.get("candidate_count") or 0),
        "dispatched_runs": int(orchestration_summary.get("claimed_count") or 0),
        "work_packets": int(orchestration_summary.get("work_packet_count") or 0),
        "active_holds": int(orchestration_summary.get("active_holds") or status_summary.get("active_holds") or 0),
        "watchdog_needs_attention": bool(watchdog.payload["summary"].get("needs_attention")),
        "watchdog_findings": int(watchdog_summary.get("findings") or 0),
        "pending_plan_runs": int(status_summary.get("pending_plan_runs") or 0),
        "claimed_plan_runs": int(status_summary.get("claimed_plan_runs") or 0),
        "expired_claims": int(status_summary.get("expired_claims") or 0),
        "failed_outcomes": int(status_summary.get("failed_outcomes") or 0),
    }


def _cycle_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("recovered_runs") or 0) or int(summary.get("dispatched_runs") or 0):
        return "acted"
    if int(summary.get("active_holds") or 0):
        return "attention"
    if bool(summary.get("watchdog_needs_attention")):
        return "attention"
    if int(summary.get("pending_plan_runs") or 0):
        return "pending"
    if int(summary.get("claimed_plan_runs") or 0):
        return "draining"
    return "idle"


def _cycle_recommendations(
    cycle_status: str,
    summary: Mapping[str, object],
    has_work_scope: bool,
) -> list[str]:
    recommendations: list[str] = []
    if int(summary.get("recovered_runs") or 0):
        recommendations.append("Dispatch recovered replacement runs to workers, then ingest metadata-only results.")
    if int(summary.get("dispatched_runs") or 0):
        recommendations.append("Send generated work packets to workers and monitor heartbeats before TTL expiry.")
    if int(summary.get("active_holds") or 0):
        recommendations.append("Release active agent holds before launching more worker capacity.")
    if bool(summary.get("watchdog_needs_attention")):
        recommendations.append("Review watchdog findings for stale claims, expired claims, failed outcomes, or unclaimed runs.")
    if not has_work_scope and int(summary.get("pending_plan_runs") or 0):
        recommendations.append("Run agent-cycle with --plan-id or --suite-id to fill pending worker capacity.")
    if cycle_status == "idle":
        recommendations.append("No immediate control-loop action was required.")
    return recommendations


def _bounded_loop_cycles(value: object) -> int:
    count = _positive_int(value, field="max_cycles")
    if count > MAX_AGENT_LOOP_CYCLES:
        raise ValueError(f"max_cycles must be {MAX_AGENT_LOOP_CYCLES} or fewer")
    return count


def _loop_cycle_ref(vault: Path, index: int, cycle: AgentCycleResult) -> dict[str, object]:
    return {
        "index": index,
        "cycle_id": cycle.cycle_id,
        "cycle_status": cycle.payload["cycle_status"],
        "path": _relative_vault_path(vault, cycle.path),
        "report_path": _relative_vault_path(vault, cycle.report_path),
        "summary": dict(cycle.payload["summary"]),
    }


def _loop_summary(
    cycles: list[dict[str, object]],
    *,
    requested_cycles: int,
    stop_reason: str,
) -> dict[str, object]:
    final_summary = (
        cycles[-1].get("summary")
        if cycles and isinstance(cycles[-1].get("summary"), dict)
        else {}
    )
    statuses = [str(item.get("cycle_status") or "") for item in cycles]
    cycle_summaries = [
        item.get("summary")
        for item in cycles
        if isinstance(item.get("summary"), dict)
    ]
    return {
        "requested_cycles": requested_cycles,
        "executed_cycles": len(cycles),
        "acted_cycles": sum(1 for status in statuses if status == "acted"),
        "idle_cycles": sum(1 for status in statuses if status == "idle"),
        "attention_cycles": sum(1 for status in statuses if status == "attention"),
        "draining_cycles": sum(1 for status in statuses if status == "draining"),
        "pending_cycles": sum(1 for status in statuses if status == "pending"),
        "recovered_runs": sum(int(item.get("recovered_runs") or 0) for item in cycle_summaries),
        "dispatched_runs": sum(int(item.get("dispatched_runs") or 0) for item in cycle_summaries),
        "work_packets": sum(int(item.get("work_packets") or 0) for item in cycle_summaries),
        "final_cycle_status": statuses[-1] if statuses else "none",
        "pending_plan_runs": int(final_summary.get("pending_plan_runs") or 0),
        "claimed_plan_runs": int(final_summary.get("claimed_plan_runs") or 0),
        "expired_claims": int(final_summary.get("expired_claims") or 0),
        "failed_outcomes": int(final_summary.get("failed_outcomes") or 0),
        "watchdog_findings": int(final_summary.get("watchdog_findings") or 0),
        "stop_reason": stop_reason,
    }


def _loop_status(summary: Mapping[str, object]) -> str:
    final_status = str(summary.get("final_cycle_status") or "")
    if final_status == "attention":
        return "attention"
    if int(summary.get("acted_cycles") or 0):
        return "acted"
    if final_status in {"draining", "pending"}:
        return final_status
    return "idle"


def _loop_recommendations(
    loop_status: str,
    summary: Mapping[str, object],
    has_work_scope: bool,
) -> list[str]:
    recommendations: list[str] = []
    if (
        str(summary.get("stop_reason") or "") == "max-cycles"
        and int(summary.get("acted_cycles") or 0) == int(summary.get("executed_cycles") or 0)
    ):
        recommendations.append("Run another agent-loop pass if worker capacity should keep filling.")
    if int(summary.get("claimed_plan_runs") or 0):
        recommendations.append("Wait for workers to heartbeat or log outcomes before expecting more dispatch progress.")
    if int(summary.get("pending_plan_runs") or 0):
        if has_work_scope:
            recommendations.append("Raise --max-concurrency or run again after claimed work completes to drain pending runs.")
        else:
            recommendations.append("Run agent-loop with --plan-id or --suite-id to schedule pending plan work.")
    if int(summary.get("expired_claims") or 0) or int(summary.get("failed_outcomes") or 0):
        recommendations.append("Inspect watchdog findings and let recovery create bounded replacement runs.")
    if int(summary.get("watchdog_findings") or 0) and loop_status == "attention":
        recommendations.append("Resolve watchdog attention before launching more worker capacity.")
    if loop_status == "idle" and not recommendations:
        recommendations.append("No further metadata-only loop action was required.")
    return recommendations or ["Review the loop report before launching another bounded pass."]


def _hold_scopes(scopes: tuple[str, ...] | None) -> tuple[str, ...]:
    if not scopes:
        return ("all",)
    normalized: list[str] = []
    for item in scopes:
        label = slugify(str(item), fallback="scope")
        if label not in AGENT_HOLD_SCOPES:
            raise ValueError(
                "hold scope must be one of: " + ", ".join(AGENT_HOLD_SCOPES)
            )
        if label not in normalized:
            normalized.append(label)
    if "all" in normalized:
        return ("all",)
    return tuple(normalized)


def _hold_ttl(ttl_seconds: int | None) -> int | None:
    if ttl_seconds is None:
        return None
    ttl = _positive_int(ttl_seconds, field="hold TTL")
    if ttl > MAX_AGENT_HOLD_TTL_SECONDS:
        raise ValueError(f"hold TTL must be {MAX_AGENT_HOLD_TTL_SECONDS} seconds or fewer")
    return ttl


def _quarantine_ttl(ttl_seconds: int | None) -> int | None:
    if ttl_seconds is None:
        return None
    ttl = _positive_int(ttl_seconds, field="quarantine TTL")
    if ttl > MAX_AGENT_QUARANTINE_TTL_SECONDS:
        raise ValueError(
            f"quarantine TTL must be {MAX_AGENT_QUARANTINE_TTL_SECONDS} seconds or fewer"
        )
    return ttl


def _quarantine_target(
    *,
    variant_ids: tuple[str, ...] | None = None,
    providers: tuple[str, ...] | None = None,
    lanes: tuple[str, ...] | None = None,
    require_non_empty: bool = True,
) -> dict[str, object]:
    target = {
        "variant_ids": _quarantine_labels(variant_ids, field="variant_id", kind="label"),
        "providers": _quarantine_labels(providers, field="provider", kind="provider"),
        "lanes": _quarantine_labels(lanes, field="lane", kind="label"),
    }
    if require_non_empty and not any(target.values()):
        raise ValueError("agent quarantine requires at least one variant, provider, or lane target")
    return target


def _quarantine_labels(
    values: tuple[str, ...] | None,
    *,
    field: str,
    kind: str,
) -> list[str]:
    if not values:
        return []
    normalized: list[str] = []
    for value in values:
        label = (
            _safe_provider(str(value))
            if kind == "provider"
            else _safe_label(str(value))
        )
        if label not in normalized:
            normalized.append(label)
    return normalized


def _hold_experiment_payload(root: Path) -> dict[str, object]:
    runs = _load_run_records(root)
    if runs:
        return _spec_from_run(runs[-1]).as_dict()
    return {
        "schema": EXPERIMENT_CONFIG_SCHEMA,
        "name": root.name,
        "slug": root.name,
        "description": "",
    }


def _active_agent_holds(
    root: Path,
    *,
    scopes: tuple[str, ...] = ("all",),
    now: datetime | None = None,
) -> list[dict[str, object]]:
    moment = now or _utc_now()
    requested_scopes = _hold_scopes(scopes)
    active: dict[str, dict[str, object]] = {}
    records = sorted(
        _load_schema_records(root, "holds", AGENT_HOLD_SCHEMA),
        key=lambda item: (str(item.get("generated_at") or ""), str(item.get("hold_id") or "")),
    )
    for record in records:
        action = str(record.get("action") or "")
        if action == "hold":
            hold_id = str(record.get("hold_id") or "")
            if hold_id and not _hold_is_expired(record, now=moment):
                active[hold_id] = record
            continue
        if action != "release":
            continue
        released_ids = [
            str(item)
            for item in (record.get("released_hold_ids") if isinstance(record.get("released_hold_ids"), list) else [])
            if item
        ]
        if released_ids:
            for hold_id in released_ids:
                active.pop(hold_id, None)
            continue
        release_scopes = _hold_record_scopes(record)
        for hold_id, hold_record in list(active.items()):
            if _hold_scopes_overlap(_hold_record_scopes(hold_record), release_scopes):
                active.pop(hold_id, None)
    summaries = [
        _agent_hold_summary(record, experiment=root.name)
        for record in active.values()
        if not _hold_is_expired(record, now=moment)
        and _hold_scopes_overlap(_hold_record_scopes(record), requested_scopes)
    ]
    return sorted(summaries, key=lambda item: str(item.get("generated_at") or ""))


def _active_holds_for_plan_refs(
    plan_refs: list[dict[str, object]],
    *,
    scopes: tuple[str, ...],
    now: datetime,
) -> list[dict[str, object]]:
    by_id: dict[str, dict[str, object]] = {}
    for ref in plan_refs:
        root = ref.get("root")
        if not isinstance(root, Path):
            continue
        for hold in _active_agent_holds(root, scopes=scopes, now=now):
            hold_id = str(hold.get("hold_id") or "")
            if hold_id:
                by_id[hold_id] = hold
    return sorted(by_id.values(), key=lambda item: str(item.get("generated_at") or ""))


def _raise_for_active_holds(root: Path, *, scopes: tuple[str, ...]) -> None:
    active = _active_agent_holds(root, scopes=scopes)
    if not active:
        return
    hold_ids = ", ".join(str(item.get("hold_id") or "") for item in active)
    scope_text = ",".join(_hold_scopes(scopes))
    raise ValueError(f"active agent hold blocks {scope_text}: {hold_ids}")


def _hold_record_scopes(record: Mapping[str, object]) -> tuple[str, ...]:
    raw = record.get("scopes")
    if isinstance(raw, list):
        values = tuple(str(item) for item in raw if item)
    else:
        values = ("all",)
    return _hold_scopes(values)


def _hold_scopes_overlap(left: tuple[str, ...], right: tuple[str, ...]) -> bool:
    if "all" in left or "all" in right:
        return True
    return bool(set(left) & set(right))


def _hold_is_expired(record: Mapping[str, object], *, now: datetime) -> bool:
    expires_at = record.get("expires_at")
    if not isinstance(expires_at, str) or not expires_at:
        return False
    parsed = _parse_datetime(expires_at)
    return parsed is not None and parsed <= now


def _agent_hold_summary(record: Mapping[str, object], *, experiment: str) -> dict[str, object]:
    return {
        "hold_id": record.get("hold_id"),
        "experiment": experiment,
        "hold_status": record.get("hold_status"),
        "action": record.get("action"),
        "scopes": list(_hold_record_scopes(record)),
        "reason": record.get("reason"),
        "operator": record.get("operator"),
        "generated_at": record.get("generated_at"),
        "expires_at": record.get("expires_at"),
    }


def _active_agent_quarantines(
    root: Path,
    *,
    now: datetime | None = None,
) -> list[dict[str, object]]:
    moment = now or _utc_now()
    active: dict[str, dict[str, object]] = {}
    records = sorted(
        _load_schema_records(root, "quarantines", AGENT_QUARANTINE_SCHEMA),
        key=lambda item: (str(item.get("generated_at") or ""), str(item.get("quarantine_id") or "")),
    )
    for record in records:
        action = str(record.get("action") or "")
        if action == "quarantine":
            quarantine_id = str(record.get("quarantine_id") or "")
            if quarantine_id and not _quarantine_is_expired(record, now=moment):
                active[quarantine_id] = record
            continue
        if action != "release":
            continue
        released_ids = [
            str(item)
            for item in (
                record.get("released_quarantine_ids")
                if isinstance(record.get("released_quarantine_ids"), list)
                else []
            )
            if item
        ]
        if released_ids:
            for quarantine_id in released_ids:
                active.pop(quarantine_id, None)
            continue
        release_target = _quarantine_record_target(record)
        for quarantine_id, quarantine_record in list(active.items()):
            if _quarantine_targets_overlap(_quarantine_record_target(quarantine_record), release_target):
                active.pop(quarantine_id, None)
    summaries = [
        _agent_quarantine_summary(record, experiment=root.name)
        for record in active.values()
        if not _quarantine_is_expired(record, now=moment)
    ]
    return sorted(summaries, key=lambda item: str(item.get("generated_at") or ""))


def _agent_quarantine_summary(record: Mapping[str, object], *, experiment: str) -> dict[str, object]:
    return {
        "quarantine_id": record.get("quarantine_id"),
        "experiment": experiment,
        "quarantine_status": record.get("quarantine_status"),
        "action": record.get("action"),
        "target": _quarantine_record_target(record),
        "reason": record.get("reason"),
        "operator": record.get("operator"),
        "generated_at": record.get("generated_at"),
        "expires_at": record.get("expires_at"),
    }


def _quarantine_record_target(record: Mapping[str, object]) -> dict[str, object]:
    raw = record.get("target")
    if not isinstance(raw, Mapping):
        return {"variant_ids": [], "providers": [], "lanes": []}
    return {
        "variant_ids": [
            _safe_label(str(item))
            for item in (raw.get("variant_ids") if isinstance(raw.get("variant_ids"), list) else [])
            if item
        ],
        "providers": [
            _safe_provider(str(item))
            for item in (raw.get("providers") if isinstance(raw.get("providers"), list) else [])
            if item
        ],
        "lanes": [
            _safe_label(str(item))
            for item in (raw.get("lanes") if isinstance(raw.get("lanes"), list) else [])
            if item
        ],
    }


def _quarantine_targets_overlap(
    record_target: Mapping[str, object],
    query_target: Mapping[str, object],
) -> bool:
    has_query = False
    for key in ("variant_ids", "providers", "lanes"):
        query_values = {str(item) for item in query_target.get(key, []) if item}
        if not query_values:
            continue
        has_query = True
        record_values = {str(item) for item in record_target.get(key, []) if item}
        if not record_values or not (record_values & query_values):
            return False
    return has_query


def _quarantine_is_expired(record: Mapping[str, object], *, now: datetime) -> bool:
    expires_at = record.get("expires_at")
    if not isinstance(expires_at, str) or not expires_at:
        return False
    parsed = _parse_datetime(expires_at)
    return parsed is not None and parsed <= now


def _run_quarantine_summaries(
    run: Mapping[str, object],
    selected: Mapping[str, object],
    quarantines: list[dict[str, object]],
) -> list[dict[str, object]]:
    return [
        quarantine
        for quarantine in quarantines
        if _quarantine_matches_run(quarantine, run, selected)
    ]


def _quarantine_matches_run(
    quarantine: Mapping[str, object],
    run: Mapping[str, object],
    selected: Mapping[str, object],
) -> bool:
    target = quarantine.get("target") if isinstance(quarantine.get("target"), Mapping) else {}
    checks: list[bool] = []
    variant_ids = {str(item) for item in target.get("variant_ids", []) if item}
    providers = {str(item) for item in target.get("providers", []) if item}
    lanes = {str(item) for item in target.get("lanes", []) if item}
    if variant_ids:
        checks.append(str(run.get("variant_id") or selected.get("id") or "") in variant_ids)
    if providers:
        checks.append(str(selected.get("provider") or "") in providers)
    if lanes:
        checks.append(str(run.get("lane_id") or "") in lanes)
    return bool(checks) and all(checks)


def _circuit_group(value: str | None) -> str:
    group = slugify(str(value or "provider"), fallback="provider")
    if group not in AGENT_CIRCUIT_GROUPS:
        raise ValueError("circuit group must be one of: " + ", ".join(AGENT_CIRCUIT_GROUPS))
    return group


def _circuit_group_rows(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
    *,
    runs_by_id: Mapping[str, dict[str, object]],
    group_by: str,
    min_outcomes: int,
    max_failure_rate: float,
    max_mean_latency_ms: float | None,
    max_mean_cost_usd: float | None,
    min_primary_metric: float | None,
) -> list[dict[str, object]]:
    groups: dict[str, list[dict[str, object]]] = {}
    for outcome in outcomes:
        group_value = _circuit_group_value(outcome, runs_by_id=runs_by_id, group_by=group_by)
        groups.setdefault(group_value, []).append(outcome)
    rows = [
        _circuit_group_row(
            spec,
            group_value,
            group_outcomes,
            group_by=group_by,
            min_outcomes=min_outcomes,
            max_failure_rate=max_failure_rate,
            max_mean_latency_ms=max_mean_latency_ms,
            max_mean_cost_usd=max_mean_cost_usd,
            min_primary_metric=min_primary_metric,
        )
        for group_value, group_outcomes in sorted(groups.items())
    ]
    return rows


def _circuit_group_value(
    outcome: Mapping[str, object],
    *,
    runs_by_id: Mapping[str, dict[str, object]],
    group_by: str,
) -> str:
    run_id = outcome.get("run_id")
    run = runs_by_id.get(str(run_id)) if isinstance(run_id, str) else None
    variant = outcome.get("variant") if isinstance(outcome.get("variant"), Mapping) else {}
    if group_by == "provider":
        return _safe_provider(str(variant.get("provider") or "unknown"))
    if group_by == "variant":
        return slugify(str(variant.get("id") or _outcome_variant_id(outcome) or "unknown"), fallback="unknown")
    lane = _run_lane_context(run)
    return _safe_label(str(lane.get("lane_id") or "default"))


def _circuit_group_row(
    spec: ExperimentSpec,
    group_value: str,
    outcomes: list[dict[str, object]],
    *,
    group_by: str,
    min_outcomes: int,
    max_failure_rate: float,
    max_mean_latency_ms: float | None,
    max_mean_cost_usd: float | None,
    min_primary_metric: float | None,
) -> dict[str, object]:
    outcome_count = len(outcomes)
    failed = sum(1 for item in outcomes if item.get("status") == "failed")
    succeeded = sum(1 for item in outcomes if item.get("status") == "succeeded")
    failure_rate = round(failed / outcome_count, 6) if outcome_count else None
    metric_values = [
        float(metrics[spec.primary_metric.name])
        for metrics in (
            outcome.get("metrics")
            for outcome in outcomes
            if isinstance(outcome.get("metrics"), Mapping)
        )
        if isinstance(metrics.get(spec.primary_metric.name), (int, float))
        and math.isfinite(float(metrics[spec.primary_metric.name]))
    ]
    metric_mean = _rounded_mean(metric_values)
    latency_mean = _rounded_mean(_usage_values(outcomes, "latency_ms"))
    cost_mean = _rounded_mean(_usage_values(outcomes, "cost_usd"))
    failures: list[str] = []
    warnings: list[str] = []
    if outcome_count < min_outcomes:
        warnings.append("insufficient-outcomes")
    if outcome_count >= min_outcomes and failure_rate is not None and failure_rate > max_failure_rate:
        failures.append("failure-rate")
    if max_mean_latency_ms is not None and latency_mean is not None and latency_mean > max_mean_latency_ms:
        failures.append("latency")
    if max_mean_cost_usd is not None and cost_mean is not None and cost_mean > max_mean_cost_usd:
        failures.append("cost")
    if _circuit_metric_breaches(
        metric_mean,
        min_primary_metric,
        direction=spec.primary_metric.direction,
    ):
        failures.append("primary-metric")
    circuit_state = "tripped" if failures else "watch" if warnings else "healthy"
    return {
        "group_by": group_by,
        "group": group_value,
        "circuit_state": circuit_state,
        "outcome_count": outcome_count,
        "succeeded": succeeded,
        "failed": failed,
        "failure_rate": failure_rate,
        "primary_metric_count": len(metric_values),
        "primary_metric_mean": metric_mean,
        "mean_latency_ms": latency_mean,
        "mean_cost_usd": cost_mean,
        "failures": failures,
        "warnings": warnings,
    }


def _circuit_metric_breaches(
    metric_mean: float | None,
    threshold: float | None,
    *,
    direction: str,
) -> bool:
    if metric_mean is None or threshold is None:
        return False
    if direction == "maximize":
        return metric_mean < threshold
    return metric_mean > threshold


def _circuit_findings(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    if not rows:
        return [
            _circuit_finding(
                "warn",
                "no-outcomes",
                "all",
                "No outcome metadata was available for circuit breaker evaluation.",
            )
        ]
    for row in rows:
        group = str(row.get("group") or "unknown")
        for code in row.get("failures", []) if isinstance(row.get("failures"), list) else []:
            findings.append(
                _circuit_finding(
                    "fail",
                    str(code),
                    group,
                    f"Circuit breaker tripped for {row.get('group_by')} {group}.",
                )
            )
        for code in row.get("warnings", []) if isinstance(row.get("warnings"), list) else []:
            findings.append(
                _circuit_finding(
                    "warn",
                    str(code),
                    group,
                    f"Circuit breaker needs more evidence for {row.get('group_by')} {group}.",
                )
            )
    if not any(item.get("severity") == "fail" for item in findings):
        findings.append(
            _circuit_finding(
                "pass",
                "circuit-healthy",
                "all",
                "No group exceeded configured circuit breaker thresholds.",
            )
        )
    return findings


def _circuit_finding(
    severity: str,
    code: str,
    group: str,
    message: str,
) -> dict[str, object]:
    return {
        "severity": severity,
        "code": _safe_label(code),
        "group": _safe_text_label(group, field="circuit group", max_length=120),
        "message": message,
    }


def _circuit_recommendations(
    circuit_status: str,
    findings: list[dict[str, object]],
    actions: list[dict[str, object]],
) -> list[str]:
    codes = {str(item.get("code") or "") for item in findings}
    recommendations: list[str] = []
    if circuit_status == "tripped":
        if actions:
            recommendations.append("Keep quarantines active until fresh outcomes show the failed slice has recovered.")
        else:
            recommendations.append("Rerun with --quarantine-on-trip or manually quarantine failed provider, variant, or lane groups.")
        if "failure-rate" in codes:
            recommendations.append("Inspect adapter health, tool errors, and credential leases for the tripped group.")
        if "latency" in codes or "cost" in codes:
            recommendations.append("Lower concurrency or route traffic away from expensive or slow groups before the next worker wave.")
        if "primary-metric" in codes:
            recommendations.append("Run agent-compare, agent-drift, and agent-curriculum before promoting this group again.")
    elif circuit_status == "watch":
        recommendations.append("Collect more outcomes before automatically quarantining under-sampled groups.")
    else:
        recommendations.append("Circuit breaker thresholds are currently healthy for this scope.")
    return recommendations


def _orchestration_plan_refs(
    vault: Path,
    *,
    plan_id: str | None,
    suite_id: str | None,
) -> list[dict[str, object]]:
    if plan_id:
        safe_plan = _safe_plan_id(plan_id)
        plan_path, plan = _load_plan_record(vault, safe_plan)
        return [_orchestration_plan_ref(vault, plan_path, plan)]
    if not suite_id:
        raise ValueError("suite_id is required when plan_id is omitted")
    safe_suite = _safe_run_id(suite_id)
    suite_path, suite = _load_suite_record(vault, safe_suite)
    raw_plans = suite.get("plans")
    if not isinstance(raw_plans, list) or not raw_plans:
        raise ValueError("agent suite record has no plans to orchestrate")
    refs: list[dict[str, object]] = []
    for item in raw_plans:
        if not isinstance(item, Mapping):
            continue
        raw_plan_id = item.get("plan_id")
        if not isinstance(raw_plan_id, str):
            continue
        plan_path, plan = _load_plan_record(vault, raw_plan_id)
        ref = _orchestration_plan_ref(vault, plan_path, plan)
        ref["suite_id"] = safe_suite
        ref["suite_path"] = _relative_vault_path(vault, suite_path)
        if isinstance(item.get("case_id"), str):
            ref["case_id"] = _safe_label(str(item["case_id"]))
        refs.append(ref)
    if not refs:
        raise ValueError("agent suite record has no valid plans to orchestrate")
    return refs


def _orchestration_plan_ref(
    vault: Path,
    plan_path: Path,
    plan: Mapping[str, object],
) -> dict[str, object]:
    experiment = _plan_experiment(plan)
    plan_id = str(plan.get("plan_id") or "")
    _safe_plan_id(plan_id)
    return {
        "plan_id": plan_id,
        "plan": plan,
        "plan_path": plan_path,
        "plan_ref": _relative_vault_path(vault, plan_path),
        "experiment": experiment,
        "root": plan_path.parent.parent,
    }


def _orchestration_plan_summary(
    vault: Path,
    ref: Mapping[str, object],
    *,
    lane_id: str | None,
    now: datetime,
    stale_after_seconds: int,
) -> dict[str, object]:
    root = ref.get("root")
    plan = ref.get("plan")
    experiment = ref.get("experiment") if isinstance(ref.get("experiment"), dict) else {}
    if not isinstance(root, Path) or not isinstance(plan, Mapping):
        raise ValueError("orchestration plan reference is invalid")
    outcomes_by_run = _latest_outcomes_by_run(_load_outcome_records(root))
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=now)
    latest_claims = _latest_claims_by_run(claims)
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats)
    runs = [
        item for item in _effective_plan_runs(root, plan)
        if lane_id is None or item["lane_id"] == lane_id
    ]
    completed = 0
    succeeded = 0
    failed = 0
    active = 0
    stale = 0
    expired = 0
    pending = 0
    for run in runs:
        run_id = str(run["run_id"])
        outcome = outcomes_by_run.get(run_id)
        if outcome:
            completed += 1
            if outcome.get("status") == "failed":
                failed += 1
            else:
                succeeded += 1
            continue
        active_claim = active_claims.get(run_id)
        if active_claim:
            active += 1
            if _claim_is_stale(
                active_claim,
                heartbeats_by_claim=heartbeats_by_claim,
                now=now,
                stale_after_seconds=stale_after_seconds,
            ):
                stale += 1
            continue
        latest_claim = latest_claims.get(run_id)
        if latest_claim and _claim_is_expired(
            latest_claim,
            heartbeats_by_claim=heartbeats_by_claim,
            now=now,
        ):
            expired += 1
        pending += 1
    return {
        "plan_id": ref["plan_id"],
        "experiment": experiment.get("slug"),
        "case_id": ref.get("case_id"),
        "plan_path": ref.get("plan_ref"),
        "lane_id": lane_id,
        "expected_runs": len(runs),
        "completed_runs": completed,
        "succeeded_runs": succeeded,
        "failed_runs": failed,
        "active_claims": active,
        "stale_claims": stale,
        "expired_claims": expired,
        "pending_runs": pending,
        "completion_ratio": round(completed / len(runs), 6) if runs else 0.0,
    }


def _orchestration_totals(plans: list[dict[str, object]]) -> dict[str, object]:
    return {
        "plan_count": len(plans),
        "expected_runs": sum(int(item.get("expected_runs") or 0) for item in plans),
        "completed_runs": sum(int(item.get("completed_runs") or 0) for item in plans),
        "succeeded_runs": sum(int(item.get("succeeded_runs") or 0) for item in plans),
        "failed_runs": sum(int(item.get("failed_runs") or 0) for item in plans),
        "active_claims": sum(int(item.get("active_claims") or 0) for item in plans),
        "stale_claims": sum(int(item.get("stale_claims") or 0) for item in plans),
        "expired_claims": sum(int(item.get("expired_claims") or 0) for item in plans),
        "pending_runs": sum(int(item.get("pending_runs") or 0) for item in plans),
    }


def _orchestration_scope(
    *,
    plan_id: str | None,
    suite_id: str | None,
    plan_refs: list[dict[str, object]],
) -> dict[str, object]:
    experiments = sorted(
        {
            str(ref.get("experiment", {}).get("slug"))
            for ref in plan_refs
            if isinstance(ref.get("experiment"), dict)
            and isinstance(ref.get("experiment", {}).get("slug"), str)
        }
    )
    payload: dict[str, object] = {
        "mode": "suite" if suite_id else "plan",
        "experiments": experiments,
        "plan_count": len(plan_refs),
    }
    if plan_id:
        payload["plan_id"] = _safe_plan_id(plan_id)
    if suite_id:
        payload["suite_id"] = _safe_run_id(suite_id)
    return payload


def _orchestration_status(
    *,
    before_summary: Mapping[str, object],
    after_summary: Mapping[str, object],
    dispatch_count: int,
    max_concurrency: int,
    active_holds: list[dict[str, object]],
) -> str:
    if active_holds:
        return "blocked-by-hold"
    pending_after = int(after_summary.get("pending_runs") or 0)
    active_after = int(after_summary.get("active_claims") or 0)
    pending_before = int(before_summary.get("pending_runs") or 0)
    active_before = int(before_summary.get("active_claims") or 0)
    if dispatch_count and pending_after and active_after >= max_concurrency:
        return "dispatched-at-capacity"
    if dispatch_count and pending_after:
        return "dispatched-partial"
    if dispatch_count:
        return "dispatched"
    if pending_after == 0 and active_after == 0:
        return "complete"
    if pending_after == 0:
        return "draining"
    if active_before >= max_concurrency and pending_before:
        return "at-capacity"
    return "idle"


def _orchestration_recommendations(
    status: str,
    summary: Mapping[str, object],
) -> list[str]:
    recommendations: list[str] = []
    if int(summary.get("active_holds") or 0):
        recommendations.append("Release active agent holds before dispatching more worker claims.")
    if int(summary.get("stale_claims") or 0):
        recommendations.append("Run agent-watchdog and heartbeat or retry stale worker claims.")
    if int(summary.get("expired_claims") or 0):
        recommendations.append("Expired claims are reclaimable; run another agent-orchestrate pass.")
    if int(summary.get("dispatch_count") or 0):
        recommendations.append("Hand the generated work packets to workers and ingest metadata-only results with agent-ingest.")
    if status == "at-capacity":
        recommendations.append("Wait for workers to heartbeat or finish before dispatching more runs.")
    elif status in {"dispatched-at-capacity", "dispatched-partial"}:
        recommendations.append("Run agent-orchestrate again after worker results arrive to drain remaining pending runs.")
    elif status == "draining":
        recommendations.append("All selected runs are claimed; monitor heartbeats and ingest outcomes before gate or merge.")
    elif status == "complete":
        recommendations.append("Run agent-merge, agent-gate, and agent-adjudicate for completed plans.")
    elif status == "idle":
        recommendations.append("No dispatch was created; check lane filters, active claims, and pending plan coverage.")
    elif status == "blocked-by-hold":
        recommendations.append("No dispatch was created because an operator hold is active.")
    return recommendations


def _budget_policy(
    *,
    max_cost_usd: float | None,
    max_total_tokens: int | None,
    max_mean_latency_ms: float | None,
    max_run_cost_usd: float | None,
    max_run_tokens: int | None,
    max_run_latency_ms: float | None,
) -> dict[str, object]:
    return {
        "max_cost_usd": _optional_non_negative_number(max_cost_usd, field="max_cost_usd"),
        "max_total_tokens": _optional_non_negative_int(max_total_tokens, field="max_total_tokens"),
        "max_mean_latency_ms": _optional_non_negative_number(
            max_mean_latency_ms,
            field="max_mean_latency_ms",
        ),
        "max_run_cost_usd": _optional_non_negative_number(
            max_run_cost_usd,
            field="max_run_cost_usd",
        ),
        "max_run_tokens": _optional_non_negative_int(max_run_tokens, field="max_run_tokens"),
        "max_run_latency_ms": _optional_non_negative_number(
            max_run_latency_ms,
            field="max_run_latency_ms",
        ),
    }


def _budget_experiment(root: Path, *, policy: Mapping[str, object]) -> dict[str, object]:
    experiment = root.name
    outcomes = _load_outcome_records(root)
    stats = _budget_usage_stats(outcomes)
    findings: list[dict[str, object]] = []
    if not outcomes:
        findings.append(
            _budget_finding(
                "warn",
                "no-outcomes",
                experiment,
                "No outcomes were found, so budget coverage is empty.",
            )
        )
    elif int(stats["usage_count"]) < int(stats["outcome_count"]):
        findings.append(
            _budget_finding(
                "warn",
                "usage-missing",
                experiment,
                (
                    f"{int(stats['missing_usage_count'])} outcome(s) are missing usage "
                    "metadata, so budget coverage is incomplete."
                ),
            )
        )
    findings.extend(_budget_run_limit_findings(experiment, outcomes, policy=policy))
    return {
        "experiment": experiment,
        "summary": stats,
        "findings": findings,
    }


def _budget_usage_stats(outcomes: list[dict[str, object]]) -> dict[str, object]:
    usage_records = [
        outcome.get("usage")
        for outcome in outcomes
        if isinstance(outcome.get("usage"), dict) and outcome.get("usage")
    ]
    cost_values = _usage_values(outcomes, "cost_usd")
    token_values = _usage_values(outcomes, "total_tokens")
    latency_values = _usage_values(outcomes, "latency_ms")
    tool_call_values = _usage_values(outcomes, "tool_calls")
    return {
        "outcome_count": len(outcomes),
        "usage_count": len(usage_records),
        "missing_usage_count": len(outcomes) - len(usage_records),
        "cost_usd_count": len(cost_values),
        "total_tokens_count": len(token_values),
        "latency_ms_count": len(latency_values),
        "tool_calls_count": len(tool_call_values),
        "total_cost_usd": _rounded_sum(cost_values),
        "total_tokens": int(sum(token_values)) if token_values else 0,
        "total_tool_calls": int(sum(tool_call_values)) if tool_call_values else 0,
        "mean_latency_ms": _rounded_mean(latency_values),
        "max_run_cost_usd": _rounded_max(cost_values),
        "max_run_tokens": int(max(token_values)) if token_values else None,
        "max_run_latency_ms": _rounded_max(latency_values),
    }


def _budget_scope_summary(experiment_reports: list[dict[str, object]]) -> dict[str, object]:
    summary: dict[str, object] = {
        "experiments": len(experiment_reports),
        "outcome_count": 0,
        "usage_count": 0,
        "missing_usage_count": 0,
        "cost_usd_count": 0,
        "total_tokens_count": 0,
        "latency_ms_count": 0,
        "tool_calls_count": 0,
        "total_cost_usd": 0.0,
        "total_tokens": 0,
        "total_tool_calls": 0,
        "mean_latency_ms": None,
        "max_run_cost_usd": None,
        "max_run_tokens": None,
        "max_run_latency_ms": None,
    }
    latency_weighted_total = 0.0
    latency_count = 0
    for report in experiment_reports:
        stats = report.get("summary") if isinstance(report.get("summary"), dict) else {}
        for key in (
            "outcome_count",
            "usage_count",
            "missing_usage_count",
            "cost_usd_count",
            "total_tokens_count",
            "latency_ms_count",
            "tool_calls_count",
            "total_tokens",
            "total_tool_calls",
        ):
            summary[key] = int(summary[key]) + int(stats.get(key) or 0)
        summary["total_cost_usd"] = round(
            float(summary["total_cost_usd"]) + float(stats.get("total_cost_usd") or 0.0),
            6,
        )
        mean_latency = _summary_number(stats, "mean_latency_ms")
        experiment_latency_count = int(stats.get("latency_ms_count") or 0)
        if mean_latency is not None and experiment_latency_count:
            latency_weighted_total += mean_latency * experiment_latency_count
            latency_count += experiment_latency_count
        for key in ("max_run_cost_usd", "max_run_tokens", "max_run_latency_ms"):
            candidate = _summary_number(stats, key)
            current = _summary_number(summary, key)
            if candidate is not None and (current is None or candidate > current):
                summary[key] = int(candidate) if key == "max_run_tokens" else round(candidate, 6)
    if latency_count:
        summary["mean_latency_ms"] = round(latency_weighted_total / latency_count, 6)
    return summary


def _budget_scope_findings(
    *,
    scope: str,
    summary: Mapping[str, object],
    policy: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    checks = (
        (
            "max_cost_usd",
            "total_cost_usd",
            "cost-budget-exceeded",
            "Total cost USD exceeds the configured budget.",
        ),
        (
            "max_total_tokens",
            "total_tokens",
            "token-budget-exceeded",
            "Total token usage exceeds the configured budget.",
        ),
        (
            "max_mean_latency_ms",
            "mean_latency_ms",
            "latency-budget-exceeded",
            "Mean latency exceeds the configured budget.",
        ),
    )
    for policy_key, summary_key, code, message in checks:
        limit = _summary_number(policy, policy_key)
        actual = _summary_number(summary, summary_key)
        if limit is not None and actual is not None and actual > limit:
            findings.append(
                _budget_finding(
                    "fail",
                    code,
                    scope,
                    message,
                    actual=actual,
                    limit=limit,
                )
            )
    if not findings:
        findings.append(
            _budget_finding(
                "pass",
                "budget-within-limits",
                scope,
                "Aggregate usage is within configured budget limits.",
            )
        )
    return findings


def _budget_run_limit_findings(
    experiment: str,
    outcomes: list[dict[str, object]],
    *,
    policy: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    checks = (
        (
            "max_run_cost_usd",
            "cost_usd",
            "run-cost-budget-exceeded",
            "Run cost USD exceeds the configured per-run budget.",
        ),
        (
            "max_run_tokens",
            "total_tokens",
            "run-token-budget-exceeded",
            "Run token usage exceeds the configured per-run budget.",
        ),
        (
            "max_run_latency_ms",
            "latency_ms",
            "run-latency-budget-exceeded",
            "Run latency exceeds the configured per-run budget.",
        ),
    )
    for outcome in outcomes:
        usage = outcome.get("usage") if isinstance(outcome.get("usage"), dict) else {}
        for policy_key, usage_key, code, message in checks:
            limit = _summary_number(policy, policy_key)
            value = _summary_number(usage, usage_key)
            if limit is not None and value is not None and value > limit:
                variant = outcome.get("variant") if isinstance(outcome.get("variant"), dict) else {}
                findings.append(
                    _budget_finding(
                        "fail",
                        code,
                        experiment,
                        message,
                        actual=value,
                        limit=limit,
                        run_id=str(outcome.get("run_id") or ""),
                        outcome_id=str(outcome.get("outcome_id") or ""),
                        variant_id=str(variant.get("id") or ""),
                    )
                )
    return findings


def _budget_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
    *,
    actual: float | None = None,
    limit: float | None = None,
    run_id: str | None = None,
    outcome_id: str | None = None,
    variant_id: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }
    if actual is not None:
        payload["actual"] = round(actual, 6)
    if limit is not None:
        payload["limit"] = round(limit, 6)
    for key, value in (
        ("run_id", run_id),
        ("outcome_id", outcome_id),
        ("variant_id", variant_id),
    ):
        if value:
            payload[key] = _safe_text_label(str(value), field=key, max_length=180)
    return payload


def _timeline_experiment(vault: Path, root: Path) -> list[dict[str, object]]:
    experiment = root.name
    events: list[dict[str, object]] = []
    runs = _load_run_records(root)
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    suites = _load_schema_records(root, "suites", AGENT_SUITE_SCHEMA)
    suite_reports = _load_schema_records(root, "suite-reports", AGENT_SUITE_REPORT_SCHEMA)
    arenas = _load_schema_records(root, "arenas", AGENT_ARENA_SCHEMA)
    arena_reports = _load_schema_records(root, "arena-reports", AGENT_ARENA_REPORT_SCHEMA)
    judge_panels = _load_schema_records(root, "judge-panels", AGENT_JUDGE_PANEL_SCHEMA)
    judge_reports = _load_schema_records(root, "judge-panel-reports", AGENT_JUDGE_PANEL_REPORT_SCHEMA)
    pipelines = _load_schema_records(root, "pipelines", AGENT_PIPELINE_SCHEMA)
    pipeline_advances = _load_schema_records(root, "pipeline-advances", AGENT_PIPELINE_ADVANCE_SCHEMA)
    outcomes = _load_outcome_records(root)
    claims = _load_schema_records(root, "claims", AGENT_CLAIM_SCHEMA)
    dispatches = _load_schema_records(root, "dispatches", AGENT_DISPATCH_SCHEMA)
    holds = _load_schema_records(root, "holds", AGENT_HOLD_SCHEMA)
    quarantines = _load_schema_records(root, "quarantines", AGENT_QUARANTINE_SCHEMA)
    circuits = _load_schema_records(root, "circuits", AGENT_CIRCUIT_SCHEMA)
    heartbeats = _load_schema_records(root, "heartbeats", AGENT_HEARTBEAT_SCHEMA)
    scorecards = _load_schema_records(root, "scorecards", AGENT_SCORECARD_SCHEMA)
    work_packets = _load_schema_records(root, "work-packets", AGENT_WORK_PACKET_SCHEMA)
    merges = _load_schema_records(root, "merges", AGENT_MERGE_SCHEMA)
    gates = _load_schema_records(root, "gates", AGENT_GATE_SCHEMA)
    quorums = _load_schema_records(root, "quorums", AGENT_QUORUM_SCHEMA)
    adjudications = _load_schema_records(root, "adjudications", AGENT_ADJUDICATION_SCHEMA)
    promotions = _load_schema_records(root, "promotions", AGENT_PROMOTION_SCHEMA)
    improvements = _load_schema_records(root, "improvements", AGENT_IMPROVEMENT_SCHEMA)
    memories = _load_schema_records(root, "memories", AGENT_MEMORY_SCHEMA)
    curricula = _load_schema_records(root, "curricula", AGENT_CURRICULUM_SCHEMA)
    allocations = _load_schema_records(root, "allocations", AGENT_ALLOCATION_SCHEMA)
    routes = _load_schema_records(root, "routes", AGENT_ROUTE_SCHEMA)
    readiness = _load_schema_records(root, "readiness", AGENT_READINESS_SCHEMA)
    rollouts = _load_schema_records(root, "rollouts", AGENT_ROLLOUT_SCHEMA)
    rollout_checks = _load_schema_records(root, "rollout-checks", AGENT_ROLLOUT_CHECK_SCHEMA)
    evolutions = _load_schema_records(root, "evolutions", AGENT_EVOLVE_SCHEMA)
    power_reports = _load_schema_records(root, "power", AGENT_POWER_SCHEMA)
    schedules = _load_schema_records(root, "schedules", AGENT_SCHEDULE_SCHEMA)
    schedule_reports = _load_schema_records(root, "schedule-reports", AGENT_SCHEDULE_REPORT_SCHEMA)
    leaderboards = _load_schema_records(root, "leaderboards", AGENT_LEADERBOARD_SCHEMA)
    config_proposals = _load_schema_records(root, "config-proposals", AGENT_CONFIG_PROPOSAL_SCHEMA)
    mix_reports = _load_schema_records(root, "mix", AGENT_MIX_SCHEMA)
    snapshots = _load_schema_records(root, "snapshots", AGENT_SNAPSHOT_SCHEMA)
    comparisons = _load_schema_records(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    decisions = _load_schema_records(root, "decisions", AGENT_DECISION_SCHEMA)
    drift_reports = _load_schema_records(root, "drift", AGENT_DRIFT_SCHEMA)
    balances = _load_schema_records(root, "balances", AGENT_BALANCE_SCHEMA)
    retries = _load_schema_records(root, "retries", AGENT_RETRY_SCHEMA)

    for run in runs:
        selected = run.get("selected_variant") if isinstance(run.get("selected_variant"), dict) else {}
        parallel = run.get("parallel") if isinstance(run.get("parallel"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=run.get("generated_at"),
                experiment=experiment,
                event_type="run-created",
                artifact_id=run.get("run_id"),
                artifact_ref="run",
                message=f"assigned {selected.get('id', 'variant')} to run {run.get('run_id')}",
                run_id=run.get("run_id"),
                plan_id=parallel.get("plan_id"),
                lane_id=parallel.get("lane_id"),
                variant_id=selected.get("id"),
            )
        )
    for plan in plans:
        parallel = plan.get("parallel") if isinstance(plan.get("parallel"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=plan.get("generated_at"),
                experiment=experiment,
                event_type="plan-created",
                artifact_id=plan.get("plan_id"),
                artifact_ref="plan",
                message=f"created plan with {parallel.get('run_count', 0)} run(s)",
                plan_id=plan.get("plan_id"),
                status=str(parallel.get("merge_strategy") or ""),
            )
        )
    for suite in suites:
        suite_summary = suite.get("suite") if isinstance(suite.get("suite"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=suite.get("generated_at"),
                experiment=experiment,
                event_type="suite-created",
                artifact_id=suite.get("suite_id"),
                artifact_ref="suite",
                message=f"created suite with {suite.get('case_count', 0)} case(s) and {suite.get('run_count', 0)} run(s)",
                status=str(suite_summary.get("mode") or ""),
            )
        )
    for report in suite_reports:
        summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=report.get("generated_at"),
                experiment=experiment,
                event_type="suite-reported",
                artifact_id=report.get("report_id"),
                artifact_ref="suite-report",
                message=f"suite report compared {summary.get('case_count', 0)} case(s)",
                variant_id=report.get("winner_variant_id"),
                status=str(report.get("suite_id") or ""),
            )
        )
    for arena in arenas:
        summary = arena.get("summary") if isinstance(arena.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=arena.get("generated_at"),
                experiment=experiment,
                event_type="arena-created",
                artifact_id=arena.get("arena_id"),
                artifact_ref="arena",
                message=f"created arena with {summary.get('scheduled_matches', 0)} match(es)",
                plan_id=arena.get("plan_id"),
                status=str(arena.get("arena_status") or ""),
            )
        )
    for report in arena_reports:
        summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=report.get("generated_at"),
                experiment=experiment,
                event_type="arena-reported",
                artifact_id=report.get("report_id"),
                artifact_ref="arena-report",
                message=f"arena report winner is {report.get('winner_variant_id') or 'none'}",
                plan_id=report.get("plan_id"),
                variant_id=report.get("winner_variant_id"),
                status=f"{int(summary.get('complete_matches') or 0)} complete match(es)",
            )
        )
    for panel in judge_panels:
        summary = panel.get("summary") if isinstance(panel.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=panel.get("generated_at"),
                experiment=experiment,
                event_type="judge-panel-created",
                artifact_id=panel.get("panel_id"),
                artifact_ref="judge-panel",
                message=f"created judge panel with {summary.get('scheduled_runs', 0)} judge run(s)",
                plan_id=panel.get("plan_id"),
                status=str(panel.get("panel_status") or ""),
            )
        )
    for report in judge_reports:
        summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=report.get("generated_at"),
                experiment=experiment,
                event_type="judge-panel-reported",
                artifact_id=report.get("report_id"),
                artifact_ref="judge-report",
                message=f"judge panel winner is {report.get('winner_variant_id') or 'none'}",
                plan_id=report.get("plan_id"),
                variant_id=report.get("winner_variant_id"),
                status=f"{int(summary.get('completed_judgements') or 0)} judgement(s)",
            )
        )
    for pipeline in pipelines:
        summary = pipeline.get("summary") if isinstance(pipeline.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=pipeline.get("generated_at"),
                experiment=experiment,
                event_type="pipeline-created",
                artifact_id=pipeline.get("pipeline_id"),
                artifact_ref="pipeline",
                message=f"created pipeline with {summary.get('stage_count', 0)} stage(s)",
                status=str(pipeline.get("pipeline_status") or ""),
            )
        )
    for advance in pipeline_advances:
        summary = advance.get("summary") if isinstance(advance.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=advance.get("generated_at"),
                experiment=experiment,
                event_type="pipeline-advanced",
                artifact_id=advance.get("advance_id"),
                artifact_ref="pipeline-advance",
                message=f"advanced pipeline with {summary.get('scheduled_now', 0)} new stage plan(s)",
                status=str(advance.get("advance_status") or ""),
            )
        )
    for claim in claims:
        run = claim.get("run") if isinstance(claim.get("run"), dict) else {}
        claim_body = claim.get("claim") if isinstance(claim.get("claim"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=claim_body.get("claimed_at") or claim.get("generated_at"),
                experiment=experiment,
                event_type="run-claimed",
                artifact_id=claim.get("claim_id"),
                artifact_ref="claim",
                message=f"claimed run {run.get('run_id')} for {claim_body.get('client_id')}",
                run_id=run.get("run_id"),
                plan_id=claim.get("plan_id"),
                lane_id=run.get("lane_id"),
                status=str(claim_body.get("status") or ""),
            )
        )
    for dispatch in dispatches:
        events.append(
            _timeline_event(
                timestamp=dispatch.get("generated_at"),
                experiment=experiment,
                event_type="plan-dispatched",
                artifact_id=dispatch.get("dispatch_id"),
                artifact_ref="dispatch",
                message=f"dispatched {dispatch.get('claimed_count', 0)} worker claim(s)",
                plan_id=dispatch.get("plan_id"),
                lane_id=dispatch.get("lane_id"),
                status=str(dispatch.get("dispatch_status") or ""),
            )
        )
    for hold in holds:
        events.append(
            _timeline_event(
                timestamp=hold.get("generated_at"),
                experiment=experiment,
                event_type="agent-hold-written",
                artifact_id=hold.get("hold_id"),
                artifact_ref="hold",
                message=f"{hold.get('action')} {','.join(str(item) for item in hold.get('scopes', []))}",
                status=str(hold.get("hold_status") or ""),
            )
        )
    for quarantine in quarantines:
        target = quarantine.get("target") if isinstance(quarantine.get("target"), dict) else {}
        target_text = ",".join(
            str(item)
            for key in ("variant_ids", "providers", "lanes")
            for item in (target.get(key) if isinstance(target.get(key), list) else [])
        )
        events.append(
            _timeline_event(
                timestamp=quarantine.get("generated_at"),
                experiment=experiment,
                event_type="agent-quarantine-written",
                artifact_id=quarantine.get("quarantine_id"),
                artifact_ref="quarantine",
                message=f"{quarantine.get('action')} {target_text or 'slice'}",
                status=str(quarantine.get("quarantine_status") or ""),
            )
        )
    for circuit in circuits:
        summary = circuit.get("summary") if isinstance(circuit.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=circuit.get("generated_at"),
                experiment=experiment,
                event_type="circuit-evaluated",
                artifact_id=circuit.get("circuit_id"),
                artifact_ref="circuit",
                message=f"circuit {circuit.get('circuit_status')} for {int(summary.get('group_count') or 0)} group(s)",
                status=str(circuit.get("circuit_status") or ""),
            )
        )
    for heartbeat in heartbeats:
        heartbeat_body = heartbeat.get("heartbeat") if isinstance(heartbeat.get("heartbeat"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=heartbeat_body.get("heartbeat_at") or heartbeat.get("generated_at"),
                experiment=experiment,
                event_type="claim-heartbeat",
                artifact_id=heartbeat.get("heartbeat_id"),
                artifact_ref="heartbeat",
                message=f"heartbeat extended claim {heartbeat.get('claim_id')}",
                run_id=heartbeat.get("run_id"),
                plan_id=heartbeat.get("plan_id"),
                status=str(heartbeat_body.get("status") or ""),
            )
        )
    for retry in retries:
        replacement = retry.get("replacement_run") if isinstance(retry.get("replacement_run"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=retry.get("generated_at"),
                experiment=experiment,
                event_type="run-retried",
                artifact_id=retry.get("retry_id"),
                artifact_ref="retry",
                message=f"retry created replacement {replacement.get('run_id')}",
                run_id=replacement.get("run_id"),
                plan_id=retry.get("plan_id"),
                variant_id=replacement.get("variant_id"),
                status=str(retry.get("replacement_policy") or ""),
            )
        )
    for packet in work_packets:
        parallel = packet.get("parallel") if isinstance(packet.get("parallel"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=packet.get("generated_at"),
                experiment=experiment,
                event_type="work-packet-written",
                artifact_id=packet.get("packet_id"),
                artifact_ref="work-packet",
                message=f"wrote work packet for run {packet.get('run_id')}",
                run_id=packet.get("run_id"),
                plan_id=parallel.get("plan_id"),
                lane_id=parallel.get("lane_id"),
            )
        )
    for outcome in outcomes:
        variant = outcome.get("variant") if isinstance(outcome.get("variant"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=outcome.get("logged_at"),
                experiment=experiment,
                event_type="outcome-logged",
                artifact_id=outcome.get("outcome_id"),
                artifact_ref="outcome",
                message=f"logged {outcome.get('status')} outcome for run {outcome.get('run_id')}",
                run_id=outcome.get("run_id"),
                variant_id=variant.get("id"),
                status=str(outcome.get("status") or ""),
            )
        )
    for scorecard in scorecards:
        events.append(
            _timeline_event(
                timestamp=scorecard.get("generated_at"),
                experiment=experiment,
                event_type="scorecard-written",
                artifact_id=scorecard.get("scorecard_id"),
                artifact_ref="scorecard",
                message=(
                    f"scored run {scorecard.get('run_id')} at "
                    f"{scorecard.get('aggregate_metric')}={scorecard.get('aggregate_score')}"
                ),
                run_id=scorecard.get("run_id"),
                variant_id=_timeline_variant_id(scorecard),
                status=str(scorecard.get("status") or ""),
            )
        )
    for merge in merges:
        events.append(
            _timeline_event(
                timestamp=merge.get("generated_at"),
                experiment=experiment,
                event_type="plan-merged",
                artifact_id=merge.get("merge_id"),
                artifact_ref="merge",
                message=f"merged plan {merge.get('plan_id')} with status {merge.get('merge_status')}",
                plan_id=merge.get("plan_id"),
                run_id=merge.get("recommended_run_id"),
                variant_id=merge.get("recommended_variant_id"),
                status=str(merge.get("merge_status") or ""),
            )
        )
    for gate in gates:
        events.append(
            _timeline_event(
                timestamp=gate.get("generated_at"),
                experiment=experiment,
                event_type="gate-evaluated",
                artifact_id=gate.get("gate_id"),
                artifact_ref="gate",
                message=f"gate {gate.get('gate_status')} for plan {gate.get('plan_id')}",
                plan_id=gate.get("plan_id"),
                run_id=gate.get("recommended_run_id"),
                variant_id=gate.get("recommended_variant_id"),
                status=str(gate.get("gate_status") or ""),
            )
        )
    for quorum in quorums:
        summary = quorum.get("summary") if isinstance(quorum.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=quorum.get("generated_at"),
                experiment=experiment,
                event_type="quorum-written",
                artifact_id=quorum.get("quorum_id"),
                artifact_ref="quorum",
                message=f"quorum {quorum.get('quorum_status')} with agreement {summary.get('agreement_ratio', 0)}",
                plan_id=quorum.get("plan_id"),
                variant_id=quorum.get("recommended_variant_id"),
                status=str(quorum.get("quorum_status") or ""),
            )
        )
    for adjudication in adjudications:
        events.append(
            _timeline_event(
                timestamp=adjudication.get("generated_at"),
                experiment=experiment,
                event_type="plan-adjudicated",
                artifact_id=adjudication.get("adjudication_id"),
                artifact_ref="adjudication",
                message=f"adjudication {adjudication.get('decision_status')} for plan {adjudication.get('plan_id')}",
                plan_id=adjudication.get("plan_id"),
                run_id=adjudication.get("recommended_run_id"),
                variant_id=adjudication.get("recommended_variant_id"),
                status=str(adjudication.get("decision_status") or ""),
            )
        )
    for improvement in improvements:
        events.append(
            _timeline_event(
                timestamp=improvement.get("generated_at"),
                experiment=experiment,
                event_type="improvement-written",
                artifact_id=improvement.get("loop_id"),
                artifact_ref="improvement",
                message=f"improvement winner is {improvement.get('winner_variant_id') or 'none'}",
                variant_id=improvement.get("winner_variant_id"),
            )
        )
    for memory in memories:
        summary = memory.get("summary") if isinstance(memory.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=memory.get("generated_at"),
                experiment=experiment,
                event_type="memory-written",
                artifact_id=memory.get("memory_id"),
                artifact_ref="memory",
                message=f"memory captured {int(summary.get('lesson_count') or 0)} lesson(s)",
                status=f"{int(summary.get('p1_lessons') or 0)} p1 lesson(s)",
            )
        )
    for curriculum in curricula:
        summary = curriculum.get("summary") if isinstance(curriculum.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=curriculum.get("generated_at"),
                experiment=experiment,
                event_type="curriculum-written",
                artifact_id=curriculum.get("curriculum_id"),
                artifact_ref="curriculum",
                message=f"curriculum mined {int(summary.get('hard_case_count') or 0)} hard case(s)",
                status=str(curriculum.get("curriculum_status") or ""),
            )
        )
    for allocation in allocations:
        events.append(
            _timeline_event(
                timestamp=allocation.get("generated_at"),
                experiment=experiment,
                event_type="allocation-written",
                artifact_id=allocation.get("allocation_id"),
                artifact_ref="allocation",
                message=f"allocation winner is {allocation.get('winner_variant_id') or 'none'}",
                variant_id=allocation.get("winner_variant_id"),
                status=str(allocation.get("strategy") or ""),
            )
        )
    for route in routes:
        summary = route.get("summary") if isinstance(route.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=route.get("generated_at"),
                experiment=experiment,
                event_type="route-written",
                artifact_id=route.get("route_id"),
                artifact_ref="route",
                message=f"route learned {int(summary.get('recommended_routes') or 0)} lane policy route(s)",
                status=f"{int(summary.get('under_sampled_lanes') or 0)} under-sampled lane(s)",
            )
        )
    for item in readiness:
        events.append(
            _timeline_event(
                timestamp=item.get("generated_at"),
                experiment=experiment,
                event_type="readiness-written",
                artifact_id=item.get("readiness_id"),
                artifact_ref="readiness",
                message=f"readiness status is {item.get('readiness_status')}",
                status=str(item.get("readiness_status") or ""),
            )
        )
    for rollout in rollouts:
        summary = rollout.get("summary") if isinstance(rollout.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=rollout.get("generated_at"),
                experiment=experiment,
                event_type="rollout-planned",
                artifact_id=rollout.get("rollout_id"),
                artifact_ref="rollout",
                message=f"rollout status is {rollout.get('rollout_status')}",
                variant_id=rollout.get("candidate_variant_id"),
                status=f"{int(summary.get('stage_count') or 0)} stage(s)",
            )
        )
    for check in rollout_checks:
        stage = check.get("stage") if isinstance(check.get("stage"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=check.get("generated_at"),
                experiment=experiment,
                event_type="rollout-checked",
                artifact_id=check.get("check_id"),
                artifact_ref="rollout-check",
                message=f"rollout stage decision is {check.get('decision')}",
                variant_id=(check.get("summary") if isinstance(check.get("summary"), dict) else {}).get("candidate_variant_id"),
                status=f"stage {int(stage.get('stage_index') or 0)}",
            )
        )
    for evolution in evolutions:
        summary = evolution.get("summary") if isinstance(evolution.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=evolution.get("generated_at"),
                experiment=experiment,
                event_type="evolve-written",
                artifact_id=evolution.get("evolve_id"),
                artifact_ref="evolve",
                message=f"evolve status is {evolution.get('evolve_status')}",
                status=(
                    f"{int(summary.get('failed_steps') or 0)} failed step(s)"
                    if summary
                    else str(evolution.get("evolve_status") or "")
                ),
            )
        )
    for promotion in promotions:
        events.append(
            _timeline_event(
                timestamp=promotion.get("generated_at"),
                experiment=experiment,
                event_type="promotion-proposed",
                artifact_id=promotion.get("promotion_id"),
                artifact_ref="promotion",
                message=f"promotion status is {promotion.get('promotion_status')}",
                variant_id=promotion.get("candidate_variant_id"),
                status=str(promotion.get("promotion_status") or ""),
            )
        )
    for comparison in comparisons:
        events.append(
            _timeline_event(
                timestamp=comparison.get("generated_at"),
                experiment=experiment,
                event_type="comparison-written",
                artifact_id=comparison.get("comparison_id"),
                artifact_ref="comparison",
                message=f"comparison winner is {comparison.get('winner_variant_id') or 'none'}",
                variant_id=comparison.get("winner_variant_id"),
            )
        )
    for decision in decisions:
        events.append(
            _timeline_event(
                timestamp=decision.get("generated_at"),
                experiment=experiment,
                event_type="decision-written",
                artifact_id=decision.get("decision_id"),
                artifact_ref="decision",
                message=f"decision is {decision.get('decision')}",
                variant_id=decision.get("candidate_variant_id"),
                status=str(decision.get("decision_status") or ""),
            )
        )
    for drift in drift_reports:
        summary = drift.get("summary") if isinstance(drift.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=drift.get("generated_at"),
                experiment=experiment,
                event_type="drift-written",
                artifact_id=drift.get("drift_id"),
                artifact_ref="drift",
                message=f"drift status is {drift.get('drift_status')}",
                status=f"{int(summary.get('fail') or 0)} fail(s)",
            )
        )
    for balance in balances:
        summary = balance.get("summary") if isinstance(balance.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=balance.get("generated_at"),
                experiment=experiment,
                event_type="balance-written",
                artifact_id=balance.get("balance_id"),
                artifact_ref="balance",
                message=f"balance status is {balance.get('balance_status')}",
                status=f"{int(summary.get('cell_count') or 0)} cell(s)",
            )
        )
    for power_report in power_reports:
        summary = power_report.get("summary") if isinstance(power_report.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=power_report.get("generated_at"),
                experiment=experiment,
                event_type="power-planned",
                artifact_id=power_report.get("power_id"),
                artifact_ref="power",
                message=f"power status is {power_report.get('power_status')}",
                status=f"{int(summary.get('total_additional_samples') or 0)} additional sample(s)",
            )
        )
    for schedule in schedules:
        summary = schedule.get("summary") if isinstance(schedule.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=schedule.get("generated_at"),
                experiment=experiment,
                event_type="schedule-written",
                artifact_id=schedule.get("schedule_id"),
                artifact_ref="schedule",
                message=f"schedule status is {schedule.get('schedule_status')}",
                plan_id=schedule.get("plan_id"),
                status=f"{int(summary.get('scheduled_runs') or 0)} scheduled run(s)",
            )
        )
    for report in schedule_reports:
        summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=report.get("generated_at"),
                experiment=experiment,
                event_type="schedule-reported",
                artifact_id=report.get("report_id"),
                artifact_ref="schedule-report",
                message=f"schedule report status is {report.get('report_status')}",
                plan_id=report.get("plan_id"),
                variant_id=report.get("winner_variant_id"),
                status=f"{int(summary.get('complete_blocks') or 0)} complete block(s)",
            )
        )
    for leaderboard in leaderboards:
        summary = leaderboard.get("summary") if isinstance(leaderboard.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=leaderboard.get("generated_at"),
                experiment=experiment,
                event_type="leaderboard-written",
                artifact_id=leaderboard.get("leaderboard_id"),
                artifact_ref="leaderboard",
                message=f"leaderboard winner is {leaderboard.get('winner_variant_id') or 'none'}",
                variant_id=leaderboard.get("winner_variant_id"),
                status=str(leaderboard.get("leaderboard_status") or summary.get("top_score") or ""),
            )
        )
    for config in config_proposals:
        summary = config.get("summary") if isinstance(config.get("summary"), dict) else {}
        source = config.get("source") if isinstance(config.get("source"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=config.get("generated_at"),
                experiment=experiment,
                event_type="config-proposed",
                artifact_id=config.get("config_id"),
                artifact_ref="config-proposal",
                message=f"config proposal from {source.get('selected') or source.get('requested') or 'source'}",
                status=f"{config.get('config_status') or ''} {int(summary.get('operation_count') or 0)} op(s)",
            )
        )
    for mix in mix_reports:
        summary = mix.get("summary") if isinstance(mix.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=mix.get("generated_at"),
                experiment=experiment,
                event_type="mix-evaluated",
                artifact_id=mix.get("mix_id"),
                artifact_ref="mix",
                message=f"mix status is {mix.get('mix_status')}",
                status=f"{int(summary.get('provider_count') or 0)} provider(s)",
            )
        )
    for snapshot in snapshots:
        summary = snapshot.get("summary") if isinstance(snapshot.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=snapshot.get("generated_at"),
                experiment=experiment,
                event_type="snapshot-written",
                artifact_id=snapshot.get("snapshot_id"),
                artifact_ref="snapshot",
                message=f"snapshot changed {int(summary.get('changed_sections') or 0)} section(s)",
                status=str(snapshot.get("snapshot_status") or ""),
            )
        )
    return events


def _timeline_report_events(
    vault: Path,
    *,
    roots: list[Path],
    experiment: str | None,
) -> list[dict[str, object]]:
    report_root = safe_child(vault, "agent-runs")
    experiment_slugs = {root.name for root in roots}
    requested_scope = slugify(experiment, fallback="all") if experiment else None
    events: list[dict[str, object]] = []
    for audit in _load_schema_records(report_root, "_reports", AGENT_AUDIT_SCHEMA):
        scope = str(audit.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = audit.get("summary") if isinstance(audit.get("summary"), dict) else {}
        fail_count = int(summary.get("fail") or 0)
        events.append(
            _timeline_event(
                timestamp=audit.get("generated_at"),
                experiment=event_experiment,
                event_type="audit-written",
                artifact_id=audit.get("audit_id"),
                artifact_ref="audit",
                message=f"audit fail count {fail_count}",
                status="fail" if fail_count else "pass",
            )
        )
    for status in _load_schema_records(report_root, "_reports", AGENT_STATUS_SCHEMA):
        scope = str(status.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = status.get("summary") if isinstance(status.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=status.get("generated_at"),
                experiment=event_experiment,
                event_type="status-written",
                artifact_id=status.get("status_id"),
                artifact_ref="status",
                message=f"status report counted {int(summary.get('runs') or 0)} run(s)",
            )
        )
    for timeline in _load_schema_records(report_root, "_reports", AGENT_TIMELINE_SCHEMA):
        scope = str(timeline.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        events.append(
            _timeline_event(
                timestamp=timeline.get("generated_at"),
                experiment=event_experiment,
                event_type="timeline-written",
                artifact_id=timeline.get("timeline_id"),
                artifact_ref="timeline",
                message="timeline report written",
            )
        )
    for watchdog in _load_schema_records(report_root, "_reports", AGENT_WATCHDOG_SCHEMA):
        scope = str(watchdog.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = watchdog.get("summary") if isinstance(watchdog.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=watchdog.get("generated_at"),
                experiment=event_experiment,
                event_type="watchdog-written",
                artifact_id=watchdog.get("watchdog_id"),
                artifact_ref="watchdog",
                message=f"watchdog findings {int(summary.get('findings') or 0)}",
                status="attention" if summary.get("needs_attention") else "ok",
            )
        )
    for capacity in _load_schema_records(report_root, "_reports", AGENT_CAPACITY_SCHEMA):
        raw_scope = capacity.get("scope") if isinstance(capacity.get("scope"), Mapping) else {}
        scope = str(raw_scope.get("experiment") or "all") if isinstance(raw_scope, Mapping) else "all"
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = capacity.get("summary") if isinstance(capacity.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=capacity.get("generated_at"),
                experiment=event_experiment,
                event_type="capacity-planned",
                artifact_id=capacity.get("capacity_id"),
                artifact_ref="capacity",
                message=f"capacity recommends {int(summary.get('recommended_batch_size') or 0)} new claim(s)",
                status=str(capacity.get("capacity_status") or ""),
            )
        )
    for slo in _load_schema_records(report_root, "_reports", AGENT_SLO_SCHEMA):
        raw_scope = slo.get("scope") if isinstance(slo.get("scope"), Mapping) else {}
        scope = str(raw_scope.get("experiment") or "all") if isinstance(raw_scope, Mapping) else "all"
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = slo.get("summary") if isinstance(slo.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=slo.get("generated_at"),
                experiment=event_experiment,
                event_type="slo-evaluated",
                artifact_id=slo.get("slo_id"),
                artifact_ref="slo",
                message=f"SLO fail count {int(summary.get('fail') or 0)}",
                status=str(slo.get("slo_status") or ""),
            )
        )
    for recovery in _load_schema_records(report_root, "_reports", AGENT_RECOVERY_SCHEMA):
        scope = str(recovery.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = recovery.get("summary") if isinstance(recovery.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=recovery.get("generated_at"),
                experiment=event_experiment,
                event_type="recovery-written",
                artifact_id=recovery.get("recovery_id"),
                artifact_ref="recovery",
                message=f"recovered {int(summary.get('retry_count') or 0)} run(s)",
                status=str(recovery.get("recovery_status") or ""),
            )
        )
    for cycle in _load_schema_records(report_root, "_reports", AGENT_CYCLE_SCHEMA):
        raw_scope = cycle.get("scope") if isinstance(cycle.get("scope"), Mapping) else {}
        scope = str(raw_scope.get("experiment") or "all") if isinstance(raw_scope, Mapping) else "all"
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = cycle.get("summary") if isinstance(cycle.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=cycle.get("generated_at"),
                experiment=event_experiment,
                event_type="cycle-written",
                artifact_id=cycle.get("cycle_id"),
                artifact_ref="cycle",
                message=(
                    f"cycle recovered {int(summary.get('recovered_runs') or 0)} "
                    f"and dispatched {int(summary.get('dispatched_runs') or 0)} run(s)"
                ),
                status=str(cycle.get("cycle_status") or ""),
            )
        )
    for loop in _load_schema_records(report_root, "_reports", AGENT_LOOP_SCHEMA):
        raw_scope = loop.get("scope") if isinstance(loop.get("scope"), Mapping) else {}
        scope = str(raw_scope.get("experiment") or "all") if isinstance(raw_scope, Mapping) else "all"
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = loop.get("summary") if isinstance(loop.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=loop.get("generated_at"),
                experiment=event_experiment,
                event_type="loop-written",
                artifact_id=loop.get("loop_id"),
                artifact_ref="loop",
                message=(
                    f"loop executed {int(summary.get('executed_cycles') or 0)} cycle(s), "
                    f"dispatched {int(summary.get('dispatched_runs') or 0)} run(s)"
                ),
                status=str(loop.get("loop_status") or ""),
            )
        )
    for budget in _load_schema_records(report_root, "_reports", AGENT_BUDGET_SCHEMA):
        scope = str(budget.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = budget.get("summary") if isinstance(budget.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=budget.get("generated_at"),
                experiment=event_experiment,
                event_type="budget-written",
                artifact_id=budget.get("budget_id"),
                artifact_ref="budget",
                message=f"budget total cost {_table_number(summary.get('total_cost_usd'))}",
                status="over-budget" if budget.get("over_budget") else "within-budget",
            )
        )
    for ingest in _load_schema_records(report_root, "_reports", AGENT_INGEST_SCHEMA):
        scope = str(ingest.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = ingest.get("summary") if isinstance(ingest.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=ingest.get("generated_at"),
                experiment=event_experiment,
                event_type="results-ingested",
                artifact_id=ingest.get("ingest_id"),
                artifact_ref="ingest",
                message=f"ingested {int(summary.get('ingested_count') or 0)} result(s)",
                status=str(ingest.get("ingest_status") or ""),
            )
        )
    for orchestration in _load_schema_records(report_root, "_reports", AGENT_ORCHESTRATION_SCHEMA):
        experiments = _orchestration_report_experiments(orchestration)
        if requested_scope:
            if requested_scope not in experiments:
                continue
            event_experiment = requested_scope
        else:
            event_experiment = next(iter(sorted(experiments)), "all")
        summary = orchestration.get("summary") if isinstance(orchestration.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=orchestration.get("generated_at"),
                experiment=event_experiment,
                event_type="orchestration-written",
                artifact_id=orchestration.get("orchestration_id"),
                artifact_ref="orchestration",
                message=f"orchestrated {int(summary.get('claimed_count') or 0)} worker claim(s)",
                status=str(orchestration.get("orchestration_status") or ""),
            )
        )
    for dashboard in _load_schema_records(report_root, "_reports", AGENT_DASHBOARD_SCHEMA):
        scope = str(dashboard.get("scope") or "all")
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = dashboard.get("summary") if isinstance(dashboard.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=dashboard.get("generated_at"),
                experiment=event_experiment,
                event_type="dashboard-written",
                artifact_id=dashboard.get("dashboard_id"),
                artifact_ref="dashboard",
                message=f"dashboard counted {int(summary.get('runs') or 0)} run(s)",
            )
        )
    for manifest in _load_schema_records(report_root, "_reports", AGENT_MANIFEST_SCHEMA):
        raw_scope = manifest.get("scope") if isinstance(manifest.get("scope"), Mapping) else {}
        scope = str(raw_scope.get("experiment") or "all") if isinstance(raw_scope, Mapping) else "all"
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = manifest.get("summary") if isinstance(manifest.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=manifest.get("generated_at"),
                experiment=event_experiment,
                event_type="manifest-written",
                artifact_id=manifest.get("manifest_id"),
                artifact_ref="manifest",
                message=f"manifest captured {int(summary.get('artifact_count') or 0)} artifact(s)",
                status=str(manifest.get("content_sha256") or "")[:12],
            )
        )
    for verification in _load_schema_records(
        report_root,
        "_reports",
        AGENT_MANIFEST_VERIFICATION_SCHEMA,
    ):
        raw_scope = verification.get("scope") if isinstance(verification.get("scope"), Mapping) else {}
        scope = str(raw_scope.get("experiment") or "all") if isinstance(raw_scope, Mapping) else "all"
        event_experiment = _timeline_report_experiment(
            scope,
            requested_scope=requested_scope,
            experiment_slugs=experiment_slugs,
        )
        if event_experiment is None:
            continue
        summary = verification.get("summary") if isinstance(verification.get("summary"), dict) else {}
        events.append(
            _timeline_event(
                timestamp=verification.get("generated_at"),
                experiment=event_experiment,
                event_type="manifest-verified",
                artifact_id=verification.get("verification_id"),
                artifact_ref="manifest-verification",
                message=f"manifest verification found {int(summary.get('fail') or 0)} failure(s)",
                status=str(verification.get("verification_status") or ""),
            )
        )
    return events


def _timeline_report_experiment(
    scope: str,
    *,
    requested_scope: str | None,
    experiment_slugs: set[str],
) -> str | None:
    if requested_scope:
        if scope in ("all", requested_scope):
            return requested_scope
        return None
    if scope == "all":
        return "all"
    if scope in experiment_slugs:
        return scope
    return None


def _timeline_variant_id(record: Mapping[str, object]) -> object:
    variant = record.get("variant")
    if isinstance(variant, dict):
        return variant.get("id")
    return None


def _timeline_event(
    *,
    timestamp: object,
    experiment: str,
    event_type: str,
    artifact_id: object,
    artifact_ref: str,
    message: str,
    run_id: object | None = None,
    plan_id: object | None = None,
    lane_id: object | None = None,
    variant_id: object | None = None,
    status: str | None = None,
) -> dict[str, object]:
    clean_timestamp = _timeline_timestamp(timestamp)
    clean_artifact_id = _optional_timeline_label(artifact_id)
    payload: dict[str, object] = {
        "event_id": _timeline_event_id(clean_timestamp, experiment, event_type, clean_artifact_id),
        "timestamp": clean_timestamp,
        "experiment": experiment,
        "event_type": _safe_label(event_type),
        "artifact": artifact_ref,
        "artifact_id": clean_artifact_id,
        "message": _safe_text_label(message, field="timeline message", max_length=220),
    }
    for key, value in (
        ("run_id", run_id),
        ("plan_id", plan_id),
        ("lane_id", lane_id),
        ("variant_id", variant_id),
        ("status", status),
    ):
        clean_value = _optional_timeline_label(value)
        if clean_value:
            payload[key] = clean_value
    return payload


def _timeline_timestamp(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "1970-01-01T00:00:00+00:00"
    parsed = _parse_datetime(text)
    if parsed is None:
        return _safe_text_label(text, field="timestamp", max_length=80)
    return parsed.astimezone(timezone.utc).isoformat()


def _optional_timeline_label(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return _safe_text_label(text, field="timeline label", max_length=160)


def _gate_findings(
    *,
    lane_summaries: list[dict[str, object]],
    metric: MetricSpec,
    recommended: dict[str, object] | None,
    completed_ratio: float,
    min_completed_ratio: float,
    failed: int,
    max_failures: int,
    metric_threshold: float | None,
    required_lanes: tuple[str, ...],
    pending: int,
    claimed: int,
    expired_claims: int,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if completed_ratio < min_completed_ratio:
        findings.append(
            _gate_finding(
                "fail",
                "completion-ratio",
                f"completed ratio {completed_ratio:.6g} is below required {min_completed_ratio:.6g}",
            )
        )
    if failed > max_failures:
        findings.append(
            _gate_finding(
                "fail",
                "failed-runs",
                f"{failed} failed run(s) exceeds allowed {max_failures}",
            )
        )
    if pending:
        findings.append(
            _gate_finding("warn", "queued-runs", f"{pending} run(s) are still queued")
        )
    if claimed:
        findings.append(
            _gate_finding("warn", "claimed-runs", f"{claimed} run(s) are currently claimed")
        )
    if expired_claims:
        findings.append(
            _gate_finding("warn", "expired-claims", f"{expired_claims} claim(s) are expired")
        )
    lanes = {str(item.get("lane_id")): item for item in lane_summaries}
    for lane_id in required_lanes:
        lane = lanes.get(lane_id)
        if lane is None:
            findings.append(_gate_finding("fail", "required-lane", f"required lane is missing: {lane_id}"))
        elif int(lane.get("completed_runs") or 0) < int(lane.get("expected_runs") or 0):
            findings.append(
                _gate_finding(
                    "fail",
                    "required-lane-incomplete",
                    f"required lane is incomplete: {lane_id}",
                )
            )
    if metric_threshold is not None:
        if recommended is None or not isinstance(recommended.get("metric"), (int, float)):
            findings.append(
                _gate_finding(
                    "fail",
                    "metric-missing",
                    f"no recommended run has the {metric.name} metric",
                )
            )
        else:
            value = float(recommended["metric"])
            threshold_passed = (
                value >= metric_threshold
                if metric.direction == "maximize"
                else value <= metric_threshold
            )
            if not threshold_passed:
                comparison = "below" if metric.direction == "maximize" else "above"
                findings.append(
                    _gate_finding(
                        "fail",
                        "metric-threshold",
                        f"{metric.name} {value:.6g} is {comparison} threshold {metric_threshold:.6g}",
                    )
                )
    if not findings:
        findings.append(_gate_finding("pass", "gate-passed", "all gate checks passed"))
    return findings


def _gate_finding(severity: str, code: str, message: str) -> dict[str, str]:
    return {"severity": severity, "code": code, "message": message}


def _adjudication_lane_decisions(
    lane_summaries: list[dict[str, object]],
) -> list[dict[str, object]]:
    decisions: list[dict[str, object]] = []
    for lane in lane_summaries:
        expected = int(lane.get("expected_runs") or 0)
        completed = int(lane.get("completed_runs") or 0)
        decisions.append(
            {
                "lane_id": lane.get("lane_id"),
                "role": lane.get("role"),
                "status": "decided" if lane.get("best_run_id") else "undecided",
                "expected_runs": expected,
                "completed_runs": completed,
                "completion_ratio": round(completed / expected, 6) if expected else 0.0,
                "best_run_id": lane.get("best_run_id"),
                "best_variant_id": lane.get("best_variant_id"),
                "best_metric": lane.get("best_metric"),
                "success_rate": lane.get("success_rate"),
            }
        )
    return decisions


def _adjudication_consensus(
    lane_decisions: list[dict[str, object]],
    recommended: dict[str, object] | None,
) -> dict[str, object]:
    decided = [
        item
        for item in lane_decisions
        if item.get("status") == "decided" and item.get("best_variant_id")
    ]
    variant_counts: dict[str, int] = {}
    for item in decided:
        variant = str(item["best_variant_id"])
        variant_counts[variant] = variant_counts.get(variant, 0) + 1
    recommended_variant = str(recommended["variant_id"]) if recommended else None
    agreeing = variant_counts.get(recommended_variant, 0) if recommended_variant else 0
    ratio = agreeing / len(decided) if decided else 0.0
    return {
        "recommended_variant_id": recommended_variant,
        "decided_lanes": len(decided),
        "agreeing_lanes": agreeing,
        "agreement_ratio": round(ratio, 6),
        "variant_counts": variant_counts,
    }


def _adjudication_findings(
    *,
    recommended: dict[str, object] | None,
    completed_ratio: float,
    min_completed_ratio: float,
    consensus: Mapping[str, object],
    min_consensus_ratio: float,
    latest_gate: Mapping[str, object] | None,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if recommended is None:
        findings.append(
            _gate_finding("fail", "no-recommendation", "no completed run has the primary metric")
        )
    if completed_ratio < min_completed_ratio:
        findings.append(
            _gate_finding(
                "fail",
                "completion-ratio",
                f"completed ratio {completed_ratio:.6g} is below required {min_completed_ratio:.6g}",
            )
        )
    agreement = float(consensus.get("agreement_ratio") or 0.0)
    if agreement < min_consensus_ratio:
        findings.append(
            _gate_finding(
                "fail",
                "consensus-ratio",
                f"agreement ratio {agreement:.6g} is below required {min_consensus_ratio:.6g}",
            )
        )
    if latest_gate is None:
        findings.append(_gate_finding("warn", "gate-missing", "no prior agent-gate artifact found"))
    elif latest_gate.get("gate_status") != "pass":
        findings.append(_gate_finding("warn", "gate-not-passing", "latest gate is not passing"))
    if not findings:
        findings.append(_gate_finding("pass", "adjudication-accepted", "decision evidence is accepted"))
    return findings


def _adjudication_reference(
    record: Mapping[str, object] | None,
    id_key: str,
    status_key: str,
) -> dict[str, object] | None:
    if record is None:
        return None
    return {
        "id": record.get(id_key),
        "status": record.get(status_key),
        "generated_at": record.get("generated_at"),
    }


def _quorum_lane_votes(lane_summaries: list[dict[str, object]]) -> list[dict[str, object]]:
    votes: list[dict[str, object]] = []
    for lane in lane_summaries:
        expected = int(lane.get("expected_runs") or 0)
        completed = int(lane.get("completed_runs") or 0)
        best_variant = lane.get("best_variant_id")
        results = lane.get("results") if isinstance(lane.get("results"), list) else []
        votes.append(
            {
                "lane_id": _safe_label(str(lane.get("lane_id") or "lane")),
                "role": _safe_text_label(
                    str(lane.get("role") or lane.get("lane_id") or "lane"),
                    field="lane role",
                ),
                "status": "decided" if best_variant else "undecided",
                "expected_runs": expected,
                "completed_runs": completed,
                "completion_ratio": round(completed / expected, 6) if expected else 0.0,
                "vote_variant_id": slugify(str(best_variant), fallback="variant") if best_variant else None,
                "vote_run_id": lane.get("best_run_id"),
                "vote_metric": lane.get("best_metric"),
                "success_rate": lane.get("success_rate"),
                "completed_variant_count": len(
                    {
                        str(item.get("variant_id"))
                        for item in results
                        if isinstance(item, dict) and item.get("status") != "pending"
                    }
                ),
            }
        )
    return votes


def _quorum_consensus(
    lane_votes: list[dict[str, object]],
    recommended: dict[str, object] | None,
) -> dict[str, object]:
    decided = [
        item
        for item in lane_votes
        if item.get("status") == "decided" and item.get("vote_variant_id")
    ]
    variant_counts: dict[str, int] = {}
    variant_lanes: dict[str, list[str]] = {}
    for item in decided:
        variant = str(item["vote_variant_id"])
        lane_id = str(item.get("lane_id") or "")
        variant_counts[variant] = variant_counts.get(variant, 0) + 1
        variant_lanes.setdefault(variant, []).append(lane_id)
    leading_variant = None
    leading_count = 0
    if variant_counts:
        leading_variant, leading_count = sorted(
            variant_counts.items(),
            key=lambda item: (-item[1], item[0]),
        )[0]
    tied_variants = sorted(
        variant
        for variant, count in variant_counts.items()
        if count == leading_count and leading_count > 0
    )
    recommended_variant = str(recommended["variant_id"]) if recommended else None
    recommended_count = variant_counts.get(recommended_variant, 0) if recommended_variant else 0
    agreement_ratio = leading_count / len(decided) if decided else 0.0
    recommended_agreement_ratio = recommended_count / len(decided) if decided else 0.0
    return {
        "leading_variant_id": leading_variant,
        "recommended_variant_id": recommended_variant,
        "decided_lanes": len(decided),
        "leading_lanes": leading_count,
        "agreement_ratio": round(agreement_ratio, 6),
        "recommended_agreement_ratio": round(recommended_agreement_ratio, 6),
        "variant_counts": variant_counts,
        "variant_lanes": variant_lanes,
        "minority_variant_ids": [
            variant for variant in sorted(variant_counts) if variant != leading_variant
        ],
        "tied_variant_ids": tied_variants if len(tied_variants) > 1 else [],
        "split_brain": len(tied_variants) > 1 or (bool(decided) and agreement_ratio < 1.0),
    }


def _quorum_findings(
    *,
    completed_ratio: float,
    min_completed_ratio: float,
    consensus: Mapping[str, object],
    min_agreement_ratio: float,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if int(consensus.get("decided_lanes") or 0) == 0:
        findings.append(_gate_finding("fail", "no-lane-votes", "no lane has a metric-backed vote"))
    if completed_ratio < min_completed_ratio:
        findings.append(
            _gate_finding(
                "fail",
                "completion-ratio",
                f"completed ratio {completed_ratio:.6g} is below required {min_completed_ratio:.6g}",
            )
        )
    agreement = float(consensus.get("agreement_ratio") or 0.0)
    if agreement < min_agreement_ratio:
        findings.append(
            _gate_finding(
                "fail",
                "agreement-ratio",
                f"leading lane agreement {agreement:.6g} is below required {min_agreement_ratio:.6g}",
            )
        )
    if consensus.get("tied_variant_ids"):
        findings.append(_gate_finding("fail", "split-brain-tie", "multiple variants are tied for lane votes"))
    elif consensus.get("split_brain"):
        findings.append(_gate_finding("warn", "minority-votes", "one or more lanes voted for a minority variant"))
    if not findings:
        findings.append(_gate_finding("pass", "quorum-passed", "lane quorum is strong enough for this policy"))
    return findings


def _quorum_status(
    passed: bool,
    completed_ratio: float,
    min_completed_ratio: float,
    consensus: Mapping[str, object],
) -> str:
    if passed:
        return "pass"
    if int(consensus.get("decided_lanes") or 0) == 0:
        return "no-votes"
    if completed_ratio < min_completed_ratio:
        return "incomplete"
    if consensus.get("tied_variant_ids"):
        return "split-brain"
    return "needs-review"


def _quorum_recommendations(
    quorum_status: str,
    consensus: Mapping[str, object],
) -> list[str]:
    if quorum_status == "pass":
        return ["Use agent-adjudicate and agent-gate to turn quorum evidence into a decision ledger."]
    recommendations: list[str] = []
    if quorum_status in {"no-votes", "incomplete"}:
        recommendations.append("Complete more lane work and log metadata-only outcomes before merging.")
    if quorum_status == "split-brain":
        recommendations.append("Run another replica or add a reviewer lane before accepting a tied variant decision.")
    if consensus.get("minority_variant_ids"):
        recommendations.append("Inspect minority lane votes before promotion; they may indicate role-specific model strength.")
    return recommendations or ["Review lane votes before accepting the parallel plan."]


def _variant_from_value(value: object) -> ModelVariant:
    if isinstance(value, str):
        return ModelVariant.from_mapping({"provider": "custom", "model": value, "id": value})
    if not isinstance(value, Mapping):
        raise ValueError("each agent experiment variant must be an object or string")
    return ModelVariant.from_mapping(value)


def _spec_from_run(run: Mapping[str, object]) -> ExperimentSpec:
    experiment = _run_experiment(run)
    variants = run.get("variants")
    if not isinstance(variants, list) or not variants:
        raise ValueError("agent run record is missing variants")
    config = {
        "experiment": experiment["name"],
        "description": experiment.get("description", ""),
        "primary_metric": experiment.get("primary_metric"),
        "rubric": experiment.get("rubric"),
        "traffic_salt": experiment.get("traffic_salt") or DEFAULT_TRAFFIC_SALT,
        "guardrails": experiment.get("guardrails") or [],
        "min_trials_per_variant": experiment.get(
            "min_trials_per_variant",
            DEFAULT_MIN_TRIALS_PER_VARIANT,
        ),
        "variants": variants,
    }
    return ExperimentSpec.from_mapping(config)


def _load_run_record(vault: Path, run_id: str) -> tuple[Path, dict[str, object]]:
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent runs have been recorded")
    matches = sorted(root.glob(f"*/runs/{run_id}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent run not found: {run_id}")
    if len(matches) > 1:
        raise ValueError(f"Agent run id is ambiguous: {run_id}")
    return matches[0], _read_json_object(matches[0])


def _load_run_records(root: Path) -> list[dict[str, object]]:
    runs_dir = root / "runs"
    if not runs_dir.is_dir():
        return []
    records = []
    for path in sorted(runs_dir.glob("*.json")):
        record = _read_json_object(path)
        if record.get("schema") == AGENT_RUN_SCHEMA:
            records.append(record)
    return records


def _load_outcome_records(root: Path) -> list[dict[str, object]]:
    return _load_schema_records(root, "outcomes", AGENT_OUTCOME_SCHEMA)


def _load_schema_records(root: Path, directory: str, schema: str) -> list[dict[str, object]]:
    record_dir = root / directory
    if not record_dir.is_dir():
        return []
    records = []
    for path in sorted(record_dir.glob("*.json")):
        record = _read_json_object(path)
        if record.get("schema") == schema:
            records.append(record)
    return records


def _load_agent_snapshot(root: Path, snapshot_id: str) -> dict[str, object]:
    safe_snapshot = _safe_run_id(snapshot_id)
    path = safe_child(root, "snapshots", f"{safe_snapshot}.json")
    if not path.exists():
        raise FileNotFoundError(f"Agent snapshot not found: {safe_snapshot}")
    record = _read_json_object(path)
    if record.get("schema") != AGENT_SNAPSHOT_SCHEMA:
        raise ValueError(f"Agent snapshot has unsupported schema: {safe_snapshot}")
    return record


def _latest_agent_snapshot(root: Path) -> dict[str, object] | None:
    snapshot_dir = root / "snapshots"
    if not snapshot_dir.is_dir():
        return None
    snapshots: list[tuple[int, str, str, dict[str, object]]] = []
    for path in sorted(snapshot_dir.glob("*.json")):
        record = _read_json_object(path)
        if record.get("schema") != AGENT_SNAPSHOT_SCHEMA:
            continue
        snapshots.append(
            (
                path.stat().st_mtime_ns,
                str(record.get("generated_at") or ""),
                str(record.get("snapshot_id") or path.stem),
                record,
            )
        )
    if not snapshots:
        return None
    return max(snapshots, key=lambda item: item[:3])[3]


def _experiment_snapshot_state(vault: Path, root: Path) -> dict[str, object]:
    artifact_records: dict[str, list[dict[str, object]]] = {}
    artifact_counts: dict[str, int] = {}
    records_by_type: dict[str, list[dict[str, object]]] = {}
    for artifact_type, directory, schema in _snapshot_artifact_specs():
        records = _load_schema_records(root, directory, schema)
        records_by_type[artifact_type] = records
        artifact_counts[artifact_type] = len(records)
        artifact_records[artifact_type] = [
            _snapshot_record_ref(record)
            for record in records
        ]
    reports = _snapshot_report_state(vault, root.name)
    return {
        "experiment": _snapshot_experiment_config(root, records_by_type),
        "artifact_counts": artifact_counts,
        "artifacts": artifact_records,
        "reports": reports,
        "outcomes": _snapshot_outcome_summary(records_by_type.get("outcomes", [])),
        "variants": _snapshot_variant_distribution(
            records_by_type.get("runs", []),
            records_by_type.get("outcomes", []),
        ),
        "plans": _snapshot_plan_summary(records_by_type.get("plans", [])),
        "controls": _snapshot_control_summary(records_by_type, reports),
        "snapshot_count": len(_load_schema_records(root, "snapshots", AGENT_SNAPSHOT_SCHEMA)),
    }


def _snapshot_artifact_specs() -> tuple[tuple[str, str, str], ...]:
    return (
        ("runs", "runs", AGENT_RUN_SCHEMA),
        ("plans", "plans", AGENT_PLAN_SCHEMA),
        ("suites", "suites", AGENT_SUITE_SCHEMA),
        ("suite_reports", "suite-reports", AGENT_SUITE_REPORT_SCHEMA),
        ("arenas", "arenas", AGENT_ARENA_SCHEMA),
        ("arena_reports", "arena-reports", AGENT_ARENA_REPORT_SCHEMA),
        ("judge_panels", "judge-panels", AGENT_JUDGE_PANEL_SCHEMA),
        ("judge_reports", "judge-panel-reports", AGENT_JUDGE_PANEL_REPORT_SCHEMA),
        ("pipelines", "pipelines", AGENT_PIPELINE_SCHEMA),
        ("pipeline_advances", "pipeline-advances", AGENT_PIPELINE_ADVANCE_SCHEMA),
        ("outcomes", "outcomes", AGENT_OUTCOME_SCHEMA),
        ("claims", "claims", AGENT_CLAIM_SCHEMA),
        ("dispatches", "dispatches", AGENT_DISPATCH_SCHEMA),
        ("holds", "holds", AGENT_HOLD_SCHEMA),
        ("quarantines", "quarantines", AGENT_QUARANTINE_SCHEMA),
        ("circuits", "circuits", AGENT_CIRCUIT_SCHEMA),
        ("heartbeats", "heartbeats", AGENT_HEARTBEAT_SCHEMA),
        ("retries", "retries", AGENT_RETRY_SCHEMA),
        ("scorecards", "scorecards", AGENT_SCORECARD_SCHEMA),
        ("work_packets", "work-packets", AGENT_WORK_PACKET_SCHEMA),
        ("merges", "merges", AGENT_MERGE_SCHEMA),
        ("gates", "gates", AGENT_GATE_SCHEMA),
        ("quorums", "quorums", AGENT_QUORUM_SCHEMA),
        ("adjudications", "adjudications", AGENT_ADJUDICATION_SCHEMA),
        ("promotions", "promotions", AGENT_PROMOTION_SCHEMA),
        ("improvements", "improvements", AGENT_IMPROVEMENT_SCHEMA),
        ("memories", "memories", AGENT_MEMORY_SCHEMA),
        ("curricula", "curricula", AGENT_CURRICULUM_SCHEMA),
        ("allocations", "allocations", AGENT_ALLOCATION_SCHEMA),
        ("routes", "routes", AGENT_ROUTE_SCHEMA),
        ("readiness", "readiness", AGENT_READINESS_SCHEMA),
        ("rollouts", "rollouts", AGENT_ROLLOUT_SCHEMA),
        ("rollout_checks", "rollout-checks", AGENT_ROLLOUT_CHECK_SCHEMA),
        ("evolutions", "evolutions", AGENT_EVOLVE_SCHEMA),
        ("power", "power", AGENT_POWER_SCHEMA),
        ("schedules", "schedules", AGENT_SCHEDULE_SCHEMA),
        ("schedule_reports", "schedule-reports", AGENT_SCHEDULE_REPORT_SCHEMA),
        ("leaderboards", "leaderboards", AGENT_LEADERBOARD_SCHEMA),
        ("config_proposals", "config-proposals", AGENT_CONFIG_PROPOSAL_SCHEMA),
        ("mix", "mix", AGENT_MIX_SCHEMA),
        ("comparisons", "comparisons", AGENT_COMPARISON_SCHEMA),
        ("decisions", "decisions", AGENT_DECISION_SCHEMA),
        ("drift", "drift", AGENT_DRIFT_SCHEMA),
        ("balances", "balances", AGENT_BALANCE_SCHEMA),
    )


def _snapshot_report_specs() -> tuple[tuple[str, str], ...]:
    return (
        ("audits", AGENT_AUDIT_SCHEMA),
        ("preflights", AGENT_PREFLIGHT_SCHEMA),
        ("timelines", AGENT_TIMELINE_SCHEMA),
        ("watchdogs", AGENT_WATCHDOG_SCHEMA),
        ("capacity", AGENT_CAPACITY_SCHEMA),
        ("slo", AGENT_SLO_SCHEMA),
        ("budgets", AGENT_BUDGET_SCHEMA),
        ("dashboards", AGENT_DASHBOARD_SCHEMA),
        ("orchestrations", AGENT_ORCHESTRATION_SCHEMA),
        ("recoveries", AGENT_RECOVERY_SCHEMA),
        ("cycles", AGENT_CYCLE_SCHEMA),
        ("loops", AGENT_LOOP_SCHEMA),
        ("ingests", AGENT_INGEST_SCHEMA),
        ("manifests", AGENT_MANIFEST_SCHEMA),
        ("manifest_verifications", AGENT_MANIFEST_VERIFICATION_SCHEMA),
    )


def _snapshot_report_state(vault: Path, experiment_slug: str) -> dict[str, list[dict[str, object]]]:
    report_root = safe_child(vault, "agent-runs")
    reports: dict[str, list[dict[str, object]]] = {}
    for report_type, schema in _snapshot_report_specs():
        records = [
            record
            for record in _load_schema_records(report_root, "_reports", schema)
            if _agent_report_matches_manifest_scope(record, experiment_slug)
        ]
        reports[report_type] = [_snapshot_record_ref(record) for record in records]
    return reports


def _snapshot_record_ref(record: Mapping[str, object]) -> dict[str, object]:
    ref: dict[str, object] = {
        "content_sha256": _hash_json(record),
    }
    artifact_id = _agent_artifact_id(record)
    if artifact_id:
        ref["artifact_id"] = artifact_id
    timestamp = _snapshot_record_timestamp(record)
    if timestamp:
        ref["generated_at"] = timestamp
    status = _snapshot_record_status(record)
    if status:
        ref["status"] = status
    for key in (
        "run_id",
        "plan_id",
        "suite_id",
        "arena_id",
        "panel_id",
        "pipeline_id",
        "schedule_id",
        "variant_id",
        "winner_variant_id",
        "candidate_variant_id",
        "baseline_variant_id",
    ):
        value = record.get(key)
        if isinstance(value, str) and value:
            ref[key] = value
    return ref


def _snapshot_record_timestamp(record: Mapping[str, object]) -> str | None:
    for key in ("generated_at", "logged_at", "created_at"):
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    claim = record.get("claim")
    if isinstance(claim, Mapping):
        claimed_at = claim.get("claimed_at")
        if isinstance(claimed_at, str) and claimed_at:
            return claimed_at
    heartbeat = record.get("heartbeat")
    if isinstance(heartbeat, Mapping):
        heartbeat_at = heartbeat.get("heartbeat_at")
        if isinstance(heartbeat_at, str) and heartbeat_at:
            return heartbeat_at
    return None


def _snapshot_record_status(record: Mapping[str, object]) -> str | None:
    for key in (
        "snapshot_status",
        "status",
        "merge_status",
        "gate_status",
        "decision_status",
        "quorum_status",
        "promotion_status",
        "readiness_status",
        "rollout_status",
        "evolve_status",
        "power_status",
        "schedule_status",
        "report_status",
        "leaderboard_status",
        "config_status",
        "drift_status",
        "balance_status",
        "capacity_status",
        "slo_status",
        "budget_status",
        "preflight_status",
        "circuit_status",
        "hold_status",
        "quarantine_status",
        "dispatch_status",
        "orchestration_status",
        "recovery_status",
        "cycle_status",
        "loop_status",
        "panel_status",
        "arena_status",
        "pipeline_status",
        "advance_status",
        "ingest_status",
        "decision",
        "action",
    ):
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _snapshot_experiment_config(
    root: Path,
    records_by_type: Mapping[str, list[dict[str, object]]],
) -> dict[str, object]:
    records = [
        record
        for artifact_type in (
            "runs",
            "plans",
            "suites",
            "arenas",
            "judge_panels",
            "pipelines",
            "schedules",
            "leaderboards",
            "config_proposals",
        )
        for record in records_by_type.get(artifact_type, [])
    ]
    config_hashes = sorted(
        {
            str(experiment.get("config_hash"))
            for record in records
            for experiment in [record.get("experiment") if isinstance(record.get("experiment"), Mapping) else {}]
            if isinstance(experiment.get("config_hash"), str)
        }
    )
    if not records:
        return {
            "slug": root.name,
            "config_status": "missing",
            "config_hashes": config_hashes,
        }
    latest = max(
        records,
        key=lambda item: (
            str(_snapshot_record_timestamp(item) or ""),
            str(_agent_artifact_id(item) or ""),
        ),
    )
    experiment = latest.get("experiment") if isinstance(latest.get("experiment"), Mapping) else {}
    variants = latest.get("variants") if isinstance(latest.get("variants"), list) else []
    primary_metric = experiment.get("primary_metric") if isinstance(experiment.get("primary_metric"), Mapping) else {}
    rubric = experiment.get("rubric") if isinstance(experiment.get("rubric"), Mapping) else {}
    guardrails = experiment.get("guardrails") if isinstance(experiment.get("guardrails"), list) else []
    traffic_salt = str(experiment.get("traffic_salt") or "")
    return {
        "slug": str(experiment.get("slug") or root.name),
        "name_sha256": _hash_text(str(experiment.get("name") or root.name)),
        "description_sha256": _hash_text(str(experiment.get("description") or "")),
        "latest_config_hash": experiment.get("config_hash"),
        "config_hashes": config_hashes,
        "primary_metric": dict(primary_metric),
        "rubric_sha256": _hash_json(rubric),
        "rubric_criteria": len(rubric.get("criteria") if isinstance(rubric.get("criteria"), list) else []),
        "traffic_salt_sha256": _hash_text(traffic_salt),
        "guardrail_count": len(guardrails),
        "guardrails_sha256": _hash_json(guardrails),
        "min_trials_per_variant": experiment.get("min_trials_per_variant"),
        "variants": [
            _snapshot_variant_config(item)
            for item in variants
            if isinstance(item, Mapping)
        ],
        "source_artifact_id": _agent_artifact_id(latest),
        "source_generated_at": _snapshot_record_timestamp(latest),
    }


def _snapshot_variant_config(variant: Mapping[str, object]) -> dict[str, object]:
    settings = variant.get("settings") if isinstance(variant.get("settings"), Mapping) else {}
    payload: dict[str, object] = {
        "id": variant.get("id"),
        "provider": variant.get("provider"),
        "model": variant.get("model"),
        "weight": variant.get("weight"),
        "settings_sha256": _hash_json(settings),
    }
    adapter = variant.get("adapter")
    if isinstance(adapter, str) and adapter:
        payload["adapter"] = adapter
    return payload


def _snapshot_outcome_summary(outcomes: list[dict[str, object]]) -> dict[str, object]:
    statuses: dict[str, int] = {}
    metric_names: set[str] = set()
    failure_codes: dict[str, int] = {}
    for outcome in outcomes:
        status = str(outcome.get("status") or "unknown")
        statuses[status] = statuses.get(status, 0) + 1
        metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), Mapping) else {}
        metric_names.update(str(key) for key in metrics.keys())
        failure_code = outcome.get("failure_code")
        if isinstance(failure_code, str) and failure_code:
            failure_codes[failure_code] = failure_codes.get(failure_code, 0) + 1
    return {
        "count": len(outcomes),
        "statuses": dict(sorted(statuses.items())),
        "metric_names": sorted(metric_names),
        "failure_codes": dict(sorted(failure_codes.items())),
    }


def _snapshot_variant_distribution(
    runs: list[dict[str, object]],
    outcomes: list[dict[str, object]],
) -> dict[str, object]:
    scheduled: dict[str, int] = {}
    completed: dict[str, int] = {}
    failed: dict[str, int] = {}
    for run in runs:
        selected = run.get("selected_variant") if isinstance(run.get("selected_variant"), Mapping) else {}
        variant_id = selected.get("id")
        if isinstance(variant_id, str) and variant_id:
            scheduled[variant_id] = scheduled.get(variant_id, 0) + 1
    for outcome in outcomes:
        variant = outcome.get("variant") if isinstance(outcome.get("variant"), Mapping) else {}
        variant_id = variant.get("id")
        if not isinstance(variant_id, str) or not variant_id:
            continue
        completed[variant_id] = completed.get(variant_id, 0) + 1
        if outcome.get("status") == "failed":
            failed[variant_id] = failed.get(variant_id, 0) + 1
    return {
        "scheduled": dict(sorted(scheduled.items())),
        "completed": dict(sorted(completed.items())),
        "failed": dict(sorted(failed.items())),
    }


def _snapshot_plan_summary(plans: list[dict[str, object]]) -> dict[str, object]:
    lanes: set[str] = set()
    merge_strategies: dict[str, int] = {}
    total_runs = 0
    for plan in plans:
        parallel = plan.get("parallel") if isinstance(plan.get("parallel"), Mapping) else {}
        total_runs += int(parallel.get("run_count") or 0)
        strategy = str(parallel.get("merge_strategy") or "unknown")
        merge_strategies[strategy] = merge_strategies.get(strategy, 0) + 1
        raw_lanes = parallel.get("lanes") if isinstance(parallel.get("lanes"), list) else []
        for lane in raw_lanes:
            if not isinstance(lane, Mapping):
                continue
            lane_id = lane.get("id")
            if isinstance(lane_id, str) and lane_id:
                lanes.add(lane_id)
    return {
        "count": len(plans),
        "scheduled_runs": total_runs,
        "lane_ids": sorted(lanes),
        "merge_strategies": dict(sorted(merge_strategies.items())),
    }


def _snapshot_control_summary(
    records_by_type: Mapping[str, list[dict[str, object]]],
    reports: Mapping[str, list[dict[str, object]]],
) -> dict[str, object]:
    controls: dict[str, object] = {}
    for artifact_type in (
        "gates",
        "quorums",
        "adjudications",
        "promotions",
        "comparisons",
        "decisions",
        "drift",
        "balances",
        "allocations",
        "routes",
        "readiness",
        "rollouts",
        "rollout_checks",
        "evolutions",
        "circuits",
        "leaderboards",
        "config_proposals",
    ):
        latest = _snapshot_latest_ref(records_by_type.get(artifact_type, []))
        if latest:
            controls[artifact_type] = latest
    for report_type in ("budgets", "capacity", "slo", "watchdogs", "preflights", "manifests"):
        latest_report = _snapshot_latest_ref(reports.get(report_type, []))
        if latest_report:
            controls[f"reports.{report_type}"] = latest_report
    return controls


def _snapshot_latest_ref(records: list[dict[str, object]]) -> dict[str, object] | None:
    if not records:
        return None
    return max(
        records,
        key=lambda item: (
            str(item.get("generated_at") or ""),
            str(item.get("artifact_id") or ""),
        ),
    )


def _snapshot_section_hashes(state: Mapping[str, object] | None) -> dict[str, str]:
    if not isinstance(state, Mapping):
        return {}
    section_hashes: dict[str, str] = {}
    for key in ("experiment", "artifact_counts", "outcomes", "variants", "plans", "controls"):
        section_hashes[key] = _hash_json(state.get(key))
    artifacts = state.get("artifacts") if isinstance(state.get("artifacts"), Mapping) else {}
    for artifact_type, records in sorted(artifacts.items()):
        section_hashes[f"artifacts.{artifact_type}"] = _hash_json(records)
    reports = state.get("reports") if isinstance(state.get("reports"), Mapping) else {}
    for report_type, records in sorted(reports.items()):
        section_hashes[f"reports.{report_type}"] = _hash_json(records)
    return section_hashes


def _snapshot_changes(
    current_hashes: Mapping[str, object],
    baseline_hashes: Mapping[str, object],
) -> list[dict[str, object]]:
    changes: list[dict[str, object]] = []
    for section in sorted(set(current_hashes.keys()) | set(baseline_hashes.keys())):
        current = current_hashes.get(section)
        baseline = baseline_hashes.get(section)
        if current == baseline:
            continue
        if baseline is None:
            change_type = "added"
        elif current is None:
            change_type = "removed"
        else:
            change_type = "changed"
        changes.append(
            {
                "section": section,
                "change_type": change_type,
                "baseline_sha256": baseline,
                "current_sha256": current,
            }
        )
    return changes


def _snapshot_summary(
    state: Mapping[str, object],
    changes: list[dict[str, object]],
    baseline_record: Mapping[str, object] | None,
) -> dict[str, object]:
    artifacts = state.get("artifacts") if isinstance(state.get("artifacts"), Mapping) else {}
    reports = state.get("reports") if isinstance(state.get("reports"), Mapping) else {}
    artifact_records = sum(len(value) for value in artifacts.values() if isinstance(value, list))
    report_records = sum(len(value) for value in reports.values() if isinstance(value, list))
    return {
        "artifact_records": artifact_records,
        "report_records": report_records,
        "snapshots": int(state.get("snapshot_count") or 0),
        "changed_sections": len(changes),
        "baseline_snapshot_id": (
            baseline_record.get("snapshot_id")
            if isinstance(baseline_record, Mapping)
            else None
        ),
        "changed_section_names": [
            str(item.get("section"))
            for item in changes
            if isinstance(item.get("section"), str)
        ],
    }


def _agent_manifest_files(
    vault: Path,
    *,
    experiment: str | None,
    include_reports: bool,
) -> list[Path]:
    roots = _experiment_roots(vault, experiment=experiment)
    paths: list[Path] = []
    for root in roots:
        paths.extend(_agent_artifact_files(root))
    if include_reports:
        paths.extend(
            _agent_report_artifact_files(
                vault,
                experiment=slugify(experiment, fallback="all") if experiment else None,
            )
        )
    unique = {_relative_vault_path(vault, path): path for path in paths}
    return [unique[key] for key in sorted(unique)]


def _agent_artifact_files(root: Path) -> list[Path]:
    if not root.is_dir() or root.is_symlink():
        return []
    paths: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        if path.suffix not in {".json", ".md", ".html"}:
            continue
        if _agent_manifest_skip_path(path):
            continue
        paths.append(path)
    return sorted(paths)


def _agent_report_artifact_files(vault: Path, *, experiment: str | None) -> list[Path]:
    report_root = safe_child(vault, "agent-runs", "_reports")
    if not report_root.is_dir() or report_root.is_symlink():
        return []
    paths: list[Path] = []
    included_stems: set[str] = set()
    for path in sorted(report_root.glob("*.json")):
        if not path.is_file() or path.is_symlink() or _agent_manifest_skip_path(path):
            continue
        if experiment is not None:
            try:
                record = _read_json_object(path)
            except (OSError, ValueError, json.JSONDecodeError):
                continue
            if not _agent_report_matches_manifest_scope(record, experiment):
                continue
        paths.append(path)
        included_stems.add(path.stem)
    for path in sorted(report_root.glob("*.md")):
        if not path.is_file() or path.is_symlink() or _agent_manifest_skip_path(path):
            continue
        if experiment is None or path.stem in included_stems:
            paths.append(path)
    return sorted(paths)


def _agent_report_matches_manifest_scope(record: Mapping[str, object], experiment: str) -> bool:
    raw_scope = record.get("scope")
    if isinstance(raw_scope, str):
        return raw_scope in {"all", experiment}
    if isinstance(raw_scope, Mapping):
        scope_experiment = raw_scope.get("experiment")
        if scope_experiment in {"all", experiment}:
            return True
        experiments = raw_scope.get("experiments")
        if isinstance(experiments, list) and experiment in {str(item) for item in experiments}:
            return True
    raw_experiment = record.get("experiment")
    if isinstance(raw_experiment, str):
        return raw_experiment == experiment
    if isinstance(raw_experiment, Mapping):
        return raw_experiment.get("slug") == experiment or raw_experiment.get("name") == experiment
    return False


def _agent_manifest_skip_path(path: Path) -> bool:
    return path.name.startswith(("agent-manifest-", "agent-manifest-verification-"))


def _agent_manifest_artifact(vault: Path, path: Path) -> dict[str, object]:
    relative = _relative_vault_path(vault, path)
    stat = path.stat()
    artifact: dict[str, object] = {
        "path": relative,
        "artifact_type": _agent_artifact_type(relative),
        "suffix": path.suffix,
        "bytes": stat.st_size,
        "sha256": _sha256_file(path),
    }
    if path.suffix == ".json":
        try:
            parsed = _read_json_object(path)
        except (OSError, ValueError, json.JSONDecodeError):
            parsed = {}
        schema = parsed.get("schema")
        if isinstance(schema, str):
            artifact["schema"] = schema
        generated_at = parsed.get("generated_at")
        if isinstance(generated_at, str):
            artifact["generated_at"] = generated_at
        artifact_id = _agent_artifact_id(parsed)
        if artifact_id:
            artifact["artifact_id"] = artifact_id
    return artifact


def _agent_artifact_type(relative_path: str) -> str:
    parts = PurePath(relative_path).parts
    if len(parts) >= 3 and parts[0] == "agent-runs":
        if parts[1] == "_reports":
            return "report"
        return parts[2]
    return "artifact"


def _agent_artifact_id(record: Mapping[str, object]) -> str | None:
    for key in (
        "run_id",
        "plan_id",
        "suite_id",
        "report_id",
        "arena_id",
        "panel_id",
        "pipeline_id",
        "advance_id",
        "outcome_id",
        "claim_id",
        "dispatch_id",
        "hold_id",
        "heartbeat_id",
        "retry_id",
        "packet_id",
        "merge_id",
        "gate_id",
        "quorum_id",
        "adjudication_id",
        "promotion_id",
        "loop_id",
        "memory_id",
        "curriculum_id",
        "allocation_id",
        "route_id",
        "readiness_id",
        "rollout_id",
        "check_id",
        "evolve_id",
        "power_id",
        "schedule_id",
        "leaderboard_id",
        "config_id",
        "comparison_id",
        "decision_id",
        "drift_id",
        "balance_id",
        "audit_id",
        "preflight_id",
        "timeline_id",
        "watchdog_id",
        "capacity_id",
        "slo_id",
        "mix_id",
        "snapshot_id",
        "budget_id",
        "dashboard_id",
        "orchestration_id",
        "recovery_id",
        "cycle_id",
    ):
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _load_agent_manifest(
    vault: Path,
    *,
    manifest_id: str | None,
) -> tuple[Path, dict[str, object]]:
    report_root = safe_child(vault, "agent-runs", "_reports")
    if manifest_id:
        safe_manifest = _safe_run_id(manifest_id)
        path = safe_child(report_root, f"{safe_manifest}.json")
        if not path.exists():
            raise FileNotFoundError(f"Agent manifest not found: {safe_manifest}")
        record = _read_json_object(path)
        if record.get("schema") != AGENT_MANIFEST_SCHEMA:
            raise ValueError(f"Agent manifest has unsupported schema: {safe_manifest}")
        return path, record
    manifests = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_MANIFEST_SCHEMA)
    if not manifests:
        raise FileNotFoundError("No agent manifests have been recorded")
    latest = max(manifests, key=lambda item: str(item.get("generated_at") or ""))
    latest_id = str(latest.get("manifest_id") or "")
    if not latest_id:
        raise ValueError("Latest agent manifest is missing manifest_id")
    path = safe_child(report_root, f"{_safe_run_id(latest_id)}.json")
    return path, latest


def _agent_manifest_target(vault: Path, relative_path: str) -> Path:
    if "\\" in relative_path:
        raise ValueError("agent manifest paths must use forward slashes")
    pure = PurePath(relative_path)
    if pure.is_absolute() or not pure.parts or any(part == ".." for part in pure.parts):
        raise ValueError("agent manifest contains unsafe artifact path")
    return safe_child(vault, *pure.parts)


def _manifest_finding(
    severity: str,
    code: str,
    path: str,
    message: str,
) -> dict[str, object]:
    return {
        "severity": severity,
        "code": code,
        "path": _safe_text_label(path, field="manifest path", max_length=500),
        "message": message,
    }


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _budget_reports_for_experiment(vault: Path, experiment_slug: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_BUDGET_SCHEMA)
    return [
        report
        for report in reports
        if str(report.get("scope") or "all") in {"all", experiment_slug}
    ]


def _dashboard_reports_for_experiment(vault: Path, experiment_slug: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_DASHBOARD_SCHEMA)
    return [
        report
        for report in reports
        if str(report.get("scope") or "all") in {"all", experiment_slug}
    ]


def _orchestration_reports_for_experiment(vault: Path, experiment_slug: str) -> list[dict[str, object]]:
    reports = _load_schema_records(
        safe_child(vault, "agent-runs"),
        "_reports",
        AGENT_ORCHESTRATION_SCHEMA,
    )
    return [
        report
        for report in reports
        if experiment_slug in _orchestration_report_experiments(report)
    ]


def _status_budget_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_BUDGET_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if str(report.get("scope") or "all") in {"all", scope}
    ]


def _status_capacity_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_CAPACITY_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if _capacity_report_matches_scope(report, scope)
    ]


def _capacity_report_matches_scope(report: Mapping[str, object], scope: str) -> bool:
    raw_scope = report.get("scope")
    if not isinstance(raw_scope, Mapping):
        return False
    experiment = raw_scope.get("experiment")
    if experiment in {"all", scope}:
        return True
    experiments = raw_scope.get("experiments")
    return isinstance(experiments, list) and scope in {str(item) for item in experiments}


def _status_slo_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_SLO_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if _slo_report_matches_scope(report, scope)
    ]


def _slo_report_matches_scope(report: Mapping[str, object], scope: str) -> bool:
    raw_scope = report.get("scope")
    if not isinstance(raw_scope, Mapping):
        return False
    experiment = raw_scope.get("experiment")
    if experiment in {"all", scope}:
        return True
    experiments = raw_scope.get("experiments")
    return isinstance(experiments, list) and scope in {str(item) for item in experiments}


def _status_dashboard_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_DASHBOARD_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if str(report.get("scope") or "all") in {"all", scope}
    ]


def _status_ingest_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_INGEST_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if str(report.get("scope") or "all") in {"all", scope}
    ]


def _status_orchestration_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(
        safe_child(vault, "agent-runs"),
        "_reports",
        AGENT_ORCHESTRATION_SCHEMA,
    )
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if scope in _orchestration_report_experiments(report)
    ]


def _status_recovery_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_RECOVERY_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if str(report.get("scope") or "all") in {"all", scope}
    ]


def _status_cycle_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_CYCLE_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if _cycle_report_matches_scope(report, scope)
    ]


def _cycle_report_matches_scope(report: Mapping[str, object], scope: str) -> bool:
    raw_scope = report.get("scope")
    if not isinstance(raw_scope, Mapping):
        return False
    experiment = raw_scope.get("experiment")
    return experiment in {"all", scope}


def _status_loop_reports(vault: Path, scope: str) -> list[dict[str, object]]:
    reports = _load_schema_records(safe_child(vault, "agent-runs"), "_reports", AGENT_LOOP_SCHEMA)
    if scope == "all":
        return reports
    return [
        report
        for report in reports
        if _loop_report_matches_scope(report, scope)
    ]


def _loop_report_matches_scope(report: Mapping[str, object], scope: str) -> bool:
    raw_scope = report.get("scope")
    if not isinstance(raw_scope, Mapping):
        return False
    experiment = raw_scope.get("experiment")
    return experiment in {"all", scope}


def _provider_mix_summary(
    spec: ExperimentSpec,
    runs: list[dict[str, object]],
    outcomes: list[dict[str, object]],
) -> list[dict[str, object]]:
    providers: dict[str, dict[str, object]] = {}
    total_weight = sum(variant.weight for variant in spec.variants)
    for variant in spec.variants:
        provider = variant.provider
        entry = providers.setdefault(provider, _empty_provider_mix(provider))
        entry["configured_variants"] = int(entry["configured_variants"]) + 1
        entry["configured_weight"] = round(float(entry["configured_weight"]) + variant.weight, 6)
        _mix_set_add(entry, "variant_ids", variant.id)
        _mix_set_add(entry, "models", variant.model)
        if variant.adapter:
            _mix_set_add(entry, "adapters", variant.adapter)
    for run in runs:
        selected = run.get("selected_variant") if isinstance(run.get("selected_variant"), Mapping) else {}
        provider = _safe_provider(str(selected.get("provider") or "custom"))
        entry = providers.setdefault(provider, _empty_provider_mix(provider))
        entry["scheduled_runs"] = int(entry["scheduled_runs"]) + 1
        variant_id = selected.get("id")
        if isinstance(variant_id, str) and variant_id:
            _mix_set_add(entry, "scheduled_variant_ids", variant_id)
        model = selected.get("model")
        if isinstance(model, str) and model:
            _mix_set_add(entry, "models", model)
        adapter = selected.get("adapter")
        if isinstance(adapter, str) and adapter:
            _mix_set_add(entry, "adapters", adapter)
    for outcome in outcomes:
        variant = outcome.get("variant") if isinstance(outcome.get("variant"), Mapping) else {}
        provider = _safe_provider(str(variant.get("provider") or "custom"))
        entry = providers.setdefault(provider, _empty_provider_mix(provider))
        entry["completed_outcomes"] = int(entry["completed_outcomes"]) + 1
        if outcome.get("status") == "failed":
            entry["failed_outcomes"] = int(entry["failed_outcomes"]) + 1
        variant_id = variant.get("id")
        if isinstance(variant_id, str) and variant_id:
            _mix_set_add(entry, "completed_variant_ids", variant_id)
        model = variant.get("model")
        if isinstance(model, str) and model:
            _mix_set_add(entry, "models", model)
    scheduled_total = sum(int(item["scheduled_runs"]) for item in providers.values())
    completed_total = sum(int(item["completed_outcomes"]) for item in providers.values())
    rows: list[dict[str, object]] = []
    for provider, entry in providers.items():
        configured_weight = float(entry["configured_weight"])
        scheduled_runs = int(entry["scheduled_runs"])
        completed_outcomes = int(entry["completed_outcomes"])
        row = {
            "provider": provider,
            "local": provider in LOCAL_AGENT_PROVIDERS,
            "configured_variants": int(entry["configured_variants"]),
            "configured_weight": round(configured_weight, 6),
            "configured_weight_share": (
                round(configured_weight / total_weight, 6)
                if total_weight > 0
                else None
            ),
            "scheduled_runs": scheduled_runs,
            "scheduled_share": (
                round(scheduled_runs / scheduled_total, 6)
                if scheduled_total
                else None
            ),
            "completed_outcomes": completed_outcomes,
            "completed_share": (
                round(completed_outcomes / completed_total, 6)
                if completed_total
                else None
            ),
            "failed_outcomes": int(entry["failed_outcomes"]),
            "variant_ids": sorted(entry["variant_ids"]),
            "scheduled_variant_ids": sorted(entry["scheduled_variant_ids"]),
            "completed_variant_ids": sorted(entry["completed_variant_ids"]),
            "models": sorted(entry["models"]),
            "adapters": sorted(entry["adapters"]),
        }
        rows.append(row)
    rows.sort(key=lambda item: (-float(item.get("configured_weight_share") or 0.0), str(item["provider"])))
    return rows


def _empty_provider_mix(provider: str) -> dict[str, object]:
    return {
        "provider": provider,
        "configured_variants": 0,
        "configured_weight": 0.0,
        "scheduled_runs": 0,
        "completed_outcomes": 0,
        "failed_outcomes": 0,
        "variant_ids": set(),
        "scheduled_variant_ids": set(),
        "completed_variant_ids": set(),
        "models": set(),
        "adapters": set(),
    }


def _mix_set_add(entry: dict[str, object], key: str, value: str) -> None:
    values = entry.get(key)
    if isinstance(values, set) and value:
        values.add(value)


def _lane_provider_mix(
    runs: list[dict[str, object]],
    outcomes: list[dict[str, object]],
) -> list[dict[str, object]]:
    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    lane_entries: dict[str, dict[str, dict[str, int]]] = {}
    for run in runs:
        run_id = run.get("run_id")
        parallel = run.get("parallel") if isinstance(run.get("parallel"), Mapping) else {}
        lane_id = str(parallel.get("lane_id") or "single")
        selected = run.get("selected_variant") if isinstance(run.get("selected_variant"), Mapping) else {}
        provider = _safe_provider(str(selected.get("provider") or "custom"))
        lane = lane_entries.setdefault(lane_id, {})
        provider_counts = lane.setdefault(provider, {"scheduled_runs": 0, "completed_outcomes": 0})
        provider_counts["scheduled_runs"] += 1
        if isinstance(run_id, str) and run_id in outcomes_by_run:
            provider_counts["completed_outcomes"] += 1
    rows: list[dict[str, object]] = []
    for lane_id, providers in sorted(lane_entries.items()):
        scheduled = sum(item["scheduled_runs"] for item in providers.values())
        completed = sum(item["completed_outcomes"] for item in providers.values())
        rows.append(
            {
                "lane_id": lane_id,
                "provider_count": len(providers),
                "scheduled_runs": scheduled,
                "completed_outcomes": completed,
                "providers": [
                    {
                        "provider": provider,
                        "scheduled_runs": counts["scheduled_runs"],
                        "completed_outcomes": counts["completed_outcomes"],
                    }
                    for provider, counts in sorted(providers.items())
                ],
            }
        )
    return rows


def _mix_findings(
    experiment: str,
    providers: list[dict[str, object]],
    *,
    policy: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    configured_providers = [item for item in providers if int(item.get("configured_variants") or 0) > 0]
    configured_variants = sum(int(item.get("configured_variants") or 0) for item in configured_providers)
    local_providers = [item for item in configured_providers if item.get("local") is True]
    if len(configured_providers) < int(policy["min_provider_count"]):
        findings.append(
            _mix_finding(
                "fail",
                "provider-count",
                experiment,
                f"Experiment config has {len(configured_providers)} provider(s).",
                actual=len(configured_providers),
                limit=int(policy["min_provider_count"]),
            )
        )
    if configured_variants < int(policy["min_variant_count"]):
        findings.append(
            _mix_finding(
                "fail",
                "variant-count",
                experiment,
                f"Experiment config has {configured_variants} variant(s).",
                actual=configured_variants,
                limit=int(policy["min_variant_count"]),
            )
        )
    max_weight = max((float(item.get("configured_weight_share") or 0.0) for item in configured_providers), default=0.0)
    if max_weight > float(policy["max_provider_weight_share"]):
        findings.append(
            _mix_finding(
                "fail",
                "provider-weight-concentration",
                experiment,
                "Configured traffic weight is too concentrated in one provider.",
                actual=max_weight,
                limit=float(policy["max_provider_weight_share"]),
            )
        )
    scheduled_providers = [item for item in providers if int(item.get("scheduled_runs") or 0) > 0]
    if not scheduled_providers:
        findings.append(_mix_finding("warn", "no-scheduled-runs", experiment, "No scheduled runs were found."))
    else:
        max_scheduled = max(float(item.get("scheduled_share") or 0.0) for item in scheduled_providers)
        if max_scheduled > float(policy["max_scheduled_provider_share"]):
            findings.append(
                _mix_finding(
                    "fail",
                    "scheduled-provider-concentration",
                    experiment,
                    "Scheduled runs are too concentrated in one provider.",
                    actual=max_scheduled,
                    limit=float(policy["max_scheduled_provider_share"]),
                )
            )
    completed_providers = [item for item in providers if int(item.get("completed_outcomes") or 0) > 0]
    if not completed_providers:
        findings.append(_mix_finding("warn", "no-completed-outcomes", experiment, "No completed outcomes were found."))
    else:
        max_completed = max(float(item.get("completed_share") or 0.0) for item in completed_providers)
        if max_completed > float(policy["max_completed_provider_share"]):
            findings.append(
                _mix_finding(
                    "fail",
                    "completed-provider-concentration",
                    experiment,
                    "Completed outcomes are too concentrated in one provider.",
                    actual=max_completed,
                    limit=float(policy["max_completed_provider_share"]),
                )
            )
    if bool(policy.get("require_local_provider")) and not local_providers:
        findings.append(
            _mix_finding(
                "fail",
                "local-provider-missing",
                experiment,
                "No configured provider is marked as local-first.",
            )
        )
    if not any(item.get("severity") == "fail" for item in findings):
        findings.append(
            _mix_finding(
                "pass",
                "mix-ready",
                experiment,
                "Provider and variant mix meets the configured diversity policy.",
            )
        )
    return findings


def _mix_summary(
    providers: list[dict[str, object]],
    lanes: list[dict[str, object]],
    findings: list[dict[str, object]],
) -> dict[str, object]:
    configured = [item for item in providers if int(item.get("configured_variants") or 0) > 0]
    scheduled = [item for item in providers if int(item.get("scheduled_runs") or 0) > 0]
    completed = [item for item in providers if int(item.get("completed_outcomes") or 0) > 0]
    adapters = {
        str(adapter)
        for item in providers
        for adapter in (item.get("adapters") if isinstance(item.get("adapters"), list) else [])
    }
    return {
        "provider_count": len(configured),
        "variant_count": sum(int(item.get("configured_variants") or 0) for item in configured),
        "adapter_count": len(adapters),
        "local_provider_count": sum(1 for item in configured if item.get("local") is True),
        "scheduled_provider_count": len(scheduled),
        "completed_provider_count": len(completed),
        "scheduled_runs": sum(int(item.get("scheduled_runs") or 0) for item in providers),
        "completed_outcomes": sum(int(item.get("completed_outcomes") or 0) for item in providers),
        "failed_outcomes": sum(int(item.get("failed_outcomes") or 0) for item in providers),
        "lane_count": len(lanes),
        "lanes_with_multiple_providers": sum(1 for item in lanes if int(item.get("provider_count") or 0) > 1),
        "max_provider_weight_share": max((float(item.get("configured_weight_share") or 0.0) for item in configured), default=0.0),
        "max_scheduled_provider_share": max((float(item.get("scheduled_share") or 0.0) for item in scheduled), default=0.0),
        "max_completed_provider_share": max((float(item.get("completed_share") or 0.0) for item in completed), default=0.0),
        "pass": sum(1 for item in findings if item.get("severity") == "pass"),
        "warn": sum(1 for item in findings if item.get("severity") == "warn"),
        "fail": sum(1 for item in findings if item.get("severity") == "fail"),
        "findings": len(findings),
    }


def _mix_recommendations(
    providers: list[dict[str, object]],
    lanes: list[dict[str, object]],
    findings: list[dict[str, object]],
    *,
    policy: Mapping[str, object],
) -> list[str]:
    codes = {str(item.get("code") or "") for item in findings}
    recommendations: list[str] = []
    if "provider-count" in codes or "variant-count" in codes:
        recommendations.append("Add at least one non-dominant provider variant before treating the experiment as cross-model.")
    if "provider-weight-concentration" in codes:
        recommendations.append("Lower the dominant provider weight or raise exploration weight for other providers.")
    if "scheduled-provider-concentration" in codes:
        recommendations.append("Run agent-matrix or agent-suite so scheduled work covers providers evenly.")
    if "completed-provider-concentration" in codes:
        recommendations.append("Complete outcomes for under-covered providers before trusting A/B or promotion evidence.")
    if "local-provider-missing" in codes:
        recommendations.append("Add an Ollama/local variant or drop --require-local-provider for cloud-only experiments.")
    if not lanes:
        recommendations.append("Create a parallel or matrix plan to evaluate provider coverage across agent lanes.")
    elif any(int(item.get("provider_count") or 0) < int(policy["min_provider_count"]) for item in lanes):
        recommendations.append("Use matrix plans for role-sensitive lanes so each lane sees more than one provider.")
    return recommendations or ["Provider mix is ready for cross-model comparison and promotion gates."]


def _mix_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
    *,
    actual: float | int | None = None,
    limit: float | int | None = None,
) -> dict[str, object]:
    finding: dict[str, object] = {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }
    if actual is not None:
        finding["actual"] = actual
    if limit is not None:
        finding["limit"] = limit
    return finding


def _orchestration_report_experiments(report: Mapping[str, object]) -> set[str]:
    scope = report.get("scope")
    if not isinstance(scope, Mapping):
        return set()
    experiments = scope.get("experiments")
    if not isinstance(experiments, list):
        return set()
    return {str(item) for item in experiments if isinstance(item, str) and item}


def _latest_schema_record(root: Path, directory: str, schema: str) -> dict[str, object] | None:
    records = _load_schema_records(root, directory, schema)
    return records[-1] if records else None


def _load_plan_record(vault: Path, plan_id: str) -> tuple[Path, dict[str, object]]:
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent plans have been recorded")
    matches = sorted(root.glob(f"*/plans/{plan_id}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent plan not found: {plan_id}")
    if len(matches) > 1:
        raise ValueError(f"Agent plan id is ambiguous: {plan_id}")
    return matches[0], _read_json_object(matches[0])


def _load_rollout_record(vault: Path, rollout_id: str) -> tuple[Path, dict[str, object]]:
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent rollouts have been recorded")
    matches = sorted(root.glob(f"*/rollouts/{rollout_id}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent rollout not found: {rollout_id}")
    if len(matches) > 1:
        raise ValueError(f"Agent rollout id is ambiguous: {rollout_id}")
    return matches[0], _read_json_object(matches[0])


def _load_suite_record(vault: Path, suite_id: str) -> tuple[Path, dict[str, object]]:
    suite = _safe_run_id(suite_id)
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent suites have been recorded")
    matches = sorted(root.glob(f"*/suites/{suite}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent suite not found: {suite}")
    if len(matches) > 1:
        raise ValueError(f"Agent suite id is ambiguous: {suite}")
    return matches[0], _read_json_object(matches[0])


def _load_curriculum_record(
    root: Path,
    *,
    curriculum_id: str | None,
) -> dict[str, object]:
    if curriculum_id:
        safe_id = _safe_run_id(curriculum_id)
        path = safe_child(root, "curricula", f"{safe_id}.json")
        if not path.exists():
            raise FileNotFoundError(f"Agent curriculum not found: {safe_id}")
        record = _read_json_object(path)
        if record.get("schema") != AGENT_CURRICULUM_SCHEMA:
            raise ValueError(f"Not an agent curriculum artifact: {safe_id}")
        return record
    record = _latest_schema_record(root, "curricula", AGENT_CURRICULUM_SCHEMA)
    if not record:
        raise FileNotFoundError(f"Agent experiment has no curriculum artifacts: {root.name}")
    return record


def _load_claim_record(vault: Path, claim_id: str) -> tuple[Path, dict[str, object]]:
    claim = _safe_run_id(claim_id)
    root = safe_child(vault, "agent-runs")
    if not root.exists():
        raise FileNotFoundError("No agent claims have been recorded")
    matches = sorted(root.glob(f"*/claims/{claim}.json"))
    if not matches:
        raise FileNotFoundError(f"Agent claim not found: {claim}")
    if len(matches) > 1:
        raise ValueError(f"Agent claim id is ambiguous: {claim}")
    return matches[0], _read_json_object(matches[0])


def _read_json_object(path: Path) -> dict[str, object]:
    parsed = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object: {path.name}")
    return parsed


def _run_experiment(run: Mapping[str, object]) -> dict[str, object]:
    experiment = run.get("experiment")
    if not isinstance(experiment, dict):
        raise ValueError("agent run record is missing experiment metadata")
    slug = experiment.get("slug")
    name = experiment.get("name")
    if not isinstance(slug, str) or not slug:
        raise ValueError("agent run record is missing experiment slug")
    if not isinstance(name, str) or not name:
        raise ValueError("agent run record is missing experiment name")
    return experiment


def _run_selected_variant(run: Mapping[str, object]) -> dict[str, object]:
    selected = run.get("selected_variant")
    if not isinstance(selected, dict) or not isinstance(selected.get("id"), str):
        raise ValueError("agent run record is missing selected variant")
    return selected


def _plan_experiment(plan: Mapping[str, object]) -> dict[str, object]:
    experiment = plan.get("experiment")
    if not isinstance(experiment, dict):
        raise ValueError("agent plan record is missing experiment metadata")
    slug = experiment.get("slug")
    name = experiment.get("name")
    if not isinstance(slug, str) or not slug:
        raise ValueError("agent plan record is missing experiment slug")
    if not isinstance(name, str) or not name:
        raise ValueError("agent plan record is missing experiment name")
    return experiment


def _suite_experiment(suite: Mapping[str, object]) -> dict[str, object]:
    experiment = suite.get("experiment")
    if not isinstance(experiment, dict):
        raise ValueError("agent suite record is missing experiment metadata")
    slug = experiment.get("slug")
    name = experiment.get("name")
    if not isinstance(slug, str) or not slug:
        raise ValueError("agent suite record is missing experiment slug")
    if not isinstance(name, str) or not name:
        raise ValueError("agent suite record is missing experiment name")
    return experiment


def _spec_from_suite(suite: Mapping[str, object]) -> ExperimentSpec:
    experiment = _suite_experiment(suite)
    variants = suite.get("variants")
    if not isinstance(variants, list) or not variants:
        raise ValueError("agent suite record is missing variants")
    config = {
        "experiment": experiment["name"],
        "description": experiment.get("description", ""),
        "primary_metric": experiment.get("primary_metric"),
        "rubric": experiment.get("rubric"),
        "traffic_salt": experiment.get("traffic_salt") or DEFAULT_TRAFFIC_SALT,
        "guardrails": experiment.get("guardrails") or [],
        "min_trials_per_variant": experiment.get(
            "min_trials_per_variant",
            DEFAULT_MIN_TRIALS_PER_VARIANT,
        ),
        "variants": variants,
    }
    return ExperimentSpec.from_mapping(config)


def _plan_runs(plan: Mapping[str, object]) -> list[dict[str, object]]:
    raw_runs = plan.get("runs")
    if not isinstance(raw_runs, list):
        raise ValueError("agent plan record is missing runs")
    runs: list[dict[str, object]] = []
    for raw in raw_runs:
        if not isinstance(raw, dict):
            raise ValueError("agent plan run entry must be an object")
        run_id = str(raw.get("run_id") or "")
        _safe_run_id(run_id)
        lane_id = _safe_label(str(raw.get("lane_id") or "lane"))
        role = _safe_text_label(str(raw.get("role") or lane_id), field="lane role")
        variant_id = slugify(str(raw.get("variant_id") or "variant"), fallback="variant")
        replica = raw.get("replica", 1)
        runs.append(
            {
                "run_id": run_id,
                "lane_id": lane_id,
                "role": role,
                "variant_id": variant_id,
                "replica": _positive_int(replica, field="replica"),
            }
        )
    return runs


def _effective_plan_runs(root: Path, plan: Mapping[str, object]) -> list[dict[str, object]]:
    runs = _plan_runs(plan)
    by_run_id = {str(item["run_id"]): dict(item) for item in runs}
    order = [str(item["run_id"]) for item in runs]
    plan_id = str(plan.get("plan_id") or "")
    retries = _load_schema_records(root, "retries", AGENT_RETRY_SCHEMA)
    for retry in retries:
        if retry.get("plan_id") != plan_id:
            continue
        if retry.get("replacement_policy") != "supersede-original":
            continue
        original_run_id = retry.get("original_run_id")
        replacement = retry.get("replacement_run")
        if not isinstance(original_run_id, str) or not isinstance(replacement, dict):
            continue
        replacement_run = _retry_plan_run(replacement, fallback=by_run_id.get(original_run_id))
        if replacement_run is None:
            continue
        try:
            index = order.index(original_run_id)
        except ValueError:
            order.append(str(replacement_run["run_id"]))
        else:
            order[index] = str(replacement_run["run_id"])
            by_run_id.pop(original_run_id, None)
        by_run_id[str(replacement_run["run_id"])] = replacement_run
    return [by_run_id[run_id] for run_id in order if run_id in by_run_id]


def _claim_strategy(value: str | None) -> str:
    if value is None:
        return DEFAULT_CLAIM_STRATEGY
    strategy = slugify(str(value), fallback=DEFAULT_CLAIM_STRATEGY)
    if strategy not in CLAIM_STRATEGIES:
        allowed = ", ".join(CLAIM_STRATEGIES)
        raise ValueError(f"claim_strategy must be one of: {allowed}")
    return strategy


@contextmanager
def _agent_claim_lock(root: Path, plan_id: str):
    safe_plan = _safe_plan_id(plan_id)
    lock_path = safe_child(root, "claim-locks", f"{safe_plan}.lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + CLAIM_LOCK_TIMEOUT_SECONDS
    acquired = False
    while not acquired:
        try:
            with lock_path.open("x", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {
                            "schema": "griosai.agent-claim-lock.v1",
                            "plan_id": safe_plan,
                            "created_at": _now(),
                        },
                        sort_keys=True,
                    )
                    + "\n"
                )
            acquired = True
        except FileExistsError:
            try:
                age = time.time() - lock_path.stat().st_mtime
            except FileNotFoundError:
                continue
            if age > CLAIM_LOCK_STALE_SECONDS:
                try:
                    lock_path.unlink()
                    continue
                except FileNotFoundError:
                    continue
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for agent claim lock: {safe_plan}")
            time.sleep(CLAIM_LOCK_POLL_SECONDS)
    try:
        yield
    finally:
        if acquired:
            try:
                lock_path.unlink()
            except FileNotFoundError:
                pass


def _claim_candidates(
    plan_runs: list[dict[str, object]],
    *,
    requested_lane: str | None,
    outcomes_by_run: Mapping[str, dict[str, object]],
    active_claims: Mapping[str, dict[str, object]],
    active_quarantines: list[dict[str, object]],
    run_records_by_id: Mapping[str, dict[str, object]],
) -> list[tuple[int, dict[str, object]]]:
    candidates: list[tuple[int, dict[str, object]]] = []
    for index, run in enumerate(plan_runs):
        run_id = str(run["run_id"])
        if requested_lane and run["lane_id"] != requested_lane:
            continue
        if run_id in outcomes_by_run:
            continue
        if run_id in active_claims:
            continue
        run_record = run_records_by_id.get(run_id)
        selected = _run_selected_variant(run_record) if isinstance(run_record, Mapping) else {}
        if _run_quarantine_summaries(run, selected, active_quarantines):
            continue
        candidates.append((index, run))
    return candidates


def _select_claim_candidate(
    plan_runs: list[dict[str, object]],
    candidates: list[tuple[int, dict[str, object]]],
    *,
    requested_lane: str | None,
    outcomes_by_run: Mapping[str, dict[str, object]],
    active_claims: Mapping[str, dict[str, object]],
    strategy: str,
) -> dict[str, object] | None:
    if not candidates:
        return None
    if strategy == "fifo":
        return dict(candidates[0][1])
    loads = _claim_loads(
        plan_runs,
        requested_lane=requested_lane,
        outcomes_by_run=outcomes_by_run,
        active_claims=active_claims,
    )
    _order, selected = min(
        candidates,
        key=lambda item: _claim_candidate_key(item[0], item[1], strategy=strategy, loads=loads),
    )
    return dict(selected)


def _claim_loads(
    plan_runs: list[dict[str, object]],
    *,
    requested_lane: str | None,
    outcomes_by_run: Mapping[str, dict[str, object]],
    active_claims: Mapping[str, dict[str, object]],
) -> dict[str, dict[str, int]]:
    loads = {"lane": {}, "variant": {}, "cell": {}}
    for run in plan_runs:
        if requested_lane and run["lane_id"] != requested_lane:
            continue
        run_id = str(run["run_id"])
        if run_id not in outcomes_by_run and run_id not in active_claims:
            continue
        lane_id = str(run["lane_id"])
        variant_id = str(run["variant_id"])
        cell_id = f"{lane_id}\0{variant_id}"
        loads["lane"][lane_id] = loads["lane"].get(lane_id, 0) + 1
        loads["variant"][variant_id] = loads["variant"].get(variant_id, 0) + 1
        loads["cell"][cell_id] = loads["cell"].get(cell_id, 0) + 1
    return loads


def _claim_candidate_key(
    order: int,
    run: Mapping[str, object],
    *,
    strategy: str,
    loads: Mapping[str, dict[str, int]],
) -> tuple[int, ...]:
    lane_id = str(run["lane_id"])
    variant_id = str(run["variant_id"])
    cell_id = f"{lane_id}\0{variant_id}"
    lane_load = loads["lane"].get(lane_id, 0)
    variant_load = loads["variant"].get(variant_id, 0)
    cell_load = loads["cell"].get(cell_id, 0)
    if strategy == "lane-balanced":
        return (lane_load, order)
    if strategy == "variant-balanced":
        return (variant_load, order)
    if strategy == "lane-variant-balanced":
        return (cell_load, lane_load, variant_load, order)
    return (order,)


def _retry_plan_run(
    replacement: Mapping[str, object],
    *,
    fallback: Mapping[str, object] | None,
) -> dict[str, object] | None:
    run_id = str(replacement.get("run_id") or "")
    try:
        _safe_run_id(run_id)
    except ValueError:
        return None
    lane_id = replacement.get("lane_id") or (fallback.get("lane_id") if fallback else "lane")
    role = replacement.get("role") or (fallback.get("role") if fallback else lane_id)
    variant_id = replacement.get("variant_id") or (fallback.get("variant_id") if fallback else "variant")
    replica = replacement.get("replica") or (fallback.get("replica") if fallback else 1)
    return {
        "run_id": run_id,
        "lane_id": _safe_label(str(lane_id or "lane")),
        "role": _safe_text_label(str(role or lane_id or "lane"), field="lane role"),
        "variant_id": slugify(str(variant_id or "variant"), fallback="variant"),
        "replica": _positive_int(replica, field="replica"),
        "retry_of_run_id": replacement.get("retry_of_run_id"),
    }


def _duplicate_run_warning(outcomes: list[dict[str, object]]) -> str | None:
    """Describe the loaded evidence in Markdown without changing the saved decision inputs."""
    seen: set[str] = set()
    logged = 0
    for outcome in outcomes:
        run_id = outcome.get("run_id")
        if isinstance(run_id, str) and run_id.strip():
            seen.add(run_id)
            logged += 1
    if logged == len(seen):
        return None
    runs = "run" if len(seen) == 1 else "runs"
    return (
        f"Repeated run IDs can inflate sample counts. These inputs contain {logged} logged outcomes "
        f"for {len(seen)} distinct {runs}. Agent status uses the latest result per run."
    )


def _latest_outcomes_by_run(outcomes: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    latest: dict[str, dict[str, object]] = {}
    for outcome in sorted(outcomes, key=lambda item: str(item.get("logged_at") or "")):
        run_id = outcome.get("run_id")
        if isinstance(run_id, str) and run_id:
            latest[run_id] = outcome
    return latest


def _active_claims_by_run(
    claims: list[dict[str, object]],
    *,
    heartbeats: list[dict[str, object]] | None = None,
    now: datetime,
) -> dict[str, dict[str, object]]:
    active: dict[str, dict[str, object]] = {}
    heartbeats_by_claim = _latest_heartbeats_by_claim(heartbeats or [])
    for claim in sorted(claims, key=lambda item: str(item.get("generated_at") or "")):
        run = claim.get("run")
        if not isinstance(run, dict) or not isinstance(run.get("run_id"), str):
            continue
        if not _claim_is_active(claim, heartbeats_by_claim=heartbeats_by_claim, now=now):
            continue
        active[str(run["run_id"])] = claim
    return active


def _latest_claims_by_run(claims: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    latest: dict[str, dict[str, object]] = {}
    for claim in sorted(claims, key=lambda item: str(item.get("generated_at") or "")):
        run = claim.get("run")
        if isinstance(run, dict) and isinstance(run.get("run_id"), str):
            latest[str(run["run_id"])] = claim
    return latest


def _latest_heartbeats_by_claim(
    heartbeats: list[dict[str, object]],
) -> dict[str, dict[str, object]]:
    latest: dict[str, dict[str, object]] = {}
    for heartbeat in sorted(heartbeats, key=lambda item: str(item.get("generated_at") or "")):
        claim_id = heartbeat.get("claim_id")
        if isinstance(claim_id, str) and claim_id:
            latest[claim_id] = heartbeat
    return latest


def _claim_is_active(
    claim: Mapping[str, object],
    *,
    heartbeats_by_claim: Mapping[str, dict[str, object]] | None = None,
    now: datetime,
) -> bool:
    claim_body = claim.get("claim")
    if not isinstance(claim_body, dict):
        return False
    if str(claim_body.get("status") or "active") != "active":
        return False
    expires_at = _claim_effective_expires_at(claim, heartbeats_by_claim=heartbeats_by_claim)
    return expires_at is not None and expires_at > now


def _claim_is_expired(
    claim: Mapping[str, object],
    *,
    heartbeats_by_claim: Mapping[str, dict[str, object]] | None = None,
    now: datetime,
) -> bool:
    claim_body = claim.get("claim")
    if not isinstance(claim_body, dict):
        return False
    expires_at = _claim_effective_expires_at(claim, heartbeats_by_claim=heartbeats_by_claim)
    return expires_at is not None and expires_at <= now


def _claim_effective_expires_at(
    claim: Mapping[str, object],
    *,
    heartbeats_by_claim: Mapping[str, dict[str, object]] | None = None,
) -> datetime | None:
    claim_id = claim.get("claim_id")
    heartbeat = (
        heartbeats_by_claim.get(str(claim_id))
        if heartbeats_by_claim and isinstance(claim_id, str)
        else None
    )
    if isinstance(heartbeat, dict):
        heartbeat_body = heartbeat.get("heartbeat")
        if isinstance(heartbeat_body, dict):
            expires_at = _parse_datetime(str(heartbeat_body.get("expires_at") or ""))
            if expires_at is not None:
                return expires_at
    claim_body = claim.get("claim")
    if not isinstance(claim_body, dict):
        return None
    return _parse_datetime(str(claim_body.get("expires_at") or ""))


def _claim_reference_time(
    claim: Mapping[str, object],
    *,
    heartbeats_by_claim: Mapping[str, dict[str, object]],
) -> datetime | None:
    claim_id = claim.get("claim_id")
    heartbeat = heartbeats_by_claim.get(str(claim_id)) if isinstance(claim_id, str) else None
    if isinstance(heartbeat, dict):
        heartbeat_body = heartbeat.get("heartbeat")
        if isinstance(heartbeat_body, dict):
            heartbeat_at = _parse_datetime(str(heartbeat_body.get("heartbeat_at") or ""))
            if heartbeat_at is not None:
                return heartbeat_at
    claim_body = claim.get("claim")
    if not isinstance(claim_body, dict):
        return None
    return _parse_datetime(str(claim_body.get("claimed_at") or claim.get("generated_at") or ""))


def _claim_is_stale(
    claim: Mapping[str, object],
    *,
    heartbeats_by_claim: Mapping[str, dict[str, object]],
    now: datetime,
    stale_after_seconds: int,
) -> bool:
    if not _claim_is_active(claim, heartbeats_by_claim=heartbeats_by_claim, now=now):
        return False
    reference = _claim_reference_time(claim, heartbeats_by_claim=heartbeats_by_claim)
    if reference is None:
        return True
    return now - reference >= timedelta(seconds=stale_after_seconds)


def _plan_lane_summaries(
    plan: Mapping[str, object],
    outcomes_by_run: Mapping[str, dict[str, object]],
    *,
    primary_metric: MetricSpec,
    plan_runs: list[dict[str, object]] | None = None,
) -> list[dict[str, object]]:
    lanes: dict[str, dict[str, object]] = {}
    for run in (plan_runs if plan_runs is not None else _plan_runs(plan)):
        lane = lanes.setdefault(
            str(run["lane_id"]),
            {
                "lane_id": run["lane_id"],
                "role": run["role"],
                "expected_runs": 0,
                "completed_runs": 0,
                "succeeded": 0,
                "failed": 0,
                "pending": 0,
                "results": [],
            },
        )
        lane["expected_runs"] = int(lane["expected_runs"]) + 1
        outcome = outcomes_by_run.get(str(run["run_id"]))
        result: dict[str, object] = {
            "run_id": run["run_id"],
            "variant_id": run["variant_id"],
            "replica": run["replica"],
            "status": "pending",
            "metric": None,
            "output": None,
        }
        if outcome is None:
            lane["pending"] = int(lane["pending"]) + 1
        else:
            status = str(outcome.get("status") or "unknown")
            metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), dict) else {}
            metric_value = metrics.get(primary_metric.name) if isinstance(metrics, dict) else None
            result["status"] = status
            result["metric"] = metric_value if isinstance(metric_value, (int, float)) else None
            result["output"] = outcome.get("output") if isinstance(outcome.get("output"), dict) else None
            lane["completed_runs"] = int(lane["completed_runs"]) + 1
            if status == "succeeded":
                lane["succeeded"] = int(lane["succeeded"]) + 1
            elif status == "failed":
                lane["failed"] = int(lane["failed"]) + 1
        lane["results"].append(result)

    summaries: list[dict[str, object]] = []
    for lane in lanes.values():
        results = lane["results"] if isinstance(lane["results"], list) else []
        best = _best_plan_result(results, primary_metric=primary_metric)
        completed = int(lane["completed_runs"])
        expected = int(lane["expected_runs"])
        summaries.append(
            {
                "lane_id": lane["lane_id"],
                "role": lane["role"],
                "expected_runs": expected,
                "completed_runs": completed,
                "pending_runs": int(lane["pending"]),
                "success_rate": round(int(lane["succeeded"]) / completed, 6) if completed else None,
                "best_run_id": best["run_id"] if best else None,
                "best_variant_id": best["variant_id"] if best else None,
                "best_metric": best["metric"] if best else None,
                "results": results,
            }
        )
    return summaries


def _best_plan_result(
    results: list[object],
    *,
    primary_metric: MetricSpec,
) -> dict[str, object] | None:
    candidates = [
        item
        for item in results
        if isinstance(item, dict) and isinstance(item.get("metric"), (int, float))
    ]
    if not candidates:
        return None
    if primary_metric.direction == "maximize":
        return max(candidates, key=lambda item: float(item["metric"]))
    return min(candidates, key=lambda item: float(item["metric"]))


def _recommended_plan_run(
    lane_summaries: list[dict[str, object]],
    *,
    primary_metric: MetricSpec,
) -> dict[str, object] | None:
    candidates = []
    for lane in lane_summaries:
        if isinstance(lane.get("best_metric"), (int, float)) and lane.get("best_run_id"):
            candidates.append(
                {
                    "run_id": lane["best_run_id"],
                    "variant_id": lane["best_variant_id"],
                    "metric": lane["best_metric"],
                }
            )
    return _best_plan_result(candidates, primary_metric=primary_metric)


def _variant_summaries(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
) -> list[dict[str, object]]:
    summaries: list[dict[str, object]] = []
    metric_name = spec.primary_metric.name
    for variant in spec.variants:
        variant_outcomes = [
            item for item in outcomes if _outcome_variant_id(item) == variant.id
        ]
        values = [
            float(item["metrics"][metric_name])
            for item in variant_outcomes
            if isinstance(item.get("metrics"), dict)
            and isinstance(item["metrics"].get(metric_name), (int, float))
            and math.isfinite(float(item["metrics"][metric_name]))
        ]
        mean = sum(values) / len(values) if values else None
        stddev = _sample_stddev(values, mean=mean) if mean is not None else None
        trials = len(variant_outcomes)
        successes = sum(1 for item in variant_outcomes if item.get("status") == "succeeded")
        failures = sum(1 for item in variant_outcomes if item.get("status") == "failed")
        usage = _usage_summary(variant_outcomes)
        summary: dict[str, object] = {
            "variant_id": variant.id,
            "provider": variant.provider,
            "model": variant.model,
            "trials": trials,
            "successes": successes,
            "failures": failures,
            "success_rate": round(successes / trials, 6) if trials else None,
            "primary_metric_count": len(values),
            "primary_metric_mean": round(mean, 6) if mean is not None else None,
            "primary_metric_stddev": round(stddev, 6) if stddev is not None else None,
            "primary_metric_stderr": (
                round(stddev / math.sqrt(len(values)), 6)
                if stddev is not None and values
                else None
            ),
        }
        if usage:
            summary["usage"] = usage
        summaries.append(summary)
    return summaries


def _usage_summary(outcomes: list[dict[str, object]]) -> dict[str, object]:
    summary: dict[str, object] = {}
    for key in ("total_tokens", "latency_ms", "cost_usd"):
        values = [
            float(usage[key])
            for usage in (
                outcome.get("usage")
                for outcome in outcomes
                if isinstance(outcome.get("usage"), dict)
            )
            if isinstance(usage.get(key), (int, float))
            and math.isfinite(float(usage[key]))
        ]
        if values:
            summary[f"{key}_count"] = len(values)
            summary[f"{key}_mean"] = round(sum(values) / len(values), 6)
            summary[f"{key}_total"] = round(sum(values), 6)
    return summary


def _balance_dimensions(dimensions: tuple[str, ...] | None) -> tuple[str, ...]:
    raw = dimensions or ("variant", "lane")
    normalized: list[str] = []
    allowed = {"variant", "lane", "case"}
    for item in raw:
        name = slugify(str(item), fallback="dimension")
        if name not in allowed:
            raise ValueError("balance dimensions must be selected from: variant, lane, case")
        if name not in normalized:
            normalized.append(name)
    if not normalized:
        raise ValueError("at least one balance dimension is required")
    return tuple(normalized)


def _balance_scope_runs(
    runs: list[dict[str, object]],
    *,
    suite_id: str | None,
    plan_id: str | None,
) -> list[dict[str, object]]:
    safe_suite = _safe_run_id(suite_id) if suite_id else None
    safe_plan = _safe_plan_id(plan_id) if plan_id else None
    scoped: list[dict[str, object]] = []
    for run in runs:
        parallel = run.get("parallel") if isinstance(run.get("parallel"), Mapping) else {}
        if safe_suite and parallel.get("suite_id") != safe_suite:
            continue
        if safe_plan and parallel.get("plan_id") != safe_plan:
            continue
        scoped.append(run)
    if (safe_suite or safe_plan) and not scoped:
        scope_name = safe_suite or safe_plan or "scope"
        raise ValueError(f"no run records matched balance scope: {scope_name}")
    return scoped


def _balance_scope(
    experiment_slug: str,
    *,
    suite_id: str | None,
    plan_id: str | None,
) -> dict[str, object]:
    scope = {
        "experiment": experiment_slug,
        "mode": "suite" if suite_id else "plan" if plan_id else "experiment",
    }
    if suite_id:
        scope["suite_id"] = _safe_run_id(suite_id)
    if plan_id:
        scope["plan_id"] = _safe_plan_id(plan_id)
    return scope


def _balance_cells(
    runs: list[dict[str, object]],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    dimensions: tuple[str, ...],
) -> list[dict[str, object]]:
    cells_by_key: dict[tuple[str, ...], dict[str, object]] = {}
    for run in runs:
        key = tuple(_balance_dimension_value(run, dimension) for dimension in dimensions)
        cell = cells_by_key.setdefault(
            key,
            {
                "cell_id": "|".join(key),
                "dimensions": {dimension: value for dimension, value in zip(dimensions, key)},
                "expected_count": 0,
                "completed_count": 0,
                "succeeded_count": 0,
                "failed_count": 0,
                "missing_count": 0,
                "run_ids": [],
                "completed_run_ids": [],
            },
        )
        cell["expected_count"] = int(cell["expected_count"]) + 1
        run_id = str(run.get("run_id") or "")
        run_ids = cell["run_ids"] if isinstance(cell.get("run_ids"), list) else []
        run_ids.append(_safe_text_label(run_id, field="run_id", max_length=180))
        cell["run_ids"] = run_ids[:12]
        outcome = outcomes_by_run.get(run_id)
        if not outcome:
            continue
        cell["completed_count"] = int(cell["completed_count"]) + 1
        completed_ids = cell["completed_run_ids"] if isinstance(cell.get("completed_run_ids"), list) else []
        completed_ids.append(_safe_text_label(run_id, field="run_id", max_length=180))
        cell["completed_run_ids"] = completed_ids[:12]
        if outcome.get("status") == "failed":
            cell["failed_count"] = int(cell["failed_count"]) + 1
        else:
            cell["succeeded_count"] = int(cell["succeeded_count"]) + 1
    for cell in cells_by_key.values():
        cell["missing_count"] = int(cell["expected_count"]) - int(cell["completed_count"])
        expected = int(cell["expected_count"])
        completed = int(cell["completed_count"])
        cell["completion_ratio"] = round(completed / expected, 6) if expected else 0.0
    return sorted(
        cells_by_key.values(),
        key=lambda item: str(item.get("cell_id") or ""),
    )


def _balance_dimension_value(run: Mapping[str, object], dimension: str) -> str:
    selected = run.get("selected_variant") if isinstance(run.get("selected_variant"), Mapping) else {}
    parallel = run.get("parallel") if isinstance(run.get("parallel"), Mapping) else {}
    if dimension == "variant":
        return slugify(str(selected.get("id") or "unknown"), fallback="unknown")
    if dimension == "lane":
        return slugify(str(parallel.get("lane_id") or "unlaned"), fallback="unlaned")
    if dimension == "case":
        return slugify(str(parallel.get("case_id") or "uncased"), fallback="uncased")
    return "unknown"


def _balance_summary(cells: list[dict[str, object]]) -> dict[str, object]:
    completed_counts = [int(cell.get("completed_count") or 0) for cell in cells]
    expected_counts = [int(cell.get("expected_count") or 0) for cell in cells]
    total_expected = sum(expected_counts)
    total_completed = sum(completed_counts)
    min_completed = min(completed_counts) if completed_counts else 0
    max_completed = max(completed_counts) if completed_counts else 0
    skew = max_completed - min_completed if completed_counts else 0
    return {
        "cell_count": len(cells),
        "expected_runs": total_expected,
        "completed_runs": total_completed,
        "missing_runs": total_expected - total_completed,
        "complete_cells": sum(1 for cell in cells if int(cell.get("missing_count") or 0) == 0),
        "empty_cells": sum(1 for count in completed_counts if count == 0),
        "min_completed_per_cell": min_completed,
        "max_completed_per_cell": max_completed,
        "sample_skew": skew,
        "sample_balance_ratio": (
            round(min_completed / max_completed, 6)
            if max_completed
            else None
        ),
    }


def _balance_findings(
    summary: Mapping[str, object],
    *,
    min_count_per_cell: int,
    max_skew: int,
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    if int(summary.get("cell_count") or 0) == 0:
        findings.append(_balance_finding("fail", "no-cells", "No scheduled run cells were found."))
    if int(summary.get("completed_runs") or 0) == 0:
        findings.append(_balance_finding("fail", "no-outcomes", "No completed outcomes were found for this balance scope."))
    if int(summary.get("min_completed_per_cell") or 0) < min_count_per_cell:
        findings.append(
            _balance_finding(
                "fail",
                "under-sampled-cells",
                f"At least one cell has fewer than {min_count_per_cell} completed outcome(s).",
            )
        )
    if int(summary.get("sample_skew") or 0) > max_skew:
        findings.append(
            _balance_finding(
                "fail",
                "sample-skew",
                f"Completed sample skew exceeds allowed max_skew={max_skew}.",
            )
        )
    if not findings:
        findings.append(_balance_finding("pass", "balance-passed", "Completed outcomes are balanced for this policy."))
    return findings


def _balance_status(
    summary: Mapping[str, object],
    *,
    min_count_per_cell: int,
    max_skew: int,
) -> str:
    if int(summary.get("cell_count") or 0) == 0:
        return "no-cells"
    if int(summary.get("completed_runs") or 0) == 0:
        return "no-outcomes"
    if int(summary.get("min_completed_per_cell") or 0) < min_count_per_cell:
        return "insufficient"
    if int(summary.get("sample_skew") or 0) > max_skew:
        return "imbalanced"
    return "balanced"


def _balance_finding(severity: str, code: str, message: str) -> dict[str, object]:
    return {
        "severity": severity,
        "code": code,
        "message": message,
    }


def _balance_recommendations(
    balance_status: str,
    summary: Mapping[str, object],
    dimensions: tuple[str, ...],
) -> list[str]:
    if balance_status == "balanced":
        return ["Use this balance report as coverage evidence before agent-decision, agent-promote, or rollout."]
    if balance_status in {"no-cells", "no-outcomes"}:
        return ["Schedule and complete matrix or suite runs before trusting cross-model comparisons."]
    if balance_status == "insufficient":
        return [
            "Dispatch or recover runs for under-sampled cells before promotion.",
            "Run agent-schedule or agent-curriculum-plan when the current matrix lacks enough completed outcomes.",
        ]
    if balance_status == "imbalanced":
        return [
            f"Add outcomes to the lower-count {', '.join(dimensions)} cell(s) until sample skew is within policy.",
            f"Current completed sample skew is {int(summary.get('sample_skew') or 0)}.",
        ]
    return ["Review balance findings before using comparison evidence."]


def _memory_failure_modes(outcomes: list[dict[str, object]]) -> list[dict[str, object]]:
    modes: dict[tuple[str, str], dict[str, object]] = {}
    for outcome in outcomes:
        if outcome.get("status") != "failed":
            continue
        code = (
            _safe_label(str(outcome["failure_code"]))
            if isinstance(outcome.get("failure_code"), str)
            else "failed"
        )
        variant_id = _outcome_variant_id(outcome) or "unknown"
        key = (code, variant_id)
        entry = modes.setdefault(
            key,
            {
                "failure_code": code,
                "variant_id": variant_id,
                "count": 0,
                "run_ids": [],
            },
        )
        entry["count"] = int(entry["count"]) + 1
        run_id = outcome.get("run_id")
        if isinstance(run_id, str):
            cast_run_ids = entry["run_ids"] if isinstance(entry["run_ids"], list) else []
            cast_run_ids.append(_safe_text_label(run_id, field="run_id", max_length=180))
            entry["run_ids"] = cast_run_ids[:8]
    return sorted(
        modes.values(),
        key=lambda item: (-int(item.get("count") or 0), str(item.get("failure_code") or ""), str(item.get("variant_id") or "")),
    )


def _memory_source_artifacts(vault: Path, root: Path, experiment_slug: str) -> dict[str, object]:
    artifacts: dict[str, object] = {}
    comparison = _latest_schema_record(root, "comparisons", AGENT_COMPARISON_SCHEMA)
    allocation = _latest_schema_record(root, "allocations", AGENT_ALLOCATION_SCHEMA)
    improvement = _latest_schema_record(root, "improvements", AGENT_IMPROVEMENT_SCHEMA)
    promotion = _latest_schema_record(root, "promotions", AGENT_PROMOTION_SCHEMA)
    if comparison:
        artifacts["comparison"] = _memory_report_ref(
            comparison,
            id_key="comparison_id",
            status_key=None,
            winner_key="winner_variant_id",
        )
    if allocation:
        artifacts["allocation"] = _memory_report_ref(
            allocation,
            id_key="allocation_id",
            status_key="strategy",
            winner_key="winner_variant_id",
        )
    if improvement:
        artifacts["improvement"] = _memory_report_ref(
            improvement,
            id_key="loop_id",
            status_key=None,
            winner_key="winner_variant_id",
        )
    if promotion:
        artifacts["promotion"] = _memory_report_ref(
            promotion,
            id_key="promotion_id",
            status_key="promotion_status",
            winner_key="candidate_variant_id",
        )
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    if budget_reports:
        budget = budget_reports[-1]
        artifacts["budget"] = _memory_report_ref(
            budget,
            id_key="budget_id",
            status_key="budget_status",
            winner_key=None,
            extra={"over_budget": bool(budget.get("over_budget"))},
        )
    return artifacts


def _memory_report_ref(
    report: Mapping[str, object],
    *,
    id_key: str,
    status_key: str | None,
    winner_key: str | None,
    extra: Mapping[str, object] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "artifact_id": _safe_text_label(str(report.get(id_key) or ""), field=id_key, max_length=180),
        "generated_at": _safe_text_label(str(report.get("generated_at") or ""), field="generated_at", max_length=80),
    }
    if status_key and report.get(status_key) is not None:
        payload["status"] = _safe_text_label(str(report.get(status_key)), field=status_key, max_length=120)
    if winner_key and report.get(winner_key) is not None:
        payload["winner_variant_id"] = slugify(str(report.get(winner_key)), fallback="variant")
    if extra:
        payload.update(dict(extra))
    return payload


def _curriculum_metric_threshold(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
    *,
    explicit_threshold: float | None,
) -> tuple[float | None, str]:
    if explicit_threshold is not None:
        return explicit_threshold, "explicit"
    values = [
        float(metrics[spec.primary_metric.name])
        for outcome in outcomes
        for metrics in (outcome.get("metrics"),)
        if isinstance(metrics, Mapping)
        and isinstance(metrics.get(spec.primary_metric.name), (int, float))
        and math.isfinite(float(metrics[spec.primary_metric.name]))
    ]
    if not values:
        return None, "unavailable"
    return round(sum(values) / len(values), 6), "observed-mean"


def _curriculum_hard_cases(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
    *,
    run_by_id: Mapping[str, Mapping[str, object]],
    threshold: float | None,
    include_failed: bool,
    include_low_metric: bool,
) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []
    metric_name = spec.primary_metric.name
    for outcome in outcomes:
        run_id = outcome.get("run_id")
        if not isinstance(run_id, str):
            continue
        run = run_by_id.get(run_id, {})
        metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), Mapping) else {}
        metric_value = metrics.get(metric_name) if isinstance(metrics, Mapping) else None
        metric_number = (
            float(metric_value)
            if isinstance(metric_value, (int, float)) and math.isfinite(float(metric_value))
            else None
        )
        status = str(outcome.get("status") or "")
        failed = status != "succeeded"
        weak = _curriculum_metric_is_weak(
            metric_number,
            threshold=threshold,
            direction=spec.primary_metric.direction,
        )
        missing_metric = metric_number is None
        reasons: list[str] = []
        if include_failed and failed:
            reasons.append("failed-outcome")
        if include_low_metric and weak:
            reasons.append("weak-primary-metric")
        if include_low_metric and missing_metric:
            reasons.append("missing-primary-metric")
        if not reasons:
            continue
        cases.append(
            _curriculum_case_record(
                outcome,
                run,
                metric_name=metric_name,
                metric_value=metric_number,
                threshold=threshold,
                reasons=reasons,
            )
        )
    cases.sort(
        key=lambda item: (
            int(item.get("priority_rank") or 99),
            str(item.get("variant_id") or ""),
            str(item.get("lane_id") or ""),
            str(item.get("run_id") or ""),
        )
    )
    for index, item in enumerate(cases, start=1):
        item["rank"] = index
    return cases


def _curriculum_metric_is_weak(
    value: float | None,
    *,
    threshold: float | None,
    direction: str,
) -> bool:
    if value is None or threshold is None:
        return False
    if direction == "maximize":
        return value < threshold
    return value > threshold


def _curriculum_case_record(
    outcome: Mapping[str, object],
    run: Mapping[str, object],
    *,
    metric_name: str,
    metric_value: float | None,
    threshold: float | None,
    reasons: list[str],
) -> dict[str, object]:
    parallel = run.get("parallel") if isinstance(run.get("parallel"), Mapping) else {}
    assignment = run.get("assignment") if isinstance(run.get("assignment"), Mapping) else {}
    output = outcome.get("output") if isinstance(outcome.get("output"), Mapping) else {}
    prompt = run.get("prompt") if isinstance(run.get("prompt"), Mapping) else {}
    priority_rank = 0 if "failed-outcome" in reasons else 1 if "missing-primary-metric" in reasons else 2
    priority = "p0" if priority_rank == 0 else "p1" if priority_rank == 1 else "p2"
    record: dict[str, object] = {
        "rank": 0,
        "priority": priority,
        "priority_rank": priority_rank,
        "reasons": reasons,
        "run_id": _safe_text_label(str(outcome.get("run_id") or ""), field="run_id", max_length=180),
        "outcome_id": _safe_text_label(str(outcome.get("outcome_id") or ""), field="outcome_id", max_length=180),
        "status": _safe_text_label(str(outcome.get("status") or ""), field="status", max_length=40),
        "variant_id": slugify(str(_outcome_variant_id(outcome) or "unknown"), fallback="unknown"),
        "metric_name": metric_name,
        "metric_value": round(metric_value, 6) if metric_value is not None else None,
        "metric_threshold": threshold,
        "subject_hash": assignment.get("subject_hash"),
        "prompt_sha256": prompt.get("sha256"),
        "output_sha256": output.get("sha256"),
    }
    for key in ("plan_id", "lane_id", "role", "suite_id", "case_id", "case_hash", "pipeline_id", "stage_id"):
        value = parallel.get(key)
        if isinstance(value, (str, int, float)) and str(value):
            record[key] = _safe_text_label(str(value), field=key, max_length=180)
    if outcome.get("failure_code") is not None:
        record["failure_code"] = _safe_label(str(outcome.get("failure_code")))
    usage = outcome.get("usage") if isinstance(outcome.get("usage"), Mapping) else {}
    if usage:
        record["usage"] = {
            key: round(float(usage[key]), 6)
            for key in ("total_tokens", "latency_ms", "cost_usd")
            if isinstance(usage.get(key), (int, float)) and math.isfinite(float(usage[key]))
        }
    return record


def _curriculum_variant_focus(
    spec: ExperimentSpec,
    hard_cases: list[dict[str, object]],
    *,
    summaries: list[dict[str, object]],
) -> list[dict[str, object]]:
    summaries_by_variant = {
        str(item.get("variant_id")): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    rows: list[dict[str, object]] = []
    for variant in spec.variants:
        cases = [item for item in hard_cases if item.get("variant_id") == variant.id]
        if not cases:
            continue
        summary = summaries_by_variant.get(variant.id, {})
        lanes = sorted(
            {
                str(item.get("lane_id"))
                for item in cases
                if isinstance(item.get("lane_id"), str) and item.get("lane_id")
            }
        )
        row = {
            "variant_id": variant.id,
            "provider": variant.provider,
            "model": variant.model,
            "hard_case_count": len(cases),
            "failed_count": sum(1 for item in cases if "failed-outcome" in item.get("reasons", [])),
            "weak_metric_count": sum(1 for item in cases if "weak-primary-metric" in item.get("reasons", [])),
            "missing_metric_count": sum(1 for item in cases if "missing-primary-metric" in item.get("reasons", [])),
            "primary_metric_mean": summary.get("primary_metric_mean"),
            "primary_metric_count": int(summary.get("primary_metric_count") or 0),
            "focus_lanes": lanes[:6],
        }
        rows.append(row)
    rows.sort(
        key=lambda item: (
            -int(item.get("failed_count") or 0),
            -int(item.get("hard_case_count") or 0),
            str(item.get("variant_id") or ""),
        )
    )
    return rows


def _curriculum_lane_focus(hard_cases: list[dict[str, object]]) -> list[dict[str, object]]:
    by_lane: dict[str, dict[str, object]] = {}
    for item in hard_cases:
        lane_id = str(item.get("lane_id") or "unlaned")
        entry = by_lane.setdefault(
            lane_id,
            {
                "lane_id": lane_id,
                "role": item.get("role"),
                "hard_case_count": 0,
                "failed_count": 0,
                "variant_ids": set(),
                "case_ids": set(),
            },
        )
        entry["hard_case_count"] = int(entry["hard_case_count"]) + 1
        if "failed-outcome" in item.get("reasons", []):
            entry["failed_count"] = int(entry["failed_count"]) + 1
        if item.get("variant_id"):
            cast_variants = entry["variant_ids"]
            if isinstance(cast_variants, set):
                cast_variants.add(str(item["variant_id"]))
        if item.get("case_id"):
            cast_cases = entry["case_ids"]
            if isinstance(cast_cases, set):
                cast_cases.add(str(item["case_id"]))
    rows: list[dict[str, object]] = []
    for entry in by_lane.values():
        variants = sorted(entry["variant_ids"]) if isinstance(entry.get("variant_ids"), set) else []
        cases = sorted(entry["case_ids"]) if isinstance(entry.get("case_ids"), set) else []
        rows.append(
            {
                "lane_id": entry["lane_id"],
                "role": entry.get("role"),
                "hard_case_count": entry["hard_case_count"],
                "failed_count": entry["failed_count"],
                "variant_ids": variants[:8],
                "case_ids": cases[:12],
            }
        )
    rows.sort(
        key=lambda item: (
            -int(item.get("failed_count") or 0),
            -int(item.get("hard_case_count") or 0),
            str(item.get("lane_id") or ""),
        )
    )
    return rows


def _curriculum_next_wave(
    weak_variants: list[dict[str, object]],
    weak_lanes: list[dict[str, object]],
    *,
    case_limit: int,
) -> dict[str, object]:
    focus_variants = [str(item["variant_id"]) for item in weak_variants[:6] if item.get("variant_id")]
    focus_lanes = [
        str(item["lane_id"])
        for item in weak_lanes[:6]
        if item.get("lane_id") and item.get("lane_id") != "unlaned"
    ]
    return {
        "mode": "focused-matrix",
        "focus_variants": focus_variants,
        "focus_lanes": focus_lanes,
        "recommended_case_count": min(case_limit, max(1, sum(int(item.get("hard_case_count") or 0) for item in weak_lanes))),
        "requires_private_prompt_source": True,
        "operator_recipe": [
            "Review hard_cases and map case hashes back to private prompts in the local vault.",
            "Create or update a private suite file with the hard prompts; do not commit it if it contains private content.",
            "Run agent-suite or agent-matrix across the focused lanes and variants, then log outcomes and rerun agent-curriculum.",
        ],
    }


def _curriculum_case_rank(
    curriculum_context: Mapping[str, object],
    *,
    case_id: str,
    case_hash: str,
) -> int | None:
    ranks = curriculum_context.get("case_ranks")
    if not isinstance(ranks, Mapping):
        return None
    for key in (case_id, case_hash):
        value = ranks.get(key)
        if isinstance(value, int):
            return value
    return None


def _curriculum_suite_data(
    suite_data: Mapping[str, object],
    *,
    hard_cases: list[object],
    max_cases: int | None,
) -> dict[str, object]:
    cases = _suite_cases(suite_data)
    limit = _optional_positive_int(max_cases, field="max_cases")
    wanted_ids: set[str] = set()
    wanted_hashes: set[str] = set()
    ranks: dict[str, int] = {}
    for index, item in enumerate(hard_cases, start=1):
        if not isinstance(item, Mapping):
            continue
        case_id = item.get("case_id")
        case_hash = item.get("case_hash")
        if isinstance(case_id, str) and case_id:
            wanted_ids.add(case_id)
            ranks[case_id] = int(item.get("rank") or index)
        if isinstance(case_hash, str) and case_hash:
            wanted_hashes.add(case_hash)
            ranks[case_hash] = int(item.get("rank") or index)
    if not wanted_ids and not wanted_hashes:
        raise ValueError("curriculum hard cases have no case ids or hashes to match against the suite file")
    matched = [
        case
        for case in cases
        if case.id in wanted_ids or case.case_hash in wanted_hashes
    ]
    matched.sort(key=lambda case: min(ranks.get(case.id, 10_000), ranks.get(case.case_hash, 10_000)))
    if limit is not None:
        matched = matched[:limit]
    if not matched:
        raise ValueError("suite file does not contain prompts matching curriculum hard case ids or hashes")
    suite_name = _suite_name(suite_data)
    return {
        "suite": f"{suite_name} Curriculum",
        "description": _optional_safe_text(
            suite_data.get("description") if isinstance(suite_data, Mapping) else None,
            field="suite description",
            max_length=240,
        )
        or "Focused hard-case curriculum rerun.",
        "cases": [
            {
                "id": case.id,
                "prompt": case.prompt,
                "tags": sorted(set(case.tags + ("curriculum", "hard-case"))),
            }
            for case in matched
        ],
    }


def _curriculum_plan_variant_ids(
    spec: ExperimentSpec,
    curriculum: Mapping[str, object],
    *,
    explicit_variant_ids: tuple[str, ...] | None,
    baseline_variant_id: str | None,
) -> tuple[str, ...]:
    if explicit_variant_ids:
        return tuple(variant.id for variant in _matrix_variant_choices(spec, explicit_variant_ids))
    next_wave = curriculum.get("next_wave") if isinstance(curriculum.get("next_wave"), Mapping) else {}
    focus = next_wave.get("focus_variants") if isinstance(next_wave.get("focus_variants"), list) else []
    selected: list[str] = []
    baseline = _safe_variant_id(
        baseline_variant_id,
        spec=spec,
        fallback=_current_champion_variant_id(spec),
    )
    selected.append(baseline)
    for item in focus:
        variant_id = slugify(str(item), fallback="variant")
        if variant_id not in selected:
            selected.append(variant_id)
    return tuple(variant.id for variant in _matrix_variant_choices(spec, tuple(selected)))


def _curriculum_plan_lanes(
    curriculum: Mapping[str, object],
    *,
    explicit_lanes: tuple[str, ...] | None,
) -> tuple[str, ...] | None:
    if explicit_lanes:
        return explicit_lanes
    next_wave = curriculum.get("next_wave") if isinstance(curriculum.get("next_wave"), Mapping) else {}
    focus = next_wave.get("focus_lanes") if isinstance(next_wave.get("focus_lanes"), list) else []
    lanes = tuple(
        slugify(str(item), fallback="lane")
        for item in focus
        if str(item).strip()
    )
    return lanes or None


def _curriculum_plan_context(
    curriculum: Mapping[str, object],
    selected_suite: Mapping[str, object],
    *,
    selected_variant_ids: tuple[str, ...],
    selected_lanes: tuple[str, ...] | None,
) -> dict[str, object]:
    hard_cases = curriculum.get("hard_cases") if isinstance(curriculum.get("hard_cases"), list) else []
    selected_cases = _suite_cases(selected_suite)
    case_ranks: dict[str, int] = {}
    for index, item in enumerate(hard_cases, start=1):
        if not isinstance(item, Mapping):
            continue
        rank = int(item.get("rank") or index)
        if isinstance(item.get("case_id"), str):
            case_ranks[str(item["case_id"])] = rank
        if isinstance(item.get("case_hash"), str):
            case_ranks[str(item["case_hash"])] = rank
    return {
        "curriculum_id": curriculum.get("curriculum_id"),
        "curriculum_status": curriculum.get("curriculum_status"),
        "source_generated_at": curriculum.get("generated_at"),
        "selected_case_count": len(selected_cases),
        "selected_case_ids": [case.id for case in selected_cases],
        "selected_case_hashes": [case.case_hash for case in selected_cases],
        "selected_variant_ids": list(selected_variant_ids),
        "selected_lane_ids": list(selected_lanes or ()),
        "source_hard_case_count": int(
            (curriculum.get("summary") if isinstance(curriculum.get("summary"), Mapping) else {}).get("hard_case_count")
            or 0
        ),
        "case_ranks": case_ranks,
    }


def _curriculum_source_artifacts(
    vault: Path,
    root: Path,
    experiment_slug: str,
) -> dict[str, object]:
    artifacts: dict[str, object] = {}
    specs = {
        "comparison": ("comparisons", AGENT_COMPARISON_SCHEMA, "comparison_id", None, "winner_variant_id"),
        "decision": ("decisions", AGENT_DECISION_SCHEMA, "decision_id", "decision_status", "candidate_variant_id"),
        "memory": ("memories", AGENT_MEMORY_SCHEMA, "memory_id", None, None),
        "leaderboard": ("leaderboards", AGENT_LEADERBOARD_SCHEMA, "leaderboard_id", "leaderboard_status", "winner_variant_id"),
        "suite_report": ("suite-reports", AGENT_SUITE_REPORT_SCHEMA, "report_id", None, "winner_variant_id"),
    }
    for name, (directory, schema, id_key, status_key, winner_key) in specs.items():
        record = _latest_schema_record(root, directory, schema)
        if record:
            artifacts[name] = _memory_report_ref(
                record,
                id_key=id_key,
                status_key=status_key,
                winner_key=winner_key,
            )
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    if budget_reports:
        artifacts["budget"] = _memory_report_ref(
            budget_reports[-1],
            id_key="budget_id",
            status_key="budget_status",
            winner_key=None,
            extra={"over_budget": bool(budget_reports[-1].get("over_budget"))},
        )
    return artifacts


def _curriculum_summary(
    hard_cases: list[dict[str, object]],
    *,
    outcomes: list[dict[str, object]],
    summaries: list[dict[str, object]],
    threshold: float | None,
    threshold_source: str,
) -> dict[str, object]:
    return {
        "outcome_count": len(outcomes),
        "variant_count": len(summaries),
        "hard_case_count": len(hard_cases),
        "failed_case_count": sum(1 for item in hard_cases if "failed-outcome" in item.get("reasons", [])),
        "weak_metric_case_count": sum(1 for item in hard_cases if "weak-primary-metric" in item.get("reasons", [])),
        "missing_metric_case_count": sum(1 for item in hard_cases if "missing-primary-metric" in item.get("reasons", [])),
        "metric_threshold": threshold,
        "metric_threshold_source": threshold_source,
        "case_ref_count": sum(1 for item in hard_cases if item.get("case_id")),
        "lane_ref_count": len({item.get("lane_id") for item in hard_cases if item.get("lane_id")}),
    }


def _curriculum_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("outcome_count") or 0) == 0:
        return "no-outcomes"
    if int(summary.get("hard_case_count") or 0) == 0:
        return "no-hard-cases"
    return "ready"


def _curriculum_recommendations(
    status: str,
    weak_variants: list[dict[str, object]],
    weak_lanes: list[dict[str, object]],
    metric: MetricSpec,
) -> list[str]:
    if status == "no-outcomes":
        return ["Log outcomes before mining a hard-case curriculum."]
    if status == "no-hard-cases":
        return [f"No hard cases were found for {metric.name}; raise the threshold or continue routine exploration."]
    recommendations = ["Use the hard-case curriculum as the next private suite or matrix wave before promoting broadly."]
    if weak_variants:
        recommendations.append(
            "Focus model repair/evaluation on variant(s): "
            + ", ".join(str(item["variant_id"]) for item in weak_variants[:4])
            + "."
        )
    if weak_lanes:
        recommendations.append(
            "Prioritize lane(s): "
            + ", ".join(str(item["lane_id"]) for item in weak_lanes[:4])
            + "."
        )
    recommendations.append("Keep raw prompts in the vault; this artifact only stores hashes and metadata.")
    return recommendations


def _memory_lessons(
    spec: ExperimentSpec,
    *,
    summaries: list[dict[str, object]],
    outcomes: list[dict[str, object]],
    failure_modes: list[dict[str, object]],
    source_artifacts: Mapping[str, object],
    min_trials: int,
) -> list[dict[str, object]]:
    lessons: list[dict[str, object]] = []
    if not outcomes:
        lessons.append(
            _memory_lesson(
                "coverage",
                "p0",
                "no-outcomes",
                {"outcome_count": 0},
                "Log metadata-only outcomes before changing model traffic or promotion policy.",
            )
        )
        return lessons
    under_sampled = [
        str(item["variant_id"])
        for item in summaries
        if int(item.get("primary_metric_count") or 0) < min_trials
    ]
    if under_sampled:
        lessons.append(
            _memory_lesson(
                "coverage",
                "p1",
                "under-sampled-variants",
                {
                    "min_trials_per_variant": min_trials,
                    "variant_ids": under_sampled,
                    "variant_count": len(under_sampled),
                },
                "Run agent-matrix or agent-suite to collect balanced evidence before exploiting a winner.",
            )
        )
    missing_usage = sum(1 for outcome in outcomes if not isinstance(outcome.get("usage"), dict) or not outcome.get("usage"))
    if missing_usage:
        lessons.append(
            _memory_lesson(
                "budget",
                "p1",
                "missing-usage-metadata",
                {"missing_usage_count": missing_usage, "outcome_count": len(outcomes)},
                "Require workers to log usage, latency, and cost metadata for every outcome.",
            )
        )
    if failure_modes:
        top = failure_modes[0]
        lessons.append(
            _memory_lesson(
                "reliability",
                "p1",
                "top-failure-mode",
                {
                    "failure_code": top.get("failure_code"),
                    "variant_id": top.get("variant_id"),
                    "count": int(top.get("count") or 0),
                },
                "Use agent-recover for affected runs and adjust adapter timeouts, prompts, or model routing before scaling.",
            )
        )
    for item in summaries:
        trials = int(item.get("trials") or 0)
        success_rate = item.get("success_rate")
        if trials and isinstance(success_rate, (int, float)) and float(success_rate) < 0.7:
            lessons.append(
                _memory_lesson(
                    "reliability",
                    "p2",
                    "low-variant-success-rate",
                    {
                        "variant_id": item.get("variant_id"),
                        "trials": trials,
                        "success_rate": round(float(success_rate), 6),
                    },
                    "Keep this variant in exploration until failures are understood or route it away from critical lanes.",
                )
            )
    lessons.extend(_memory_cost_lessons(summaries))
    winner = _winner_variant_id(spec, summaries)
    enough_data = all(int(item.get("primary_metric_count") or 0) >= min_trials for item in summaries)
    if winner and enough_data:
        lessons.append(
            _memory_lesson(
                "routing",
                "p2",
                "measured-winner",
                {"winner_variant_id": winner, "primary_metric": spec.primary_metric.as_dict()},
                "Use agent-allocate and gated agent-promote evidence before increasing champion traffic.",
            )
        )
    budget = source_artifacts.get("budget") if isinstance(source_artifacts.get("budget"), Mapping) else None
    if budget and budget.get("over_budget") is True:
        lessons.append(
            _memory_lesson(
                "budget",
                "p1",
                "latest-budget-over-limit",
                {"budget_id": budget.get("artifact_id"), "status": budget.get("status")},
                "Reduce expensive variants or tighten per-run budgets before launching another large fanout.",
            )
        )
    promotion = source_artifacts.get("promotion") if isinstance(source_artifacts.get("promotion"), Mapping) else None
    if promotion and promotion.get("status") == "ready":
        lessons.append(
            _memory_lesson(
                "promotion",
                "p2",
                "ready-promotion",
                {
                    "promotion_id": promotion.get("artifact_id"),
                    "candidate_variant_id": promotion.get("winner_variant_id"),
                },
                "Review the promotion patch and keep a rollback record before changing traffic weights.",
            )
        )
    return sorted(lessons, key=_memory_priority_key)


def _memory_cost_lessons(summaries: list[dict[str, object]]) -> list[dict[str, object]]:
    lessons: list[dict[str, object]] = []
    for key, label in (
        ("cost_usd_mean", "cost"),
        ("latency_ms_mean", "latency"),
        ("total_tokens_mean", "usage"),
    ):
        measured: list[tuple[float, dict[str, object]]] = []
        for item in summaries:
            usage = item.get("usage") if isinstance(item.get("usage"), dict) else {}
            value = usage.get(key) if isinstance(usage, dict) else None
            if isinstance(value, (int, float)) and math.isfinite(float(value)) and float(value) > 0:
                measured.append((float(value), item))
        if len(measured) < 2:
            continue
        measured.sort(key=lambda pair: pair[0])
        low_value, low_item = measured[0]
        high_value, high_item = measured[-1]
        if high_value >= low_value * 2:
            lessons.append(
                _memory_lesson(
                    "efficiency",
                    "p2",
                    f"high-{label}-variant",
                    {
                        "variant_id": high_item.get("variant_id"),
                        "mean": round(high_value, 6),
                        "lowest_variant_id": low_item.get("variant_id"),
                        "lowest_mean": round(low_value, 6),
                    },
                    "Apply a cost penalty in agent-allocate or reserve this variant for lanes where quality justifies the spend.",
                )
            )
    return lessons


def _memory_lesson(
    category: str,
    priority: str,
    code: str,
    evidence: Mapping[str, object],
    recommendation: str,
) -> dict[str, object]:
    payload = {
        "category": _safe_label(category),
        "priority": _safe_label(priority),
        "code": _safe_label(code),
        "evidence": _sanitize_memory_evidence(evidence),
        "recommendation": _safe_text_label(recommendation, field="recommendation", max_length=320),
    }
    payload["lesson_id"] = f"lesson-{_hash_json(payload)[:12]}"
    return payload


def _sanitize_memory_evidence(evidence: Mapping[str, object]) -> dict[str, object]:
    safe: dict[str, object] = {}
    for key, value in evidence.items():
        safe_key = _safe_label(str(key))
        if isinstance(value, str):
            safe[safe_key] = _safe_text_label(value, field=safe_key, max_length=220)
        elif isinstance(value, bool):
            safe[safe_key] = value
        elif isinstance(value, int):
            safe[safe_key] = value
        elif isinstance(value, float) and math.isfinite(value):
            safe[safe_key] = round(value, 6)
        elif isinstance(value, Mapping):
            safe[safe_key] = _sanitize_memory_evidence(value)
        elif isinstance(value, list):
            safe[safe_key] = [
                _safe_text_label(str(item), field=safe_key, max_length=220)
                if not isinstance(item, (int, float, bool))
                else item
                for item in value[:16]
            ]
    return safe


def _memory_priority_key(lesson: Mapping[str, object]) -> tuple[int, str]:
    order = {"p0": 0, "p1": 1, "p2": 2, "p3": 3}
    return (
        order.get(str(lesson.get("priority") or "p3"), 9),
        str(lesson.get("code") or ""),
    )


def _memory_summary(
    summaries: list[dict[str, object]],
    *,
    outcomes: list[dict[str, object]],
    failure_modes: list[dict[str, object]],
    lessons: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "variant_count": len(summaries),
        "measured_variants": sum(1 for item in summaries if int(item.get("trials") or 0) > 0),
        "outcome_count": len(outcomes),
        "succeeded_outcomes": sum(1 for item in outcomes if item.get("status") == "succeeded"),
        "failed_outcomes": sum(1 for item in outcomes if item.get("status") == "failed"),
        "failure_mode_count": len(failure_modes),
        "lesson_count": len(lessons),
        "p0_lessons": sum(1 for item in lessons if item.get("priority") == "p0"),
        "p1_lessons": sum(1 for item in lessons if item.get("priority") == "p1"),
        "p2_lessons": sum(1 for item in lessons if item.get("priority") == "p2"),
    }


def _memory_recommendations(
    lessons: list[dict[str, object]],
    summaries: list[dict[str, object]],
    *,
    min_trials: int,
) -> list[str]:
    recommendations: list[str] = []
    codes = {str(item.get("code") or "") for item in lessons}
    if "under-sampled-variants" in codes:
        recommendations.append(f"Collect at least {min_trials} primary-metric sample(s) per variant before promotion.")
    if "top-failure-mode" in codes:
        recommendations.append("Run agent-recover and keep failed variants under observation until retries land.")
    if "missing-usage-metadata" in codes:
        recommendations.append("Make cost, latency, and aggregate usage metadata required in worker result ingestion.")
    if any(str(item.get("code") or "").startswith("high-") for item in lessons):
        recommendations.append("Use agent-allocate --cost-penalty before raising traffic on expensive variants.")
    if summaries and all(int(item.get("primary_metric_count") or 0) >= min_trials for item in summaries):
        recommendations.append("Run agent-compare, agent-allocate, and gated agent-promote with this memory report as context.")
    return recommendations or ["No new metadata-only lessons were found; continue collecting balanced outcomes."]


def _route_lane_contexts(
    runs: list[dict[str, object]],
    outcomes: list[dict[str, object]],
) -> list[dict[str, object]]:
    contexts: dict[str, dict[str, object]] = {}
    runs_by_id = {
        str(run.get("run_id")): run
        for run in runs
        if isinstance(run.get("run_id"), str)
    }
    for run in runs:
        lane = _run_lane_context(run)
        contexts.setdefault(str(lane["lane_id"]), lane)
    for outcome in outcomes:
        run_id = outcome.get("run_id")
        run = runs_by_id.get(str(run_id)) if isinstance(run_id, str) else None
        lane = _run_lane_context(run) if run is not None else _default_lane_context()
        contexts.setdefault(str(lane["lane_id"]), lane)
    if not contexts:
        contexts["default"] = _default_lane_context()
    return sorted(contexts.values(), key=lambda item: str(item.get("lane_id") or ""))


def _run_lane_context(run: Mapping[str, object] | None) -> dict[str, object]:
    if run is None:
        return _default_lane_context()
    parallel = run.get("parallel") if isinstance(run.get("parallel"), Mapping) else {}
    lane_id = slugify(str(parallel.get("lane_id") or "default"), fallback="default")
    role = _safe_text_label(str(parallel.get("role") or lane_id), field="lane role", max_length=120)
    payload: dict[str, object] = {"lane_id": lane_id, "role": role}
    objective = parallel.get("objective") if isinstance(parallel, Mapping) else None
    if isinstance(objective, str) and objective.strip():
        payload["objective"] = _safe_text_label(objective, field="lane objective", max_length=240)
    return payload


def _default_lane_context() -> dict[str, object]:
    return {"lane_id": "default", "role": "default"}


def _route_lane_policy(
    spec: ExperimentSpec,
    lane: Mapping[str, object],
    *,
    outcomes: list[dict[str, object]],
    runs_by_id: Mapping[str, dict[str, object]],
    strategy: str,
    exploration_floor: float,
    max_share: float,
    min_trials: int,
    cost_penalty: float,
) -> dict[str, object]:
    lane_id = slugify(str(lane.get("lane_id") or "default"), fallback="default")
    lane_outcomes = [
        outcome
        for outcome in outcomes
        if _outcome_lane_id(outcome, runs_by_id=runs_by_id) == lane_id
    ]
    summaries = _variant_summaries(spec, lane_outcomes)
    allocations = _allocation_entries(
        spec,
        summaries,
        strategy=strategy,
        exploration_floor=exploration_floor,
        max_share=max_share,
        min_trials=min_trials,
        cost_penalty=cost_penalty,
    )
    winner = _allocation_winner(allocations)
    return {
        "lane_id": lane_id,
        "role": _safe_text_label(str(lane.get("role") or lane_id), field="lane role", max_length=120),
        "objective": _safe_text_label(str(lane.get("objective")), field="lane objective", max_length=240)
        if isinstance(lane.get("objective"), str) and str(lane.get("objective")).strip()
        else None,
        "outcome_count": len(lane_outcomes),
        "measured_variants": sum(1 for item in summaries if int(item.get("primary_metric_count") or 0) > 0),
        "winner_variant_id": winner,
        "under_sampled_variants": sum(1 for item in allocations if item.get("under_sampled") is True),
        "allocations": allocations,
    }


def _outcome_lane_id(
    outcome: Mapping[str, object],
    *,
    runs_by_id: Mapping[str, dict[str, object]],
) -> str:
    run_id = outcome.get("run_id")
    run = runs_by_id.get(str(run_id)) if isinstance(run_id, str) else None
    lane = _run_lane_context(run)
    return str(lane["lane_id"])


def _route_summary(lane_policies: list[dict[str, object]], *, outcome_count: int) -> dict[str, object]:
    return {
        "lane_count": len(lane_policies),
        "measured_lanes": sum(1 for lane in lane_policies if int(lane.get("outcome_count") or 0) > 0),
        "outcome_count": outcome_count,
        "recommended_routes": sum(1 for lane in lane_policies if lane.get("winner_variant_id")),
        "under_sampled_lanes": sum(1 for lane in lane_policies if int(lane.get("under_sampled_variants") or 0) > 0),
        "under_sampled_lane_variants": sum(int(lane.get("under_sampled_variants") or 0) for lane in lane_policies),
    }


def _route_next_config(
    spec: ExperimentSpec,
    lane_policies: list[dict[str, object]],
    *,
    generated_at: str,
) -> dict[str, object]:
    config = spec.as_dict()
    config["traffic_salt"] = f"{spec.traffic_salt}:route:{_compact_timestamp(generated_at)}"
    config["lane_routing_policy"] = {
        "generated_at": generated_at,
        "policy": "lane-aware-route",
        "lanes": [
            {
                "lane_id": lane["lane_id"],
                "winner_variant_id": lane.get("winner_variant_id"),
                "variant_shares": [
                    {
                        "variant_id": item.get("variant_id"),
                        "recommended_share": item.get("recommended_share"),
                        "recommended_weight": item.get("recommended_weight"),
                        "reason": item.get("reason"),
                    }
                    for item in lane.get("allocations", [])
                    if isinstance(item, Mapping)
                ],
            }
            for lane in lane_policies
        ],
    }
    return config


def _route_recommendations(
    lane_policies: list[dict[str, object]],
    *,
    min_trials: int,
) -> list[str]:
    recommendations: list[str] = []
    if not lane_policies:
        return ["Create parallel lane runs before writing a lane routing policy."]
    if any(int(lane.get("outcome_count") or 0) == 0 for lane in lane_policies):
        recommendations.append("Collect at least one metadata-only outcome for every lane before relying on lane routing.")
    if any(int(lane.get("under_sampled_variants") or 0) > 0 for lane in lane_policies):
        recommendations.append(f"Use agent-matrix until every lane and variant has at least {min_trials} primary-metric sample(s).")
    if any(lane.get("winner_variant_id") for lane in lane_policies):
        recommendations.append("Use this route policy as an overlay for worker assignment while preserving exploration shares.")
    return recommendations or ["Lane routing has enough metadata for the current policy."]


def _usage_values(outcomes: list[dict[str, object]], key: str) -> list[float]:
    values: list[float] = []
    for outcome in outcomes:
        usage = outcome.get("usage") if isinstance(outcome.get("usage"), dict) else {}
        value = usage.get(key) if isinstance(usage, dict) else None
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values.append(float(value))
    return values


def _drift_windows(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
    *,
    runs_by_id: Mapping[str, Mapping[str, object]],
    metric_name: str,
    baseline_window: int,
    recent_window: int,
    min_samples: int,
    max_metric_drop: float,
    max_cost_increase_ratio: float | None,
    max_latency_increase_ratio: float | None,
) -> list[dict[str, object]]:
    groups: dict[tuple[str, str], list[dict[str, object]]] = {}
    for outcome in outcomes:
        variant_id = _outcome_variant_id(outcome)
        if not variant_id:
            continue
        groups.setdefault(("variant", variant_id), []).append(outcome)
        lane_id = _drift_outcome_lane(outcome, runs_by_id=runs_by_id)
        if lane_id:
            groups.setdefault(("lane-variant", f"{lane_id}/{variant_id}"), []).append(outcome)
    windows: list[dict[str, object]] = []
    for (scope, name), scoped in sorted(groups.items()):
        record = _drift_window_record(
            scope,
            name,
            scoped,
            metric_name=metric_name,
            direction=spec.primary_metric.direction,
            baseline_window=baseline_window,
            recent_window=recent_window,
            min_samples=min_samples,
            max_metric_drop=max_metric_drop,
            max_cost_increase_ratio=max_cost_increase_ratio,
            max_latency_increase_ratio=max_latency_increase_ratio,
        )
        if record is not None:
            windows.append(record)
    return windows


def _drift_window_record(
    scope: str,
    name: str,
    outcomes: list[dict[str, object]],
    *,
    metric_name: str,
    direction: str,
    baseline_window: int,
    recent_window: int,
    min_samples: int,
    max_metric_drop: float,
    max_cost_increase_ratio: float | None,
    max_latency_increase_ratio: float | None,
) -> dict[str, object] | None:
    ordered = sorted(outcomes, key=_drift_outcome_sort_key)
    if len(ordered) < min_samples * 2:
        return None
    recent = ordered[-recent_window:]
    baseline_pool = ordered[: -recent_window] if len(ordered) > recent_window else []
    baseline = baseline_pool[-baseline_window:]
    if len(recent) < min_samples or len(baseline) < min_samples:
        return None
    baseline_metrics = _drift_metric_values(baseline, metric_name)
    recent_metrics = _drift_metric_values(recent, metric_name)
    baseline_usage = _usage_summary(baseline)
    recent_usage = _usage_summary(recent)
    metric_baseline = _rounded_mean(baseline_metrics)
    metric_recent = _rounded_mean(recent_metrics)
    metric_regression = _drift_metric_regression(
        metric_baseline,
        metric_recent,
        direction=direction,
    )
    cost_ratio = _drift_increase_ratio(
        _summary_number(baseline_usage, "cost_usd_mean"),
        _summary_number(recent_usage, "cost_usd_mean"),
    )
    latency_ratio = _drift_increase_ratio(
        _summary_number(baseline_usage, "latency_ms_mean"),
        _summary_number(recent_usage, "latency_ms_mean"),
    )
    status = _drift_window_status(
        metric_regression=metric_regression,
        max_metric_drop=max_metric_drop,
        cost_increase_ratio=cost_ratio,
        max_cost_increase_ratio=max_cost_increase_ratio,
        latency_increase_ratio=latency_ratio,
        max_latency_increase_ratio=max_latency_increase_ratio,
    )
    return {
        "scope": scope,
        "name": name,
        "status": status,
        "baseline_count": len(baseline),
        "recent_count": len(recent),
        "metric": {
            "name": metric_name,
            "direction": direction,
            "baseline_mean": metric_baseline,
            "recent_mean": metric_recent,
            "regression": metric_regression,
            "max_allowed_regression": max_metric_drop,
        },
        "usage": {
            "baseline": baseline_usage,
            "recent": recent_usage,
            "cost_increase_ratio": cost_ratio,
            "max_cost_increase_ratio": max_cost_increase_ratio,
            "latency_increase_ratio": latency_ratio,
            "max_latency_increase_ratio": max_latency_increase_ratio,
        },
    }


def _drift_metric_values(outcomes: list[dict[str, object]], metric_name: str) -> list[float]:
    values: list[float] = []
    for outcome in outcomes:
        metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), dict) else {}
        value = metrics.get(metric_name) if isinstance(metrics, dict) else None
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values.append(float(value))
    return values


def _drift_outcome_lane(
    outcome: Mapping[str, object],
    *,
    runs_by_id: Mapping[str, Mapping[str, object]],
) -> str | None:
    run_id = outcome.get("run_id")
    run = runs_by_id.get(str(run_id)) if isinstance(run_id, str) else None
    parallel = run.get("parallel") if isinstance(run, Mapping) and isinstance(run.get("parallel"), dict) else None
    if not isinstance(parallel, dict):
        return None
    lane_id = parallel.get("lane_id")
    return slugify(str(lane_id), fallback="lane") if lane_id else None


def _drift_outcome_sort_key(outcome: Mapping[str, object]) -> tuple[str, str]:
    timestamp = outcome.get("logged_at") or outcome.get("generated_at") or ""
    outcome_id = outcome.get("outcome_id") or outcome.get("run_id") or ""
    return str(timestamp), str(outcome_id)


def _drift_metric_regression(
    baseline_mean: float | None,
    recent_mean: float | None,
    *,
    direction: str,
) -> float | None:
    if baseline_mean is None or recent_mean is None:
        return None
    if direction == "minimize":
        return round(recent_mean - baseline_mean, 6)
    return round(baseline_mean - recent_mean, 6)


def _drift_increase_ratio(baseline_mean: float | None, recent_mean: float | None) -> float | None:
    if baseline_mean is None or recent_mean is None or baseline_mean <= 0:
        return None
    return round((recent_mean - baseline_mean) / baseline_mean, 6)


def _drift_window_status(
    *,
    metric_regression: float | None,
    max_metric_drop: float,
    cost_increase_ratio: float | None,
    max_cost_increase_ratio: float | None,
    latency_increase_ratio: float | None,
    max_latency_increase_ratio: float | None,
) -> str:
    if metric_regression is not None and metric_regression > max_metric_drop:
        return "metric-regressed"
    if (
        max_cost_increase_ratio is not None
        and cost_increase_ratio is not None
        and cost_increase_ratio > max_cost_increase_ratio
    ):
        return "cost-regressed"
    if (
        max_latency_increase_ratio is not None
        and latency_increase_ratio is not None
        and latency_increase_ratio > max_latency_increase_ratio
    ):
        return "latency-regressed"
    return "stable"


def _drift_findings(windows: list[dict[str, object]]) -> list[dict[str, object]]:
    if not windows:
        return [
            _drift_finding(
                "warn",
                "drift-insufficient-data",
                "all",
                "No variant or lane/variant window has enough baseline and recent samples.",
            )
        ]
    findings: list[dict[str, object]] = []
    for window in windows:
        status = str(window.get("status") or "stable")
        if status == "stable":
            continue
        metric = window.get("metric") if isinstance(window.get("metric"), dict) else {}
        usage = window.get("usage") if isinstance(window.get("usage"), dict) else {}
        scope = f"{window.get('scope')}:{window.get('name')}"
        if status == "metric-regressed":
            findings.append(
                _drift_finding(
                    "fail",
                    "metric-regression",
                    scope,
                    f"Recent {metric.get('name')} regressed by {_table_number(metric.get('regression'))}.",
                )
            )
        elif status == "cost-regressed":
            findings.append(
                _drift_finding(
                    "fail",
                    "cost-regression",
                    scope,
                    f"Recent mean cost increased by {_table_number(usage.get('cost_increase_ratio'))}.",
                )
            )
        elif status == "latency-regressed":
            findings.append(
                _drift_finding(
                    "fail",
                    "latency-regression",
                    scope,
                    f"Recent mean latency increased by {_table_number(usage.get('latency_increase_ratio'))}.",
                )
            )
    return findings


def _drift_finding(
    severity: str,
    code: str,
    scope: str,
    message: str,
) -> dict[str, object]:
    return {
        "severity": severity,
        "code": code,
        "scope": _safe_text_label(scope, field="drift scope", max_length=180),
        "message": message,
    }


def _drift_recommendations(findings: list[dict[str, object]], drift_status: str) -> list[str]:
    if drift_status == "stable":
        return ["Keep monitoring drift before promotion and rollout gates."]
    codes = {str(item.get("code") or "") for item in findings}
    recommendations: list[str] = []
    if "drift-insufficient-data" in codes:
        recommendations.append("Collect more recent and baseline outcomes before trusting drift evidence.")
    if "metric-regression" in codes:
        recommendations.append("Run agent-curriculum and a focused suite on regressed variants or lanes before promotion.")
    if "cost-regression" in codes or "latency-regression" in codes:
        recommendations.append("Run agent-budget and agent-route before increasing traffic for regressed variants or lanes.")
    if drift_status == "stable-with-warnings":
        recommendations.append("Review warning findings before rollout, but no configured drift limit failed.")
    return recommendations or ["Resolve drift findings before promotion or rollout."]


def _rounded_sum(values: list[float]) -> float:
    return round(sum(values), 6) if values else 0.0


def _rounded_mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 6) if values else None


def _rounded_max(values: list[float]) -> float | None:
    return round(max(values), 6) if values else None


def _efficiency_frontier(
    summaries: list[dict[str, object]],
    *,
    metric: MetricSpec,
    metric_key: str,
) -> list[dict[str, object]]:
    entries = [
        _efficiency_entry(summary, metric=metric, metric_key=metric_key)
        for summary in summaries
        if isinstance(summary.get(metric_key), (int, float))
    ]
    for entry in entries:
        dominated_by = [
            other["variant_id"]
            for other in entries
            if other["variant_id"] != entry["variant_id"]
            and _efficiency_dominates(other, entry)
        ]
        entry["dominated_by"] = dominated_by
        entry["pareto_frontier"] = bool(entry.get("usage_dimensions")) and not dominated_by
    frontier = [entry for entry in entries if entry.get("pareto_frontier") is True]
    frontier.sort(
        key=lambda item: (
            -float(item.get("directional_metric") or 0.0),
            float(item.get("cost_usd_mean") or math.inf),
            float(item.get("latency_ms_mean") or math.inf),
            float(item.get("total_tokens_mean") or math.inf),
            str(item.get("variant_id") or ""),
        )
    )
    return frontier


def _efficiency_entry(
    summary: Mapping[str, object],
    *,
    metric: MetricSpec,
    metric_key: str,
) -> dict[str, object]:
    raw_metric = _summary_number(summary, metric_key)
    directional_metric = (
        raw_metric if raw_metric is not None and metric.direction == "maximize"
        else (-raw_metric if raw_metric is not None else None)
    )
    usage = summary.get("usage") if isinstance(summary.get("usage"), dict) else {}
    entry: dict[str, object] = {
        "variant_id": str(summary.get("variant_id") or ""),
        "metric": round(raw_metric, 6) if raw_metric is not None else None,
        "directional_metric": round(directional_metric, 6) if directional_metric is not None else None,
        "usage_dimensions": [],
    }
    for key in ("cost_usd", "latency_ms", "total_tokens"):
        mean_key = f"{key}_mean"
        value = usage.get(mean_key) if isinstance(usage, dict) else None
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            entry[mean_key] = round(float(value), 6)
            dimensions = entry["usage_dimensions"]
            if isinstance(dimensions, list):
                dimensions.append(key)
    cost = entry.get("cost_usd_mean")
    if (
        raw_metric is not None
        and metric.direction == "maximize"
        and isinstance(cost, (int, float))
        and float(cost) > 0
    ):
        entry["metric_per_usd"] = round(raw_metric / float(cost), 6)
    tokens = entry.get("total_tokens_mean")
    if (
        raw_metric is not None
        and metric.direction == "maximize"
        and isinstance(tokens, (int, float))
        and float(tokens) > 0
    ):
        entry["metric_per_1k_tokens"] = round(raw_metric / (float(tokens) / 1000.0), 6)
    return entry


def _efficiency_dominates(candidate: Mapping[str, object], incumbent: Mapping[str, object]) -> bool:
    candidate_metric = _summary_number(candidate, "directional_metric")
    incumbent_metric = _summary_number(incumbent, "directional_metric")
    if candidate_metric is None or incumbent_metric is None or candidate_metric < incumbent_metric:
        return False
    strictly_better = candidate_metric > incumbent_metric
    shared_usage = 0
    for key in ("cost_usd_mean", "latency_ms_mean", "total_tokens_mean"):
        candidate_value = _summary_number(candidate, key)
        incumbent_value = _summary_number(incumbent, key)
        if candidate_value is None or incumbent_value is None:
            continue
        shared_usage += 1
        if candidate_value > incumbent_value:
            return False
        if candidate_value < incumbent_value:
            strictly_better = True
    return shared_usage > 0 and strictly_better


def _efficiency_recommendations(
    frontier: list[dict[str, object]],
    *,
    metric: MetricSpec,
) -> list[str]:
    if not frontier:
        return [
            "Log usage metadata for all variants to produce a cost, latency, and token Pareto frontier."
        ]
    return [
        "Review Pareto-efficient variant(s) before promotion: "
        f"{', '.join(str(item['variant_id']) for item in frontier)} "
        f"on {metric.name} plus usage metadata."
    ]


def _suite_case_summaries(
    suite: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
    variants: tuple[ModelVariant, ...],
) -> list[dict[str, object]]:
    plan_refs = suite.get("plans")
    if not isinstance(plan_refs, list):
        raise ValueError("agent suite record is missing plans")
    summaries: list[dict[str, object]] = []
    for plan_ref in plan_refs:
        if not isinstance(plan_ref, dict):
            continue
        run_refs = plan_ref.get("runs")
        if not isinstance(run_refs, list):
            run_refs = []
        variant_results = _suite_case_variant_results(
            run_refs,
            outcomes_by_run=outcomes_by_run,
            metric=metric,
            variants=variants,
        )
        expected = sum(int(item["expected_runs"]) for item in variant_results)
        completed = sum(int(item["completed_runs"]) for item in variant_results)
        metric_candidates = [
            item for item in variant_results if isinstance(item.get("metric_mean"), (int, float))
        ]
        best = _suite_best_variant(metric_candidates, metric=metric)
        baseline_values = {
            str(item["variant_id"]): item.get("metric_mean")
            for item in variant_results
            if isinstance(item.get("metric_mean"), (int, float))
        }
        summaries.append(
            {
                "case_id": _safe_case_id(plan_ref.get("case_id"), index=len(summaries) + 1),
                "case_hash": _optional_safe_text(plan_ref.get("case_hash"), field="case_hash", max_length=80),
                "plan_id": _optional_timeline_label(plan_ref.get("plan_id")),
                "expected_runs": expected,
                "completed_runs": completed,
                "completed_ratio": round(completed / expected, 6) if expected else 0.0,
                "status": "complete" if expected and completed == expected else ("partial" if completed else "no-outcomes"),
                "best_variant_id": best.get("variant_id") if best else None,
                "best_metric": best.get("metric_mean") if best else None,
                "measured_variant_count": len(baseline_values),
                "missing_variants": [
                    variant.id for variant in variants if variant.id not in baseline_values
                ],
                "variant_results": variant_results,
            }
        )
    return summaries


def _suite_case_variant_results(
    run_refs: list[object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
    variants: tuple[ModelVariant, ...],
) -> list[dict[str, object]]:
    by_variant: dict[str, dict[str, object]] = {
        variant.id: {
            "variant_id": variant.id,
            "provider": variant.provider,
            "model": variant.model,
            "expected_runs": 0,
            "completed_runs": 0,
            "succeeded_runs": 0,
            "failed_runs": 0,
            "metric_values": [],
            "outcomes": [],
            "best_run_id": None,
            "best_metric": None,
        }
        for variant in variants
    }
    for raw_ref in run_refs:
        if not isinstance(raw_ref, dict):
            continue
        variant_id = slugify(str(raw_ref.get("variant_id") or "variant"), fallback="variant")
        cell = by_variant.setdefault(
            variant_id,
            {
                "variant_id": variant_id,
                "provider": "",
                "model": "",
                "expected_runs": 0,
                "completed_runs": 0,
                "succeeded_runs": 0,
                "failed_runs": 0,
                "metric_values": [],
                "outcomes": [],
                "best_run_id": None,
                "best_metric": None,
            },
        )
        cell["expected_runs"] = int(cell["expected_runs"]) + 1
        run_id = str(raw_ref.get("run_id") or "")
        outcome = outcomes_by_run.get(run_id)
        if not outcome:
            continue
        cell["completed_runs"] = int(cell["completed_runs"]) + 1
        if outcome.get("status") == "succeeded":
            cell["succeeded_runs"] = int(cell["succeeded_runs"]) + 1
        if outcome.get("status") == "failed":
            cell["failed_runs"] = int(cell["failed_runs"]) + 1
        outcomes = cell["outcomes"]
        if isinstance(outcomes, list):
            outcomes.append(outcome)
        metrics = outcome.get("metrics")
        value = metrics.get(metric.name) if isinstance(metrics, dict) else None
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            metric_values = cell["metric_values"]
            if isinstance(metric_values, list):
                metric_values.append(float(value))
            best_metric = cell.get("best_metric")
            better = (
                best_metric is None
                or (metric.direction == "maximize" and float(value) > float(best_metric))
                or (metric.direction == "minimize" and float(value) < float(best_metric))
            )
            if better:
                cell["best_metric"] = round(float(value), 6)
                cell["best_run_id"] = run_id
    results: list[dict[str, object]] = []
    for variant_id in by_variant:
        cell = by_variant[variant_id]
        values = [float(value) for value in cell["metric_values"] if isinstance(value, (int, float))]
        mean = sum(values) / len(values) if values else None
        outcomes = [item for item in cell["outcomes"] if isinstance(item, dict)]
        result = {
            "variant_id": cell["variant_id"],
            "provider": cell["provider"],
            "model": cell["model"],
            "expected_runs": int(cell["expected_runs"]),
            "completed_runs": int(cell["completed_runs"]),
            "succeeded_runs": int(cell["succeeded_runs"]),
            "failed_runs": int(cell["failed_runs"]),
            "success_rate": (
                round(int(cell["succeeded_runs"]) / int(cell["completed_runs"]), 6)
                if int(cell["completed_runs"])
                else None
            ),
            "metric_count": len(values),
            "metric_mean": round(mean, 6) if mean is not None else None,
            "best_run_id": cell["best_run_id"],
            "best_metric": cell["best_metric"],
        }
        usage = _usage_summary(outcomes)
        if usage:
            result["usage"] = usage
        results.append(result)
    return results


def _suite_best_variant(
    candidates: list[dict[str, object]],
    *,
    metric: MetricSpec,
) -> dict[str, object] | None:
    if not candidates:
        return None
    if metric.direction == "maximize":
        return max(candidates, key=lambda item: float(item["metric_mean"]))
    return min(candidates, key=lambda item: float(item["metric_mean"]))


def _suite_report_variant_summaries(
    spec: ExperimentSpec,
    suite: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    case_summaries: list[dict[str, object]],
) -> list[dict[str, object]]:
    outcomes_by_variant = _suite_outcomes_by_variant(suite, outcomes_by_run=outcomes_by_run)
    summaries: list[dict[str, object]] = []
    for variant in spec.variants:
        case_values = [
            float(result["metric_mean"])
            for case in case_summaries
            for result in case.get("variant_results", [])
            if isinstance(result, dict)
            and result.get("variant_id") == variant.id
            and isinstance(result.get("metric_mean"), (int, float))
        ]
        mean = sum(case_values) / len(case_values) if case_values else None
        stddev = _sample_stddev(case_values, mean=mean) if mean is not None else None
        outcomes = outcomes_by_variant.get(variant.id, [])
        usage = _usage_summary(outcomes)
        summary: dict[str, object] = {
            "variant_id": variant.id,
            "provider": variant.provider,
            "model": variant.model,
            "measured_cases": len(case_values),
            "case_metric_mean": round(mean, 6) if mean is not None else None,
            "case_metric_stddev": round(stddev, 6) if stddev is not None else None,
            "case_metric_stderr": (
                round(stddev / math.sqrt(len(case_values)), 6)
                if stddev is not None and case_values
                else None
            ),
            "case_wins": sum(1 for case in case_summaries if case.get("best_variant_id") == variant.id),
            "outcome_count": len(outcomes),
            "successes": sum(1 for item in outcomes if item.get("status") == "succeeded"),
            "failures": sum(1 for item in outcomes if item.get("status") == "failed"),
        }
        if usage:
            summary["usage"] = usage
        summaries.append(summary)
    return summaries


def _suite_outcomes_by_variant(
    suite: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
) -> dict[str, list[dict[str, object]]]:
    outcomes: dict[str, list[dict[str, object]]] = {}
    for run_ref in _suite_run_refs(suite):
        variant_id = slugify(str(run_ref.get("variant_id") or "variant"), fallback="variant")
        run_id = str(run_ref.get("run_id") or "")
        outcome = outcomes_by_run.get(run_id)
        if outcome:
            outcomes.setdefault(variant_id, []).append(outcome)
    return outcomes


def _suite_run_refs(suite: Mapping[str, object]) -> list[dict[str, object]]:
    refs: list[dict[str, object]] = []
    plans = suite.get("plans")
    if not isinstance(plans, list):
        return refs
    for plan_ref in plans:
        if not isinstance(plan_ref, dict):
            continue
        runs = plan_ref.get("runs")
        if isinstance(runs, list):
            refs.extend(item for item in runs if isinstance(item, dict))
    return refs


def _suite_pairwise_comparisons(
    spec: ExperimentSpec,
    case_summaries: list[dict[str, object]],
    *,
    baseline_variant_id: str,
) -> list[dict[str, object]]:
    comparisons: list[dict[str, object]] = []
    for variant in spec.variants:
        if variant.id == baseline_variant_id:
            continue
        deltas: list[float] = []
        case_deltas: list[dict[str, object]] = []
        for case in case_summaries:
            baseline = _suite_case_metric(case, baseline_variant_id)
            candidate = _suite_case_metric(case, variant.id)
            if baseline is None or candidate is None:
                continue
            raw_delta = candidate - baseline
            directional_delta = raw_delta if spec.primary_metric.direction == "maximize" else -raw_delta
            deltas.append(directional_delta)
            case_deltas.append(
                {
                    "case_id": case.get("case_id"),
                    "baseline_metric": round(baseline, 6),
                    "candidate_metric": round(candidate, 6),
                    "directional_delta": round(directional_delta, 6),
                }
            )
        mean = sum(deltas) / len(deltas) if deltas else None
        stddev = _sample_stddev(deltas, mean=mean) if mean is not None else None
        stderr = stddev / math.sqrt(len(deltas)) if stddev is not None and deltas else None
        ci = _confidence_interval(mean, stderr)
        comparisons.append(
            {
                "baseline_variant_id": baseline_variant_id,
                "candidate_variant_id": variant.id,
                "paired_cases": len(deltas),
                "mean_directional_delta": round(mean, 6) if mean is not None else None,
                "delta_stddev": round(stddev, 6) if stddev is not None else None,
                "delta_stderr": round(stderr, 6) if stderr is not None else None,
                "delta_ci95": ci,
                "wins": sum(1 for value in deltas if value > 0),
                "losses": sum(1 for value in deltas if value < 0),
                "ties": sum(1 for value in deltas if value == 0),
                "confidence": _comparison_confidence_label(
                    (mean / stderr) if mean is not None and stderr and stderr > 0 else None
                ),
                "status": _suite_pairwise_status(mean, ci, len(deltas)),
                "case_deltas": case_deltas,
            }
        )
    return comparisons


def _suite_case_metric(case: Mapping[str, object], variant_id: str) -> float | None:
    results = case.get("variant_results")
    if not isinstance(results, list):
        return None
    for result in results:
        if not isinstance(result, dict) or result.get("variant_id") != variant_id:
            continue
        value = result.get("metric_mean")
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            return float(value)
    return None


def _suite_pairwise_status(
    mean_delta: float | None,
    delta_ci: Mapping[str, object] | None,
    paired_cases: int,
) -> str:
    if paired_cases == 0 or mean_delta is None:
        return "insufficient-data"
    if isinstance(delta_ci, Mapping):
        low = delta_ci.get("low")
        high = delta_ci.get("high")
        if isinstance(low, (int, float)) and low > 0:
            return "beats-baseline"
        if isinstance(high, (int, float)) and high < 0:
            return "trails-baseline"
    if mean_delta > 0:
        return "candidate-ahead"
    if mean_delta < 0:
        return "candidate-behind"
    return "tied"


def _suite_report_winner(
    spec: ExperimentSpec,
    variant_summaries: list[dict[str, object]],
) -> str | None:
    candidates = [
        item for item in variant_summaries if isinstance(item.get("case_metric_mean"), (int, float))
    ]
    if not candidates:
        return None
    if spec.primary_metric.direction == "maximize":
        winner = max(candidates, key=lambda item: (float(item["case_metric_mean"]), int(item.get("case_wins") or 0)))
    else:
        winner = min(candidates, key=lambda item: (float(item["case_metric_mean"]), -int(item.get("case_wins") or 0)))
    return str(winner["variant_id"])


def _suite_report_summary(
    case_summaries: list[dict[str, object]],
    pairwise: list[dict[str, object]],
    *,
    min_completed_ratio: float,
) -> dict[str, object]:
    case_count = len(case_summaries)
    expected = sum(int(item.get("expected_runs") or 0) for item in case_summaries)
    completed = sum(int(item.get("completed_runs") or 0) for item in case_summaries)
    complete_cases = sum(
        1 for item in case_summaries if float(item.get("completed_ratio") or 0.0) >= min_completed_ratio
    )
    return {
        "case_count": case_count,
        "complete_cases": complete_cases,
        "expected_runs": expected,
        "completed_runs": completed,
        "completed_ratio": round(completed / expected, 6) if expected else 0.0,
        "paired_comparisons": sum(int(item.get("paired_cases") or 0) for item in pairwise),
        "beats_baseline": sum(1 for item in pairwise if item.get("status") == "beats-baseline"),
        "trails_baseline": sum(1 for item in pairwise if item.get("status") == "trails-baseline"),
        "inconclusive": sum(1 for item in pairwise if item.get("status") in {"candidate-ahead", "candidate-behind", "tied"}),
        "insufficient_data": sum(1 for item in pairwise if item.get("status") == "insufficient-data"),
    }


def _suite_report_recommendations(
    summary: Mapping[str, object],
    pairwise: list[dict[str, object]],
    *,
    baseline_variant_id: str,
    winner_variant_id: str | None,
    metric: MetricSpec,
) -> list[str]:
    recommendations: list[str] = []
    if int(summary.get("complete_cases") or 0) < int(summary.get("case_count") or 0):
        recommendations.append("Finish missing suite case outcomes before using this report for promotion.")
    strong = [
        str(item["candidate_variant_id"])
        for item in pairwise
        if item.get("status") == "beats-baseline"
    ]
    if strong:
        recommendations.append(
            f"Review promotion evidence for suite variant(s) beating baseline {baseline_variant_id}: {', '.join(strong)}."
        )
    if winner_variant_id:
        recommendations.append(
            f"Current suite winner is {winner_variant_id} on paired case {metric.name} ({metric.direction})."
        )
    else:
        recommendations.append("Collect paired suite outcomes before declaring a suite winner.")
    return recommendations


def _metric_values_by_variant(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
) -> dict[str, list[float]]:
    metric_name = spec.primary_metric.name
    values_by_variant = {variant.id: [] for variant in spec.variants}
    for outcome in outcomes:
        variant_id = _outcome_variant_id(outcome)
        if variant_id not in values_by_variant:
            continue
        metrics = outcome.get("metrics")
        if not isinstance(metrics, dict):
            continue
        value = metrics.get(metric_name)
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values_by_variant[variant_id].append(float(value))
    return values_by_variant


def _comparison_variant_summaries(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
    values_by_variant: Mapping[str, list[float]],
) -> list[dict[str, object]]:
    summaries = _variant_summaries(spec, outcomes)
    for summary in summaries:
        values = values_by_variant.get(str(summary["variant_id"]), [])
        mean = _summary_number(summary, "primary_metric_mean")
        stderr = _summary_number(summary, "primary_metric_stderr")
        summary["primary_metric_min"] = round(min(values), 6) if values else None
        summary["primary_metric_max"] = round(max(values), 6) if values else None
        summary["primary_metric_ci95"] = _confidence_interval(mean, stderr)
    return summaries


def _confidence_interval(mean: float | None, stderr: float | None) -> dict[str, object] | None:
    if mean is None or stderr is None:
        return None
    margin = 1.96 * stderr
    return {
        "low": round(mean - margin, 6),
        "high": round(mean + margin, 6),
        "margin": round(margin, 6),
    }


def _comparison_winner(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    *,
    min_samples: int,
) -> str | None:
    eligible = [
        item
        for item in summaries
        if int(item.get("primary_metric_count") or 0) >= min_samples
        and isinstance(item.get("primary_metric_mean"), (int, float))
    ]
    if not eligible:
        return None
    if spec.primary_metric.direction == "maximize":
        winner = max(eligible, key=lambda item: float(item["primary_metric_mean"]))
    else:
        winner = min(eligible, key=lambda item: float(item["primary_metric_mean"]))
    return str(winner["variant_id"])


def _pairwise_comparisons(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    *,
    baseline_variant_id: str,
    min_samples: int,
) -> list[dict[str, object]]:
    by_variant = {
        str(item["variant_id"]): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    baseline = by_variant.get(baseline_variant_id)
    comparisons: list[dict[str, object]] = []
    for variant in spec.variants:
        if variant.id == baseline_variant_id:
            continue
        candidate = by_variant.get(variant.id)
        comparisons.append(
            _pairwise_comparison(
                metric=spec.primary_metric,
                baseline_variant_id=baseline_variant_id,
                candidate_variant_id=variant.id,
                baseline=baseline,
                candidate=candidate,
                min_samples=min_samples,
            )
        )
    return comparisons


def _pairwise_comparison(
    *,
    metric: MetricSpec,
    baseline_variant_id: str,
    candidate_variant_id: str,
    baseline: Mapping[str, object] | None,
    candidate: Mapping[str, object] | None,
    min_samples: int,
) -> dict[str, object]:
    baseline_mean = _summary_number(baseline, "primary_metric_mean")
    candidate_mean = _summary_number(candidate, "primary_metric_mean")
    baseline_count = int(baseline.get("primary_metric_count") or 0) if baseline else 0
    candidate_count = int(candidate.get("primary_metric_count") or 0) if candidate else 0
    baseline_stderr = _summary_number(baseline, "primary_metric_stderr")
    candidate_stderr = _summary_number(candidate, "primary_metric_stderr")
    raw_delta = (
        round(candidate_mean - baseline_mean, 6)
        if baseline_mean is not None and candidate_mean is not None
        else None
    )
    directional_delta = raw_delta
    if raw_delta is not None and metric.direction == "minimize":
        directional_delta = round(-raw_delta, 6)
    combined = (
        math.sqrt(baseline_stderr**2 + candidate_stderr**2)
        if baseline_stderr is not None and candidate_stderr is not None
        else None
    )
    z_score = (
        directional_delta / combined
        if isinstance(directional_delta, (int, float)) and combined and combined > 0
        else None
    )
    delta_ci = _confidence_interval(
        float(directional_delta) if isinstance(directional_delta, (int, float)) else None,
        combined,
    )
    status = _comparison_status(
        directional_delta=directional_delta,
        delta_ci=delta_ci,
        baseline_count=baseline_count,
        candidate_count=candidate_count,
        min_samples=min_samples,
    )
    lift_percent = None
    if isinstance(directional_delta, (int, float)) and baseline_mean not in (None, 0.0):
        lift_percent = round((float(directional_delta) / abs(float(baseline_mean))) * 100.0, 6)
    return {
        "baseline_variant_id": baseline_variant_id,
        "candidate_variant_id": candidate_variant_id,
        "baseline_samples": baseline_count,
        "candidate_samples": candidate_count,
        "baseline_mean": round(baseline_mean, 6) if baseline_mean is not None else None,
        "candidate_mean": round(candidate_mean, 6) if candidate_mean is not None else None,
        "raw_delta": raw_delta,
        "directional_delta": directional_delta,
        "lift_percent": lift_percent,
        "combined_stderr": round(combined, 6) if combined is not None else None,
        "z_score": round(z_score, 6) if z_score is not None else None,
        "delta_ci95": delta_ci,
        "confidence": _comparison_confidence_label(z_score),
        "status": status,
    }


def _comparison_status(
    *,
    directional_delta: object,
    delta_ci: Mapping[str, object] | None,
    baseline_count: int,
    candidate_count: int,
    min_samples: int,
) -> str:
    if baseline_count < min_samples or candidate_count < min_samples:
        return "insufficient-data"
    if not isinstance(directional_delta, (int, float)):
        return "insufficient-data"
    if isinstance(delta_ci, Mapping):
        low = delta_ci.get("low")
        high = delta_ci.get("high")
        if isinstance(low, (int, float)) and low > 0:
            return "beats-baseline"
        if isinstance(high, (int, float)) and high < 0:
            return "trails-baseline"
    if float(directional_delta) > 0:
        return "candidate-ahead"
    if float(directional_delta) < 0:
        return "candidate-behind"
    return "tied"


def _comparison_confidence_label(z_score: float | None) -> str:
    if z_score is None:
        return "unknown"
    magnitude = abs(z_score)
    if magnitude >= 1.96:
        return "strong"
    if magnitude >= 1.0:
        return "moderate"
    return "weak"


def _decision_candidate_variant_id(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    *,
    baseline_variant_id: str,
) -> str | None:
    candidates = [
        item
        for item in summaries
        if item.get("variant_id") != baseline_variant_id
        and isinstance(item.get("primary_metric_mean"), (int, float))
    ]
    if candidates:
        if spec.primary_metric.direction == "maximize":
            winner = max(candidates, key=lambda item: float(item["primary_metric_mean"]))
        else:
            winner = min(candidates, key=lambda item: float(item["primary_metric_mean"]))
        return str(winner["variant_id"])
    for variant in spec.variants:
        if variant.id != baseline_variant_id:
            return variant.id
    return None


def _decision_comparison(
    spec: ExperimentSpec,
    *,
    baseline_variant_id: str,
    candidate_variant_id: str,
    baseline: Mapping[str, object] | None,
    candidate: Mapping[str, object] | None,
    min_samples: int,
    min_delta: float,
    confidence_threshold: float,
) -> dict[str, object]:
    pairwise = _pairwise_comparison(
        metric=spec.primary_metric,
        baseline_variant_id=baseline_variant_id,
        candidate_variant_id=candidate_variant_id,
        baseline=baseline,
        candidate=candidate,
        min_samples=min_samples,
    )
    directional_delta = _summary_number(pairwise, "directional_delta")
    z_score = _summary_number(pairwise, "z_score")
    if z_score is None and directional_delta is not None:
        combined = _summary_number(pairwise, "combined_stderr")
        if combined == 0:
            z_score = math.inf if directional_delta > 0 else -math.inf if directional_delta < 0 else 0.0
    confidence = _decision_one_sided_confidence(z_score)
    baseline_confidence = _decision_one_sided_confidence(
        -z_score if z_score is not None and math.isfinite(z_score) else z_score
    )
    if z_score == math.inf:
        baseline_confidence = 0.0
    elif z_score == -math.inf:
        baseline_confidence = 1.0
    eligible = (
        int(pairwise.get("baseline_samples") or 0) >= min_samples
        and int(pairwise.get("candidate_samples") or 0) >= min_samples
        and directional_delta is not None
    )
    beats = bool(
        eligible
        and directional_delta is not None
        and directional_delta >= min_delta
        and confidence is not None
        and confidence >= confidence_threshold
    )
    trails = bool(
        eligible
        and directional_delta is not None
        and directional_delta <= -min_delta
        and baseline_confidence is not None
        and baseline_confidence >= confidence_threshold
    )
    status = "candidate-ready" if beats else "baseline-ready" if trails else "continue"
    if not eligible:
        status = "insufficient-data"
    pairwise.update(
        {
            "decision_status": status,
            "min_delta": min_delta,
            "confidence_threshold": confidence_threshold,
            "one_sided_confidence": round(confidence, 6) if confidence is not None else None,
            "baseline_one_sided_confidence": (
                round(baseline_confidence, 6) if baseline_confidence is not None else None
            ),
            "eligible": eligible,
            "candidate_beats_threshold": beats,
            "baseline_beats_threshold": trails,
        }
    )
    return pairwise


def _empty_decision_comparison(
    *,
    baseline_variant_id: str,
    min_samples: int,
    min_delta: float,
    confidence_threshold: float,
) -> dict[str, object]:
    return {
        "baseline_variant_id": baseline_variant_id,
        "candidate_variant_id": None,
        "baseline_samples": 0,
        "candidate_samples": 0,
        "baseline_mean": None,
        "candidate_mean": None,
        "raw_delta": None,
        "directional_delta": None,
        "lift_percent": None,
        "combined_stderr": None,
        "z_score": None,
        "delta_ci95": None,
        "confidence": "unknown",
        "status": "insufficient-data",
        "decision_status": "insufficient-data",
        "min_delta": min_delta,
        "confidence_threshold": confidence_threshold,
        "one_sided_confidence": None,
        "baseline_one_sided_confidence": None,
        "eligible": False,
        "candidate_beats_threshold": False,
        "baseline_beats_threshold": False,
    }


def _decision_one_sided_confidence(z_score: float | None) -> float | None:
    if z_score is None:
        return None
    if z_score == math.inf:
        return 1.0
    if z_score == -math.inf:
        return 0.0
    return NormalDist().cdf(z_score)


def _decision_outcomes(
    outcomes: list[dict[str, object]],
    *,
    baseline_variant_id: str,
    candidate_variant_id: str | None,
) -> list[dict[str, object]]:
    variant_ids = {baseline_variant_id}
    if candidate_variant_id:
        variant_ids.add(candidate_variant_id)
    return [outcome for outcome in outcomes if _outcome_variant_id(outcome) in variant_ids]


def _decision_guardrails(
    spec: ExperimentSpec,
    compared_outcomes: list[dict[str, object]],
    *,
    candidate_summary: Mapping[str, object] | None,
    max_cost_usd: float | None,
    max_total_tokens: int | None,
    candidate_metric_floor: float | None,
) -> dict[str, object]:
    checks: list[dict[str, object]] = []
    usage = _usage_summary(compared_outcomes)
    if max_cost_usd is not None:
        total_cost = _summary_number(usage, "cost_usd_total")
        checks.append(
            {
                "name": "max_cost_usd",
                "status": _decision_limit_status(total_cost, max_cost_usd, lower_is_better=True),
                "observed": round(total_cost, 6) if total_cost is not None else None,
                "limit": max_cost_usd,
            }
        )
    if max_total_tokens is not None:
        total_tokens = _summary_number(usage, "total_tokens_total")
        checks.append(
            {
                "name": "max_total_tokens",
                "status": _decision_limit_status(total_tokens, float(max_total_tokens), lower_is_better=True),
                "observed": round(total_tokens, 6) if total_tokens is not None else None,
                "limit": max_total_tokens,
            }
        )
    if candidate_metric_floor is not None:
        candidate_mean = _summary_number(candidate_summary, "primary_metric_mean")
        passed = (
            candidate_mean is not None
            and (
                candidate_mean >= candidate_metric_floor
                if spec.primary_metric.direction == "maximize"
                else candidate_mean <= candidate_metric_floor
            )
        )
        checks.append(
            {
                "name": "candidate_metric_floor",
                "status": "pass" if passed else "fail" if candidate_mean is not None else "unknown",
                "observed": round(candidate_mean, 6) if candidate_mean is not None else None,
                "limit": candidate_metric_floor,
                "direction": spec.primary_metric.direction,
            }
        )
    status = "pass"
    if any(item.get("status") == "fail" for item in checks):
        status = "fail"
    elif any(item.get("status") == "unknown" for item in checks):
        status = "unknown"
    return {
        "status": status,
        "checks": checks,
        "usage": usage,
    }


def _decision_limit_status(
    observed: float | None,
    limit: float,
    *,
    lower_is_better: bool,
) -> str:
    if observed is None:
        return "unknown"
    if lower_is_better:
        return "pass" if observed <= limit else "fail"
    return "pass" if observed >= limit else "fail"


def _decision_result(
    comparison: Mapping[str, object],
    guardrails: Mapping[str, object],
) -> tuple[str, str]:
    guardrail_status = str(guardrails.get("status") or "pass")
    if guardrail_status == "fail":
        return "blocked", "blocked-by-guardrail"
    if guardrail_status == "unknown":
        return "continue", "guardrail-unknown"
    if comparison.get("candidate_beats_threshold") is True:
        return "stop-promote", "ready"
    if comparison.get("baseline_beats_threshold") is True:
        return "stop-baseline", "ready"
    if comparison.get("decision_status") == "insufficient-data":
        return "continue", "insufficient-data"
    return "continue", "inconclusive"


def _decision_summary(
    comparison: Mapping[str, object],
    guardrails: Mapping[str, object],
    *,
    outcome_count: int,
    compared_outcome_count: int,
) -> dict[str, object]:
    return {
        "outcome_count": outcome_count,
        "compared_outcome_count": compared_outcome_count,
        "baseline_samples": int(comparison.get("baseline_samples") or 0),
        "candidate_samples": int(comparison.get("candidate_samples") or 0),
        "directional_delta": comparison.get("directional_delta"),
        "lift_percent": comparison.get("lift_percent"),
        "z_score": comparison.get("z_score"),
        "confidence": comparison.get("one_sided_confidence"),
        "baseline_confidence": comparison.get("baseline_one_sided_confidence"),
        "guardrail_status": guardrails.get("status"),
    }


def _decision_variant_evidence(
    summary: Mapping[str, object] | None,
) -> dict[str, object] | None:
    if not isinstance(summary, Mapping):
        return None
    evidence = {
        key: summary.get(key)
        for key in (
            "variant_id",
            "provider",
            "model",
            "trials",
            "successes",
            "failures",
            "success_rate",
            "primary_metric_count",
            "primary_metric_mean",
            "primary_metric_stddev",
            "primary_metric_stderr",
            "primary_metric_ci95",
            "usage",
        )
        if key in summary
    }
    return evidence


def _decision_recommendations(
    *,
    decision: str,
    decision_status: str,
    comparison: Mapping[str, object],
    guardrails: Mapping[str, object],
    baseline_variant_id: str,
    candidate_variant_id: str | None,
    metric: MetricSpec,
) -> list[str]:
    if not candidate_variant_id:
        return ["Add a challenger variant before requesting a sequential decision."]
    if decision == "stop-promote":
        return [
            f"Stop the A/B test and review promotion controls for {candidate_variant_id}.",
            f"Candidate cleared the {metric.name} ({metric.direction}) delta and confidence policy against {baseline_variant_id}.",
        ]
    if decision == "stop-baseline":
        return [
            f"Stop the A/B test and keep baseline {baseline_variant_id}.",
            f"Candidate {candidate_variant_id} trails by the configured delta and confidence policy.",
        ]
    if decision_status == "blocked-by-guardrail":
        failed = [
            str(item.get("name"))
            for item in guardrails.get("checks", [])
            if isinstance(item, Mapping) and item.get("status") == "fail"
        ]
        return [
            "Do not promote until failed decision guardrail(s) are resolved: "
            + ", ".join(failed or ["unknown"])
            + "."
        ]
    if decision_status == "guardrail-unknown":
        return ["Log usage or metric metadata needed to evaluate configured decision guardrails."]
    if decision_status == "insufficient-data":
        return [
            f"Continue sampling until both {baseline_variant_id} and {candidate_variant_id} meet the minimum sample policy."
        ]
    confidence = comparison.get("one_sided_confidence")
    delta = comparison.get("directional_delta")
    return [
        f"Continue the A/B test; observed delta {_table_number(delta)} has confidence {_table_number(confidence)}.",
        "Run agent-power or agent-schedule if this decision remains inconclusive after the current batch.",
    ]


def _power_variant_plans(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    values_by_variant: Mapping[str, list[float]],
    *,
    usage_means: Mapping[str, dict[str, float | None]],
    baseline_variant_id: str,
    min_detectable_effect: float,
    alpha: float,
    power: float,
    fallback_stddev: float | None,
    max_cost_usd: float | None,
    max_total_tokens: int | None,
) -> list[dict[str, object]]:
    by_variant = {
        str(item["variant_id"]): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    baseline = by_variant.get(baseline_variant_id, {})
    baseline_values = values_by_variant.get(baseline_variant_id, [])
    all_values = [value for values in values_by_variant.values() for value in values]
    global_stddev = _sample_stddev(all_values, mean=_rounded_mean(all_values))
    plans: list[dict[str, object]] = []
    for variant in spec.variants:
        if variant.id == baseline_variant_id:
            continue
        candidate = by_variant.get(variant.id, {})
        candidate_values = values_by_variant.get(variant.id, [])
        sigma, sigma_source = _power_stddev(
            baseline_values,
            candidate_values,
            global_stddev=global_stddev,
            fallback_stddev=fallback_stddev,
        )
        required = (
            _power_required_samples_per_variant(
                sigma,
                min_detectable_effect=min_detectable_effect,
                alpha=alpha,
                power=power,
            )
            if sigma is not None
            else None
        )
        baseline_count = int(baseline.get("primary_metric_count") or 0)
        candidate_count = int(candidate.get("primary_metric_count") or 0)
        additional_baseline = (
            max(0, int(required) - baseline_count)
            if isinstance(required, int)
            else None
        )
        additional_candidate = (
            max(0, int(required) - candidate_count)
            if isinstance(required, int)
            else None
        )
        additional_total = (
            int(additional_baseline) + int(additional_candidate)
            if additional_baseline is not None and additional_candidate is not None
            else None
        )
        cost_estimate = _power_estimated_usage(
            usage_means,
            key="cost_usd_mean",
            baseline_variant_id=baseline_variant_id,
            candidate_variant_id=variant.id,
            additional_baseline=additional_baseline,
            additional_candidate=additional_candidate,
        )
        token_estimate = _power_estimated_usage(
            usage_means,
            key="total_tokens_mean",
            baseline_variant_id=baseline_variant_id,
            candidate_variant_id=variant.id,
            additional_baseline=additional_baseline,
            additional_candidate=additional_candidate,
        )
        status = _power_variant_status(
            required=required,
            additional_total=additional_total,
            estimated_additional_cost_usd=cost_estimate,
            estimated_additional_tokens=token_estimate,
            max_cost_usd=max_cost_usd,
            max_total_tokens=max_total_tokens,
        )
        candidate_mean = _summary_number(candidate, "primary_metric_mean")
        baseline_mean = _summary_number(baseline, "primary_metric_mean")
        directional_delta = _power_directional_delta(
            candidate_mean,
            baseline_mean,
            direction=spec.primary_metric.direction,
        )
        plans.append(
            {
                "candidate_variant_id": variant.id,
                "provider": variant.provider,
                "model": variant.model,
                "status": status,
                "baseline_samples": baseline_count,
                "candidate_samples": candidate_count,
                "required_samples_per_variant": required,
                "additional_baseline_samples": additional_baseline,
                "additional_candidate_samples": additional_candidate,
                "additional_total_samples": additional_total,
                "observed_directional_delta": directional_delta,
                "observed_baseline_mean": (
                    round(baseline_mean, 6) if baseline_mean is not None else None
                ),
                "observed_candidate_mean": (
                    round(candidate_mean, 6) if candidate_mean is not None else None
                ),
                "pooled_stddev": round(sigma, 6) if sigma is not None else None,
                "stddev_source": sigma_source,
                "estimated_additional_cost_usd": (
                    round(cost_estimate, 6) if cost_estimate is not None else None
                ),
                "estimated_additional_tokens": (
                    int(math.ceil(token_estimate)) if token_estimate is not None else None
                ),
            }
        )
    return plans


def _power_stddev(
    baseline_values: list[float],
    candidate_values: list[float],
    *,
    global_stddev: float | None,
    fallback_stddev: float | None,
) -> tuple[float | None, str]:
    paired = _pooled_two_sample_stddev(baseline_values, candidate_values)
    if paired is not None and paired > 0:
        return paired, "observed-baseline-candidate"
    if global_stddev is not None and global_stddev > 0:
        return global_stddev, "observed-experiment"
    if fallback_stddev is not None:
        return fallback_stddev, "fallback"
    return None, "missing"


def _pooled_two_sample_stddev(values_a: list[float], values_b: list[float]) -> float | None:
    parts: list[tuple[list[float], float]] = []
    for values in (values_a, values_b):
        mean = _rounded_mean(values)
        stddev = _sample_stddev(values, mean=mean)
        if stddev is not None and len(values) >= 2:
            parts.append((values, stddev))
    degrees = sum(len(values) - 1 for values, _stddev in parts)
    if degrees <= 0:
        return None
    variance = sum((len(values) - 1) * (stddev**2) for values, stddev in parts) / degrees
    return math.sqrt(variance)


def _power_required_samples_per_variant(
    stddev: float,
    *,
    min_detectable_effect: float,
    alpha: float,
    power: float,
) -> int:
    if stddev <= 0:
        return 2
    z_alpha = NormalDist().inv_cdf(1.0 - alpha / 2.0)
    z_power = NormalDist().inv_cdf(power)
    required = 2.0 * ((z_alpha + z_power) * stddev / min_detectable_effect) ** 2
    return max(2, int(math.ceil(required)))


def _power_usage_means(
    spec: ExperimentSpec,
    outcomes: list[dict[str, object]],
) -> dict[str, dict[str, float | None]]:
    usage: dict[str, dict[str, float | None]] = {}
    for variant in spec.variants:
        variant_outcomes = [
            outcome for outcome in outcomes if _outcome_variant_id(outcome) == variant.id
        ]
        usage[variant.id] = _power_usage_mean_record(variant_outcomes)
    usage["_all"] = _power_usage_mean_record(outcomes)
    return usage


def _power_usage_mean_record(outcomes: list[dict[str, object]]) -> dict[str, float | None]:
    return {
        "cost_usd_mean": _rounded_mean(_usage_values(outcomes, "cost_usd")),
        "total_tokens_mean": _rounded_mean(_usage_values(outcomes, "total_tokens")),
    }


def _power_estimated_usage(
    usage_means: Mapping[str, dict[str, float | None]],
    *,
    key: str,
    baseline_variant_id: str,
    candidate_variant_id: str,
    additional_baseline: int | None,
    additional_candidate: int | None,
) -> float | None:
    if additional_baseline is None or additional_candidate is None:
        return None
    global_mean = (usage_means.get("_all") or {}).get(key)
    baseline_mean = (usage_means.get(baseline_variant_id) or {}).get(key)
    candidate_mean = (usage_means.get(candidate_variant_id) or {}).get(key)
    baseline_value = baseline_mean if baseline_mean is not None else global_mean
    candidate_value = candidate_mean if candidate_mean is not None else global_mean
    if baseline_value is None or candidate_value is None:
        return None
    return additional_baseline * float(baseline_value) + additional_candidate * float(candidate_value)


def _power_directional_delta(
    candidate_mean: float | None,
    baseline_mean: float | None,
    *,
    direction: str,
) -> float | None:
    if candidate_mean is None or baseline_mean is None:
        return None
    delta = candidate_mean - baseline_mean
    if direction == "minimize":
        delta = -delta
    return round(delta, 6)


def _power_variant_status(
    *,
    required: int | None,
    additional_total: int | None,
    estimated_additional_cost_usd: float | None,
    estimated_additional_tokens: float | None,
    max_cost_usd: float | None,
    max_total_tokens: int | None,
) -> str:
    if required is None or additional_total is None:
        return "insufficient-data"
    if additional_total == 0:
        return "ready"
    if max_cost_usd is not None:
        if estimated_additional_cost_usd is None:
            return "budget-unknown"
        if estimated_additional_cost_usd > max_cost_usd:
            return "budget-limited"
    if max_total_tokens is not None:
        if estimated_additional_tokens is None:
            return "budget-unknown"
        if estimated_additional_tokens > max_total_tokens:
            return "budget-limited"
    return "needs-samples"


def _power_summary(variant_plans: list[dict[str, object]]) -> dict[str, object]:
    required_values = [
        int(item["required_samples_per_variant"])
        for item in variant_plans
        if isinstance(item.get("required_samples_per_variant"), int)
    ]
    additional_values = [
        int(item["additional_total_samples"])
        for item in variant_plans
        if isinstance(item.get("additional_total_samples"), int)
    ]
    cost_values = [
        float(item["estimated_additional_cost_usd"])
        for item in variant_plans
        if isinstance(item.get("estimated_additional_cost_usd"), (int, float))
    ]
    token_values = [
        int(item["estimated_additional_tokens"])
        for item in variant_plans
        if isinstance(item.get("estimated_additional_tokens"), int)
    ]
    statuses = [str(item.get("status") or "") for item in variant_plans]
    return {
        "candidate_count": len(variant_plans),
        "ready_candidates": statuses.count("ready"),
        "needs_sample_candidates": statuses.count("needs-samples"),
        "budget_limited_candidates": statuses.count("budget-limited"),
        "budget_unknown_candidates": statuses.count("budget-unknown"),
        "insufficient_data_candidates": statuses.count("insufficient-data"),
        "max_required_samples_per_variant": max(required_values) if required_values else None,
        "total_additional_samples": sum(additional_values),
        "estimated_additional_cost_usd": round(sum(cost_values), 6) if cost_values else None,
        "estimated_additional_tokens": sum(token_values) if token_values else None,
    }


def _power_status(variant_plans: list[dict[str, object]]) -> str:
    if not variant_plans:
        return "insufficient-data"
    statuses = {str(item.get("status") or "") for item in variant_plans}
    if "budget-limited" in statuses:
        return "budget-limited"
    if "budget-unknown" in statuses:
        return "budget-unknown"
    if "insufficient-data" in statuses:
        return "insufficient-data"
    if "needs-samples" in statuses:
        return "needs-samples"
    return "ready"


def _power_recommendations(
    variant_plans: list[dict[str, object]],
    power_status: str,
) -> list[str]:
    if power_status == "ready":
        return ["Current outcome counts satisfy the requested power plan for every candidate."]
    if power_status == "insufficient-data":
        return ["Collect pilot outcomes or provide --fallback-stddev before trusting a power plan."]
    if power_status == "budget-limited":
        return ["Reduce the minimum detectable effect target, raise the budget, or run fewer candidate comparisons."]
    if power_status == "budget-unknown":
        return ["Log usage metadata or omit budget limits before using this power plan for spend decisions."]
    needs = [
        f"{item.get('candidate_variant_id')} (+{int(item.get('additional_total_samples') or 0)} samples)"
        for item in variant_plans
        if item.get("status") == "needs-samples"
    ]
    if needs:
        return ["Schedule more balanced matrix or suite runs for: " + ", ".join(needs) + "."]
    return ["Review the power plan before scheduling the next batch."]


def _load_power_record(
    vault: Path,
    *,
    experiment_slug: str,
    power_id: str | None,
) -> tuple[Path, dict[str, object]]:
    root = safe_child(vault, "agent-runs", experiment_slug)
    if power_id:
        safe_power = _safe_run_id(power_id)
        matches = sorted(root.glob(f"power/{safe_power}.json"))
        if not matches:
            raise FileNotFoundError(f"Agent power report not found: {safe_power}")
        return matches[-1], _read_json_object(matches[-1])
    power_dir = safe_child(root, "power")
    reports = sorted(power_dir.glob("*.json")) if power_dir.exists() else []
    parsed = []
    for path in reports:
        record = _read_json_object(path)
        if record.get("schema") == AGENT_POWER_SCHEMA:
            parsed.append((path, record))
    if not parsed:
        raise FileNotFoundError("Run agent-power before agent-schedule")
    return parsed[-1]


def _schedule_lanes(root: Path, *, lanes: tuple[str, ...] | None) -> tuple[AgentLane, ...]:
    if lanes:
        return tuple(AgentLane.from_value(item) for item in lanes)
    plans = _load_schema_records(root, "plans", AGENT_PLAN_SCHEMA)
    if plans:
        parallel = plans[-1].get("parallel") if isinstance(plans[-1].get("parallel"), dict) else {}
        raw_lanes = parallel.get("lanes") if isinstance(parallel, dict) else None
        if isinstance(raw_lanes, list) and raw_lanes:
            return tuple(AgentLane.from_value(item) for item in raw_lanes)
    return tuple(AgentLane.from_value(item) for item in DEFAULT_PARALLEL_LANES)


def _schedule_variant_quotas(
    power: Mapping[str, object],
    *,
    include_budget_limited: bool,
) -> tuple[dict[str, int], list[dict[str, object]]]:
    baseline = slugify(
        str(power.get("baseline_variant_id") or "baseline"),
        fallback="baseline",
    )
    allowed = {"needs-samples"}
    if include_budget_limited:
        allowed.update({"budget-limited", "budget-unknown"})
    quotas: dict[str, int] = {}
    baseline_needed = 0
    notes: list[dict[str, object]] = []
    plans = power.get("variant_plans") if isinstance(power.get("variant_plans"), list) else []
    for item in plans:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status") or "")
        candidate = slugify(
            str(item.get("candidate_variant_id") or "candidate"),
            fallback="candidate",
        )
        add_baseline = _non_negative_count(item.get("additional_baseline_samples"))
        add_candidate = _non_negative_count(item.get("additional_candidate_samples"))
        notes.append(
            {
                "candidate_variant_id": candidate,
                "power_status": status,
                "additional_baseline_samples": add_baseline,
                "additional_candidate_samples": add_candidate,
                "scheduled": status in allowed and (add_baseline + add_candidate) > 0,
            }
        )
        if status not in allowed:
            continue
        baseline_needed = max(baseline_needed, add_baseline)
        quotas[candidate] = max(quotas.get(candidate, 0), add_candidate)
    if baseline_needed:
        quotas[baseline] = max(quotas.get(baseline, 0), baseline_needed)
    return quotas, notes


def _schedule_assignments(
    power: Mapping[str, object],
    *,
    lanes: tuple[AgentLane, ...],
    max_runs: int,
    include_budget_limited: bool,
    paired: bool,
) -> tuple[list[dict[str, object]], list[dict[str, object]], int, dict[str, int], bool]:
    if paired:
        return _schedule_paired_assignments(
            power,
            lanes=lanes,
            max_runs=max_runs,
            include_budget_limited=include_budget_limited,
        )
    quotas, notes = _schedule_variant_quotas(
        power,
        include_budget_limited=include_budget_limited,
    )
    requested_runs = sum(quotas.values())
    limited_quotas = _cap_schedule_quotas(quotas, max_runs=max_runs)
    assignments = _schedule_unpaired_assignments(limited_quotas, lanes=lanes)
    return assignments, notes, requested_runs, limited_quotas, len(assignments) < requested_runs


def _schedule_paired_assignments(
    power: Mapping[str, object],
    *,
    lanes: tuple[AgentLane, ...],
    max_runs: int,
    include_budget_limited: bool,
) -> tuple[list[dict[str, object]], list[dict[str, object]], int, dict[str, int], bool]:
    baseline = slugify(
        str(power.get("baseline_variant_id") or "baseline"),
        fallback="baseline",
    )
    allowed = {"needs-samples"}
    if include_budget_limited:
        allowed.update({"budget-limited", "budget-unknown"})
    assignments: list[dict[str, object]] = []
    notes: list[dict[str, object]] = []
    requested_runs = 0
    pair_index = 0
    plans = power.get("variant_plans") if isinstance(power.get("variant_plans"), list) else []
    for item in plans:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status") or "")
        candidate = slugify(
            str(item.get("candidate_variant_id") or "candidate"),
            fallback="candidate",
        )
        add_baseline = _non_negative_count(item.get("additional_baseline_samples"))
        add_candidate = _non_negative_count(item.get("additional_candidate_samples"))
        requested_pairs = max(add_baseline, add_candidate) if status in allowed else 0
        requested_runs += requested_pairs * 2
        scheduled_pairs = 0
        for sample_index in range(1, requested_pairs + 1):
            if len(assignments) + 2 > max_runs:
                continue
            pair_index += 1
            scheduled_pairs += 1
            lane = lanes[(pair_index - 1) % len(lanes)]
            block_id = _schedule_block_id(candidate, pair_index)
            assignments.extend(
                [
                    {
                        "variant_id": baseline,
                        "lane": lane,
                        "sample_index": sample_index,
                        "block_id": block_id,
                        "comparison_role": "baseline",
                        "candidate_variant_id": candidate,
                    },
                    {
                        "variant_id": candidate,
                        "lane": lane,
                        "sample_index": sample_index,
                        "block_id": block_id,
                        "comparison_role": "candidate",
                        "candidate_variant_id": candidate,
                    },
                ]
            )
        notes.append(
            {
                "candidate_variant_id": candidate,
                "power_status": status,
                "additional_baseline_samples": add_baseline,
                "additional_candidate_samples": add_candidate,
                "requested_pairs": requested_pairs,
                "scheduled_pairs": scheduled_pairs,
                "scheduled": scheduled_pairs > 0,
            }
        )
    quotas = _schedule_assignment_quotas(assignments)
    return assignments, notes, requested_runs, quotas, len(assignments) < requested_runs


def _schedule_unpaired_assignments(
    quotas: Mapping[str, int],
    *,
    lanes: tuple[AgentLane, ...],
) -> list[dict[str, object]]:
    assignments: list[dict[str, object]] = []
    lane_index = 0
    for variant_id, count in sorted(quotas.items()):
        for sample_index in range(1, max(0, int(count)) + 1):
            lane = lanes[lane_index % len(lanes)]
            lane_index += 1
            assignments.append(
                {
                    "variant_id": variant_id,
                    "lane": lane,
                    "sample_index": sample_index,
                }
            )
    return assignments


def _schedule_assignment_quotas(assignments: list[dict[str, object]]) -> dict[str, int]:
    quotas: dict[str, int] = {}
    for assignment in assignments:
        variant_id = str(assignment.get("variant_id") or "")
        if variant_id:
            quotas[variant_id] = quotas.get(variant_id, 0) + 1
    return quotas


def _schedule_block_id(candidate_variant_id: str, pair_index: int) -> str:
    return _safe_text_label(
        f"block-{slugify(candidate_variant_id, fallback='candidate')}-{pair_index:04d}",
        field="block_id",
        max_length=120,
    )


def _non_negative_count(value: object) -> int:
    if isinstance(value, int) and value > 0:
        return value
    return 0


def _cap_schedule_quotas(quotas: Mapping[str, int], *, max_runs: int) -> dict[str, int]:
    remaining = {variant: max(0, int(count)) for variant, count in quotas.items()}
    capped = {variant: 0 for variant in remaining}
    while sum(capped.values()) < max_runs and any(count > 0 for count in remaining.values()):
        for variant_id in sorted(remaining):
            if remaining[variant_id] <= 0:
                continue
            capped[variant_id] += 1
            remaining[variant_id] -= 1
            if sum(capped.values()) >= max_runs:
                break
    return capped


def _write_scheduled_runs(
    vault: Path,
    spec: ExperimentSpec,
    *,
    plan_id: str,
    schedule_id: str,
    power_id: str,
    subject_key: str,
    lanes: tuple[AgentLane, ...],
    assignments: list[dict[str, object]],
) -> tuple[list[AgentRunResult], list[dict[str, object]]]:
    variants = {variant.id: variant for variant in spec.variants}
    results: list[AgentRunResult] = []
    records: list[dict[str, object]] = []
    del lanes
    for index, assignment in enumerate(assignments, start=1):
        variant_id = str(assignment.get("variant_id") or "")
        variant = variants.get(variant_id)
        if variant is None:
            raise ValueError(f"scheduled variant is not in experiment config: {variant_id}")
        lane = assignment.get("lane")
        if not isinstance(lane, AgentLane):
            raise ValueError("scheduled assignment is missing lane metadata")
        sample_index = int(assignment.get("sample_index") or index)
        block_id = assignment.get("block_id") if isinstance(assignment.get("block_id"), str) else None
        comparison_role = (
            assignment.get("comparison_role")
            if isinstance(assignment.get("comparison_role"), str)
            else None
        )
        candidate_variant_id = (
            assignment.get("candidate_variant_id")
            if isinstance(assignment.get("candidate_variant_id"), str)
            else None
        )
        child_subject = (
            f"{subject_key}\0{schedule_id}\0{plan_id}\0"
            f"{variant_id}\0{lane.id}\0{sample_index}\0{block_id or 'unpaired'}"
        )
        context = {
            "plan_id": plan_id,
            "schedule_id": schedule_id,
            "power_id": power_id,
            "lane_id": lane.id,
            "role": lane.role,
            "replica": sample_index,
            "merge_strategy": "scoreboard",
            "strategy": "power-schedule",
            "scheduled_variant_id": variant_id,
        }
        if block_id:
            context["block_id"] = block_id
        if comparison_role:
            context["comparison_role"] = comparison_role
        if candidate_variant_id:
            context["block_candidate_variant_id"] = candidate_variant_id
        if lane.objective:
            context["objective"] = lane.objective
        run = _write_agent_run(
            vault,
            spec,
            selected=variant,
            bucket=_matrix_assignment_bucket(spec, variant),
            subject_key=child_subject,
            prompt_text=None,
            prompt_source_name=None,
            parallel_context=context,
            assignment_strategy="power-schedule",
        )
        results.append(run)
        record = {
            "run_id": run.run_id,
            "lane_id": lane.id,
            "role": lane.role,
            "replica": sample_index,
            "variant_id": run.variant_id,
            "path": _relative_vault_path(vault, run.path),
            "schedule_id": schedule_id,
            "power_id": power_id,
        }
        if block_id:
            record["block_id"] = block_id
        if comparison_role:
            record["comparison_role"] = comparison_role
        if candidate_variant_id:
            record["block_candidate_variant_id"] = candidate_variant_id
        records.append(record)
    return results, records


def _scheduled_plan_payload(
    spec: ExperimentSpec,
    *,
    generated_at: str,
    plan_id: str,
    schedule_id: str,
    power_id: str,
    subject_hash: str,
    prompt: Mapping[str, object],
    lanes: tuple[AgentLane, ...],
    run_records: list[dict[str, object]],
    paired: bool,
) -> dict[str, object]:
    blocks = _schedule_blocks_from_records(run_records)
    return {
        "schema": AGENT_PLAN_SCHEMA,
        "plan_id": plan_id,
        "generated_at": generated_at,
        "experiment": {
            "name": spec.name,
            "slug": spec.slug,
            "config_hash": _hash_json(spec.as_dict()),
            "description": spec.description,
            "primary_metric": spec.primary_metric.as_dict(),
            "rubric": spec.rubric.as_dict(),
            "traffic_salt": spec.traffic_salt,
            "guardrails": list(spec.guardrails),
            "min_trials_per_variant": spec.min_trials_per_variant,
        },
        "parallel": {
            "strategy": "power-schedule",
            "merge_strategy": "scoreboard",
            "replicas": 1,
            "lane_count": len(lanes),
            "variant_count": len({str(item.get("variant_id")) for item in run_records}),
            "run_count": len(run_records),
            "lanes": [item.as_dict() for item in lanes],
            "subject_hash": subject_hash,
        },
        "schedule": {
            "schedule_id": schedule_id,
            "power_id": power_id,
            "strategy": "power-schedule",
            "paired": paired,
            "block_count": len(blocks),
            "blocks": blocks,
        },
        "variants": [item.as_dict() for item in spec.variants],
        "prompt": dict(prompt),
        "runs": run_records,
        "privacy": {
            "mode": "metadata-only",
            "omitted_fields": ["subject_key", "prompt_text", "raw_transcript", "raw_output"],
        },
    }


def _schedule_blocks_from_records(run_records: list[dict[str, object]]) -> list[dict[str, object]]:
    blocks: dict[str, dict[str, object]] = {}
    for record in run_records:
        block_id = record.get("block_id")
        if not isinstance(block_id, str):
            continue
        block = blocks.setdefault(
            block_id,
            {
                "block_id": block_id,
                "lane_id": record.get("lane_id"),
                "candidate_variant_id": record.get("block_candidate_variant_id"),
                "runs": [],
            },
        )
        runs = block.get("runs")
        if isinstance(runs, list):
            runs.append(
                {
                    "run_id": record.get("run_id"),
                    "variant_id": record.get("variant_id"),
                    "comparison_role": record.get("comparison_role"),
                }
            )
    return [
        block
        for block in sorted(blocks.values(), key=lambda item: str(item.get("block_id") or ""))
        if isinstance(block.get("runs"), list) and len(block["runs"]) == 2
    ]


def _schedule_recommendations(
    schedule_status: str,
    summary: Mapping[str, object],
) -> list[str]:
    if schedule_status == "no-runs":
        return ["No additional runs were scheduled; review the latest agent-power report or lower the target effect size."]
    if schedule_status == "scheduled-partial":
        return [
            f"Dispatch the {int(summary.get('scheduled_runs') or 0)} scheduled run(s), then rerun agent-schedule for the remaining power gap."
        ]
    return ["Dispatch the scheduled plan, run workers, then ingest metadata-only outcomes and rerun agent-power."]


def _load_schedule_record(vault: Path, schedule_id: str) -> tuple[Path, dict[str, object]]:
    agent_root = safe_child(vault, "agent-runs")
    if not agent_root.is_dir():
        raise FileNotFoundError(f"Agent schedule not found: {schedule_id}")
    matches: list[tuple[Path, dict[str, object]]] = []
    for root in sorted(agent_root.iterdir()):
        if root.name.startswith("_") or not root.is_dir() or root.is_symlink():
            continue
        path = root / "schedules" / f"{schedule_id}.json"
        if not path.is_file():
            continue
        record = _read_json_object(path)
        if record.get("schema") == AGENT_SCHEDULE_SCHEMA and record.get("schedule_id") == schedule_id:
            matches.append((path, record))
    if not matches:
        raise FileNotFoundError(f"Agent schedule not found: {schedule_id}")
    return matches[-1]


def _schedule_report_blocks(
    schedule: Mapping[str, object],
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
) -> list[dict[str, object]]:
    raw_blocks = schedule.get("blocks")
    if not isinstance(raw_blocks, list):
        return []
    blocks: list[dict[str, object]] = []
    for raw_block in raw_blocks:
        if not isinstance(raw_block, dict):
            continue
        block_id = _safe_text_label(
            str(raw_block.get("block_id") or "block"),
            field="block_id",
            max_length=120,
        )
        candidate_variant_id = slugify(
            str(raw_block.get("candidate_variant_id") or "candidate"),
            fallback="candidate",
        )
        lane_id = _optional_safe_text(raw_block.get("lane_id"), field="lane_id", max_length=80)
        runs = raw_block.get("runs") if isinstance(raw_block.get("runs"), list) else []
        baseline_ref, candidate_ref = _schedule_report_role_refs(
            runs,
            candidate_variant_id=candidate_variant_id,
        )
        baseline = _schedule_report_run_result(
            baseline_ref,
            outcomes_by_run=outcomes_by_run,
            metric=metric,
            expected_role="baseline",
        )
        candidate = _schedule_report_run_result(
            candidate_ref,
            outcomes_by_run=outcomes_by_run,
            metric=metric,
            expected_role="candidate",
        )
        baseline_metric = baseline.get("metric")
        candidate_metric = candidate.get("metric")
        has_pair = isinstance(baseline_metric, (int, float)) and isinstance(candidate_metric, (int, float))
        raw_delta = None
        directional_delta = None
        if has_pair:
            raw_delta = round(float(candidate_metric) - float(baseline_metric), 6)
            directional_delta = raw_delta if metric.direction == "maximize" else round(-raw_delta, 6)
        status = _schedule_report_block_status(baseline, candidate, has_pair=has_pair)
        block: dict[str, object] = {
            "block_id": block_id,
            "lane_id": lane_id,
            "candidate_variant_id": candidate_variant_id,
            "block_status": status,
            "baseline_run_id": baseline.get("run_id"),
            "candidate_run_id": candidate.get("run_id"),
            "baseline_variant_id": baseline.get("variant_id"),
            "candidate_variant_id_observed": candidate.get("variant_id"),
            "baseline_status": baseline.get("status"),
            "candidate_status": candidate.get("status"),
            "baseline_metric": baseline_metric,
            "candidate_metric": candidate_metric,
            "raw_delta": raw_delta,
            "directional_delta": directional_delta,
            "comparison_status": _schedule_report_delta_status(directional_delta),
            "runs": [baseline, candidate],
        }
        blocks.append(block)
    return blocks


def _schedule_report_role_refs(
    runs: list[object],
    *,
    candidate_variant_id: str,
) -> tuple[Mapping[str, object] | None, Mapping[str, object] | None]:
    refs = [item for item in runs if isinstance(item, dict)]
    baseline = next((item for item in refs if item.get("comparison_role") == "baseline"), None)
    candidate = next((item for item in refs if item.get("comparison_role") == "candidate"), None)
    if baseline is not None and candidate is not None:
        return baseline, candidate
    candidate = next(
        (
            item
            for item in refs
            if slugify(str(item.get("variant_id") or ""), fallback="variant") == candidate_variant_id
        ),
        candidate,
    )
    if candidate is not None:
        baseline = next((item for item in refs if item is not candidate), baseline)
    elif len(refs) >= 2:
        baseline, candidate = refs[0], refs[1]
    return baseline, candidate


def _schedule_report_run_result(
    run_ref: Mapping[str, object] | None,
    *,
    outcomes_by_run: Mapping[str, dict[str, object]],
    metric: MetricSpec,
    expected_role: str,
) -> dict[str, object]:
    if run_ref is None:
        return {
            "run_id": None,
            "variant_id": None,
            "comparison_role": expected_role,
            "status": "missing-run",
            "outcome_id": None,
            "metric": None,
        }
    run_id = str(run_ref.get("run_id") or "")
    variant_id = slugify(str(run_ref.get("variant_id") or "variant"), fallback="variant")
    outcome = outcomes_by_run.get(run_id)
    if outcome is None:
        return {
            "run_id": run_id or None,
            "variant_id": variant_id,
            "comparison_role": str(run_ref.get("comparison_role") or expected_role),
            "status": "pending",
            "outcome_id": None,
            "metric": None,
        }
    metrics = outcome.get("metrics") if isinstance(outcome.get("metrics"), dict) else {}
    value = metrics.get(metric.name) if isinstance(metrics, dict) else None
    metric_value = (
        round(float(value), 6)
        if isinstance(value, (int, float)) and math.isfinite(float(value))
        else None
    )
    return {
        "run_id": run_id or None,
        "variant_id": variant_id,
        "comparison_role": str(run_ref.get("comparison_role") or expected_role),
        "status": str(outcome.get("status") or "unknown"),
        "outcome_id": outcome.get("outcome_id"),
        "metric": metric_value,
    }


def _schedule_report_block_status(
    baseline: Mapping[str, object],
    candidate: Mapping[str, object],
    *,
    has_pair: bool,
) -> str:
    if has_pair:
        return "complete"
    statuses = {str(baseline.get("status") or ""), str(candidate.get("status") or "")}
    if statuses <= {"pending", "missing-run", ""}:
        return "no-outcomes"
    return "partial"


def _schedule_report_delta_status(directional_delta: object) -> str:
    if not isinstance(directional_delta, (int, float)):
        return "insufficient-data"
    if float(directional_delta) > 0:
        return "candidate-ahead"
    if float(directional_delta) < 0:
        return "candidate-behind"
    return "tied"


def _schedule_report_baseline(
    block_summaries: list[dict[str, object]],
    *,
    spec: ExperimentSpec,
) -> str:
    observed = [
        str(item.get("baseline_variant_id"))
        for item in block_summaries
        if isinstance(item.get("baseline_variant_id"), str)
    ]
    if observed:
        return max(sorted(set(observed)), key=observed.count)
    return _current_champion_variant_id(spec)


def _schedule_report_pairwise(
    spec: ExperimentSpec,
    block_summaries: list[dict[str, object]],
    *,
    baseline_variant_id: str,
) -> list[dict[str, object]]:
    observed_candidates = {
        str(item.get("candidate_variant_id"))
        for item in block_summaries
        if isinstance(item.get("candidate_variant_id"), str)
    }
    variant_candidates = {variant.id for variant in spec.variants if variant.id != baseline_variant_id}
    candidates = sorted(observed_candidates | variant_candidates)
    pairwise: list[dict[str, object]] = []
    for candidate_id in candidates:
        candidate_blocks = [
            item
            for item in block_summaries
            if item.get("candidate_variant_id") == candidate_id
        ]
        deltas = [
            float(item["directional_delta"])
            for item in candidate_blocks
            if isinstance(item.get("directional_delta"), (int, float))
        ]
        mean = sum(deltas) / len(deltas) if deltas else None
        stddev = _sample_stddev(deltas, mean=mean) if mean is not None else None
        stderr = stddev / math.sqrt(len(deltas)) if stddev is not None and deltas else None
        ci = _confidence_interval(mean, stderr)
        z_score = mean / stderr if mean is not None and stderr and stderr > 0 else None
        block_deltas = [
            {
                "block_id": item.get("block_id"),
                "lane_id": item.get("lane_id"),
                "baseline_run_id": item.get("baseline_run_id"),
                "candidate_run_id": item.get("candidate_run_id"),
                "baseline_metric": item.get("baseline_metric"),
                "candidate_metric": item.get("candidate_metric"),
                "directional_delta": item.get("directional_delta"),
                "status": item.get("comparison_status"),
            }
            for item in candidate_blocks
            if isinstance(item.get("directional_delta"), (int, float))
        ]
        pairwise.append(
            {
                "baseline_variant_id": baseline_variant_id,
                "candidate_variant_id": candidate_id,
                "scheduled_blocks": len(candidate_blocks),
                "paired_blocks": len(deltas),
                "mean_directional_delta": round(mean, 6) if mean is not None else None,
                "delta_stddev": round(stddev, 6) if stddev is not None else None,
                "delta_stderr": round(stderr, 6) if stderr is not None else None,
                "delta_ci95": ci,
                "wins": sum(1 for value in deltas if value > 0),
                "losses": sum(1 for value in deltas if value < 0),
                "ties": sum(1 for value in deltas if value == 0),
                "confidence": _comparison_confidence_label(z_score),
                "status": _suite_pairwise_status(mean, ci, len(deltas)),
                "block_deltas": block_deltas,
            }
        )
    return pairwise


def _schedule_report_lane_summaries(pairwise: list[dict[str, object]]) -> list[dict[str, object]]:
    lanes: dict[tuple[str, str], dict[str, object]] = {}
    for comparison in pairwise:
        candidate_id = str(comparison.get("candidate_variant_id") or "")
        block_deltas = comparison.get("block_deltas")
        if not isinstance(block_deltas, list):
            continue
        for delta in block_deltas:
            if not isinstance(delta, dict) or not isinstance(delta.get("directional_delta"), (int, float)):
                continue
            lane_id = str(delta.get("lane_id") or "")
            key = (candidate_id, lane_id)
            lane = lanes.setdefault(
                key,
                {
                    "candidate_variant_id": candidate_id,
                    "lane_id": lane_id,
                    "paired_blocks": 0,
                    "wins": 0,
                    "losses": 0,
                    "ties": 0,
                    "_deltas": [],
                },
            )
            value = float(delta["directional_delta"])
            lane["paired_blocks"] = int(lane["paired_blocks"]) + 1
            if value > 0:
                lane["wins"] = int(lane["wins"]) + 1
            elif value < 0:
                lane["losses"] = int(lane["losses"]) + 1
            else:
                lane["ties"] = int(lane["ties"]) + 1
            deltas = lane["_deltas"]
            if isinstance(deltas, list):
                deltas.append(value)
    summaries: list[dict[str, object]] = []
    for lane in lanes.values():
        deltas = [float(value) for value in lane.pop("_deltas", []) if isinstance(value, (int, float))]
        mean = sum(deltas) / len(deltas) if deltas else None
        summaries.append(
            {
                "candidate_variant_id": lane["candidate_variant_id"],
                "lane_id": lane["lane_id"],
                "paired_blocks": lane["paired_blocks"],
                "mean_directional_delta": round(mean, 6) if mean is not None else None,
                "wins": lane["wins"],
                "losses": lane["losses"],
                "ties": lane["ties"],
                "status": _schedule_report_delta_status(mean),
            }
        )
    return sorted(
        summaries,
        key=lambda item: (
            str(item.get("candidate_variant_id") or ""),
            str(item.get("lane_id") or ""),
        ),
    )


def _schedule_report_winner(pairwise: list[dict[str, object]]) -> str | None:
    scored = [
        item
        for item in pairwise
        if isinstance(item.get("mean_directional_delta"), (int, float))
        and int(item.get("paired_blocks") or 0) > 0
    ]
    if not scored:
        return None
    ranked_status = {
        "beats-baseline": 4,
        "candidate-ahead": 3,
        "tied": 2,
        "candidate-behind": 1,
        "trails-baseline": 0,
    }
    winner = max(
        scored,
        key=lambda item: (
            ranked_status.get(str(item.get("status") or ""), -1),
            float(item.get("mean_directional_delta") or 0.0),
            int(item.get("wins") or 0),
        ),
    )
    if float(winner.get("mean_directional_delta") or 0.0) <= 0:
        return None
    return str(winner["candidate_variant_id"])


def _schedule_report_summary(
    block_summaries: list[dict[str, object]],
    pairwise: list[dict[str, object]],
    *,
    min_completed_blocks_ratio: float,
) -> dict[str, object]:
    block_count = len(block_summaries)
    complete_blocks = sum(1 for item in block_summaries if item.get("block_status") == "complete")
    partial_blocks = sum(1 for item in block_summaries if item.get("block_status") == "partial")
    no_outcome_blocks = sum(1 for item in block_summaries if item.get("block_status") == "no-outcomes")
    completed_ratio = round(complete_blocks / block_count, 6) if block_count else 0.0
    return {
        "block_count": block_count,
        "complete_blocks": complete_blocks,
        "partial_blocks": partial_blocks,
        "no_outcome_blocks": no_outcome_blocks,
        "completed_ratio": completed_ratio,
        "required_completed_ratio": min_completed_blocks_ratio,
        "ready": bool(block_count and completed_ratio >= min_completed_blocks_ratio),
        "paired_comparisons": sum(int(item.get("paired_blocks") or 0) for item in pairwise),
        "beats_baseline": sum(1 for item in pairwise if item.get("status") == "beats-baseline"),
        "trails_baseline": sum(1 for item in pairwise if item.get("status") == "trails-baseline"),
        "inconclusive": sum(
            1
            for item in pairwise
            if item.get("status") in {"candidate-ahead", "candidate-behind", "tied"}
        ),
        "insufficient_data": sum(1 for item in pairwise if item.get("status") == "insufficient-data"),
    }


def _schedule_report_status(summary: Mapping[str, object]) -> str:
    block_count = int(summary.get("block_count") or 0)
    complete_blocks = int(summary.get("complete_blocks") or 0)
    if block_count == 0:
        return "no-blocks"
    if complete_blocks == 0:
        return "no-outcomes"
    if not summary.get("ready"):
        return "partial"
    return "complete"


def _schedule_report_recommendations(
    summary: Mapping[str, object],
    pairwise: list[dict[str, object]],
    *,
    baseline_variant_id: str,
    winner_variant_id: str | None,
) -> list[str]:
    if int(summary.get("block_count") or 0) == 0:
        return ["Run a paired agent-schedule batch before requesting schedule evidence."]
    recommendations: list[str] = []
    if not summary.get("ready"):
        missing = int(summary.get("block_count") or 0) - int(summary.get("complete_blocks") or 0)
        recommendations.append(
            f"Log metadata-only outcomes for {missing} incomplete schedule block(s), then rerun agent-schedule-report."
        )
    strong = [
        str(item["candidate_variant_id"])
        for item in pairwise
        if item.get("status") == "beats-baseline"
    ]
    ahead = [
        str(item["candidate_variant_id"])
        for item in pairwise
        if item.get("status") == "candidate-ahead"
    ]
    if strong:
        recommendations.append(
            f"Review promotion or rollout evidence for candidate(s) beating baseline {baseline_variant_id}: {', '.join(strong)}."
        )
    elif ahead:
        recommendations.append(
            f"Candidate(s) ahead without strong interval evidence: {', '.join(ahead)}. Continue paired sampling before promotion."
        )
    elif int(summary.get("paired_comparisons") or 0):
        recommendations.append(
            f"No candidate has beaten baseline {baseline_variant_id}; keep the baseline or schedule another powered batch."
        )
    if winner_variant_id:
        recommendations.append(f"Current paired schedule winner is {winner_variant_id}.")
    if not recommendations:
        recommendations.append("No paired schedule evidence is ready yet.")
    return recommendations


def _leaderboard_evidence_records(
    vault: Path,
    root: Path,
    experiment_slug: str,
) -> dict[str, dict[str, object] | None]:
    budget_reports = _budget_reports_for_experiment(vault, experiment_slug)
    return {
        "comparison": _latest_schema_record(root, "comparisons", AGENT_COMPARISON_SCHEMA),
        "suite_report": _latest_schema_record(root, "suite-reports", AGENT_SUITE_REPORT_SCHEMA),
        "arena_report": _latest_schema_record(root, "arena-reports", AGENT_ARENA_REPORT_SCHEMA),
        "judge_report": _latest_schema_record(root, "judge-panel-reports", AGENT_JUDGE_PANEL_REPORT_SCHEMA),
        "schedule": _latest_schema_record(root, "schedules", AGENT_SCHEDULE_SCHEMA),
        "schedule_report": _latest_schema_record(root, "schedule-reports", AGENT_SCHEDULE_REPORT_SCHEMA),
        "allocation": _latest_schema_record(root, "allocations", AGENT_ALLOCATION_SCHEMA),
        "route": _latest_schema_record(root, "routes", AGENT_ROUTE_SCHEMA),
        "promotion": _latest_schema_record(root, "promotions", AGENT_PROMOTION_SCHEMA),
        "decision": _latest_schema_record(root, "decisions", AGENT_DECISION_SCHEMA),
        "readiness": _latest_schema_record(root, "readiness", AGENT_READINESS_SCHEMA),
        "power": _latest_schema_record(root, "power", AGENT_POWER_SCHEMA),
        "budget": budget_reports[-1] if budget_reports else None,
    }


def _leaderboard_source_artifacts(
    records: Mapping[str, Mapping[str, object] | None],
) -> dict[str, object]:
    artifact_specs = {
        "comparison": ("comparison_id", None, "winner_variant_id"),
        "suite_report": ("report_id", None, "winner_variant_id"),
        "arena_report": ("report_id", "report_status", "winner_variant_id"),
        "judge_report": ("report_id", "report_status", "winner_variant_id"),
        "schedule": ("schedule_id", "schedule_status", None),
        "schedule_report": ("report_id", "report_status", "winner_variant_id"),
        "allocation": ("allocation_id", "strategy", "winner_variant_id"),
        "route": ("route_id", None, None),
        "promotion": ("promotion_id", "promotion_status", "candidate_variant_id"),
        "decision": ("decision_id", "decision_status", "candidate_variant_id"),
        "readiness": ("readiness_id", "readiness_status", None),
        "power": ("power_id", "power_status", None),
        "budget": ("budget_id", "budget_status", None),
    }
    refs: dict[str, object] = {}
    for name, record in records.items():
        if not isinstance(record, Mapping):
            continue
        id_key, status_key, winner_key = artifact_specs[name]
        extra: dict[str, object] = {}
        if name == "budget":
            extra["over_budget"] = bool(record.get("over_budget"))
        if name == "route":
            summary = record.get("summary") if isinstance(record.get("summary"), dict) else {}
            extra["recommended_routes"] = int(summary.get("recommended_routes") or 0)
        refs[name] = _memory_report_ref(
            record,
            id_key=id_key,
            status_key=status_key,
            winner_key=winner_key,
            extra=extra,
        )
    return refs


def _leaderboard_rows(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    records: Mapping[str, Mapping[str, object] | None],
    *,
    baseline_variant_id: str,
    min_samples: int,
) -> list[dict[str, object]]:
    summary_by_variant = {
        str(item["variant_id"]): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    metric_ranks = _leaderboard_metric_ranks(spec, summaries, min_samples=min_samples)
    comparison = records.get("comparison")
    suite_report = records.get("suite_report")
    arena_report = records.get("arena_report")
    judge_report = records.get("judge_report")
    schedule_report = records.get("schedule_report")
    allocation = records.get("allocation")
    route = records.get("route")
    promotion = records.get("promotion")
    decision = records.get("decision")
    rows: list[dict[str, object]] = []
    for variant in spec.variants:
        summary = summary_by_variant.get(variant.id, {})
        usage = summary.get("usage") if isinstance(summary.get("usage"), dict) else {}
        metric_points = metric_ranks.get(variant.id, 0.0)
        comparison_evidence = _leaderboard_pairwise_evidence(
            comparison,
            variant.id,
            baseline_variant_id=baseline_variant_id,
            paired_count_key=None,
        )
        suite_evidence = _leaderboard_pairwise_evidence(
            suite_report,
            variant.id,
            baseline_variant_id=baseline_variant_id,
            paired_count_key="paired_cases",
        )
        arena_evidence = _leaderboard_arena_evidence(arena_report, variant.id)
        judge_evidence = _leaderboard_judge_evidence(judge_report, variant.id)
        schedule_evidence = _leaderboard_pairwise_evidence(
            schedule_report,
            variant.id,
            baseline_variant_id=baseline_variant_id,
            paired_count_key="paired_blocks",
        )
        allocation_evidence = _leaderboard_allocation_evidence(allocation, variant.id)
        route_evidence = _leaderboard_route_evidence(route, variant.id)
        promotion_evidence = _leaderboard_promotion_evidence(promotion, variant.id)
        decision_evidence = _leaderboard_decision_evidence(decision, variant.id)
        frontier_points = _leaderboard_frontier_points(
            variant.id,
            comparison=comparison,
            suite_report=suite_report,
        )
        evidence_score = round(
            metric_points
            + float(comparison_evidence["points"])
            + float(suite_evidence["points"])
            + float(arena_evidence["points"])
            + float(judge_evidence["points"])
            + float(schedule_evidence["points"])
            + float(allocation_evidence["points"])
            + float(route_evidence["points"])
            + float(promotion_evidence["points"])
            + float(decision_evidence["points"])
            + frontier_points,
            6,
        )
        row = {
            "rank": 0,
            "variant_id": variant.id,
            "provider": variant.provider,
            "model": variant.model,
            "adapter": variant.adapter,
            "current_weight": round(variant.weight, 6),
            "primary_metric_count": int(summary.get("primary_metric_count") or 0),
            "primary_metric_mean": summary.get("primary_metric_mean"),
            "primary_metric_stderr": summary.get("primary_metric_stderr"),
            "success_rate": summary.get("success_rate"),
            "trials": int(summary.get("trials") or 0),
            "failures": int(summary.get("failures") or 0),
            "usage": usage,
            "metric_rank_points": round(metric_points, 6),
            "evidence_score": evidence_score,
            "evidence": {
                "comparison": comparison_evidence,
                "suite": suite_evidence,
                "arena": arena_evidence,
                "judge": judge_evidence,
                "schedule": schedule_evidence,
                "allocation": allocation_evidence,
                "route": route_evidence,
                "promotion": promotion_evidence,
                "decision": decision_evidence,
                "pareto_frontier_points": frontier_points,
            },
            "reasons": _leaderboard_row_reasons(
                metric_points=metric_points,
                comparison=comparison_evidence,
                suite=suite_evidence,
                arena=arena_evidence,
                judge=judge_evidence,
                schedule=schedule_evidence,
                allocation=allocation_evidence,
                route=route_evidence,
                promotion=promotion_evidence,
                decision=decision_evidence,
                frontier_points=frontier_points,
            ),
        }
        rows.append(row)
    rows.sort(
        key=lambda item: (
            -float(item.get("evidence_score") or 0.0),
            -int(item.get("primary_metric_count") or 0),
            str(item.get("variant_id") or ""),
        )
    )
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return rows


def _leaderboard_metric_ranks(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    *,
    min_samples: int,
) -> dict[str, float]:
    measured = [
        item
        for item in summaries
        if int(item.get("primary_metric_count") or 0) >= min_samples
        and isinstance(item.get("primary_metric_mean"), (int, float))
    ]
    reverse = spec.primary_metric.direction == "maximize"
    measured.sort(
        key=lambda item: float(item.get("primary_metric_mean") or 0.0),
        reverse=reverse,
    )
    total = len(measured)
    return {
        str(item["variant_id"]): float(total - index)
        for index, item in enumerate(measured)
        if isinstance(item.get("variant_id"), str)
    }


def _leaderboard_pairwise_evidence(
    record: Mapping[str, object] | None,
    variant_id: str,
    *,
    baseline_variant_id: str,
    paired_count_key: str | None,
) -> dict[str, object]:
    if not isinstance(record, Mapping):
        return {"status": "missing", "points": 0.0}
    if variant_id == baseline_variant_id:
        return {
            "status": "baseline",
            "points": _leaderboard_baseline_points(record, baseline_variant_id=baseline_variant_id),
        }
    pairwise = record.get("pairwise") if isinstance(record.get("pairwise"), list) else []
    for item in pairwise:
        if not isinstance(item, dict) or item.get("candidate_variant_id") != variant_id:
            continue
        status = str(item.get("status") or "unknown")
        mean = item.get("mean_directional_delta")
        count = (
            int(item.get(paired_count_key) or 0)
            if paired_count_key
            else min(
                int(item.get("baseline_samples") or 0),
                int(item.get("candidate_samples") or 0),
            )
        )
        return {
            "status": status,
            "points": _leaderboard_status_points(status),
            "mean_directional_delta": round(float(mean), 6) if isinstance(mean, (int, float)) else None,
            "paired_count": count,
            "confidence": item.get("confidence"),
        }
    return {"status": "missing-candidate", "points": 0.0}


def _leaderboard_baseline_points(
    record: Mapping[str, object],
    *,
    baseline_variant_id: str,
) -> float:
    pairwise = record.get("pairwise") if isinstance(record.get("pairwise"), list) else []
    statuses = [
        str(item.get("status") or "")
        for item in pairwise
        if isinstance(item, dict) and item.get("baseline_variant_id") == baseline_variant_id
    ]
    if statuses and all(status in {"trails-baseline", "candidate-behind"} for status in statuses):
        return 1.0
    if statuses and any(status == "beats-baseline" for status in statuses):
        return -1.0
    return 0.0


def _leaderboard_status_points(status: str) -> float:
    return {
        "beats-baseline": 3.0,
        "candidate-ahead": 1.0,
        "tied": 0.0,
        "candidate-behind": -1.0,
        "trails-baseline": -3.0,
        "insufficient-data": 0.0,
    }.get(status, 0.0)


def _leaderboard_arena_evidence(
    arena_report: Mapping[str, object] | None,
    variant_id: str,
) -> dict[str, object]:
    if not isinstance(arena_report, Mapping):
        return {"status": "missing", "points": 0.0}
    summaries = (
        arena_report.get("variant_summaries")
        if isinstance(arena_report.get("variant_summaries"), list)
        else []
    )
    variant_count = max(1, len([item for item in summaries if isinstance(item, dict)]))
    for item in summaries:
        if not isinstance(item, dict) or item.get("variant_id") != variant_id:
            continue
        rank = int(item.get("rank") or variant_count)
        completed = int(item.get("completed_matches") or 0)
        win_rate = item.get("win_rate")
        champion_bonus = 1.5 if arena_report.get("winner_variant_id") == variant_id else 0.0
        rank_points = max(0.0, (variant_count - rank + 1) / variant_count)
        win_points = float(win_rate) if isinstance(win_rate, (int, float)) else 0.0
        return {
            "status": "champion" if champion_bonus else "ranked",
            "rank": rank,
            "completed_matches": completed,
            "wins": int(item.get("wins") or 0),
            "losses": int(item.get("losses") or 0),
            "ties": int(item.get("ties") or 0),
            "win_rate": round(win_points, 6) if completed else None,
            "points": round(champion_bonus + rank_points + win_points, 6),
        }
    return {"status": "missing-variant", "points": 0.0}


def _leaderboard_judge_evidence(
    judge_report: Mapping[str, object] | None,
    variant_id: str,
) -> dict[str, object]:
    if not isinstance(judge_report, Mapping):
        return {"status": "missing", "points": 0.0}
    summaries = (
        judge_report.get("variant_summaries")
        if isinstance(judge_report.get("variant_summaries"), list)
        else []
    )
    variant_count = max(1, len([item for item in summaries if isinstance(item, dict)]))
    for item in summaries:
        if not isinstance(item, dict) or item.get("variant_id") != variant_id:
            continue
        rank = int(item.get("rank") or variant_count)
        judged = int(item.get("judged_target_count") or 0)
        if judged <= 0:
            return {
                "status": "no-judgements",
                "rank": rank,
                "judged_target_count": judged,
                "score_mean": item.get("score_mean"),
                "points": 0.0,
            }
        champion_bonus = 1.5 if judge_report.get("winner_variant_id") == variant_id else 0.0
        rank_points = max(0.0, (variant_count - rank + 1) / variant_count)
        coverage_points = min(1.0, judged / max(1, int(item.get("target_count") or judged or 1)))
        return {
            "status": "winner" if champion_bonus else "ranked",
            "rank": rank,
            "judged_target_count": judged,
            "score_mean": item.get("score_mean"),
            "points": round(champion_bonus + rank_points + coverage_points, 6),
        }
    return {"status": "missing-variant", "points": 0.0}


def _leaderboard_allocation_evidence(
    allocation: Mapping[str, object] | None,
    variant_id: str,
) -> dict[str, object]:
    if not isinstance(allocation, Mapping):
        return {"status": "missing", "points": 0.0}
    allocations = allocation.get("allocations") if isinstance(allocation.get("allocations"), list) else []
    for item in allocations:
        if not isinstance(item, dict) or item.get("variant_id") != variant_id:
            continue
        share = item.get("recommended_share")
        share_number = float(share) if isinstance(share, (int, float)) else 0.0
        winner_bonus = 1.0 if allocation.get("winner_variant_id") == variant_id else 0.0
        return {
            "status": "winner" if allocation.get("winner_variant_id") == variant_id else "allocated",
            "recommended_share": round(share_number, 6),
            "reason": item.get("reason"),
            "points": round(winner_bonus + share_number, 6),
        }
    return {"status": "missing-variant", "points": 0.0}


def _leaderboard_route_evidence(
    route: Mapping[str, object] | None,
    variant_id: str,
) -> dict[str, object]:
    if not isinstance(route, Mapping):
        return {"status": "missing", "points": 0.0, "lane_wins": 0}
    lanes = route.get("lane_policies") if isinstance(route.get("lane_policies"), list) else []
    lane_wins = [
        str(lane.get("lane_id") or "")
        for lane in lanes
        if isinstance(lane, dict) and lane.get("winner_variant_id") == variant_id
    ]
    return {
        "status": "lane-winner" if lane_wins else "no-lane-wins",
        "lane_wins": len(lane_wins),
        "lanes": lane_wins,
        "points": round(0.5 * len(lane_wins), 6),
    }


def _leaderboard_promotion_evidence(
    promotion: Mapping[str, object] | None,
    variant_id: str,
) -> dict[str, object]:
    if not isinstance(promotion, Mapping):
        return {"status": "missing", "points": 0.0}
    candidate = promotion.get("candidate_variant_id")
    status = str(promotion.get("promotion_status") or "")
    if candidate == variant_id and promotion.get("ready") is True:
        points = 3.0
    elif candidate == variant_id and status in {"collect-more-data", "hold"}:
        points = 0.5
    elif promotion.get("champion_variant_id") == variant_id and status == "keep-champion":
        points = 1.0
    else:
        points = 0.0
    return {
        "status": status or "unknown",
        "candidate": candidate == variant_id,
        "ready": bool(promotion.get("ready")),
        "points": points,
    }


def _leaderboard_decision_evidence(
    decision: Mapping[str, object] | None,
    variant_id: str,
) -> dict[str, object]:
    if not isinstance(decision, Mapping):
        return {"status": "missing", "points": 0.0}
    candidate = decision.get("candidate_variant_id")
    baseline = decision.get("baseline_variant_id")
    action = str(decision.get("decision") or "")
    status = str(decision.get("decision_status") or "")
    if candidate == variant_id and action == "stop-promote":
        points = 3.0
    elif candidate == variant_id and action == "continue":
        points = 0.5
    elif baseline == variant_id and action == "stop-baseline":
        points = 1.5
    else:
        points = 0.0
    summary = decision.get("summary") if isinstance(decision.get("summary"), Mapping) else {}
    return {
        "status": status or action or "unknown",
        "decision": action,
        "candidate": candidate == variant_id,
        "baseline": baseline == variant_id,
        "confidence": summary.get("confidence"),
        "directional_delta": summary.get("directional_delta"),
        "points": points,
    }


def _leaderboard_frontier_points(
    variant_id: str,
    *,
    comparison: Mapping[str, object] | None,
    suite_report: Mapping[str, object] | None,
) -> float:
    points = 0.0
    for record in (comparison, suite_report):
        if not isinstance(record, Mapping):
            continue
        frontier = record.get("efficiency_frontier") if isinstance(record.get("efficiency_frontier"), list) else []
        if any(isinstance(item, dict) and item.get("variant_id") == variant_id for item in frontier):
            points += 0.75
    return round(points, 6)


def _leaderboard_row_reasons(
    *,
    metric_points: float,
    comparison: Mapping[str, object],
    suite: Mapping[str, object],
    arena: Mapping[str, object],
    judge: Mapping[str, object],
    schedule: Mapping[str, object],
    allocation: Mapping[str, object],
    route: Mapping[str, object],
    promotion: Mapping[str, object],
    decision: Mapping[str, object],
    frontier_points: float,
) -> list[str]:
    reasons: list[str] = []
    if metric_points:
        reasons.append("primary-metric-ranked")
    for label, evidence in (("comparison", comparison), ("suite", suite), ("schedule", schedule)):
        status = str(evidence.get("status") or "")
        if status in {"beats-baseline", "candidate-ahead", "trails-baseline", "candidate-behind", "baseline"}:
            reasons.append(f"{label}:{status}")
    if arena.get("status") == "champion":
        reasons.append("arena:champion")
    elif int(arena.get("wins") or 0):
        reasons.append(f"arena:{int(arena.get('wins') or 0)}-wins")
    if judge.get("status") == "winner":
        reasons.append("judge:winner")
    elif int(judge.get("judged_target_count") or 0):
        reasons.append("judge:ranked")
    if allocation.get("status") == "winner":
        reasons.append("allocation:winner")
    lane_wins = int(route.get("lane_wins") or 0)
    if lane_wins:
        reasons.append(f"route:{lane_wins}-lane-wins")
    if promotion.get("ready") is True:
        reasons.append("promotion:ready")
    if decision.get("decision") in {"stop-promote", "stop-baseline"}:
        reasons.append(f"decision:{decision.get('decision')}")
    if frontier_points:
        reasons.append("pareto-frontier")
    return reasons


def _leaderboard_winner(rows: list[dict[str, object]]) -> str | None:
    if not rows:
        return None
    top = rows[0]
    if float(top.get("evidence_score") or 0.0) <= 0:
        return None
    return str(top["variant_id"])


def _leaderboard_summary(
    rows: list[dict[str, object]],
    *,
    outcomes: list[dict[str, object]],
    source_artifacts: Mapping[str, object],
    min_samples: int,
) -> dict[str, object]:
    measured = [row for row in rows if int(row.get("primary_metric_count") or 0) > 0]
    under_sampled = [
        str(row["variant_id"])
        for row in rows
        if int(row.get("primary_metric_count") or 0) < min_samples
    ]
    top_score = float(rows[0].get("evidence_score") or 0.0) if rows else 0.0
    return {
        "variant_count": len(rows),
        "outcome_count": len(outcomes),
        "measured_variants": len(measured),
        "under_sampled_variants": under_sampled,
        "min_samples_per_variant": min_samples,
        "evidence_sources": len(source_artifacts),
        "top_score": round(top_score, 6),
        "winner_variant_id": _leaderboard_winner(rows),
    }


def _leaderboard_status(summary: Mapping[str, object]) -> str:
    if int(summary.get("outcome_count") or 0) == 0:
        return "no-outcomes"
    if int(summary.get("evidence_sources") or 0) <= 1:
        return "needs-evidence"
    if summary.get("under_sampled_variants"):
        return "needs-samples"
    if summary.get("winner_variant_id"):
        return "ready"
    return "inconclusive"


def _leaderboard_recommendations(
    summary: Mapping[str, object],
    *,
    source_artifacts: Mapping[str, object],
    baseline_variant_id: str,
    winner_variant_id: str | None,
) -> list[str]:
    recommendations: list[str] = []
    if int(summary.get("outcome_count") or 0) == 0:
        return ["Run agent-matrix or agent-suite, then ingest metadata-only outcomes before ranking variants."]
    missing = summary.get("under_sampled_variants")
    if isinstance(missing, list) and missing:
        recommendations.append(
            "Collect at least "
            f"{int(summary.get('min_samples_per_variant') or 0)} primary-metric sample(s) for: "
            f"{', '.join(str(item) for item in missing)}."
        )
    if "comparison" not in source_artifacts:
        recommendations.append("Run agent-compare so the leaderboard includes pairwise baseline evidence.")
    if "suite_report" not in source_artifacts:
        recommendations.append("Run agent-suite-report for paired case evidence before promotion.")
    if "schedule" in source_artifacts and "schedule_report" not in source_artifacts:
        recommendations.append("Run agent-schedule-report to fold scheduled paired blocks into the leaderboard.")
    if "route" not in source_artifacts:
        recommendations.append("Run agent-route so lane-specific strengths are visible in the leaderboard.")
    if winner_variant_id:
        if "promotion" not in source_artifacts:
            recommendations.append(
                f"Run agent-promote with champion {baseline_variant_id} before changing weights toward {winner_variant_id}."
            )
        else:
            recommendations.append(f"Review promotion and rollout controls for leaderboard winner {winner_variant_id}.")
    if not recommendations:
        recommendations.append("Leaderboard evidence is current; use it as the operator decision surface for the next loop.")
    return recommendations


def _config_source(value: str) -> str:
    source = _safe_label(str(value or "auto"))
    allowed = {"auto", "promotion", "leaderboard", "allocation", "route", "improvement"}
    if source not in allowed:
        raise ValueError("config source must be auto, promotion, leaderboard, allocation, route, or improvement")
    return source


def _config_source_records(
    vault: Path,
    root: Path,
    experiment_slug: str,
) -> dict[str, dict[str, object] | None]:
    del vault, experiment_slug
    return {
        "promotion": _latest_schema_record(root, "promotions", AGENT_PROMOTION_SCHEMA),
        "leaderboard": _latest_schema_record(root, "leaderboards", AGENT_LEADERBOARD_SCHEMA),
        "allocation": _latest_schema_record(root, "allocations", AGENT_ALLOCATION_SCHEMA),
        "route": _latest_schema_record(root, "routes", AGENT_ROUTE_SCHEMA),
        "improvement": _latest_schema_record(root, "improvements", AGENT_IMPROVEMENT_SCHEMA),
    }


def _select_config_proposal(
    spec: ExperimentSpec,
    records: Mapping[str, Mapping[str, object] | None],
    *,
    source: str,
    exploration_floor: float,
    max_share: float,
) -> dict[str, object]:
    order = (
        ("promotion", "ready-promotion"),
        ("leaderboard", "leaderboard-evidence"),
        ("allocation", "adaptive-allocation"),
        ("route", "lane-routing"),
        ("improvement", "improvement-loop"),
    )
    if source != "auto":
        order = tuple(item for item in order if item[0] == source)
    for name, reason in order:
        record = records.get(name)
        if not isinstance(record, Mapping):
            continue
        proposal = _config_proposal_from_record(
            spec,
            name,
            record,
            reason=reason,
            exploration_floor=exploration_floor,
            max_share=max_share,
            explicit=source != "auto",
        )
        if proposal is not None:
            return proposal
    fallback = spec.as_dict()
    fallback["config_policy"] = "no-change"
    return {
        "source": source,
        "reason": "no-config-producing-artifact",
        "artifact": None,
        "proposed_config": fallback,
        "ready": False,
    }


def _config_proposal_from_record(
    spec: ExperimentSpec,
    source: str,
    record: Mapping[str, object],
    *,
    reason: str,
    exploration_floor: float,
    max_share: float,
    explicit: bool,
) -> dict[str, object] | None:
    if source == "promotion":
        if record.get("ready") is not True and not explicit:
            return None
        config = record.get("candidate_config")
        id_key = "promotion_id"
        ready = record.get("ready") is True
    elif source == "leaderboard":
        if record.get("winner_variant_id") is None and not explicit:
            return None
        config = _config_from_leaderboard(
            spec,
            record,
            exploration_floor=exploration_floor,
            max_share=max_share,
        )
        id_key = "leaderboard_id"
        ready = record.get("winner_variant_id") is not None
    elif source == "allocation":
        config = record.get("next_config")
        id_key = "allocation_id"
        ready = record.get("winner_variant_id") is not None
    elif source == "route":
        config = record.get("next_config")
        id_key = "route_id"
        ready = bool((record.get("summary") if isinstance(record.get("summary"), dict) else {}).get("recommended_routes"))
    elif source == "improvement":
        config = record.get("next_config")
        id_key = "loop_id"
        ready = record.get("winner_variant_id") is not None
    else:
        return None
    if not isinstance(config, Mapping):
        return None
    return {
        "source": source,
        "reason": reason,
        "artifact": _config_artifact_ref(record, id_key=id_key),
        "proposed_config": _sanitize_proposed_config(config),
        "ready": bool(ready),
    }


def _config_artifact_ref(record: Mapping[str, object], *, id_key: str) -> dict[str, object]:
    ref = {
        "artifact_id": _safe_text_label(str(record.get(id_key) or ""), field=id_key, max_length=180),
        "generated_at": _safe_text_label(str(record.get("generated_at") or ""), field="generated_at", max_length=80),
    }
    for key in (
        "promotion_status",
        "leaderboard_status",
        "strategy",
        "winner_variant_id",
        "candidate_variant_id",
    ):
        if record.get(key) is not None:
            ref[key] = _safe_text_label(str(record.get(key)), field=key, max_length=180)
    return ref


def _sanitize_proposed_config(config: Mapping[str, object]) -> dict[str, object]:
    spec = ExperimentSpec.from_mapping(config)
    sanitized = spec.as_dict()
    for key in (
        "allocation_policy",
        "improvement_policy",
        "promotion_policy",
        "promoted_variant_id",
        "lane_routing_policy",
        "leaderboard_policy",
        "config_policy",
    ):
        if key in config:
            value = config[key]
            sanitized[key] = _sanitize_config_extension(value)
    return sanitized


def _sanitize_config_extension(value: object) -> object:
    if isinstance(value, Mapping):
        return {
            _safe_text_label(str(key), field="config extension key", max_length=120): _sanitize_config_extension(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_sanitize_config_extension(item) for item in value]
    if isinstance(value, str):
        return _safe_text_label(value, field="config extension value", max_length=240)
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("config extension numbers must be finite")
        return round(value, 6)
    return _safe_text_label(str(value), field="config extension value", max_length=240)


def _config_from_leaderboard(
    spec: ExperimentSpec,
    leaderboard: Mapping[str, object],
    *,
    exploration_floor: float,
    max_share: float,
) -> dict[str, object]:
    rows = leaderboard.get("leaderboard") if isinstance(leaderboard.get("leaderboard"), list) else []
    score_by_variant = {
        str(row.get("variant_id")): max(0.0, float(row.get("evidence_score") or 0.0))
        for row in rows
        if isinstance(row, dict) and isinstance(row.get("variant_id"), str)
    }
    variant_count = max(len(spec.variants), 1)
    floor = min(exploration_floor, 1.0 / variant_count)
    cap = max(max_share, floor, 1.0 / variant_count)
    total_floor = floor * variant_count
    exploit_pool = max(0.0, 1.0 - total_floor)
    total_score = sum(score_by_variant.get(variant.id, 0.0) for variant in spec.variants)
    if total_score <= 0:
        shares = {variant.id: 1.0 / variant_count for variant in spec.variants}
    else:
        shares = {
            variant.id: floor + exploit_pool * (score_by_variant.get(variant.id, 0.0) / total_score)
            for variant in spec.variants
        }
    capped = _cap_config_shares([shares[variant.id] for variant in spec.variants], cap=cap)
    variants = []
    for variant, share in zip(spec.variants, capped):
        payload = variant.as_dict()
        payload["weight"] = round(max(share, 0.000001), 6)
        variants.append(payload)
    config = spec.as_dict()
    config["variants"] = variants
    config["traffic_salt"] = f"{spec.traffic_salt}:leaderboard:{leaderboard.get('leaderboard_id') or 'latest'}"
    config["allocation_policy"] = "leaderboard-evidence"
    config["leaderboard_policy"] = {
        "leaderboard_id": leaderboard.get("leaderboard_id"),
        "winner_variant_id": leaderboard.get("winner_variant_id"),
        "exploration_floor": floor,
        "max_share": cap,
    }
    return _sanitize_proposed_config(config)


def _cap_config_shares(shares: list[float], *, cap: float) -> list[float]:
    if not shares:
        return []
    capped = [min(max(share, 0.0), cap) for share in shares]
    for _ in range(len(capped) + 1):
        total = sum(capped)
        if total <= 0:
            return [round(1.0 / len(capped), 6) for _item in capped]
        if abs(total - 1.0) <= 0.000001:
            break
        if total < 1.0:
            receivers = [index for index, share in enumerate(capped) if share < cap - 0.000001]
            if not receivers:
                break
            missing = 1.0 - total
            room = sum(cap - capped[index] for index in receivers)
            for index in receivers:
                capped[index] += missing * ((cap - capped[index]) / room) if room else 0.0
        else:
            excess = total - 1.0
            positive = [index for index, share in enumerate(capped) if share > 0]
            room = sum(capped[index] for index in positive)
            for index in positive:
                capped[index] -= excess * (capped[index] / room) if room else 0.0
    total = sum(capped)
    normalized = [share / total for share in capped] if total > 0 else [1.0 / len(capped) for _item in capped]
    rounded = [round(value, 6) for value in normalized]
    drift = round(1.0 - sum(rounded), 6)
    if rounded and drift:
        best = max(range(len(rounded)), key=lambda index: rounded[index])
        rounded[best] = round(rounded[best] + drift, 6)
    return rounded


def _config_patch(current: Mapping[str, object], proposed: Mapping[str, object]) -> dict[str, object]:
    operations: list[dict[str, object]] = []
    keys = sorted(set(current) | set(proposed))
    for key in keys:
        if current.get(key) == proposed.get(key):
            continue
        op = "replace" if key in current else "add"
        operation = {
            "op": op,
            "path": "/" + _json_pointer_escape(key),
        }
        if key in proposed:
            operation["value"] = proposed[key]
        else:
            operation["op"] = "remove"
        operations.append(operation)
    return {
        "format": "json-patch",
        "operations": operations,
    }


def _json_pointer_escape(value: str) -> str:
    return str(value).replace("~", "~0").replace("/", "~1")


def _config_proposal_summary(
    current: Mapping[str, object],
    proposed: Mapping[str, object],
    patch: Mapping[str, object],
) -> dict[str, object]:
    operations = patch.get("operations") if isinstance(patch.get("operations"), list) else []
    current_variants = current.get("variants") if isinstance(current.get("variants"), list) else []
    proposed_variants = proposed.get("variants") if isinstance(proposed.get("variants"), list) else []
    changed_weights = _config_changed_weights(current_variants, proposed_variants)
    return {
        "operation_count": len(operations),
        "variant_count": len(proposed_variants),
        "changed_variant_weights": changed_weights,
        "changed_weight_count": len(changed_weights),
        "traffic_salt_changed": current.get("traffic_salt") != proposed.get("traffic_salt"),
    }


def _config_changed_weights(
    current_variants: list[object],
    proposed_variants: list[object],
) -> list[dict[str, object]]:
    current = {
        str(item.get("id")): item
        for item in current_variants
        if isinstance(item, dict) and item.get("id") is not None
    }
    changed: list[dict[str, object]] = []
    for item in proposed_variants:
        if not isinstance(item, dict) or item.get("id") is None:
            continue
        variant_id = str(item.get("id"))
        current_weight = (current.get(variant_id) or {}).get("weight")
        next_weight = item.get("weight")
        if current_weight != next_weight:
            changed.append(
                {
                    "variant_id": slugify(variant_id, fallback="variant"),
                    "current_weight": current_weight,
                    "proposed_weight": next_weight,
                }
            )
    return changed


def _config_proposal_status(
    proposal: Mapping[str, object],
    patch: Mapping[str, object],
) -> str:
    operations = patch.get("operations") if isinstance(patch.get("operations"), list) else []
    if not operations:
        return "no-change"
    if proposal.get("ready") is True:
        return "ready"
    return "needs-review"


def _config_proposal_recommendations(
    config_status: str,
    proposal: Mapping[str, object],
    *,
    patch: Mapping[str, object],
) -> list[str]:
    if config_status == "no-change":
        return ["No config change is proposed; collect more evidence or choose a different source."]
    operations = patch.get("operations") if isinstance(patch.get("operations"), list) else []
    recommendations = [
        f"Review the {len(operations)} JSON Patch operation(s) before using the proposed experiment config.",
        "Use the written .experiment.json file as the next run's --config-file only after operator review.",
    ]
    if proposal.get("ready") is not True:
        recommendations.append("The selected source is not fully ready, so treat this as a draft config proposal.")
    return recommendations


def _comparison_summary(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    pairwise: list[dict[str, object]],
    *,
    min_samples: int,
) -> dict[str, object]:
    counts = [int(item.get("primary_metric_count") or 0) for item in summaries]
    measured = [count for count in counts if count > 0]
    eligible = [
        str(item["variant_id"])
        for item in summaries
        if int(item.get("primary_metric_count") or 0) >= min_samples
    ]
    under_sampled = [
        str(item["variant_id"])
        for item in summaries
        if int(item.get("primary_metric_count") or 0) < min_samples
    ]
    balance_ratio = round(min(measured) / max(measured), 6) if measured else None
    return {
        "variant_count": len(spec.variants),
        "eligible_variant_count": len(eligible),
        "eligible_variants": eligible,
        "under_sampled_variants": under_sampled,
        "sample_balance_ratio": balance_ratio,
        "beats_baseline": sum(1 for item in pairwise if item.get("status") == "beats-baseline"),
        "trails_baseline": sum(1 for item in pairwise if item.get("status") == "trails-baseline"),
        "inconclusive": sum(1 for item in pairwise if item.get("status") in {"candidate-ahead", "candidate-behind", "tied"}),
        "insufficient_data": sum(1 for item in pairwise if item.get("status") == "insufficient-data"),
    }


def _comparison_recommendations(
    summaries: list[dict[str, object]],
    pairwise: list[dict[str, object]],
    *,
    baseline_variant_id: str,
    winner_variant_id: str | None,
    metric: MetricSpec,
    min_samples: int,
) -> list[str]:
    recommendations: list[str] = []
    under_sampled = [
        str(item["variant_id"])
        for item in summaries
        if int(item.get("primary_metric_count") or 0) < min_samples
    ]
    if under_sampled:
        recommendations.append(
            "Collect at least "
            f"{min_samples} {metric.name} sample(s) for under-sampled variants: "
            f"{', '.join(under_sampled)}."
        )
    strong = [
        str(item["candidate_variant_id"])
        for item in pairwise
        if item.get("status") == "beats-baseline"
    ]
    if strong:
        recommendations.append(
            f"Review promotion evidence for variant(s) beating baseline {baseline_variant_id}: "
            f"{', '.join(strong)}."
        )
    if winner_variant_id:
        recommendations.append(
            f"Current eligible winner is {winner_variant_id} on {metric.name} ({metric.direction})."
        )
    else:
        recommendations.append(
            f"No eligible winner yet; continue matrix or A/B sampling until each variant reaches {min_samples} sample(s)."
        )
    measured_counts = [
        int(item.get("primary_metric_count") or 0)
        for item in summaries
        if int(item.get("primary_metric_count") or 0) > 0
    ]
    if measured_counts and min(measured_counts) / max(measured_counts) < 0.5:
        recommendations.append(
            "Use agent-matrix for the next loop to rebalance uneven model coverage."
        )
    return recommendations


def _sample_stddev(values: list[float], *, mean: float | None) -> float | None:
    if mean is None or len(values) < 2:
        return None
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)


def _outcome_variant_id(outcome: Mapping[str, object]) -> str | None:
    variant = outcome.get("variant")
    if isinstance(variant, dict) and isinstance(variant.get("id"), str):
        return str(variant["id"])
    return None


def _winner_variant_id(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
) -> str | None:
    candidates = [
        item for item in summaries if isinstance(item.get("primary_metric_mean"), (int, float))
    ]
    if not candidates:
        return None
    if spec.primary_metric.direction == "maximize":
        winner = max(
            candidates,
            key=lambda item: (
                float(item["primary_metric_mean"]),
                float(item.get("success_rate") or 0.0),
                int(item.get("trials") or 0),
            ),
        )
    else:
        winner = min(
            candidates,
            key=lambda item: (
                float(item["primary_metric_mean"]),
                -float(item.get("success_rate") or 0.0),
                -int(item.get("trials") or 0),
            ),
        )
    return str(winner["variant_id"])


def _allocation_entries(
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    *,
    strategy: str,
    exploration_floor: float,
    max_share: float,
    min_trials: int,
    cost_penalty: float,
) -> list[dict[str, object]]:
    by_variant = {
        str(item["variant_id"]): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    total_samples = sum(int(item.get("primary_metric_count") or 0) for item in summaries)
    variant_count = len(spec.variants)
    floor_share = min(exploration_floor, 1.0 / variant_count)
    exploit_pool = max(0.0, 1.0 - floor_share * variant_count)
    current_weight_total = sum(variant.weight for variant in spec.variants)
    scored: list[dict[str, object]] = []
    for variant in spec.variants:
        summary = by_variant.get(variant.id, {})
        count = int(summary.get("primary_metric_count") or 0)
        directional = _allocation_directional_metric(spec.primary_metric, summary)
        usage = summary.get("usage") if isinstance(summary.get("usage"), dict) else {}
        cost_mean = usage.get("cost_usd_mean") if isinstance(usage, dict) else None
        reward = directional if directional is not None else 0.0
        cost_adjustment = (
            penalty_cost := float(cost_mean) * cost_penalty
            if isinstance(cost_mean, (int, float)) and math.isfinite(float(cost_mean))
            else 0.0
        )
        reward_score = reward - cost_adjustment
        exploration_bonus = _allocation_exploration_bonus(
            strategy,
            count=count,
            total_samples=total_samples,
            min_trials=min_trials,
        )
        allocation_score = reward_score + exploration_bonus
        scored.append(
            {
                "variant_id": variant.id,
                "provider": variant.provider,
                "model": variant.model,
                "current_weight": round(variant.weight, 6),
                "current_share": (
                    round(variant.weight / current_weight_total, 6)
                    if current_weight_total
                    else None
                ),
                "trials": int(summary.get("trials") or 0),
                "primary_metric_count": count,
                "primary_metric_mean": summary.get("primary_metric_mean"),
                "success_rate": summary.get("success_rate"),
                "reward_score": round(reward_score, 6),
                "exploration_bonus": round(exploration_bonus, 6),
                "allocation_score": round(allocation_score, 6),
                "under_sampled": count < min_trials,
                "reason": _allocation_reason(count=count, min_trials=min_trials, directional=directional),
            }
        )
        if isinstance(usage, dict) and usage:
            scored[-1]["usage"] = usage
        if cost_adjustment:
            scored[-1]["cost_penalty"] = round(penalty_cost, 6)

    raw_weights = _allocation_raw_weights(scored, strategy=strategy, metric=spec.primary_metric)
    shares = [
        floor_share + exploit_pool * (weight / sum(raw_weights))
        if raw_weights and sum(raw_weights) > 0
        else 1.0 / variant_count
        for weight in raw_weights
    ]
    shares = _cap_allocation_shares(shares, floor=floor_share, max_share=max_share)
    for item, share in zip(scored, shares):
        item["recommended_share"] = round(share, 6)
        item["recommended_weight"] = round(max(share, 0.000001), 6)
    scored.sort(
        key=lambda item: (
            -float(item.get("recommended_share") or 0.0),
            str(item.get("variant_id") or ""),
        )
    )
    return scored


def _allocation_directional_metric(
    metric: MetricSpec,
    summary: Mapping[str, object],
) -> float | None:
    value = summary.get("primary_metric_mean")
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return None
    number = float(value)
    return number if metric.direction == "maximize" else -number


def _allocation_exploration_bonus(
    strategy: str,
    *,
    count: int,
    total_samples: int,
    min_trials: int,
) -> float:
    missing = max(0, min_trials - count)
    if strategy == "epsilon-greedy":
        return float(missing)
    if strategy == "equalize":
        return float(missing + 1)
    denominator = max(count, 1)
    ucb = math.sqrt(2.0 * math.log(max(total_samples, 1) + 1.0) / denominator)
    return ucb + float(missing)


def _allocation_raw_weights(
    entries: list[dict[str, object]],
    *,
    strategy: str,
    metric: MetricSpec,
) -> list[float]:
    if not entries:
        return []
    if strategy == "equalize":
        return [1.0 for _item in entries]
    under_sampled = [item for item in entries if item.get("under_sampled") is True]
    if strategy == "epsilon-greedy":
        candidates = under_sampled or entries
        if metric.direction == "maximize":
            winner = max(candidates, key=lambda item: float(item.get("reward_score") or 0.0))
        else:
            winner = max(candidates, key=lambda item: float(item.get("reward_score") or 0.0))
        winner_id = winner.get("variant_id")
        return [1.0 if item.get("variant_id") == winner_id else 0.0 for item in entries]
    scores = [float(item.get("allocation_score") or 0.0) for item in entries]
    minimum = min(scores)
    shifted = [score - minimum + 0.000001 for score in scores]
    if not any(value > 0 for value in shifted):
        return [1.0 for _item in entries]
    return shifted


def _cap_allocation_shares(
    shares: list[float],
    *,
    floor: float,
    max_share: float,
) -> list[float]:
    if not shares:
        return []
    cap = max(max_share, floor, 1.0 / len(shares))
    result = [max(floor, share) for share in shares]
    for _ in range(len(result) + 1):
        surplus = 0.0
        for index, value in enumerate(result):
            if value > cap:
                surplus += value - cap
                result[index] = cap
        receivers = [
            index for index, value in enumerate(result)
            if value < cap - 0.000000001
        ]
        if surplus <= 0.000000001 or not receivers:
            break
        room = sum(cap - result[index] for index in receivers)
        if room <= 0:
            break
        for index in receivers:
            result[index] += surplus * ((cap - result[index]) / room)
    total = sum(result)
    if total <= 0:
        return [round(1.0 / len(result), 6) for _item in result]
    normalized = [value / total for value in result]
    rounded = [round(value, 6) for value in normalized]
    drift = round(1.0 - sum(rounded), 6)
    if rounded and drift:
        best_index = max(range(len(rounded)), key=lambda index: rounded[index])
        rounded[best_index] = round(rounded[best_index] + drift, 6)
    return rounded


def _allocation_reason(
    *,
    count: int,
    min_trials: int,
    directional: float | None,
) -> str:
    if count < min_trials:
        return "explore-under-sampled"
    if directional is None:
        return "explore-missing-primary-metric"
    return "exploit-measured-reward"


def _allocation_winner(allocations: list[dict[str, object]]) -> str | None:
    if not allocations:
        return None
    winner = max(
        allocations,
        key=lambda item: (
            float(item.get("recommended_share") or 0.0),
            float(item.get("reward_score") or 0.0),
        ),
    )
    return str(winner["variant_id"])


def _allocation_next_config(
    spec: ExperimentSpec,
    allocations: list[dict[str, object]],
    *,
    generated_suffix: str,
) -> dict[str, object]:
    weights = {
        str(item["variant_id"]): float(item.get("recommended_weight") or 0.000001)
        for item in allocations
    }
    variants: list[dict[str, object]] = []
    for variant in spec.variants:
        payload = variant.as_dict()
        payload["weight"] = round(weights.get(variant.id, variant.weight), 6)
        variants.append(payload)
    next_config = spec.as_dict()
    next_config["variants"] = variants
    next_config["allocation_policy"] = generated_suffix
    return next_config


def _allocation_summary(
    allocations: list[dict[str, object]],
    *,
    outcome_count: int,
) -> dict[str, object]:
    return {
        "variant_count": len(allocations),
        "outcome_count": outcome_count,
        "measured_variants": sum(
            1 for item in allocations if int(item.get("primary_metric_count") or 0) > 0
        ),
        "under_sampled_variants": sum(
            1 for item in allocations if item.get("under_sampled") is True
        ),
        "max_recommended_share": max(
            (float(item.get("recommended_share") or 0.0) for item in allocations),
            default=0.0,
        ),
        "exploration_share": round(
            sum(
                float(item.get("recommended_share") or 0.0)
                for item in allocations
                if item.get("under_sampled") is True
            ),
            6,
        ),
    }


def _allocation_recommendations(
    allocations: list[dict[str, object]],
    *,
    metric: MetricSpec,
    min_trials: int,
    strategy: str,
    cost_penalty: float,
) -> list[str]:
    if not allocations:
        return ["Create agent outcomes before allocating traffic."]
    recommendations: list[str] = [
        f"Use {strategy} allocation as the next traffic proposal for {metric.name} ({metric.direction})."
    ]
    under = [
        str(item["variant_id"])
        for item in allocations
        if item.get("under_sampled") is True
    ]
    if under:
        recommendations.append(
            "Keep exploration active until each variant has at least "
            f"{min_trials} primary-metric sample(s): {', '.join(under)}."
        )
    winner = _allocation_winner(allocations)
    if winner:
        recommendations.append(f"Highest recommended traffic share is currently {winner}.")
    if cost_penalty:
        recommendations.append("Cost penalty is active, so high-cost variants need higher reward to win traffic.")
    if any(int(item.get("primary_metric_count") or 0) == 0 for item in allocations):
        recommendations.append("Run an agent-matrix or suite wave to collect first samples for unmeasured variants.")
    return recommendations


def _allocation_strategy(value: str) -> str:
    strategy = _safe_label(str(value or "ucb1"))
    if strategy not in {"ucb1", "epsilon-greedy", "equalize"}:
        raise ValueError("allocation strategy must be ucb1, epsilon-greedy, or equalize")
    return strategy


def _allocation_floor(value: float) -> float:
    floor = _ratio(value, field="exploration_floor")
    if floor >= 1:
        raise ValueError("exploration_floor must leave room for allocation")
    return floor


def _allocation_max_share(value: float) -> float:
    share = _ratio(value, field="max_share")
    if share <= 0:
        raise ValueError("max_share must be greater than 0")
    return share


def _next_config(
    spec: ExperimentSpec,
    *,
    winner_variant_id: str | None,
    enough_data: bool,
) -> dict[str, object]:
    next_weights: dict[str, float] = {}
    for variant in spec.variants:
        if winner_variant_id and variant.id == winner_variant_id:
            next_weights[variant.id] = 3.0 if enough_data else 2.0
        else:
            next_weights[variant.id] = 1.0
    variants = []
    for variant in spec.variants:
        payload = variant.as_dict()
        payload["weight"] = next_weights[variant.id]
        variants.append(payload)
    next_config = spec.as_dict()
    next_config["traffic_salt"] = f"{spec.traffic_salt}:loop"
    next_config["variants"] = variants
    if not winner_variant_id:
        next_config["improvement_policy"] = "collect-more-data"
    elif enough_data:
        next_config["improvement_policy"] = "evidence-rebalance"
    else:
        next_config["improvement_policy"] = "provisional-rebalance"
    return next_config


def _recommendations(
    summaries: list[dict[str, object]],
    *,
    primary_metric: MetricSpec,
    winner_variant_id: str | None,
    min_trials: int,
    enough_data: bool,
) -> list[str]:
    if not summaries or sum(int(item["trials"]) for item in summaries) == 0:
        return ["Collect outcome metrics before changing model allocation."]
    missing = [
        str(item["variant_id"])
        for item in summaries
        if int(item.get("trials") or 0) < min_trials
    ]
    recommendations: list[str] = []
    if missing:
        recommendations.append(
            "Keep exploration active until each variant has at least "
            f"{min_trials} outcome(s); under-sampled variants: {', '.join(missing)}."
        )
    if winner_variant_id:
        scope = "Promote" if enough_data else "Provisionally favor"
        recommendations.append(
            f"{scope} {winner_variant_id} for the next loop based on "
            f"{primary_metric.name} ({primary_metric.direction})."
        )
    else:
        recommendations.append(
            f"No winner yet because no outcomes include the {primary_metric.name} metric."
        )
    failed = [
        str(item["variant_id"])
        for item in summaries
        if int(item.get("failures") or 0) > 0
    ]
    if failed:
        recommendations.append(
            "Review adapter, timeout, or tool constraints for failing variants: "
            f"{', '.join(failed)}."
        )
    return recommendations


def _score_rubric(
    rubric: RubricSpec,
    scores: Mapping[str, object],
) -> dict[str, object]:
    if not isinstance(scores, Mapping):
        raise ValueError("scores must be a JSON object")
    normalized_scores = {
        _safe_label(str(key)): _finite_number(value, field=f"score {key}")
        for key, value in scores.items()
    }
    expected = {criterion.name for criterion in rubric.criteria}
    provided = set(normalized_scores)
    missing = sorted(expected - provided)
    unknown = sorted(provided - expected)
    if missing:
        raise ValueError(f"missing rubric score(s): {', '.join(missing)}")
    if unknown:
        raise ValueError(f"unknown rubric score(s): {', '.join(unknown)}")

    criteria: list[dict[str, object]] = []
    weighted_sum = 0.0
    total_weight = sum(item.weight for item in rubric.criteria)
    for criterion in rubric.criteria:
        raw_score = normalized_scores[criterion.name]
        if raw_score < criterion.min_score or raw_score > criterion.max_score:
            raise ValueError(
                f"{criterion.name} score must be between "
                f"{criterion.min_score:g} and {criterion.max_score:g}"
            )
        span = criterion.max_score - criterion.min_score
        normalized = (raw_score - criterion.min_score) / span
        if criterion.direction == "minimize":
            normalized = 1.0 - normalized
        normalized = round(normalized, 6)
        weighted = normalized * criterion.weight
        weighted_sum += weighted
        criteria.append(
            {
                "name": criterion.name,
                "raw_score": raw_score,
                "normalized_score": normalized,
                "weight": criterion.weight,
                "weighted_score": round(weighted, 6),
                "direction": criterion.direction,
                "min": criterion.min_score,
                "max": criterion.max_score,
            }
        )
    aggregate = weighted_sum / total_weight if total_weight else 0.0
    return {
        "aggregate_metric": rubric.aggregate_metric,
        "aggregate_score": round(aggregate, 6),
        "criteria": criteria,
    }


def _scorecard_metrics(scored: Mapping[str, object]) -> dict[str, float]:
    metrics = {
        _safe_label(str(scored["aggregate_metric"])): float(scored["aggregate_score"]),
    }
    criteria = scored.get("criteria")
    if isinstance(criteria, list):
        for item in criteria:
            if not isinstance(item, dict):
                continue
            name = _safe_label(str(item.get("name") or "criterion"))
            raw = item.get("raw_score")
            normalized = item.get("normalized_score")
            if isinstance(raw, (int, float)) and math.isfinite(float(raw)):
                metrics[f"{name}_raw"] = float(raw)
            if isinstance(normalized, (int, float)) and math.isfinite(float(normalized)):
                metrics[f"{name}_normalized"] = float(normalized)
    return metrics


def _work_parallel_context(run: Mapping[str, object]) -> dict[str, object] | None:
    parallel = run.get("parallel")
    if not isinstance(parallel, dict):
        return None
    context: dict[str, object] = {}
    for key in ("plan_id", "lane_id", "role", "objective", "replica", "merge_strategy"):
        value = parallel.get(key)
        if value is None:
            continue
        if isinstance(value, str):
            context[key] = _safe_text_label(value, field=f"parallel {key}", max_length=200)
        elif isinstance(value, int):
            context[key] = value
    return context or None


def _claim_summary(
    vault: Path,
    path: Path,
    claim: Mapping[str, object],
) -> dict[str, object]:
    claim_body = claim.get("claim")
    if not isinstance(claim_body, dict):
        raise ValueError("agent claim record is missing claim metadata")
    now = _utc_now()
    status = "active" if _claim_is_active(claim, now=now) else "expired"
    return {
        "claim_id": claim.get("claim_id"),
        "path": _relative_vault_path(vault, path),
        "client_id": claim_body.get("client_id"),
        "claimed_at": claim_body.get("claimed_at"),
        "expires_at": claim_body.get("expires_at"),
        "status": status,
    }


def _ingest_items(results_data: Mapping[str, object]) -> list[dict[str, object]]:
    raw_items = results_data.get("results")
    if raw_items is None:
        raw_items = results_data.get("outcomes")
    if raw_items is None and isinstance(results_data.get("run_id"), str):
        raw_items = [results_data]
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("ingest payload must include a non-empty results or outcomes list")
    items: list[dict[str, object]] = []
    for index, item in enumerate(raw_items):
        if not isinstance(item, dict):
            raise ValueError(f"ingest result at index {index} must be an object")
        items.append(item)
    return items


def _ingest_one_result(vault: Path, item: Mapping[str, object]) -> dict[str, object]:
    _reject_raw_ingest_fields(item)
    run_id = _safe_run_id(str(item.get("run_id") or ""))
    status = str(item.get("status") or "succeeded")
    usage = item.get("usage") if isinstance(item.get("usage"), Mapping) else None
    output = item.get("output") if isinstance(item.get("output"), Mapping) else None
    failure_code = (
        _safe_label(str(item["failure_code"]))
        if item.get("failure_code") is not None
        else None
    )
    if isinstance(item.get("scores"), Mapping):
        scorecard = score_agent_run(
            vault,
            run_id=run_id,
            status=status,
            scores=item["scores"],  # type: ignore[arg-type]
            usage=usage,
            output_fingerprint=output,
            failure_code=failure_code,
        )
        return {
            "mode": "score",
            "experiment": scorecard.experiment,
            "run_id": run_id,
            "variant_id": scorecard.variant_id,
            "status": scorecard.payload["status"],
            "scorecard_id": scorecard.scorecard_id,
            "scorecard_path": _relative_vault_path(vault, scorecard.path),
            "scorecard_report_path": _relative_vault_path(vault, scorecard.report_path),
            "outcome_id": scorecard.outcome.payload["outcome_id"],
            "outcome_path": _relative_vault_path(vault, scorecard.outcome.path),
        }
    metrics = item.get("metrics")
    if not isinstance(metrics, Mapping):
        raise ValueError("ingest result must include metrics or scores")
    outcome = log_agent_outcome(
        vault,
        run_id=run_id,
        status=status,
        metrics=metrics,
        usage=usage,
        output_fingerprint=output,
        failure_code=failure_code,
    )
    return {
        "mode": "outcome",
        "experiment": outcome.experiment,
        "run_id": run_id,
        "variant_id": outcome.variant_id,
        "status": outcome.payload["status"],
        "outcome_id": outcome.payload["outcome_id"],
        "outcome_path": _relative_vault_path(vault, outcome.path),
    }


def _reject_raw_ingest_fields(item: Mapping[str, object]) -> None:
    raw_fields = {
        "prompt",
        "prompt_text",
        "raw_prompt",
        "transcript",
        "raw_transcript",
        "output_text",
        "raw_output",
        "error",
        "error_message",
    }
    present = sorted(key for key in raw_fields if key in item)
    if present:
        raise ValueError(
            "ingest results must not include raw prompt, transcript, output, or error fields: "
            f"{', '.join(present)}"
        )


def _ingest_error(index: int, item: Mapping[str, object], exc: BaseException) -> dict[str, object]:
    run_id = item.get("run_id")
    payload: dict[str, object] = {
        "index": index,
        "code": _safe_label(exc.__class__.__name__),
        "message": _safe_text_label(str(exc), field="ingest error", max_length=220),
    }
    if isinstance(run_id, str):
        payload["run_id"] = _safe_text_label(run_id, field="run_id", max_length=160)
    return payload


def _dispatch_entry(
    vault: Path,
    claim: AgentClaimResult,
    packet: AgentWorkPacketResult,
    *,
    worker_id: str,
) -> dict[str, object]:
    run = claim.payload["run"] if isinstance(claim.payload.get("run"), dict) else {}
    variant = packet.payload["variant"] if isinstance(packet.payload.get("variant"), dict) else {}
    parallel = packet.payload.get("parallel") if isinstance(packet.payload.get("parallel"), dict) else {}
    entry: dict[str, object] = {
        "worker_id": worker_id,
        "claim_id": claim.claim_id,
        "claim_path": _relative_vault_path(vault, claim.path),
        "work_packet_id": packet.packet_id,
        "work_packet_path": _relative_vault_path(vault, packet.path),
        "work_packet_report_path": _relative_vault_path(vault, packet.report_path),
        "run_id": claim.run_id,
        "lane_id": run.get("lane_id") or parallel.get("lane_id"),
        "role": run.get("role") or parallel.get("role"),
        "replica": run.get("replica") or parallel.get("replica"),
        "variant_id": variant.get("id"),
        "provider": variant.get("provider"),
        "model": variant.get("model"),
        "adapter": variant.get("adapter"),
    }
    return {key: value for key, value in entry.items() if value is not None}


def _work_packet_instructions() -> list[str]:
    return [
        "Call the selected adapter outside the core harness.",
        "Keep raw prompts, transcripts, screenshots, and model outputs outside agent-runs.",
        "Use the lane role and objective as the worker scope.",
        "Return only privacy-preserving metric logs or scorecards to the harness.",
        "Run agent-score or agent-outcome before the claim expires.",
    ]


def _work_packet_commands(run_id: str, rubric: RubricSpec) -> list[str]:
    score_stub = {
        criterion.name: criterion.max_score
        for criterion in rubric.criteria
    }
    return [
        "griosai agent-score "
        f"--vault <vault> --run-id {run_id} "
        f"--scores-json '{json.dumps(score_stub, sort_keys=True)}'",
        "griosai agent-outcome "
        f"--vault <vault> --run-id {run_id} --status succeeded "
        f"--metrics-json '{{\"{rubric.aggregate_metric}\": 0.0}}'",
    ]


def _current_champion_variant_id(spec: ExperimentSpec) -> str:
    return max(spec.variants, key=lambda variant: variant.weight).id


def _safe_variant_id(
    value: str | None,
    *,
    spec: ExperimentSpec,
    fallback: str,
) -> str:
    variant_id = slugify(value, fallback=fallback) if value else fallback
    known = {variant.id for variant in spec.variants}
    if variant_id not in known:
        raise ValueError(f"unknown variant id: {variant_id}")
    return variant_id


def _retry_variant(
    run: Mapping[str, object],
    *,
    spec: ExperimentSpec,
    variant_id: str | None,
) -> ModelVariant:
    selected = _run_selected_variant(run)
    requested = slugify(variant_id, fallback=str(selected["id"])) if variant_id else str(selected["id"])
    for variant in spec.variants:
        if variant.id == requested:
            return variant
    raise ValueError(f"unknown retry variant id: {requested}")


def _promotion_decision(
    *,
    spec: ExperimentSpec,
    summaries: list[dict[str, object]],
    champion_variant_id: str,
    candidate_variant_id: str | None,
    min_trials: int,
    min_delta: float,
    require_passing_gate: bool,
    require_suite_report: bool,
    require_pareto: bool,
    require_budget: bool,
    require_balance: bool,
    require_drift: bool,
    latest_gate: Mapping[str, object] | None,
    latest_suite_report: Mapping[str, object] | None,
    latest_comparison: Mapping[str, object] | None,
    latest_budget: Mapping[str, object] | None,
    latest_balance: Mapping[str, object] | None,
    latest_drift: Mapping[str, object] | None,
) -> dict[str, object]:
    by_variant = {
        str(item["variant_id"]): item
        for item in summaries
        if isinstance(item.get("variant_id"), str)
    }
    under_sampled = [
        variant.id
        for variant in spec.variants
        if int(by_variant.get(variant.id, {}).get("primary_metric_count") or 0) < min_trials
    ]
    latest_gate_summary = _promotion_gate_summary(latest_gate)
    latest_suite_summary = _promotion_suite_report_summary(latest_suite_report)
    latest_comparison_summary = _promotion_comparison_summary(latest_comparison)
    latest_budget_summary = _promotion_budget_summary(latest_budget)
    latest_balance_summary = _agent_balance_summary(latest_balance)
    latest_drift_summary = _agent_drift_summary(latest_drift)
    pareto_variants = _promotion_pareto_variants(latest_suite_report, latest_comparison)
    champion_summary = by_variant.get(champion_variant_id)
    candidate_summary = by_variant.get(candidate_variant_id or "")
    metric_gap = _metric_gap(
        champion_summary,
        candidate_summary,
        direction=spec.primary_metric.direction,
    )
    confidence = _promotion_confidence(
        champion_summary,
        candidate_summary,
        metric_gap=metric_gap,
    )
    evidence: dict[str, object] = {
        "under_sampled_variants": under_sampled,
        "metric_gap": metric_gap,
        "confidence": confidence,
        "latest_gate": latest_gate_summary,
        "latest_suite_report": latest_suite_summary,
        "latest_comparison": latest_comparison_summary,
        "latest_budget": latest_budget_summary,
        "latest_balance": latest_balance_summary,
        "latest_drift": latest_drift_summary,
        "pareto_variants": pareto_variants,
    }
    if not candidate_variant_id:
        return {
            "status": "collect-more-data",
            "ready": False,
            "reason": f"no outcome includes the {spec.primary_metric.name} metric",
            "evidence": evidence,
        }
    if under_sampled:
        return {
            "status": "collect-more-data",
            "ready": False,
            "reason": "minimum primary metric sample count is not met",
            "evidence": evidence,
        }
    if require_passing_gate and (
        not latest_gate_summary or latest_gate_summary.get("gate_status") != "pass"
    ):
        return {
            "status": "blocked-by-gate",
            "ready": False,
            "reason": "latest gate is missing or not passing",
            "evidence": evidence,
        }
    if require_suite_report:
        if latest_suite_summary is None:
            return {
                "status": "blocked-by-suite-report",
                "ready": False,
                "reason": "latest suite report is missing",
                "evidence": evidence,
            }
        if latest_suite_summary.get("winner_variant_id") != candidate_variant_id:
            return {
                "status": "blocked-by-suite-report",
                "ready": False,
                "reason": "latest suite report winner does not match the aggregate candidate",
                "evidence": evidence,
            }
        if latest_suite_summary.get("complete") is not True:
            return {
                "status": "blocked-by-suite-report",
                "ready": False,
                "reason": "latest suite report does not cover all configured cases",
                "evidence": evidence,
            }
    if require_pareto and candidate_variant_id not in pareto_variants:
        return {
            "status": "blocked-by-pareto",
            "ready": False,
            "reason": "candidate is not on the latest Pareto frontier",
            "evidence": evidence,
        }
    if require_budget and (
        not latest_budget_summary
        or latest_budget_summary.get("budget_status") != "within-budget"
    ):
        return {
            "status": "blocked-by-budget",
            "ready": False,
            "reason": "latest budget report is missing or over budget",
            "evidence": evidence,
        }
    if require_balance and (
        not latest_balance_summary
        or latest_balance_summary.get("balance_status") != "balanced"
        or latest_balance_summary.get("balanced") is not True
    ):
        return {
            "status": "blocked-by-balance",
            "ready": False,
            "reason": "latest balance report is missing or not balanced",
            "evidence": evidence,
        }
    if require_drift and (
        not latest_drift_summary
        or latest_drift_summary.get("drift_status") != "stable"
        or latest_drift_summary.get("drift_detected") is True
    ):
        return {
            "status": "blocked-by-drift",
            "ready": False,
            "reason": "latest drift report is missing or not stable",
            "evidence": evidence,
        }
    if candidate_variant_id == champion_variant_id:
        return {
            "status": "keep-champion",
            "ready": False,
            "reason": "current champion remains the best measured variant",
            "evidence": evidence,
        }
    if metric_gap is None:
        return {
            "status": "collect-more-data",
            "ready": False,
            "reason": "candidate or champion metric evidence is missing",
            "evidence": evidence,
        }
    if metric_gap < min_delta:
        return {
            "status": "hold",
            "ready": False,
            "reason": f"metric gap {metric_gap:.6g} is below required {min_delta:.6g}",
            "evidence": evidence,
        }
    return {
        "status": "ready",
        "ready": True,
        "reason": "candidate beats champion under the configured policy",
        "evidence": evidence,
    }


def _promotion_gate_summary(gate: Mapping[str, object] | None) -> dict[str, object] | None:
    if gate is None:
        return None
    return {
        "gate_id": gate.get("gate_id"),
        "gate_status": gate.get("gate_status"),
        "generated_at": gate.get("generated_at"),
        "plan_id": gate.get("plan_id"),
    }


def _promotion_suite_report_summary(report: Mapping[str, object] | None) -> dict[str, object] | None:
    if report is None:
        return None
    summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
    case_count = int(summary.get("case_count") or 0)
    complete_cases = int(summary.get("complete_cases") or 0)
    return {
        "report_id": report.get("report_id"),
        "suite_id": report.get("suite_id"),
        "winner_variant_id": report.get("winner_variant_id"),
        "baseline_variant_id": report.get("baseline_variant_id"),
        "case_count": case_count,
        "complete_cases": complete_cases,
        "complete": bool(case_count and complete_cases >= case_count),
        "generated_at": report.get("generated_at"),
    }


def _promotion_comparison_summary(comparison: Mapping[str, object] | None) -> dict[str, object] | None:
    if comparison is None:
        return None
    summary = comparison.get("summary") if isinstance(comparison.get("summary"), dict) else {}
    return {
        "comparison_id": comparison.get("comparison_id"),
        "winner_variant_id": comparison.get("winner_variant_id"),
        "baseline_variant_id": comparison.get("baseline_variant_id"),
        "eligible_variant_count": summary.get("eligible_variant_count"),
        "variant_count": summary.get("variant_count"),
        "generated_at": comparison.get("generated_at"),
    }


def _promotion_budget_summary(budget: Mapping[str, object] | None) -> dict[str, object] | None:
    if budget is None:
        return None
    summary = budget.get("summary") if isinstance(budget.get("summary"), dict) else {}
    return {
        "budget_id": budget.get("budget_id"),
        "budget_status": budget.get("budget_status"),
        "scope": budget.get("scope"),
        "over_budget": budget.get("over_budget"),
        "total_cost_usd": summary.get("total_cost_usd"),
        "total_tokens": summary.get("total_tokens"),
        "mean_latency_ms": summary.get("mean_latency_ms"),
        "generated_at": budget.get("generated_at"),
    }


def _agent_balance_summary(balance: Mapping[str, object] | None) -> dict[str, object] | None:
    if balance is None:
        return None
    summary = balance.get("summary") if isinstance(balance.get("summary"), dict) else {}
    policy = balance.get("policy") if isinstance(balance.get("policy"), dict) else {}
    scope = balance.get("scope") if isinstance(balance.get("scope"), dict) else {}
    return {
        "balance_id": balance.get("balance_id"),
        "balance_status": balance.get("balance_status"),
        "balanced": balance.get("balanced"),
        "scope": scope.get("mode"),
        "suite_id": scope.get("suite_id"),
        "plan_id": scope.get("plan_id"),
        "dimensions": policy.get("dimensions"),
        "min_count_per_cell": policy.get("min_count_per_cell"),
        "max_skew": policy.get("max_skew"),
        "cell_count": summary.get("cell_count"),
        "completed_runs": summary.get("completed_runs"),
        "missing_runs": summary.get("missing_runs"),
        "sample_skew": summary.get("sample_skew"),
        "generated_at": balance.get("generated_at"),
    }


def _agent_drift_summary(drift: Mapping[str, object] | None) -> dict[str, object] | None:
    if drift is None:
        return None
    summary = drift.get("summary") if isinstance(drift.get("summary"), dict) else {}
    policy = drift.get("policy") if isinstance(drift.get("policy"), dict) else {}
    return {
        "drift_id": drift.get("drift_id"),
        "drift_status": drift.get("drift_status"),
        "drift_detected": drift.get("drift_detected"),
        "metric_name": policy.get("metric_name"),
        "baseline_window": policy.get("baseline_window"),
        "recent_window": policy.get("recent_window"),
        "window_count": summary.get("window_count"),
        "fail": summary.get("fail"),
        "warn": summary.get("warn"),
        "generated_at": drift.get("generated_at"),
    }


def _readiness_plan_summary(
    root: Path,
    plans: list[dict[str, object]],
    claims: list[dict[str, object]],
    heartbeats: list[dict[str, object]],
    outcomes: list[dict[str, object]],
) -> dict[str, object]:
    outcomes_by_run = _latest_outcomes_by_run(outcomes)
    active_claims = _active_claims_by_run(claims, heartbeats=heartbeats, now=_utc_now())
    plan_statuses = [
        _plan_status(
            plan,
            outcomes_by_run=outcomes_by_run,
            active_claims=active_claims,
            plan_runs=_effective_plan_runs(root, plan),
        )
        for plan in plans
    ]
    return {
        "plan_count": len(plan_statuses),
        "expected_runs": sum(int(item.get("expected_runs") or 0) for item in plan_statuses),
        "completed_runs": sum(int(item.get("completed_runs") or 0) for item in plan_statuses),
        "claimed_runs": sum(int(item.get("claimed_runs") or 0) for item in plan_statuses),
        "pending_runs": sum(int(item.get("pending_runs") or 0) for item in plan_statuses),
        "failed_runs": sum(int(item.get("failed_runs") or 0) for item in plan_statuses),
        "complete_plans": sum(1 for item in plan_statuses if item.get("status") == "complete"),
    }


def _readiness_summary(
    spec: ExperimentSpec | None,
    *,
    outcomes: list[dict[str, object]],
    runs: list[dict[str, object]],
    plans: list[dict[str, object]],
    variant_summaries: list[dict[str, object]],
    plan_summary: Mapping[str, object],
    evidence: Mapping[str, object],
) -> dict[str, object]:
    latest_budget = evidence.get("latest_budget") if isinstance(evidence.get("latest_budget"), dict) else None
    latest_quorum = evidence.get("latest_quorum") if isinstance(evidence.get("latest_quorum"), dict) else None
    latest_promotion = evidence.get("latest_promotion") if isinstance(evidence.get("latest_promotion"), dict) else None
    latest_balance = evidence.get("latest_balance") if isinstance(evidence.get("latest_balance"), dict) else None
    latest_drift = evidence.get("latest_drift") if isinstance(evidence.get("latest_drift"), dict) else None
    return {
        "run_count": len(runs),
        "plan_count": len(plans),
        "outcome_count": len(outcomes),
        "succeeded_outcomes": sum(1 for item in outcomes if item.get("status") == "succeeded"),
        "failed_outcomes": sum(1 for item in outcomes if item.get("status") == "failed"),
        "variant_count": len(spec.variants) if spec else 0,
        "sampled_variants": sum(
            1
            for item in variant_summaries
            if int(item.get("primary_metric_count") or item.get("trials") or 0) > 0
        ),
        "pending_plan_runs": int(plan_summary.get("pending_runs") or 0),
        "claimed_plan_runs": int(plan_summary.get("claimed_runs") or 0),
        "comparison_present": evidence.get("latest_comparison") is not None,
        "budget_present": latest_budget is not None,
        "budget_status": latest_budget.get("budget_status") if latest_budget else None,
        "balance_present": latest_balance is not None,
        "balance_status": latest_balance.get("balance_status") if latest_balance else None,
        "balanced": latest_balance.get("balanced") if latest_balance else None,
        "drift_present": latest_drift is not None,
        "drift_status": latest_drift.get("drift_status") if latest_drift else None,
        "drift_detected": latest_drift.get("drift_detected") if latest_drift else None,
        "route_present": evidence.get("latest_route") is not None,
        "memory_present": evidence.get("latest_memory") is not None,
        "quorum_present": latest_quorum is not None,
        "quorum_status": latest_quorum.get("quorum_status") if latest_quorum else None,
        "promotion_present": latest_promotion is not None,
        "promotion_status": latest_promotion.get("promotion_status") if latest_promotion else None,
        "suite_report_present": evidence.get("latest_suite_report") is not None,
        "gate_present": evidence.get("latest_gate") is not None,
    }


def _readiness_findings(
    experiment: str,
    *,
    summary: Mapping[str, object],
    policy: Mapping[str, object],
    evidence: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    outcome_count = int(summary.get("outcome_count") or 0)
    failed_outcomes = int(summary.get("failed_outcomes") or 0)
    min_outcomes = int(policy.get("min_outcomes") or 0)
    max_failed = int(policy.get("max_failed_outcomes") or 0)
    if int(summary.get("run_count") or 0) == 0:
        findings.append(
            _readiness_finding(
                "fail",
                "no-runs",
                experiment,
                "No run records were found for this experiment.",
            )
        )
    if outcome_count < min_outcomes:
        findings.append(
            _readiness_finding(
                "fail",
                "outcome-count",
                experiment,
                f"{outcome_count} outcome(s) found, required {min_outcomes}.",
            )
        )
    if failed_outcomes > max_failed:
        findings.append(
            _readiness_finding(
                "fail",
                "failed-outcomes",
                experiment,
                f"{failed_outcomes} failed outcome(s) exceeds allowed {max_failed}.",
            )
        )
    elif failed_outcomes:
        findings.append(
            _readiness_finding(
                "warn",
                "failed-outcomes-present",
                experiment,
                f"{failed_outcomes} failed outcome(s) are inside the configured ceiling.",
            )
        )
    if int(summary.get("pending_plan_runs") or 0):
        findings.append(
            _readiness_finding(
                "warn",
                "queued-plan-runs",
                experiment,
                f"{int(summary.get('pending_plan_runs') or 0)} plan run(s) are still queued.",
            )
        )
    if int(summary.get("claimed_plan_runs") or 0):
        findings.append(
            _readiness_finding(
                "warn",
                "claimed-plan-runs",
                experiment,
                f"{int(summary.get('claimed_plan_runs') or 0)} plan run(s) are currently claimed.",
            )
        )
    comparison = evidence.get("latest_comparison") if isinstance(evidence.get("latest_comparison"), dict) else None
    if policy.get("require_comparison") and comparison is None:
        findings.append(
            _readiness_finding("fail", "comparison-missing", experiment, "No comparison artifact was found.")
        )
    elif comparison is not None:
        if not comparison.get("winner_variant_id"):
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_comparison") else "warn",
                    "comparison-inconclusive",
                    experiment,
                    "Latest comparison does not name a winning variant.",
                    artifact_id=str(comparison.get("comparison_id") or ""),
                )
            )
        eligible = int(comparison.get("eligible_variant_count") or 0)
        variant_count = int(comparison.get("variant_count") or 0)
        if variant_count and eligible < variant_count:
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_comparison") else "warn",
                    "comparison-partial",
                    experiment,
                    f"Latest comparison covers {eligible} of {variant_count} variants.",
                    artifact_id=str(comparison.get("comparison_id") or ""),
                )
            )
    budget = evidence.get("latest_budget") if isinstance(evidence.get("latest_budget"), dict) else None
    if policy.get("require_budget") and budget is None:
        findings.append(
            _readiness_finding("fail", "budget-missing", experiment, "No budget artifact was found.")
        )
    elif budget is not None and budget.get("budget_status") != "within-budget":
        findings.append(
            _readiness_finding(
                "fail",
                "budget-over",
                experiment,
                "Latest budget artifact is over configured limits.",
                artifact_id=str(budget.get("budget_id") or ""),
            )
        )
    balance = evidence.get("latest_balance") if isinstance(evidence.get("latest_balance"), dict) else None
    if policy.get("require_balance") and balance is None:
        findings.append(
            _readiness_finding("fail", "balance-missing", experiment, "No balance artifact was found.")
        )
    elif balance is not None and (
        balance.get("balance_status") != "balanced" or balance.get("balanced") is not True
    ):
        findings.append(
            _readiness_finding(
                "fail" if policy.get("require_balance") else "warn",
                "balance-not-passing",
                experiment,
                "Latest balance artifact is not balanced.",
                artifact_id=str(balance.get("balance_id") or ""),
            )
        )
    drift = evidence.get("latest_drift") if isinstance(evidence.get("latest_drift"), dict) else None
    if policy.get("require_drift") and drift is None:
        findings.append(
            _readiness_finding("fail", "drift-missing", experiment, "No drift artifact was found.")
        )
    elif drift is not None and (
        drift.get("drift_status") != "stable" or drift.get("drift_detected") is True
    ):
        findings.append(
            _readiness_finding(
                "fail" if policy.get("require_drift") else "warn",
                "drift-not-stable",
                experiment,
                "Latest drift artifact is not stable.",
                artifact_id=str(drift.get("drift_id") or ""),
            )
        )
    route = evidence.get("latest_route") if isinstance(evidence.get("latest_route"), dict) else None
    if policy.get("require_route") and route is None:
        findings.append(
            _readiness_finding("fail", "route-missing", experiment, "No lane routing artifact was found.")
        )
    elif route is None and outcome_count and int(summary.get("plan_count") or 0):
        findings.append(
            _readiness_finding("warn", "route-not-written", experiment, "No lane routing artifact was found.")
        )
    elif route is not None and int(route.get("recommended_routes") or 0) == 0:
        findings.append(
            _readiness_finding(
                "fail" if policy.get("require_route") else "warn",
                "route-inconclusive",
                experiment,
                "Latest lane routing artifact has no recommended routes.",
                artifact_id=str(route.get("route_id") or ""),
            )
        )
    memory = evidence.get("latest_memory") if isinstance(evidence.get("latest_memory"), dict) else None
    if policy.get("require_memory") and memory is None:
        findings.append(
            _readiness_finding("fail", "memory-missing", experiment, "No memory artifact was found.")
        )
    elif memory is None and outcome_count:
        findings.append(
            _readiness_finding(
                "warn",
                "memory-not-written",
                experiment,
                "No metadata-only memory artifact was found.",
            )
        )
    quorum = evidence.get("latest_quorum") if isinstance(evidence.get("latest_quorum"), dict) else None
    if policy.get("require_quorum") and quorum is None:
        findings.append(
            _readiness_finding("fail", "quorum-missing", experiment, "No lane quorum artifact was found.")
        )
    elif quorum is None and int(summary.get("plan_count") or 0):
        findings.append(
            _readiness_finding("warn", "quorum-not-written", experiment, "No lane quorum artifact was found.")
        )
    elif quorum is not None and quorum.get("passed") is not True:
        findings.append(
            _readiness_finding(
                "fail" if policy.get("require_quorum") else "warn",
                "quorum-not-passing",
                experiment,
                "Latest lane quorum artifact is not passing.",
                artifact_id=str(quorum.get("quorum_id") or ""),
            )
        )
    promotion = evidence.get("latest_promotion") if isinstance(evidence.get("latest_promotion"), dict) else None
    if policy.get("require_promotion") and promotion is None:
        findings.append(
            _readiness_finding("fail", "promotion-missing", experiment, "No promotion artifact was found.")
        )
    elif promotion is not None and promotion.get("ready") is not True:
        findings.append(
            _readiness_finding(
                "fail" if policy.get("require_promotion") else "warn",
                "promotion-not-ready",
                experiment,
                "Latest promotion artifact is not ready.",
                artifact_id=str(promotion.get("promotion_id") or ""),
            )
        )
    if not any(item.get("severity") == "fail" for item in findings):
        findings.append(
            _readiness_finding(
                "pass",
                "readiness-eligible",
                experiment,
                "Experiment meets the configured readiness policy.",
            )
        )
    return findings


def _readiness_finding(
    severity: str,
    code: str,
    experiment: str,
    message: str,
    *,
    artifact_id: str | None = None,
) -> dict[str, object]:
    finding: dict[str, object] = {
        "severity": severity,
        "code": code,
        "experiment": experiment,
        "message": message,
    }
    if artifact_id:
        finding["artifact_id"] = _safe_text_label(artifact_id, field="artifact_id", max_length=180)
    return finding


def _readiness_status(*, ready: bool, warn_count: int) -> str:
    if not ready:
        return "blocked"
    if warn_count:
        return "ready-with-warnings"
    return "ready"


def _readiness_recommendations(
    findings: list[dict[str, object]],
    readiness_status: str,
) -> list[str]:
    if readiness_status == "ready":
        return ["Proceed under the configured readiness policy and keep logging metadata-only outcomes."]
    recommendations: list[str] = []
    codes = {str(item.get("code") or "") for item in findings}
    if "outcome-count" in codes or "no-runs" in codes:
        recommendations.append("Create more runs and log outcomes before scale-up.")
    if "failed-outcomes" in codes or "failed-outcomes-present" in codes:
        recommendations.append("Run agent-recover or inspect failed adapters before scale-up.")
    if "comparison-missing" in codes or "comparison-inconclusive" in codes:
        recommendations.append("Run agent-compare and review the latest comparison evidence.")
    if "budget-missing" in codes or "budget-over" in codes:
        recommendations.append("Run agent-budget with the intended limits before scale-up.")
    if "balance-missing" in codes or "balance-not-passing" in codes:
        recommendations.append("Run agent-balance and complete under-sampled cells before promotion or rollout.")
    if "drift-missing" in codes or "drift-not-stable" in codes:
        recommendations.append("Run agent-drift and resolve recent regressions before promotion or rollout.")
    if "route-missing" in codes or "route-not-written" in codes or "route-inconclusive" in codes:
        recommendations.append("Run agent-route so lanes can use model-specific evidence.")
    if "memory-missing" in codes or "memory-not-written" in codes:
        recommendations.append("Run agent-memory so the next loop has metadata-only lessons.")
    if "quorum-missing" in codes or "quorum-not-written" in codes or "quorum-not-passing" in codes:
        recommendations.append("Run agent-quorum on completed parallel plans before scale-up.")
    if "promotion-missing" in codes or "promotion-not-ready" in codes:
        recommendations.append("Run agent-promote with the required controls before changing model weights.")
    if "queued-plan-runs" in codes or "claimed-plan-runs" in codes:
        recommendations.append("Finish queued and claimed plan runs before treating the experiment as settled.")
    if readiness_status == "ready-with-warnings":
        recommendations.append("Review warning findings before increasing worker count or traffic share.")
    return recommendations or ["Review readiness findings before scale-up."]


def _readiness_allocation_summary(allocation: Mapping[str, object] | None) -> dict[str, object] | None:
    if allocation is None:
        return None
    summary = allocation.get("summary") if isinstance(allocation.get("summary"), dict) else {}
    return {
        "allocation_id": allocation.get("allocation_id"),
        "winner_variant_id": allocation.get("winner_variant_id"),
        "strategy": allocation.get("strategy"),
        "variant_count": summary.get("variant_count"),
        "measured_variants": summary.get("measured_variants"),
        "generated_at": allocation.get("generated_at"),
    }


def _readiness_route_summary(route: Mapping[str, object] | None) -> dict[str, object] | None:
    if route is None:
        return None
    summary = route.get("summary") if isinstance(route.get("summary"), dict) else {}
    return {
        "route_id": route.get("route_id"),
        "lane_count": summary.get("lane_count"),
        "measured_lanes": summary.get("measured_lanes"),
        "recommended_routes": summary.get("recommended_routes"),
        "under_sampled_lanes": summary.get("under_sampled_lanes"),
        "under_sampled_lane_variants": summary.get("under_sampled_lane_variants"),
        "generated_at": route.get("generated_at"),
    }


def _readiness_memory_summary(memory: Mapping[str, object] | None) -> dict[str, object] | None:
    if memory is None:
        return None
    summary = memory.get("summary") if isinstance(memory.get("summary"), dict) else {}
    return {
        "memory_id": memory.get("memory_id"),
        "lesson_count": summary.get("lesson_count"),
        "failure_mode_count": summary.get("failure_mode_count"),
        "failed_outcomes": summary.get("failed_outcomes"),
        "generated_at": memory.get("generated_at"),
    }


def _readiness_quorum_summary(quorum: Mapping[str, object] | None) -> dict[str, object] | None:
    if quorum is None:
        return None
    summary = quorum.get("summary") if isinstance(quorum.get("summary"), dict) else {}
    consensus = quorum.get("consensus") if isinstance(quorum.get("consensus"), dict) else {}
    return {
        "quorum_id": quorum.get("quorum_id"),
        "plan_id": quorum.get("plan_id"),
        "quorum_status": quorum.get("quorum_status"),
        "passed": quorum.get("passed"),
        "leading_variant_id": consensus.get("leading_variant_id"),
        "agreement_ratio": consensus.get("agreement_ratio"),
        "split_brain": consensus.get("split_brain"),
        "completed_runs": summary.get("completed_runs"),
        "expected_runs": summary.get("expected_runs"),
        "generated_at": quorum.get("generated_at"),
    }


def _readiness_promotion_summary(promotion: Mapping[str, object] | None) -> dict[str, object] | None:
    if promotion is None:
        return None
    return {
        "promotion_id": promotion.get("promotion_id"),
        "promotion_status": promotion.get("promotion_status"),
        "ready": promotion.get("ready"),
        "champion_variant_id": promotion.get("champion_variant_id"),
        "candidate_variant_id": promotion.get("candidate_variant_id"),
        "generated_at": promotion.get("generated_at"),
    }


def _rollout_stage_ratios(stages: tuple[float, ...]) -> list[float]:
    if not stages:
        raise ValueError("rollout stages must include at least one share")
    ratios: list[float] = []
    previous = 0.0
    for index, value in enumerate(stages, start=1):
        ratio = _ratio(value, field=f"rollout stage {index}")
        if ratio <= 0:
            raise ValueError("rollout stages must be greater than 0")
        if ratio <= previous:
            raise ValueError("rollout stages must be strictly increasing")
        ratios.append(round(ratio, 6))
        previous = ratio
    return ratios


def _rollout_candidate_variant(
    requested: str | None,
    *,
    latest_promotion: Mapping[str, object] | None,
    latest_comparison: Mapping[str, object] | None,
    latest_allocation: Mapping[str, object] | None,
) -> str | None:
    if requested:
        return _safe_label(requested)
    for record, key in (
        (latest_promotion, "candidate_variant_id"),
        (latest_comparison, "winner_variant_id"),
        (latest_allocation, "winner_variant_id"),
    ):
        if isinstance(record, Mapping) and isinstance(record.get(key), str) and record.get(key):
            return _safe_label(str(record[key]))
    return None


def _rollout_readiness_summary(readiness: Mapping[str, object] | None) -> dict[str, object] | None:
    if readiness is None:
        return None
    summary = readiness.get("summary") if isinstance(readiness.get("summary"), dict) else {}
    return {
        "readiness_id": readiness.get("readiness_id"),
        "readiness_status": readiness.get("readiness_status"),
        "ready": readiness.get("ready"),
        "fail": summary.get("fail"),
        "warn": summary.get("warn"),
        "generated_at": readiness.get("generated_at"),
    }


def _rollout_findings(
    experiment: str,
    *,
    champion_variant_id: str,
    candidate_variant_id: str | None,
    policy: Mapping[str, object],
    evidence: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    if not candidate_variant_id:
        findings.append(
            _readiness_finding(
                "fail",
                "candidate-missing",
                experiment,
                "No challenger variant could be inferred for rollout.",
            )
        )
    elif candidate_variant_id == champion_variant_id:
        findings.append(
            _readiness_finding(
                "fail",
                "candidate-is-champion",
                experiment,
                "Rollout challenger matches the current champion.",
            )
        )
    readiness = evidence.get("latest_readiness") if isinstance(evidence.get("latest_readiness"), dict) else None
    if policy.get("require_readiness") and readiness is None:
        findings.append(
            _readiness_finding("fail", "readiness-missing", experiment, "No readiness artifact was found.")
        )
    elif readiness is not None:
        status = str(readiness.get("readiness_status") or "")
        if status not in {"ready", "ready-with-warnings"}:
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_readiness") else "warn",
                    "readiness-not-ready",
                    experiment,
                    "Latest readiness artifact is not ready.",
                    artifact_id=str(readiness.get("readiness_id") or ""),
                )
            )
        elif status == "ready-with-warnings":
            findings.append(
                _readiness_finding(
                    "warn",
                    "readiness-warnings",
                    experiment,
                    "Latest readiness artifact has warning findings.",
                    artifact_id=str(readiness.get("readiness_id") or ""),
                )
            )
    promotion = evidence.get("latest_promotion") if isinstance(evidence.get("latest_promotion"), dict) else None
    if policy.get("require_promotion") and promotion is None:
        findings.append(
            _readiness_finding("fail", "promotion-missing", experiment, "No promotion artifact was found.")
        )
    elif promotion is not None:
        promotion_candidate = promotion.get("candidate_variant_id")
        if promotion.get("ready") is not True:
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_promotion") else "warn",
                    "promotion-not-ready",
                    experiment,
                    "Latest promotion artifact is not ready.",
                    artifact_id=str(promotion.get("promotion_id") or ""),
                )
            )
        if candidate_variant_id and promotion_candidate and promotion_candidate != candidate_variant_id:
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_promotion") else "warn",
                    "promotion-candidate-mismatch",
                    experiment,
                    "Latest promotion candidate does not match rollout challenger.",
                    artifact_id=str(promotion.get("promotion_id") or ""),
                )
            )
    budget = evidence.get("latest_budget") if isinstance(evidence.get("latest_budget"), dict) else None
    if policy.get("require_budget") and budget is None:
        findings.append(
            _readiness_finding("fail", "budget-missing", experiment, "No budget artifact was found.")
        )
    elif budget is not None and budget.get("budget_status") != "within-budget":
        findings.append(
            _readiness_finding(
                "fail",
                "budget-over",
                experiment,
                "Latest budget artifact is over configured limits.",
                artifact_id=str(budget.get("budget_id") or ""),
            )
        )
    drift = evidence.get("latest_drift") if isinstance(evidence.get("latest_drift"), dict) else None
    if policy.get("require_drift") and drift is None:
        findings.append(
            _readiness_finding("fail", "drift-missing", experiment, "No drift artifact was found.")
        )
    elif drift is not None:
        stable = drift.get("drift_status") == "stable" and drift.get("drift_detected") is not True
        if not stable:
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_drift") else "warn",
                    "drift-not-stable",
                    experiment,
                    "Latest drift artifact is not stable.",
                    artifact_id=str(drift.get("drift_id") or ""),
                )
            )
    comparison = evidence.get("latest_comparison") if isinstance(evidence.get("latest_comparison"), dict) else None
    if comparison is not None and candidate_variant_id:
        winner = comparison.get("winner_variant_id")
        if winner and winner != candidate_variant_id:
            findings.append(
                _readiness_finding(
                    "warn",
                    "comparison-winner-mismatch",
                    experiment,
                    "Latest comparison winner differs from rollout challenger.",
                    artifact_id=str(comparison.get("comparison_id") or ""),
                )
            )
    if not any(item.get("severity") == "fail" for item in findings):
        findings.append(
            _readiness_finding(
                "pass",
                "rollout-planned",
                experiment,
                "Rollout plan meets the configured policy.",
            )
        )
    return findings


def _rollout_status(*, ready: bool, warn_count: int) -> str:
    if not ready:
        return "blocked"
    if warn_count:
        return "ready-with-warnings"
    return "ready"


def _rollout_stage_entries(
    stage_ratios: list[float],
    *,
    champion_variant_id: str,
    candidate_variant_id: str | None,
    min_observation_runs: int,
    max_stage_failed_outcomes: int,
) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    previous_share = 0.0
    for index, share in enumerate(stage_ratios, start=1):
        entries.append(
            {
                "stage_index": index,
                "candidate_variant_id": candidate_variant_id,
                "champion_variant_id": champion_variant_id,
                "candidate_share": share,
                "champion_share": round(1.0 - share, 6),
                "previous_candidate_share": round(previous_share, 6),
                "min_observation_runs": min_observation_runs,
                "max_failed_outcomes": max_stage_failed_outcomes,
                "entry_requirements": _rollout_stage_entry_requirements(index),
                "exit_checks": [
                    "log-stage-outcomes",
                    "agent-budget",
                    "agent-drift",
                    "agent-readiness",
                    "agent-timeline",
                ],
                "rollback_if": [
                    "failed-outcomes-above-stage-limit",
                    "budget-over",
                    "drift-detected",
                    "readiness-blocked",
                    "operator-hold",
                ],
            }
        )
        previous_share = share
    return entries


def _rollout_stage_entry_requirements(stage_index: int) -> list[str]:
    if stage_index == 1:
        return ["readiness-reviewed", "promotion-reviewed", "budget-reviewed", "drift-reviewed"]
    return ["previous-stage-complete", "latest-stage-checks-reviewed"]


def _rollout_rollback_policy(max_stage_failed_outcomes: int) -> dict[str, object]:
    return {
        "fallback": "return-to-champion",
        "max_stage_failed_outcomes": max_stage_failed_outcomes,
        "checks": [
            "stage-failed-outcomes",
            "stage-budget",
            "stage-drift",
            "stage-readiness",
            "operator-hold",
        ],
        "review_commands": [
            "agent-budget",
            "agent-drift",
            "agent-readiness",
            "agent-timeline",
            "agent-dashboard",
        ],
    }


def _rollout_recommendations(
    findings: list[dict[str, object]],
    rollout_status: str,
) -> list[str]:
    if rollout_status == "ready":
        return ["Begin stage 1 only after reviewing the rollout report and current readiness evidence."]
    recommendations: list[str] = []
    codes = {str(item.get("code") or "") for item in findings}
    if "candidate-missing" in codes or "candidate-is-champion" in codes:
        recommendations.append("Select an explicit challenger variant or generate a ready promotion first.")
    if "readiness-missing" in codes or "readiness-not-ready" in codes:
        recommendations.append("Run agent-readiness with the intended controls before rollout.")
    if "promotion-missing" in codes or "promotion-not-ready" in codes or "promotion-candidate-mismatch" in codes:
        recommendations.append("Run agent-promote and confirm the challenger matches the rollout.")
    if "budget-missing" in codes or "budget-over" in codes:
        recommendations.append("Run agent-budget with the intended limits before rollout.")
    if "drift-missing" in codes or "drift-not-stable" in codes:
        recommendations.append("Run agent-drift and resolve recent regressions before rollout.")
    if "comparison-winner-mismatch" in codes:
        recommendations.append("Review comparison evidence before assigning rollout stages.")
    if rollout_status == "ready-with-warnings":
        recommendations.append("Review warning findings before beginning stage 1.")
    return recommendations or ["Resolve rollout findings before beginning stage 1."]


def _rollout_stage_by_index(stages: list[object], stage_index: int) -> dict[str, object]:
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        if int(stage.get("stage_index") or 0) == stage_index:
            return stage
    raise ValueError(f"rollout stage not found: {stage_index}")


def _latest_rollout_stage_check(
    root: Path,
    rollout_id: str,
    *,
    before_stage_index: int | None = None,
) -> dict[str, object] | None:
    checks = [
        check
        for check in _load_schema_records(root, "rollout-checks", AGENT_ROLLOUT_CHECK_SCHEMA)
        if check.get("rollout_id") == rollout_id
    ]
    if before_stage_index is not None:
        checks = [
            check
            for check in checks
            if int((check.get("stage") if isinstance(check.get("stage"), dict) else {}).get("stage_index") or 0)
            < before_stage_index
        ]
    return checks[-1] if checks else None


def _rollout_check_window_start(
    rollout: Mapping[str, object],
    *,
    previous_check: Mapping[str, object] | None,
) -> datetime:
    if previous_check is not None:
        parsed = _parse_datetime(str(previous_check.get("generated_at") or ""))
        if parsed is not None:
            return parsed
    parsed = _parse_datetime(str(rollout.get("generated_at") or ""))
    return parsed if parsed is not None else datetime.fromtimestamp(0, tz=timezone.utc)


def _rollout_stage_outcomes(
    outcomes: list[dict[str, object]],
    *,
    generated_after: datetime,
    candidate_variant_id: str,
    champion_variant_id: str,
) -> list[dict[str, object]]:
    variant_ids = {candidate_variant_id, champion_variant_id} - {""}
    selected: list[dict[str, object]] = []
    for outcome in outcomes:
        logged_at = _parse_datetime(str(outcome.get("logged_at") or ""))
        if logged_at is None or logged_at <= generated_after:
            continue
        variant_id = _outcome_variant_id(outcome)
        if variant_id in variant_ids:
            selected.append(outcome)
    return selected


def _rollout_stage_check_summary(
    rollout: Mapping[str, object],
    stage: Mapping[str, object],
    *,
    outcomes: list[dict[str, object]],
    primary_metric: MetricSpec,
) -> dict[str, object]:
    candidate = str(rollout.get("candidate_variant_id") or "")
    champion = str(rollout.get("champion_variant_id") or "")
    candidate_outcomes = [item for item in outcomes if _outcome_variant_id(item) == candidate]
    champion_outcomes = [item for item in outcomes if _outcome_variant_id(item) == champion]
    candidate_values = _rollout_metric_values(candidate_outcomes, primary_metric.name)
    champion_values = _rollout_metric_values(champion_outcomes, primary_metric.name)
    candidate_mean = _rounded_mean(candidate_values)
    champion_mean = _rounded_mean(champion_values)
    metric_gap = _rollout_metric_gap(
        candidate_mean,
        champion_mean,
        direction=primary_metric.direction,
    )
    total_variant_outcomes = len(candidate_outcomes) + len(champion_outcomes)
    observed_share = len(candidate_outcomes) / total_variant_outcomes if total_variant_outcomes else None
    target_share = _summary_number(stage, "candidate_share")
    share_deviation = (
        abs(float(observed_share) - float(target_share))
        if observed_share is not None and target_share is not None
        else None
    )
    failed_candidate = sum(1 for item in candidate_outcomes if item.get("status") == "failed")
    failed_total = sum(1 for item in outcomes if item.get("status") == "failed")
    return {
        "candidate_variant_id": candidate or None,
        "champion_variant_id": champion or None,
        "stage_index": int(stage.get("stage_index") or 0),
        "target_candidate_share": target_share,
        "observed_candidate_share": round(observed_share, 6) if observed_share is not None else None,
        "share_deviation": round(share_deviation, 6) if share_deviation is not None else None,
        "outcome_count": len(outcomes),
        "candidate_outcome_count": len(candidate_outcomes),
        "champion_outcome_count": len(champion_outcomes),
        "failed_candidate_outcomes": failed_candidate,
        "failed_outcomes": failed_total,
        "candidate_metric_count": len(candidate_values),
        "champion_metric_count": len(champion_values),
        "candidate_metric_mean": round(candidate_mean, 6) if candidate_mean is not None else None,
        "champion_metric_mean": round(champion_mean, 6) if champion_mean is not None else None,
        "metric_gap": metric_gap,
        "primary_metric": primary_metric.as_dict(),
        "usage": _budget_usage_stats(outcomes),
    }


def _rollout_metric_values(outcomes: list[dict[str, object]], metric_name: str) -> list[float]:
    values: list[float] = []
    for outcome in outcomes:
        metrics = outcome.get("metrics")
        if not isinstance(metrics, dict):
            continue
        value = metrics.get(metric_name)
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values.append(float(value))
    return values


def _rollout_metric_gap(
    candidate_mean: float | None,
    champion_mean: float | None,
    *,
    direction: str,
) -> float | None:
    if candidate_mean is None or champion_mean is None:
        return None
    gap = candidate_mean - champion_mean if direction == "maximize" else champion_mean - candidate_mean
    return round(gap, 6)


def _rollout_check_rollout_summary(rollout: Mapping[str, object]) -> dict[str, object]:
    summary = rollout.get("summary") if isinstance(rollout.get("summary"), dict) else {}
    return {
        "rollout_id": rollout.get("rollout_id"),
        "rollout_status": rollout.get("rollout_status"),
        "ready": rollout.get("ready"),
        "candidate_variant_id": rollout.get("candidate_variant_id"),
        "champion_variant_id": rollout.get("champion_variant_id"),
        "stage_count": summary.get("stage_count"),
        "generated_at": rollout.get("generated_at"),
    }


def _rollout_check_summary(check: Mapping[str, object] | None) -> dict[str, object] | None:
    if check is None:
        return None
    stage = check.get("stage") if isinstance(check.get("stage"), dict) else {}
    return {
        "check_id": check.get("check_id"),
        "decision": check.get("decision"),
        "check_status": check.get("check_status"),
        "stage_index": stage.get("stage_index"),
        "generated_at": check.get("generated_at"),
    }


def _rollout_check_findings(
    experiment: str,
    *,
    rollout: Mapping[str, object],
    stage: Mapping[str, object],
    summary: Mapping[str, object],
    policy: Mapping[str, object],
    evidence: Mapping[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    stage_index = int(stage.get("stage_index") or 0)
    if rollout.get("ready") is not True:
        findings.append(
            _readiness_finding(
                "fail",
                "rollout-not-ready",
                experiment,
                "Rollout plan is not ready.",
                artifact_id=str(rollout.get("rollout_id") or ""),
            )
        )
    if stage_index > 1:
        previous = evidence.get("previous_check") if isinstance(evidence.get("previous_check"), dict) else None
        expected_previous = stage_index - 1
        if previous is None or int(previous.get("stage_index") or 0) != expected_previous:
            findings.append(
                _readiness_finding(
                    "fail",
                    "previous-stage-missing",
                    experiment,
                    "Previous rollout stage check is missing.",
                )
            )
        elif previous.get("decision") != "advance":
            findings.append(
                _readiness_finding(
                    "fail",
                    "previous-stage-not-advanced",
                    experiment,
                    "Previous rollout stage has not advanced.",
                    artifact_id=str(previous.get("check_id") or ""),
                )
            )
    min_outcomes = int(policy.get("min_stage_outcomes") or 0)
    candidate_outcomes = int(summary.get("candidate_outcome_count") or 0)
    if candidate_outcomes < min_outcomes:
        findings.append(
            _readiness_finding(
                "warn",
                "stage-observations-low",
                experiment,
                f"{candidate_outcomes} challenger outcome(s) found, required {min_outcomes}.",
            )
        )
    failed = int(summary.get("failed_candidate_outcomes") or 0)
    failed_ceiling = int(policy.get("max_stage_failed_outcomes") or 0)
    if failed > failed_ceiling:
        findings.append(
            _readiness_finding(
                "fail",
                "stage-failed-outcomes",
                experiment,
                f"{failed} challenger failed outcome(s) exceeds allowed {failed_ceiling}.",
            )
        )
    share_deviation = _summary_number(summary, "share_deviation")
    share_ceiling = _summary_number(policy, "max_share_deviation")
    if share_deviation is not None and share_ceiling is not None and share_deviation > share_ceiling:
        findings.append(
            _readiness_finding(
                "warn",
                "stage-share-deviation",
                experiment,
                "Observed challenger share differs from the rollout stage target.",
            )
        )
    metric_gap = _summary_number(summary, "metric_gap")
    delta_floor = _summary_number(policy, "min_metric_delta")
    if delta_floor is not None and metric_gap is not None and metric_gap < delta_floor:
        findings.append(
            _readiness_finding(
                "fail",
                "stage-metric-delta",
                experiment,
                f"Stage metric gap {metric_gap:.6g} is below required {delta_floor:.6g}.",
            )
        )
    budget = evidence.get("latest_budget") if isinstance(evidence.get("latest_budget"), dict) else None
    if policy.get("require_budget") and budget is None:
        findings.append(
            _readiness_finding("fail", "budget-missing", experiment, "No budget artifact was found.")
        )
    elif budget is not None and budget.get("budget_status") != "within-budget":
        findings.append(
            _readiness_finding(
                "fail",
                "budget-over",
                experiment,
                "Latest budget artifact is over configured limits.",
                artifact_id=str(budget.get("budget_id") or ""),
            )
        )
    readiness = evidence.get("latest_readiness") if isinstance(evidence.get("latest_readiness"), dict) else None
    if policy.get("require_readiness") and readiness is None:
        findings.append(
            _readiness_finding("fail", "readiness-missing", experiment, "No readiness artifact was found.")
        )
    elif readiness is not None and readiness.get("readiness_status") not in {"ready", "ready-with-warnings"}:
        findings.append(
            _readiness_finding(
                "fail",
                "readiness-blocked",
                experiment,
                "Latest readiness artifact is blocked.",
                artifact_id=str(readiness.get("readiness_id") or ""),
            )
        )
    drift = evidence.get("latest_drift") if isinstance(evidence.get("latest_drift"), dict) else None
    if policy.get("require_drift") and drift is None:
        findings.append(
            _readiness_finding("fail", "drift-missing", experiment, "No drift artifact was found.")
        )
    elif drift is not None:
        stable = drift.get("drift_status") == "stable" and drift.get("drift_detected") is not True
        if not stable:
            findings.append(
                _readiness_finding(
                    "fail" if policy.get("require_drift") else "warn",
                    "drift-not-stable",
                    experiment,
                    "Latest drift artifact is not stable.",
                    artifact_id=str(drift.get("drift_id") or ""),
                )
            )
    if not findings:
        findings.append(
            _readiness_finding(
                "pass",
                "stage-advance",
                experiment,
                "Rollout stage meets the configured advance policy.",
            )
        )
    return findings


def _rollout_check_decision(findings: list[dict[str, object]]) -> str:
    codes = {str(item.get("code") or "") for item in findings if item.get("severity") == "fail"}
    rollback_codes = {
        "stage-failed-outcomes",
        "stage-metric-delta",
        "budget-over",
        "readiness-blocked",
        "drift-not-stable",
    }
    if codes & rollback_codes:
        return "rollback"
    if codes:
        return "blocked"
    if any(item.get("code") == "stage-observations-low" for item in findings):
        return "hold"
    return "advance"


def _rollout_check_recommendations(
    decision: str,
    findings: list[dict[str, object]],
) -> list[str]:
    if decision == "advance":
        return ["Advance to the next rollout stage or complete the rollout if this was the final stage."]
    codes = {str(item.get("code") or "") for item in findings}
    recommendations: list[str] = []
    if decision == "hold":
        recommendations.append("Keep the current stage active until enough challenger outcomes are logged.")
    if decision == "rollback":
        recommendations.append("Return traffic to the champion and review stage evidence before retrying rollout.")
    if "rollout-not-ready" in codes:
        recommendations.append("Create a ready rollout plan before checking stages.")
    if "previous-stage-missing" in codes or "previous-stage-not-advanced" in codes:
        recommendations.append("Advance the previous rollout stage before checking this one.")
    if "stage-failed-outcomes" in codes:
        recommendations.append("Investigate challenger failures before continuing rollout.")
    if "stage-metric-delta" in codes:
        recommendations.append("Keep the challenger in analysis until stage metrics recover.")
    if "budget-missing" in codes or "budget-over" in codes:
        recommendations.append("Run agent-budget with the intended limits before advancing.")
    if "readiness-missing" in codes or "readiness-blocked" in codes:
        recommendations.append("Run agent-readiness and resolve findings before advancing.")
    if "drift-missing" in codes or "drift-not-stable" in codes:
        recommendations.append("Run agent-drift and resolve recent regressions before advancing.")
    return recommendations or ["Review rollout check findings before changing stage."]


def _evolve_step_record(
    vault: Path,
    step: str,
    status: str,
    *,
    artifact_type: str,
    artifact_id: str,
    artifact_status: str | None,
    path: object | None,
    report_path: object | None,
) -> dict[str, object]:
    record: dict[str, object] = {
        "step": _safe_label(step),
        "status": _safe_label(status),
        "artifact_type": _safe_label(artifact_type),
        "artifact_id": _safe_text_label(artifact_id, field="artifact_id", max_length=180),
    }
    if artifact_status:
        record["artifact_status"] = _safe_text_label(
            artifact_status,
            field="artifact_status",
            max_length=120,
        )
    if isinstance(path, Path):
        record["path"] = _relative_vault_path(vault, path)
    if isinstance(report_path, Path):
        record["report_path"] = _relative_vault_path(vault, report_path)
    return record


def _evolve_error_step(step: str, exc: Exception) -> dict[str, object]:
    return {
        "step": _safe_label(step),
        "status": "error",
        "error_type": _safe_text_label(exc.__class__.__name__, field="error_type", max_length=120),
        "message": _safe_text_label(_scrub_error_message(str(exc)), field="error message", max_length=220),
    }


def _scrub_error_message(message: str) -> str:
    text = _single_line(message) or "step failed"
    text = _OPENAI_STYLE_KEY_RE.sub("[redacted]", text)
    text = _SECRET_VALUE_RE.sub("[redacted]", text)
    if len(text) > 220:
        text = text[:217] + "..."
    return text


def _evolve_artifact_status(payload: object) -> str | None:
    if not isinstance(payload, Mapping):
        return None
    for key in (
        "budget_status",
        "drift_status",
        "readiness_status",
        "rollout_status",
        "promotion_status",
        "check_status",
        "gate_status",
        "quorum_status",
    ):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return _single_line(value)
    decision = payload.get("decision")
    if isinstance(decision, str) and decision.strip():
        return _single_line(decision)
    ready = payload.get("ready")
    if isinstance(ready, bool):
        return "ready" if ready else "not-ready"
    over_budget = payload.get("over_budget")
    if isinstance(over_budget, bool):
        return "over-budget" if over_budget else "within-budget"
    return None


def _evolve_summary(steps: list[dict[str, object]]) -> dict[str, object]:
    attention_statuses = {
        "blocked",
        "fail",
        "hold",
        "needs-review",
        "not-ready",
        "over-budget",
        "rollback",
        "stable-with-warnings",
        "drift-detected",
    }
    artifact_statuses = [str(item.get("artifact_status") or "") for item in steps]
    return {
        "step_count": len(steps),
        "written_steps": sum(1 for item in steps if item.get("status") == "written"),
        "failed_steps": sum(1 for item in steps if item.get("status") == "error"),
        "attention_steps": sum(
            1
            for status in artifact_statuses
            if status in attention_statuses or status.startswith("blocked")
        ),
        "artifacts": sum(1 for item in steps if item.get("artifact_id")),
    }


def _evolve_recommendations(
    steps: list[dict[str, object]],
    evolve_status: str,
) -> list[str]:
    failed = [str(item.get("step") or "") for item in steps if item.get("status") == "error"]
    if evolve_status == "complete":
        return ["Review readiness and rollout outputs, then continue staged rollout checks as outcomes arrive."]
    if evolve_status == "needs-review":
        attention = [
            str(item.get("step") or "")
            for item in steps
            if (
                str(item.get("artifact_status") or "")
                in {
                    "blocked",
                    "fail",
                    "hold",
                    "needs-review",
                    "not-ready",
                    "over-budget",
                    "rollback",
                    "stable-with-warnings",
                    "drift-detected",
                }
                or str(item.get("artifact_status") or "").startswith("blocked")
            )
        ]
        named = ", ".join(item for item in attention if item) or "child artifacts"
        return [f"Review non-passing evolve output from {named} before scaling traffic."]
    recommendations: list[str] = []
    if "compare" in failed:
        recommendations.append("Log more primary-metric outcomes before comparing variants.")
    if "memory" in failed:
        recommendations.append("Run agent-memory after outcome and failure metadata is available.")
    if "route" in failed:
        recommendations.append("Run lane or matrix plans before requiring lane-aware routing.")
    if "budget" in failed:
        recommendations.append("Run agent-budget with valid limits before budget-gated evolution.")
    if "drift" in failed:
        recommendations.append("Run agent-drift after enough baseline and recent outcome metadata is available.")
    if "promote" in failed:
        recommendations.append("Resolve promotion policy findings before planning rollout.")
    if "readiness" in failed:
        recommendations.append("Resolve readiness findings before scale-up.")
    if "rollout" in failed:
        recommendations.append("Create a ready promotion and readiness gate before rollout planning.")
    return recommendations or ["Review failed evolve steps and rerun the evolve pass."]


def _promotion_pareto_variants(
    suite_report: Mapping[str, object] | None,
    comparison: Mapping[str, object] | None,
) -> list[str]:
    for record in (suite_report, comparison):
        if not isinstance(record, Mapping):
            continue
        frontier = record.get("efficiency_frontier")
        if not isinstance(frontier, list):
            continue
        variants = [
            str(item["variant_id"])
            for item in frontier
            if isinstance(item, dict) and isinstance(item.get("variant_id"), str)
        ]
        if variants:
            return variants
    return []


def _metric_gap(
    champion_summary: Mapping[str, object] | None,
    candidate_summary: Mapping[str, object] | None,
    *,
    direction: str,
) -> float | None:
    champion = _summary_number(champion_summary, "primary_metric_mean")
    candidate = _summary_number(candidate_summary, "primary_metric_mean")
    if champion is None or candidate is None:
        return None
    gap = candidate - champion if direction == "maximize" else champion - candidate
    return round(gap, 6)


def _promotion_confidence(
    champion_summary: Mapping[str, object] | None,
    candidate_summary: Mapping[str, object] | None,
    *,
    metric_gap: float | None,
) -> dict[str, object]:
    champion_stderr = _summary_number(champion_summary, "primary_metric_stderr")
    candidate_stderr = _summary_number(candidate_summary, "primary_metric_stderr")
    if metric_gap is None or champion_stderr is None or candidate_stderr is None:
        return {
            "label": "unknown",
            "combined_stderr": None,
            "gap_to_stderr": None,
        }
    combined = math.sqrt(champion_stderr**2 + candidate_stderr**2)
    ratio = abs(metric_gap) / combined if combined else None
    if ratio is None:
        label = "deterministic"
    elif ratio >= 2:
        label = "strong"
    elif ratio >= 1:
        label = "moderate"
    else:
        label = "weak"
    return {
        "label": label,
        "combined_stderr": round(combined, 6),
        "gap_to_stderr": round(ratio, 6) if ratio is not None else None,
    }


def _summary_number(summary: Mapping[str, object] | None, key: str) -> float | None:
    if summary is None:
        return None
    value = summary.get(key)
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return float(value)
    return None


def _promotion_config(
    spec: ExperimentSpec,
    *,
    promoted_variant_id: str | None,
) -> dict[str, object]:
    config = spec.as_dict()
    if not promoted_variant_id:
        config["promotion_policy"] = "no-change"
        return config
    variants = []
    for variant in spec.variants:
        payload = variant.as_dict()
        payload["weight"] = 4.0 if variant.id == promoted_variant_id else 1.0
        variants.append(payload)
    config["variants"] = variants
    config["traffic_salt"] = f"{spec.traffic_salt}:promote:{promoted_variant_id}"
    config["promotion_policy"] = "champion-promotion"
    config["promoted_variant_id"] = promoted_variant_id
    return config


def _promotion_patch(
    spec: ExperimentSpec,
    candidate_config: Mapping[str, object],
) -> dict[str, object]:
    operations: list[dict[str, object]] = []
    if candidate_config.get("traffic_salt") != spec.traffic_salt:
        operations.append(
            {
                "op": "replace",
                "path": "/traffic_salt",
                "value": candidate_config["traffic_salt"],
            }
        )
    candidate_variants = candidate_config.get("variants")
    if isinstance(candidate_variants, list):
        for index, variant in enumerate(candidate_variants):
            if not isinstance(variant, dict):
                continue
            if index >= len(spec.variants):
                continue
            weight = variant.get("weight")
            if isinstance(weight, (int, float)) and weight != spec.variants[index].weight:
                operations.append(
                    {
                        "op": "replace",
                        "path": f"/variants/{index}/weight",
                        "value": float(weight),
                    }
                )
    return {
        "format": "json-patch",
        "operations": operations,
    }


def _promotion_recommendations(
    decision: Mapping[str, object],
    primary_metric: MetricSpec,
) -> list[str]:
    status = str(decision.get("status") or "unknown")
    reason = str(decision.get("reason") or "")
    evidence = decision.get("evidence") if isinstance(decision.get("evidence"), dict) else {}
    under_sampled = evidence.get("under_sampled_variants") if isinstance(evidence, dict) else []
    recommendations: list[str] = []
    if status == "ready":
        recommendations.append(
            "Review the proposed JSON patch, then apply it to the experiment config for the next loop."
        )
    elif status == "keep-champion":
        recommendations.append(
            "Keep the current champion allocation and continue periodic challenger sampling."
        )
    elif status == "blocked-by-gate":
        recommendations.append(
            "Run or repair agent-gate before promoting a challenger."
        )
    elif status == "blocked-by-suite-report":
        recommendations.append(
            "Run or complete agent-suite-report before promoting a challenger."
        )
    elif status == "blocked-by-pareto":
        recommendations.append(
            "Keep the candidate in exploration until it is Pareto-efficient on quality, cost, latency, and tokens."
        )
    elif status == "blocked-by-budget":
        recommendations.append(
            "Run agent-budget or lower experiment usage before promoting a challenger."
        )
    elif status == "blocked-by-balance":
        recommendations.append(
            "Run agent-balance and complete under-sampled cells before promoting a challenger."
        )
    elif status == "blocked-by-drift":
        recommendations.append(
            "Run agent-drift and resolve recent regressions before promoting a challenger."
        )
    elif status == "hold":
        recommendations.append(
            f"Keep the current allocation because the {primary_metric.name} gap is too small."
        )
    elif isinstance(under_sampled, list) and under_sampled:
        recommendations.append(
            "Collect more scored outcomes for under-sampled variants: "
            f"{', '.join(str(item) for item in under_sampled)}."
        )
    else:
        recommendations.append(
            f"Collect more outcomes with the {primary_metric.name} metric before promotion."
        )
    if reason:
        recommendations.append(reason)
    return recommendations


def _content_fingerprint(
    text: str | None,
    *,
    source_name: str | None = None,
) -> dict[str, object]:
    if text is None:
        return {
            "present": False,
            "chars": 0,
            "sha256": None,
            "source_name": _safe_source_name(source_name),
        }
    return {
        "present": True,
        "chars": len(text),
        "sha256": _hash_text(text),
        "source_name": _safe_source_name(source_name),
    }


def _safe_source_name(value: str | None) -> str | None:
    if not value:
        return None
    name = PurePath(str(value).replace("\\", "/")).name
    if not name:
        return None
    return _safe_text_label(name, field="source_name", max_length=120)


def _safe_prompt_fingerprint(value: Mapping[str, object]) -> dict[str, object]:
    return {
        "present": bool(value.get("present")),
        "chars": _non_negative_int(int(value.get("chars") or 0), field="prompt chars"),
        "sha256": _optional_safe_text(value.get("sha256"), field="prompt sha256", max_length=80),
        "source_name": _optional_safe_text(value.get("source_name"), field="source_name", max_length=120),
    }


def _safe_output_fingerprint(value: Mapping[str, object]) -> dict[str, object]:
    return {
        "present": bool(value.get("present")),
        "chars": _non_negative_int(int(value.get("chars") or 0), field="output chars"),
        "sha256": _optional_safe_text(value.get("sha256"), field="output sha256", max_length=80),
        "source_name": _optional_safe_text(value.get("source_name"), field="source_name", max_length=120),
    }


def _safe_settings(value: object) -> dict[str, object] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise ValueError("variant settings must be an object")
    settings: dict[str, object] = {}
    for raw_key, raw_value in value.items():
        key = _safe_label(str(raw_key))
        if _SENSITIVE_KEY_RE.search(key):
            raise ValueError(f"variant setting must not include sensitive key: {key}")
        settings[key] = _safe_scalar(raw_value, field=f"setting {key}")
    return settings or None


def _safe_scalar(value: object, *, field: str) -> object:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{field} must be finite")
        return value
    if isinstance(value, str):
        text = _safe_text_label(value, field=field, max_length=160)
        if _SECRET_VALUE_RE.search(text) or _OPENAI_STYLE_KEY_RE.search(text):
            raise ValueError(f"{field} appears to contain a secret")
        return text
    raise ValueError(f"{field} must be a string, number, or boolean")


def _normalize_metrics(metrics: Mapping[str, object]) -> dict[str, float]:
    if not isinstance(metrics, Mapping):
        raise ValueError("metrics must be a JSON object")
    normalized: dict[str, float] = {}
    for key, value in metrics.items():
        metric_name = _safe_label(str(key))
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"metric {metric_name} must be numeric")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"metric {metric_name} must be finite")
        normalized[metric_name] = number
    return normalized


def _normalize_usage(usage: Mapping[str, object] | None) -> dict[str, object]:
    if usage is None:
        return {}
    if not isinstance(usage, Mapping):
        raise ValueError("usage must be a JSON object")
    allowed = {
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "tool_calls",
        "latency_ms",
        "cost_usd",
    }
    unknown = sorted(str(key) for key in usage if str(key) not in allowed)
    if unknown:
        raise ValueError(f"unsupported usage field(s): {', '.join(unknown)}")
    normalized: dict[str, object] = {}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens", "tool_calls"):
        if key in usage and usage[key] is not None:
            normalized[key] = _non_negative_int(usage[key], field=key)
    if "total_tokens" not in normalized:
        prompt_tokens = normalized.get("prompt_tokens")
        completion_tokens = normalized.get("completion_tokens")
        if isinstance(prompt_tokens, int) and isinstance(completion_tokens, int):
            normalized["total_tokens"] = prompt_tokens + completion_tokens
    for key in ("latency_ms", "cost_usd"):
        if key in usage and usage[key] is not None:
            normalized[key] = round(_non_negative_number(usage[key], field=key), 6)
    return normalized


def _normalize_status(value: str) -> str:
    status = value.strip().lower()
    if status not in _ALLOWED_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(_ALLOWED_STATUSES))}")
    return status


def _positive_number(value: object, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a positive number")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{field} must be a positive finite number")
    return number


def _probability_open_unit(value: object, *, field: str) -> float:
    number = _finite_number(value, field=field)
    if number <= 0 or number >= 1:
        raise ValueError(f"{field} must be greater than 0 and less than 1")
    return number


def _finite_number(value: object, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number")
    return number


def _positive_int(value: object, *, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be a positive integer")
    if value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


def _optional_positive_int(value: object, *, field: str) -> int | None:
    if value is None:
        return None
    return _positive_int(value, field=field)


def _non_negative_int(value: object, *, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be a non-negative integer")
    if value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def _optional_non_negative_int(value: object, *, field: str) -> int | None:
    if value is None:
        return None
    return _non_negative_int(value, field=field)


def _non_negative_number(value: object, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a non-negative number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a non-negative finite number")
    return number


def _optional_non_negative_number(value: object, *, field: str) -> float | None:
    if value is None:
        return None
    return _non_negative_number(value, field=field)


def _ratio(value: object, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number from 0 to 1")
    number = float(value)
    if not math.isfinite(number) or number < 0 or number > 1:
        raise ValueError(f"{field} must be a number from 0 to 1")
    return number


def _optional_finite(value: object, *, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number")
    return number


def _bounded_ttl(value: object) -> int:
    ttl = _positive_int(value, field="claim TTL")
    if ttl > MAX_CLAIM_TTL_SECONDS:
        raise ValueError(f"claim TTL must be {MAX_CLAIM_TTL_SECONDS} seconds or fewer")
    return ttl


def _safe_provider(value: str) -> str:
    provider = value.strip().lower()
    if not _PROVIDER_RE.fullmatch(provider):
        raise ValueError("provider must be a short lowercase label")
    return provider


def _safe_label(value: str) -> str:
    label = value.strip()
    if not _LABEL_RE.fullmatch(label):
        raise ValueError(f"unsafe label: {value}")
    if _SENSITIVE_KEY_RE.search(label):
        raise ValueError(f"label must not look like a sensitive field: {value}")
    return label


def _safe_text_label(value: str, *, field: str, max_length: int = 120) -> str:
    text = _single_line(value)
    if not text:
        raise ValueError(f"{field} is required")
    if len(text) > max_length:
        raise ValueError(f"{field} must be {max_length} characters or fewer")
    if "\x00" in text:
        raise ValueError(f"{field} must not contain NUL bytes")
    if _SECRET_VALUE_RE.search(text) or _OPENAI_STYLE_KEY_RE.search(text):
        raise ValueError(f"{field} appears to contain a secret")
    return text


def _optional_safe_text(
    value: object,
    *,
    field: str,
    max_length: int = 120,
) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return _safe_text_label(text, field=field, max_length=max_length)


def _safe_short_lines(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("guardrails must be a list of strings")
    return [_safe_text_label(str(item), field="guardrail", max_length=160) for item in value]


def _normalize_direction(value: str) -> str:
    key = value.strip().lower().replace("-", "_")
    try:
        return _DIRECTIONS[key]
    except KeyError as exc:
        raise ValueError("primary_metric direction must be maximize or minimize") from exc


def _safe_run_id(value: str) -> str:
    run_id = value.strip()
    if not _RUN_ID_RE.fullmatch(run_id) or "/" in run_id or "\\" in run_id:
        raise ValueError("run id contains unsafe characters")
    return run_id


def _safe_plan_id(value: str) -> str:
    plan_id = value.strip()
    if not _RUN_ID_RE.fullmatch(plan_id) or "/" in plan_id or "\\" in plan_id:
        raise ValueError("plan id contains unsafe characters")
    return plan_id


def _relative_vault_path(vault: Path, path: Path) -> str:
    resolved_vault = vault.expanduser().resolve()
    resolved_path = path.expanduser().resolve()
    try:
        return resolved_path.relative_to(resolved_vault).as_posix()
    except ValueError as exc:
        raise ValueError(f"agent artifact must stay inside the vault: {resolved_path}") from exc


def _now() -> str:
    return _utc_now().isoformat()
