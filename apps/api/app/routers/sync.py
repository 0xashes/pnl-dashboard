from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Account, SyncState
from app.schemas import SyncResult
from app.services.sync import is_syncing, sync_account, sync_all

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("/status")
def sync_status(db: Session = Depends(get_db)):
    rows = db.query(SyncState).all()
    return {
        "syncing": is_syncing(),
        "accounts": [
            {
                "account_id": r.account_id,
                "status": r.last_status,
                "last_sync_at": r.last_finished_at,
                "last_error": r.last_error,
                "last_event_count": r.last_event_count,
            }
            for r in rows
        ],
    }


@router.post("/all", response_model=SyncResult)
def sync_everything(background: BackgroundTasks, db: Session = Depends(get_db)):
    ids = [a.id for a in db.query(Account).all()]
    if not ids:
        return SyncResult(ok=False, message="还没有账户", account_ids=[])
    background.add_task(sync_all)
    return SyncResult(ok=True, message="已开始全量同步", account_ids=ids)


@router.post("/{account_id}", response_model=SyncResult)
def sync_one(account_id: int, background: BackgroundTasks, db: Session = Depends(get_db)):
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "账户不存在")
    background.add_task(sync_account, account_id)
    return SyncResult(ok=True, message="已开始同步", account_ids=[account_id])
