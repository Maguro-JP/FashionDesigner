# FashionDesigner

応答は日本語・です/ます調。太字（アスタリスク）は使わない。決定はその場で docs/decisions.md に書く。

## 必ず読むファイル
- docs/decisions.md（決定と理由）
- docs/integration.md（Atelier / CharacterDesigner との受け渡し形式）
- .worklog/ の最新分（git 管理外。無ければ無視）

## 構成
- src/schema.ts: GarmentSpec（zod）。全機能と外部連携の唯一の受け渡し形式
- src/analyze.ts: 画像/ブリーフ -> GarmentSpec（Claude API, 構造化出力）
- src/render/flat.ts: GarmentSpec.flat -> 前後の平面図 SVG（パラメトリック）
- src/render/techpack.ts: 仕様書 HTML
- src/output.ts / src/cli.ts: 書き出しと CLI
- server.py: ローカル配信と /api/generate・/api/mesh（標準ライブラリのみ）
- mesh_core.py: 輪郭押し出しメッシュの Python コア（test_mesh_core.py / test_server.py）
- atelier_extension/: AtelIer 向け drop-in 拡張（test_extension.py。平面図の Python 版 flat_core.py は src/render の写しで、片方を変えたらもう片方も変える（test/flat-core.test.ts が違いを止める））

## 作法
- スキーマの互換性: 項目追加は SCHEMA_ID の版を変えない。項目の削除・意味変更をしたら SCHEMA_ID を `@2` に上げ、docs/integration.md を更新する（docs/integration.md の互換性ルールが正）
- テンプレートに選択肢を足すと test/render.test.ts が選択肢を1つずつ変えた変種を自動で検査する（全組み合わせではない）。はみ出しを許す修正はしない
- 見た目の修正はスクリーンショットで確認してから行う
- 検証: `npm run typecheck && npm test`

## 用語
- 平面図 = フラットスケッチ（flat）
- 仕様書 = テックパック（tech pack）
- 分解 = 画像から着用アイテムを個別の GarmentSpec 項目に分けること

## AtelIer との分担

- AtelIer は何でも描く道具だけを持つ。服の範囲と色を測って直すの作り込みは、このリポジトリだけで、この分野に合った試験で育てる。AtelIer へ戻さない。
- AtelIer が読む部品は `atelier_extension/fashion_designer/atelier_parts/`。変えたら `REVISION` を 1 つ上げる。名前や返す物の形を変えるときは、AtelIer の `atelier/specialties.py` の `api` と一緒に上げる。
