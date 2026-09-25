from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.adapters.base import NormalizedEvent
from app.models import LedgerEvent
from app.services.tokens import get_or_create_token


def upsert_events(db: Session, account_id: int, events: list[NormalizedEvent]) -> int:
    if not events:
        return 0
    inserted = 0
    for event in events:
        if event.amount <= 0 and not (event.fee_amount and event.fee_amount > 0):
            continue
        existing = db.query(LedgerEvent).filter(LedgerEvent.external_id == event.external_id).one_or_none()
        token = get_or_create_token(
            db,
            chain=event.chain,
            contract=event.contract,
            symbol=event.symbol,
            decimals=event.decimals,
            name=event.token_name,
        )
        payload = dict(
            account_id=account_id,
            ts=_naive(event.ts),
            type=event.type,
            symbol=token.symbol,
            token_id=token.id,
            amount=_dstr(event.amount),
            direction=event.direction,
            quote_symbol=event.quote_symbol,
            quote_amount=_dstr(event.quote_amount) if event.quote_amount is not None else None,
            fee_symbol=event.fee_symbol,
            fee_amount=_dstr(event.fee_amount) if event.fee_amount is not None else None,
            counterparty=event.counterparty,
            tx_hash=event.tx_hash,
            chain=event.chain,
            contract=token.contract,
            raw_json=_safe_json(event.raw),
            source=event.source,
        )
        if existing is None:
            db.add(LedgerEvent(external_id=event.external_id, **payload))
            inserted += 1
        else:
            for key, value in payload.items():
                setattr(existing, key, value)
    db.flush()
    return inserted


def _naive(ts: datetime) -> datetime:
    return ts.replace(tzinfo=None) if ts.tzinfo else ts


def _dstr(value: Decimal | None) -> str:
    if value is None:
        return "0"
    return format(value, "f")


def _safe_json(raw: dict) -> str:
    try:
        return json.dumps(raw, ensure_ascii=False, default=str)[:8000]
    except TypeError:
        return "{}"
