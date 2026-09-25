from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Chain(Base):
    __tablename__ = "chains"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    chain_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    native_symbol: Mapped[str] = mapped_column(String(16))
    explorer_api_type: Mapped[str] = mapped_column(String(32))
    explorer_api_url: Mapped[str] = mapped_column(String(256))
    explorer_chainid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rpc_url: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    explorer_web: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    note: Mapped[str] = mapped_column(String(120), default="")
    chain: Mapped[Optional[str]] = mapped_column(ForeignKey("chains.id"), nullable=True)
    chains_json: Mapped[str] = mapped_column(Text, default="")
    address: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    exchange: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    credentials_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    sync_state: Mapped[Optional["SyncState"]] = relationship(back_populates="account", uselist=False)


class Token(Base):
    __tablename__ = "tokens"
    __table_args__ = (UniqueConstraint("chain", "contract", name="uq_token_chain_contract"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chain: Mapped[str] = mapped_column(String(32), index=True)
    contract: Mapped[str] = mapped_column(String(128), default="")
    symbol: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    decimals: Mapped[int] = mapped_column(Integer, default=18)
    coingecko_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_stable: Mapped[bool] = mapped_column(Boolean, default=False)


class LedgerEvent(Base):
    __tablename__ = "ledger_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, index=True)
    type: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(64), index=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"))
    amount: Mapped[str] = mapped_column(String(78))
    direction: Mapped[str] = mapped_column(String(8))
    quote_symbol: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    quote_amount: Mapped[Optional[str]] = mapped_column(String(78), nullable=True)
    fee_symbol: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    fee_amount: Mapped[Optional[str]] = mapped_column(String(78), nullable=True)
    counterparty: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    tx_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    chain: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    contract: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    match_group: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    raw_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="unknown")


class Price(Base):
    __tablename__ = "prices"
    __table_args__ = (UniqueConstraint("symbol", "day", name="uq_price_symbol_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[str] = mapped_column(String(10), index=True)
    price_usd: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(24), default="coingecko")


class PnlSnapshot(Base):
    __tablename__ = "pnl_snapshots"
    __table_args__ = (UniqueConstraint("symbol", "day", name="uq_pnl_symbol_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[str] = mapped_column(String(10), index=True)
    qty: Mapped[str] = mapped_column(String(78))
    cost_basis: Mapped[str] = mapped_column(String(78))
    price: Mapped[str] = mapped_column(String(32))
    mtm_value: Mapped[str] = mapped_column(String(78))
    unrealized: Mapped[str] = mapped_column(String(78))
    realized_cum: Mapped[str] = mapped_column(String(78))
    price_missing: Mapped[bool] = mapped_column(Boolean, default=False)


class SyncState(Base):
    __tablename__ = "sync_states"

    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    cursor_json: Mapped[str] = mapped_column(Text, default="{}")
    last_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_status: Mapped[str] = mapped_column(String(16), default="idle")
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_event_count: Mapped[int] = mapped_column(Integer, default=0)
    extra_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    account: Mapped[Account] = relationship(back_populates="sync_state")


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
