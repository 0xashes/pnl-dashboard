from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Account, LedgerEvent
from app.schemas import OverviewOut
from app.services.dashboard import build_overview, token_detail
from app.util import dec

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/overview", response_model=OverviewOut)
def overview(db: Session = Depends(get_db)):
    return build_overview(db)


@router.get("/tokens")
def tokens(db: Session = Depends(get_db)):
    return {"tokens": [t.model_dump() for t in build_overview(db).tokens]}


@router.get("/tokens/{symbol}")
def token(symbol: str, db: Session = Depends(get_db)):
    data = token_detail(db, symbol)
    if data["token"] is None:
        raise HTTPException(404, "没有该资产的记录")
    return data


@router.get("/ledger")
def ledger(
    db: Session = Depends(get_db),
    symbol: str | None = None,
    account_id: int | None = None,
    type: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    q = db.query(LedgerEvent).order_by(LedgerEvent.ts.desc())
    if symbol:
        q = q.filter(LedgerEvent.symbol == symbol.upper())
    if account_id:
        q = q.filter(LedgerEvent.account_id == account_id)
    if type:
        q = q.filter(LedgerEvent.type == type)
    total = q.count()
    rows = q.offset(offset).limit(limit).all()
    accounts = {a.id: (a.note or a.name or f"#{a.id}") for a in db.query(Account).all()}
    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "ts": r.ts,
                "type": r.type,
                "symbol": r.symbol,
                "amount": float(dec(r.amount)),
                "direction": r.direction,
                "quote_symbol": r.quote_symbol,
                "quote_amount": float(dec(r.quote_amount)) if r.quote_amount else None,
                "fee_symbol": r.fee_symbol,
                "fee_amount": float(dec(r.fee_amount)) if r.fee_amount else None,
                "counterparty": r.counterparty,
                "tx_hash": r.tx_hash,
                "chain": r.chain,
                "is_internal": r.is_internal,
                "source": r.source,
                "account_id": r.account_id,
                "account_name": accounts.get(r.account_id, ""),
            }
            for r in rows
        ],
    }
