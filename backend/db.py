import sqlite3
import os
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "compliance.db"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    os.makedirs(DB_PATH.parent, exist_ok=True)
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id           TEXT PRIMARY KEY,
            title        TEXT NOT NULL,
            doc_type     TEXT,
            description  TEXT,
            content      TEXT DEFAULT '',
            version      INTEGER DEFAULT 1,
            last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_by   TEXT,
            google_doc_id TEXT,
            google_doc_url TEXT
        );

        CREATE TABLE IF NOT EXISTS document_paragraphs (
            id            TEXT PRIMARY KEY,
            doc_id        TEXT REFERENCES documents(id),
            order_index   REAL NOT NULL,
            heading_level INTEGER DEFAULT 0,
            text          TEXT NOT NULL,
            is_deleted    INTEGER DEFAULT 0,
            last_updated  DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_by    TEXT DEFAULT 'seed'
        );

        CREATE TABLE IF NOT EXISTS regulations (
            id              TEXT PRIMARY KEY,
            source          TEXT NOT NULL,
            doc_type        TEXT NOT NULL,
            tier            INTEGER DEFAULT 1,
            title           TEXT NOT NULL,
            published_date  DATE,
            scraped_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            raw_url         TEXT,
            pdf_url         TEXT,
            content_hash    TEXT UNIQUE,
            full_text       TEXT,
            impact_level    TEXT,
            impact_summary  TEXT,
            affected_doc_id TEXT REFERENCES documents(id),
            affected_areas  TEXT,
            confidence      REAL,
            slack_sent      INTEGER DEFAULT 0,
            status          TEXT DEFAULT 'pending'
        );

        CREATE TABLE IF NOT EXISTS document_diffs (
            id              TEXT PRIMARY KEY,
            regulation_id   TEXT REFERENCES regulations(id),
            doc_id          TEXT REFERENCES documents(id),
            paragraph_id    TEXT REFERENCES document_paragraphs(id),
            change_type     TEXT,
            original_text   TEXT,
            proposed_text   TEXT,
            final_text      TEXT,
            reason          TEXT,
            confidence      REAL,
            status          TEXT DEFAULT 'pending',
            reviewed_by     TEXT,
            reviewed_at     DATETIME,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS obligations (
            id              TEXT PRIMARY KEY,
            title           TEXT NOT NULL,
            type            TEXT,
            jurisdiction    TEXT,
            frequency       TEXT,
            next_deadline   DATE,
            owner           TEXT,
            status          TEXT DEFAULT 'pending',
            regulation_id   TEXT REFERENCES regulations(id),
            form_reference  TEXT,
            notes           TEXT,
            priority        INTEGER DEFAULT 5,
            snoozed_reason  TEXT,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            completed_at    DATETIME
        );

        CREATE TABLE IF NOT EXISTS kyc_clients (
            id                    TEXT PRIMARY KEY,
            account_type          TEXT,
            full_name             TEXT NOT NULL,
            nationality           TEXT,
            previous_nationality  TEXT,
            id_number             TEXT,
            date_of_birth         DATE,
            country_of_residence  TEXT,
            source_of_funds       TEXT,
            investment_amount     REAL,
            purpose_of_investment TEXT,
            risk_rating           TEXT,
            ai_risk_summary       TEXT,
            sanctions_result      TEXT,
            adverse_media_result  TEXT,
            accredited_investor   INTEGER DEFAULT 0,
            rm_notes              TEXT,
            status                TEXT DEFAULT 'in_progress',
            created_by            TEXT,
            created_at            DATETIME DEFAULT CURRENT_TIMESTAMP,
            reviewed_by           TEXT,
            reviewed_at           DATETIME
        );

        CREATE TABLE IF NOT EXISTS slack_messages (
            id                 TEXT PRIMARY KEY,
            thread_id          TEXT NOT NULL,
            channel_id         TEXT NOT NULL,
            user_slack_id      TEXT,
            text               TEXT NOT NULL,
            direction          TEXT,
            linked_entity_type TEXT,
            linked_entity_id   TEXT,
            ts                 TEXT,
            created_at         DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id           TEXT PRIMARY KEY,
            ts           DATETIME DEFAULT CURRENT_TIMESTAMP,
            entity_type  TEXT,
            entity_id    TEXT,
            action       TEXT,
            actor        TEXT,
            reason       TEXT,
            confidence   REAL DEFAULT 1.0,
            payload      TEXT
        );
    """)

    # Migrations for columns added after initial schema
    for col_sql in [
        "ALTER TABLE documents ADD COLUMN google_doc_id TEXT",
        "ALTER TABLE documents ADD COLUMN google_doc_url TEXT",
        "ALTER TABLE regulations ADD COLUMN pdf_url TEXT",
        "ALTER TABLE kyc_clients ADD COLUMN rejection_reason TEXT",
        "ALTER TABLE kyc_clients ADD COLUMN fund_scheme TEXT",
        "ALTER TABLE kyc_clients ADD COLUMN place_of_birth TEXT",
        "ALTER TABLE kyc_clients ADD COLUMN address TEXT",
        "ALTER TABLE kyc_clients ADD COLUMN sanctions_result TEXT",
    ]:
        try:
            conn.execute(col_sql)
            conn.commit()
        except Exception:
            pass  # Column already exists

    try:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(kyc_clients)").fetchall()]
        if "regtank_result" in columns and "sanctions_result" in columns:
            conn.execute(
                """UPDATE kyc_clients
                   SET sanctions_result = COALESCE(sanctions_result, regtank_result)
                   WHERE regtank_result IS NOT NULL"""
            )
            conn.commit()
    except Exception:
        pass

    conn.commit()
    conn.close()
