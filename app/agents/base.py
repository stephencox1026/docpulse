"""Ops agents — independent, rule-based, offline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentContext:
    run_date: str
    settings: Any


@dataclass
class AgentItem:
    kind: str  # insight | next_step | flag
    severity: str = "info"  # info | warning | critical
    title: str = ""
    body: str = ""
    related_title: str | None = None
    related_record_id: int | None = None
    # next_step fields
    priority: int | None = None
    action: str | None = None
    owner_role: str | None = None
    urgency: str | None = None
    rationale: str | None = None
    # flag fields
    flag_type: str | None = None


@dataclass
class AgentResult:
    agent: str
    status: str  # ok | error
    summary: str
    items: list[AgentItem] = field(default_factory=list)
    error: str | None = None


class BaseAgent:
    name: str = "base"

    def run(self, ctx: AgentContext) -> AgentResult:
        raise NotImplementedError
