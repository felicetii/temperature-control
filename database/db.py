from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parents[1] / "temperature_control.db"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('Câmara fria','Geladeira')),
            location TEXT NOT NULL DEFAULT '',
            min_low REAL NOT NULL,
            min_high REAL NOT NULL,
            max_low REAL NOT NULL,
            max_high REAL NOT NULL,
            schedule_days TEXT NOT NULL DEFAULT '0,1,2,3,4,5,6',
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK(min_low <= min_high),
            CHECK(max_low <= max_high)
        );

        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipment_id INTEGER NOT NULL REFERENCES equipment(id),
            measurement_date TEXT NOT NULL,
            measurement_time TEXT NOT NULL,
            min_temp REAL NOT NULL,
            max_temp REAL NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(equipment_id, measurement_date),
            CHECK(min_temp <= max_temp)
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipment_id INTEGER NOT NULL REFERENCES equipment(id),
            measurement_id INTEGER REFERENCES measurements(id),
            kind TEXT NOT NULL,
            variable TEXT NOT NULL,
            severity TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pendente',
            observation TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(measurement_id, kind, variable)
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity TEXT NOT NULL,
            entity_id INTEGER,
            action TEXT NOT NULL,
            before_json TEXT,
            after_json TEXT,
            details TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_measurements_date
            ON measurements(measurement_date);
        CREATE INDEX IF NOT EXISTS idx_measurements_equipment
            ON measurements(equipment_id, measurement_date);
        CREATE INDEX IF NOT EXISTS idx_alerts_status
            ON alerts(status, created_at);
        """)
        conn.commit()


def audit(entity: str, entity_id: int | None, action: str,
          before: dict[str, Any] | None = None,
          after: dict[str, Any] | None = None, details: str = "") -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO audit_log(entity, entity_id, action, before_json,
               after_json, details) VALUES (?, ?, ?, ?, ?, ?)""",
            (entity, entity_id, action,
             json.dumps(before, ensure_ascii=False, default=str) if before else None,
             json.dumps(after, ensure_ascii=False, default=str) if after else None,
             details),
        )
        conn.commit()


def rows(query: str, params: tuple = ()) -> list[sqlite3.Row]:
    with connect() as conn:
        return conn.execute(query, params).fetchall()


def row(query: str, params: tuple = ()) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute(query, params).fetchone()
