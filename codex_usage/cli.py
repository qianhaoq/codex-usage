"""CLI entry point for codex-usage."""

import argparse
import sys
from datetime import datetime, timezone


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="codex-usage",
        description="Token usage tracker for Codex CLI",
    )
    parser.add_argument(
        "period",
        nargs="?",
        choices=["today", "week", "month", "all"],
        default="week",
        help="Time period to report (default: week)",
    )
    parser.add_argument(
        "--daily",
        action="store_true",
        help="Show daily breakdown",
    )
    parser.add_argument(
        "--rate-limits",
        action="store_true",
        help="Show current rate limit usage",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=14,
        metavar="N",
        help="Number of days to show in daily breakdown (default: 14, min: 1)",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    if args.days < 1:
        print("Error: --days must be at least 1", file=sys.stderr)
        sys.exit(2)

    from .report import build_summary, month_range, today_range, week_range

    now = datetime.now(tz=timezone.utc)

    if args.period == "today":
        since, until = today_range()
        title = "Today"
    elif args.period == "week":
        since, until = week_range()
        title = "Last 7 Days"
    elif args.period == "month":
        since, until = month_range()
        title = "This Month"
    else:  # all
        since, until = None, None
        title = "All Time"

    try:
        summary = build_summary(since=since, until=until)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        print("Make sure Codex CLI is installed and has been used at least once.", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        from .display import print_json
        print_json(summary)
        return

    from .display import print_daily, print_rate_limits, print_summary

    print_summary(summary, title=title)

    if args.daily or args.period in ("week", "month", "all"):
        print_daily(summary, days=args.days)

    if args.rate_limits:
        print_rate_limits()

    print()


if __name__ == "__main__":
    main()
