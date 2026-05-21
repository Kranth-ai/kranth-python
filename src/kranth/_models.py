"""Plain dataclasses for every shape the Kranth API speaks.

Kept dataclass-free of pydantic + msgspec to stay zero-extra-deps. Every
field on every response is annotated; missing fields default to None.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

SimStatus = Literal["queued", "running", "complete", "failed", "canceled"]
AuthSource = Literal["api_key", "nexus"]


@dataclass
class ModelInfo:
    id: str
    tier: str
    display_name: str
    provider: str
    credits_per_100_personas: int
    plan_min: str


@dataclass
class Me:
    user_id: str
    org_id: str
    auth_source: AuthSource


@dataclass
class SimSummary:
    id: str
    org_id: str
    created_by: str
    status: SimStatus
    idea_text: str
    persona_count: int
    personas_done: int
    model_tier: str
    credits_charged: int
    avg_sentiment: float | None
    error_message: str | None
    started_at: str | None
    completed_at: str | None
    created_at: str
    report: dict[str, Any] | None = None


@dataclass
class CreateSimResponse:
    sim_id: str
    status: str
    model_tier: str
    credits_charged: int
    persona_count: int


@dataclass
class ListSimsResponse:
    sims: list[SimSummary]
    next_cursor: str | None


@dataclass
class ApiKey:
    id: str
    name: str
    prefix: str
    last_used_at: str | None
    revoked_at: str | None
    created_at: str


@dataclass
class CreateApiKeyResponse:
    id: str
    name: str
    prefix: str
    key: str
    created_at: str


@dataclass
class Usage:
    plan: str
    monthly_cap: int
    credits_consumed: int
    credits_remaining: int
    period_start: str


@dataclass
class VerdictReport:
    sentiment_score: float
    hostile_count: int
    aligned_count: int
    neutral_count: int
    themes: list[str]
    top_objections: list[str]
    representative_quotes: list[str]


@dataclass
class SimEvent:
    kind: str          # sim.started | persona.ready | reaction.partial | ... | sim.complete | sim.failed
    sim_id: str
    data: dict[str, Any] = field(default_factory=dict)
