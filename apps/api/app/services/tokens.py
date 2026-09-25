from __future__ import annotations

from sqlalchemy.orm import Session

from app.chains import COINGECKO_IDS, STABLES, canonical_symbol
from app.models import Token


def get_or_create_token(
    db: Session,
    *,
    chain: str,
    contract: str,
    symbol: str,
    decimals: int = 18,
    name: str = "",
) -> Token:
    contract = (contract or "").lower() if chain != "cex" else (contract or symbol).upper()
    if chain == "cex":
        contract = canonical_symbol(contract)
    symbol = canonical_symbol(symbol)
    row = (
        db.query(Token)
        .filter(Token.chain == chain, Token.contract == contract)
        .one_or_none()
    )
    if row:
        if not row.coingecko_id and symbol in COINGECKO_IDS:
            row.coingecko_id = COINGECKO_IDS[symbol]
        if symbol and row.symbol != symbol and row.symbol in {"UNKNOWN", "", contract[:8]}:
            row.symbol = symbol
        return row
    row = Token(
        chain=chain,
        contract=contract,
        symbol=symbol,
        name=name or symbol,
        decimals=decimals,
        coingecko_id=COINGECKO_IDS.get(symbol),
        is_stable=symbol in STABLES,
    )
    db.add(row)
    db.flush()
    return row
