import secrets
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


def generate_state_token() -> str:
    return secrets.token_urlsafe(32)


def generate_session_id() -> str:
    return secrets.token_urlsafe(48)


def _get_fernet() -> Fernet | None:
    key = get_settings().token_encryption_key
    if not key:
        return None
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_token(value: str) -> str:
    fernet = _get_fernet()
    if fernet is None:
        return value
    return fernet.encrypt(value.encode()).decode()


def decrypt_token(value: str) -> str:
    fernet = _get_fernet()
    if fernet is None:
        return value
    try:
        return fernet.decrypt(value.encode()).decode()
    except InvalidToken:
        return ""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)