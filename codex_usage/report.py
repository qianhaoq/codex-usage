"""Aggregate session data into usage reports."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

from .db import Session, iter_sessions
from .pricing import estimate_cost_usd


@dataclass
class DayStats:
    date: date
    sessions: int = 0
    tokens: int = 0
    cost_usd: Optional[float] = None
    models: Dict[str, int] = field(default_factory=dict)

    def add(self, session: Session) -> None:
        self.sessions += 1
        self.tokens += session.tokens_used
        model_key = session.model or "unknown"
        self.models[model_key] = self.models.get(model_key, 0) + session.tokens_used

    def finalize_cost(self) -> None:
        total_cost = 0.0
        has_price = False
        for model, tokens in self.models.items():
            c = estimate_cost_usd(tokens, model if model != "unknown" else None)
            if c is not None:
                total_cost += c
                has_price = True
        self.cost_usd = total_cost if has_price else None


@dataclass
class Summary:
    total_sessions: int = 0
    total_tokens: int = 0
    total_cost_usd: Optional[float] = None
    models: Dict[str, int] = field(default_factory=dict)
    days: Dict[date, DayStats] = field(default_factory=dict)

    def add(self, session: Session) -> None:
        self.total_sessions += 1
        self.total_tokens += session.tokens_used
        model_key = session.model or "unknown"
        self.models[model_key] = self.models.get(model_key, 0) + session.tokens_used

        # Use local timezone for day bucketing so daily breakdown matches user's clock
        day = session.created_at.astimezone().date()
        if day not in self.days:
            self.days[day] = DayStats(date=day)
        self.days[day].add(session)

    def finalize(self) -> None:
        total_cost = 0.0
        has_price = False
        for model, tokens in self.models.items():
            c = estimate_cost_usd(tokens, model if model != "unknown" else None)
            if c is not None:
                total_cost += c
                has_price = True
        self.total_cost_usd = total_cost if has_price else None
        for day_stats in self.days.values():
            day_stats.finalize_cost()


def build_summary(since: Optional[datetime] = None, until: Optional[datetime] = None) -> Summary:
    summary = Summary()
    for session in iter_sessions(since=since, until=until):
        summary.add(session)
    summary.finalize()
    return summary


def _local_midnight(dt: datetime) -> datetime:
    """Return midnight in local timezone, expressed as UTC-aware datetime."""
    local = dt.astimezone()
    midnight_local = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight_local.astimezone(timezone.utc)


def today_range() -> Tuple[datetime, datetime]:
    now = datetime.now(tz=timezone.utc)
    return _local_midnight(now), now


def week_range() -> Tuple[datetime, datetime]:
    now = datetime.now(tz=timezone.utc)
    start = _local_midnight(now - timedelta(days=7))
    return start, now


def month_range() -> Tuple[datetime, datetime]:
    now = datetime.now(tz=timezone.utc)
    local_now = now.astimezone()
    month_start_local = local_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return month_start_local.astimezone(timezone.utc), now
