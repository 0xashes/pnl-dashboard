from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal, localcontext
from typing import Any

import httpx

from app.adapters.base import NormalizedEvent
from app.chains import CHAIN_BY_ID, canonical_symbol
from app.models import Account, Chain
from app.util import dec, ts_to_dt, utcnow

ZERO_ADDR = "0x0000000000000000000000000000000000000000"


class EvmAdapter:
    def __init__(self, account: Account, chain: Chain, api_key: str = ""):
        self.account = account
        self.chain = chain
        self.api_key = api_key
        self.address = (account.address or "").lower()
        self.spec = CHAIN_BY_ID[chain.id]

    def fetch_events(self) -> tuple[list[NormalizedEvent], dict[str, Any]]:
        notes: dict[str, Any] = {"errors": []}
        native = self._safe("txlist", notes)
        tokens = self._safe("tokentx", notes)
        internal = self._safe("txlistinternal", notes)
        grouped: dict[str, dict[str, list]] = defaultdict(lambda: {"native": [], "token": [], "internal": []})
        for row in native:
            grouped[row.get("hash", "")]["native"].append(row)
        for row in tokens:
            grouped[row.get("hash", "")]["token"].append(row)
        for row in internal:
            grouped[row.get("hash", "")]["internal"].append(row)

        events: list[NormalizedEvent] = []
        for tx_hash, bundle in grouped.items():
            if not tx_hash:
                continue
            events.extend(self._classify(tx_hash, bundle))
        notes["event_count"] = len(events)
        notes["tx_count"] = len(grouped)
        return events, notes

    def _safe(self, action: str, notes: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            return self._paged(action)
        except Exception as exc:
            notes["errors"].append(f"{action}: {exc}")
            return []

    def _paged(self, action: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        page = 1
        while page <= 40:
            batch = self._call(action, page=page, offset=1000)
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < 1000:
                break
            page += 1
        return rows

    def _call(self, action: str, page: int, offset: int) -> list[dict[str, Any]]:
        params = {
            "module": "account",
            "action": action,
            "address": self.address,
            "startblock": 0,
            "endblock": 99999999,
            "page": page,
            "offset": offset,
            "sort": "asc",
            "apikey": self.api_key or "YourApiKeyToken",
        }
        url = self.spec.explorer_api_url
        if self.spec.explorer_api_type == "etherscan_v2" and self.spec.explorer_chainid:
            params["chainid"] = self.spec.explorer_chainid
        with httpx.Client(timeout=45.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        result = data.get("result")
        if isinstance(result, str):
            if result.lower() in {"no transactions found", "no records found"}:
                return []
            raise RuntimeError(result)
        if not result:
            return []
        if not isinstance(result, list):
            return []
        return result

    def _classify(self, tx_hash: str, bundle: dict[str, list]) -> list[NormalizedEvent]:
        events: list[NormalizedEvent] = []
        native_rows = bundle["native"]
        token_rows = [r for r in bundle["token"] if _involves(r, self.address)]
        internal_rows = bundle["internal"]
        ts = _row_ts(native_rows or token_rows or internal_rows)

        legs: list[tuple[str, str, Decimal, str, int, str]] = []
        # symbol, direction, amount, contract, decimals, name
        native_symbol = self.chain.native_symbol
        fee_added = False

        for row in native_rows:
            frm = (row.get("from") or "").lower()
            to = (row.get("to") or "").lower()
            value = _wei(row.get("value"), 18)
            if frm == self.address and to == self.address:
                continue
            if value > 0:
                if to == self.address:
                    legs.append((native_symbol, "in", value, "", 18, native_symbol))
                elif frm == self.address:
                    legs.append((native_symbol, "out", value, "", 18, native_symbol))
            if frm == self.address and not fee_added:
                gas = dec(row.get("gasUsed") or 0) * dec(row.get("gasPrice") or 0)
                fee = gas / Decimal(10**18)
                if fee > 0:
                    events.append(
                        self._event(
                            tx_hash,
                            ts,
                            "fee",
                            native_symbol,
                            fee,
                            "out",
                            "",
                            18,
                            native_symbol,
                            to,
                            suffix="gas",
                            raw=row,
                        )
                    )
                    fee_added = True

        for row in internal_rows:
            frm = (row.get("from") or "").lower()
            to = (row.get("to") or "").lower()
            value = _wei(row.get("value"), 18)
            if value <= 0:
                continue
            if to == self.address:
                legs.append((native_symbol, "in", value, "", 18, native_symbol))
            elif frm == self.address:
                legs.append((native_symbol, "out", value, "", 18, native_symbol))

        for row in token_rows:
            decimals = int(row.get("tokenDecimal") or 18)
            amount = _wei(row.get("value"), decimals)
            if amount <= 0:
                continue
            symbol = canonical_symbol(row.get("tokenSymbol") or "TOKEN")
            contract = (row.get("contractAddress") or "").lower()
            name = row.get("tokenName") or symbol
            frm = (row.get("from") or "").lower()
            to = (row.get("to") or "").lower()
            if frm == ZERO_ADDR and to == self.address:
                events.append(
                    self._event(
                        tx_hash, ts, "airdrop", symbol, amount, "in", contract, decimals, name, frm, suffix=contract, raw=row
                    )
                )
                continue
            if to == self.address:
                legs.append((symbol, "in", amount, contract, decimals, name))
            elif frm == self.address:
                legs.append((symbol, "out", amount, contract, decimals, name))

        in_legs = [x for x in legs if x[1] == "in"]
        out_legs = [x for x in legs if x[1] == "out"]
        if in_legs and out_legs:
            in_legs.sort(key=lambda x: x[2], reverse=True)
            out_legs.sort(key=lambda x: x[2], reverse=True)
            buy = in_legs[0]
            sell = out_legs[0]
            events.append(
                self._event(
                    tx_hash,
                    ts,
                    "trade_buy",
                    buy[0],
                    buy[2],
                    "in",
                    buy[3],
                    buy[4],
                    buy[5],
                    None,
                    suffix=f"swap-in-{buy[3]}",
                    quote_symbol=sell[0],
                    quote_amount=sell[2],
                    raw={"in": buy, "out": sell},
                )
            )
            for extra in in_legs[1:]:
                events.append(
                    self._event(tx_hash, ts, "transfer_in", extra[0], extra[2], "in", extra[3], extra[4], extra[5], None, suffix=extra[3], raw={})
                )
            for extra in out_legs[1:]:
                events.append(
                    self._event(tx_hash, ts, "transfer_out", extra[0], extra[2], "out", extra[3], extra[4], extra[5], None, suffix=extra[3], raw={})
                )
        else:
            for symbol, direction, amount, contract, decimals, name in legs:
                etype = "transfer_in" if direction == "in" else "transfer_out"
                events.append(
                    self._event(tx_hash, ts, etype, symbol, amount, direction, contract, decimals, name, None, suffix=contract or "native", raw={})
                )
        return events

    def _event(
        self,
        tx_hash: str,
        ts: datetime,
        etype: str,
        symbol: str,
        amount: Decimal,
        direction: str,
        contract: str,
        decimals: int,
        name: str,
        counterparty: str | None,
        suffix: str,
        raw: dict[str, Any],
        quote_symbol: str | None = None,
        quote_amount: Decimal | None = None,
    ) -> NormalizedEvent:
        return NormalizedEvent(
            external_id=f"evm:{self.chain.id}:{self.address}:{tx_hash}:{etype}:{suffix}",
            ts=ts,
            type=etype,
            symbol=canonical_symbol(symbol),
            amount=amount,
            direction=direction,
            chain=self.chain.id,
            contract=contract,
            decimals=decimals,
            token_name=name,
            counterparty=counterparty,
            tx_hash=tx_hash,
            quote_symbol=canonical_symbol(quote_symbol) if quote_symbol else None,
            quote_amount=quote_amount,
            raw=raw if isinstance(raw, dict) else {"raw": str(raw)},
            source="evm",
        )


def _involves(row: dict[str, Any], address: str) -> bool:
    return (row.get("from") or "").lower() == address or (row.get("to") or "").lower() == address


def _row_ts(rows: list[dict[str, Any]]) -> datetime:
    if not rows:
        return utcnow()
    return ts_to_dt(rows[0].get("timeStamp") or rows[0].get("timestamp"))


def _wei(value: Any, decimals: int) -> Decimal:
    raw = dec(value)
    if raw == 0:
        return Decimal("0")
    with localcontext() as ctx:
        ctx.prec = 50
        return raw / (Decimal(10) ** decimals)
