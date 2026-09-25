from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class WalletCreate(BaseModel):
    address: str = Field(min_length=4, max_length=128)
    chains: list[str] = Field(min_length=1)
    note: str = ""


class CexCreate(BaseModel):
    exchange: str
    api_key: str
    api_secret: str = ""
    passphrase: Optional[str] = None
    note: str = ""


class AccountPatch(BaseModel):
    note: Optional[str] = None
    chains: Optional[list[str]] = None
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    passphrase: Optional[str] = None


class AccountOut(BaseModel):
    id: int
    seq: int = 0
    type: str
    note: str = ""
    name: str = ""
    chain: Optional[str] = None
    chains: list[str] = []
    chain_meta: list[dict[str, Any]] = []
    address: Optional[str] = None
    exchange: Optional[str] = None
    has_credentials: bool = False
    api_key: str = ""
    api_key_hint: str = ""
    sync_status: str = "idle"
    last_sync_at: Optional[datetime] = None
    last_error: Optional[str] = None
    last_event_count: int = 0


class SettingsIn(BaseModel):
    etherscan_api_key: Optional[str] = None
    helius_api_key: Optional[str] = None
    coingecko_api_key: Optional[str] = None
    birdeye_api_key: Optional[str] = None
    cost_method: Optional[str] = None
    quote_currency: Optional[str] = None
    watch_symbols: Optional[str] = None


class SettingsOut(BaseModel):
    etherscan_api_key: str = ""
    helius_api_key: str = ""
    coingecko_api_key: str = ""
    birdeye_api_key: str = ""
    cost_method: str = "avg"
    quote_currency: str = "USD"
    watch_symbols: str = ""
    has_etherscan: bool = False
    has_helius: bool = False
    has_coingecko: bool = False
    has_birdeye: bool = False


class LedgerQuery(BaseModel):
    symbol: Optional[str] = None
    account_id: Optional[int] = None
    type: Optional[str] = None
    limit: int = 200
    offset: int = 0


class SyncResult(BaseModel):
    ok: bool
    message: str
    account_ids: list[int] = []


class TokenRow(BaseModel):
    symbol: str
    qty: float
    avg_cost: float
    price: float
    market_value: float
    cost_basis: float
    realized: float
    unrealized: float
    total_pnl: float
    return_pct: float | None = None
    price_missing: bool = False
    trade_count: int = 0
    win_rate: float | None = None
    avg_hold_days: float | None = None


class OverviewOut(BaseModel):
    market_value: float
    cost_basis: float
    realized: float
    unrealized: float
    total_pnl: float
    pnl_today: float
    return_pct: float | None = None
    last_sync_at: Optional[datetime] = None
    account_count: int
    event_count: int
    token_count: int
    allocation: list[dict[str, Any]]
    equity_curve: list[dict[str, Any]]
    tokens: list[TokenRow]
    cost_method: str
    syncing: bool = False
