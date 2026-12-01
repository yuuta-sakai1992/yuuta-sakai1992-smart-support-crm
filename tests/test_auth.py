# SmartSupport AI - 管理者認証と操作履歴のテスト
# 対象: app/main.py の認証必須API・ログイン・顧客向け履歴照合・監査ログ
# 実行: リポジトリルートで `python -m pytest tests/ -v`
# ※ テスト用に一時ディレクトリへ移動してからアプリを読み込む（本番DBを使わない）

import os
import sys
import tempfile

_REPO_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, _REPO_ROOT)

_TMP = tempfile.mkdtemp(prefix="smartsupport-test-")
os.symlink(os.path.join(_REPO_ROOT, "app"), os.path.join(_TMP, "app"))
os.chdir(_TMP)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def _login(username="sakai", password="sakai-demo"):
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return {"Authorization": "Bearer " + res.json()["access_token"]}


def _create_inquiry(content="ログインできない状態です"):
    res = client.post(
        "/api/inquiries",
        json={"customer_name": "テスト顧客", "email": "test@example.jp", "content": content},
    )
    assert res.status_code == 200
    return res.json()


# --- ログイン ---

def test_login_success_returns_display_name():
    res = client.post("/api/auth/login", json={"username": "sakai", "password": "sakai-demo"})
    assert res.status_code == 200
    body = res.json()
    assert body["display_name"] == "酒井（CS担当）"
    assert body["access_token"]


def test_login_wrong_password_rejected():
    res = client.post("/api/auth/login", json={"username": "sakai", "password": "wrong"})
    assert res.status_code == 401


def test_all_three_demo_accounts_can_login():
    for username, password in [("sakai", "sakai-demo"), ("tanaka", "tanaka-demo"), ("suzuki", "suzuki-demo")]:
        res = client.post("/api/auth/login", json={"username": username, "password": password})
        assert res.status_code == 200, username


# --- 未ログインでは管理系APIを使えない ---

def test_list_requires_login():
    assert client.get("/api/inquiries").status_code == 401


def test_update_requires_login():
    item = _create_inquiry()
    res = client.patch(f"/api/inquiries/{item['id']}", json={"status": "対応中"})
    assert res.status_code == 401


def test_delete_requires_login():
    item = _create_inquiry()
    assert client.delete(f"/api/inquiries/{item['id']}").status_code == 401


def test_reset_requires_login():
    assert client.post("/api/demo/reset").status_code == 401


def test_audit_logs_require_login():
    assert client.get("/api/audit-logs").status_code == 401


def test_invalid_token_rejected():
    res = client.get("/api/inquiries", headers={"Authorization": "Bearer invalid-token"})
    assert res.status_code == 401


# --- ログインすれば使える ---

def test_list_with_login():
    headers = _login()
    assert client.get("/api/inquiries", headers=headers).status_code == 200


def test_update_with_login():
    headers = _login()
    item = _create_inquiry()
    res = client.patch(f"/api/inquiries/{item['id']}", json={"status": "対応中"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "対応中"


# --- 操作履歴（全管理者で共有） ---

def test_delete_by_other_admin_is_visible_in_audit_logs():
    sakai = _login("sakai", "sakai-demo")
    tanaka = _login("tanaka", "tanaka-demo")
    item = _create_inquiry()
    assert client.delete(f"/api/inquiries/{item['id']}", headers=tanaka).status_code == 200

    # 削除した本人でなく、別の管理者（sakai）からも削除履歴が見える
    res = client.get("/api/audit-logs", headers=sakai)
    assert res.status_code == 200
    deletes = [log for log in res.json() if log["action"] == "削除" and log["inquiry_id"] == item["id"]]
    assert len(deletes) == 1
    assert deletes[0]["admin_username"] == "tanaka"
    assert deletes[0]["admin_name"] == "田中（CS担当）"


def test_status_change_is_recorded_with_actor():
    suzuki = _login("suzuki", "suzuki-demo")
    item = _create_inquiry()
    client.patch(f"/api/inquiries/{item['id']}", json={"status": "完了"}, headers=suzuki)
    logs = client.get("/api/audit-logs", headers=suzuki).json()
    updates = [log for log in logs if log["action"] == "更新" and log["inquiry_id"] == item["id"]]
    assert len(updates) == 1
    assert updates[0]["admin_username"] == "suzuki"
    assert "完了" in updates[0]["detail"]


# --- 顧客向け履歴照合（ログイン不要・概要のみ） ---

def test_history_lookup_with_correct_passcode():
    # フロントは btoa(encodeURIComponent("1234")) = "MTIzNA==" を本文に埋め込む
    _create_inquiry(content="前回の件です\n[[PASS_HASH]]MTIzNA==")
    res = client.post("/api/inquiries/history", json={"email": "test@example.jp", "passcode": "1234"})
    assert res.status_code == 200
    body = res.json()
    assert body["found"] is True
    assert body["count"] >= 1


def test_history_lookup_with_wrong_passcode():
    res = client.post("/api/inquiries/history", json={"email": "test@example.jp", "passcode": "9999"})
    assert res.status_code == 200
    assert res.json()["found"] is False


def test_history_lookup_does_not_leak_content():
    res = client.post("/api/inquiries/history", json={"email": "test@example.jp", "passcode": "1234"})
    body = res.json()
    assert "content" not in str(body)
    assert "ai_reply_draft" not in str(body)


# --- パスコードのハッシュ化保存 ---

def test_passcode_is_stored_hashed_not_base64():
    headers = _login()
    item = _create_inquiry(content="パスコード付きの問い合わせ\n[[PASS_HASH]]MTIzNA==")
    items = client.get("/api/inquiries", headers=headers).json()
    stored = [i for i in items if i["id"] == item["id"]][0]
    # Base64タグ（デコードすれば "1234" に戻る）がそのまま残っていないこと
    assert "MTIzNA==" not in stored["content"]
    assert "pbkdf2_sha256$" in stored["content"]


def test_history_lookup_still_works_after_hashing():
    _create_inquiry(content="ハッシュ化後の照合テスト\n[[PASS_HASH]]MTIzNA==")
    res = client.post("/api/inquiries/history", json={"email": "test@example.jp", "passcode": "1234"})
    assert res.json()["found"] is True
    res_ng = client.post("/api/inquiries/history", json={"email": "test@example.jp", "passcode": "0000"})
    assert res_ng.json()["found"] is False


# --- トークン署名鍵（公開固定値の廃止） ---

def test_token_forged_with_old_public_secret_rejected():
    # 旧仕様の公開されていた固定文字列で署名した偽造トークンは受け付けない
    import base64
    import hashlib
    import hmac
    import json
    import time

    payload = {"sub": "sakai", "name": "酒井（CS担当）", "exp": int(time.time()) + 3600}
    body = base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode().rstrip("=")
    sig = hmac.new("smartsupport-demo-secret".encode(), body.encode(), hashlib.sha256).digest()
    forged = body + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")
    res = client.get("/api/inquiries", headers={"Authorization": "Bearer " + forged})
    assert res.status_code == 401
