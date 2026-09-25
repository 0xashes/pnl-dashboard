from datetime import datetime
from decimal import Decimal

from app.services.pnl import LedgerLike, replay


def _e(**kwargs) -> LedgerLike:
    base = dict(ts=datetime(2024, 1, 1), type="trade_buy", symbol="BTC", amount=Decimal("1"), direction="in")
    base.update(kwargs)
    return LedgerLike(**base)


def test_avg_cost_buy_sell():
    events = [
        _e(ts=datetime(2024, 1, 1), type="trade_buy", symbol="BTC", amount=Decimal("2"), direction="in", quote_symbol="USDT", quote_amount=Decimal("20000")),
        _e(ts=datetime(2024, 1, 2), type="trade_buy", symbol="BTC", amount=Decimal("2"), direction="in", quote_symbol="USDT", quote_amount=Decimal("40000")),
        _e(ts=datetime(2024, 1, 3), type="trade_sell", symbol="BTC", amount=Decimal("2"), direction="out", quote_symbol="USDT", quote_amount=Decimal("40000")),
    ]
    states = replay(events, method="avg", price_fn=lambda s, t: Decimal("1") if s == "USDT" else Decimal("20000"))
    btc = states["BTC"]
    assert btc.qty == Decimal("2")
    assert btc.cost == Decimal("30000")
    assert btc.realized == Decimal("10000")


def test_fifo_cost():
    events = [
        _e(ts=datetime(2024, 1, 1), type="trade_buy", symbol="ETH", amount=Decimal("1"), direction="in", quote_symbol="USDT", quote_amount=Decimal("1000")),
        _e(ts=datetime(2024, 1, 2), type="trade_buy", symbol="ETH", amount=Decimal("1"), direction="in", quote_symbol="USDT", quote_amount=Decimal("3000")),
        _e(ts=datetime(2024, 1, 3), type="trade_sell", symbol="ETH", amount=Decimal("1"), direction="out", quote_symbol="USDT", quote_amount=Decimal("2000")),
    ]
    states = replay(events, method="fifo", price_fn=lambda s, t: Decimal("1"))
    eth = states["ETH"]
    assert eth.qty == Decimal("1")
    assert eth.cost == Decimal("3000")
    assert eth.realized == Decimal("1000")


def test_airdrop_zero_cost():
    events = [
        _e(ts=datetime(2024, 1, 1), type="airdrop", symbol="PEPE", amount=Decimal("1000"), direction="in"),
        _e(ts=datetime(2024, 1, 2), type="trade_sell", symbol="PEPE", amount=Decimal("1000"), direction="out", quote_symbol="USDT", quote_amount=Decimal("50")),
    ]
    states = replay(events, method="avg", price_fn=lambda s, t: Decimal("0") if s == "PEPE" else Decimal("1"))
    assert states["PEPE"].qty == Decimal("0")
    assert states["PEPE"].realized == Decimal("50")


def test_internal_skipped():
    events = [
        _e(ts=datetime(2024, 1, 1), type="trade_buy", symbol="SOL", amount=Decimal("10"), direction="in", quote_symbol="USDT", quote_amount=Decimal("1000")),
        _e(ts=datetime(2024, 1, 2), type="withdraw", symbol="SOL", amount=Decimal("10"), direction="out", is_internal=True),
        _e(ts=datetime(2024, 1, 2), type="deposit", symbol="SOL", amount=Decimal("10"), direction="in", is_internal=True),
    ]
    states = replay(events, method="avg", price_fn=lambda s, t: Decimal("100") if s == "SOL" else Decimal("1"))
    assert states["SOL"].qty == Decimal("10")
    assert states["SOL"].cost == Decimal("1000")
    assert states["SOL"].realized == Decimal("0")
