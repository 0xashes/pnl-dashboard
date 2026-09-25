from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.crypto import mask_secret
from app.db import get_db
from app.schemas import SettingsIn, SettingsOut
from app.util import get_setting, set_setting

router = APIRouter(prefix="/api/settings", tags=["settings"])

SECRET_KEYS = ("etherscan_api_key", "helius_api_key", "coingecko_api_key", "birdeye_api_key")


@router.get("", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)):
    etherscan = get_setting(db, "etherscan_api_key")
    helius = get_setting(db, "helius_api_key")
    coingecko = get_setting(db, "coingecko_api_key")
    birdeye = get_setting(db, "birdeye_api_key")
    return SettingsOut(
        etherscan_api_key=mask_secret(etherscan),
        helius_api_key=mask_secret(helius),
        coingecko_api_key=mask_secret(coingecko),
        birdeye_api_key=mask_secret(birdeye),
        cost_method=get_setting(db, "cost_method", "avg"),
        quote_currency=get_setting(db, "quote_currency", "USD"),
        watch_symbols=get_setting(db, "watch_symbols", ""),
        has_etherscan=bool(etherscan),
        has_helius=bool(helius),
        has_coingecko=bool(coingecko),
        has_birdeye=bool(birdeye),
    )


@router.put("", response_model=SettingsOut)
def update_settings(body: SettingsIn, db: Session = Depends(get_db)):
    data = body.model_dump(exclude_none=True)
    for key, value in data.items():
        if key in SECRET_KEYS and (not value or "•" in str(value)):
            continue
        set_setting(db, key, str(value), is_secret=key in SECRET_KEYS)
    if body.cost_method:
        method = body.cost_method.lower()
        set_setting(db, "cost_method", "fifo" if method == "fifo" else "avg")
    db.commit()
    from app.services.engine import recompute_pnl

    if body.cost_method:
        recompute_pnl(db)
    return read_settings(db)
