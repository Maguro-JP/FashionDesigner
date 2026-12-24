# CHANGELOG

## 0.1.3 - 2026-12-24

- 人物の線画で、服のボタンやポケットの口を閉じた形で引き、途中で切れた折り目の線をつなぐ部品（`atelier_parts/garment_lines.py`）を足した。元の絵で測れた所だけを直し、測れない所には線を足さない。AtelIer の Pro で描く人物の線画に働く。
- AtelIer の「ファッションデザイン」のメニューに「平面図を作る…」を足した。形を選ぶか仕様（JSON）を開いて、平面図をキャンバスの新しいレイヤーに置ける。SVG でも保存できる。

## 0.1.2 - 2026-12-24

- AtelIer の中にあった服の色の直し（紺色のコートを頼んだのに青緑に塗れた布を、紺色へ寄せる）を、この拡張の部品（`atelier_extension/fashion_designer/atelier_parts/`）へ移した。AtelIer 0.1.512 から、この拡張を入れると今までと同じに働く。
- `/api/mesh` が、長さの書き方を間違えた要求に 403 を返していたのを、`/api/generate` と同じ 400 にした。
- README の「AtelIer に同梱」の説明を、今の入れ方に直した。

## 0.1.1 - 2026-12-06

- 書き出しの安全: GarmentSpec の garment `id` を kebab-case のみに制限し、重複 id を検証で弾くようにした。`writeOutputs` でも書き出し先の外を指す id を拒否する（二重防御）。これまでは `../` を含む id で出力先の外へ SVG を書けた。
- スキーマの数値範囲を検証に反映: ポケット数・持ち手数（0〜2）、confidence（0〜1）、寸法（正の値・公差は0以上）、部品数量（0以上）を、説明文だけでなく zod の制約にした。
- `findMeasurement`: 最初の一致が不正値でも、後ろの正しい寸法を拾うようにした。
- バックパック背面の肩ひも曲線で、Y 座標に X 中心の定数を使っていた誤記を修正（中心 Y を使う）。
- ラグラン袖: 首元から脇下への斜めの切り替え線を描くようにした（これまでは set-in と同じ絵だった）。
- CLI: 値のないフラグや、対象の位置にフラグが来た場合に、既定値へ無言で落とさず使い方エラーを出すようにした。
- `mesh_core`: 不正な点（文字列座標・辞書・数値単体・bool）の例外を GeometryError に統一した。
- サーバー: サイズ超過（413）を HTML ではなく JSON で返すようにした。`/api/mesh` に `/api/generate` と同じ同一サイト＋JSON のガードを追加し、クエリ文字列付きの POST パスも受け付けるようにした。
- `index.html`: 保存済み設定の復元で、選択肢に無いアイテムや不正な色を弾くようにした（壊れた保存値で初期描画が空白になる問題）。
- 拡張: `load_core` が読み込み失敗形と core の API 不足を ImportError として報告するようにした。未知の形キーは長方形に化けずエラーにし、「円」は幅・高さが違っても正円にした。docstring の旧メニュー名「3Dデザイン」を「ファッションデザイン」に直した。`install.ps1` はコピー後に必要なファイルが揃ったか検証する。
- 版管理: VERSION ファイルと pyproject.toml を追加し、package.json と合わせて版を 0.1.1 に揃えた。
- README: AtelIer 同梱版が旧版のままである現状を明記した（「同梱版が正で中身は同じ」という記述が事実と食い違っていた。同梱版の更新自体は AtelIer 側の作業）。
- 試験を追加: test/render.test.ts に回帰試験7件、test_mesh_core.py に不正な点の型4件、test_server.py（新規、4件）、test_extension.py に形プリセットと load_core の試験3件。

## 0.1.0 - 2026-11-27

- AtelIer の拡張を追加（`atelier_extension/`）。AtelIer の拡張の置き場に入れると、「ファッションデザイン」のメニューから輪郭と厚みを選ぶダイアログが開き、立体メッシュの投影プレビューを見ながら OBJ / GLB で保存できる。生成は `mesh_core.py` をそのまま使う。
- `atelier_extension/install.ps1` を追加：拡張一式と `mesh_core.py` を `C:\ProgramData\AtelIer\extensions\FashionDesigner\` へ入れる。
- `test_extension.py` を追加：拡張の形、ダイアログの生成、本体の置き場読み込み（load_dropins）での登録のテスト。
