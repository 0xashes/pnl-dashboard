from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass
class NormalizedEvent:
    external_id: str
    ts: datetime
    type: str
    symbol: str
    amount: Decimal
    direction: str
    chain: str
    contract: str = ""
    decimals: int = 18
    token_name: str = ""
    counterparty: str | None = None
    tx_hash: str | None = None
    quote_symbol: str | None = None
    quote_amount: Decimal | None = None
    fee_symbol: str | None = None
    fee_amount: Decimal | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    source: str = "unknown"
