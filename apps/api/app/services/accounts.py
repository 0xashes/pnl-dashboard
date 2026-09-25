from __future__ import annotations

import json

from app.chains import CHAIN_BY_ID, CHAIN_ICONS


def parse_chains(account) -> list[str]:
    raw = getattr(account, "chains_json", "") or ""
    ids: list[str] = []
    if raw:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, list):
                ids = [str(x) for x in loaded if x]
        except json.JSONDecodeError:
            ids = []
    if not ids and getattr(account, "chain", None):
        ids = [account.chain]
    return [cid for cid in ids if cid in CHAIN_BY_ID]


def dump_chains(chain_ids: list[str]) -> str:
    unique: list[str] = []
    for cid in chain_ids:
        if cid in CHAIN_BY_ID and cid not in unique:
            unique.append(cid)
    return json.dumps(unique)


def chain_payload(cid: str) -> dict:
    spec = CHAIN_BY_ID[cid]
    return {
        "id": spec.id,
        "name": spec.name,
        "kind": spec.kind,
        "native_symbol": spec.native_symbol,
        "icon": CHAIN_ICONS.get(spec.id, ""),
    }


def validate_chain_ids(chain_ids: list[str]) -> list[str]:
    if not chain_ids:
        raise ValueError("至少选择一条链")
    unknown = [cid for cid in chain_ids if cid not in CHAIN_BY_ID]
    if unknown:
        raise ValueError(f"未知链: {', '.join(unknown)}")
    kinds = {CHAIN_BY_ID[cid].kind for cid in chain_ids}
    if "evm" in kinds and "solana" in kinds:
        raise ValueError("Solana 与 EVM 地址格式不同，请分开添加")
    return [cid for cid in chain_ids if cid in CHAIN_BY_ID]
