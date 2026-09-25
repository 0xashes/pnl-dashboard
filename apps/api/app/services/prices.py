from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable

import httpx
from sqlalchemy.orm import Session

from app.chains import COINGECKO_IDS, STABLES
from app.models import LedgerEvent, Price, Token
from app.util import dec, get_setting, utcnow


def price_on(db: Session, symbol: str, day: str) -> tuple[Decimal | None, bool]:
    symbol = symbol.upper()
    if symbol in STABLES or symbol == "USD":
        return Decimal("1"), False
    row = db.query(Price).filter(Price.symbol == symbol, Price.day == day).one_or_none()
    if row:
        return dec(row.price_usd), False
    return None, True


def latest_price(db: Session, symbol: str) -> tuple[Decimal | None, bool]:
    symbol = symbol.upper()
    if symbol in STABLES or symbol == "USD":
        return Decimal("1"), False
    row = (
        db.query(Price)
        .filter(Price.symbol == symbol)
        .order_by(Price.day.desc())
        .first()
    )
    if row:
        return dec(row.price_usd), False
    return None, True


def ensure_prices(db: Session, symbols: Iterable[str], start: datetime | None, end: datetime | None = None) -> None:
    end = end or utcnow()
    start = start or (end - timedelta(days=30))
    wanted = {s.upper() for s in symbols if s}
    for symbol in wanted:
        if symbol in STABLES or symbol == "USD":
            _upsert(db, symbol, end.date().isoformat(), Decimal("1"), "stable")
            continue
        cg_id = _coingecko_id(db, symbol)
        if not cg_id:
            continue
        _fetch_range(db, symbol, cg_id, start.date(), end.date())
    db.commit()


def _coingecko_id(db: Session, symbol: str) -> str | None:
    if symbol in COINGECKO_IDS:
        return COINGECKO_IDS[symbol]
    token = db.query(Token).filter(Token.symbol == symbol, Token.coingecko_id.isnot(None)).first()
    if token and token.coingecko_id:
        return token.coingecko_id
    api_key = get_setting(db, "coingecko_api_key")
    try:
        headers = {"x-cg-demo-api-key": api_key} if api_key else {}
        with httpx.Client(timeout=30.0, headers=headers) as client:
            resp = client.get("https://api.coingecko.com/api/v3/search", params={"query": symbol})
            resp.raise_for_status()
            coins = (resp.json() or {}).get("coins") or []
        match = next((c for c in coins if str(c.get("symbol", "")).upper() == symbol), None)
        if match and match.get("id"):
            db.query(Token).filter(Token.symbol == symbol).update({"coingecko_id": match["id"]})
            return match["id"]
    except Exception:
        return None
    return None


def _fetch_range(db: Session, symbol: str, cg_id: str, start: date, end: date) -> None:
    existing = {
        r.day
        for r in db.query(Price.day).filter(Price.symbol == symbol, Price.day >= start.isoformat(), Price.day <= end.isoformat())
    }
    cursor = start
    api_key = get_setting(db, "coingecko_api_key")
    headers = {"x-cg-demo-api-key": api_key} if api_key else {}
    while cursor <= end:
        chunk_end = min(cursor + timedelta(days=90), end)
        need = False
        d = cursor
        while d <= chunk_end:
            if d.isoformat() not in existing:
                need = True
                break
            d += timedelta(days=1)
        if not need:
            cursor = chunk_end + timedelta(days=1)
            continue
        frm = int(datetime.combine(cursor, datetime.min.time(), tzinfo=timezone.utc).timestamp())
        to = int(datetime.combine(chunk_end, datetime.max.time(), tzinfo=timezone.utc).timestamp())
        try:
            with httpx.Client(timeout=45.0, headers=headers) as client:
                resp = client.get(
                    f"https://api.coingecko.com/api/v3/coins/{cg_id}/market_chart/range",
                    params={"vs_currency": "usd", "from": frm, "to": to},
                )
                resp.raise_for_status()
                prices = (resp.json() or {}).get("prices") or []
        except Exception:
            cursor = chunk_end + timedelta(days=1)
            continue
        by_day: dict[str, Decimal] = {}
        for ts_ms, px in prices:
            day = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).date().isoformat()
            by_day[day] = Decimal(str(px))
        for day, px in by_day.items():
            _upsert(db, symbol, day, px, "coingecko")
            existing.add(day)
        try:
            with httpx.Client(timeout=30.0, headers=headers) as client:
                resp = client.get(
                    "https://api.coingecko.com/api/v3/simple/price",
                    params={"ids": cg_id, "vs_currencies": "usd"},
                )
                if resp.status_code == 200:
                    now_px = ((resp.json() or {}).get(cg_id) or {}).get("usd")
                    if now_px is not None:
                        _upsert(db, symbol, utcnow().date().isoformat(), Decimal(str(now_px)), "coingecko")
        except Exception:
            pass
        cursor = chunk_end + timedelta(days=1)


def _upsert(db: Session, symbol: str, day: str, price: Decimal, source: str) -> None:
    row = db.query(Price).filter(Price.symbol == symbol, Price.day == day).one_or_none()
    if row:
        row.price_usd = format(price, "f")
        row.source = source
    else:
        db.add(Price(symbol=symbol, day=day, price_usd=format(price, "f"), source=source))
