"""問い合わせの自動分類・一次回答案生成（デモ専用実装）。

外部AI APIには接続せず、問い合わせ本文に含まれるキーワードで
カテゴリと優先度を判定し、カテゴリ別の定型文で回答案を生成する。
判定ルールは tests/test_ai_service.py で検証している。

判定の優先順位（上から順に最初に一致したものを採用）:
1. 不具合報告（優先度：高）
2. 料金・契約（優先度：中）
3. 機能要望（優先度：低）
4. その他（優先度：低）

ただし、キーワードの直後が否定表現（「エラーは出ていません」「解約はしません」
「機能は正常です」など）の場合は、その出現は一致とみなさない。
"""


async def analyze_inquiry(customer_name: str, content: str) -> dict:
    return _analyze_with_mock(customer_name, content)


# キーワード直後にこれらが続く場合は「起きていない／していない」という否定とみなし、一致から除外する
_NEGATION_PHRASES = (
    "は出ていません",
    "は出てない",
    "ではありません",
    "はありません",
    "はしません",
    "は発生していません",
    "正常です",
    "正常でした",
)


def _find_active(text: str, keywords: list) -> bool:
    """否定されていないキーワードの出現が1つでもあれば True。"""
    for kw in keywords:
        start = 0
        while True:
            idx = text.find(kw, start)
            if idx < 0:
                break
            following = text[idx + len(kw): idx + len(kw) + 10]
            if not any(neg in following for neg in _NEGATION_PHRASES):
                return True
            start = idx + len(kw)
    return False


def _analyze_with_mock(customer_name: str, content: str) -> dict:
    text = content.lower()
    if _find_active(text, ["エラー", "動かない", "表示されない", "不具合", "バグ", "落ちる", "落ちます", "落ちました", "ログインできない", "緊急"]):
        category = "不具合報告"
        priority = "高"
        reply = (
            f"{customer_name} 様\n\n"
            "いつも弊社サービスをご利用いただき誠にありがとうございます。カスタマーサポート担当でございます。\n"
            "この度はシステムの不具合により多大なるご迷惑をおかけしており、深くお詫び申し上げます。\n\n"
            "いただいた事象につきまして、現在開発チームと連携し緊急で調査・復旧対応を進めております。\n"
            "進捗があり次第、改めて早急にご報告いたしますので、今しばらくお待ちいただけますでしょうか。\n\n"
            "何卒よろしくお願い申し上げます。"
        )
    elif _find_active(text, ["請求", "料金", "プラン", "解約", "支払い", "見積", "契約", "インボイス"]):
        category = "料金・契約"
        priority = "中"
        reply = (
            f"{customer_name} 様\n\n"
            "いつも弊社サービスをご利用いただき誠にありがとうございます。カスタマーサポート担当でございます。\n"
            "ご契約・料金に関するお問い合わせをいただき、ありがとうございます。\n\n"
            "ご登録状況および請求内容を確認のうえ、担当窓口より詳細をご案内いたします。\n"
            "通常1営業日以内に回答をお送りいたしますので、恐れ入りますが少々お待ちください。\n\n"
            "引き続きよろしくお願いいたします。"
        )
    elif _find_active(text, ["機能", "要望", "追加", "ほしい", "改善", "連携", "csv", "api"]):
        category = "機能要望"
        priority = "低"
        reply = (
            f"{customer_name} 様\n\n"
            "いつも弊社サービスをご利用いただき誠にありがとうございます。カスタマーサポート担当でございます。\n"
            "貴重なご意見・機能改善のご要望をお寄せいただき、心より感謝申し上げます。\n\n"
            "いただいたご要望はプロダクト開発チームへ共有し、今後の機能アップデートの参考とさせていただきます。\n"
            "また何かお気づきの点がございましたら、いつでもお気軽にお知らせください。\n\n"
            "今後ともよろしくお願いいたします。"
        )
    else:
        category = "その他"
        priority = "低"
        reply = (
            f"{customer_name} 様\n\n"
            "いつも弊社サービスをご利用いただき誠にありがとうございます。カスタマーサポート担当でございます。\n"
            "お問い合わせいただき、誠にありがとうございます。\n\n"
            "内容を確認のうえ、担当者より順次ご案内を差し上げます。\n"
            "回答まで今しばらくお待ちいただけますと幸いです。\n\n"
            "よろしくお願いいたします。"
        )
    return {
        "category": category,
        "priority": priority,
        "ai_reply_draft": reply
    }
