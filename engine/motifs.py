# 喷枪颗粒风引擎 · 现成的小画法（从《圆》film2_b.py 搬来，《水》也用过）。
#   plume：一股热气 / 雾带 / 软带子（朝光那侧利，背光那侧化开，边上是喷点；brk > 0 时散成一团团，像雪片）。
#   maple_poly / maple_veins：一片枫叶（五个宽尖裂片 + 叶柄）的轮廓和叶脉切口。
# 都要在 camera.setup(h) 以后用；在 View 里用时坐标写那一层的世界坐标。
import math
import numpy as np
from . import paint as D, fast as K

FL = np.float32
STEAM_SHADOW = D.c(176, 170, 226)       # 《圆》热气背光那侧的影子（冷）；《水》换成粉 (244,176,214)

def plume(img, cl, w, soft, a, root_y=None, brk=0.0, seed=0, shadow=None):
    """一股热气：朝光那侧利，背光那侧化开，边上是喷点。
    cl：中线（N×2 数组）；w：每个点的宽（N）；soft：背光那侧虚多少（画面高，0.026–0.034）；a：浓淡（0–1）；
    root_y：给了就从这条水平线往上淡出来（热气的根）；brk：散成一片片雪（0–1）；seed：散开时的随机种子；
    shadow：背光那侧的软影颜色（默认 STEAM_SHADOW）。"""
    shadow = STEAM_SHADOW if shadow is None else shadow
    if a <= 0.003: return
    mg = float(w.max()) / 2 + 3 * soft + 0.12 + 0.3 * brk
    with K.Win(cl[:, 0].min() - mg, cl[:, 1].min() - mg, cl[:, 0].max() + mg, cl[:, 1].max() + mg) as wn:
        if wn.empty: return
        im = wn.of(img)
        rb = D.ribbon(cl, w)
        n = len(cl)
        m = K.shapes([[rb[i], rb[i + 1], rb[2 * n - 2 - i], rb[2 * n - 1 - i]] for i in range(n - 1)])
        wv = D.away(m, 0.035, 0.02)
        al = K.gblur(m, 0.0035) * (1 - wv) + K.gblur(m, soft) * wv
        if root_y is not None:
            al = al * D.sstep(root_y + 0.005, root_y - 0.10, D.Y)
        if brk > 0:
            # 散开：带子断成一团团，团越缩越圆、越小，往外散、往下飘（变成雪片）
            rs = np.random.RandomState(seed)
            blobs = np.zeros(D.X.shape, FL)
            for k_ in range(0, n, 3):
                f = k_ / (n - 1)
                dx, dy = rs.uniform(-1, 1) * 0.10, rs.uniform(-0.3, 1) * 0.08
                bx = cl[k_, 0] + dx * brk; by_ = cl[k_, 1] + dy * brk + 0.06 * brk * brk
                br = K.lerp(w[k_] * 0.62, w[k_] * 0.30 * rs.uniform(0.5, 1.0), brk)
                blobs = np.maximum(blobs, D.disc(bx, by_, br, 0.004 + 0.004 * brk))
            al = K.lerp(al, blobs * (1 - 0.4 * brk), min(1.0, brk * 1.6))
        L = K.Layer()
        L.fill(a * (0.25 * al + 0.75 * D.spray(al, 0.3, 1, 0.2)), D.CREAM)
        L.tint(0.30 * (1 - brk) * D.spray(D.rim(m, 0.06, 0.04) * 1.2, 0.3, 0, 0.6), shadow)      # 不是一道细边，是一片软影
        D.comp(im, L)

# ---------------- 枫叶 ----------------
def maple_pts():
    """一片枫叶（自己的坐标，叶柄朝下 +y，大小约 1）：五个宽的尖裂片，中间的最长。"""
    tips = [(-90 - 125, 0.62), (-90 - 60, 0.90), (-90, 1.00), (-90 + 60, 0.90), (-90 + 125, 0.62)]
    pts = []
    P = lambda a, r: (r * math.cos(math.radians(a)), 0.10 + r * math.sin(math.radians(a)))
    for i, (a, r) in enumerate(tips):
        pts.append(P(a - 19, 0.72 * r))
        pts.append(P(a - 9, 0.86 * r) + (1,))                  # 裂片边上一个小齿（不是光溜溜的星星角）
        pts.append(P(a - 5, 0.84 * r))
        pts.append(P(a, r) + (1,))
        pts.append(P(a + 5, 0.84 * r))
        pts.append(P(a + 9, 0.86 * r) + (1,))
        pts.append(P(a + 19, 0.72 * r))
        if i + 1 < len(tips):
            pts.append(P((a + tips[i + 1][0]) / 2, 0.46) + (1,))
    # 叶柄：一根细柄伸出去（有柄才认得出是叶子，不像星星）
    pts += [(0.15, 0.34), (0.035, 0.31, 1), (0.03, 0.66), (0.012, 0.74, 1), (-0.012, 0.74, 1), (-0.022, 0.62), (-0.035, 0.31, 1), (-0.15, 0.34)]
    return pts

MAPLE = maple_pts()
MAPLE_VEINS = [((0, 0.24), (0, -0.78)), ((0, 0.20), (0.62, -0.42)), ((0, 0.20), (-0.62, -0.42)), ((0, 0.24), (0.42, 0.10)), ((0, 0.24), (-0.42, 0.10))]

def maple_poly(x, y, s, rot, flip, sq=1.0):
    """枫叶轮廓（多边形，给 shapes 用）。flip：叶子翻过来时横向压扁（-1..1）。sq：转完以后整片竖着压扁（平躺到水面上）。"""
    cr, sr = math.cos(rot), math.sin(rot)
    q = [(p[0] * flip, p[1]) + tuple(p[2:]) for p in MAPLE]
    q = [(x + s * (a * cr - b * sr), y + s * (a * sr + b * cr) * sq) + tuple(rest) for a, b, *rest in q]
    return D.outline(q, 8)

def maple_veins(x, y, s, rot, flip, sq=1.0):
    """枫叶的五道叶脉切口（多边形列表）。《圆》后来去掉了白叶脉，靠大形认；《水》拿它喷暗沟。"""
    cr, sr = math.cos(rot), math.sin(rot)
    T = lambda p: (x + s * (p[0] * flip * cr - p[1] * sr), y + s * (p[0] * flip * sr + p[1] * cr) * sq)
    return [D.slit(T(a), T(b), 0.07 * s * max(abs(flip), 0.3) * (0.5 + 0.5 * sq), 0.0, False) for a, b in MAPLE_VEINS]
