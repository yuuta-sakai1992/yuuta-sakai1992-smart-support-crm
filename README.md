# 🤖 SmartSupport AI（カスタマーサポート自動分類＆一次対応支援ミニCRM）

Web系SaaS企業のカスタマーサポート（CS）現場における **「問い合わせの一次振り分けの属人化」「緊急障害の見逃し」「初動返信のリードタイム長期化」** を解決するために開発した、AI自動分類・回答案生成・リアルタイム通知機能付きのミニCRMアプリケーションです。

> 🔗 **関連ポートフォリオ（1作目）**：[android-emulator-load-test-monitor](https://github.com/yuuta-sakai1992/android-emulator-load-test-monitor)（テスト自動化・異常検知・Webhook通知ツール）で培った「運用の自動化・アラート連携」の知見を、Webアプリケーション領域へと発展させました。

---

## 📸 アプリケーション画面（スクリーンショット）

### 1. CS担当者ダッシュボード＆KPIサマリー
<img width="1422" height="438" alt="スクリーンショット 2026-11-27 142721" src="https://github.com/user-attachments/assets/e8de3351-cfb2-4f3e-b8e8-28d73aa5d393" />


### 2. Discord / Slack リアルタイム障害通知（緊急度「高」検知時）
<img width="852" height="231" alt="スクリーンショット 2026-11-27 144353" src="https://github.com/user-attachments/assets/3b6ae03c-6887-4f8b-87fe-9e2036a1f3d4" />


### 3. 新規お問い合わせ登録＆Webhook連携設定
<img width="1357" height="756" alt="スクリーンショット 2026-11-27 142731" src="https://github.com/user-attachments/assets/46003ddc-716a-43a4-8b80-3effe4165629" />


### 4. 顧客用お問い合わせ窓口＆2要素照合による過去履歴チェック
<img width="1408" height="822" alt="スクリーンショット 2026-11-27 142846" src="https://github.com/user-attachments/assets/3bb04b11-52bd-457c-add0-c4258a4b15f6" />


---

## 🎯 開発背景と解決した現場課題
<img width="1422" height="438" alt="スクリーンショット 2026-11-27 142721" src="https://github.com/user-attachments/assets/5b2def1e-f0ef-4cde-b7a1-8a9303dc1c09" />
<img width="1422" height="438" alt="スクリーンショット 2026-11-27 142721" src="https://github.com/user-attachments/assets/5543eaa1-8322-482d-b082-3285e80eb4fa" />


自社開発SaaSのプロダクト成長に伴い問い合わせ件数が増加すると、CS現場では以下の課題が発生します。

1. **緊急障害の発見遅れ**：決済エラーやUI崩れなどの緊急連絡が、一般的な質問に埋もれて初動が遅れる。
2. **一次回答案の作成コスト**：毎回ゼロから丁寧なビジネスメール文面を作成・確認するのに時間がかかる。
3. **文脈・履歴の分断**：「一度完了にした不具合の再発」や「いつ・誰が対応したか」が追えず、二重対応や案内ミスが起きる。
4. **情報漏えい・誤操作リスク**：顧客向け受付画面と管理者画面の混同や、誤削除によるデータ消失。

これらを解決するため、**「AIによるトリアージ（緊急度・カテゴリ判定）」「緊急案件の即時Slack/Discord通知」「実務のセキュリティ・監査ログ設計」** を1つの軽量なWebアプリに統合しました。

---

## ✨ 主な機能・工夫したポイント

### 1. AI自動分類・緊急度判定・一次回答案生成（デモ専用・キーワード判定）
* 問い合わせ内容から **カテゴリ（不具合報告 / 料金・契約 / 機能要望 / その他）** と **緊急度（高 / 中 / 低）** を自動判定し、一次回答案（ドラフト）を自動生成します。
* **APIキー不要のデモAI判定** を搭載しているため、採用担当者様が環境変数やAPIキーを用意しなくても全機能を即座に体験できます。分類は外部AI APIを使わず、問い合わせ本文のキーワードで判定するデモ専用実装です（判定ルールはテストで検証済み）。キーワード直後が否定表現の場合（「エラーは出ていません」「解約はしません」「機能は正常です」など）は一致とみなさないガードも入っています。

### 2. Discord / Slack リアルタイムWebhook連携
* 画面上からご自身の Discord / Slack Webhook URL を入力して **「📡 テスト送信」** で即座に疎通確認が可能。
* 緊急度「高」のお問い合わせが登録された瞬間に、指定チャンネルへリアルタイムで障害アラートを通知します。

### 3. 安全な自動返信シミュレーション機能
* 誤送信リスクを排除するため、実メールは送信せず、画面上のプレビューモーダルで宛先・本文を確認したうえで **「送信シミュレーション実行」** を行うと、ステータスが自動で「対応中」へ更新されます。

### 4. 実務のCS現場を想定したUX・セキュリティ設計
* **スクリーンショット自動リサイズ添付**：顧客がエラー画面を添付する際、ブラウザ側（Canvas）で横幅800pxへ自動圧縮して軽量保存・拡大プレビューが可能。
* **2要素照合による「前回の継続・再発」確認**：同じ会社の別担当者への履歴露出（情報漏えい）を防ぐため、**メールアドレス＋本人設定のパスコード（完全一致）** が揃った場合のみ過去の問い合わせ履歴を照合し（パスコードはサーバー側でハッシュ化して保存するため、DBから元のパスコードは復元できません）、「前回の継続・再発か、別件か」を確認できます。
* **ロール分離ビュー切替**：ヘッダーのタブで **「🛠️ CS担当者ダッシュボード」** と **「👤 顧客用お問い合わせ窓口（他社チケット・管理機能を非表示）」** をワンクリックで切り替え可能。
* **管理者ログイン認証**：CS担当者ダッシュボードは管理者ID＋パスワードのログイン必須とし、未ログインでは一覧表示・ステータス変更・削除などの管理系APIをすべて拒否（401）します。パスワードは PBKDF2-HMAC-SHA256 でハッシュ化して保存し、ログイン中は画面に対応担当者名が表示されます。
* **操作履歴の全管理者共有**：ステータス変更・削除などの操作は、実行した管理者名とともにサーバー側の操作履歴へ記録され、他の管理者が削除した履歴も含めて全員が確認できます。
* **対応履歴ログ（監査ログ）＆誤削除復元（Undo）**：「いつ・誰が・どのステータスへ変更したか」をタイムスタンプ付きで自動記録。さらに誤って削除した場合も画面右下のトーストからワンクリックでDBへ復元できます。

---

## 🛠️ 使用技術スタック

* **Backend**：Python 3 / FastAPI / SQLAlchemy / Pydantic / httpx
* **Database**：SQLite（サーバー構築不要で即座に永続化・デモ初期化が可能）
* **Frontend**：HTML5 / CSS3 (Tailwind CSS CDN) / Vanilla JavaScript (ES6+)
* **AI / Integration**：デモAI判定（キーワード分類・外部API不使用） / Discord & Slack Incoming Webhooks

---

## 🚀 ローカル環境での起動方法（Windows一発起動対応）

採用担当者様が手間なく動作確認できるよう、仮想環境構築からサーバー起動・ブラウザ表示までを自動化するランチャーを用意しています。

```bash
git clone https://github.com/yuuta-sakai1992/yuuta-sakai1992-smart-support-crm.git
cd yuuta-sakai1992-smart-support-crm

```

### Windows の場合（推奨）
1. フォルダ内の **`start_demo.bat`** をダブルクリックします。
2. 初回のみ自動で `venv` 作成とパッケージインストールが行われ、ブラウザで `http://127.0.0.1:8000` が自動的に開きます。
3. 画面上部の **「🧪 サンプル問い合わせを自動入力」** や **「🔄 初期データにリセット」** を使って自由に操作をお試しください。

### デモ用管理者アカウント

CS担当者ダッシュボードへのログイン用です（顧客用お問い合わせ窓口はログイン不要）。

| 管理者ID | パスワード | 表示名 |
|---|---|---|
| sakai | sakai-demo | 酒井（CS担当） |
| tanaka | tanaka-demo | 田中（CS担当） |
| suzuki | suzuki-demo | 鈴木（CS担当） |

※ログイン用トークンの署名鍵は、環境変数 `ADMIN_TOKEN_SECRET` で指定できます。未指定の場合は起動ごとにランダム生成されるため、サーバーを再起動すると再ログインが必要です（公開リポジトリに固定の鍵を置かないための仕様です）。

### テストの実行方法

```bash
pip install pytest httpx
python -m pytest tests/ -v
```

分類ロジックの単体テストと、管理者認証・操作履歴のAPIテストが含まれます。

E2Eテスト（Playwrightで実際のブラウザを操作し、ログイン→ステータス変更→操作履歴の確認や、顧客のログイン不要送信までを画面ごと検証）も含まれます。

```bash
pip install playwright
playwright install chromium
python -m pytest tests/test_e2e.py -v
```

### Mac / Linux / 手動起動の場合
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

---

## 📁 ディレクトリ構成

```text
smart-support-crm/
├── start_demo.bat          # Windows用 ワンクリック環境構築＆起動ランチャー
├── requirements.txt        # 依存パッケージ一覧
├── .env.example            # Webhook 設定サンプル
├── README.md               # 本ドキュメント
├── tests/                  # pytest（分類ロジック／管理者認証・操作履歴）
└── app/
    ├── main.py             # FastAPI エンドポイント定義
    ├── database.py         # SQLite 接続設定
    ├── models.py           # SQLAlchemy データモデル
    ├── schemas.py          # Pydantic リクエスト/レスポンス定義
    ├── services/
    │   ├── ai_service.py       # AI自動分類＆回答案生成（デモ専用・キーワード判定）
    │   ├── auth_service.py     # 管理者認証（パスワードハッシュ化・トークン発行・デモ管理者の初期登録）
    │   └── webhook_service.py  # Discord / Slack Webhook通知処理
    └── static/
        ├── index.html      # UIテンプレート（ロール切替・モーダル・フォーム）
        ├── style.css       # カスタムスタイル
        └── app.js          # フロントエンド制御（履歴照合・画像圧縮・監査ログ・Undo）
```
