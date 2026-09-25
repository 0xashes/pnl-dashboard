from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.chains import CEX_DEFS, CHAIN_DEFS, CHAIN_BY_ID, CHAIN_ICONS
from app.crypto import decrypt_json, encrypt_json, mask_secret
from app.db import get_db
from app.models import Account, Chain, LedgerEvent, SyncState
from app.schemas import AccountOut, AccountPatch, CexCreate, WalletCreate
from app.services.accounts import chain_payload, dump_chains, parse_chains, validate_chain_ids
from app.util import utcnow

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


def _to_out(account: Account, state: SyncState | None, seq: int = 0) -> AccountOut:
    chains = parse_chains(account)
    creds = decrypt_json(account.credentials_enc) if account.type == "cex" else {}
    return AccountOut(
        id=account.id,
        seq=seq,
        type=account.type,
        note=account.note or "",
        name=account.note or account.name or "",
        chain=chains[0] if chains else account.chain,
        chains=chains,
        chain_meta=[chain_payload(cid) for cid in chains],
        address=account.address,
        exchange=account.exchange,
        has_credentials=bool(account.credentials_enc),
        api_key=str(creds.get("api_key") or ""),
        api_key_hint=mask_secret(creds.get("api_key"), head=2, tail=4),
        sync_status=state.last_status if state else "idle",
        last_sync_at=state.last_finished_at if state else None,
        last_error=state.last_error if state else None,
        last_event_count=state.last_event_count if state else 0,
    )


@router.get("", response_model=list[AccountOut])
def list_accounts(db: Session = Depends(get_db)):
    accounts = db.query(Account).order_by(Account.id.asc()).all()
    states = {s.account_id: s for s in db.query(SyncState).all()}
    seq_wallet = 0
    seq_cex = 0
    out = []
    for account in accounts:
        if account.type == "wallet":
            seq_wallet += 1
            seq = seq_wallet
        else:
            seq_cex += 1
            seq = seq_cex
        out.append(_to_out(account, states.get(account.id), seq))
    return out


@router.get("/meta")
def account_meta():
    return {
        "chains": [
            {
                "id": c.id,
                "name": c.name,
                "kind": c.kind,
                "native_symbol": c.native_symbol,
                "explorer_web": c.explorer_web,
                "icon": CHAIN_ICONS.get(c.id, ""),
            }
            for c in CHAIN_DEFS
        ],
        "exchanges": CEX_DEFS,
    }


@router.post("/wallet", response_model=AccountOut)
def add_wallet(body: WalletCreate, db: Session = Depends(get_db)):
    try:
        chain_ids = validate_chain_ids(body.chains)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    kind = CHAIN_BY_ID[chain_ids[0]].kind
    address = body.address.strip()
    if kind == "evm":
        if not address.startswith("0x") or len(address) != 42:
            raise HTTPException(400, "EVM 地址格式不正确")
        address = address.lower()
    elif kind == "solana" and len(address) < 32:
        raise HTTPException(400, "Solana 地址格式不正确")
    existing = db.query(Account).filter(Account.type == "wallet", Account.address == address).one_or_none()
    if existing:
        raise HTTPException(400, "该地址已添加，可在列表里改备注或链")
    note = (body.note or "").strip()
    account = Account(
        type="wallet",
        name=note,
        note=note,
        chain=chain_ids[0],
        chains_json=dump_chains(chain_ids),
        address=address,
    )
    db.add(account)
    db.flush()
    db.add(SyncState(account_id=account.id, last_status="idle"))
    db.commit()
    db.refresh(account)
    return _to_out(account, db.get(SyncState, account.id), seq=db.query(Account).filter(Account.type == "wallet").count())


@router.post("/cex", response_model=AccountOut)
def add_cex(body: CexCreate, db: Session = Depends(get_db)):
    exchange = body.exchange.lower().strip()
    if exchange not in {x["id"] for x in CEX_DEFS}:
        raise HTTPException(400, "不支持的交易所")
    creds = {"api_key": body.api_key.strip()}
    if body.api_secret:
        creds["api_secret"] = body.api_secret.strip()
    if body.passphrase:
        creds["passphrase"] = body.passphrase.strip()
    note = (body.note or "").strip()
    account = Account(
        type="cex",
        name=note,
        note=note,
        exchange=exchange,
        credentials_enc=encrypt_json(creds),
        updated_at=utcnow(),
    )
    db.add(account)
    db.flush()
    db.add(SyncState(account_id=account.id, last_status="idle"))
    db.commit()
    db.refresh(account)
    return _to_out(account, db.get(SyncState, account.id), seq=db.query(Account).filter(Account.type == "cex").count())


@router.patch("/{account_id}", response_model=AccountOut)
def patch_account(account_id: int, body: AccountPatch, db: Session = Depends(get_db)):
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "账户不存在")
    if body.note is not None:
        note = body.note.strip()
        account.note = note
        account.name = note
    if body.chains is not None:
        if account.type != "wallet":
            raise HTTPException(400, "只有钱包可以改链")
        try:
            chain_ids = validate_chain_ids(body.chains)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        account.chains_json = dump_chains(chain_ids)
        account.chain = chain_ids[0]
        if db.get(Chain, chain_ids[0]) is None:
            raise HTTPException(400, "未知链")
    if body.api_key is not None or body.api_secret is not None or body.passphrase is not None:
        if account.type != "cex":
            raise HTTPException(400, "只有交易所可以改密钥")
        creds = decrypt_json(account.credentials_enc)
        if body.api_key is not None:
            if not body.api_key.strip():
                raise HTTPException(400, "API Key 不能为空")
            creds["api_key"] = body.api_key.strip()
        if body.api_secret is not None:
            if not body.api_secret.strip():
                raise HTTPException(400, "Secret 不能为空")
            creds["api_secret"] = body.api_secret.strip()
        if body.passphrase is not None:
            phrase = body.passphrase.strip()
            if phrase:
                creds["passphrase"] = phrase
            else:
                creds.pop("passphrase", None)
        account.credentials_enc = encrypt_json(creds)
    account.updated_at = utcnow()
    db.commit()
    db.refresh(account)
    same = db.query(Account).filter(Account.type == account.type, Account.id <= account.id).count()
    return _to_out(account, db.get(SyncState, account.id), seq=same)


@router.delete("/{account_id}")
def delete_account(account_id: int, db: Session = Depends(get_db)):
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "账户不存在")
    db.query(SyncState).filter(SyncState.account_id == account_id).delete()
    db.query(LedgerEvent).filter(LedgerEvent.account_id == account_id).delete()
    db.delete(account)
    db.commit()
    from app.services.engine import recompute_pnl

    recompute_pnl(db)
    return {"ok": True}
