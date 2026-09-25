from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from app.adapters.base import NormalizedEvent
from app.chains import canonical_symbol
from app.models import Account
from app.util import dec, ts_to_dt, utcnow

SOL_MINT = "So11111111111111111111111111111111111111112"


class SolanaAdapter:
    def __init__(self, account: Account, helius_key: str = "", rpc_url: str = "https://api.mainnet-beta.solana.com"):
        self.account = account
        self.address = account.address or ""
        self.helius_key = helius_key
        self.rpc_url = rpc_url

    def fetch_events(self) -> tuple[list[NormalizedEvent], dict[str, Any]]:
        notes: dict[str, Any] = {"errors": []}
        if self.helius_key:
            try:
                txs = self._helius_txs()
                events = self._from_helius(txs)
                notes["event_count"] = len(events)
                notes["mode"] = "helius"
                return events, notes
            except Exception as exc:
                notes["errors"].append(f"Helius: {exc}")
        try:
            events = self._from_rpc()
            notes["event_count"] = len(events)
            notes["mode"] = "rpc"
            return events, notes
        except Exception as exc:
            notes["errors"].append(f"RPC: {exc}")
            return [], notes

    def _helius_txs(self) -> list[dict[str, Any]]:
        txs: list[dict[str, Any]] = []
        before = None
        with httpx.Client(timeout=45.0) as client:
            for _ in range(50):
                params: dict[str, Any] = {"api-key": self.helius_key, "limit": 100}
                if before:
                    params["before"] = before
                url = f"https://api.helius.xyz/v0/addresses/{self.address}/transactions"
                resp = client.get(url, params=params)
                resp.raise_for_status()
                batch = resp.json()
                if not isinstance(batch, list) or not batch:
                    break
                txs.extend(batch)
                before = batch[-1].get("signature")
                if len(batch) < 100:
                    break
        return txs

    def _from_helius(self, txs: list[dict[str, Any]]) -> list[NormalizedEvent]:
        events: list[NormalizedEvent] = []
        for tx in txs:
            sig = tx.get("signature") or ""
            ts = ts_to_dt(tx.get("timestamp"))
            tx_type = (tx.get("type") or "").upper()
            fee = dec(tx.get("fee") or 0) / Decimal(10**9)
            if fee > 0:
                events.append(
                    self._ev(
                        sig,
                        ts,
                        "fee",
                        "SOL",
                        fee,
                        "out",
                        SOL_MINT,
                        "sol-fee",
                        tx,
                    )
                )

            in_legs: list[tuple[str, Decimal, str, str]] = []
            out_legs: list[tuple[str, Decimal, str, str]] = []
            for tr in tx.get("tokenTransfers") or []:
                mint = tr.get("mint") or ""
                symbol = canonical_symbol(tr.get("symbol") or mint[:6])
                amount = abs(dec(tr.get("tokenAmount") or tr.get("amount")))
                if amount <= 0:
                    continue
                frm = tr.get("fromUserAccount") or ""
                to = tr.get("toUserAccount") or ""
                if to == self.address and frm != self.address:
                    in_legs.append((symbol, amount, mint, frm))
                elif frm == self.address and to != self.address:
                    out_legs.append((symbol, amount, mint, to))

            for tr in tx.get("nativeTransfers") or []:
                amount = abs(dec(tr.get("amount"))) / Decimal(10**9)
                if amount <= 0:
                    continue
                frm = tr.get("fromUserAccount") or ""
                to = tr.get("toUserAccount") or ""
                if to == self.address and frm != self.address:
                    in_legs.append(("SOL", amount, SOL_MINT, frm))
                elif frm == self.address and to != self.address:
                    out_legs.append(("SOL", amount, SOL_MINT, to))

            is_airdrop = tx_type in {"NFT_MINT", "TOKEN_MINT", "AIRDROP"} or (
                in_legs and not out_legs and tx_type in {"TRANSFER", "UNKNOWN", ""}
            )
            if tx_type == "SWAP" or (in_legs and out_legs):
                in_legs.sort(key=lambda x: x[1], reverse=True)
                out_legs.sort(key=lambda x: x[1], reverse=True)
                buy, sell = in_legs[0], out_legs[0]
                events.append(
                    self._ev(
                        sig,
                        ts,
                        "trade_buy",
                        buy[0],
                        buy[1],
                        "in",
                        buy[2],
                        f"swap-in-{buy[2]}",
                        tx,
                        quote_symbol=sell[0],
                        quote_amount=sell[1],
                    )
                )
                continue

            for symbol, amount, mint, other in in_legs:
                etype = "airdrop" if is_airdrop and not out_legs else "transfer_in"
                events.append(self._ev(sig, ts, etype, symbol, amount, "in", mint, mint, tx, counterparty=other))
            for symbol, amount, mint, other in out_legs:
                events.append(self._ev(sig, ts, "transfer_out", symbol, amount, "out", mint, mint, tx, counterparty=other))
        return events

    def _from_rpc(self) -> list[NormalizedEvent]:
        events: list[NormalizedEvent] = []
        sigs: list[str] = []
        before = None
        with httpx.Client(timeout=45.0) as client:
            for _ in range(20):
                payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getSignaturesForAddress",
                    "params": [self.address, {"limit": 100, **({"before": before} if before else {})}],
                }
                resp = client.post(self.rpc_url, json=payload)
                resp.raise_for_status()
                batch = resp.json().get("result") or []
                if not batch:
                    break
                for item in batch:
                    sigs.append(item["signature"])
                    ts = ts_to_dt(item.get("blockTime"))
                    events.append(
                        self._ev(
                            item["signature"],
                            ts,
                            "transfer_in",
                            "SOL",
                            Decimal("0"),
                            "in",
                            SOL_MINT,
                            "sig-placeholder",
                            item,
                        )
                    )
                before = batch[-1]["signature"]
                if len(batch) < 100:
                    break
        # placeholder zero-amount events are not useful; drop them
        return []

    def _ev(
        self,
        sig: str,
        ts: datetime,
        etype: str,
        symbol: str,
        amount: Decimal,
        direction: str,
        mint: str,
        suffix: str,
        raw: dict[str, Any],
        counterparty: str | None = None,
        quote_symbol: str | None = None,
        quote_amount: Decimal | None = None,
    ) -> NormalizedEvent:
        return NormalizedEvent(
            external_id=f"sol:{self.address}:{sig}:{etype}:{suffix}",
            ts=ts or utcnow(),
            type=etype,
            symbol=canonical_symbol(symbol),
            amount=amount,
            direction=direction,
            chain="solana",
            contract=mint,
            decimals=9 if symbol == "SOL" else 6,
            token_name=symbol,
            counterparty=counterparty,
            tx_hash=sig,
            quote_symbol=canonical_symbol(quote_symbol) if quote_symbol else None,
            quote_amount=quote_amount,
            raw=raw,
            source="solana",
        )
