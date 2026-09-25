from __future__ import annotations

from sqlalchemy.orm import Session

from app.chains import CHAIN_DEFS, COINGECKO_IDS, STABLES
from app.models import AppSetting, Chain, Token
from app.util import get_setting


DEFAULT_SETTINGS = {
    "cost_method": ("avg", False),
    "quote_currency": ("USD", False),
    "watch_symbols": ("", False),
    "etherscan_api_key": ("", True),
    "helius_api_key": ("", True),
    "coingecko_api_key": ("", True),
    "birdeye_api_key": ("", True),
}


def seed_all(db: Session) -> None:
    for spec in CHAIN_DEFS:
        row = db.get(Chain, spec.id)
        payload = dict(
            name=spec.name,
            kind=spec.kind,
            chain_id=spec.chain_id,
            native_symbol=spec.native_symbol,
            explorer_api_type=spec.explorer_api_type,
            explorer_api_url=spec.explorer_api_url,
            explorer_chainid=spec.explorer_chainid,
            rpc_url=spec.rpc_url,
            explorer_web=spec.explorer_web,
        )
        if row is None:
            db.add(Chain(id=spec.id, **payload))
        else:
            for key, value in payload.items():
                setattr(row, key, value)

    for key, (value, secret) in DEFAULT_SETTINGS.items():
        if db.get(AppSetting, key) is None:
            db.add(AppSetting(key=key, value=value, is_secret=secret))

    for symbol, cg in COINGECKO_IDS.items():
        existing = (
            db.query(Token)
            .filter(Token.chain == "cex", Token.contract == symbol)
            .one_or_none()
        )
        if existing is None:
            db.add(
                Token(
                    chain="cex",
                    contract=symbol,
                    symbol=symbol,
                    name=symbol,
                    decimals=8,
                    coingecko_id=cg,
                    is_stable=symbol in STABLES,
                )
            )
    db.commit()


def cost_method(db: Session) -> str:
    method = get_setting(db, "cost_method", "avg").lower()
    return "fifo" if method == "fifo" else "avg"
