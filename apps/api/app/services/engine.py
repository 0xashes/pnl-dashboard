from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import LedgerEvent, PnlSnapshot
from app.seed import cost_method
from app.services.pnl import replay, snapshots_for_symbol
from app.services.prices import latest_price, price_on
from app.util import utcnow


def make_price_fn(db: Session):
    cache: dict[tuple[str, str], Decimal | None] = {}

    def price_fn(symbol: str, ts: datetime) -> Decimal | None:
        day = ts.date().isoformat()
        key = (symbol.upper(), day)
        if key not in cache:
            px, _ = price_on(db, symbol, day)
            if px is None:
                px, _ = latest_price(db, symbol)
            cache[key] = px
        return cache[key]

    return price_fn


def recompute_pnl(db: Session) -> None:
    events = db.query(LedgerEvent).order_by(LedgerEvent.ts.asc()).all()
    method = cost_method(db)
    price_fn = make_price_fn(db)
    symbols = sorted({e.symbol for e in events})
    db.query(PnlSnapshot).delete()
    if not events:
        db.commit()
        return
    end = utcnow()
    for symbol in symbols:
        related = [e.ts for e in events if e.symbol == symbol or e.quote_symbol == symbol]
        if not related:
            continue
        start = min(related)
        snaps = snapshots_for_symbol(events, symbol, method=method, price_fn=price_fn, start=start, end=end)
        for snap in snaps:
            if snap.qty == 0 and snap.cost_basis == 0 and snap.realized_cum == 0 and snap.mtm_value == 0:
                continue
            db.add(
                PnlSnapshot(
                    symbol=symbol,
                    day=snap.day,
                    qty=format(snap.qty, "f"),
                    cost_basis=format(snap.cost_basis, "f"),
                    price=format(snap.price, "f"),
                    mtm_value=format(snap.mtm_value, "f"),
                    unrealized=format(snap.unrealized, "f"),
                    realized_cum=format(snap.realized_cum, "f"),
                    price_missing=snap.price_missing,
                )
            )
    db.commit()


def current_states(db: Session):
    events = db.query(LedgerEvent).order_by(LedgerEvent.ts.asc()).all()
    return replay(events, method=cost_method(db), price_fn=make_price_fn(db)), events
