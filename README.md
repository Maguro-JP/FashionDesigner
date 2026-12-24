# FashionDesigner

写真や絵から、着ている服・靴・カバン・小物を分解し、平面図（フラットスケッチ）と仕様書（素材・パーツ・寸法・縫製手順）に起こすツール。依頼文から新しいデザインを起こすこともできます。

![サンプル出力: パーカー、デニム、スニーカー、トート、キャップの前後平面図](docs/images/sample-outfit-flats.png)

## 主な機能
- 画像 1 枚から着用アイテムを個別に分解（decompose）
- アイテムごとの前後平面図を SVG で出力（靴は側面と上面）
- 素材・パーツ表（BOM）・推定寸法・縫製手順をまとめた仕様書 HTML
- 依頼文から新規デザイン（design）
- JSON を手で直して再描画（render）
- Atelier / CharacterDesigner と JSON で連携（docs/integration.md）

## 動作環境
- Node.js 22 以上
- 分解・デザインには Anthropic API の認証情報

## セットアップ
1. `npm install`
2. `export ANTHROPIC_API_KEY=your-api-key-here`（render だけなら不要）
3. `npm run build`

## 使い方
```bash
npm run cli -- decompose photo.jpg --out out/look1
npm run cli -- design "SF風の作業用ジャケット。赤とオレンジ" --out out/new
npm run cli -- render fixtures/street-outfit.spec.json --out out/sample
```
出力: `spec.json`、`<id>-front.svg` / `<id>-back.svg`、`techpack.html`

## 設定
| 名前 | 用途 | 必須 |
|---|---|---|
| ANTHROPIC_API_KEY | Claude API の認証 | decompose / design のとき必須 |
| FASHION_MODEL | 解析に使うモデル（既定 claude-opus-5-5） | 任意 |

## ローカルサーバー（Python）

上記の Node.js 製 CLI とは別に、Python 標準ライブラリのみで動くローカルサーバーもあります。

```bash
python3 server.py
```

ブラウザで http://127.0.0.1:8765/ を開きます（起動時は `generate.html` の URL が表示されます）。
配信される画面は `index.html`（デザインスタジオ）、`generate.html`（AI で服の画像を生成）、`studio.html`（画像から図面・3D 形状を作成）、`image-to-pattern.html`、`3d-core.html` です。このほかにテストページ `test-studio.html` と `docs/` の文書2件も配信されます。

- `POST /api/mesh` — 輪郭の点列（`points`）と厚み（`depth`）を送ると、`mesh_core.py` で押し出した GLB を返します
- `POST /api/generate` — OpenAI 互換の画像生成エンドポイントへ中継します。環境変数 `FD_IMAGE_API_URL` の設定が必須で、`FD_IMAGE_API_KEY`（任意）と `FD_IMAGE_MODEL`（既定 `gpt-image-1`）も使います。この画面経由の生成には Anthropic API は使いません

サーバーは localhost（127.0.0.1:8765）専用です。

## ディレクトリ構成
- `server.py` ローカルサーバー（Python 標準ライブラリのみ、127.0.0.1:8765）
- `mesh_core.py` 輪郭から押し出しメッシュ（GLB）を作る Python の核
- `index.html` / `generate.html` / `studio.html` / `image-to-pattern.html` / `3d-core.html` ブラウザ画面
- `src/schema.ts` 受け渡し形式（GarmentSpec）
- `src/analyze.ts` 画像・依頼文の解析
- `src/render/` 平面図と仕様書の描画
- `fixtures/` サンプル JSON
- `docs/` 決定記録・連携仕様・画像

## 開発者向け
```bash
npm run typecheck
npm test
```
平面図のテストは全テンプレートについて選択肢を1つずつ変えた変種を描画し、NaN や、パスの先頭座標のキャンバス外へのはみ出しを検出します（制御点など残りの座標は検査範囲外です）。

## ライセンス
未定（UNLICENSED）

## AtelIer の拡張として使う

AtelIer の拡張としても使えます。AtelIer は道具だけを持ち、この拡張は同梱していません。AtelIer の「ヘルプ」→「拡張（各 Designer）」から入れるか、PowerShell で次を実行すると、拡張の置き場（`C:\ProgramData\AtelIer\extensions\FashionDesigner\`）へ入ります。

```powershell
.\atelier_extension\install.ps1
```

AtelIer を起動すると「ファッションデザイン」のメニューが出て、輪郭の形（長方形・円・三角形・L字）と幅・高さ・厚みを選ぶダイアログで、立体メッシュの投影プレビューを見ながら OBJ / GLB で保存できます。生成は `mesh_core.py` をそのまま使います。

同じメニューの「平面図を作る…」では、型と項目（袖・衿ぐり・丈など）を選ぶか、書き出した仕様（spec.json）を開いて、前か後ろの平面図を作れます。「キャンバスに置く」を押すと、AtelIer の新しいレイヤーに入ります。SVG での保存もできます。絵は CLI の平面図と同じです。

### 開発の分担

服の範囲と色を測って直す部品（`atelier_extension/fashion_designer/atelier_parts/garment_finish.py`）と、人物の線画の服の線を直す部品（同じ置き場の `garment_lines.py`。ボタンの形と、途中で切れた折り目）は、このリポジトリだけで育てます。AtelIer は起動のときに、入っている拡張の部品を読んで使います。
部品を変えたら、同じ置き場の `__init__.py` の `REVISION` を 1 つ上げ、AtelIer と合わせた試験を流します。

```bash
cd <AtelIer の置き場>
ATELIER_GARMENT_DIR=<ここ>/atelier_extension/fashion_designer/atelier_parts PYTHONPATH=.:<ここ>/tests/atelier_parts python3 -m unittest test_garment_finish test_garment_lines
```
