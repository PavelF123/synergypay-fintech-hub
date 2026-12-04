import random
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Tuple

from fastapi import HTTPException
from app.database import transaction, get_connection
from app.schemas import AccountCreate, TransferCreate, DepositCreate


# Курсы валют относительно RUB (для демонстрационного расчёта кросс-курсов)
RATES_TO_RUB = {
    "RUB": Decimal("1.00"),
    "USD": Decimal("92.50"),
    "EUR": Decimal("100.20"),
}

# Базовая комиссия за межсчётный перевод: 0.5%
FEE_RATE = Decimal("0.005")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_minor(amount: Decimal) -> int:
    quantized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    return int(quantized * 100)


def from_minor(minor: int) -> str:
    return f"{(Decimal(minor) / Decimal(100)):.2f}"


def get_exchange_rate(src: str, dst: str) -> Decimal:
    if src == dst:
        return Decimal("1.0000")
    rate = RATES_TO_RUB[src] / RATES_TO_RUB[dst]
    return rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN)


def evaluate_antifraud(amount_rub: Decimal, recent_tx_count: int) -> Tuple[int, str, str]:
    """
    Скоринговая модель антифрод-мониторинга (учёт требований 115-ФЗ):
    - Операции свыше 600 000 RUB подлежат обязательному контролю (+65 баллов риска).
    - Частые переводы (> 5 операций за последние 10 транзакций счёта) (+30 баллов риска).
    - Итоговый score >= 80 -> REJECTED, score >= 50 -> PENDING_REVIEW, иначе -> COMPLETED.
    """
    score = 5
    reasons = []

    if amount_rub >= Decimal("600000.00"):
        score += 65
        reasons.append("Превышен порог обязательного контроля 600 000 RUB (115-ФЗ)")
    elif amount_rub >= Decimal("250000.00"):
        score += 25
        reasons.append("Крупная сумма транзакции")

    if recent_tx_count >= 5:
        score += 30
        reasons.append("Высокая частота исходящих операций")

    if score >= 80:
        status = "REJECTED"
    elif score >= 50:
        status = "PENDING_REVIEW"
    else:
        status = "COMPLETED"

    reason_text = "; ".join(reasons) if reasons else "Проверка пройдена (штатный профиль)"
    return score, status, reason_text


def format_account(row) -> dict:
    return {
        "id": row["id"],
        "account_number": row["account_number"],
        "owner_name": row["owner_name"],
        "currency": row["currency"],
        "balance": from_minor(row["balance_minor"]),
        "status": row["status"],
        "created_at": row["created_at"],
    }


def format_tx(row) -> dict:
    return {
        "id": row["id"],
        "tx_uuid": row["tx_uuid"],
        "from_account": row["from_account"],
        "to_account": row["to_account"],
        "amount": from_minor(row["amount_minor"]),
        "fee": from_minor(row["fee_minor"]),
        "credited_amount": from_minor(row["credited_minor"]),
        "source_currency": row["source_currency"],
        "target_currency": row["target_currency"],
        "exchange_rate": row["exchange_rate"],
        "tx_type": row["tx_type"],
        "status": row["status"],
        "risk_score": row["risk_score"],
        "risk_reason": row["risk_reason"],
        "description": row["description"],
        "created_at": row["created_at"],
    }


def list_accounts() -> list:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM accounts ORDER BY id ASC").fetchall()
        return [format_account(r) for r in rows]
    finally:
        conn.close()


def create_account(payload: AccountCreate) -> dict:
    currency_code_map = {"RUB": "810", "USD": "840", "EUR": "978"}
    acc_num = f"40817{currency_code_map[payload.currency]}{random.randint(100000000000, 999999999999)}"
    now = utc_now_iso()
    minor = to_minor(payload.initial_deposit)

    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO accounts (account_number, owner_name, currency, balance_minor, status, created_at)
            VALUES (?, ?, ?, ?, 'ACTIVE', ?)
            """,
            (acc_num, payload.owner_name.strip(), payload.currency, minor, now),
        )
        acc_id = cur.lastrowid
        conn.execute(
            "INSERT INTO audit_logs (event_type, entity_id, details, created_at) VALUES (?, ?, ?, ?)",
            ("ACCOUNT_CREATED", acc_num, f"Открыт счёт {payload.currency} для {payload.owner_name}", now),
        )
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
        return format_account(row)


def deposit_funds(payload: DepositCreate) -> dict:
    now = utc_now_iso()
    amount_minor = to_minor(payload.amount)
    tx_uuid = str(uuid.uuid4())

    with transaction() as conn:
        acc = conn.execute("SELECT * FROM accounts WHERE account_number = ?", (payload.to_account,)).fetchone()
        if not acc:
            raise HTTPException(status_code=404, detail="Счёт зачисления не найден")
        if acc["status"] != "ACTIVE":
            raise HTTPException(status_code=400, detail="Счёт заблокирован")

        new_balance = acc["balance_minor"] + amount_minor
        conn.execute("UPDATE accounts SET balance_minor = ? WHERE id = ?", (new_balance, acc["id"]))

        cur = conn.execute(
            """
            INSERT INTO transactions (
                tx_uuid, idempotency_key, from_account, to_account, amount_minor, fee_minor,
                credited_minor, source_currency, target_currency, exchange_rate, tx_type,
                status, risk_score, risk_reason, description, created_at
            ) VALUES (?, NULL, NULL, ?, ?, 0, ?, ?, ?, '1.0000', 'DEPOSIT', 'COMPLETED', 0, 'Пополнение счёта', ?, ?)
            """,
            (
                tx_uuid,
                acc["account_number"],
                amount_minor,
                amount_minor,
                acc["currency"],
                acc["currency"],
                payload.description,
                now,
            ),
        )
        conn.execute(
            "INSERT INTO audit_logs (event_type, entity_id, details, created_at) VALUES (?, ?, ?, ?)",
            ("DEPOSIT", tx_uuid, f"Пополнение счёта {acc['account_number']} на {from_minor(amount_minor)} {acc['currency']}", now),
        )
        tx_row = conn.execute("SELECT * FROM transactions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return format_tx(tx_row)


def execute_transfer(payload: TransferCreate) -> dict:
    if payload.from_account == payload.to_account:
        raise HTTPException(status_code=400, detail="Счёт списания и счёт зачисления не могут совпадать")

    now = utc_now_iso()
    amount_dec = payload.amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    fee_dec = (amount_dec * FEE_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    amount_minor = to_minor(amount_dec)
    fee_minor = to_minor(fee_dec)
    total_debit_minor = amount_minor + fee_minor

    with transaction() as conn:
        # Проверка идемпотентности (защита от повторного списания при дублировании запроса)
        if payload.idempotency_key:
            existing = conn.execute(
                "SELECT * FROM transactions WHERE idempotency_key = ?", (payload.idempotency_key,)
            ).fetchone()
            if existing:
                return format_tx(existing)

        src = conn.execute("SELECT * FROM accounts WHERE account_number = ?", (payload.from_account,)).fetchone()
        dst = conn.execute("SELECT * FROM accounts WHERE account_number = ?", (payload.to_account,)).fetchone()

        if not src:
            raise HTTPException(status_code=404, detail="Счёт списания не найден")
        if not dst:
            raise HTTPException(status_code=404, detail="Счёт получателя не найден")
        if src["status"] != "ACTIVE" or dst["status"] != "ACTIVE":
            raise HTTPException(status_code=400, detail="Один из счетов заморожен")

        if src["balance_minor"] < total_debit_minor:
            raise HTTPException(
                status_code=400,
                detail=f"Недостаточно средств (требуется {from_minor(total_debit_minor)} {src['currency']} с учётом комиссии)",
            )

        # Конвертация валюты при необходимости
        rate = get_exchange_rate(src["currency"], dst["currency"])
        credited_dec = (amount_dec * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
        credited_minor = to_minor(credited_dec)

        # Антифрод-анализ
        amount_rub = amount_dec * RATES_TO_RUB[src["currency"]]
        recent_count = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE from_account = ?", (src["account_number"],)
        ).fetchone()[0]
        risk_score, status, risk_reason = evaluate_antifraud(amount_rub, recent_count)

        tx_uuid = str(uuid.uuid4())

        # Списание и зачисление выполняются только при status == COMPLETED
        if status == "COMPLETED":
            conn.execute(
                "UPDATE accounts SET balance_minor = balance_minor - ? WHERE id = ?",
                (total_debit_minor, src["id"]),
            )
            conn.execute(
                "UPDATE accounts SET balance_minor = balance_minor + ? WHERE id = ?",
                (credited_minor, dst["id"]),
            )

        cur = conn.execute(
            """
            INSERT INTO transactions (
                tx_uuid, idempotency_key, from_account, to_account, amount_minor, fee_minor,
                credited_minor, source_currency, target_currency, exchange_rate, tx_type,
                status, risk_score, risk_reason, description, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'TRANSFER', ?, ?, ?, ?, ?)
            """,
            (
                tx_uuid,
                payload.idempotency_key,
                src["account_number"],
                dst["account_number"],
                amount_minor,
                fee_minor,
                credited_minor,
                src["currency"],
                dst["currency"],
                str(rate),
                status,
                risk_score,
                risk_reason,
                payload.description,
                now,
            ),
        )

        conn.execute(
            "INSERT INTO audit_logs (event_type, entity_id, details, created_at) VALUES (?, ?, ?, ?)",
            (
                f"TRANSFER_{status}",
                tx_uuid,
                f"Перевод {from_minor(amount_minor)} {src['currency']} -> {dst['account_number']} | Risk={risk_score} ({risk_reason})",
                now,
            ),
        )

        tx_row = conn.execute("SELECT * FROM transactions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return format_tx(tx_row)


def list_transactions(limit: int = 50) -> list:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [format_tx(r) for r in rows]
    finally:
        conn.close()


def list_audit_logs(limit: int = 30) -> list:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_analytics_summary() -> dict:
    conn = get_connection()
    try:
        total_tx = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        completed_tx = conn.execute("SELECT COUNT(*) FROM transactions WHERE status = 'COMPLETED'").fetchone()[0]
        flagged_tx = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE status IN ('PENDING_REVIEW', 'REJECTED')"
        ).fetchone()[0]
        balances = conn.execute(
            "SELECT currency, SUM(balance_minor) as total_minor FROM accounts GROUP BY currency"
        ).fetchall()
        liquidity = {row["currency"]: from_minor(row["total_minor"] or 0) for row in balances}
        return {
            "total_transactions": total_tx,
            "completed_transactions": completed_tx,
            "flagged_transactions": flagged_tx,
            "liquidity_by_currency": liquidity,
            "exchange_rates_to_rub": {k: str(v) for k, v in RATES_TO_RUB.items()},
        }
    finally:
        conn.close()
