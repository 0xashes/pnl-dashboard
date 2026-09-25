from __future__ import annotations

from typing import Any, Callable

import ccxt

from app.adapters.base import NormalizedEvent
from app.chains import canonical_symbol
from app.crypto import decrypt_json
from app.models import Account
from app.util import dec, ms_to_dt


QUOTE_SET = {"USDT", "USDC", "USD", "FDUSD", "BUSD", "BTC", "ETH"}


class CexAdapter:
    def __init__(self, account: Account, extra_symbols: list[str] | None = None):
        self.account = account
        creds = decrypt_json(account.credentials_enc)
        exchange_id = (account.exchange or "").lower()
        if not hasattr(ccxt, exchange_id):
            raise ValueError(f"不支持的交易所: {exchange_id}")
        klass = getattr(ccxt, exchange_id)
        params: dict[str, Any] = {
            "apiKey": creds.get("api_key", ""),
            "secret": creds.get("api_secret", ""),
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        }
        if creds.get("passphrase"):
            params["password"] = creds["passphrase"]
        self.exchange = klass(params)
        self.extra_symbols = [s.upper() for s in (extra_symbols or []) if s.strip()]

    def fetch_events(self, since_ms: int | None = None) -> tuple[list[NormalizedEvent], dict[str, Any]]:
        self.exchange.load_markets()
        events: list[NormalizedEvent] = []
        notes: dict[str, Any] = {"errors": []}
        since_ms = since_ms or 0

        balance_codes: set[str] = set(self.extra_symbols)
        try:
            balance = self.exchange.fetch_balance()
            notes["balance"] = {
                k: v
                for k, v in (balance.get("total") or {}).items()
                if v and float(v) != 0
            }
            balance_codes.update(canonical_symbol(k) for k in notes["balance"].keys())
        except Exception as exc:
            notes["errors"].append(f"余额: {exc}")

        try:
            deposits = self._paginate(
                lambda since, limit: self.exchange.fetch_deposits(None, since, limit)
            )
            events.extend(self._map_io(deposits, "deposit"))
            balance_codes.update(canonical_symbol(x.get("currency")) for x in deposits)
        except Exception as exc:
            notes["errors"].append(f"充值: {exc}")

        try:
            withdrawals = self._paginate(
                lambda since, limit: self.exchange.fetch_withdrawals(None, since, limit)
            )
            events.extend(self._map_io(withdrawals, "withdraw"))
            balance_codes.update(canonical_symbol(x.get("currency")) for x in withdrawals)
        except Exception as exc:
            notes["errors"].append(f"提现: {exc}")

        try:
            events.extend(self._fetch_trades(balance_codes, since_ms))
        except Exception as exc:
            notes["errors"].append(f"成交: {exc}")

        try:
            if self.exchange.has.get("fetchLedger"):
                ledger = self._paginate(
                    lambda since, limit: self.exchange.fetch_ledger(None, since, limit)
                )
                events.extend(self._map_ledger(ledger))
        except Exception as exc:
            notes["errors"].append(f"账本: {exc}")

        notes["event_count"] = len(events)
        return events, notes

    def _fetch_trades(self, balance_codes: set[str], since_ms: int) -> list[NormalizedEvent]:
        events: list[NormalizedEvent] = []
        trades: list[dict[str, Any]] = []
        try:
            trades = self._paginate(lambda since, limit: self.exchange.fetch_my_trades(None, since, limit))
        except Exception:
            symbols = self._candidate_symbols(balance_codes)
            for symbol in symbols:
                try:
                    batch = self._paginate(
                        lambda since, limit, s=symbol: self.exchange.fetch_my_trades(s, since, limit)
                    )
                    trades.extend(batch)
                except Exception:
                    continue
        for trade in trades:
            mapped = self._map_trade(trade)
            if mapped:
                events.extend(mapped)
        return events

    def _candidate_symbols(self, balance_codes: set[str]) -> list[str]:
        out: list[str] = []
        for market in self.exchange.markets.values():
            if not market.get("spot") or not market.get("active", True):
                continue
            base = canonical_symbol(market.get("base"))
            quote = canonical_symbol(market.get("quote"))
            if quote not in QUOTE_SET:
                continue
            if base in balance_codes or quote in balance_codes or base in self.extra_symbols:
                out.append(market["symbol"])
        return out[:400]

    def _paginate(self, fetch_fn: Callable[[int | None, int], list], limit: int = 100) -> list:
        rows: list = []
        since: int | None = 1
        last_ts = -1
        for _ in range(80):
            try:
                batch = fetch_fn(since, limit) or []
            except TypeError:
                batch = fetch_fn(since, limit) or []
            if not batch:
                break
            rows.extend(batch)
            timestamps = [int(x.get("timestamp") or 0) for x in batch if x.get("timestamp")]
            if not timestamps:
                break
            max_ts = max(timestamps)
            if max_ts <= last_ts:
                break
            last_ts = max_ts
            since = max_ts + 1
            if len(batch) < limit:
                break
        return rows

    def _map_trade(self, trade: dict[str, Any]) -> list[NormalizedEvent]:
        symbol = trade.get("symbol") or ""
        side = (trade.get("side") or "").lower()
        amount = dec(trade.get("amount"))
        cost = dec(trade.get("cost"))
        if amount <= 0:
            return []
        base, quote = _split_market(symbol, trade)
        base = canonical_symbol(base)
        quote = canonical_symbol(quote)
        if cost <= 0:
            cost = amount * dec(trade.get("price"))
        ts = ms_to_dt(trade.get("timestamp"))
        fee = trade.get("fee") or {}
        fee_symbol = canonical_symbol(fee.get("currency")) if fee.get("currency") else None
        fee_amount = dec(fee.get("cost")) if fee.get("cost") is not None else None
        tid = str(trade.get("id") or trade.get("order") or f"{ts.isoformat()}-{base}-{amount}")
        ext = f"cex:{self.account.exchange}:{self.account.id}:trade:{tid}"
        event_type = "trade_buy" if side == "buy" else "trade_sell"
        direction = "in" if side == "buy" else "out"
        return [
            NormalizedEvent(
                external_id=ext,
                ts=ts,
                type=event_type,
                symbol=base,
                amount=amount,
                direction=direction,
                chain="cex",
                contract=base,
                quote_symbol=quote,
                quote_amount=cost if cost > 0 else None,
                fee_symbol=fee_symbol,
                fee_amount=fee_amount if fee_amount and fee_amount > 0 else None,
                tx_hash=str(trade.get("order") or ""),
                raw=trade,
                source="cex",
            )
        ]

    def _map_io(self, rows: list[dict[str, Any]], event_type: str) -> list[NormalizedEvent]:
        out: list[NormalizedEvent] = []
        for row in rows:
            amount = dec(row.get("amount"))
            if amount <= 0:
                continue
            symbol = canonical_symbol(row.get("currency") or row.get("code"))
            ts = ms_to_dt(row.get("timestamp"))
            rid = str(row.get("id") or row.get("txid") or f"{ts.isoformat()}-{symbol}-{amount}")
            direction = "in" if event_type == "deposit" else "out"
            out.append(
                NormalizedEvent(
                    external_id=f"cex:{self.account.exchange}:{self.account.id}:{event_type}:{rid}",
                    ts=ts,
                    type=event_type,
                    symbol=symbol,
                    amount=amount,
                    direction=direction,
                    chain="cex",
                    contract=symbol,
                    counterparty=row.get("address") or row.get("addressTo") or row.get("addressFrom"),
                    tx_hash=row.get("txid"),
                    fee_symbol=canonical_symbol(row.get("currency")) if row.get("fee") else None,
                    fee_amount=dec(row.get("fee")) if row.get("fee") else None,
                    raw=row,
                    source="cex",
                )
            )
        return out

    def _map_ledger(self, rows: list[dict[str, Any]]) -> list[NormalizedEvent]:
        out: list[NormalizedEvent] = []
        for row in rows:
            amount = abs(dec(row.get("amount")))
            if amount <= 0:
                continue
            kind = (row.get("type") or "").lower()
            if kind in {"trade", "fee", "transaction"}:
                continue
            mapped_type = {
                "deposit": "deposit",
                "withdrawal": "withdraw",
                "withdraw": "withdraw",
                "rebate": "reward",
                "reward": "reward",
                "airdrop": "airdrop",
                "transfer": "transfer_in" if dec(row.get("amount")) >= 0 else "transfer_out",
            }.get(kind)
            if not mapped_type:
                continue
            symbol = canonical_symbol(row.get("currency") or row.get("code"))
            ts = ms_to_dt(row.get("timestamp"))
            rid = str(row.get("id") or f"{ts.isoformat()}-{symbol}-{kind}")
            direction = "in" if mapped_type in {"deposit", "reward", "airdrop", "transfer_in"} else "out"
            out.append(
                NormalizedEvent(
                    external_id=f"cex:{self.account.exchange}:{self.account.id}:ledger:{rid}",
                    ts=ts,
                    type=mapped_type,
                    symbol=symbol,
                    amount=amount,
                    direction=direction,
                    chain="cex",
                    contract=symbol,
                    raw=row,
                    source="cex",
                )
            )
        return out


def _split_market(symbol: str, trade: dict[str, Any]) -> tuple[str, str]:
    if "/" in symbol:
        base, quote = symbol.split("/")[0], symbol.split("/")[1].split(":")[0]
        return base, quote
    info = trade.get("info") or {}
    return str(info.get("base") or symbol), str(info.get("quote") or "USDT")
