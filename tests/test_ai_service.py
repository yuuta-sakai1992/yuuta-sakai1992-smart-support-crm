# SmartSupport AI - ai_service デモ分類ロジックのテスト
# 対象: app/services/ai_service.py の _analyze_with_mock
# 実行: リポジトリルートで `python -m pytest tests/ -v`

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.ai_service import _analyze_with_mock


# --- 代表ケース ---

def test_bug_report_high_priority():
    r = _analyze_with_mock("山田", "ログインできない状態です")
    assert r["category"] == "不具合報告"
    assert r["priority"] == "高"


def test_billing_medium_priority():
    r = _analyze_with_mock("山田", "今月の請求について確認したい")
    assert r["category"] == "料金・契約"
    assert r["priority"] == "中"


def test_feature_request_low_priority():
    r = _analyze_with_mock("山田", "CSV出力機能がほしいです")
    assert r["category"] == "機能要望"
    assert r["priority"] == "低"


def test_other_low_priority():
    r = _analyze_with_mock("山田", "はじめまして、よろしくお願いします")
    assert r["category"] == "その他"
    assert r["priority"] == "低"


# --- 優先順位（複数カテゴリのキーワードが競合した場合は先勝ち） ---

def test_bug_beats_billing():
    r = _analyze_with_mock("山田", "エラーが出て、料金も確認したい")
    assert r["category"] == "不具合報告"
    assert r["priority"] == "高"


def test_billing_beats_feature():
    r = _analyze_with_mock("山田", "契約プランに機能を追加したい")
    assert r["category"] == "料金・契約"


# --- 表記ゆれ・境界 ---

def test_uppercase_keywords():
    # content.lower() で判定するため、大文字の CSV / API も拾う
    r = _analyze_with_mock("山田", "APIとCSVに対応してほしい")
    assert r["category"] == "機能要望"


def test_empty_content():
    r = _analyze_with_mock("山田", "")
    assert r["category"] == "その他"
    assert r["priority"] == "低"


# --- 否定表現ガード（キーワード直後の否定は一致とみなさない） ---

def test_negated_feature_mention_is_other():
    # 「機能は正常です」は正常報告なので、機能要望にしない
    r = _analyze_with_mock("山田", "機能は正常です")
    assert r["category"] == "その他"
    assert r["priority"] == "低"


def test_negated_cancellation_is_other():
    r = _analyze_with_mock("山田", "解約はしません。継続します")
    assert r["category"] == "その他"


def test_negated_error_report_is_other():
    r = _analyze_with_mock("山田", "エラーは出ていません。問題ないです")
    assert r["category"] == "その他"
    assert r["priority"] == "低"


def test_error_cannot_proceed_is_still_bug():
    # 「エラーが出て進めません」は本物の不具合報告（否定ガードに引っかからないこと）
    r = _analyze_with_mock("山田", "エラーが出て進めません")
    assert r["category"] == "不具合報告"
    assert r["priority"] == "高"


def test_mixed_negation_and_real_bug():
    # 否定された出現があっても、別の本物のキーワードがあればそちらで判定する
    r = _analyze_with_mock("山田", "エラーは出ていませんが、画面が落ちます")
    assert r["category"] == "不具合報告"
    assert r["priority"] == "高"


# --- 回答文案 ---

def test_reply_starts_with_customer_name():
    r = _analyze_with_mock("佐藤", "はじめまして")
    assert r["ai_reply_draft"].startswith("佐藤 様")


def test_reply_switches_by_category():
    bug = _analyze_with_mock("佐藤", "画面が落ちる")
    other = _analyze_with_mock("佐藤", "はじめまして")
    assert bug["ai_reply_draft"] != other["ai_reply_draft"]
    assert "お詫び" in bug["ai_reply_draft"]
