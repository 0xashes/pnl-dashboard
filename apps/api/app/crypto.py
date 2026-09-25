from __future__ import annotations

import json
from typing import Any

from cryptography.fernet import Fernet

from app.config import MASTER_KEY_PATH


def _fernet() -> Fernet:
    if not MASTER_KEY_PATH.exists():
        MASTER_KEY_PATH.write_bytes(Fernet.generate_key())
        try:
            MASTER_KEY_PATH.chmod(0o600)
        except OSError:
            pass
    return Fernet(MASTER_KEY_PATH.read_bytes())


def encrypt_json(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _fernet().encrypt(raw).decode("utf-8")


def decrypt_json(token: str | None) -> dict[str, Any]:
    if not token:
        return {}
    raw = _fernet().decrypt(token.encode("utf-8"))
    data = json.loads(raw.decode("utf-8"))
    return data if isinstance(data, dict) else {}


def mask_secret(value: str | None, head: int = 4, tail: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= head + tail:
        if len(value) <= 2:
            return "•" * len(value)
        return value[0] + "•" * (len(value) - 2) + value[-1]
    return value[:head] + "•" * min(12, len(value) - head - tail) + value[-tail:]
