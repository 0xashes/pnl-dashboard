from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Callable, Iterable

from app.chains import STABLES
from app.util import dec


PriceFn = Callable[[str, datetime], Decimal | None]


@dataclass
class LedgerLike:
    ts: datetime
    type: str
    symbol: str
    amount: Decimal
    direction: str
    quote_symbol: str | None = None
    quote_amount: Decimal | None = None
    fee_symbol: str | None = None
    fee_amount: Decimal | None = None
    is_internal: bool = False


@dataclass
class Lot:
    qty: Decimal
    cost: Decimal
    opened_at: datetime


@dataclass
class SymbolState:
    qty: Decimal = Decimal("0")
    cost: Decimal = Decimal("0")
    realized: Decimal = Decimal("0")
    trade_count: int = 0
    win_trades: int = 0
    hold_days_sum: Decimal = Decimal("0")
    hold_count: int = 0
    lots: list[Lot] = field(default_factory=list)
    price_missing: bool = False


@dataclass
class Snapshot:
    day: str
    qty: Decimal
    cost_basis: Decimal
    price: Decimal
    mtm_value: Decimal
    unrealized: Decimal
    realized_cum: Decimal
    price_missing: bool


def _to_ledger(row) -> LedgerLike:
    if isinstance(row, LedgerLike):
        return row
    return LedgerLike(
        ts=row.ts,
        type=row.type,
        symbol=row.symbol,
        amount=dec(row.amount),
        direction=row.direction,
        quote_symbol=row.quote_symbol,
        quote_amount=dec(row.quote_amount) if getattr(row, "quote_amount", None) else None,
        fee_symbol=row.fee_symbol,
        fee_amount=dec(row.fee_amount) if getattr(row, "fee_amount", None) else None,
        is_internal=bool(getattr(row, "is_internal", False)),
    )


def replay(
    events: Iterable,
    *,
    method: str = "avg",
    price_fn: PriceFn | None = None,
) -> dict[str, SymbolState]:
    states: dict[str, SymbolState] = {}
    for raw in sorted((_to_ledger(e) for e in events), key=lambda x: x.ts):
        _apply_event(states, raw, method=method, price_fn=price_fn)
    return states


def snapshots_for_symbol(
    events: Iterable,
    symbol: str,
    *,
    method: str = "avg",
    price_fn: PriceFn,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[Snapshot]:
    symbol = symbol.upper()
    rows = [_to_ledger(e) for e in events]
    rows.sort(key=lambda x: x.ts)
    if not rows:
        return []
    start = start or rows[0].ts
    end = end or datetime.utcnow()
    states: dict[str, SymbolState] = {}
    i = 0
    out: list[Snapshot] = []
    day = start.date()
    last = end.date()
    while day <= last:
        day_end = datetime.combine(day, datetime.max.time()).replace(microsecond=0)
        while i < len(rows) and rows[i].ts <= day_end:
            _apply_event(states, rows[i], method=method, price_fn=price_fn)
            i += 1
        state = states.get(symbol, SymbolState())
        px = price_fn(symbol, datetime.combine(day, datetime.min.time()))
        missing = px is None and symbol not in STABLES
        price = px if px is not None else Decimal("0")
        mtm = state.qty * price
        out.append(
            Snapshot(
                day=day.isoformat(),
                qty=state.qty,
                cost_basis=state.cost,
                price=price,
                mtm_value=mtm,
                unrealized=mtm - state.cost,
                realized_cum=state.realized,
                price_missing=missing,
            )
        )
        day += timedelta(days=1)
    return out


def _apply_event(
    states: dict[str, SymbolState],
    event: LedgerLike,
    *,
    method: str,
    price_fn: PriceFn | None,
) -> None:
    if event.is_internal:
        return
    if event.type == "fee" and event.fee_symbol and event.fee_amount:
        _dispose(
            states,
            event.fee_symbol,
            event.fee_amount,
            proceeds=_marked_proceeds(event.fee_symbol, event.fee_amount, event.ts, None, price_fn),
            method=method,
            ts=event.ts,
        )
        return

    if event.amount <= 0:
        return

    if event.direction == "in" or event.type in {"trade_buy", "deposit", "transfer_in", "airdrop", "reward"}:
        cost = _acquisition_cost(event, price_fn)
        _acquire(states, event.symbol, event.amount, cost, event.ts, method, is_trade=event.type.startswith("trade"))
        if event.type == "trade_buy" and event.quote_symbol and event.quote_amount and event.quote_amount > 0:
            quote_state = states.get(event.quote_symbol)
            if quote_state and quote_state.qty > 0:
                _dispose(
                    states,
                    event.quote_symbol,
                    min(event.quote_amount, quote_state.qty),
                    proceeds=event.quote_amount if event.quote_symbol in STABLES else _marked_proceeds(
                        event.quote_symbol, event.quote_amount, event.ts, event.quote_amount, price_fn
                    ),
                    method=method,
                    ts=event.ts,
                    is_trade=True,
                )
        if event.fee_symbol and event.fee_amount and event.fee_amount > 0:
            _dispose(
                states,
                event.fee_symbol,
                event.fee_amount,
                proceeds=_marked_proceeds(event.fee_symbol, event.fee_amount, event.ts, None, price_fn),
                method=method,
                ts=event.ts,
            )
        return

    proceeds = _disposal_proceeds(event, price_fn)
    _dispose(states, event.symbol, event.amount, proceeds, method, event.ts, is_trade=event.type.startswith("trade"))
    if event.type == "trade_sell" and event.quote_symbol and event.quote_amount and event.quote_amount > 0:
        _acquire(
            states,
            event.quote_symbol,
            event.quote_amount,
            event.quote_amount if event.quote_symbol in STABLES else _marked_proceeds(
                event.quote_symbol, event.quote_amount, event.ts, event.quote_amount, price_fn
            ),
            event.ts,
            method,
            is_trade=True,
        )
    if event.fee_symbol and event.fee_amount and event.fee_amount > 0:
        _dispose(
            states,
            event.fee_symbol,
            event.fee_amount,
            proceeds=_marked_proceeds(event.fee_symbol, event.fee_amount, event.ts, None, price_fn),
            method=method,
            ts=event.ts,
        )


def _acquire(
    states: dict[str, SymbolState],
    symbol: str,
    qty: Decimal,
    cost: Decimal,
    ts: datetime,
    method: str,
    is_trade: bool = False,
) -> None:
    state = states.setdefault(symbol, SymbolState())
    if qty <= 0:
        return
    if is_trade:
        state.trade_count += 1
    if method == "fifo":
        state.lots.append(Lot(qty=qty, cost=cost, opened_at=ts))
        state.qty += qty
        state.cost += cost
    else:
        state.qty += qty
        state.cost += cost


def _dispose(
    states: dict[str, SymbolState],
    symbol: str,
    qty: Decimal,
    proceeds: Decimal,
    method: str,
    ts: datetime,
    is_trade: bool = False,
) -> None:
    state = states.setdefault(symbol, SymbolState())
    if qty <= 0:
        return
    if is_trade:
        state.trade_count += 1
    sold = qty
    allocated_cost = Decimal("0")
    if method == "fifo" and state.lots:
        remaining = qty
        while remaining > 0 and state.lots:
            lot = state.lots[0]
            take = min(lot.qty, remaining)
            lot_cost = (lot.cost / lot.qty) * take if lot.qty else Decimal("0")
            allocated_cost += lot_cost
            lot.qty -= take
            lot.cost -= lot_cost
            remaining -= take
            hold = Decimal(str((ts - lot.opened_at).total_seconds() / 86400))
            state.hold_days_sum += hold
            state.hold_count += 1
            if lot.qty <= 0:
                state.lots.pop(0)
        sold = qty - remaining
    else:
        avg = state.cost / state.qty if state.qty > 0 else Decimal("0")
        sold = min(qty, state.qty) if state.qty > 0 else qty
        allocated_cost = avg * sold
        if state.qty > 0:
            state.hold_count += 1

    realized = proceeds * (sold / qty if qty else Decimal("1")) - allocated_cost
    state.realized += realized
    if is_trade:
        if realized > 0:
            state.win_trades += 1
    state.qty -= sold
    state.cost -= allocated_cost
    if state.qty < 0:
        state.qty = Decimal("0")
        state.cost = Decimal("0")
        state.lots = []
    if state.qty == 0:
        state.cost = Decimal("0")


def _acquisition_cost(event: LedgerLike, price_fn: PriceFn | None) -> Decimal:
    if event.type in {"airdrop", "reward"}:
        return Decimal("0")
    if event.quote_amount and event.quote_symbol:
        if event.quote_symbol in STABLES:
            return event.quote_amount
        px = price_fn(event.quote_symbol, event.ts) if price_fn else None
        if px is not None:
            return event.quote_amount * px
        return event.quote_amount
    px = price_fn(event.symbol, event.ts) if price_fn else None
    if px is None:
        return Decimal("0")
    return event.amount * px


def _disposal_proceeds(event: LedgerLike, price_fn: PriceFn | None) -> Decimal:
    if event.quote_amount and event.quote_symbol:
        if event.quote_symbol in STABLES:
            return event.quote_amount
        px = price_fn(event.quote_symbol, event.ts) if price_fn else None
        if px is not None:
            return event.quote_amount * px
        return event.quote_amount
    return _marked_proceeds(event.symbol, event.amount, event.ts, None, price_fn)


def _marked_proceeds(
    symbol: str,
    amount: Decimal,
    ts: datetime,
    explicit: Decimal | None,
    price_fn: PriceFn | None,
) -> Decimal:
    if explicit is not None and symbol in STABLES:
        return explicit
    if symbol in STABLES:
        return amount
    px = price_fn(symbol, ts) if price_fn else None
    if px is None:
        return Decimal("0")
    return amount * px
