import json
import sqlite3
import time
from pathlib import Path
from typing import Any

DB_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "trustai.db"


def _get_conn() -> sqlite3.Connection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_type TEXT NOT NULL,
            target_preview TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            risk_score INTEGER NOT NULL,
            category TEXT NOT NULL,
            indicators_json TEXT NOT NULL,
            explanation TEXT NOT NULL,
            recommendations_json TEXT NOT NULL,
            created_at REAL NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def save_scan(
    scan_type: str,
    target_preview: str,
    risk_level: str,
    risk_score: int,
    category: str,
    indicators: list[str],
    explanation: str,
    recommendations: list[str],
) -> dict[str, Any]:
    """Persist a completed scan to SQLite and return the saved record."""
    now = time.time()
    preview = (target_preview or "").strip().replace("\n", " ")[:140]
    with _get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO scans (
                scan_type, target_preview, risk_level, risk_score, category,
                indicators_json, explanation, recommendations_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scan_type,
                preview,
                risk_level,
                int(risk_score),
                category,
                json.dumps(indicators),
                explanation,
                json.dumps(recommendations),
                now,
            ),
        )
        scan_id = cur.lastrowid
    return {
        "id": scan_id,
        "scan_type": scan_type,
        "target_preview": preview,
        "risk_level": risk_level,
        "risk_score": int(risk_score),
        "category": category,
        "indicators": indicators,
        "explanation": explanation,
        "recommendations": recommendations,
        "created_at": now,
    }


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "scan_type": row["scan_type"],
        "target_preview": row["target_preview"],
        "risk_level": row["risk_level"],
        "risk_score": row["risk_score"],
        "category": row["category"],
        "indicators": json.loads(row["indicators_json"]),
        "explanation": row["explanation"],
        "recommendations": json.loads(row["recommendations_json"]),
        "created_at": row["created_at"],
    }


def list_history(
    scan_type: str | None = None,
    risk_level: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return recent scans filtered optionally by scan_type and risk_level."""
    clauses = []
    params: list[Any] = []
    if scan_type and scan_type != "all":
        clauses.append("scan_type = ?")
        params.append(scan_type)
    if risk_level and risk_level != "all":
        clauses.append("risk_level = ?")
        params.append(risk_level)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(limit, 200)))
    with _get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM scans {where} ORDER BY created_at DESC LIMIT ?",
            params,
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_dashboard_stats() -> dict[str, Any]:
    """Return aggregate scan counts, risk distribution, and recent activity."""
    with _get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0]
        by_risk_rows = conn.execute(
            "SELECT risk_level, COUNT(*) AS cnt FROM scans GROUP BY risk_level"
        ).fetchall()
        by_type_rows = conn.execute(
            "SELECT scan_type, COUNT(*) AS cnt FROM scans GROUP BY scan_type"
        ).fetchall()
        recent_rows = conn.execute(
            "SELECT * FROM scans ORDER BY created_at DESC LIMIT 6"
        ).fetchall()

    risk_counts = {"Low": 0, "Medium": 0, "High": 0}
    for r in by_risk_rows:
        if r["risk_level"] in risk_counts:
            risk_counts[r["risk_level"]] = r["cnt"]

    type_counts = {"text": 0, "url": 0, "email": 0}
    for r in by_type_rows:
        if r["scan_type"] in type_counts:
            type_counts[r["scan_type"]] = r["cnt"]

    return {
        "total_scans": total,
        "risk_distribution": risk_counts,
        "type_distribution": type_counts,
        "recent_scans": [_row_to_dict(r) for r in recent_rows],
    }
