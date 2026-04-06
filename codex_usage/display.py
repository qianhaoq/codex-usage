"""Terminal display helpers for usage reports."""

import json
import sys
from datetime import date, datetime, timezone

from .db import get_rate_limit_info
from .report import DayStats, Summary


def _fmt_tokens(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def _fmt_cost(usd: float | None) -> str:
    if usd is None:
        return "n/a"
    if usd < 0.01:
        return f"${usd:.4f}"
    return f"${usd:.2f}"


def _bar(fraction: float, width: int = 20) -> str:
    filled = round(fraction * width)
    filled = max(0, min(width, filled))
    return "█" * filled + "░" * (width - filled)


# ANSI colors
_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_GREEN = "\033[32m"
_CYAN = "\033[36m"
_YELLOW = "\033[33m"
_RED = "\033[31m"


def _color(text: str, *codes: str) -> str:
    if not sys.stdout.isatty():
        return text
    return "".join(codes) + text + _RESET


def print_summary(summary: Summary, title: str = "Usage Summary") -> None:
    print()
    print(_color(f"  {title}", _BOLD, _CYAN))
    print(_color("  " + "─" * 46, _DIM))

    print(f"  Sessions   {_color(str(summary.total_sessions), _BOLD)}")
    print(f"  Tokens     {_color(_fmt_tokens(summary.total_tokens), _BOLD)}")
    print(f"  Est. Cost  {_color(_fmt_cost(summary.total_cost_usd), _BOLD, _GREEN)}")

    if summary.models:
        print()
        print(_color("  By Model", _DIM))
        max_tokens = max(summary.models.values())
        for model, tokens in sorted(summary.models.items(), key=lambda x: -x[1]):
            bar = _bar(tokens / max_tokens, width=16)
            cost = None
            from .pricing import estimate_cost_usd
            cost = estimate_cost_usd(tokens, model if model != "unknown" else None)
            cost_str = _fmt_cost(cost)
            print(f"  {bar} {_color(_fmt_tokens(tokens), _BOLD):>8}  {cost_str:>8}  {model}")

    print(_color("  " + "─" * 46, _DIM))


def print_daily(summary: Summary, days: int = 7) -> None:
    if not summary.days:
        print("  No data.")
        return

    print()
    print(_color("  Daily Breakdown", _BOLD, _CYAN))
    print(_color("  " + "─" * 46, _DIM))

    sorted_days = sorted(summary.days.keys(), reverse=True)[:days]
    max_tokens = max(summary.days[d].tokens for d in sorted_days) or 1

    for d in sorted(sorted_days):
        stats = summary.days[d]
        bar = _bar(stats.tokens / max_tokens, width=14)
        cost_str = _fmt_cost(stats.cost_usd)
        is_today = d == datetime.now(tz=timezone.utc).astimezone().date()
        day_label = _color(str(d), _BOLD) if is_today else str(d)
        print(
            f"  {day_label}  {bar} "
            f"{_color(_fmt_tokens(stats.tokens), _BOLD):>8}  "
            f"{cost_str:>8}  "
            f"{_color(str(stats.sessions) + ' sess', _DIM)}"
        )

    print(_color("  " + "─" * 46, _DIM))


def print_rate_limits() -> None:
    info = get_rate_limit_info()
    if not info:
        return

    print()
    print(_color("  Rate Limits", _BOLD, _CYAN))
    print(_color("  " + "─" * 46, _DIM))

    primary = info.get("primary", {})
    secondary = info.get("secondary", {})

    if primary:
        pct = primary.get("used_percent", 0)
        win = primary.get("window_minutes", 300)
        bar = _bar(pct / 100, width=16)
        color = _RED if pct > 80 else _YELLOW if pct > 50 else _GREEN
        print(f"  {win}m window  {bar} {_color(f'{pct:.0f}%', color)}")

    if secondary:
        pct = secondary.get("used_percent", 0)
        win = secondary.get("window_minutes", 10080)
        bar = _bar(pct / 100, width=16)
        color = _RED if pct > 80 else _YELLOW if pct > 50 else _GREEN
        days = win // 1440
        print(f"  {days}d window   {bar} {_color(f'{pct:.0f}%', color)}")

    credits = info.get("credits") or {}
    if credits.get("unlimited"):
        print(f"  Credits    {_color('unlimited', _GREEN)}")
    elif credits.get("balance") is not None:
        print(f"  Credits    {_color(_fmt_cost(credits['balance']), _GREEN)}")

    print(_color("  " + "─" * 46, _DIM))


def print_json(summary: Summary) -> None:
    data = {
        "total_sessions": summary.total_sessions,
        "total_tokens": summary.total_tokens,
        "total_cost_usd": summary.total_cost_usd,
        "models": summary.models,
        "days": {
            str(d): {
                "sessions": s.sessions,
                "tokens": s.tokens,
                "cost_usd": s.cost_usd,
                "models": s.models,
            }
            for d, s in sorted(summary.days.items())
        },
    }
    print(json.dumps(data, indent=2))
