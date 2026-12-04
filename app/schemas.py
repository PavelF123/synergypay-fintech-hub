from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field


CurrencyCode = Literal["RUB", "USD", "EUR"]


class AccountCreate(BaseModel):
    owner_name: str = Field(..., min_length=2, max_length=120, description="ФИО владельца или наименование организации")
    currency: CurrencyCode = Field(default="RUB", description="Валюта счёта (RUB, USD, EUR)")
    initial_deposit: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), description="Начальный остаток")


class AccountOut(BaseModel):
    id: int
    account_number: str
    owner_name: str
    currency: CurrencyCode
    balance: str
    status: str
    created_at: str


class TransferCreate(BaseModel):
    from_account: str = Field(..., min_length=10, max_length=32, description="Номер счёта списания")
    to_account: str = Field(..., min_length=10, max_length=32, description="Номер счёта зачисления")
    amount: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("10000000.00"), description="Сумма перевода")
    description: Optional[str] = Field(default="Платёж по договору", max_length=255)
    idempotency_key: Optional[str] = Field(default=None, max_length=64, description="Ключ идемпотентности")


class DepositCreate(BaseModel):
    to_account: str = Field(..., min_length=10, max_length=32)
    amount: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("10000000.00"))
    description: Optional[str] = Field(default="Пополнение счёта", max_length=255)


class TransactionOut(BaseModel):
    id: int
    tx_uuid: str
    from_account: Optional[str]
    to_account: str
    amount: str
    fee: str
    credited_amount: str
    source_currency: str
    target_currency: str
    exchange_rate: str
    tx_type: str
    status: str
    risk_score: int
    risk_reason: Optional[str]
    description: Optional[str]
    created_at: str
