"""管理者認証（デモ用）。

- パスワードは PBKDF2-HMAC-SHA256 でハッシュ化してDBに保存する（平文保存はしない）。
- ログイン成功時に HMAC 署名付きトークンを発行し、管理系APIはそのトークンを必須とする。
- 署名鍵は環境変数 ADMIN_TOKEN_SECRET で差し替え可能（未設定時は起動ごとにランダム生成）。
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

# 署名鍵は公開リポジトリに固定値を置かない。環境変数が無ければ起動ごとにランダム生成する
# （その場合、再起動すると既存トークンは無効になる。デモ用途ではそれで問題ない）
_TOKEN_SECRET = os.getenv("ADMIN_TOKEN_SECRET") or secrets.token_hex(32)
_TOKEN_TTL_SECONDS = 60 * 60 * 12  # 12時間
_PBKDF2_ITERATIONS = 100_000

# デモ用管理者アカウント（表示名は従来の対応担当者表記に合わせている）
DEMO_ADMINS = [
    ("sakai", "酒井（CS担当）", "sakai-demo"),
    ("tanaka", "田中（CS担当）", "tanaka-demo"),
    ("suzuki", "鈴木（CS担当）", "suzuki-demo"),
]


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _algo, iterations, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def create_token(username: str, display_name: str) -> str:
    payload = {
        "sub": username,
        "name": display_name,
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    body = _b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    signature = hmac.new(_TOKEN_SECRET.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64encode(signature)}"


def verify_token(token: str) -> dict | None:
    try:
        body, signature = token.split(".", 1)
        expected = hmac.new(_TOKEN_SECRET.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64decode(signature), expected):
            return None
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except Exception:
        return None
    if payload.get("exp", 0) < int(time.time()):
        return None
    return payload


def seed_demo_admins(db) -> None:
    """デモ用管理者アカウントが無ければ作成する（既存分は変更しない）。"""
    from .. import models

    for username, display_name, password in DEMO_ADMINS:
        exists = db.query(models.AdminUser).filter(models.AdminUser.username == username).first()
        if not exists:
            db.add(
                models.AdminUser(
                    username=username,
                    display_name=display_name,
                    password_hash=hash_password(password),
                )
            )
    db.commit()
