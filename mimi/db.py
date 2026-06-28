"""Deal intake DB — deals table in the existing compliance.db."""
import sqlite3
import os
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "backend", "data", "compliance.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_deals_table():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS deals (
            id              TEXT PRIMARY KEY,
            company_name    TEXT NOT NULL,
            contact_person  TEXT,
            sector          TEXT,
            deal_type       TEXT DEFAULT 'Advisory',
            stage           TEXT DEFAULT 'Lead',
            deal_size_myr   REAL,
            kyc_status      TEXT DEFAULT 'pending',
            kyc_risk        TEXT,
            compliance_flag TEXT,
            slack_channel   TEXT,
            slack_thread_ts TEXT,
            notes           TEXT,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    try:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(deals)").fetchall()]
        legacy_col = "deal_size_" + "usd"
        if "deal_size_myr" not in columns:
            conn.execute("ALTER TABLE deals ADD COLUMN deal_size_myr REAL")
        if legacy_col in columns:
            conn.execute(f"UPDATE deals SET deal_size_myr = COALESCE(deal_size_myr, {legacy_col})")
        conn.commit()
    except Exception:
        pass
    conn.close()


def insert_deal(deal: dict) -> dict:
    from uuid import uuid4
    conn = get_conn()
    deal_id = f"DEAL-{uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO deals (id, company_name, contact_person, sector, deal_type,
           stage, deal_size_myr, slack_channel, slack_thread_ts, notes, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (deal_id, deal.get("company_name", ""), deal.get("contact_person", ""),
         deal.get("sector", ""), deal.get("deal_type", "Advisory"),
         deal.get("stage", "Lead"), deal.get("deal_size_myr"),
         deal.get("slack_channel", ""), deal.get("slack_thread_ts", ""),
         deal.get("notes", ""), now, now),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    conn.close()
    return dict(row)


def update_deal(deal_id: str, updates: dict):
    conn = get_conn()
    sets = []
    vals = []
    for k, v in updates.items():
        sets.append(f"{k} = ?")
        vals.append(v)
    sets.append("updated_at = ?")
    vals.append(datetime.now(timezone.utc).isoformat())
    vals.append(deal_id)
    conn.execute(f"UPDATE deals SET {', '.join(sets)} WHERE id = ?", vals)
    conn.commit()
    conn.close()


def get_deal(deal_id: str) -> dict | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def list_deals(stage: str | None = None, limit: int = 20) -> list:
    conn = get_conn()
    q = "SELECT * FROM deals"
    params = []
    if stage:
        q += " WHERE stage = ?"
        params.append(stage)
    q += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_pipeline_summary() -> dict:
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM deals").fetchone()[0]
    by_stage = {}
    for row in conn.execute("SELECT stage, COUNT(*) as cnt FROM deals GROUP BY stage").fetchall():
        by_stage[row[0]] = row[1]
    by_kyc = {}
    for row in conn.execute("SELECT kyc_status, COUNT(*) as cnt FROM deals GROUP BY kyc_status").fetchall():
        by_kyc[row[0]] = row[1]
    recent = conn.execute("SELECT * FROM deals ORDER BY created_at DESC LIMIT 5").fetchall()
    conn.close()
    return {
        "total_deals": total,
        "by_stage": by_stage,
        "by_kyc_status": by_kyc,
        "recent_deals": [dict(r) for r in recent],
    }


# Init on import
init_deals_table()
