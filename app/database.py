import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.getenv("DB_PATH", "fintech.db")


def get_connection() -> sqlite3.Connection:
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def transaction():
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with transaction() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_number TEXT UNIQUE NOT NULL,
                owner_name TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('RUB', 'USD', 'EUR')),
                balance_minor INTEGER NOT NULL DEFAULT 0 CHECK(balance_minor >= 0),
                status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE', 'FROZEN')),
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tx_uuid TEXT UNIQUE NOT NULL,
                idempotency_key TEXT UNIQUE,
                from_account TEXT,
                to_account TEXT NOT NULL,
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                fee_minor INTEGER NOT NULL DEFAULT 0,
                credited_minor INTEGER NOT NULL CHECK(credited_minor > 0),
                source_currency TEXT NOT NULL,
                target_currency TEXT NOT NULL,
                exchange_rate TEXT NOT NULL,
                tx_type TEXT NOT NULL CHECK(tx_type IN ('DEPOSIT', 'TRANSFER')),
                status TEXT NOT NULL CHECK(status IN ('COMPLETED', 'PENDING_REVIEW', 'REJECTED')),
                risk_score INTEGER NOT NULL DEFAULT 0,
                risk_reason TEXT,
                description TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        # Seed demo accounts if database is empty
        count = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        if count == 0:
            now = "2026-11-15T10:00:00Z"
            seed_accounts = [
                ("40817810000000001001", "Филатов Павел Антонович", "RUB", 25000000, "ACTIVE", now),
                ("40817810000000001002", "ООО «ТехноФин Сервис»", "RUB", 150000000, "ACTIVE", now),
                ("40817840000000002001", "Филатов Павел Антонович (USD)", "USD", 350000, "ACTIVE", now),
                ("40817978000000003001", "ООО «ГлобалПэй» (EUR)", "EUR", 500000, "ACTIVE", now),
            ]
            conn.executemany(
                """
                INSERT INTO accounts (account_number, owner_name, currency, balance_minor, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                seed_accounts,
            )
            conn.execute(
                "INSERT INTO audit_logs (event_type, entity_id, details, created_at) VALUES (?, ?, ?, ?)",
                ("SYSTEM_INIT", "DB", "Инициализация демонстрационных счетов SynergyPay FinTech Hub", now),
            )
