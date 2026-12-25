"""Persistent SQLite offline batch queue mirroring firmware acknowledgement semantics."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class QueuedBatch:
    batch_id: str
    session_id: str
    batch_sequence: int
    payload: dict[str, Any]
    created_at_utc: str
    attempts: int


class LocalBatchQueue:
    """ACID SQLite buffer retaining batches until matching server acknowledgement."""

    def __init__(self, db_path: str | Path = "./sim_queue.sqlite3") -> None:
        self._db_path = str(db_path)
        if self._db_path != ":memory:":
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS pending_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT UNIQUE NOT NULL,
                session_id TEXT NOT NULL,
                batch_sequence INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                created_at_utc TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS rejected_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                rejected_at_utc TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def enqueue(self, payload: dict[str, Any]) -> None:
        created_at = payload.get("created_at_device_utc") or _utc_now_iso()
        self._conn.execute(
            """
            INSERT OR IGNORE INTO pending_batches
                (batch_id, session_id, batch_sequence, payload_json, created_at_utc, attempts)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (
                str(payload["batch_id"]),
                str(payload["session_id"]),
                int(payload["batch_sequence"]),
                json.dumps(payload),
                str(created_at),
            ),
        )
        self._conn.commit()

    def peek_pending(self, limit: int = 10) -> list[QueuedBatch]:
        rows = self._conn.execute(
            """
            SELECT batch_id, session_id, batch_sequence, payload_json, created_at_utc, attempts
            FROM pending_batches
            ORDER BY id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            QueuedBatch(
                batch_id=str(row["batch_id"]),
                session_id=str(row["session_id"]),
                batch_sequence=int(row["batch_sequence"]),
                payload=json.loads(str(row["payload_json"])),
                created_at_utc=str(row["created_at_utc"]),
                attempts=int(row["attempts"]),
            )
            for row in rows
        ]

    def record_attempt(self, batch_id: str) -> None:
        self._conn.execute(
            "UPDATE pending_batches SET attempts = attempts + 1 WHERE batch_id = ?",
            (batch_id,),
        )
        self._conn.commit()

    def ack(self, batch_id: str) -> bool:
        cursor = self._conn.execute("DELETE FROM pending_batches WHERE batch_id = ?", (batch_id,))
        self._conn.commit()
        return cursor.rowcount > 0

    def mark_rejected(self, batch_id: str, reason: str) -> bool:
        row = self._conn.execute(
            "SELECT payload_json FROM pending_batches WHERE batch_id = ?",
            (batch_id,),
        ).fetchone()
        if row is None:
            return False
        self._conn.execute(
            """
            INSERT INTO rejected_batches (batch_id, reason, payload_json, rejected_at_utc)
            VALUES (?, ?, ?, ?)
            """,
            (batch_id, reason[:500], str(row["payload_json"]), _utc_now_iso()),
        )
        self._conn.execute("DELETE FROM pending_batches WHERE batch_id = ?", (batch_id,))
        self._conn.commit()
        return True

    def pending_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM pending_batches").fetchone()
        return int(row[0]) if row is not None else 0

    def rejected_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM rejected_batches").fetchone()
        return int(row[0]) if row is not None else 0

    def oldest_pending_utc(self) -> str | None:
        row = self._conn.execute(
            "SELECT created_at_utc FROM pending_batches ORDER BY id ASC LIMIT 1"
        ).fetchone()
        return str(row[0]) if row is not None else None

    def close(self) -> None:
        self._conn.close()
