# FashionDesigner の AtelIer 拡張を、拡張の置き場へ入れる
# 置き場: C:\ProgramData\AtelIer\extensions\FashionDesigner\（本体の load_dropins が読む）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dst = Join-Path $env:ProgramData "AtelIer\extensions\FashionDesigner"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item (Join-Path $PSScriptRoot "*") $dst -Recurse -Force
Copy-Item (Join-Path $root "mesh_core.py") $dst -Force
# コピーできたかを確かめてから成功を伝える（検証なしに成功と言わない）
foreach ($name in @("extension.json", "mesh_core.py", "fashion_designer\extension.py")) {
    if (-not (Test-Path (Join-Path $dst $name))) {
        throw "コピーに失敗しました: $name が $dst にありません。"
    }
}
Write-Host "FashionDesigner 拡張を $dst に入れました。AtelIer を起動すると「ファッションデザイン」のメニューが出ます。"
