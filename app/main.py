import base64
import urllib.parse
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import models, schemas
from .database import SessionLocal, engine, get_db
from .services import ai_service, auth_service, webhook_service

models.Base.metadata.create_all(bind=engine)

# デモ用管理者アカウント（sakai / tanaka / suzuki）を初回起動時に用意する
with SessionLocal() as _seed_db:
    auth_service.seed_demo_admins(_seed_db)

app = FastAPI(title="SmartSupport AI")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


class WebhookTestRequest(BaseModel):
    webhook_url: str


def require_admin(authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """管理系APIの認証チェック。Bearerトークンが無い・無効なら401。"""
    token = authorization.removeprefix("Bearer ").strip()
    payload = auth_service.verify_token(token) if token else None
    if not payload:
        raise HTTPException(status_code=401, detail="管理者ログインが必要です")
    admin = db.query(models.AdminUser).filter(models.AdminUser.username == payload["sub"]).first()
    if not admin:
        raise HTTPException(status_code=401, detail="管理者ログインが必要です")
    return admin


def record_audit(db: Session, admin: models.AdminUser, action: str, inquiry_id: Optional[int], detail: str = ""):
    db.add(
        models.AuditLog(
            admin_username=admin.username,
            admin_name=admin.display_name,
            action=action,
            inquiry_id=inquiry_id,
            detail=detail,
        )
    )
    db.commit()


@app.get("/")
def read_root():
    return FileResponse("app/static/index.html")


@app.get("/api/config")
def get_config():
    return {"real_ai": False, "ai_mode": "デモAI判定モード（キーワード判定・APIキー不要）"}


@app.post("/api/auth/login")
def login(req: schemas.LoginRequest, db: Session = Depends(get_db)):
    admin = db.query(models.AdminUser).filter(models.AdminUser.username == req.username).first()
    if not admin or not auth_service.verify_password(req.password, admin.password_hash):
        raise HTTPException(status_code=401, detail="IDまたはパスワードが違います")
    return {
        "access_token": auth_service.create_token(admin.username, admin.display_name),
        "username": admin.username,
        "display_name": admin.display_name,
    }


@app.get("/api/auth/me")
def me(admin: models.AdminUser = Depends(require_admin)):
    return {"username": admin.username, "display_name": admin.display_name}


@app.post("/api/webhook/test")
async def test_webhook(req: WebhookTestRequest, admin: models.AdminUser = Depends(require_admin)):
    ok, msg = await webhook_service.send_test_webhook(custom_webhook_url=req.webhook_url)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"status": "ok", "message": msg}


@app.get("/api/inquiries", response_model=List[schemas.InquiryResponse])
def get_inquiries(status: Optional[str] = None, priority: Optional[str] = None, q: Optional[str] = None, db: Session = Depends(get_db), admin: models.AdminUser = Depends(require_admin)):
    query = db.query(models.Inquiry)
    if status:
        query = query.filter(models.Inquiry.status == status)
    if priority:
        query = query.filter(models.Inquiry.priority == priority)
    if q:
        query = query.filter(models.Inquiry.customer_name.contains(q) | models.Inquiry.content.contains(q))
    return query.order_by(models.Inquiry.id.desc()).all()


def _hash_passcode_in_content(content: str) -> str:
    """本文中の [[PASS_HASH]] タグ（Base64化されたパスコード）を、サーバー側でハッシュ化してから保存する。
    Base64はデコードすれば元に戻せるため、そのまま保存しない。"""
    marker = "\n[[PASS_HASH]]"
    if marker not in content:
        return content
    head, rest = content.split(marker, 1)
    tag, sep, tail = rest.partition("\n")
    if not tag.strip():
        return content
    return head + marker + auth_service.hash_password(tag.strip()) + sep + tail


@app.post("/api/inquiries", response_model=schemas.InquiryResponse)
async def create_inquiry(inquiry: schemas.InquiryCreate, webhook_url: Optional[str] = None, db: Session = Depends(get_db)):
    inquiry.content = _hash_passcode_in_content(inquiry.content)
    plain_text = inquiry.content.split("\n[[IMG_DATA]]")[0]
    ai_res = await ai_service.analyze_inquiry(inquiry.customer_name, plain_text)
    item = models.Inquiry(**inquiry.model_dump(), category=ai_res["category"], priority=ai_res["priority"], ai_reply_draft=ai_res["ai_reply_draft"], status="未対応")
    db.add(item)
    db.commit()
    db.refresh(item)
    if item.priority == "高" and webhook_url:
        await webhook_service.send_high_priority_alert(item.id, item.customer_name, item.category, plain_text, custom_webhook_url=webhook_url)
    return item


def _passcode_tag(passcode: str) -> str:
    # フロント側の btoa(encodeURIComponent(passcode)) と同じ形式で照合タグを作る
    return base64.b64encode(urllib.parse.quote(passcode, safe="-_.!~*'()").encode("ascii")).decode("ascii")


@app.post("/api/inquiries/history")
def lookup_history(req: schemas.HistoryLookupRequest, db: Session = Depends(get_db)):
    """顧客向け：メール＋パスコードが一致する過去問い合わせの概要だけを返す（他人の情報は返さない）。"""
    tag = _passcode_tag(req.passcode)
    items = db.query(models.Inquiry).order_by(models.Inquiry.id.desc()).all()
    matched = []
    for item in items:
        if item.email.lower() != req.email.strip().lower():
            continue
        stored = ((item.content or "").split("\n[[PASS_HASH]]")[1] if "\n[[PASS_HASH]]" in (item.content or "") else "").split("\n")[0].strip()
        if not stored:
            continue
        if stored.startswith("pbkdf2_sha256$"):
            if auth_service.verify_password(tag, stored):
                matched.append(item)
        elif stored == tag:
            # ハッシュ化対応前に登録された旧データとの互換
            matched.append(item)
    if not matched:
        return {"found": False, "count": 0, "latest": None}
    latest = matched[0]
    return {
        "found": True,
        "count": len(matched),
        "latest": {"id": latest.id, "category": latest.category, "status": latest.status, "created_at": latest.created_at},
    }


@app.patch("/api/inquiries/{inquiry_id}", response_model=schemas.InquiryResponse)
def update_inquiry(inquiry_id: int, req: schemas.InquiryUpdate, db: Session = Depends(get_db), admin: models.AdminUser = Depends(require_admin)):
    item = db.query(models.Inquiry).filter(models.Inquiry.id == inquiry_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="対象が見つかりません")
    changes = req.model_dump(exclude_unset=True)
    details = []
    if "status" in changes and changes["status"] != item.status:
        details.append(f"ステータスを「{item.status}」→「{changes['status']}」に変更")
    if "ai_reply_draft" in changes and changes["ai_reply_draft"] != item.ai_reply_draft:
        details.append("一次回答案を更新")
    if "category" in changes and changes["category"] != item.category:
        details.append(f"カテゴリを「{item.category}」→「{changes['category']}」に変更")
    if "priority" in changes and changes["priority"] != item.priority:
        details.append(f"緊急度を「{item.priority}」→「{changes['priority']}」に変更")
    for k, v in changes.items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    if details:
        record_audit(db, admin, "更新", item.id, "／".join(details))
    return item


@app.delete("/api/inquiries/{inquiry_id}")
def delete_inquiry(inquiry_id: int, db: Session = Depends(get_db), admin: models.AdminUser = Depends(require_admin)):
    item = db.query(models.Inquiry).filter(models.Inquiry.id == inquiry_id).first()
    if item:
        detail = f"「{item.customer_name}」の問い合わせ（{item.category}）を削除"
        db.delete(item)
        db.commit()
        record_audit(db, admin, "削除", inquiry_id, detail)
    return {"status": "deleted"}


@app.get("/api/audit-logs")
def get_audit_logs(limit: int = 50, db: Session = Depends(get_db), admin: models.AdminUser = Depends(require_admin)):
    logs = db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": log.id,
            "admin_username": log.admin_username,
            "admin_name": log.admin_name,
            "action": log.action,
            "inquiry_id": log.inquiry_id,
            "detail": log.detail,
            "created_at": log.created_at,
        }
        for log in logs
    ]


@app.post("/api/demo/reset")
def reset_demo(db: Session = Depends(get_db), admin: models.AdminUser = Depends(require_admin)):
    db.query(models.Inquiry).delete()
    samples = [
        models.Inquiry(customer_name="株式会社ネクストコマース 山本", email="yamamoto@next-commerce.example.jp", content="カート画面でWeb接客バナーが画面全体を覆ってしまい、購入ボタンが押せないというクレームが複数来ています。緊急で表示停止または修正をお願いします！", category="不具合報告", priority="高", status="未対応", ai_reply_draft="株式会社ネクストコマース 山本 様\n\nいつも弊社サービスをご利用いただき誠にありがとうございます。現在開発チームと連携し緊急で調査・復旧対応を進めております。"),
        models.Inquiry(customer_name="天神メディアワークス 高橋", email="takahashi@tenjin-media.example.jp", content="新規メンバー2名を管理画面に招待しましたが、招待メールが届かないようです。迷惑メールフォルダも確認済みです。再送手順をご教示ください。", category="その他", priority="中", status="対応中", ai_reply_draft="天神メディアワークス 高橋 様\n\nお問い合わせありがとうございます。招待メールの再送手順およびドメイン受信設定についてご案内いたします。"),
        models.Inquiry(customer_name="博多リテールデザイン 佐藤", email="sato@hakata-retail.example.jp", content="来月の更新タイミングで上位プランへ変更したいと考えています。日割り計算の有無とインボイス対応の請求書発行について教えてください。", category="料金・契約", priority="低", status="完了", ai_reply_draft="博多リテールデザイン 佐藤 様\n\n上位プランへのご検討ありがとうございます。プラン変更時の日割り計算および適格請求書（インボイス）の発行仕様についてご案内いたします。")
    ]
    db.add_all(samples)
    db.commit()
    record_audit(db, admin, "リセット", None, "デモデータを初期サンプルにリセット")
    return {"status": "reset"}
