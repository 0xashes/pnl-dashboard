from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Account, LedgerEvent, PnlSnapshot, SyncState
from app.schemas import OverviewOut, TokenRow
from app.seed import cost_method
from app.services.engine import current_states
from app.services.prices import latest_price
from app.services.sync import is_syncing
from app.util import dec


def build_overview(db: Session) -> OverviewOut:
    states, events = current_states(db)
    method = cost_method(db)
    tokens: list[TokenRow] = []
    total_mtm = Decimal("0")
    total_cost = Decimal("0")
    total_realized = Decimal("0")
    total_unrealized = Decimal("0")

    trade_stats = _trade_stats(events)

    for symbol, state in sorted(states.items()):
        px, missing = latest_price(db, symbol)
        price = px or Decimal("0")
        mtm = state.qty * price
        unreal = mtm - state.cost
        avg = (state.cost / state.qty) if state.qty else Decimal("0")
        total_pnl = state.realized + unreal
        ret = float(total_pnl / state.cost) if state.cost > 0 else None
        stats = trade_stats.get(symbol, {})
        tokens.append(
            TokenRow(
                symbol=symbol,
                qty=float(state.qty),
                avg_cost=float(avg),
                price=float(price),
                market_value=float(mtm),
                cost_basis=float(state.cost),
                realized=float(state.realized),
                unrealized=float(unreal),
                total_pnl=float(total_pnl),
                return_pct=ret,
                price_missing=missing or state.price_missing,
                trade_count=int(stats.get("trades") or state.trade_count),
                win_rate=(state.win_trades / state.trade_count) if state.trade_count else None,
                avg_hold_days=float(state.hold_days_sum / state.hold_count) if state.hold_count else None,
            )
        )
        total_mtm += mtm
        total_cost += state.cost
        total_realized += state.realized
        total_unrealized += unreal

    tokens.sort(key=lambda t: abs(t.market_value) + abs(t.total_pnl), reverse=True)
    allocation = [
        {"symbol": t.symbol, "value": t.market_value}
        for t in tokens
        if t.market_value > 0
    ][:16]

    curve = _equity_curve(db)
    pnl_today = 0.0
    if len(curve) >= 2:
        pnl_today = curve[-1]["value"] - curve[-2]["value"]
    last_sync = db.query(func.max(SyncState.last_finished_at)).scalar()
    ret = float((total_realized + total_unrealized) / total_cost) if total_cost > 0 else None
    return OverviewOut(
        market_value=float(total_mtm),
        cost_basis=float(total_cost),
        realized=float(total_realized),
        unrealized=float(total_unrealized),
        total_pnl=float(total_realized + total_unrealized),
        pnl_today=pnl_today,
        return_pct=ret,
        last_sync_at=last_sync,
        account_count=db.query(Account).count(),
        event_count=db.query(LedgerEvent).count(),
        token_count=len([t for t in tokens if abs(t.qty) > 1e-12 or abs(t.total_pnl) > 1e-8]),
        allocation=allocation,
        equity_curve=curve,
        tokens=tokens,
        cost_method=method,
        syncing=is_syncing(),
    )


def token_detail(db: Session, symbol: str) -> dict:
    overview = build_overview(db)
    row = next((t for t in overview.tokens if t.symbol == symbol.upper()), None)
    snaps = (
        db.query(PnlSnapshot)
        .filter(PnlSnapshot.symbol == symbol.upper())
        .order_by(PnlSnapshot.day.asc())
        .all()
    )
    series = [
        {
            "day": s.day,
            "qty": float(dec(s.qty)),
            "price": float(dec(s.price)),
            "value": float(dec(s.mtm_value)),
            "cost": float(dec(s.cost_basis)),
            "unrealized": float(dec(s.unrealized)),
            "realized": float(dec(s.realized_cum)),
            "total": float(dec(s.unrealized) + dec(s.realized_cum)),
        }
        for s in snaps
    ]
    drawdown = _max_drawdown([p["value"] + p["realized"] for p in series])
    return {
        "token": row.model_dump() if row else None,
        "series": series,
        "max_drawdown": drawdown,
        "cost_method": overview.cost_method,
    }


def _equity_curve(db: Session) -> list[dict]:
    rows = db.query(PnlSnapshot).order_by(PnlSnapshot.day.asc()).all()
    by_day: dict[str, dict[str, Decimal]] = {}
    for row in rows:
        bucket = by_day.setdefault(row.day, {"value": Decimal("0"), "realized": Decimal("0")})
        bucket["value"] += dec(row.mtm_value)
        bucket["realized"] += dec(row.realized_cum)
    out = []
    for day in sorted(by_day):
        value = float(by_day[day]["value"])
        realized = float(by_day[day]["realized"])
        out.append({"day": day, "value": value, "equity": value + realized, "realized": realized})
    return out[-365:]


def _max_drawdown(values: list[float]) -> float | None:
    peak = None
    max_dd = 0.0
    for v in values:
        if peak is None or v > peak:
            peak = v
        if peak and peak != 0:
            dd = (v - peak) / peak
            if dd < max_dd:
                max_dd = dd
    return max_dd if values else None


def _trade_stats(events) -> dict[str, dict]:
    stats: dict[str, dict] = {}
    for e in events:
        if e.is_internal:
            continue
        if e.type not in {"trade_buy", "trade_sell"}:
            continue
        rec = stats.setdefault(e.symbol, {"trades": 0})
        rec["trades"] += 1
    return stats
