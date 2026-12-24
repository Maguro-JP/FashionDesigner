"""服の線画を直す部品: ボタン・ポケットの口のような小さい形を 1 本の閉じた線で引き、途中で切れた折り目の線を 1 本につなぐ。

AtelIer の線画（atelier/ai/trace_lines.py）は、どの題材にも同じ決まりで元絵の線をなぞる。短い線と小さい輪は切れ端とみて落とすので、
シャツのボタンは鉤の形の切れ端になるか消え、ひだ・縫い目は途中で切れて点線に見えた。何が服かは部位分けで分かるので、服の中だけを
見て直す。部位分けの無い絵、服の外の線、顔の線は変えない。元絵で測れない所へは線を足さない。

AtelIer が人物の線画のたびに 1 回呼ぶ口（atelier/figure.py の trace_lines.closer）に、拡張の figure_parts から渡す。
"""
from __future__ import annotations

import math

CLOTH = (4, 5, 6, 7, 8, 16, 17)   # 部位分けの上着・スカート・ズボン・ワンピース・ベルト・かばん・マフラー（靴・帽子・眼鏡は入れない）

# 小さい形（ボタン・ポケットの口・ボタン穴）。まわりのどの向きの布よりも暗い、まとまった塊だけを拾う。折り目としわは両端が布の中へ
# 続くか薄れて消えるので、まわりを囲む布との差で見分けられる。明るい塊は布の照りと見分けられないので拾わない
SIZES = (0.006, 0.01, 0.016, 0.024)   # 拾う塊の半径の目安（短い辺の割合）
DARKER = 12.0         # まわりの布より暗いとみる差（Lab の L）
AROUND = 0.86         # まわりの 16 方向のうち、布が 8 以上明るい向きの割合の下限
EVEN = 0.45           # まわりの向きのうち差の弱い 1 割の、差の真ん中の値に対する割合の下限（ボタンは 0.50 以上、帯の端と柄の一部は 0.41 以下だった）
CLEAR = 30.0          # はっきり描かれた塊とみる差（Lab の L）。小さい物・細長い物は、これより暗い物だけを拾う
FAINT = 25.0          # 大きめの丸い塊の差の下限
ROUND = 1.7           # 縦横の比がこれより小さい物を丸い形とみる
LEFTOVER = 12         # 形の縁で切った線の残りが、これ（画素）より短ければ切れ端として除く
SLIT = 4.0            # 縦横の比がこれより大きい物は、しわの影とみて拾わない

# 切れた折り目
GAP = 0.06            # つなぐ端どうしの距離の上限（短い辺の割合）
TURN = 0.94           # 端の向きと、つなぐ向きの揃い（cos）の下限
SEEN = 0.8            # つなぐ間の点のうち、元絵に折り目（暗い谷か明るさの段）が見える割合の下限
BESIDE = 0.01         # つなぐ間に、ほかの線がこれ（短い辺の割合）より近くを走る所はつながない（輪郭のすぐ内側の線をつなぐと二重線になった）
VALLEY, STEP = 2.0, 4.0   # 折り目とみる谷の深さと、段の大きさ（Lab の L）


def _disk(r):
    import numpy as np
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + r * 0.5


def _light(reference):
    """元絵の明るさ（Lab の L）。jpg のむらを形にしないように少しだけぼかす"""
    import numpy as np
    from scipy import ndimage
    from skimage.color import rgb2lab
    return ndimage.gaussian_filter(rgb2lab(np.asarray(reference.convert("RGB")))[..., 0].astype(np.float32), 0.7)


def small_shapes(light, cloth, unit) -> list[dict]:
    """服の中の小さい形。それぞれ {"center", "size"（長い半径と短い半径）, "outline"（閉じた点の並び）}。unit は元の絵の短い辺"""
    import numpy as np
    from scipy import ndimage
    from skimage.measure import find_contours, label, regionprops

    h, w = light.shape
    found = []
    for k in sorted({max(3, round(unit * f)) for f in SIZES}):
        half = k >= 9   # 大きい塊は半分の大きさの絵で探す（塊より大きい形で埋める計算が、半径の 2 乗で重くなるため）
        source = ndimage.zoom(light, 0.5, order=1) if half else light
        filled = ndimage.grey_closing(source, footprint=_disk(round(k / 2) if half else k))
        if half:
            filled = ndimage.zoom(filled, (h / filled.shape[0], w / filled.shape[1]), order=1)
        dark = ndimage.binary_opening((filled - light > DARKER) & cloth, _disk(1))
        for whole in regionprops(label(dark)):
            if whole.equivalent_diameter_area < 4 or whole.axis_minor_length > 3 * k:
                continue
            tail = max(1, round(whole.axis_minor_length / 4))   # くっついた縫い目の細い尾を落としてから測る
            parts = regionprops(label(ndimage.binary_opening(np.pad(whole.image, 1), _disk(tail))))
            if not parts:
                continue
            p = max(parts, key=lambda q: q.area)
            a, b = p.axis_major_length / 2, p.axis_minor_length / 2
            if p.equivalent_diameter_area < 4 or 2 * b > 2.2 * k or a > SLIT * max(b, 0.5) or p.solidity < 0.8:
                continue
            solid = ndimage.binary_fill_holes(p.image)
            if solid.sum() < 0.85 * math.pi * a * b:
                continue
            if p.area < 0.5 * whole.area:   # 大きい影から切れた一部は、形ではない
                continue
            top, left = whole.bbox[0] - 1, whole.bbox[1] - 1
            (cy, cx), t = (p.centroid[0] + top, p.centroid[1] + left), p.orientation
            angle = np.linspace(0, 2 * math.pi, 16, endpoint=False)

            def ring(out):
                along, across = (a + out) * np.cos(angle), (b + out) * np.sin(angle)
                return cx + along * math.sin(t) + across * math.cos(t), cy + along * math.cos(t) - across * math.sin(t)

            x, y = ring(3)
            if not cloth[np.clip(y.round().astype(int), 0, h - 1), np.clip(x.round().astype(int), 0, w - 1)].all():
                continue
            step = ndimage.map_coordinates(light, [y, x], order=1, mode="nearest") - np.median(light[p.coords[:, 0] + top, p.coords[:, 1] + left])
            depth = float(np.median(step))
            if (step > 8).mean() < AROUND or np.percentile(step, 10) < EVEN * depth:
                continue
            if a <= ROUND * b:
                if depth < (FAINT if a >= 0.0045 * unit else CLEAR):
                    continue
            elif depth < CLEAR or b < 0.005 * unit:
                continue
            if a < 6:   # 数画素の塊の縁は画素の段なので、測った楕円で引く
                x, y = ring(0.3)
                outline = list(zip(x.tolist(), y.tolist()))
            else:
                soft = ndimage.gaussian_filter(np.pad(solid, 4).astype(np.float32), 1.2)
                edge = max(find_contours(soft, 0.5), key=len)[::2]
                outline = [(float(q[1]) + p.bbox[1] + left - 4, float(q[0]) + p.bbox[0] + top - 4) for q in edge]
            found.append({"center": (cx, cy), "size": (a, b), "outline": outline})
    kept = []
    for one in sorted(found, key=lambda o: -o["size"][0]):   # 同じ塊は、いくつもの大きさで見つかる
        if all(math.dist(one["center"], o["center"]) > o["size"][0] + 1 for o in kept):
            kept.append(one)
    return kept


def _dense(path):
    """1 画素おきの点の並び"""
    out = [tuple(path[0][:2])]
    for (x0, y0), (x1, y1) in ((p[:2], q[:2]) for p, q in zip(path, path[1:])):
        n = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0)))
        out += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(1, n + 1)]
    return out


def _plain(path) -> bool:
    """顔の印など、種類の付いた道（list を継いだ別の型）でない、ふつうの線か"""
    return type(path) in (list, tuple)


def draw_shapes(lines, major, shapes):
    """小さい形の所にある線を縁で切って除き、形の縁を 1 本の閉じた線で引く。通り抜ける縫い目は、形の外だけを残す"""
    from atelier.ai import trace_lines
    if not shapes:
        return lines, major

    def covered(q, length):
        # 切れ端は縁の外 3 画素まで除く。形よりずっと長い線（前立て・縫い目）は、形の中を通る所だけを除く（脇を走る前立てが点線に切れた）
        return any(math.dist(q, s["center"]) <= s["size"][0] + 4
                   and _off(q, s["outline"]) <= (0.0 if length > 6 * s["size"][0] else 3.0) for s in shapes)

    first, second = [], []
    for i, path in enumerate(lines):
        kept = [path]
        if _plain(path) and len(path) >= 2:
            points = _dense(path)
            hidden = [covered(q, len(points)) for q in points]
            if any(hidden):
                kept, run = [], []
                for q, gone in [*zip(points, hidden), (None, True)]:
                    if not gone:
                        run.append(q)
                        continue
                    if len(run) >= LEFTOVER or run and len(run) == len(points):
                        kept.append(run)
                    run = []
        (first if i < major else second).extend(kept)
    loops = [trace_lines.ClosePath([*s["outline"], s["outline"][0]]) for s in shapes]
    return first + second + loops, len(first)


def _off(q, outline) -> float:
    """閉じた形から点までの距離（中は 0）"""
    x, y = q
    inside, least = False, math.inf
    for (x0, y0), (x1, y1) in zip(outline, [*outline[1:], outline[0]]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            inside = not inside
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / max(dx * dx + dy * dy, 1e-9)))
        least = min(least, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return 0.0 if inside else least


def _heading(path, at_end, reach=8.0):
    """端から外へ向かう向き"""
    points = path[::-1] if at_end else path
    tip = points[0]
    back = next((q for q in points if math.dist(q[:2], tip[:2]) >= reach), points[-1])
    d = math.dist(tip[:2], back[:2])
    return ((tip[0] - back[0]) / d, (tip[1] - back[1]) / d) if d > 0 else (0.0, 0.0)


def _bridge(a, da, b, db):
    """a から da の向きに出て、b へ db の逆の向きで入る曲線"""
    k = math.dist(a, b) / 3
    p1, p2 = (a[0] + da[0] * k, a[1] + da[1] * k), (b[0] + db[0] * k, b[1] + db[1] * k)
    n = max(3, math.ceil(3 * k / 3))
    out = []
    for i in range(1, n):
        t = i / n
        c = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        out.append(tuple(c[0] * a[j] + c[1] * p1[j] + c[2] * p2[j] + c[3] * b[j] for j in (0, 1)))
    return out


def _fold_seen(light, points) -> float:
    """点の並びのうち、元絵に折り目（両脇より暗い谷か、片側だけ暗い段）が見える割合。段の暗い側が途中で入れ替わる所は数えない"""
    import numpy as np
    from scipy import ndimage
    p = np.asarray(_dense(points))
    if len(p) < 3:
        return 1.0
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    normal = np.stack([-d[:, 1], d[:, 0]], 1)
    side = np.arange(-5, 6)
    at = p[:, None, :] + normal[:, None, :] * side[None, :, None]
    v = ndimage.map_coordinates(light, [at[..., 1], at[..., 0]], order=1, mode="nearest")
    left, right, middle = v[:, :2].mean(1), v[:, -2:].mean(1), v[:, 3:8].min(1)
    valley, step = np.minimum(left, right) - middle, right - left
    way = np.sign(np.median(step))
    return float(((valley >= VALLEY) | (step * way >= STEP)).mean())


def _drawn_faint(reference, paths) -> list[bool]:
    """AtelIer が薄い灰の線に落とす道（色の境の線）か。濃い線と薄い線をつなぐと、1 本ごと薄くなって濃い折り目が消える。
    1 回ごとに元絵の全体を測るので、まとめて渡す"""
    from atelier.ai import border_lines
    strokes = [{"points": [(float(q[0]), float(q[1]), 1.0) for q in p], "width": 2.4} for p in paths]
    kept = {id(st) for st in border_lines.soften(reference, strokes, reference.size, split=False)}
    return [id(st) not in kept for st in strokes]


def join_folds(reference, light, cloth, lines, major):
    """服の中で向かい合う線の端を、間に折り目が見える所だけつなぐ"""
    import numpy as np
    from scipy.spatial import cKDTree

    h, w = light.shape
    u = min(h, w)
    inside = lambda q: cloth[min(h - 1, max(0, round(q[1]))), min(w - 1, max(0, round(q[0])))]   # noqa: E731
    paths = [list(p) if _plain(p) else p for p in lines]
    strong = [i < major for i in range(len(paths))]
    ends = [(i, at_end, tuple(paths[i][-1 if at_end else 0][:2])) for i in range(len(paths)) for at_end in (False, True)
            if _plain(paths[i]) and len(paths[i]) >= 2 and math.dist(paths[i][0][:2], paths[i][-1][:2]) > 6]
    ends = [e for e in ends if inside(e[2])]
    if len(ends) < 2:
        return lines, major
    dots, owner = [], []
    for i, p in enumerate(paths):
        q = _dense(p)
        dots += q
        owner += [i] * len(q)
    tree, owner = cKDTree(np.asarray(dots)), np.asarray(owner)
    heading = [_heading(paths[i], at_end) for i, at_end, _ in ends]
    pairs = []
    for m, n in cKDTree(np.asarray([e[2] for e in ends])).query_pairs(GAP * u):
        (i, _, a), (j, _, b) = ends[m], ends[n]
        d = math.dist(a, b)
        if i == j or d < 1:
            continue
        way = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        da, db = heading[m], heading[n]
        if da[0] * way[0] + da[1] * way[1] < TURN or -(db[0] * way[0] + db[1] * way[1]) < TURN:
            continue
        pairs.append((d, m, n))
    if not pairs:
        return lines, major
    ask = sorted({ends[k][0] for _, m, n in pairs for k in (m, n)})
    faint = dict(zip(ask, _drawn_faint(reference, [paths[i] for i in ask])))
    used, joined = set(), []
    for d, m, n in sorted(pairs):
        if m in used or n in used:
            continue
        (i, _, a), (j, _, b) = ends[m], ends[n]
        if faint[i] != faint[j]:
            continue
        between = _bridge(a, heading[m], b, heading[n])
        if not all(inside(q) for q in between) or _fold_seen(light, [a, *between, b]) < SEEN:
            continue
        blocked = False
        for q in _dense([a, *between, b]):   # 間をほかの線が横切る・並んで走る所はつながない
            if min(math.dist(q, a), math.dist(q, b)) > 3 and any(owner[k] not in (i, j) for k in tree.query_ball_point(q, BESIDE * u)):
                blocked = True
                break
        if not blocked:
            used |= {m, n}
            joined.append((m, n, between))
    if not joined:
        return lines, major
    link = {}
    for m, n, between in joined:
        link[ends[m][:2]] = (ends[n][:2], between)
        link[ends[n][:2]] = (ends[m][:2], between[::-1])
    seen, chains = set(), []
    for i in range(len(paths)):
        if i in seen:
            continue
        # つないだ並びの先頭まで戻ってから、順に足す（輪になっていれば、どこから始めてもよい）
        at, back, walked = i, False, {i}
        while (at, back) in link and link[at, back][0][0] not in walked:
            (at, end), _ = link[at, back]
            back = not end
            walked.add(at)
        whole, chain = [], []
        way = back   # この端が外を向いている（線は、反対の端へ向かって進む）
        while True:
            chain.append(at)
            whole += paths[at][::-1] if way else paths[at]
            leave = (at, not way)
            if leave not in link or link[leave][0][0] in chain:
                break
            (at, end), between = link[leave]
            whole += between
            way = end
        seen |= set(chain)
        chains.append((chain, whole))
    long = [whole for chain, whole in chains if len(chain) > 1]
    after = iter(_drawn_faint(reference, long))
    first, second = [], []
    for chain, whole in chains:
        if len(chain) > 1 and next(after) == faint[chain[0]]:
            (first if any(strong[k] for k in chain) else second).append(whole)
        else:
            for k in chain:
                (first if strong[k] else second).append(lines[k])
    return first + second, len(first)


def improve(reference, lines, major, labels):
    """人物の線画の道（lines と、主の線の数 major）の、服の所だけを直して返す"""
    import numpy as np
    from scipy import ndimage

    if labels is None or not lines:
        return lines, major
    cloth = np.isin(np.asarray(labels), CLOTH)
    if cloth.sum() < 0.01 * cloth.size:
        return lines, major
    cloth |= ndimage.binary_closing(cloth, iterations=6)   # 部位分けは、ボタンを服の穴にすることがある
    rows, columns = np.flatnonzero(cloth.any(1)), np.flatnonzero(cloth.any(0))
    light = _light(reference)
    y0, y1, x0, x1 = max(0, rows[0] - 30), rows[-1] + 30, max(0, columns[0] - 30), columns[-1] + 30
    shapes = small_shapes(light[y0:y1, x0:x1], cloth[y0:y1, x0:x1], min(light.shape))
    for one in shapes:
        one["outline"] = [(x + x0, y + y0) for x, y in one["outline"]]
        one["center"] = (one["center"][0] + x0, one["center"][1] + y0)
    joined = join_folds(reference, light, cloth, lines, major)
    both = draw_shapes(*joined, shapes)
    if both[0] is lines:
        return lines, major
    before = _blur_limit(reference, lines)
    for tried in (both, draw_shapes(lines, major, shapes), joined):
        if tried[0] is not lines and _blur_limit(reference, tried[0]) == before:
            return tried
    return lines, major


def _blur_limit(reference, lines) -> float:
    """AtelIer がこのあと「ぼけた所の線」を捨てる境目（focus_lines.sharp）。絵の全部の線の幅の真ん中の値で決まり、値は 0.5 刻みなので、
    数本つないだだけで 1 段動き、髪や背景の線まで捨てられることがある（244 本の絵で 17 本消えた）。動かさない直しだけを入れる"""
    import statistics
    from atelier.ai import focus_lines, trace_lines
    lines = [*lines, *trace_lines.missed(reference, lines)]
    known = [g[0] for g in focus_lines.widths(reference, lines) if g and g[1] >= focus_lines.FAINT]
    return max(focus_lines.SOFT, focus_lines.SOFTER * statistics.median(known)) if known else 0.0


def closer(base, reference, lines, major, boxes):
    """AtelIer の trace_lines.closer（目と口を大きくしてなぞる）のあとに、服の線を直す"""
    from atelier.ai import phase_tools
    lines, major = base(reference, lines, major, boxes)
    return improve(reference, lines, major, phase_tools.parts_known(reference))
