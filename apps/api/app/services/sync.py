from __future__ import annotations

import json
import threading

from sqlalchemy.orm import Session

from app.adapters.cex import CexAdapter
from app.adapters.evm import EvmAdapter
from app.adapters.solana import SolanaAdapter
from app.db import SessionLocal
from app.models import Account, Chain, LedgerEvent, SyncState
from app.services.engine import recompute_pnl
from app.services.ledger import upsert_events
from app.services.matching import match_internal_transfers
from app.services.prices import ensure_prices
from app.services.accounts import parse_chains
from app.util import get_setting, utcnow

_lock = threading.Lock()
_running: set[int] = set()


def is_syncing() -> bool:
    with _lock:
        return bool(_running)


def sync_account(account_id: int) -> None:
    with _lock:
        if account_id in _running:
            return
        _running.add(account_id)
    db = SessionLocal()
    try:
        _sync_one(db, account_id)
    finally:
        db.close()
        with _lock:
            _running.discard(account_id)


def sync_all() -> list[int]:
    db = SessionLocal()
    try:
        ids = [a.id for a in db.query(Account).all()]
    finally:
        db.close()
    for account_id in ids:
        sync_account(account_id)
    return ids


def _sync_one(db: Session, account_id: int) -> None:
    account = db.get(Account, account_id)
    if account is None:
        return
    state = db.get(SyncState, account_id)
    if state is None:
        state = SyncState(account_id=account_id)
        db.add(state)
        db.flush()
    state.last_started_at = utcnow()
    state.last_status = "running"
    state.last_error = None
    db.commit()
    inserted = 0
    notes: dict = {}
    try:
        watch = [s.strip() for s in get_setting(db, "watch_symbols", "").split(",") if s.strip()]
        if account.type == "cex":
            adapter = CexAdapter(account, extra_symbols=watch)
            events, notes = adapter.fetch_events()
        elif account.type == "wallet":
            chain_ids = parse_chains(account)
            if not chain_ids:
                raise RuntimeError("未配置链")
            all_events = []
            errors: list[str] = []
            for cid in chain_ids:
                chain = db.get(Chain, cid)
                if chain is None:
                    errors.append(f"{cid}: 未知链")
                    continue
                try:
                    if chain.kind == "evm":
                        adapter = EvmAdapter(account, chain, api_key=get_setting(db, "etherscan_api_key"))
                        events, part = adapter.fetch_events()
                    elif chain.kind == "solana":
                        adapter = SolanaAdapter(
                            account,
                            helius_key=get_setting(db, "helius_api_key"),
                            rpc_url=chain.rpc_url or "https://api.mainnet-beta.solana.com",
                        )
                        events, part = adapter.fetch_events()
                    else:
                        raise RuntimeError(f"不支持的链类型: {chain.kind}")
                    all_events.extend(events)
                    if part.get("errors"):
                        errors.extend(f"{cid}: {e}" for e in part["errors"])
                    notes[cid] = {k: v for k, v in part.items() if k != "errors"}
                except Exception as exc:
                    errors.append(f"{cid}: {exc}")
            events = all_events
            notes["errors"] = errors
        else:
            raise RuntimeError(f"未知账户类型: {account.type}")

        inserted = upsert_events(db, account.id, events)
        match_internal_transfers(db)
        symbols = {row[0] for row in db.query(LedgerEvent.symbol).distinct() if row[0]}
        first = db.query(LedgerEvent).order_by(LedgerEvent.ts.asc()).first()
        ensure_prices(db, symbols, first.ts if first else None)
        recompute_pnl(db)
        state = db.get(SyncState, account_id)
        if state is None:
            state = SyncState(account_id=account_id)
            db.add(state)
        state.last_status = "ok"
        state.last_event_count = inserted
        state.last_error = None if not notes.get("errors") else "; ".join(notes.get("errors") or [])[:2000]
        state.extra_json = json.dumps(notes, ensure_ascii=False, default=str)[:8000]
        state.cursor_json = json.dumps({"last_sync": utcnow().isoformat()})
        state.last_finished_at = utcnow()
        db.commit()
    except Exception as exc:
        db.rollback()
        state = db.get(SyncState, account_id)
        if state is None:
            state = SyncState(account_id=account_id)
            db.add(state)
        state.last_status = "error"
        state.last_error = str(exc)[:2000]
        state.last_event_count = 0
        state.last_finished_at = utcnow()
        db.commit()
