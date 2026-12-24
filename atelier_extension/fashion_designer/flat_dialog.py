"""服の平面図（フラットスケッチ）を作るダイアログ。AtelIer の中で動く。

形を選んで作るか、FashionDesigner が書き出した仕様（GarmentSpec の JSON）を開き、前か後ろの平面図を見て、
AtelIer のキャンバスに置くか、SVG で保存する。絵は flat_core.py が作る（CLI の平面図と同じ物が出る）。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from . import flat_core as core

TEMPLATE_LABELS = {"top": "トップス", "bottom": "ボトムス", "dress": "ワンピース", "footwear": "靴", "bag": "かばん", "accessory": "小物"}
VIEW_LABELS = {"front": "前", "back": "後ろ"}
SHOE_VIEW_LABELS = {"front": "横", "back": "上"}   # 靴の平面図は、横と上から描く
FIELD_LABELS = {"sleeve": "袖", "neckline": "衿ぐり", "length": "丈", "fit": "ゆとり", "closure": "あき", "chestPockets": "胸のポケット",
                "sidePockets": "脇のポケット", "cuffs": "カフス", "hemBand": "裾のリブ", "shoulder": "肩の作り", "pocketStyle": "脇のポケットの形",
                "type": "種類", "legShape": "裾の形", "waistband": "ウエスト", "fly": "前あき", "frontPockets": "前のポケット",
                "backPockets": "後ろのポケット", "beltLoops": "ベルト通し", "skirtShape": "スカートの形", "waistSeam": "ウエストの切り替え",
                "shaft": "履き口の高さ", "heel": "ヒール", "toe": "つま先", "handles": "持ち手", "strap": "肩ひも"}
VALUE_LABELS = {
    "none": "なし", "cap": "キャップ", "short": "短い", "elbow": "ひじ丈", "three-quarter": "七分", "long": "長い",
    "crew": "丸首", "v": "V ネック", "scoop": "深い丸首", "square": "四角", "turtle": "タートル", "shirt-collar": "シャツの衿", "hood": "フード",
    "lapel": "ラペル", "off-shoulder": "オフショルダー", "cropped": "短め", "waist": "腰", "hip": "ヒップ", "thigh": "もも", "knee": "ひざ",
    "slim": "細め", "regular": "普通", "relaxed": "ゆったり", "oversized": "大きめ", "buttons": "ボタン", "zip": "ファスナー", "snaps": "スナップ",
    "toggle": "トグル", "wrap": "巻き", "lace-up": "ひも", "hook": "ホック", "set-in": "セットイン", "drop": "ドロップ", "raglan": "ラグラン",
    "welt": "切り込み", "patch": "貼り付け", "kangaroo": "カンガルー", "pants": "パンツ", "shorts": "ショートパンツ", "skirt": "スカート",
    "mini": "ミニ", "midi": "ふくらはぎ", "ankle": "足首", "floor": "床", "straight": "まっすぐ", "tapered": "先細り", "wide": "ワイド",
    "flared": "フレア", "a-line": "A ライン", "pencil": "ペンシル", "pleated": "プリーツ", "fitted": "普通", "elastic": "ゴム",
    "drawstring": "ひも", "high-rise": "高め", "mermaid": "マーメイド", "sneaker": "スニーカー", "boot": "ブーツ", "loafer": "ローファー",
    "pump": "パンプス", "sandal": "サンダル", "oxford": "革靴", "mule": "ミュール", "low": "低い", "mid-calf": "ふくらはぎ", "flat": "平ら",
    "mid": "中くらい", "high": "高い", "round": "丸い", "pointed": "とがった", "open": "あいた", "tote": "トート", "shoulder": "ショルダー",
    "crossbody": "斜めがけ", "backpack": "リュック", "clutch": "クラッチ", "duffel": "ボストン", "pouch": "ポーチ", "hat": "帽子",
    "belt": "ベルト", "scarf": "マフラー", "gloves": "手袋", "necklace": "ネックレス", "earrings": "イヤリング",
    "bracelet": "ブレスレット", "ring": "指輪", "glasses": "眼鏡", "watch": "時計", "apron": "エプロン", "other": "そのほか"}
# 平面図の形がまだ無く、丸い印だけになる小物は、選ぶ所に出さない（仕様の JSON から来たときは、CLI と同じ物を出す）
UNDRAWN = {"gloves", "necklace", "earrings", "bracelet", "ring", "watch", "other"}


class FlatDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("平面図を作る")
        self._items: list[dict] = []   # 開いた仕様の着る物。形を選んで作るときは空
        self._color = "#ffffff"
        self._fields: dict[str, QWidget] = {}
        self.item = QComboBox()
        self.template = QComboBox()
        for key, label in TEMPLATE_LABELS.items():
            self.template.addItem(label, key)
        self.view = QComboBox()
        for key, label in VIEW_LABELS.items():
            self.view.addItem(label, key)
        self.color = QPushButton()
        self.color.setToolTip("布の色を選びます")
        self.color.clicked.connect(self._pick_color)
        top = QFormLayout()
        self._item_label = QLabel("着る物")
        top.addRow(self._item_label, self.item)
        top.addRow("型", self.template)
        top.addRow("向き", self.view)
        top.addRow("色", self.color)
        self._item_label.hide()
        self.item.hide()
        self._area = QScrollArea()
        self._area.setWidgetResizable(True)
        self._area.setMinimumWidth(280)
        left = QVBoxLayout()
        left.addLayout(top)
        left.addWidget(self._area, 1)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setFixedSize(core.VIEW_W, core.VIEW_H)
        self.preview.setStyleSheet("background: white;")
        middle = QHBoxLayout()
        middle.addLayout(left)
        middle.addWidget(self.preview)
        open_spec = QPushButton("仕様を開く…")
        open_spec.setToolTip("FashionDesigner が書き出した仕様（JSON）を開き、その服の平面図を出します")
        open_spec.clicked.connect(self._open_spec)
        save = QPushButton("SVGで保存…")
        save.clicked.connect(self._save)
        close = QPushButton("閉じる")
        close.clicked.connect(self.reject)
        row = QHBoxLayout()
        if hasattr(parent, "place_svg"):   # AtelIer 0.1.513 から
            place = QPushButton("キャンバスに置く")
            place.clicked.connect(self._place_on_canvas)
            row.addWidget(place)
        row.addWidget(save)
        row.addWidget(open_spec)
        row.addStretch(1)
        row.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addLayout(middle, 1)
        lay.addLayout(row)
        self.template.currentIndexChanged.connect(lambda _i: self._show_fields({}))
        self.view.currentIndexChanged.connect(self._refresh)
        self.item.currentIndexChanged.connect(self._show_item)
        self._show_fields({})

    def _show_fields(self, values: dict):
        """型の項目を並べる。values は初めの値（無い項目は 1 つ目の選択肢）"""
        template = self.template.currentData()
        page, form = QWidget(), QFormLayout()
        page.setLayout(form)
        self._fields = {}
        for key, choices in core.TEMPLATES[template].items():
            value = values.get(key)
            if choices is core.YES_NO:
                field = QCheckBox()
                field.setChecked(bool(value))
                field.toggled.connect(self._refresh)
            elif choices is core.COUNT:
                field = QSpinBox()
                field.setRange(choices[0], choices[-1])
                field.setValue(value or 0)
                field.valueChanged.connect(self._refresh)
            else:
                field = QComboBox()
                if key in core.OPTIONAL:
                    field.addItem("おまかせ", None)
                for choice in choices:
                    if template == "accessory" and choice in UNDRAWN and choice != value:
                        continue
                    label = "キャップ帽" if template == "accessory" and choice == "cap" else VALUE_LABELS[choice]
                    field.addItem(label, choice)
                field.setCurrentIndex(max(0, field.findData(value)))
                field.currentIndexChanged.connect(self._refresh)
            self._fields[key] = field
            form.addRow(FIELD_LABELS[key], field)
        self._area.setWidget(page)
        for i, name in enumerate((SHOE_VIEW_LABELS if template == "footwear" else VIEW_LABELS).values()):
            self.view.setItemText(i, name)
        self._refresh()

    def garment(self) -> dict:
        """今の選び方の着る物。仕様を開いているときは、その名前と寸法を引き継ぐ"""
        flat = {"template": self.template.currentData()}
        for key, field in self._fields.items():
            value = (field.isChecked() if isinstance(field, QCheckBox) else field.value() if isinstance(field, QSpinBox) else field.currentData())
            if value is not None:
                flat[key] = value
        base = self._items[self.item.currentIndex()] if self._items else {"id": flat["template"], "name": self.template.currentText()}
        return {**base, "flat": flat, "colors": [{"name": "", "hex": self._color}]}

    def current_svg(self) -> str:
        return core.build_svg(self.garment(), self.view.currentData())

    def _refresh(self, *_):
        self.color.setText(self._color)
        self.color.setStyleSheet(f"background: {self._color}; color: {'black' if QColor(self._color).lightness() > 127 else 'white'};")
        pix = QPixmap(core.VIEW_W, core.VIEW_H)
        pix.fill(Qt.white)
        p = QPainter(pix)
        QSvgRenderer(self.current_svg().encode("utf-8")).render(p)
        p.end()
        self.preview.setPixmap(pix)

    def _pick_color(self):
        got = QColorDialog.getColor(QColor(self._color), self, "布の色")
        if got.isValid():
            self._color = got.name()
            self._refresh()

    def _open_spec(self):
        path, _ = QFileDialog.getOpenFileName(self, "仕様を開く", "", "GarmentSpec (*.json)")
        if path:
            try:
                self.load(Path(path).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:   # UnicodeDecodeError も ValueError
                QMessageBox.warning(self, "仕様を開けません", str(e))

    def load(self, text: str) -> None:
        """GarmentSpec の JSON を読み、着る物を選べるようにする。読めなければ、今の絵のまま ValueError を上げる"""
        items = core.garments(text)
        self._items = items
        self.item.blockSignals(True)
        self.item.clear()
        self.item.addItems([g["name"] for g in items])
        self.item.blockSignals(False)
        self._item_label.show()
        self.item.show()
        self._show_item(0)

    def _show_item(self, index: int):
        if not 0 <= index < len(self._items):
            return
        garment = self._items[index]
        self._color = core.color_of(garment)
        self.template.blockSignals(True)
        self.template.setCurrentIndex(self.template.findData(garment["flat"]["template"]))
        self.template.blockSignals(False)
        self._show_fields(garment["flat"])

    def _name(self) -> str:
        return f"{self.garment()['name']}（{self.view.currentText()}）"

    def _place_on_canvas(self):
        """平面図を、AtelIer のキャンバスの一番上の新しいレイヤーに置いて閉じる"""
        if self.parent().place_svg(self.current_svg(), self._name()):
            self.accept()

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(self, "SVGで保存", f"{self.garment()['id']}-{self.view.currentData()}.svg", "SVG (*.svg)")
        if path:
            try:
                Path(path).write_text(self.current_svg(), encoding="utf-8")
            except OSError as e:
                QMessageBox.warning(self, "保存できません", str(e))
