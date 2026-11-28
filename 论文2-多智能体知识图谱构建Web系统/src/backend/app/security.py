"""口令哈希与访问令牌。"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time

import jwt

PBKDF2_ROUNDS = 200_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """PBKDF2-HMAC-SHA256 加盐哈希，返回 (哈希, 盐)。"""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS)
    return digest.hex(), salt


def verify_password(password: str, password_hash: str, salt: str) -> bool:
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, password_hash)


def create_token(user_id: int, username: str, role: str, secret: str, expire_hours: int) -> str:
    payload = {"sub": str(user_id), "username": username, "role": role, "exp": int(time.time()) + expire_hours * 3600}
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_token(token: str, secret: str) -> dict | None:
    try:
        return jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
