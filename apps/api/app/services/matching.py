from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models import LedgerEvent
from app.util import dec


def match_internal_transfers(db: Session) -> int:
    outs = (
        db.query(LedgerEvent)
        .filter(
            LedgerEvent.type.in_(("withdraw", "transfer_out")),
            LedgerEvent.is_internal.is_(False),
        )
        .order_by(LedgerEvent.ts.asc())
        .all()
    )
    ins = (
        db.query(LedgerEvent)
        .filter(
            LedgerEvent.type.in_(("deposit", "transfer_in")),
            LedgerEvent.is_internal.is_(False),
        )
        .order_by(LedgerEvent.ts.asc())
        .all()
    )
    used_in: set[int] = set()
    matched = 0
    for out in outs:
        out_amt = dec(out.amount)
        if out_amt <= 0:
            continue
        best = None
        best_score = None
        for inn in ins:
            if inn.id in used_in or inn.account_id == out.account_id:
                continue
            if inn.symbol != out.symbol:
                continue
            delta = abs((inn.ts - out.ts).total_seconds())
            if delta > 72 * 3600:
                continue
            in_amt = dec(inn.amount)
            if in_amt <= 0:
                continue
            ratio = abs(in_amt - out_amt) / max(out_amt, in_amt)
            if ratio > Decimal("0.03"):
                continue
            score = delta + float(ratio) * 10_000
            if best_score is None or score < best_score:
                best = inn
                best_score = score
        if best is None:
            continue
        group = uuid.uuid4().hex[:16]
        out.is_internal = True
        best.is_internal = True
        out.match_group = group
        best.match_group = group
        used_in.add(best.id)
        matched += 1
    db.flush()
    return matched
