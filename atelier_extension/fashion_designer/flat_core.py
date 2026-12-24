"""平面図（フラットスケッチ）の SVG を、GarmentSpec の flat から作る。AtelIer の中で使うための Python の版。

形の決まりは src/render/flat.ts と src/render/top.ts と同じで、同じ入力から 1 文字も違わない SVG が出る（test/flat-core.test.ts が比べる）。
AtelIer の中では Node.js を動かせないので、標準ライブラリだけで書いてある。片方の形を変えたら、もう片方も変える。

    python3 flat_core.py < [{"garment": {...}, "view": "front"}, ...]    SVG の並びを JSON で出す
"""
from __future__ import annotations

import json
import math
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

SCHEMA_ID = "fashion-designer/garment-spec@1"
VIEW_W, VIEW_H = 400, 480
CX = VIEW_W / 2
VIEWS = ("front", "back")

FIT = ("slim", "regular", "relaxed", "oversized")
SLEEVE = ("none", "cap", "short", "elbow", "three-quarter", "long")
NECKLINE = ("crew", "v", "scoop", "square", "turtle", "shirt-collar", "hood", "lapel", "off-shoulder")
CLOSURE = ("none", "buttons", "zip", "snaps", "toggle", "wrap", "lace-up", "hook")
COUNT = (0, 1, 2)
YES_NO = (False, True)
# src/schema.ts の *Flat と同じ項目と選択肢。1 つ目を初めの値にする
TEMPLATES = {
    "top": {"sleeve": SLEEVE, "neckline": NECKLINE, "length": ("cropped", "waist", "hip", "thigh", "knee"), "fit": FIT, "closure": CLOSURE,
            "chestPockets": COUNT, "sidePockets": COUNT, "cuffs": YES_NO, "hemBand": YES_NO,
            "shoulder": ("set-in", "drop", "raglan"), "pocketStyle": ("welt", "patch", "kangaroo")},
    "bottom": {"type": ("pants", "shorts", "skirt"), "length": ("mini", "short", "knee", "midi", "ankle", "floor"), "fit": FIT,
               "legShape": ("straight", "tapered", "wide", "flared", "a-line", "pencil", "pleated"),
               "waistband": ("fitted", "elastic", "drawstring", "high-rise"), "fly": YES_NO, "frontPockets": COUNT, "backPockets": COUNT,
               "beltLoops": YES_NO},
    "dress": {"sleeve": SLEEVE, "neckline": NECKLINE, "length": ("mini", "knee", "midi", "ankle", "floor"),
              "skirtShape": ("straight", "a-line", "flared", "pleated", "mermaid"), "waistSeam": YES_NO, "closure": CLOSURE},
    "footwear": {"type": ("sneaker", "boot", "loafer", "pump", "sandal", "oxford", "mule"), "shaft": ("low", "ankle", "mid-calf", "knee"),
                 "heel": ("flat", "low", "mid", "high"), "closure": CLOSURE, "toe": ("round", "pointed", "square", "open")},
    "bag": {"type": ("tote", "shoulder", "crossbody", "backpack", "clutch", "duffel", "pouch"), "closure": CLOSURE, "handles": COUNT,
            "strap": YES_NO, "frontPockets": COUNT},
    "accessory": {"type": ("hat", "cap", "belt", "scarf", "gloves", "necklace", "earrings", "bracelet", "ring", "glasses", "watch", "apron",
                           "other")},
}
OPTIONAL = {"shoulder", "pocketStyle"}

HALF_WIDTH = {"slim": 68, "regular": 78, "relaxed": 88, "oversized": 102}


def _n(v) -> str:
    """JavaScript の文字列と同じ数の書き方（200.0 は 200）"""
    v = float(v)
    return str(int(v)) if v == int(v) else repr(v)


def _r(v) -> float:
    """Number(n.toFixed(1)) と同じ丸め。Python の round は、ちょうど半分を偶数へ寄せるので使わない"""
    return float(Decimal(float(v)).quantize(Decimal("0.1"), ROUND_HALF_UP))


def _p(pt) -> str:
    return f"{_n(_r(pt[0]))},{_n(_r(pt[1]))}"


def _at(x, y) -> str:
    return f"{_n(x)},{_n(y)}"


def _mirror(pts):
    return [(CX - (x - CX), y) for x, y in pts]


def _mx(pt):
    return 2 * CX - pt[0], pt[1]


def _poly(pts) -> str:
    return "M" + " L".join(_p(p) for p in pts) + " Z"


def _line(a, b) -> str:
    return f"M{_p(a)} L{_p(b)}"


def _symmetric(right) -> str:
    return _poly([*right, *_mirror(right)[::-1]])


def _paths() -> dict:
    return {"outline": [], "detail": [], "stroke": [], "rib": []}


def _bodice(p, bottom, view, out):
    outline, detail = out["outline"], out["detail"]
    bw, top, neckline = HALF_WIDTH[p["fit"]], 60, p["neckline"]
    neck = bw - 5 if neckline == "off-shoulder" else 26 if neckline == "turtle" else 32
    shoulder, armpit = (CX + bw + 10, top + 12), (CX + bw, top + 85)
    outline.append(_symmetric([(CX + neck, top), shoulder, armpit, (CX + bw + (6 if p["fit"] == "oversized" else 2), bottom)]))
    length = {"none": 0, "cap": 22, "short": 70, "elbow": 130, "three-quarter": 175, "long": 235}[p["sleeve"]]
    if length > 0:
        dx = min(0.42, (VIEW_W - 8 - shoulder[0]) / length)
        d = (dx, math.sqrt(1 - dx * dx))
        e1 = (shoulder[0] + d[0] * length, shoulder[1] + d[1] * length)
        taper, under = min(length * 0.35, 28), max(length - 55, 8)
        e2 = (armpit[0] + d[0] * under + taper * 0.3, armpit[1] + d[1] * under)
        quad = [shoulder, e1, e2, armpit]
        outline += [_poly(quad), _poly(_mirror(quad))]
        if p.get("cuffs") and length > 100:
            cuff = [(e1[0] - d[0] * 18, e1[1] - d[1] * 18), (e2[0] - d[0] * 18, e2[1] - d[1] * 18)]
            detail += [_line(*cuff), _line(*_mirror(cuff))]
    left, right = CX - neck, CX + neck
    turtle = _poly([(left, top - 30), (right, top - 30), (right, top), (left, top)])
    if view == "back":
        detail.append(f"M{_at(left, top)} Q{_at(CX, top + 10)} {_at(right, top)}")
        if neckline == "hood":
            outline.append(f"M{_at(left - 18, top + 10)} C{_at(CX - 90, top - 58)} {_at(CX + 90, top - 58)} {_at(right + 18, top + 10)} Z")
            detail.append(f"M{_at(CX, top - 50)} L{_at(CX, top + 6)}")
        if neckline == "turtle":
            outline.append(turtle)
        if neckline in ("shirt-collar", "lapel"):
            outline.append(_poly([(left - 4, top - 12), (right + 4, top - 12), (right + 10, top + 8), (left - 10, top + 8)]))
        return
    if neckline in ("crew", "scoop", "off-shoulder"):
        depth = {"crew": 32, "scoop": 70, "off-shoulder": 18}[neckline]
        detail.append(f"M{_at(left, top)} Q{_at(CX, top + depth)} {_at(right, top)}")
    elif neckline == "v":
        detail.append(f"M{_at(left, top)} L{_at(CX, top + 65)} L{_at(right, top)}")
    elif neckline == "square":
        detail.append(f"M{_at(left, top)} L{_at(left, top + 40)} L{_at(right, top + 40)} L{_at(right, top)}")
    elif neckline == "turtle":
        outline.append(turtle)
        detail.append(_line((left, top - 22), (right, top - 22)))
    elif neckline == "hood":
        outline.append(f"M{_at(left - 18, top + 10)} C{_at(CX - 90, top - 58)} {_at(CX + 90, top - 58)} {_at(right + 18, top + 10)} "
                       f"Q{_at(CX, top + 40)} {_at(left - 18, top + 10)} Z")
        detail.append(f"M{_at(left + 4, top + 2)} C{_at(CX - 50, top - 50)} {_at(CX + 50, top - 50)} {_at(right - 4, top + 2)}")
    else:
        flap = ([(CX, top + 22), (right + 4, top - 10), (right + 14, top + 10), (CX + 10, top + 34)] if neckline == "shirt-collar" else
                [(right, top), (right + 26, top + 40), (CX + 12, top + 110), (CX, top + 120)])
        outline += [_poly(flap), _poly(_mirror(flap))]


def _closure(kind, y0, y1, out):
    if kind in ("none", "wrap"):
        return
    out.append(_line((CX, y0), (CX, y1)))
    if kind in ("buttons", "snaps", "toggle"):
        n = max(3, math.floor((y1 - y0) / 45 + 0.5))
        for i in range(n):
            out.append(f"M{_n(CX + 9)},{_n(_r(y0 + 14 + ((y1 - y0 - 28) * i) / max(n - 1, 1)))} a4,4 0 1,0 0.01,0")
    elif kind == "zip":
        out.append(f"M{_at(CX - 3, y0)} L{_at(CX - 3, y1)} M{_at(CX + 3, y0)} L{_at(CX + 3, y1)}")


def _bottom(p, view):
    out = _paths()
    outline, detail = out["outline"], out["detail"]
    hem = {"straight": 46, "tapered": 32, "wide": 66, "flared": 82, "a-line": 120, "pencil": 64, "pleated": 130}
    ww = HALF_WIDTH[p["fit"]] - 6
    top = 40 if p["waistband"] == "high-rise" else 60
    band = top + 22
    end = {"mini": 200, "short": 230, "knee": 300, "midi": 360, "ankle": 440, "floor": 462}[p["length"]]
    hip = ww + 14
    if p["type"] == "skirt":
        width = hip - 8 if p["legShape"] == "pencil" else max(hem[p["legShape"]], hip + 10)
        outline.append(_symmetric([(CX + ww, top), (CX + hip, 150), (CX + width, end)]))
        if p["legShape"] == "pleated":
            detail += [_line((CX + i * 16, band), (CX + i * 28, end)) for i in range(-3, 4)]
    else:
        leg, crotch = min(hem[p["legShape"]], hem["flared"]), 185
        outer = (CX + max(hip, leg * 2 + 4), end)
        right = [(CX + ww, top), (CX + hip, 150), outer, (outer[0] - leg * 2, end), (CX + 3, crotch)]
        outline.append(_poly([(CX, top), *right, (CX - 3, crotch), *_mirror(right[:4])[::-1], (CX - ww, top)]))
        if view == "front":
            detail.append(_line((CX, band), (CX, crotch)))
            if p["fly"]:
                detail.append(f"M{_at(CX + 18, band)} L{_at(CX + 18, crotch - 25)} Q{_at(CX + 18, crotch - 8)} {_at(CX, crotch - 6)}")
    outline.append(_poly([(CX - ww, top), (CX + ww, top), (CX + ww + 1, band), (CX - ww - 1, band)]))
    if p["waistband"] in ("elastic", "drawstring"):
        detail += [_line((CX + x, top + 3), (CX + x, band - 3)) for x in range(-ww + 8, ww, 10)]
    if p["waistband"] == "drawstring" and view == "front":
        detail.append(f"M{_at(CX - 6, band)} l-8,40 M{_at(CX + 6, band)} l8,40")
    if p["beltLoops"]:
        detail += [_poly([(CX + x - 2, top - 3), (CX + x + 2, top - 3), (CX + x + 2, band + 3), (CX + x - 2, band + 3)])
                   for x in (-ww + 10, -ww / 2, ww / 2, ww - 10)]
    if view == "front":
        for side in (1, -1)[:max(0, min(p["frontPockets"], 2))]:
            detail.append(f"M{_at(CX + side * (ww - 28), band)} Q{_at(CX + side * (ww - 22), band + 34)} {_at(CX + side * (hip - 2), band + 44)}")
    else:
        for x in (CX + 18, CX - 58)[:max(0, min(p["backPockets"], 2))]:
            detail.append(_poly([(x, band + 18), (x + 40, band + 18), (x + 38, band + 60), (x + 20, band + 68), (x + 2, band + 60)]))
        detail.append(_line((CX, band), (CX, band + 60 if p["type"] == "skirt" else 185)))
    return out


def _dress(p, view):
    out = _paths()
    outline, detail, waist = out["outline"], out["detail"], 205
    _bodice({**p, "fit": "slim"}, waist, view, out)
    end = {"mini": 290, "knee": 335, "midi": 390, "ankle": 445, "floor": 462}[p["length"]]
    shape = p["skirtShape"]
    hem = {"straight": 82, "a-line": 120, "flared": 150, "pleated": 135, "mermaid": 110}[shape]
    middle = [(CX + 76, waist + 80), (CX + 60, end - 70)] if shape == "mermaid" else []
    outline.append(_symmetric([(CX + 70, waist), *middle, (CX + hem, end)]))
    if p["waistSeam"]:
        detail.append(_line((CX - 70, waist), (CX + 70, waist)))
    if shape in ("pleated", "flared"):
        detail += [_line((CX + i * 22, waist + 10), (CX + i * 40, end)) for i in range(-2, 3)]
    if (view, p["closure"]) in (("back", "zip"), ("front", "buttons")):
        _closure(p["closure"], 70, waist + 60, detail)
    return out


def _footwear(p, view):
    out = _paths()
    outline, detail, ground = out["outline"], out["detail"], 400
    heel = {"flat": 6, "low": 22, "mid": 45, "high": 75}[p["heel"]]
    shaft = {"low": 260, "ankle": 215, "mid-calf": 140, "knee": 60}[p["shaft"]]
    pointed = p["toe"] == "pointed"
    if view == "front":
        sole = ground - 18
        outline.append(f"M60,{ground} L60,{sole - heel} L110,{sole - heel} L{340 if p['heel'] == 'flat' else 230},{sole} L345,{sole} Q365,{sole} 360,{ground} Z")
        outline.append(f"M64,{sole - heel} L70,{shaft} L150,{shaft} Q170,{shaft + 60} 210,{_n(sole - 70 - heel / 2)} "
                       f"Q{330 if pointed else 300},{sole - 50} {360 if pointed else 345},{sole} L110,{sole - heel} Z")
        if p["closure"] == "lace-up":
            detail += [_line((150 + i * 12, shaft + 30 + i * 18), (170 + i * 12, shaft + 22 + i * 18)) for i in range(5)]
        if p["closure"] == "zip":
            detail.append(_line((90, shaft + 5), (92, sole - heel - 10)))
        if p["type"] == "sandal":
            detail.append(_line((120, sole - 40), (300, sole - 30)))
        detail.append(_line((60, ground - 6), (360, ground - 6)))
    else:
        toe = 10 if pointed else 50 if p["toe"] == "square" else 40
        outline.append(f"M200,60 C{200 + toe + 30},60 255,150 250,250 C245,350 235,420 200,430 C165,420 155,350 150,250 C145,150 {200 - toe - 30},60 200,60 Z")
        detail.append(f"M170,250 Q200,{230 if p['shaft'] == 'low' else 210} 230,250 Q232,330 200,340 Q168,330 170,250 Z")
        if p["closure"] == "lace-up":
            detail += [_line((180, 150 + i * 18), (220, 150 + i * 18)) for i in range(5)]
    return out


def _bag(p, view):
    out = _paths()
    outline, detail, stroke = out["outline"], out["detail"], out["stroke"]
    hw, hh = {"tote": (140, 150), "shoulder": (120, 110), "crossbody": (90, 80), "backpack": (110, 160), "clutch": (120, 60),
              "duffel": (160, 90), "pouch": (80, 70)}[p["type"]]
    top, bottom, flare = 260 - hh, 260 + hh, 10 if p["type"] == "tote" else 0
    outline.append(_poly([(CX - hw, top), (CX + hw, top), (CX + hw + flare, bottom), (CX - hw - flare, bottom)]))
    for off in (0, 6)[:max(0, min(p["handles"], 2))]:
        stroke.append(f"M{_at(CX - hw / 2 - off, top)} C{_at(CX - hw / 2, top - 90)} {_at(CX + hw / 2, top - 90)} {_at(CX + hw / 2 + off, top)}")
    if p["strap"]:
        high = max(top - 200, 4)
        stroke.append(f"M{_at(CX - hw, top + 6)} C{_at(CX - hw - 40, high)} {_at(CX + hw + 40, high)} {_at(CX + hw, top + 6)}")
    if view == "front":
        if p["closure"] == "zip":
            detail.append(_line((CX - hw + 10, top + 10), (CX + hw - 10, top + 10)))
        elif p["closure"] != "none":
            detail.append(f"M{_at(CX - hw, top)} L{_at(CX - hw, top + hh * 0.7)} Q{_at(CX, top + hh * 0.9)} {_at(CX + hw, top + hh * 0.7)} L{_at(CX + hw, top)}")
            detail.append(f"M{_n(CX + 6)},{_n(_r(top + hh * 0.78))} a6,6 0 1,0 0.01,0")
        for x in (CX - hw * 0.6, CX + 5)[:max(0, min(p["frontPockets"], 2))]:
            detail.append(_poly([(x, bottom - hh * 0.8), (x + hw * 0.55, bottom - hh * 0.8), (x + hw * 0.55, bottom - 15), (x, bottom - 15)]))
    elif p["type"] == "backpack":
        detail += [f"M{_at(CX + s * 40, top + 10)} Q{_at(CX + s * 70, (top + bottom) / 2)} {_at(CX + s * 50, bottom - 10)}" for s in (-1, 1)]
    return out


def _accessory(p, view):
    out = _paths()
    outline, detail, stroke, kind = out["outline"], out["detail"], out["stroke"], p["type"]
    if kind == "hat":
        outline.append("M70,300 Q200,330 330,300 Q300,280 270,280 L260,170 Q200,140 140,170 L130,280 Q100,280 70,300 Z")
        detail.append(_line((132, 262), (268, 262)))
    elif kind == "cap":
        outline += ["M120,290 Q120,160 200,160 Q280,160 280,290 Z",
                    "M120,290 Q200,330 280,290 Q200,300 120,290 Z" if view == "front" else "M160,290 L240,290 L240,275 L160,275 Z"]
        detail.append(_line((200, 160), (200, 290)))
    elif kind == "belt":
        outline += [_poly([(40, 230), (360, 230), (360, 256), (40, 256)]), _poly([(70, 220), (110, 220), (110, 266), (70, 266)])]
        detail += [f"M{x},243 a3,3 0 1,0 0.01,0" for x in range(160, 340, 30)]
    elif kind == "scarf":
        outline.append(_poly([(120, 80), (280, 80), (280, 420), (120, 420)]))
        detail += [_line((x, 420), (x, 440)) for x in range(125, 280, 10)]
    elif kind == "glasses":
        outline += [f"M{x},240 a50,40 0 1,0 100,0 a50,40 0 1,0 -100,0 Z" for x in (90, 210)]
        detail += ["M190,235 Q200,225 210,235", _line((90, 232), (50, 225)), _line((310, 232), (350, 225))]
    elif kind == "apron":
        k, top = 4.4, 64
        at = lambda x, y: _p((CX + x * k, top + y * k))   # noqa: E731  胸当て 26cm、腰 60cm、丈 85cm（1cm を 4.4 画素）
        outline.append(f"M{at(-13, 0)} L{at(13, 0)} L{at(14, 20)} Q{at(17, 27)} {at(30, 30)} L{at(31, 85)} L{at(-31, 85)} L{at(-30, 30)} Q{at(-17, 27)} {at(-14, 20)} Z")
        stroke.append(f"M{at(-12, 0)} C{at(-14, -12)} {at(14, -12)} {at(12, 0)}")
        stroke += [f"M{at(s * 30, 31)} Q{at(s * 38, 34)} {at(s * 40, 48)} M{at(s * 30, 32)} Q{at(s * 36, 38)} {at(s * 35, 52)}" for s in (1, -1)]
        if view == "front":
            detail += [f"M{at(-22, 42)} L{at(22, 42)} L{at(22, 60)} L{at(-22, 60)} Z", f"M{at(0, 42)} L{at(0, 60)}",
                       f"M{at(-6, 6)} L{at(6, 6)} L{at(6, 14)} L{at(-6, 14)} Z"]
        detail.append(f"M{at(-30.6, 83)} L{at(30.6, 83)}")
    else:
        outline.append("M200,240 m-90,0 a90,90 0 1,0 180,0 a90,90 0 1,0 -180,0")
        detail.append("M200,240 m-70,0 a70,70 0 1,0 140,0 a70,70 0 1,0 -140,0")
    return out


def _measured(measurements, words):
    for m in measurements if isinstance(measurements, list) else ():
        if not isinstance(m, dict):
            continue
        v = m.get("valueCm")
        if any(w in str(m.get("point", "")).lower() for w in words) and isinstance(v, (int, float)) and math.isfinite(v) and v > 0:
            return v
    return None


def _steps(first, end, step):
    """for (let x = first; x < end; x += step) と同じ並び（足し算の誤差もそろえる）"""
    while first < end:
        yield first
        first += step


def _top(p, view, measurements=()):
    out = _paths()
    outline, detail, stroke, rib = out["outline"], out["detail"], out["stroke"], out["rib"]
    width = _measured(measurements, ("身幅", "chest", "body width", "bust")) or {"slim": 48, "regular": 53, "relaxed": 57, "oversized": 62}[p["fit"]]
    length = (_measured(measurements, ("着丈", "body length", "length hps"))
              or {"cropped": 48, "waist": 55, "hip": 68, "thigh": 78, "knee": 95}[p["length"]])
    sleeve = 0 if p["sleeve"] == "none" else (_measured(measurements, ("袖丈", "sleeve"))
                                              or {"cap": 8, "short": 22, "elbow": 34, "three-quarter": 45, "long": 60}[p["sleeve"]])
    width, length, sleeve = min(max(width, 30), 90), min(max(length, 30), 120), min(max(sleeve, 0), 80)
    drop, knit, neckline, closure = (p.get("shoulder") or "set-in") == "drop", p["hemBand"], p["neckline"], p["closure"]
    half = width / 2
    neck = half - 4 if neckline == "off-shoulder" else 7.5 if neckline == "turtle" else 9
    shoulder_half = half + 7 if drop else half - 3.5
    slope, armhole = (3.5, 26) if drop else (4.5, 22)
    rad = ((62 if drop else 55) * math.pi) / 180
    span = 2 * (shoulder_half + math.cos(rad) * sleeve + 4)
    rise = 25 if neckline == "hood" else 9 if neckline == "turtle" else 3
    s = min(330 / max(span, width + 8), 410 / (length + rise + 8), 6)
    top = max(12, (VIEW_H - 30 - (length + rise) * s) / 2) + rise * s
    px = lambda x, y: (CX + x * s, top + y * s)   # noqa: E731
    q = lambda x, y: _p(px(x, y))   # noqa: E731
    sides = (lambda pt: pt, _mx)
    rib_h = 6 if knit else 0

    a, b, c, d = px(neck, 0), px(shoulder_half, slope), px(half, armhole), px(half + (0.5 if p["fit"] == "oversized" else 0), length)
    ctl1, ctl2 = px(shoulder_half if drop else shoulder_half - 1.5, armhole * 0.55), px(half + 0.5, armhole - 3)
    right = f"L{_p(b)} C{_p(ctl1)} {_p(ctl2)} {_p(c)} L{_p(d)}"
    left = f"L{_p(_mx(c))} C{_p(_mx(ctl2))} {_p(_mx(ctl1))} {_p(_mx(b))} L{_p(_mx(a))}"
    hem = f"L{_p(_mx(d))}" if knit else f"Q{_p((CX, d[1] + 2.5 * s))} {_p(_mx(d))}"
    outline.append(f"M{_p(a)} {right} {hem} {left} Z")
    if p.get("shoulder") == "raglan":
        detail += [f"M{_p(f(a))} L{_p(f(c))}" for f in sides]

    if sleeve > 0:
        dx, dy = math.cos(rad), math.sin(rad)
        bicep = 21 if drop else 18
        cuff = max(10 if knit else 12, bicep * (0.55 if sleeve > 40 else 0.85))
        s1 = (shoulder_half - dy * bicep, slope + dx * bicep)
        e0 = (shoulder_half + dx * sleeve, slope + dy * sleeve)
        e1 = (e0[0] - dy * cuff, e0[1] + dx * cuff)
        bend = px((s1[0] + e1[0]) / 2 + dy * 1.5, (s1[1] + e1[1]) / 2 - dx * 1.5)
        for f in sides:
            outline.append(f"M{_p(f(b))} L{_p(f(px(*e0)))} L{_p(f(px(*e1)))} Q{_p(f(bend))} {_p(f(c))} Z")
        if p["cuffs"]:
            deep = 6 if knit else 5
            c0, c1 = px(e0[0] - dx * deep, e0[1] - dy * deep), px(e1[0] - dx * deep, e1[1] - dy * deep)
            for f in sides:
                stroke.append(f"M{_p(f(c0))} L{_p(f(c1))}")
                if knit:
                    g0, g1 = px(*e0), px(*e1)
                    for i in range(1, 7):
                        t = i / 7
                        rib.append(f"M{_p(f((c0[0] + (c1[0] - c0[0]) * t, c0[1] + (c1[1] - c0[1]) * t)))} "
                                   f"L{_p(f((g0[0] + (g1[0] - g0[0]) * t, g0[1] + (g1[1] - g0[1]) * t)))}")
    if knit:
        y = length - rib_h
        stroke.append(f"M{q(-half, y)} L{q(half, y)}")
        rib += [f"M{q(x, y + 0.6)} L{q(x, length - 0.6)}" for x in _steps(-half + 1.2, half, 1.6)]

    front = view == "front"
    nd = {"crew": 8, "v": length * 0.42, "scoop": 14, "square": 12, "turtle": 2, "shirt-collar": 7, "hood": 9, "lapel": 24,
          "off-shoulder": 3}[neckline] if front else 2.5
    if front and neckline in ("v", "lapel"):
        stroke.append(f"M{q(-neck, 0)} Q{q(-neck * 0.3, nd * 0.55)} {q(0, nd)} Q{q(neck * 0.3, nd * 0.55)} {q(neck, 0)}")
        if knit and neckline == "v":
            detail += [f"M{q(-neck - 3, 0.5)} Q{q(-neck * 0.3 - 3, nd * 0.55)} {q(-1.5, nd + 3)}", f"M{q(neck + 3, 0.5)} Q{q(neck * 0.3 + 3, nd * 0.55)} {q(1.5, nd + 3)}"]
    elif neckline == "shirt-collar":
        for f in sides:
            outline.append(f"M{_p(f(px(0, 6 if front else -1)))} L{_p(f(px(neck + 0.5, -2.5)))} L{_p(f(px(neck + 4, 9)))} L{_p(f(px(1.5, 9 if front else 4)))} Z")
        if not front:
            stroke.append(f"M{q(-neck - 3, 4)} L{q(neck + 3, 4)}")
    elif neckline == "hood":
        hw, high = neck + 5, -22 if front else -24
        close = f"Q{q(0, 12)} {q(-hw, 2)} Z" if front else "Z"
        outline.append(f"M{q(-hw, 2)} C{q(-hw - 3, high)} {q(hw + 3, high)} {q(hw, 2)} {close}")
    elif neckline == "turtle":
        outline.append(f"M{q(-neck, 0)} L{q(-neck + 0.5, -8)} L{q(neck - 0.5, -8)} L{q(neck, 0)} Z")
        rib += [f"M{q(x, -7.4)} L{q(x, -0.6)}" for x in _steps(-neck + 1.2, neck, 1.6)]
    else:
        stroke.append(f"M{q(-neck, 0)} C{q(-neck, nd * 0.8)} {q(neck, nd * 0.8)} {q(neck, 0)}")
        if knit and front and neckline == "crew":
            detail.append(f"M{q(-neck - 1.5, 0)} C{q(-neck - 1.5, nd + 2)} {q(neck + 1.5, nd + 2)} {q(neck + 1.5, 0)}")

    if front and closure not in ("none", "wrap"):
        start, band = nd if neckline in ("v", "lapel") else 0, 0.5 if closure == "zip" else 1.6 if knit else 1.8
        stroke.append(f"M{q(0, start)} L{q(0, length)}")
        detail.append(f"M{q(-band, start)} L{q(-band, length)} M{q(band, start)} L{q(band, length)}")
        if closure != "zip":
            first, last = start + 2.5, length - (rib_h + 2.5 if knit else 8)
            n = max(3, math.floor((last - first) / 9 + 0.5) + 1)
            r = _n(_r(0.75 * s))
            for i in range(n):
                bx, by = px(-band / 2 - 0.1, first + ((last - first) * i) / (n - 1))
                stroke.append(f"M{_p((bx - 0.75 * s, by))} a{r},{r} 0 1,0 {_n(_r(1.5 * s))},0 a{r},{r} 0 1,0 {_n(_r(-1.5 * s))},0")

    if not front:
        detail.append(f"M{q(0, 2.5)} L{q(0, length - rib_h)}")
        if not knit:
            detail.append(f"M{q(-shoulder_half + 1, 9)} L{q(shoulder_half - 1, 9)}")
        return out
    for side in (1, -1)[:max(0, min(p["chestPockets"], 2))]:
        detail.append(f"M{q(side * 5, armhole - 6)} L{q(side * 16, armhole - 6)} L{q(side * 16, armhole + 6)} L{q(side * 5, armhole + 6)} Z")
    if p["sidePockets"] > 0:
        style, low = p.get("pocketStyle") or ("patch" if knit else "welt"), length - rib_h - 3
        if style == "kangaroo":
            detail.append(f"M{q(-14, low)} L{q(-11, low - 18)} L{q(11, low - 18)} L{q(14, low)} Z")
            return out
        for side in (1, -1)[:min(p["sidePockets"], 2)]:
            x0, x1 = side * 5, side * min(half - 4, 20)
            if style == "patch":
                detail.append(f"M{q(x0, low - 17)} L{q(x1, low - 17)} L{q(x1, low)} L{q(x0, low)} Z")
            else:
                stroke.append(f"M{q(side * (half - 9), low - 16)} L{q(side * (half - 3), low - 2)}")
    return out


DRAW = {"bottom": _bottom, "dress": _dress, "footwear": _footwear, "bag": _bag, "accessory": _accessory}


def checked(flat) -> dict:
    """flat の項目と選択肢を確かめる。合わなければ、どの項目かを書いて断る"""
    if not isinstance(flat, dict) or flat.get("template") not in TEMPLATES:
        raise ValueError("平面図の型（flat.template）が読めません")
    for key, choices in TEMPLATES[flat["template"]].items():
        value = flat.get(key)
        if value is None and key in OPTIONAL:
            continue
        if not any(value == c and isinstance(value, bool) == isinstance(c, bool) for c in choices):
            raise ValueError(f"平面図の項目 {key} の値 {value!r} は使えません")
    return flat


def _escape(text) -> str:
    return re.sub("[&<>\"']", lambda m: {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"}[m[0]], str(text))


def color_of(garment: dict) -> str:
    """平面図を塗る色。最初の色が #RRGGBB でなければ白"""
    colors = garment.get("colors")
    color = colors[0].get("hex") if isinstance(colors, list) and colors and isinstance(colors[0], dict) else None
    return color if isinstance(color, str) and re.fullmatch("#[0-9a-fA-F]{6}", color) else "#ffffff"


def build_svg(garment: dict, view: str) -> str:
    """GarmentSpec の items の 1 つから、前か後の平面図の SVG を作る"""
    flat = checked(garment.get("flat"))
    if view not in VIEWS:
        raise ValueError(f"向き {view!r} は front か back にしてください")
    got = _top(flat, view, garment.get("measurements")) if flat["template"] == "top" else DRAW[flat["template"]](flat, view)
    label = {"front": "SIDE", "back": "TOP"}[view] if flat["template"] == "footwear" else view.upper()
    group = lambda style, paths: [f"<g {style}>", *[f'<path d="{d}"/>' for d in paths], "</g>"]   # noqa: E731
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW_W} {VIEW_H}" width="{VIEW_W}" height="{VIEW_H}" '
        f'data-garment="{_escape(garment["id"])}" data-view="{view}">',
        f'<title>{_escape(garment["name"])} - {label}</title>',
        *group(f'fill="{color_of(garment)}" fill-opacity="0.35" stroke="#111" stroke-width="2" stroke-linejoin="round"', got["outline"]),
        *group('fill="none" stroke="#111" stroke-width="1.5" stroke-linecap="round"', got["stroke"]),
        *group('fill="none" stroke="#111" stroke-width="0.6" stroke-opacity="0.7"', got["rib"]),
        *group('fill="none" stroke="#111" stroke-width="1.2" stroke-dasharray="4 3"', got["detail"]),
        f'<text x="12" y="{VIEW_H - 12}" font-family="sans-serif" font-size="12" fill="#555">{label}</text>',
        "</svg>"])


def garments(text: str) -> list[dict]:
    """GarmentSpec の JSON から、着る物の並びを読む。平面図を作れる物が 1 つも無ければ、訳を出して断る"""
    try:
        spec = json.loads(text)
    except ValueError as e:
        raise ValueError(f"JSON として読めません（{e}）") from e
    if not isinstance(spec, dict) or spec.get("schema") != SCHEMA_ID:
        raise ValueError(f"GarmentSpec の JSON ではありません（schema が {SCHEMA_ID} の物だけを読みます）")
    items = spec.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("この JSON には着る物（items）がありません")
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not isinstance(item.get("name"), str):
            raise ValueError("着る物に id か name がありません")
        checked(item.get("flat"))
    return items


if __name__ == "__main__":
    print(json.dumps([build_svg(job["garment"], job["view"]) for job in json.load(sys.stdin)]))
