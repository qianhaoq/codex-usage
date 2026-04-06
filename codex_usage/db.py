"""Read usage data from Codex CLI's SQLite database."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional


@dataclass
class Session:
    id: str
    title: str
    model: Optional[str]
    tokens_used: int
    created_at: datetime
    updated_at: datetime
    cwd: str
    source: str
    cli_version: str


def _codex_home() -> Path:
    home = Path.home() / ".codex"
    if not home.exists():
        raise FileNotFoundError(f"Codex home not found: {home}")
    return home


def _db_path() -> Path:
    """Return the highest-versioned state_N.sqlite found in ~/.codex/."""
    codex_home = _codex_home()
    candidates = sorted(
        codex_home.glob("state_*.sqlite"),
        key=lambda p: int(p.stem.split("_")[1]) if p.stem.split("_")[1].isdigit() else 0,
        reverse=True,
    )
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Codex state database not found in ~/.codex/")


def _check_schema(conn: sqlite3.Connection) -> None:
    """Raise a clear error if the threads table is missing expected columns."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(threads)")}
    required = {"id", "tokens_used", "created_at", "updated_at", "archived"}
    missing = required - cols
    if missing:
        raise RuntimeError(
            f"Unexpected database schema — missing columns: {missing}. "
            "Your Codex CLI version may not be compatible with this tool."
        )


def iter_sessions(since: Optional[datetime] = None, until: Optional[datetime] = None) -> Iterator[Session]:
    """Yield Session records from the Codex state database.

    Filtering is by created_at (session start time). Sessions started before
    the window but still active are excluded — tokens_used reflects the full
    session lifetime, not just the window period.
    """
    db = _db_path()
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        _check_schema(conn)
        query = """
            SELECT id, title, model, tokens_used, created_at, updated_at,
                   cwd, source, cli_version
            FROM threads
            WHERE tokens_used > 0
              AND archived = 0
        """
        params: list = []
        if since is not None:
            query += " AND created_at >= ?"
            params.append(int(since.timestamp()))
        if until is not None:
            query += " AND created_at < ?"
            params.append(int(until.timestamp()))
        query += " ORDER BY created_at DESC"

        for row in conn.execute(query, params):
            yield Session(
                id=row["id"],
                title=row["title"] or "",
                model=row["model"],
                tokens_used=row["tokens_used"],
                created_at=datetime.fromtimestamp(row["created_at"], tz=timezone.utc),
                updated_at=datetime.fromtimestamp(row["updated_at"], tz=timezone.utc),
                cwd=row["cwd"] or "",
                source=row["source"] or "",
                cli_version=row["cli_version"] or "",
            )
    finally:
        conn.close()


def get_rate_limit_info() -> Optional[dict]:
    """Extract the most recent rate limit info from rollout JSONL files."""
    codex_home = _codex_home()
    sessions_dir = codex_home / "sessions"
    if not sessions_dir.exists():
        return None

    # Sort by mtime descending so we check the newest files first
    rollout_files = sorted(
        sessions_dir.rglob("rollout-*.jsonl"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

    for rollout_file in rollout_files[:10]:
        last_rate_limits = None
        try:
            with open(rollout_file, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if (
                        obj.get("type") == "event_msg"
                        and obj.get("payload", {}).get("type") == "token_count"
                    ):
                        last_rate_limits = obj["payload"].get("rate_limits")
            if last_rate_limits is not None:
                return last_rate_limits
        except OSError:
            continue
    return None
