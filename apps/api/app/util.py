from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy.orm import Session

from app.models import AppSetting


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def as_naive(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def ms_to_dt(ms: int | float | None) -> datetime:
    if not ms:
        return utcnow()
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).replace(tzinfo=None)


def ts_to_dt(ts: int | float | None) -> datetime:
    if not ts:
        return utcnow()
    value = float(ts)
    if value > 10_000_000_000:
        value = value / 1000
    return datetime.fromtimestamp(value, tz=timezone.utc).replace(tzinfo=None)


def dec(value: Any, default: str = "0") -> Decimal:
    if value is None or value == "":
        return Decimal(default)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.get(AppSetting, key)
    if not row or row.value is None:
        return default
    return row.value


def set_setting(db: Session, key: str, value: str | None, is_secret: bool = False) -> None:
    row = db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=value, is_secret=is_secret))
    else:
        if value is None and is_secret:
            return
        if value == "" and is_secret:
            return
        row.value = value
        row.is_secret = is_secret


def days_ago(days: int) -> datetime:
    return utcnow() - timedelta(days=days)
