# SmartSupport AI - Playwright E2Eテスト（実際のブラウザで画面操作を検証）
# 対象: ログイン必須の管理画面／ステータス変更と操作履歴／顧客のログイン不要送信
# 実行: リポジトリルートで `python -m pytest tests/test_e2e.py -v`
# 事前準備: `pip install playwright` と `playwright install chromium` が必要

import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import pytest
from playwright.sync_api import expect, sync_playwright

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_PORT = 8077
_BASE = f"http://127.0.0.1:{_PORT}"


@pytest.fixture(scope="module")
def server():
    tmp = tempfile.mkdtemp(prefix="smartsupport-e2e-")
    os.symlink(os.path.join(_REPO_ROOT, "app"), os.path.join(tmp, "app"))
    env = dict(os.environ, PYTHONPATH=tmp)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(_PORT)],
        cwd=tmp,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(_BASE + "/api/config", timeout=2) as res:
                    if res.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("サーバーが起動しませんでした")
        yield _BASE
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture()
def page(server):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context()
        pg = context.new_page()
        pg.on("dialog", lambda d: d.accept())
        yield pg
        browser.close()


def _login(page, username="sakai", password="sakai-demo"):
    page.goto(_BASE + "/")
    page.fill("#admin-login-id", username)
    page.fill("#admin-login-password", password)
    page.click("#admin-login-panel button")
    expect(page.locator("#inquiry-list")).to_be_visible()


def _reset_samples(page):
    page.click("text=初期データにリセット")
    expect(page.locator("#inquiry-list")).to_contain_text("株式会社ネクストコマース 山本")


def test_admin_area_requires_login(page):
    page.goto(_BASE + "/")
    # 未ログインではログインパネルが出て、問い合わせ一覧は見えない
    expect(page.locator("#admin-login-panel")).to_be_visible()
    expect(page.locator("#admin-login-panel")).to_contain_text("管理者ログイン")
    expect(page.locator("#inquiry-list")).to_be_hidden()


def test_login_and_reset_shows_samples(page):
    _login(page)
    _reset_samples(page)
    expect(page.locator("#inquiry-list")).to_contain_text("天神メディアワークス 高橋")
    expect(page.locator("#kpi-total")).to_contain_text("3 件")


def test_status_change_is_recorded_in_shared_audit(page):
    _login(page, "sakai", "sakai-demo")
    _reset_samples(page)
    # 「未対応」のサンプル（ネクストコマース社）のカードを選んで完了に変更する
    card = page.locator("#inquiry-list > div", has_text="株式会社ネクストコマース 山本").first
    card.locator("select").select_option("完了")
    # 操作履歴に、実行した管理者名つきで記録される
    expect(page.locator("#audit-list")).to_contain_text("酒井（CS担当）")
    expect(page.locator("#audit-list")).to_contain_text("完了")


def test_customer_can_submit_without_login(page):
    page.goto(_BASE + "/")
    page.click("#tab-customer")
    page.fill("#customer_name", "E2Eテスト商店 佐藤")
    page.fill("#email", "e2e@example.jp")
    page.fill("#content", "ログイン画面でエラーが出て進めません")
    page.click("#submit-btn")
    # 送信が完了するとフォームがリセットされる
    expect(page.locator("#content")).to_have_value("")
    # 管理者でログインすると、送った問い合わせが「不具合報告／高」で届いている
    page.click("#tab-admin")
    page.fill("#admin-login-id", "tanaka")
    page.fill("#admin-login-password", "tanaka-demo")
    page.click("#admin-login-panel button")
    expect(page.locator("#inquiry-list")).to_contain_text("E2Eテスト商店 佐藤")
    expect(page.locator("#inquiry-list")).to_contain_text("不具合報告")
