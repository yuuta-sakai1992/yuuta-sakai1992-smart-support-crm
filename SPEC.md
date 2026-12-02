# SmartSupport AI 仕様書

> この仕様書は、既存のソースコードを実際に読み、コードから逆起こし（リバーススペック）で作成したものである。記述内容には出典（ファイル名と行番号）を付け、コードから確かめられない事項は推測で埋めず「UNKNOWN」と明記した。
>
> 作成日：2026-12-03
> 対象：`app/` 配下のアプリケーションコード、`app/static/` のフロントエンド、`tests/` のテストコード、`README.md`、`start_demo.bat`、`requirements.txt`、`.env.example`

---

# 第1部 振る舞い仕様（利用者から見た仕様）

## 1. アプリケーションの概要

- 名称は「SmartSupport AI」。カスタマーサポート向けに、問い合わせの自動カテゴリ分類・緊急度判定・一次回答案生成を行うデモ用CRMアプリケーションである（出典：app/main.py:21、app/static/index.html:7）。
- 「AI」は外部AI APIに接続しないデモ専用実装であり、問い合わせ本文のキーワードで分類する（出典：app/services/ai_service.py:1-5）。画面上部にはその旨を示すバッジが表示され、文言はサーバーから取得する（出典：app/main.py:59-61、app/static/app.js:159-163）。`/api/config` は `{"real_ai": false, "ai_mode": "デモAI判定モード（キーワード判定・APIキー不要）"}` を返す（出典：app/main.py:61）。
- 利用者は2種類に分かれる。管理者ログインした「CS担当者」と、ログイン不要の「顧客」である。画面上部のタブで「CS担当者ダッシュボード」と「顧客用お問い合わせ窓口」を切り替えられる（出典：app/static/index.html:33-40、app/static/app.js:478-486）。

## 2. 画面構成と表示制御

- トップページ（`GET /`）は単一ページのHTMLを返す（出典：app/main.py:54-56、app/static/index.html 全体）。
- 顧客ビューでは、KPIサマリー・Webhook設定・フィルタ/検索・問い合わせ一覧・操作履歴パネル・管理者ログイン情報バーが非表示になる（出典：app/static/app.js:488-499）。
- CS担当者ビューでも、未ログイン時はKPI・一覧等が非表示で、管理者ログインパネルのみが表示される（出典：app/static/app.js:490-491）。管理系データが表示されるのは「CS担当者ビュー かつ ログイン済み」の場合のみである（出典：app/static/app.js:490）。
- ヘッダーにはAPI仕様書（Swagger UI、`GET /docs`）へのリンクと「初期データにリセット」ボタンがある（出典：app/static/index.html:24-29）。

## 3. 問い合わせ登録フロー

- 登録フォームの入力項目は、顧客名・会社名（必須）、メールアドレス（必須）、本人確認用パスコード（任意）、お問い合わせ本文（必須）、エラー画面・スクリーンショットの添付（任意）である（出典：app/static/index.html:77-123）。
- 送信時の処理順序は次の通りである。
1. パスコードが入力されていれば、本文末尾に `\n[[PASS_HASH]]` ＋ Base64化したパスコードを付けた状態で送信される（出典：app/static/app.js:182-184）。サーバー側は保存前にその値をPBKDF2ハッシュへ置換する（出典：app/main.py:101-111、116）。
2. 画像が添付されていれば、本文末尾に `\n[[IMG_DATA]]` ＋ Base64画像データが付く（出典：app/static/app.js:185）。分類判定には画像データ部分を除いた本文が使われる（出典：app/main.py:117）。
3. サーバーが自動分類（カテゴリ・優先度・一次回答案）を実行し、ステータス「未対応」で保存する（出典：app/main.py:118-119）。
4. 優先度が「高」で、かつ画面にWebhook URLが入力されている場合のみ、そのURLへ即時アラートが送信される（出典：app/main.py:123-124、app/static/app.js:193-195）。
- 画像添付はブラウザ側で横幅最大800pxにリサイズされ、JPEG（品質0.8）のデータURLに変換されてから送信される（出典：app/static/app.js:426-445）。
- 「サンプル問い合わせを自動入力」ボタンは、用意された3件のサンプルを順番にフォームへ流し込む（出典：app/static/index.html:73-75、app/static/app.js:1-17、165-172）。

## 4. 自動分類ロジックの規則

分類は `analyze_inquiry` が担い、本文を小文字化したうえでキーワード照合を行う（出典：app/services/ai_service.py:18-19、50-51）。判定は以下の優先順位で、最初に一致したものを採用する（出典：app/services/ai_service.py:7-14、52-95）。

| 優先 | カテゴリ | 優先度 | キーワード（いずれか1つでも、否定されていない出現があれば一致） |
|---|---|---|---|
| 1 | 不具合報告 | 高 | エラー、動かない、表示されない、不具合、バグ、落ちる、落ちます、落ちました、ログインできない、緊急 |
| 2 | 料金・契約 | 中 | 請求、料金、プラン、解約、支払い、見積、契約、インボイス |
| 3 | 機能要望 | 低 | 機能、要望、追加、ほしい、改善、連携、csv、api |
| 4 | その他 | 低 | 上記のいずれにも一致しない場合 |

（出典：app/services/ai_service.py:52、63、74、85-87）

- 否定ガード：キーワード出現位置の直後10文字以内に次の否定表現のいずれかが含まれると、その出現は一致とみなさない（出典：app/services/ai_service.py:22-32、35-47）。
- 否定表現の一覧：「は出ていません」「は出てない」「ではありません」「はありません」「はしません」「は発生していません」「正常です」「正常でした」
- 例：「エラーは出ていません」「解約はしません」「機能は正常です」は分類を引き起こさない。一方、否定されていない出現が他にあればそちらで一致する（出典：tests/test_ai_service.py:68-100）。
- 一次回答案はカテゴリ別の定型文で、冒頭は「{顧客名} 様」で始まる（出典：app/services/ai_service.py:55-95、tests/test_ai_service.py:102-111）。
- 不具合報告：不具合への謝罪と、開発チームと連携して緊急で調査・復旧中である旨。
- 料金・契約：登録状況・請求内容を確認のうえ担当窓口から案内する旨と「通常1営業日以内に回答」の一文を含む。
- 機能要望：要望への感謝と、プロダクト開発チームへ共有する旨。
- その他：内容確認のうえ担当者より順次案内する旨。

## 5. KPIサマリー

- 表示項目は「総お問い合わせ件数」「未対応のチケット」「緊急度『高』（要即時対応）」の3つである（出典：app/static/index.html:43-56）。
- 件数は、現在取得している（フィルタ適用後の）一覧を対象に数える（出典：app/static/app.js:224-231、245-249）。

## 6. 問い合わせ一覧・検索・フィルタ

- 一覧はID降順（新しい順）で表示される（出典：app/main.py:98）。
- フィルタはステータス（すべて／未対応／対応中／完了）と緊急度（すべて／高／中／低）の2種類（出典：app/static/index.html:136-147、app/static/app.js:213-224）。
- キーワード検索 `q` は、サーバー側で「顧客名 または 本文」に部分一致するものを絞り込む（出典：app/main.py:96-97）。なお検索欄のプレースホルダには「顧客名・本文・カテゴリで検索」と表示されるが、サーバー側の検索対象にカテゴリは含まれていない（出典：app/static/index.html:150、app/main.py:97）。
- 各チケットには緊急度バッジ、カテゴリ、顧客名、メールアドレス、登録日時、本文、添付画像（ある場合）、AI一次回答案の確認・編集欄が表示される（出典：app/static/app.js:251-315）。本文中の内部タグ（`[[PASS_HASH]]`、`[[IMG_DATA]]`、`[[AUDIT_LOG]]`）は表示から除かれ、`[[AUDIT_LOG]]` 部分は「対応履歴ログ」として分離表示される（出典：app/static/app.js:287-295）。添付画像は `data:image/` で始まるデータURLの場合のみ画像として表示される（出典：app/static/app.js:291）。

## 7. チケットへの操作（管理者のみ）

- ステータス変更：プルダウンで「未対応／対応中／完了」を切り替えると即時保存される（出典：app/static/index.html:137-141、app/static/app.js:278-282、317-325）。
- 一次回答案の編集・保存と、クリップボードへのコピー（出典：app/static/app.js:298-311、327-344）。
- 自動返信シミュレーション：モーダルで宛先と本文（件名は「Re: お問い合わせありがとうございます（SmartSupport AI 自動応答）」固定）を確認し、実行すると実メールは送信されず、ステータスが「対応中」に更新される（出典：app/static/index.html:157-172、app/static/app.js:397-423）。
- 削除：確認ダイアログのうえで削除され、画面右下のトーストから「元に戻す」ができる（出典：app/static/app.js:348-376）。復元は再登録＋ステータス・回答案の再適用で行われるため、復元後のチケットは元のIDとは別の新規IDになる（出典：app/static/app.js:368-376）。
- 上記の変更系操作はすべて管理者ログインが必須で、未ログイン・トークン無効の場合は401で拒否される（出典：app/main.py:29-38、tests/test_auth.py:62-95）。

## 8. 顧客向け履歴照会

- 顧客がメールアドレスとパスコードを入力すると（入力のたびに照会が走る）、過去の問い合わせ履歴の「概要だけ」が表示される（出典：app/static/app.js:455-476、app/main.py:133-158）。
- 返される情報は、一致件数と直近1件のID・カテゴリ・ステータス・登録日時のみで、本文や回答案は返されない（出典：app/main.py:154-158、tests/test_auth.py:151-158）。
- 照合が一致すると「過去のお問い合わせ履歴が見つかりました」と表示され、「別件・新規」か「前回の継続・再発」かの選択肢が提示される（出典：app/static/index.html:95-108、app/static/app.js:471-475）。「前回の継続・再発」が選ばれた場合、送信される本文の先頭に改行が1つ付くだけで、それ以外の扱いはコード上区別されない（出典：app/static/app.js:180-184）。
- メールアドレスの照合は大文字小文字を区別せず、前後の空白を除いて比較する（出典：app/main.py:140）。パスコードを設定していない問い合わせは照合対象にならない（出典：app/main.py:143-144）。

## 9. Webhook通知（Discord / Slack）

- 画面でWebhook URLを入力し「テスト送信」を押すと、テストメッセージが送信される（出典：app/static/index.html:60-70、app/static/app.js:145-157）。テスト送信は管理者ログイン必須である（出典：app/main.py:81-86）。
- 優先度「高」の問い合わせ登録時のアラート文面には、ID、顧客名、AI分類、内容（120文字を超える場合は120文字で切り詰めて「...」を付ける）が含まれる（出典：app/services/webhook_service.py:19-25）。
- テストメッセージの文面は「✅ Webhook連携テスト成功！」で始まる固定文である（出典：app/services/webhook_service.py:32-35）。
- Webhook URLはブラウザの localStorage に保存され、次回表示時に復元される（出典：app/static/app.js:106-107、149、194）。

## 10. 管理者ログイン（利用者から見た振る舞い）

- ログインは管理者ID＋パスワードで行い、失敗時は「IDまたはパスワードが違います」と表示される（出典：app/static/app.js:53-63、app/main.py:64-68）。
- ログインすると画面に表示名（例：酒井（CS担当））とIDが表示され、ログアウトボタンが出る（出典：app/static/app.js:83-89）。
- トークンはブラウザの localStorage に保存され、APIが401を返した場合は自動でログアウト状態に戻り「ログインの有効期限が切れました」と通知される（出典：app/static/app.js:25-27、35-51、65-68）。
- デモ用管理者アカウントは次の3件で、ログイン画面にも明記されている（出典：app/static/app.js:94-95、app/services/auth_service.py:23-27、README.md:92-100）。

| 管理者ID | パスワード | 表示名 |
|---|---|---|
| sakai | sakai-demo | 酒井（CS担当） |
| tanaka | tanaka-demo | 田中（CS担当） |
| suzuki | suzuki-demo | 鈴木（CS担当） |

## 11. デモデータのリセット

- 「初期データにリセット」は管理者ログイン必須で、全問い合わせを削除し、初期サンプル3件を投入する（出典：app/main.py:213-224、app/static/app.js:378-389）。
- 初期サンプルの内容（出典：app/main.py:217-219）：
1. 株式会社ネクストコマース 山本／不具合報告／高／未対応（バナーが購入ボタンを覆うクレーム）
2. 天神メディアワークス 高橋／その他／中／対応中（招待メールが届かない）
3. 博多リテールデザイン 佐藤／料金・契約／低／完了（上位プラン変更とインボイス）
- リセット操作自体も操作履歴（監査ログ）に「リセット」として記録される（出典：app/main.py:223）。

## 12. APIエンドポイント一覧

| メソッド・パス | 認証 | 入力 | 出力・振る舞い | 出典 |
|---|---|---|---|---|
| GET / | 不要 | ― | index.html を返す | app/main.py:54-56 |
| GET /api/config | 不要 | ― | `real_ai: false` とAIモード表示文言 | app/main.py:59-61 |
| POST /api/auth/login | 不要 | `{username, password}` | 成功時 `access_token`・`username`・`display_name`、失敗時401 | app/main.py:64-73 |
| GET /api/auth/me | 必須 | Bearerトークン | `username`・`display_name` | app/main.py:76-78 |
| POST /api/webhook/test | 必須 | `{webhook_url}` | テスト送信。失敗時は400で理由を返す | app/main.py:81-86 |
| GET /api/inquiries | 必須 | クエリ `status`、`priority`、`q`（いずれも任意） | 問い合わせ配列（ID降順） | app/main.py:89-98 |
| POST /api/inquiries | 不要 | `{customer_name, email, content}`、クエリ `webhook_url`（任意） | 分類結果を付けて登録し、登録レコードを返す | app/main.py:114-125 |
| POST /api/inquiries/history | 不要 | `{email, passcode}` | `{found, count, latest}`（latestは id・category・status・created_at のみ） | app/main.py:133-158 |
| PATCH /api/inquiries/{id} | 必須 | `{status, category, priority, ai_reply_draft, content}` の任意の組合せ | 更新後のレコード。存在しないIDは404 | app/main.py:161-182、app/schemas.py:10-15 |
| DELETE /api/inquiries/{id} | 必須 | ― | 常に `{"status": "deleted"}` を返す（対象が存在しない場合も同様） | app/main.py:185-193 |
| GET /api/audit-logs | 必須 | クエリ `limit`（デフォルト50） | 操作履歴の配列（ID降順） | app/main.py:196-210 |
| POST /api/demo/reset | 必須 | ― | 全件削除＋初期サンプル3件投入、`{"status": "reset"}` | app/main.py:213-224 |

- 問い合わせレコードのレスポンス項目は `id`、`customer_name`、`email`、`content`、`category`、`priority`、`ai_reply_draft`、`status`、`created_at` である（出典：app/schemas.py:17-29）。

---

# 第2部 実装仕様（コードの作り）

## 1. ファイル構成

| ファイル | 役割 | 出典 |
|---|---|---|
| app/main.py | FastAPIアプリ本体、エンドポイント定義、認証依存、監査記録、パスコードのハッシュ化、履歴照会、デモリセット | app/main.py 全体 |
| app/database.py | SQLite接続とセッション生成 | app/database.py:1-18 |
| app/models.py | SQLAlchemyモデル（Inquiry、AdminUser、AuditLog） | app/models.py:5-37 |
| app/schemas.py | Pydanticのリクエスト/レスポンス定義 | app/schemas.py:5-38 |
| app/services/ai_service.py | キーワード分類と一次回答案生成（デモ専用） | app/services/ai_service.py:1-100 |
| app/services/auth_service.py | パスワードハッシュ化、トークン発行・検証、デモ管理者のシード | app/services/auth_service.py:1-94 |
| app/services/webhook_service.py | Discord / Slack Webhook送信 | app/services/webhook_service.py:1-49 |
| app/static/index.html | 画面テンプレート | app/static/index.html 全体 |
| app/static/app.js | フロントエンド制御（認証、登録、一覧、履歴照会、画像圧縮、Undo等） | app/static/app.js 全体 |
| app/static/style.css | カスタムスタイル（Tailwind CSSと併用） | app/static/index.html:5 |
| tests/test_ai_service.py | 分類ロジックの単体テスト15件 | tests/test_ai_service.py |
| tests/test_auth.py | 認証・監査・履歴照会のAPIテスト19件 | tests/test_auth.py |
| tests/test_e2e.py | PlaywrightによるE2Eテスト4件 | tests/test_e2e.py |
| start_demo.bat | Windows用ワンクリック起動ランチャー | start_demo.bat:1-17 |

## 2. 技術スタックと依存

- バックエンドは Python / FastAPI / SQLAlchemy / Pydantic、HTTPクライアントは httpx、環境変数読み込みは python-dotenv、サーバーは uvicorn（出典：requirements.txt:1-6）。
- フロントエンドは Vanilla JavaScript と Tailwind CSS（CDNスクリプト経由、`https://tailwindcss.com` を読み込む）（出典：app/static/index.html:8、README.md:68-74）。
- 起動は uvicorn で `app.main:app` を対象とし、Windowsでは start_demo.bat が venv 作成・依存インストール・サーバー起動（別ウィンドウ）・ブラウザ表示（http://127.0.0.1:8000）までを自動化する（出典：start_demo.bat:6-17）。コード内にポート番号の設定はなく、ポートは uvicorn の起動方法に依存する（出典：app/main.py 全体、start_demo.bat:15）。

## 3. データモデル

データベースは SQLite で、接続URLは `sqlite:///./support_crm.db`（実行ディレクトリ直下のファイル）、スレッドチェックは無効化されている（出典：app/database.py:4-8）。テーブルはアプリ起動時に `create_all` で作成される（出典：app/main.py:15）。

### inquiries テーブル（出典：app/models.py:5-16）

| カラム | 型 | 制約・デフォルト |
|---|---|---|
| id | Integer | 主キー |
| customer_name | String(100) | NOT NULL |
| email | String(150) | NOT NULL |
| content | Text | NOT NULL。本文・内部タグ（パスコードハッシュ、対応履歴、画像データ）を含む |
| category | String(50) | デフォルト「その他」 |
| priority | String(20) | デフォルト「中」 |
| ai_reply_draft | Text | デフォルト空文字 |
| status | String(20) | デフォルト「未対応」 |
| created_at | DateTime | デフォルト `datetime.now` |

### admin_users テーブル（出典：app/models.py:18-25）

| カラム | 型 | 制約・デフォルト |
|---|---|---|
| id | Integer | 主キー |
| username | String(50) | UNIQUE、NOT NULL、インデックスあり |
| display_name | String(100) | NOT NULL |
| password_hash | String(255) | NOT NULL |
| created_at | DateTime | デフォルト `datetime.now` |

### audit_logs テーブル（出典：app/models.py:28-37）

| カラム | 型 | 制約・デフォルト |
|---|---|---|
| id | Integer | 主キー |
| admin_username | String(50) | NOT NULL |
| admin_name | String(100) | NOT NULL |
| action | String(50) | NOT NULL（「更新」「削除」「リセット」が記録される。出典：app/main.py:181、192、223） |
| inquiry_id | Integer | NULL可 |
| detail | Text | デフォルト空文字 |
| created_at | DateTime | デフォルト `datetime.now` |

- バリデーションについて：リクエストスキーマはすべて素の `str` 型で、文字数制限やメールアドレス形式の検証はコード上定義されていない（出典：app/schemas.py:5-15）。フロントエンド側では `required` 属性と `type="email"` によるブラウザ標準の検証のみがある（出典：app/static/index.html:81、85）。ステータスやカテゴリの値もサーバー側では列挙型で制限されておらず、PATCHでは任意の文字列を受け付ける（出典：app/schemas.py:10-15、app/main.py:166-179）。

## 4. 認証方式

### パスワード保存（出典：app/services/auth_service.py:20、30-44）

- 方式は PBKDF2-HMAC-SHA256、反復回数100,000回、ソルトは16バイトのランダム値。
- 保存形式は `pbkdf2_sha256${反復回数}${ソルト(hex)}${ダイジェスト(hex)}`。
- 照合は再計算したダイジェストと `hmac.compare_digest` で比較する。保存値の形式が不正な場合は照合失敗（False）になる。

### トークン（出典：app/services/auth_service.py:18-19、55-77）

- 形式は `{Base64URL(ペイロードJSON)}.{Base64URL(HMAC-SHA256署名)}`（パディングなし）。
- ペイロードは `sub`（ユーザー名）、`name`（表示名）、`exp`（有効期限のUNIX時刻）。
- 有効期限（TTL）は12時間（60 × 60 × 12 秒）。
- 署名鍵は環境変数 `ADMIN_TOKEN_SECRET` で設定し、未設定の場合は起動ごとに `secrets.token_hex(32)` でランダム生成される。このため未設定環境ではサーバー再起動で既存トークンが無効になる（出典：app/services/auth_service.py:16-18、README.md:102）。署名鍵の具体的な値は本仕様書には記載しない。
- 検証は署名の一致と有効期限の両方を確認し、失敗した場合は None を返す（出典：app/services/auth_service.py:66-77）。
- 管理系APIの認証は `require_admin` が担い、Authorization ヘッダーの Bearer トークンを検証したうえで、対象ユーザーがDBに存在することまで確認する（出典：app/main.py:29-38）。

### デモ管理者のシード（出典：app/services/auth_service.py:80-94、app/main.py:17-19）

- アプリ起動時に、デモ管理者3件（第1部10節の表）が存在しない場合のみ作成される。既存アカウントは変更されない。
- フロントエンドはトークンと管理者情報を localStorage のキー `smartsupport_admin_token`、`smartsupport_admin_info` に保持する（出典：app/static/app.js:25-27、67-68）。

## 5. 顧客パスコードの保存と照合

- 登録時：フロントエンドが `btoa(encodeURIComponent(パスコード))` を `\n[[PASS_HASH]]` タグとして本文に付け（出典：app/static/app.js:183）、サーバーは保存前にそのタグ値を PBKDF2ハッシュ（管理者パスワードと同じ方式）へ置換する（出典：app/main.py:101-111）。Base64は可逆であるため、そのまま保存しない設計である（出典：app/main.py:102-103）。
- 照会時：サーバーは入力パスコードから照合タグを再現し（URLクォート後にBase64化。フロント側の `btoa(encodeURIComponent(...))` と同じ形式）（出典：app/main.py:128-130）、保存値が `pbkdf2_sha256$` で始まれば `verify_password` で照合する（出典：app/main.py:145-147）。
- 互換処理：ハッシュ化対応前に登録された旧データ（タグ値がBase64のまま）については、タグ同士の直接比較で照合するフォールバックがある（出典：app/main.py:148-150）。

## 6. 監査ログの仕組み（二重構造）

- サーバー側監査：管理者の「更新」「削除」「リセット」操作が audit_logs テーブルに、操作者名・対象ID・詳細とともに記録される（出典：app/main.py:41-51、180-181、192、223）。PATCH時の詳細には、ステータス・カテゴリ・緊急度の変更前後や「一次回答案を更新」が文章で記録され、実際に値が変わった項目だけが対象になる（出典：app/main.py:167-181）。取得APIはデフォルト50件・ID降順（出典：app/main.py:196-210）。画面の「操作履歴（全管理者共有）」パネルに表示される（出典：app/static/app.js:134-143、234-243）。
- 本文埋め込み履歴：フロントエンドはステータス変更時と返信シミュレーション実行時に、チケット本文へ `\n[[AUDIT_LOG]]` タグ付きで「日時 [操作者表示名] 内容」の行を追記し、PATCHの `content` として一緒に保存する（出典：app/static/app.js:317-325、411-423、501-509）。これはサーバー側監査とは別系統の、画面表示用の履歴である。

## 7. Webhook送信の実装（出典：app/services/webhook_service.py:8-49）

- 送信先URLの決定順序：引数で渡されたURLが優先され、なければ環境変数 `WEBHOOK_URL` を使う。どちらも無ければ送信せず失敗を返す（出典：app/services/webhook_service.py:15-17、28-30）。
- ペイロード形式はURLに「discord」を含む場合は `{"content": 本文}`、それ以外は `{"text": 本文}`（出典：app/services/webhook_service.py:42）。
- HTTP送信は httpx の非同期クライアントで、タイムアウトは10.0秒。ステータスコード200または204を成功とする。例外時は標準出力にエラーを出して失敗を返す（出典：app/services/webhook_service.py:43-49）。
- 登録時の高優先度アラートは、リクエストのクエリパラメータ `webhook_url` が渡された場合にのみ送信される（出典：app/main.py:123-124）。環境変数 `WEBHOOK_URL` のフォールバックはサービス関数の仕組みとして存在するが、登録エンドポイントからはカスタムURL未指定での呼び出しは行われない（出典：app/main.py:124、app/services/webhook_service.py:15）。

## 8. 起動・初期化の処理順序

1. モジュール読み込み時にテーブルを作成する（出典：app/main.py:15）。
2. デモ管理者をシードする（出典：app/main.py:18-19）。
3. FastAPIアプリを生成し、`app/static` を `/static` にマウントする（出典：app/main.py:21-22）。
4. DBセッションはリクエストごとに生成・破棄される（出典：app/database.py:13-18）。

## 9. テストによる検証範囲

- 分類ロジック：カテゴリ判定、優先順位の競合（不具合＞料金・契約＞機能要望）、大文字キーワード、空本文、否定ガード（否定された言及は「その他」になること、本物の不具合言及と混在した場合の扱い）、回答案の宛名とカテゴリ別切替（出典：tests/test_ai_service.py:15-111）。
- 認証・API：ログイン成功/失敗、3アカウント全員のログイン、管理系APIの未ログイン拒否、無効トークン拒否、他管理者の削除が操作履歴に見えること、ステータス変更の記録、履歴照会の正否、履歴照会で本文が漏れないこと、パスコードがハッシュ化されて保存されること、旧来の公開固定鍵で偽造したトークンが拒否されること（出典：tests/test_auth.py:41-186）。
- E2E：未ログインで管理エリアが見えないこと、ログイン＋リセットでサンプルが表示されること、ステータス変更が共有の操作履歴に記録されること、顧客がログイン不要で送信できること（出典：tests/test_e2e.py:73-105）。

## 10. コードとドキュメントの不整合（確認できたもの）【2026-12-03 修正済み】

- `app/services/auth_service.py` のモジュール冒頭の説明には署名鍵について「未設定時はデモ用の固定値」と書かれているが、実際のコードは起動ごとのランダム生成であり、READMEの説明（未指定時は起動ごとにランダム生成）とも一致するのはコードとREADMEの側である（出典：app/services/auth_service.py:1-6、18、README.md:102）。本仕様書はコードの挙動を正として記述した。【2026-12-03：docstring側をコードの挙動に合わせて修正済み】
- `.env.example` には `DISCORD_WEBHOOK_URL` と `SLACK_WEBHOOK_URL` が記載されているが、コードが参照する環境変数は `WEBHOOK_URL` のみであり、この2変数はコードのどこからも参照されない（出典：.env.example:1-3、app/services/webhook_service.py:15、28）。【2026-12-03：`.env.example` を `WEBHOOK_URL` に合わせて修正済み】

---

# UNKNOWN 一覧（コードから確かめられなかった事項）

以下は、対象コード一式を読んでも確認できなかった事項である。推測では埋めていない。

1. **デプロイ先・運用環境**：ホスティング先、公開URL、運用形態を示す設定や記述はコード内にない。
2. **本番相当環境での `ADMIN_TOKEN_SECRET` の設定有無**：環境変数の実際の値はコードからは分からない（値そのものも本仕様書には記載しない）。
3. **`.env.example` の `DISCORD_WEBHOOK_URL`／`SLACK_WEBHOOK_URL` と、コードが参照する `WEBHOOK_URL` の関係**：2変数が参照されないことはコードで確認できるが、どちらが正として意図されたかはコードからは分からない。【2026-12-03：コード側（`WEBHOOK_URL`）を正として `.env.example` を修正し、解消済み】
4. **データのバックアップ・保持期間のポリシー**：SQLiteファイル（support_crm.db）のバックアップや保持に関する記述はコード内にない。
5. **想定同時利用者数・性能要件・対応ブラウザ範囲**：コード内に要件としての記述はない（フロントエンドはモダンブラウザ向けAPIを使用していることのみ確認できる）。
6. **実メール送信機能の要否**：現行コードはシミュレーションのみで実送信の実装はないことは確認できるが、将来実装する意図があるかどうかはコードからは分からない。
7. **実データベース（support_crm.db）の現在の内容**：コードではなくデータそのものであるため、本仕様書の対象外とした。
