"""SQLite-backed application tracker.

One row per job the fetch/filter pipeline has surfaced. Status moves through:
new -> tailoring -> ready_to_apply -> applied -> interviewing -> offer / rejected / withdrawn
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from jobbot.config import DB_PATH
from jobbot.models import Job

VALID_STATUSES = {
    "new", "tailoring", "ready_to_apply", "applied",
    "interviewing", "offer", "rejected", "withdrawn",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedupe_key TEXT UNIQUE NOT NULL,
    source TEXT NOT NULL,
    company TEXT NOT NULL,
    title TEXT NOT NULL,
    location TEXT,
    url TEXT,
    description TEXT,
    salary_text TEXT,
    match_reasons TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    applied_at TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(_SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_job(job: Job, match_reasons: list[str] | None = None) -> tuple[int, bool]:
    """Insert a job if new; leave an existing row untouched (besides refreshed
    description/url) so manual status edits are never clobbered by a re-fetch.
    Returns (row_id, was_new)."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT id FROM applications WHERE dedupe_key = ?", (job.dedupe_key,)
        ).fetchone()
        if row:
            conn.execute(
                """UPDATE applications SET description = ?, url = ?, updated_at = ?
                   WHERE dedupe_key = ?""",
                (job.description, job.url, _now(), job.dedupe_key),
            )
            return row["id"], False

        cur = conn.execute(
            """INSERT INTO applications
               (dedupe_key, source, company, title, location, url, description,
                salary_text, match_reasons, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)""",
            (
                job.dedupe_key, job.source, job.company, job.title, job.location,
                job.url, job.description, job.salary_text,
                "; ".join(match_reasons or []), _now(), _now(),
            ),
        )
        return cur.lastrowid, True


def list_jobs(status: str | None = None) -> list[sqlite3.Row]:
    with _connect() as conn:
        if status:
            return conn.execute(
                "SELECT * FROM applications WHERE status = ? ORDER BY created_at DESC", (status,)
            ).fetchall()
        return conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()


def get_job(dedupe_key: str) -> sqlite3.Row | None:
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM applications WHERE dedupe_key = ?", (dedupe_key,)
        ).fetchone()


def update_status(dedupe_key: str, status: str, notes: str | None = None) -> bool:
    if status not in VALID_STATUSES:
        raise ValueError(f"invalid status {status!r}; must be one of {sorted(VALID_STATUSES)}")
    with _connect() as conn:
        fields = ["status = ?", "updated_at = ?"]
        params: list = [status, _now()]
        if status == "applied":
            fields.append("applied_at = ?")
            params.append(_now())
        if notes is not None:
            fields.append("notes = ?")
            params.append(notes)
        params.append(dedupe_key)
        cur = conn.execute(
            f"UPDATE applications SET {', '.join(fields)} WHERE dedupe_key = ?", params
        )
        return cur.rowcount > 0
