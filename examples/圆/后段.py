# 《圆》24–40 秒。接在 前段.py 后面：24 秒那一刻 = 前段的 render(24)，40 秒那一刻 = render(0)（片头那一张，能循环）。
# 前段的代码一个字不改：24–25 秒、37–40 秒直接调 F（engine.camera，前段已经并进去）的画面函数，
#   只在内存里临时换掉几个量（镜头、雁的路线、晨昏线），用完换回来（patch）。
# 画法照定标帧：大块平色 + 喷枪明暗 + 一边硬一边虚，一拍三。
#   24–27    镜头接着往上摇再停；稻浪一层层从下面长上来（近的先，远的后，像参考片开头的沙丘）；雁阵往左飘
#   27–29.5  满月从稻浪后面升起（半冷半暖），雁一只只压过月亮；红叶飘；秋分字幕；镜头慢慢往左跟
#   29.5–32  一片红叶往下落，镜头跟着往下摇；叶子落下的地方荡开一圈奶白的汤，汤的边是一圈红，长成碗沿，碗身往下长
#   32–35    汤圆一颗颗浮上来，热气卷着往上走；晨昏线走到 0.618；镜头慢慢推
#   35–37.5  推进中间那颗汤圆，铺满画面，变成月亮；热气散成雪片；片名淡入
#   37.5–40  月亮亏下去（影子从左边扫过来），只剩右边一道亮边，正好是片头那条弧形的晨昏线；雪枝、雪丘从画面边上进来；落定在片头那一张
# 不单独跑：由 film.py import。attach() 把本文件的段和秋分的字接到 F.SEGMENTS、F.CAPTIONS 后面，F.END = 40。片名本文件自己画（title()）。
import sys, os, math, time
import numpy as np
from PIL import Image

from engine import paint as D, fast as K, camera as F       # 画法、动画、前段已经由 film.py 并进这三个模块
import numba
numba.set_num_threads(3)

FL = np.float32

c = D.c
lerp, u01, ease, kf = K.lerp, K.u01, K.ease, K.kf
T0, T1 = 24.0, 40.0


class patch:
    """临时换掉一个模块里的几个名字，出了 with 就换回来。"""
    def __init__(s, mod, **kw): s.mod, s.kw, s.old = mod, kw, {}
    def __enter__(s):
        for k_, v in s.kw.items(): s.old[k_] = getattr(s.mod, k_); setattr(s.mod, k_, v)
        return s
    def __exit__(s, *e):
        for k_, v in s.old.items(): setattr(s.mod, k_, v)

# =====================================================================
# 一、24 秒那一刻的接口：从 F 量出来（镜头往上摇的速度、雁的位置和速度、地平线）
# =====================================================================
_PC0 = F.pond_cam
_VAT0 = F.v_at
_IF = {}

def iface():
    if not _IF:
        a = _PC0(T0); b = _PC0(T0 + 1e-3)
        _IF['c24'] = a
        _IF['dth'] = (a.th - b.th) / 1e-3                     # 24 秒时往上摇的快慢（弧度 / 秒），F 里是 0.20
        h0 = _VAT0(T0); h1 = _VAT0(T0 + 1e-3)
        _IF['h24'] = h0; _IF['hv'] = ((h1[0] - h0[0]) / 1e-3, (h1[1] - h0[1]) / 1e-3)
    return _IF

T_STOP = 1.0          # 24 秒以后用多久把往上摇停下来（匀减速）

def pond_th(t):
    I = iface(); s = min(t - T0, T_STOP)
    return I['c24'].th - I['dth'] * (s - 0.5 * s * s / T_STOP)

def pond_cam_b(t):
    """24 秒以后 F 的荷塘镜头：接着往上摇，1 秒里匀减速停下（速度在 24 秒接上）。"""
    if t <= T0: return _PC0(t)
    c0 = iface()['c24']
    return F.PondCam(c0.cx, c0.h, c0.cz, pond_th(t), c0.f, c0.sh)

def yh_b(t):
    """地平线（画面 y）：24–25 秒跟着 F 的荷塘镜头走，以后跟着我的镜头（天空那层）走。"""
    yh = pond_cam_b(min(t, T0 + T_STOP)).horizon()
    return yh - (cam_b(t)[1] - cam_b(T0 + T_STOP)[1]) * P_SKYB if t > T0 + T_STOP else yh

# =====================================================================
# 二、我的镜头（和 F.View 一样：cam=(x, y, z)，每层有自己的视差 p）
#   y 往大走 = 镜头往下摇（东西往上走）；z 往大走 = 推近。
# =====================================================================
P_SKYB = 0.42            # 天空那层（月亮、星星）：往下摇时月亮要整个出画
T_DOWN = (29.30, 31.05)  # 跟着叶子往下摇
Y_DOWN = 1.62            # 往下摇多少（p=1 那层的单位）
ZB = 1.30                # 往下摇的时候顺手推近：碗占画面高一半左右
T_PUSH = (35.0, 36.15)   # 推进汤圆
Z_PUSH = 6.8             # 推到多少倍（中间那颗汤圆铺满画面）

def cam_b(t):
    s = t - T0
    # 24–25：接着 F 的往上摇，匀减速（只是我这些层的小漂移，大头在 F 的荷塘里）
    y = -0.17 * (min(s, 1.0) - 0.5 * min(s, 1.0) ** 2) if s > 0 else 0.0
    x = 0.0
    if t > 26.4: x -= 0.17 * ease(u01(t, 26.4, 29.6))                          # 慢慢往左跟雁
    if t > T_DOWN[0]:
        k = float(kf(t, [(T_DOWN[0], 0.0), (29.9, 0.16), (30.6, 0.80), (T_DOWN[1], 1.0)]))
        y += Y_DOWN * k
        x += 0.17 * ease(u01(t, 29.4, 30.9))                                    # 往下摇时横移收回来，碗落在正中
    z = 1.0 + 0.035 * ease(u01(t, 24.8, 29.0)) - 0.035 * ease(u01(t, 29.2, 30.4))
    if t > 29.9: z *= 1.0 + (ZB - 1.0) * ease(u01(t, 29.9, 31.2))               # 往下摇时推近
    if t > 31.0: z *= 1.0 + 0.045 * ease(u01(t, 31.0, 35.0))                     # 32–35 慢慢推
    if t > T_PUSH[0]:
        z *= math.exp(math.log(Z_PUSH / (ZB * 1.045)) * float(kf(t, [(T_PUSH[0], 0.0), (35.45, 0.12), (35.9, 0.72), (T_PUSH[1], 1.0)])))
    return (x, y + yfix(z), z)

BOWL_AT = (D.AR / 2 if hasattr(D, 'AR') else 7 / 6, 0.44)         # 中间那颗汤圆（那个圆）在画面上的位置（推的时候它不动）

def yfix(z):
    """推镜头时让中间那颗汤圆在画面上不动：F.View 是绕画面中心 (AR/2, 0.5) 放大的，补一个 y。只在 31 秒以后才有。"""
    return (0.5 - BOWL_AT[1]) * (1 - 1 / z) * -1 if z > 1 else 0.0

def pan_v(t):
    """镜头往下摇有多快（p=1 那层，画面高 / 秒）。摇得快时远近各层按视差多虚一点（参考片快速运镜带的虚）。"""
    if not (T_DOWN[0] < t < T_DOWN[1] + 0.05): return 0.0
    return abs(cam_b(t + 0.01)[1] - cam_b(t - 0.01)[1]) / 0.02

def V(t, p):
    return F.View(cam_b(t), p)


# =====================================================================
# 三、天：芥末黄（秋分）→ 冰蓝（汤圆），晨昏线 0.5 → 0.618
# =====================================================================
SKY_A, SKY_5 = K.sky_params(D.P4), K.sky_params(D.P5)
P5 = D.P5
MUST_LO, MUST_HI = c(204, 168, 52), c(124, 98, 16)

def xb_at(t): return lerp(0.5, D.P5['xb'], ease(u01(t, 32.0, 34.8)))

def winter_k(t): return ease(u01(t, 30.4, 33.0))                         # 夜那边的颜色、晨昏线的颜色从秋分换成汤圆那张

# 晨昏线 24–36 秒怎么走。(a, bend, py)，用法同 F.term_b（xb 另外从 xb_at(t) 来）。
#   24 秒 = F.term_b(24)（「\」15 度，微弧）→ 28.6 秒转成一道鼓起来的「地平线」：夜在下面像一座大圆丘，弧顶正好在月亮那里，
#   月亮从这道弧后面升起（下半在夜里偏冷，上半出到白天偏暖）。29.4–30.5 往下摇、推移时转回斜线，接碗那段（「\」慢慢转正一点）。
A_ARC, BEND_ARC, PY_ARC = -1.45, -0.55, 0.42
A_BOWL0, A_BOWL1, BEND_BOWL = -0.555, -0.328, -0.30
def term_au(t):
    k1 = ease(u01(t, 24.0, 28.6))
    a = lerp(F.A_24, A_ARC, k1); bend = lerp(F.BEND_24, BEND_ARC, k1); py = lerp(0.5, PY_ARC, k1)
    k2 = ease(u01(t, 29.4, 30.5))
    if k2 > 0:
        ab = lerp(A_BOWL0, A_BOWL1, ease(u01(t, 30.4, 35.2)))
        a = lerp(a, ab, k2); bend = lerp(bend, BEND_BOWL, k2); py = lerp(py, 0.5, k2)
    return (a, bend, py)

def sky_au(img, t, yh, cy, ice=False):
    """照 F.sky_b 的画法（24–25 秒 F 自己画的天和这里画的一样）。多了：冰蓝从晨昏线往右漫过去；夜那边慢慢换成汤圆那张的颜色。"""
    P = K.mixP(SKY_A, SKY_5, winter_k(t))
    P['xb'] = xb_at(t)
    v = D.Y - yh
    hi_ = D.spray(D.sstep(-0.02, -0.55, v), 0.3, 0, 0.8)
    must = D.mix(MUST_LO, MUST_HI, hi_)
    e = 3.0 if ice else -0.25                       # 芥末黄换冰蓝不再是一块方的退场，改成整个画面的大推移（wipe_at）
    d = D.split_d(P['xb'])
    if e > -0.2:
        ice = D.mix(D.P5['day'], c(150, 204, 226), 0.35 * hi_)
        dayc = D.mix(must, ice, D.spray(D.sstep(e, e - 0.55, d), 0.3, 1, 0.85))
    else:
        dayc = must
    D.CY = cy
    F.sky_soft(img, P, dayc, 0.14, 0.012)
    D.CY = 0.44
    # 星星：秋分那张的两颗慢慢换成汤圆那张的两颗；跟着天空那层走
    for i, (sx, sy, ss) in enumerate(D.P3['stars']):
        sy_ = sy + (yh - F.YH1)
        if sy_ < -0.05 or sy_ > yh - 0.03: continue
        tm = F.FR.get('term')
        nk = 1.0 if tm is None else float(D.sstep(0.02, -0.06, F.term_dist(P['xb'], *tm, X=sx, Y=sy_)))   # 线转过来以后落进白天的星星淡掉
        if nk < 0.05: continue
        tw = math.sin(2 * math.pi * t / K.STAR_PERIOD[i % 4])
        K.star(img, sx, sy_, ss * (1 + 0.2 * tw) * nk, (1 + 0.45 * tw) * nk, fine=True)
    # 汤圆那张的两颗星：在天空那层里，往下摇时从下面升上来，摇完正好在定标帧 5 的位置
    cy_ = cam_b(t)[1] - cam_b(T_DOWN[1] + 0.5)[1]
    for i, (sx, sy, ss) in enumerate(P5['stars']):
        sy_ = sy - cy_ * P_SKYB
        if sy_ > 1.05 or sy_ < -0.05: continue
        tw = math.sin(2 * math.pi * t / K.STAR_PERIOD[(i + 2) % 4])
        K.star(img, sx, sy_, ss * (1 + 0.2 * tw), 1 + 0.45 * tw, fine=True)

# =====================================================================
# 四、稻浪：一层层起伏的稻田（参考片 0:00–0:06 的沙丘）。白天那边金黄，夜那边紫；坡顶下一道软的亮，越往下越暗
# =====================================================================
#        谷底 y  起伏   视差   波长   相位  走速   几秒长出来  远(1)近(0)
RIDGES = [(0.565, 0.026, 0.55, 0.55, 0.3, 0.045, 25.05, 1.00),
          (0.618, 0.038, 0.62, 0.72, 1.7, 0.055, 24.85, 0.80),
          (0.682, 0.050, 0.72, 0.88, 4.1, 0.065, 24.65, 0.60),
          (0.752, 0.062, 0.84, 1.05, 2.6, 0.075, 24.45, 0.40),
          (0.838, 0.078, 1.00, 1.25, 5.3, 0.085, 24.25, 0.20),
          (0.945, 0.095, 1.22, 1.50, 0.9, 0.100, 24.05, 0.00)]
RIDGE_AMP = 1.8           # 起伏放大（照参考片 0:02–0:06 的大沙丘：形要大，不是一条条细带）
R_RISE = [(0.0, 0.0), (0.30, 0.80), (0.45, 1.045), (0.66, 1.0)]       # 长上来：起步快、冲过头 4.5% 再落回


def rise(t, t0):
    return float(kf(t - t0, R_RISE)) if t > t0 else 0.0

def clump_u(xw, t, R_):
    """浪顶的穗团坐标（照 F.paddy_clump）：整数部分第几团，小数部分 0–1 在这一团里的位置。慢慢往右涌。"""
    base, amp, p, lam, ph, sp, t0, far = R_
    Pw = 0.30 + 0.22 * (1 - far)
    x_ = xw - 0.03 * t
    return x_ / Pw + 0.22 * np.sin(0.9 * x_ / Pw + 1.7 * ph)

def crest(xw, t, R_, g, fringe=True):
    """坡顶：大的慢起伏（稻浪）+ 一团团圆的穗子（往右倒，团和团之间一道 V 缝）——照 F.paddy 的新画法。"""
    base, amp, p, lam, ph, sp, t0, far = R_
    th = 2 * math.pi * (xw / lam) + ph - 2 * math.pi * sp * t / lam
    y = base - RIDGE_AMP * amp * (0.5 + 0.5 * np.sin(th)) * (0.85 + 0.15 * np.sin(1.7 * th + 0.8))
    y = y + 0.010 * math.sin(2 * math.pi * t / 2.8 + ph) * (1 - far)              # 整条慢慢起伏（风吹过稻田）
    if fringe:
        u = clump_u(xw, t, R_); n = np.floor(u); fr = u - n
        pk = 0.70
        a = np.where(fr < pk, fr / pk, (1 - fr) / (1 - pk))
        arc = np.sqrt(np.clip(1 - (1 - a) ** 2, 0, 1))
        hc = (0.012 + 0.030 * (1 - far)) * (0.80 + 0.20 * np.sin(n * 2.39 + ph))
        y = y - hc * arc
    return 1.30 + (y - 1.30) * g

def moonlit(t): return ease(u01(t, 27.3, 28.8))

def dsp(xb, Xs, Ys):
    """到晨昏线的距离（画面坐标 Xs, Ys）：有 F.FR['term'] 就用 F 的新线（会斜、会弯、会转），不然用老的斜线。"""
    tm = F.FR.get('term')
    if tm is not None: return F.term_dist(xb, *tm, X=Xs, Y=Ys)
    return Xs - (xb * D.AR + D.TILT * (Ys - 0.5))

PD, PN = F.PADDY_DAY, F.PADDY_NIGHT

def ridges(img, t, near=None, alpha=1.0):
    cam = cam_b(t)
    xb = xb_at(t)
    for k_, R_ in enumerate(RIDGES):
        base, amp, p, lam, ph, sp, t0, far = R_
        g = rise(t, t0)
        if g <= 0.002: continue
        v = F.View(cam, p)
        with v:
            x0, _ = v.inv(-0.05, 0); x1, _ = v.inv(D.AR + 0.05, 0)
            xs = np.linspace(x0 - 0.1, x1 + 0.1, 1200 if far < 0.9 else 400)
            ys = crest(xs, t, R_, g)
            _, yb = v.inv(0, 1.02)
            if ys.min() > yb: continue
            fb = (RIDGES[k_ + 1][0] + 0.03) if k_ + 1 < len(RIDGES) else 1.10           # 这一层的身子到哪里（再往下喷淡）：静止时正好盖到前一层后面
            yb = min(yb, fb + 0.32)
            poly = [(float(a), float(b)) for a, b in zip(xs, ys)] + [(xs[-1], yb + 0.02), (xs[0], yb + 0.02)]
            with K.Win(x0 - 0.12, ys.min() - 0.06, x1 + 0.12, yb + 0.1) as w:
                if w.empty: continue
                im = w.of(img)
                m = K.shapes([poly])
                yt = np.interp(D.X, xs, ys)
                Hb = (0.10 + 0.10 * (1 - far))                                            # 一层身子多厚（这层的单位）
                vv = np.clip((D.Y - yt) / Hb, 0, 1.6)                                    # 0 浪顶，1 往下压到底
                # 浪面上的大笔触：从每团穗子往左下压过去（风往右吹，稻子往右倒）——照 F.paddy
                xs_ = D.X + 1.15 * (D.Y - yt)
                fs = clump_u(xs_, t, R_); fs = fs - np.floor(fs)
                Xs = D.X * v.a + v.bx; Ys = D.Y * v.a + v.by
                tg = D.ground_t(dsp(xb, Xs, Ys), 0.05)
                hz = 0.55 * far
                col = {k: D.mix(PN[k], PD[k], tg[..., None]) for k in PD}
                if hz > 0:
                    haze = D.mix(c(104, 92, 196), c(246, 214, 128), tg)
                    col = {k: D.mix(col[k], haze, hz) for k in col}
                ml = moonlit(t)
                dk = 1 - 0.75 * ease(u01(t, 29.75, 30.10))                                # 往下摇时坡下的暗收掉（不留一道棕的）
                L = K.Layer()
                L.fill(m, col['col'])
                side = D.sstep(0.30, 0.98, fs)
                L.tint(m * 0.75 * D.spray(side * D.sstep(-0.1, 0.45, vv), 0.3, 0, 0.8), col['mid'])
                D.ink(L, m, (side ** 1.8) * D.sstep(0.05, 0.60, vv) * dk, 0.90 * (1 - 0.4 * hz), 1, 0.6, col['deep'])
                D.ink(L, m, D.sstep(0.35, 1.0, vv) ** 1.3 * dk * (1 - D.sstep(1.2, 1.6, vv)), 0.85 * (1 - 0.4 * hz), 0, 0.6, col['deep'])   # 往下喷暗（大块）
                lit_k = 0.55 + 0.45 * tg + (1 - tg) * 0.35 * ml                              # 月亮升起来，夜那边的受光面也亮一点
                L.tint(m * 0.80 * D.spray(D.sstep(0.55, 0.0, fs) * D.sstep(0.50, 0.0, vv) * lit_k, 0.3, 1, 0.7), col['lit'])
                blur = 0.003 + 0.010 * (1 - far) ** 2 + 0.010 * pan_v(t) * p
                fade = D.sstep(fb + 0.30, fb - 0.02, D.Y)                              # 身子的下沿：长长地喷淡（往下摇时露出来，不留一道硬边）
                fade = 0.65 * fade + 0.35 * D.stip(fade, 0.3, 1)
                L.c *= (alpha * fade)[..., None]; L.a *= alpha * fade
                D.comp(im, L, blur, D.sstep(0.2, 0.8, vv))                               # 浪顶硬，往下虚

# ---------------- 前景的稻穗（大、虚，参考片 1:10 前景的草）----------------
#        根 x（世界） 高    往哪边垂  视差  大小  相位  虚     几秒长出来
EARS = [(0.06, 0.98, 1, 1.80, 2.00, 0.0, 0.016, 24.30),      # 左下：最近、最大、虚
        (0.50, 0.92, 1, 1.50, 1.30, 1.9, 0.002, 24.45),      # 夜那边：利的一株，穗垂向中间
        (1.78, 0.90, 1, 1.50, 1.25, 4.4, 0.002, 24.55),      # 白天那边：利的一株
        (2.30, 1.02, -1, 1.85, 2.05, 3.1, 0.018, 24.35)]     # 右下：最近、最大、虚

def ear_polys(bx, h, dr, sz, t, ph, g):
    """一株稻子（照定标帧 4 秋分的稻穗）：秆直着往上，顶上弯过去成一道长弧垂下来；谷粒是一粒粒大的长圆，
    沿着弧左右交替、尖朝外朝下（大形，一粒是一粒，不编成细辫子）；秆下面一片叶子斜着伸出去。"""
    sw = 0.035 * math.sin(2 * math.pi * t / 2.4 + ph) + 0.015 * math.sin(2 * math.pi * t / 1.3 + 2 * ph)
    base = (bx, 1.35)
    top = (bx + dr * 0.04 * sz + sw * 0.6, 1.35 - h * g)
    stalk = D.bez([base, (bx + sw * 0.15, 1.35 - h * g * 0.6), top], 24)
    gs = g ** 0.7
    arc = D.curve([top, (top[0] + dr * 0.11 * sz * gs + 0.2 * sw, top[1] - 0.055 * sz * gs),
                   (top[0] + dr * 0.23 * sz * gs + 0.6 * sw, top[1] + 0.035 * sz * gs),
                   (top[0] + dr * 0.285 * sz * gs + 1.0 * sw, top[1] + 0.20 * sz * gs),
                   (top[0] + dr * 0.27 * sz * gs + 1.4 * sw, top[1] + 0.37 * sz * gs)], 16)
    cl = np.vstack([stalk, arc[1:]])
    polys = [D.ribbon(cl, D.taper(len(cl), 0.021 * sz, 0.008 * sz))]
    # 叶子：秆的下半截长出来，斜着往外往上，梢往外垂
    lb = stalk[9]
    lf = D.bez([tuple(lb), (lb[0] - dr * 0.10 * sz + 0.5 * sw, lb[1] - 0.20 * sz), (lb[0] - dr * 0.20 * sz + sw, lb[1] - 0.17 * sz)], 24)
    polys.append(D.ribbon(lf, D.leaf_w(24, 0.030 * sz, 0.7, -0.5)))
    grains = []
    na = len(arc); n = 11
    for k_ in range(n):
        f = 0.10 + 0.90 * k_ / (n - 1)
        i = min(int(f * (na - 1)), na - 2)
        p_ = arc[i] + (arc[i + 1] - arc[i]) * (f * (na - 1) - i)
        tg_ = arc[min(i + 1, na - 1)] - arc[max(i - 1, 0)]
        a = math.atan2(tg_[1], tg_[0])
        side = 1 if k_ % 2 == 0 else -1
        L_ = (0.080 - 0.022 * f) * sz * gs; W_ = 0.42 * L_
        a2 = a + side * 0.62 * dr                                    # 尖朝外、顺着弧往下
        ox, oy = math.cos(a2) * 0.5 * L_, math.sin(a2) * 0.5 * L_     # 一头贴在秆上
        e = np.array(D.ellipse_pts(0, 0, L_ * 0.5, W_ * 0.5, n=24))
        e[:, 0] *= 1 + 0.25 * (e[:, 0] > 0)                           # 一头尖一点（谷粒，不是圆片）
        R_ = np.array([[math.cos(a2), math.sin(a2)], [-math.sin(a2), math.cos(a2)]])
        grains.append(D.poly(e @ R_ + [p_[0] + ox, p_[1] + oy]))
    if k_ == n - 1:
        e = np.array(D.ellipse_pts(0, 0, L_ * 0.42, W_ * 0.55, n=24)); a3 = a
        R_ = np.array([[math.cos(a3), math.sin(a3)], [-math.sin(a3), math.cos(a3)]])
        grains.append(D.poly(e @ R_ + [arc[-1][0] + math.cos(a3) * 0.3 * L_, arc[-1][1] + math.sin(a3) * 0.3 * L_]))   # 梢上一粒
    return polys, grains

def rice_ears(img, t):
    cam = cam_b(t); xb = xb_at(t)
    for bx, h, dr, p, sz, ph, bl, t0 in EARS:
        g = float(kf(t - t0, [(0, 0), (0.35, 0.85), (0.55, 1.03), (0.8, 1.0)])) if t > t0 else 0.0
        if g <= 0.01: continue
        v = F.View(cam, p)
        with v:
            polys, grains = ear_polys(bx, h, dr, sz, t, ph, g)
            E = np.concatenate([np.asarray(q) for q in polys + grains])
            X0, Y0 = v.pt(E[:, 0].min(), E[:, 1].min())
            if Y0 > 1.05: continue
            with K.Win(E[:, 0].min() - 0.05, E[:, 1].min() - 0.05, E[:, 0].max() + 0.05, E[:, 1].max() + 0.05) as w:
                if w.empty: continue
                im = w.of(img)
                Xs = D.X * v.a + v.bx; Ys = D.Y * v.a + v.by
                tg = D.ground_t(dsp(xb, Xs, Ys), 0.05)
                ms = K.shapes(polys); mg = K.shapes(grains)
                L = K.Layer()
                L.fill(ms, D.mix(c(150, 128, 232), c(128, 92, 18), tg))
                L.tint(ms * 0.8 * D.spray(D.rim(ms, 0.012, 0.009) * 1.4, 0.3, 0, 0.3), D.mix(c(26, 20, 44), c(84, 66, 14), tg))
                L.fill(mg, D.mix(c(190, 170, 252), c(170, 112, 18), tg))
                L.tint(mg * 0.80 * D.spray(D.rim(mg, 0.012, 0.009) * 1.5, 0.3, 0, 0.3), D.mix(c(70, 54, 130), c(92, 52, 8), tg))
                L.tint(mg * 0.85 * D.spray(D.edge(mg, D.LIGHT[0], D.LIGHT[1], 0.014, 0.010) * 1.4, 0.3, 1, 0.3), D.mix(c(236, 224, 255), c(255, 222, 110), tg))
                D.comp(im, L, bl + 0.010 * pan_v(t) * p)

# =====================================================================
# 五、月亮（秋分：半冷半暖的满月，照定标帧 4）
# =====================================================================
def moon_cy(t, yh):
    """27–28.8 秒从稻浪后面升起来：起步快、越升越慢（参考片 0:03–0:06）。没升以前停在 F 里太阳沉下去的那个高度。
    往下摇时跟着天空那层往上走、出画。"""
    if t <= T0 + T_STOP: return yh + 0.26
    y0 = yh_b(T0 + T_STOP) + 0.26
    y = float(kf(t, [(26.9, y0), (27.6, 0.52), (28.4, 0.405), (29.2, 0.385)])) if t > 26.9 else y0
    return y - (cam_b(t)[1] - cam_b(T0 + T_STOP)[1]) * P_SKYB

def draw_moon(im, xb, cool, deep, glow, cream=None):
    """照 定标帧的 draw_moon（窗口里画）。"""
    X, Y, CX, CY, R = D.X, D.Y, D.CX, D.CY, D.R
    r = np.hypot(X - CX, Y - CY)
    gd = 1 - 0.75 * D.sstep(-0.05, 0.08, D.split_d(xb))
    D.put(im, D.spray(glow * gd * np.exp(-((r - R) / 0.10) ** 2) * (r > R), 0.3, 1, 0.8), D.CREAM)
    m = D.disc(CX, CY, R)
    L = K.Layer(); L.fill(m, D.CREAM if cream is None else cream)
    u = D.moon_side()
    L.tint(m * 0.85 * D.spray(D.sstep(0.35, -1.0, u), 0.3, 0, 0.3), cool)
    L.tint(D.spray(D.rim(m, 0.07, 0.04), 0.3, 1, 0.3) * 0.8, deep)
    D.comp(im, L, 0.016, D.sstep(-0.1, -0.9, u))

def moon_au(img, t, cx, cy, xb):
    P4 = D.P4
    R = D.R
    with K.Win(cx - R - 0.32, cy - R - 0.32, cx + R + 0.32, cy + R + 0.32) as w:
        if w.empty: return
        im = w.of(img)
        ox, oy = D.CX, D.CY
        D.CX, D.CY = cx, cy
        with patch(D, Layer=K.Layer):
            draw_moon(im, xb, P4['moon_cool'], P4['moon_deep'], 0.25)
        m = D.disc(cx, cy, R); u = D.moon_side()
        tday = D.sstep(-0.03, 0.03, D.split_d(xb))
        D.put(im, m * tday * 0.85 * D.spray(D.sstep(-0.3, 0.9, u), 0.3, 1, 0.3), P4['moon_warm'])
        D.CX, D.CY = ox, oy

# =====================================================================
# 六、雁：画法用 F 的（F.geese），这里只换 24 秒以后的路线（F.v_at）
# =====================================================================
# 头雁在画面上的路线：24 秒接上 F 的位置和速度，慢慢往左飘，27–29.5 压过月亮（月亮从它们后面升起来）
GOOSE_KEYS = [(25.2, (1.60, 0.045)), (26.3, (1.48, 0.100)), (27.4, (1.28, 0.160)), (28.5, (1.05, 0.190)), (29.5, (0.84, 0.200))]
P_GOOSE = 0.55           # 往下摇时雁跟着这层往上走

def head_at(t):
    I = iface()
    if t <= T0: return _VAT0(t)
    pts = [(T0, I['h24'])] + GOOSE_KEYS
    vel = [I['hv']]
    for i in range(1, len(pts)):
        if i == len(pts) - 1:
            a, b = pts[i - 1], pts[i]
            vel.append(((b[1][0] - a[1][0]) / (b[0] - a[0]), (b[1][1] - a[1][1]) / (b[0] - a[0])))
        else:
            a, b = pts[i - 1], pts[i + 1]
            vel.append(((b[1][0] - a[1][0]) / (b[0] - a[0]), (b[1][1] - a[1][1]) / (b[0] - a[0])))
    if t >= pts[-1][0]:
        dt = t - pts[-1][0]; x, y = pts[-1][1]; vx, vy = vel[-1]
        x, y = x + vx * dt, y + vy * dt
    else:
        i = max(j for j in range(len(pts) - 1) if pts[j][0] <= t)
        (ta, pa), (tb, pb) = pts[i], pts[i + 1]
        h = tb - ta; s = (t - ta) / h
        h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
        x = h00 * pa[0] + h10 * h * vel[i][0] + h01 * pb[0] + h11 * h * vel[i + 1][0]
        y = h00 * pa[1] + h10 * h * vel[i][1] + h01 * pb[1] + h11 * h * vel[i + 1][1]
    cy0 = cam_b(T0)[1]
    return x, y - (cam_b(t)[1] - cy0) * P_GOOSE

def geese(img, t, moon=None):
    """用 F 的雁（画法、扇翅都是 F 的）。压在月亮上的雁画成暗的剪影（逆光），别的照晨昏线换色。"""
    F.FR['xb_b'] = xb_at(t)
    sd0 = D.split_d
    if moon is not None:
        mx, my, mr = moon
        def sd(xb):
            d = sd0(xb)
            inm = 1 - D.sstep(mr - 0.004, mr + 0.004, np.hypot(D.X - mx, D.Y - my))
            return d * (1 - inm) + 0.5 * inm
        D.split_d = sd
    try:
        with patch(F, v_at=head_at):
            F.geese(img, t, 0.3)
    finally:
        D.split_d = sd0

# =====================================================================
# 七、落叶（红、橙、金的枫叶），27 秒起从上面飘下来；主角那片 29.5 秒起往下落，镜头跟着
# =====================================================================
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
LEAF_COLS = [(c(236, 70, 34), c(255, 150, 90), c(120, 22, 24)), (c(240, 128, 30), c(255, 196, 96), c(140, 58, 14)),
             (c(226, 176, 40), c(252, 226, 120), c(128, 86, 14))]
#        x（世界）  27 秒的 y  视差  大小   颜色  相位  往下落的快慢  虚
LEAVES = [(1.95, -0.50, 1.00, 0.150, 0, 0.0, 0.15, 0.0),
          (0.55, -0.55, 1.60, 0.190, 1, 1.3, 0.21, 0.018),
          (1.55, -0.62, 0.75, 0.080, 2, 2.1, 0.12, 0.0),
          (2.25, -0.75, 1.35, 0.150, 0, 3.0, 0.19, 0.010),
          (0.30, -0.15, 0.85, 0.085, 2, 4.2, 0.13, 0.0),
          (1.20, -1.10, 1.10, 0.100, 1, 5.1, 0.17, 0.0)]
HERO_LEAF = 0

def leaf_poly(x, y, s, rot, flip, sq=1.0):
    """flip：叶子翻过来时横向压扁（-1..1）。sq：转完以后整片竖着压扁（平躺到汤面上）。"""
    cr, sr = math.cos(rot), math.sin(rot)
    q = [(p[0] * flip, p[1]) + tuple(p[2:]) for p in MAPLE]
    q = [(x + s * (a * cr - b * sr), y + s * (a * sr + b * cr) * sq) + tuple(rest) for a, b, *rest in q]
    return D.outline(q, 8)

LEAF_VEINS = False       # 叶脉白条去掉，靠大形（五个裂片 + 叶柄）认

def leaf_veins(x, y, s, rot, flip, sq=1.0):
    cr, sr = math.cos(rot), math.sin(rot)
    T = lambda p: (x + s * (p[0] * flip * cr - p[1] * sr), y + s * (p[0] * flip * sr + p[1] * cr) * sq)
    return [D.slit(T(a), T(b), 0.07 * s * max(abs(flip), 0.3) * (0.5 + 0.5 * sq), 0.0, False) for a, b in MAPLE_VEINS]

def leaf_state(i, t):
    """普通的落叶：一边左右荡一边往下落、翻转。返回（世界 x, y, 大小, 转角, 翻）或 None。"""
    x0, y0, p, s, ci, ph, vs, bl = LEAVES[i]
    if t < 25.4: return None
    u = t - 25.4
    y = y0 + vs * u * 1.25
    x = x0 + 0.10 * math.sin(2 * math.pi * u / 2.6 + ph) - 0.05 * u
    rot = 0.6 * math.sin(2 * math.pi * u / 2.6 + ph + 0.8) + 0.3 * ph
    flip = math.cos(2 * math.pi * u / 3.1 + ph)
    flip = math.copysign(0.42 + 0.58 * abs(flip), flip)          # 不转到侧面（侧面一张画像箭头），翻面时一张画直接换面
    return x, y, s, rot, flip

def draw_leaf(img, t, x, y, s, rot, flip, ci, blur, xb, v, a=1.0, sq=1.0, warm=0.0):
    col, lit, deep = LEAF_COLS[ci]
    poly = leaf_poly(x, y, s, rot, flip, sq)
    E = np.asarray(poly)
    pad = 0.03 + 3 * max(blur, min(0.002 + 0.012 * s, 0.006))
    with K.Win(E[:, 0].min() - pad, E[:, 1].min() - pad, E[:, 0].max() + pad, E[:, 1].max() + pad) as w:
        if w.empty: return
        im = w.of(img)
        m = K.shapes([poly])
        if LEAF_VEINS and abs(flip) > 0.25: m = m * (1 - K.shapes(leaf_veins(x, y, s, rot, flip, sq)) * 0.85)
        Xs = D.X * v.a + v.bx; Ys = D.Y * v.a + v.by
        tg = D.ground_t(dsp(xb, Xs, Ys), 0.05)
        if warm > 0: tg = tg + (1 - tg) * warm               # 主角那片：夜那边也是红的（只边上带一点紫）
        back = flip < 0                                     # 翻过来是叶背：淡一点
        L = K.Layer()
        L.fill(m, D.mix(D.mix(c(70, 46, 120), D.mix(col, lit, 0.35 if back else 0.0), tg), col, 0.0))
        L.tint(m * 0.85 * D.spray(D.rim(m, 0.25 * s * sq, 0.22 * s * sq) * 1.3, 0.3, 0, 0.3), D.mix(c(30, 22, 50), deep, tg))   # 平躺压扁时边上的暗也跟着变窄（不然整片发黑）
        L.tint(m * tg * 0.7 * D.spray(D.edge(m, D.LIGHT[0], D.LIGHT[1], 0.18 * s, 0.15 * s) * 1.3, 0.3, 1, 0.3), lit)
        if abs(flip) > 0.25:                                 # 叶脉：不是白线，是几道喷暗的软沟（深红），叶子有起伏
            vm = K.gblur(K.shapes(leaf_veins(x, y, s, rot, flip, sq)), 0.035 * s)
            L.tint(m * 0.75 * D.spray(np.clip(vm * 2.2, 0, 1), 0.3, 0, 0.5), D.mix(c(40, 28, 60), deep, tg))
        L.tint(m * 0.22 * D.spray(D.inside(m, 0.25 * s) * D.sstep(0.2, -0.6, ((D.X - x) * D.LIGHT[0] + (D.Y - y) * D.LIGHT[1]) / s), 0.3, 0, 0.6), D.mix(c(30, 22, 50), deep, tg))   # 身子里一大块喷暗（背光那半边）
        if a < 1: L.c *= a; L.a *= a
        D.comp(im, L, blur if blur else min(0.002 + 0.012 * s, 0.006), None if blur else D.away(m, 0.05 * s, 0.03 * s) * D.sstep(0.0, -0.5, ((D.X - x) * D.LIGHT[0] + (D.Y - y) * D.LIGHT[1]) / s))   # 受光那边一大半利，只有背光那一小段喷开    # 受光那边利、背光那边喷散

def leaves(img, t, near):
    xb = xb_at(t)
    cam = cam_b(t)
    for i, Lf in enumerate(LEAVES):
        if i == HERO_LEAF and t > HERO_T0: continue
        x0, y0, p, s, ci, ph, vs, bl = Lf
        if (p > 1.2) != near: continue
        st = leaf_state(i, t)
        if st is None: continue
        v = F.View(cam, p)
        with v:
            x, y, s_, rot, flip = st
            X, Y = v.pt(x, y)
            if Y < -0.2 or Y > 1.2 or X < -0.2 or X > D.AR + 0.2: continue
            draw_leaf(img, t, x, y, s_, rot, flip, ci, bl + 0.006 * pan_v(t) * p, xb, v)

# 主角那片：29.4 秒起离开飘的路线，往下落（镜头跟着），30.9 秒落到汤面正中
HERO_T0, LAND_T = 29.4, 30.875

def hero_leaf(t):
    """主角那片叶子（p=1 那层的世界坐标）：x, y, 大小, 转角, 翻, 压扁（落到汤面上时变扁）。"""
    x0, y0, p, s, ci, ph, vs, bl = LEAVES[HERO_LEAF]
    st = leaf_state(HERO_LEAF, min(t, HERO_T0))
    x, y, s_, rot, flip = st
    if t <= HERO_T0: return x, y, s_, rot, flip, 1.0
    # 落点：汤面中心（世界坐标，碗就画在那里）
    lx, ly = SOUP_C[0], SOUP_C[1] + WY
    u = u01(t, HERO_T0, LAND_T)
    # 路线定在画面上（镜头跟着它往下摇，它一直在画面中间偏下，又大又近），再反算回世界
    sx0, sy0 = V(HERO_T0, 1.0).pt(x, y)
    sx1, sy1 = V(LAND_T, 1.0).pt(lx, ly)
    sway = 0.10 * math.sin(2 * math.pi * (t - HERO_T0) / 0.95) * (1 - u) ** 0.5
    SX = lerp(sx0, sx1, ease(u)) + sway
    SY = float(kf(t, [(HERO_T0, sy0), (29.95, 0.42), (30.55, 0.46), (LAND_T, sy1)]))
    X, Y = V(t, 1.0).inv(SX, SY)
    rot_ = rot + 1.6 * ease(u) + 0.35 * math.sin(2 * math.pi * (t - HERO_T0) / 0.95 + 0.6) * (1 - u)
    flip_ = lerp(abs(flip), 1.0, ease(u01(t, LAND_T - 0.6, LAND_T)))           # 离开飘的路线时就翻成正面（不转到侧面，侧面像箭头）
    sq = lerp(1.0, 0.36, ease(u01(t, LAND_T - 0.35, LAND_T + 0.15)))         # 平躺到汤面上：竖着压扁
    if t > LAND_T:
        k_ = ease(u01(t, 31.6, 33.3))                                    # 汤圆浮上来，叶子被波纹推到前面一点，一直浮在汤面上
        X, Y = lx + 0.08 * k_, ly + 0.066 * k_
        rot_ = rot + 1.6 + 0.35 * k_ + 0.12 * math.sin(2 * math.pi * (t - LAND_T) / 2.2)
    bump = math.sin(math.pi * min(max((u - 0.3) / 0.75, 0.0), 1.0)) ** 1.2
    big = lerp(1.0, 1.15, ease(u)) + 1.7 * bump                           # 擦着镜头落下：30.3–30.9 秒又大又近，是画面主角
    return X, Y, s_ * big, rot_, flip_, sq

def draw_hero_leaf(img, t, a=1.0):
    x, y, s, rot, flip, sq = hero_leaf(t)
    v = F.View(cam_b(t), 1.0)
    with v:
        draw_leaf(img, t, x, y, s, rot, flip, LEAVES[HERO_LEAF][4], 0.0, xb_at(t), v, a, sq, 0.8)

# =====================================================================
# 八、24–29.5 秒的一张画
# =====================================================================
T_SWITCH = 25.45          # 这以前底下还看得见 F 的荷塘（调 F.scene_b）；这以后荷塘全被稻浪盖住，只画天和稻浪

def moon_pos(t):
    yh = yh_b(t)
    cx = D.CX - cam_b(t)[0] * P_SKYB
    return cx, moon_cy(t, yh)

def scene_au(t):
    F.FR.clear()
    yh = yh_b(t)
    mx, my = moon_pos(t)
    if t < T_SWITCH:
        with patch(F, pond_cam=pond_cam_b, v_at=head_at, term_b=term_au):
            img = F.scene_b(t)
        F.FR.clear()
        F.FR['term'] = term_au(t)
    else:
        F.FR['term'] = term_au(t)
        img = D.new_img()
        sky_au(img, t, yh, my)
        sink = 0.30 * ease(u01(t, T_SWITCH - 0.4, 26.9))          # F 的云：接着画，慢慢沉到稻浪后面（不是一张画突然没了）
        if sink < 0.299:
            class _H:
                def horizon(s_): return yh + sink
            F.clouds_b(img, t, _H(), xb_at(t))
    if t >= T_SWITCH and my - D.R < 1.0:
        moon_au(img, t, mx, my, xb_at(t))
    ridges(img, t)
    if t >= T_SWITCH:
        geese(img, t, (mx, my, D.R) if my - D.R < 0.9 else None)
    leaves(img, t, False)
    if t >= 25.4: draw_hero_leaf(img, t)
    leaves(img, t, True)
    rice_ears(img, t)
    return img

# =====================================================================
# 九、碗、汤、汤圆、热气（29.5–36 秒）。画法照 定标帧的 f_tangyuan，放在 p=1 那层（世界 y = 画面 y + Y_DOWN）
# =====================================================================
WY = Y_DOWN
SOUP_C = (BOWL_AT[0], 0.549)               # 汤面中心（画面，摇完以后）

def spread_at(t):
    """叶子落下以后，汤面连着红边从落点荡开：0 → 冲过头 → 1。"""
    return float(kf(t - LAND_T, [(0.0, 0.0), (0.12, 0.30), (0.42, 0.86), (0.62, 1.035), (0.85, 1.0)])) if t > LAND_T else 0.0

def body_at(t):
    """碗身往下长：0 → 1。"""
    return float(kf(t, [(31.30, 0.0), (31.62, 0.70), (31.85, 1.04), (32.05, 1.0)])) if t > 31.30 else 0.0

def bowl_geom(sp, bd):
    by = SOUP_C[1] + (P5['bowl_y'] - SOUP_C[1]) * sp + WY
    rx = P5['bowl_rx'] * sp; rr = P5['rim_ry'] * sp
    dep = max((P5['bowl_bot'] - P5['bowl_y']) * bd * sp, 1e-3)
    return BOWL_AT[0], by, rx, rr, dep

def bowl_back(img, t, sp, bd):
    """碗的影子、碗里面（后壁、汤）、后半圈碗沿。返回前壁要用的东西。"""
    CX, by, rx, rr, dep = bowl_geom(sp, bd)
    if rx < 0.004: return None
    with K.Win(CX - rx - 0.45, by - rr - 0.1, CX + rx + 0.45, by + dep + 0.15) as w:
        if w.empty: return None
        im = w.of(img)
        if bd > 0:
            sy, shw, sth, sa = P5['shadow']
            D.put(im, bd * sa * D.spray(np.exp(-(((D.X - CX - 0.06) / shw) ** 2 + ((D.Y - (sy + WY - (1 - bd) * 0.2)) / sth) ** 2)), 0.3, 0, 0.6), D.INK)
        ys = np.linspace(0, 1, 70)
        hw = rx * np.clip(1 - ys ** 2.3, 0, 1) ** 0.5
        body = [(CX + hw[i], by + dep * ys[i]) for i in range(70)] + [(CX - hw[i], by + dep * ys[i]) for i in range(69, -1, -1)]
        rim_e = D.ellipse_pts(CX, by, rx, rr, n=180)
        m_outer = K.shapes([body, rim_e])
        m_open = K.shapes([D.ellipse_pts(CX, by, rx * 0.962, rr * 0.90, n=180)])
        m_wall = np.clip(m_outer - m_open, 0, 1)
        ms = K.shapes([D.ellipse_pts(CX, by + 0.014 * sp, rx * 0.915, rr * 0.80, n=180)])
        L = K.Layer()
        L.fill(m_open, P5['bowl_inner'])
        D.ink(L, m_open, D.sstep(0.25, -0.75, (D.X - CX) / rx) + 0.5 * D.sstep(by - 0.2 * rr, by - rr, D.Y), 0.9)
        L.fill(ms, P5['soup'])
        L.tint(ms * 0.8 * D.spray(D.sstep(0.15, -0.85, (D.X - CX) / rx + 0.5 * (D.Y - by) / rr), 0.3, 0, 0.3), P5['soup_deep'])
        D.ink(L, ms, D.sstep(-0.55, -1.05, (D.X - CX) / rx) * 0.8, 0.7, 1)
        # 汤面上一圈圈的波纹（叶子落下、汤圆浮上来时荡开）
        rings = np.zeros(D.X.shape, FL)
        for t0, ox, amp in RIPPLE_T:
            u = (t - t0) / 1.3
            if not (0 < u < 1): continue
            ex = (D.X - CX - ox * rx) / (rx * 0.915); ey = (D.Y - by - 0.014 * sp) / (rr * 0.80)
            dd = np.sqrt(ex * ex + ey * ey)
            R_ = 0.08 + 0.85 * (1 - (1 - u) ** 2)
            rings += amp * (1 - u) ** 1.2 * (np.exp(-((dd - R_) / 0.035) ** 2) + 0.5 * np.exp(-((dd - 0.62 * R_) / 0.03) ** 2) * (u > 0.2))
        L.tint(ms * np.clip(rings, 0, 1) * 0.55, c(255, 246, 222))
        back = m_wall * D.sstep(by + 0.7 / D.H, by - 0.7 / D.H, D.Y)
        L.fill(back, P5['bowl'])
        L.tint(back * 0.75 * D.spray(D.sstep(-0.2, 0.7, (D.X - CX) / rx), 0.3, 1, 0.3), P5['bowl_light'])
        D.ink(L, back, D.sstep(-0.3, -0.95, (D.X - CX) / rx), 0.9)
        D.comp(im, L)
    return (CX, by, rx, rr, dep, body, rim_e)

RIPPLE_T = [(30.875, 0.0, 1.0), (31.25, 0.0, 0.7), (32.05, 0.42, 0.8), (32.55, -0.44, 0.8), (33.05, 0.0, 1.0), (33.6, 0.0, 0.6)]

def bowl_front(img, G):
    CX, by, rx, rr, dep, body, rim_e = G
    with K.Win(CX - rx - 0.10, by - rr - 0.08, CX + rx + 0.10, by + dep + 0.10) as w:
        if w.empty: return
        im = w.of(img)
        m_outer = K.shapes([body, rim_e])
        m_open = K.shapes([D.ellipse_pts(CX, by, rx * 0.962, rr * 0.90, n=180)])
        m_wall = np.clip(m_outer - m_open, 0, 1) * D.sstep(by - 0.7 / D.H, by + 0.7 / D.H, D.Y)
        L = K.Layer()
        L.fill(m_wall, P5['bowl'])
        sx = (D.X - CX) / rx; sy_ = (D.Y - by) / max(dep, 0.05)
        D.ink(L, m_wall, D.sstep(0.30, -0.75, sx - 0.55 * sy_ + 0.15), 0.93, 0, 0.3)
        D.ink(L, m_wall, D.sstep(0.55, 1.02, sy_) * 0.9 + D.rim(m_outer, 0.05, 0.035) * 1.2, 0.9, 1)
        L.tint(m_wall * 0.85 * D.spray(np.exp(-(((sx - 0.62) / 0.22) ** 2 + ((sy_ - 0.36) / 0.30) ** 2)), 0.3, 1, 0.35), P5['bowl_light'])
        # 碗沿那道细亮条去掉（像矢量图标）；受光那边一大团喷亮，背光那边喷暗、边虚开
        L.tint(m_wall * 0.55 * D.spray(np.exp(-(((sx - 0.45) / 0.45) ** 2 + ((sy_ - 0.10) / 0.35) ** 2)), 0.3, 1, 0.6), P5['bowl_light'])
        D.comp(im, L, 0.024, D.sstep(-0.25, -0.95, sx) * D.sstep(0.1, 0.6, sy_))

# 汤圆：中间那颗就是那个圆（定标帧 5 的位置、大小）；两边两颗小的先浮上来
#        x（离中心）  水线 y   半径   几秒冒出来
TANG = [(0.315, 0.548, 0.078, 32.05), (-0.330, 0.548, 0.072, 32.55), (0.0, P5['water'], D.R, 33.05)]

def tang_state(i, t):
    """汤圆浮上来：先在汤面顶起一个包，再冒出来、往上一冲、落回、轻轻浮着。返回圆心 y（离水线多高，半径的倍数）。"""
    ox, wl, r, t0 = TANG[i]
    if t <= t0: return None
    hgt = float(kf(t - t0, [(0, -1.0), (0.30, 0.10), (0.55, 0.92), (0.75, 0.70), (1.0, 0.80)]))
    if i == 2:
        hgt = float(kf(t - t0, [(0, -1.0), (0.35, -0.30), (0.75, 0.66), (1.0, 0.58), (1.3, 0.60)]))
    bob = 0.03 * math.sin(2 * math.pi * (t - t0 - 1.0) / 1.7) * ease(u01(t, t0 + 1.0, t0 + 1.6))
    return hgt + bob

def tangyuan(img, t, i, shade_k=0.0):
    """一颗汤圆，水线以下藏在汤里（水线那一圈喷一点汤色）。shade_k：0 汤圆的颜色，1 月亮的颜色（推进以后变成月亮）。"""
    ox, wl, r, t0 = TANG[i]
    h = tang_state(i, t)
    if h is None: return
    cx = BOWL_AT[0] + ox; wly = wl + WY
    cy = wly - h * r
    if i == 2:
        # 中间那颗：落定时圆心正好在 定标帧 5 的位置（0.44）
        cy = lerp(wly + r, D.CY + WY, (h + 1.0) / 1.60)
    with K.Win(cx - r - 0.12, cy - r - 0.12, cx + r + 0.12, wly + 0.08) as w:
        if w.empty: return
        im = w.of(img)
        m = D.disc(cx, cy, r)
        u = ((D.X - cx) * D.LIGHT[0] + (D.Y - cy) * D.LIGHT[1]) / r
        wl_ = wly + 0.034 * (r / D.R) * np.sqrt(np.clip(1 - ((D.X - cx) / r) ** 2, 0, 1))
        rr_ = np.hypot(D.X - cx, D.Y - cy)
        L = K.Layer()
        L.fill(0.8 * D.spray(np.exp(-(np.maximum(rr_ - r, 0) / (0.035 * r / D.R)) ** 2) * D.sstep(-0.03, 0.03, D.Y - wly) * D.sstep(wly + 0.05 * r / D.R, wly, D.Y), 0.3, 0, 0.3), P5['soup_deep'])
        D.comp(im, L)
        L = K.Layer()
        L.fill(m, D.CREAM)
        L.tint(m * 0.85 * D.spray(D.sstep(0.30, -0.95, u), 0.3, 0, 0.3), P5['tang_shadow'])
        L.tint(D.spray(D.rim(m, 0.12 * r / D.R, 0.07 * r / D.R), 0.3, 1, 0.5) * 0.7, P5['soup_deep'])     # 背光的边喷宽、喷软
        under = D.sstep(-0.014 * r / D.R, 0.030 * r / D.R, D.Y - wl_)
        if i == 2 and h > 0.5:
            L.tint(m * 0.82 * D.spray(under, 0.3, 1, 0.3), P5['soup'])          # 落定以后和定标帧一样：下面一小截被汤的颜色盖住
            keep = 1 - D.sstep(0.06 * r / D.R, 0.075 * r / D.R, D.Y - wl_)
        else:
            L.tint(m * 0.82 * D.spray(under, 0.3, 1, 0.3), P5['soup'])
            keep = 1 - D.sstep(0.0, 0.012 * r / D.R, D.Y - wl_)              # 浮上来的时候：水线以下藏在汤里
        L.c *= keep[..., None]; L.a *= keep
        D.comp(im, L, 0.030 * r / D.R, D.sstep(0.05, -0.85, u) * D.sstep(wly, wly - 0.08 * r / D.R, D.Y))     # 受光那边利，背光那边喷散

# ---------------- 热气：几股软的带子，从汤面升起来，弯一个接一个往上走（参考片 1:00–1:05）----------------
#         根 x（离中心）  几秒冒出来  往哪边偏  宽     摆幅   相位
STEAMS = [(-0.20, 32.15, -0.55, 0.150, 0.110, 0.0), (0.24, 32.60, 0.45, 0.125, 0.100, 2.1),
          (0.03, 33.35, 1.25, 0.100, 0.060, 4.0)]          # 热气大、卷，第三股斜着横过画面（参考片 1:00–1:05）
STEAM_V = 0.30           # 热气往上走的速度（画面高 / 秒）

def steam_line(j, t):
    """第 j 股热气的中线和宽（p=1 那层的世界坐标）。头往上长，弯顺着往上走。"""
    ox, t0, lean, w0, amp, ph = STEAMS[j]
    if t <= t0: return None
    L_ = min(STEAM_V * (t - t0) * (1.0 + 0.8 * ease(u01(t - t0, 0, 1.5))), 1.70)
    n = 40
    sv = np.linspace(0, 1, n) * L_
    rx, ry = BOWL_AT[0] + ox, P5['water'] + WY + 0.005
    y = ry - sv
    q = sv / 0.95
    x = rx + lean * q ** 1.5 + (amp + 0.10 * q) * np.sin(2 * math.pi * (sv / 0.85 - 0.42 * (t - t0)) + ph) * np.clip(sv / 0.15, 0, 1)
    w = w0 * (0.55 + 0.9 * np.clip(sv / 0.5, 0, 1.6)) * np.clip((L_ - sv) / 0.15, 0.15, 1) ** 0.7     # 头上收尖
    return np.stack([x, y], 1), w

def plume(img, cl, w, soft, a, root_y=None, brk=0.0, seed=0):
    """一股热气：朝光那侧利，背光那侧化开，边上是喷点（照 定标帧的 plume）。brk：散成一片片雪（0–1）。"""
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
                br = lerp(w[k_] * 0.62, w[k_] * 0.30 * rs.uniform(0.5, 1.0), brk)
                blobs = np.maximum(blobs, D.disc(bx, by_, br, 0.004 + 0.004 * brk))
            al = lerp(al, blobs * (1 - 0.4 * brk), min(1.0, brk * 1.6))
        L = K.Layer()
        L.fill(a * (0.25 * al + 0.75 * D.spray(al, 0.3, 1, 0.2)), D.CREAM)
        L.tint(0.30 * (1 - brk) * D.spray(D.rim(m, 0.06, 0.04) * 1.2, 0.3, 0, 0.6), P5['steam_shadow'])      # 不是一道细边，是一片软影
        D.comp(im, L)

def steams(img, t, brk=0.0, a=1.0):
    for j in range(len(STEAMS)):
        r = steam_line(j, t)
        if r is None: continue
        cl, w = r
        plume(img, cl, w, 0.034, P5['steam']['a'] * a * ease(u01(t, STEAMS[j][1], STEAMS[j][1] + 0.3)),
              P5['water'] + WY, brk, 11 + j)

# 往下摇的时候一起落的几片叶子（远近不同，往上走得快慢不同，摇的时候看得出纵深）
#           x（世界）  几秒在画面正中  视差  大小   颜色  相位  虚
PAN_LEAVES = [(0.40, 30.62, 2.10, 0.360, 1, 0.5, 0.020), (2.05, 30.20, 1.75, 0.260, 0, 2.6, 0.014), (1.92, 30.50, 1.45, 0.135, 2, 2.0, 0.010),
              (1.52, 30.00, 0.70, 0.070, 0, 1.1, 0.0), (0.82, 30.75, 0.80, 0.075, 1, 3.3, 0.0), (2.15, 29.85, 0.62, 0.055, 2, 4.4, 0.0)]

def pan_leaves(img, t, near):
    cam = cam_b(t); xb = xb_at(t)
    for x0, tm, p, s_, ci, ph, bl in PAN_LEAVES:
        if (p > 1.2) != near or abs(t - tm) > 1.6: continue
        v = F.View(cam, p)
        u = t - tm
        y = cam_b(tm)[1] * p + 0.5 + 0.10 * u
        x = x0 + 0.08 * math.sin(2 * math.pi * u / 1.9 + ph)
        rot = 0.7 * math.sin(2 * math.pi * u / 1.9 + ph + 0.9) + ph
        fl = math.cos(2 * math.pi * u / 2.3 + ph); fl = math.copysign(0.42 + 0.58 * abs(fl), fl)
        with v:
            X, Y = v.pt(x, y)
            if Y < -0.3 or Y > 1.3: continue
            al = 1 - ease(u01(abs(u), 1.0, 1.55))                       # 摇停以后远处这几片慢慢淡掉（不是一张画突然没了）
            if al > 0.01: draw_leaf(img, t, x, y, s_, rot, fl, ci, bl + 0.004 * pan_v(t) * p, xb, v, al, 1.0, 0.5)

# =====================================================================
# 十、29.5–36.15 秒的一张画：往下摇 → 汤和碗 → 汤圆 → 推进
# =====================================================================
def wipe_at(t):
    """秋分 → 汤圆的大推移：新的底色从画面下面往上推（镜头往下摇，像沉到稻田下面），前沿是一道带喷点的软边，斜一点、中间鼓一点。
    返回前沿的位置（画面 y）；None 表示还没开始，-1 表示推完了。"""
    if t < 29.80: return None
    if t > 30.55: return -1
    return float(kf(t, [(29.80, 1.30), (30.05, 0.95), (30.30, 0.20), (30.55, -0.55)]))      # 比稻浪的底边先一步往上推（不露出稻浪下面那道棕的）

def wipe_mask(f):
    X, Y = D.X, D.Y
    u = Y + 0.16 * (X - D.AR / 2) - 0.10 * ((X - D.AR / 2) / (D.AR / 2)) ** 2     # 斜一点，中间鼓出去
    s_ = D.sstep(f - 0.22, f + 0.22, u)              # 前沿以下是新的
    return 0.35 * s_ + 0.65 * D.stip(s_, 0.3, 1)

DARK_LOBE = c(34, 28, 40)


def bg_bowl(t, yh, cy):
    with patch(D, split_d=F.term_split(term_au(t))):
        return _bg_bowl(t, yh, cy)

def _bg_bowl(t, yh, cy):
    """汤圆那段的底色：夜 / 冰蓝两半（晨昏线 0.5 → 0.618）+ 大的渐变：白天那边上深下浅；碗后面一团暖光；右下角一团喷暗慢慢压进来。"""
    img = D.new_img()
    sky_au(img, t, yh, cy, ice=True)
    X, Y = D.X, D.Y
    d = D.split_d(xb_at(t))
    tg = D.sstep(-0.02, 0.06, d)
    D.put(img, 0.80 * tg * D.spray(D.sstep(0.70, -0.10, Y), 0.3, 0, 0.8), c(40, 120, 222))           # 白天那边：上面深蓝，往下化成冰蓝
    gy = 0.60 - 0.04 * math.sin(2 * math.pi * t / 4.25)
    g = np.exp(-(((X - BOWL_AT[0]) / 0.78) ** 2 + ((Y - gy) / 0.42) ** 2))                     # 碗后面的暖光（慢慢呼吸）
    D.put(img, D.spray(g * (0.10 + 0.80 * tg), 0.3, 1, 0.8), c(255, 150, 70))           # 夜那边只透一点
    D.put(img, D.spray(g ** 2.5 * (0.06 + 0.59 * tg), 0.3, 1, 0.8), c(255, 236, 196))
    k = ease(u01(t, 30.6, 34.5))
    lob = D.sstep(-0.05, 0.40, (X - (2.55 - 0.30 * k)) * 0.75 + (Y - 0.62) * 0.66)            # 右下角一团喷暗（参考片 1:00 右下的暗）
    D.put(img, 0.95 * D.spray(lob, 0.3, 0, 0.9), DARK_LOBE)
    lob2 = D.sstep(-0.05, 0.45, -(X - (-0.20 + 0.18 * k)) * 0.8 - (Y - 0.15) * 0.5)            # 左上角一团，压暗夜那边
    D.put(img, 0.8 * D.spray(lob2, 0.3, 0, 0.9), c(24, 20, 30))
    # 暗部多一点——画面四角喷暗（亮的地方不动）
    vg = D.sstep(0.55, 1.25, np.hypot((X - D.AR / 2) / (D.AR / 2), (Y - 0.55) / 0.62))
    D.put(img, 0.38 * D.spray(vg, 0.3, 0, 0.9), c(22, 18, 28))           # 套了 F.grade 以后减轻（原来 0.55）
    return img

# 第一批小雪：32 秒起稀稀地飘（给后面回到冬夜铺垫）。x、32 秒时的 y、半径、视差、虚、往下的速度
SNOW_B = [(0.25, -0.05, 0.010, 1.0, 0.0, 0.075), (0.62, -0.40, 0.007, 0.8, 0.0, 0.060), (1.95, -0.20, 0.009, 1.0, 0.0, 0.070),
          (2.20, -0.55, 0.006, 0.8, 0.0, 0.055), (1.45, -0.70, 0.008, 0.9, 0.0, 0.065), (0.08, -0.90, 0.028, 1.8, 0.016, 0.11),
          (2.25, -1.10, 0.034, 2.0, 0.020, 0.12), (0.95, -1.00, 0.006, 0.8, 0.0, 0.060), (1.75, -1.30, 0.007, 0.9, 0.0, 0.065)]

def snow_b(img, t):
    if t < 32.0: return
    a = ease(u01(t, 32.0, 32.6))
    for i, (x0, y0, r, p, bl, vs) in enumerate(SNOW_B):
        y = y0 + vs * (t - 32.0) * (1 + 0.4 * p)
        x = x0 + 0.03 * math.sin(2 * math.pi * (t - 32.0) / (2.6 + 0.3 * i) + i)
        if y < -0.1 or y > 1.1: continue
        with K.Win(x - r - 3 * bl - 0.01, y - r - 3 * bl - 0.01, x + r + 3 * bl + 0.01, y + r + 3 * bl + 0.01) as w:
            if w.empty: continue
            im = w.of(img)
            L = K.Layer()
            m = D.disc(x, y, r, 0.8 / D.H)
            L.fill(m, D.CREAM)
            L.c *= 0.9 * a; L.a *= 0.9 * a
            D.comp(im, L, bl)

def scene_bowl(t):
    F.FR.clear()
    F.FR['term'] = term_au(t)
    cam = cam_b(t)
    yh = yh_b(t)
    mx, my = moon_pos(t)
    cy = lerp(my, D.CY, ease(u01(t, 30.6, 31.8)))
    f = wipe_at(t)
    if f == -1:
        img = bg_bowl(t, yh, cy)
    else:
        img = D.new_img()
        sky_au(img, t, yh, cy)
        if my + D.R > -0.05:
            moon_au(img, t, mx, my, xb_at(t))
        ridges(img, t)
        geese(img, t, (mx, my, D.R) if my + D.R > 0 else None)
        leaves(img, t, False)
        if f is not None:
            W = wipe_mask(f)[..., None]
            img[:] = img * (1 - W) + bg_bowl(t, yh, cy) * W
    pan_leaves(img, t, False)
    sp, bd = spread_at(t), body_at(t)
    with F.View(cam, 1.0):
        G = bowl_back(img, t, sp, bd) if sp > 0 else None
        steams(img, t, brk_at(t))                  # 热气从小汤圆后面走（小汤圆本身是实的）
        for i in (0, 1):
            tangyuan(img, t, i)
        tangyuan(img, t, 2)
        if t > HERO_T0:
            x, y, s_, rot, flip, sq = hero_leaf(t)
            v = F.View(cam, 1.0)
            draw_leaf(img, t, x, y, s_, rot, flip, LEAVES[HERO_LEAF][4], 0.0, xb_at(t), v, 1.0, sq, 0.8)     # 叶子一直浮在汤面上
        if G is not None and bd > 0: bowl_front(img, G)
    if f != -1:
        leaves(img, t, True)
        rice_ears(img, t)
    pan_leaves(img, t, True)
    snow_b(img, t)
    return img

def brk_at(t): return ease(u01(t, 35.35, 36.3))

# =====================================================================
# 十一、36.15–40 秒：铺满画面的汤圆就是月亮 → 拉远、月亮亏下去（影子从左边扫过来）→ 落定在片头那一张
#   底下直接调 F.scene(t - 40)（t - 40 是负的，雪照样往下落；第 39 秒第一颗红果冒出来），只临时换掉：
#   F.cam_at（负的时间：从推近、偏上的地方拉远、往下摇，40 秒落定，速度是 0）、F.draw_circle（换成这里的月亮）。
#   月亮最后亏成「新月」：整个暗下去，正好是片头那一大块夜（晨昏线那条弧就是它右边的亮边）。
# =====================================================================
T_END0 = T_PUSH[1]                                  # 36.15
MOON0 = (BOWL_AT[0], BOWL_AT[1], D.R * Z_PUSH)      # 推到头时汤圆在画面上的圆（中心不动，半径 0.2×6.8）
MOON1 = (0.606, 0.802, 1.113)                       # 片头那块夜（晨昏线的弧）拟合成的圆（画面上，误差 < 0.012）

def cam_end(u):
    """F 的镜头，u = t - 40（负）：推近 → 1，偏上 → -0.30（往下摇），40 秒落定。"""
    z = float(kf(u, [(-3.85, 2.30), (-2.7, 1.55), (-1.3, 1.07), (0.0, 1.0)]))
    y = float(kf(u, [(-3.85, -0.66), (-2.2, -0.42), (0.0, -0.30)]))
    x = float(kf(u, [(-3.85, 0.10), (0.0, 0.0)]))
    return (x, y, z)

def moon_geom(t):
    k = float(kf(t, [(T_END0 - 0.15, 0.0), (36.7, 0.36), (38.0, 0.84), (39.0, 1.0)]))
    cx = lerp(MOON0[0], MOON1[0], k); cy = lerp(MOON0[1], MOON1[1], k); R = lerp(MOON0[2], MOON1[2], k)
    return cx, cy, R

def phase_at(t):
    """月相：0 满月，1 只剩右边一道细边（新月）。影子从左边扫过来。"""
    return float(kf(t, [(36.05, 0.0), (36.5, 0.13), (37.2, 0.40), (38.3, 0.80), (39.1, 0.965), (39.7, 1.0)])) if t > 36.05 else 0.0

LIT_A = (math.cos(0.30), math.sin(0.30))            # 光从右边偏下来（和片头雪枝的光一个方向）

def moon_end(img, t):
    """画在 F 的天空后面、雪丘前面（换掉 F.draw_circle）。"""
    A = 1 - ease(u01(t, 39.15, 39.85))              # 最后淡掉，剩下 F 自己的那块夜
    if A <= 0.002: return
    cx, cy, R = moon_geom(t)
    k = phase_at(t)
    X, Y = D.X, D.Y
    xr, yr = X - cx, Y - cy
    a_ = xr * LIT_A[0] + yr * LIT_A[1]; b_ = -xr * LIT_A[1] + yr * LIT_A[0]          # 沿光的方向 / 横着
    r = np.hypot(xr, yr)
    sd = R - r                                                                   # 正：在圆里面
    w = ease(u01(t, 38.4, 39.5))
    if w > 0: sd = lerp(sd, -F.d_line(), w)                                      # 圆慢慢贴到 F 的那条弧上
    m_h = D.sstep(-0.8 / D.H, 0.8 / D.H, sd)
    m_s = D.sstep(-0.035, 0.035, sd); m_s = 0.4 * m_s + 0.6 * D.stip(m_s, 0.3, 0)
    m = None
    # 晨昏线（月相的分界）：椭圆，k=0 在最左边（全亮），k=1 贴着右边
    term = (2 * k - 1) * R * np.sqrt(np.clip(1 - (b_ / R) ** 2, 0, 1))
    dt_ = a_ - term                                                              # 正：亮的那边
    lit = D.sstep(-0.10 * R, 0.05 * R, dt_)                                      # 亮的那边利、影子那边喷开
    lit = 0.35 * lit + 0.65 * D.spray(lit, 0.3, 1, 0.55)
    m = m_s + (m_h - m_s) * np.clip(lit * 1.5, 0, 1)                       # 亮的那边边利，影子那边的外沿喷散
    # 颜色：汤圆 → 月亮；最后剩的细边换成片头晨昏线的淡紫粉
    km = ease(u01(t, 36.3, 37.6))
    u = (xr * D.LIGHT[0] + yr * D.LIGHT[1]) / R
    L = K.Layer()
    lit_c = D.CREAM
    L.fill(m * lit, lit_c)
    L.tint(m * lit * 0.85 * D.spray(D.sstep(0.30, -0.95, u), 0.3, 0, 0.3), D.mix(P5['tang_shadow'], D.P1['moon_shadow'], km))
    L.tint(m * lit * 0.5 * km * D.spray(D.sstep(0.15 * R, -0.02 * R, dt_), 0.3, 0, 0.5), D.P1['moon_deep'])   # 晨昏线旁一道冷的
    L.tint(m * lit * ease(u01(t, 38.5, 39.4)), D.P1['band'])
    # 影子那边：夜的颜色，贴着晨昏线一道钴蓝的光（照片头的夜）
    sh = m * (1 - lit)
    gl = np.exp(-(np.maximum(-dt_, 0) / (0.22 * R)) ** 1.4)
    ga = 0.55 * (1 - 0.8 * ease(u01(t, 38.0, 39.3)))                          # 快到片头时，钴蓝的光收掉，夜回到片头那种暖黑
    L.fill(sh, D.mix(D.INK, D.P1['night'], ga * D.spray(gl, 0.3, 0, 0.8)))
    L.c *= A; L.a *= A
    D.comp(img, L)
    # 亮边外面一圈软的光
    D.put(img, A * (1 - k) ** 0.5 * 0.45 * D.spray(np.exp(-(np.maximum(-sd, 0) / 0.07) ** 2) * (sd < 0) * D.sstep(-0.3 * R, 0.4 * R, a_), 0.3, 1, 0.8), D.CREAM)

TITLE = ('圆  Full Circle', 37.15, 39.15)           # 字，几秒开始淡入，几秒开始淡出（字号、位置照第一版）
TITLE_SIZE, TITLE_Y = 0.050, 0.792
_tcache = {}

def title(img, t):
    a = ease(u01(t, TITLE[1], TITLE[1] + F.CAP_IN)) * (1 - ease(u01(t, TITLE[2], TITLE[2] + F.CAP_OUT)))
    if a <= 0: return
    key = (D.H, TITLE[0])
    if key not in _tcache:
        from PIL import ImageDraw
        sz = int(TITLE_SIZE * D.H * D.SS)
        fnt = D.find_font(sz)                        # 和角落小字同一种字体（找字体的顺序见 engine/paint.py）
        im = Image.new('L', (D.W * D.SS, D.H * D.SS), 0)
        ImageDraw.Draw(im).text((D.AR / 2 * D.H * D.SS, TITLE_Y * D.H * D.SS), TITLE[0], font=fnt, fill=255, anchor='ms')
        m = np.asarray(im.resize((D.W, D.H), Image.BOX)).astype(FL) / 255
        ys, xs = np.nonzero(m > 0)
        box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
        _tcache.clear(); _tcache[key] = (box, m[box[0]:box[1], box[2]:box[3]].copy())
    (y0, y1, x0, x1), m = _tcache[key]
    D.put(img[y0:y1, x0:x1], m * 0.9 * a, D.CREAM)

_CAM0, _DC0, _MM0 = F.cam_at, F.draw_circle, F.mound_and_morph

def mm_safe(img, tt):
    """推近时片头那座大雪丘整个在画面外，动画.py 的 mound_main 碰到空窗口会出错：那时本来也画不出东西，跳过。"""
    try: _MM0(img, tt)
    except ValueError: pass
    finally: D.TILT = 0.07

def scene_end(t):
    u = t - T1
    if u >= -1e-9:
        return F.grade(F.scene(0.0))                 # 40 秒那一刻：就是片头那一张（和 F 一样过一次 grade）
    def cam_p(tt): return cam_end(tt) if tt < 0 else _CAM0(tt)
    def dc_p(img, tt):
        _DC0(img, tt)
        if tt < 0: moon_end(img, t)
    with patch(F, cam_at=cam_p, draw_circle=dc_p, mound_and_morph=mm_safe):
        img = F.scene(u)
    F.grade(img)                                     # 和 F 的段同一个位置（字前、颗粒前）
    title(img, t)
    return img


# =====================================================================
SEGMENTS_B = [(24.0, 29.5, F._graded(scene_au)), (29.5, 36.15, F._graded(scene_bowl)), (36.15, 40.0, scene_end)]   # scene_end 自己在片名前 grade
CAPTIONS_B = [(D.P4['text'], 27.4, 29.15)]
_attached = []

def attach():
    if _attached: return
    F.SEGMENTS += SEGMENTS_B
    F.CAPTIONS += CAPTIONS_B
    F.END = T1
    _attached.append(1)

def render(t, h=None, grain=True, seed=None):
    attach()
    return F.render(t, h, grain, seed)
