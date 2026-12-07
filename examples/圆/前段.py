# 《圆》0–24 秒：镜头会动、画面丰富。冬至雪丘 → 雪丘的背光面变成燕子（春分）→ 燕子扑过来、翅膀铺满画面变荷叶 →
#   拉远成荷塘 → 太阳落到水面、一刀切成西瓜 → 瓜籽飞成雁、稻田长起来（夏至到秋分前）。
# 不单独跑：film.py 把这份放进 engine.camera 里执行（只加名字），所以这里直接用 View、CUR、SCR、grade 这些引擎里的名字，K 是 engine.fast，D 是 engine.paint。
# 镜头 Cam（x, y, 缩放）+ 视差层 View(cam, p)：p 是视差系数，1 跟镜头走，<1 远景（动得慢），>1 前景（动得快）。
#   在 View 里画东西时，坐标都写「这一层自己的世界坐标」，View 负责换到画面上（形状、窗口、模糊、喷影的偏移都跟着换）。
# 文件最后是全片的段落表 SEGMENTS、字幕 CAPTIONS 和 render()（后段.py 往后接 24–40 秒）。

FPS = 24


FR = {}             # 这一张画的公共量：天空那层、晨昏线、春天推到哪

def to_sky():
    """现在这层（窗口里）每个像素，在天空那层的坐标。"""
    v, k = CUR, FR['skyv']
    Xs = D.X * v.a + v.bx if v else D.X; Ys = D.Y * v.a + v.by if v else D.Y
    return (Xs - k.bx) / k.a, (Ys - k.by) / k.a

def d_line(xb=None):
    """到晨昏线的距离（天空那层的单位）：负是夜，正是白天。不管画在哪一层，线在画面上都对得上。
    线不是直的：tilt 是斜，bend 是弧（片头那条线带一点弧，参考片 0:30–0:35 那种大面积软推移）。"""
    Xk, Yk = to_sky()
    v = Yk - 0.5
    return Xk - ((FR['xb'] if xb is None else xb) * D.AR + FR['tilt'] * v + FR.get('bend', 0.0) * v * v)

_split_d0 = D.split_d
def _split_d(xb):
    """动画.py 里画圆、雪丘时用的分界线：换成和天空同一条（带弧，按天空那层算）。
    13–24 秒（FR 里有 'term'）：用 term_dist 那条（画面坐标，会斜、会弯、会转）。"""
    if 'skyv' in FR: return d_line(xb)
    if 'term' in FR: return term_dist(xb, *FR['term'])
    return _split_d0(xb)
D.split_d = _split_d

# ---------------- 晨昏线（13 秒以后的走法；后段.py 也用这几个函数）----------------
# 线 = 过点 (xb·AR, py)、方向转了 a 弧度的直线，再沿线弯 bend。到线的距离：负是夜，正是白天。
#   a = 0 竖直（白天在右）；a < 0 是「\」（上头偏左、下头偏右，和 tilt > 0 一样，tilt ≈ -tan a）；a > 0 是「/」。
#   bend < 0：中间鼓向白天（片头那条大弧就是 bend < 0）。a 一路转到 -π/2 时线横过来、白天在上面。
TILT_SPR = 0.30                              # 春分那条线停在这个斜度（不转到竖直）
A_SPR = -math.atan(TILT_SPR - 0.07)          # 春分快完时（13 秒）的方向，接 line_at
A_SUM = 0.30                                 # 夏至：反过来斜（「/」），白天多
A_24 = -0.26                                 # 24 秒：转回成「\」（约 15 度），带一点弧——后段从这里接着转成鼓起来的地平线
BEND_24 = -0.12


def term_b(t):
    """13–24 秒晨昏线的方向和弧：(a, bend, py)。xb 另外从 xb_b(t) 来。
    14.4–16.0 叶子铺满画面时转过去（看不见）；拉远以后是「/」；21–24 慢慢转回「\」，24 秒停在 A_24、BEND_24。"""
    k1 = ease(u01(t, 14.4, 16.0))
    k2 = ease(u01(t, 21.0, 24.0))
    a = lerp(lerp(A_SPR, A_SUM, k1), A_24, k2)
    return (a, BEND_24 * k2, 0.5)

def term_split(term):
    """给 (a, bend, py)，回一个可以换掉 D.split_d 的函数。后段.py 里这样用：with patch(D, split_d=F.term_split(F.term_b(24.0)))。"""
    return lambda xb: term_dist(xb, *term)


def spring_k(soft=0.22):
    """春天推到了哪里：0 是冬，1 是春（一道斜的前沿从右往左扫过去，前沿硬、后面喷开）。"""
    e = FR['front']
    if e > 4: return np.zeros(D.X.shape, F)
    if e < -1.5: return np.ones(D.X.shape, F)
    Xk, Yk = to_sky()
    u = Xk - FR['fslant'] * (Yk - 0.5)
    s = D.sstep(e - 0.012, e + soft, u)
    return 0.4 * s + 0.6 * D.stip(s, 0.3, 1)

# =====================================================================
# 一（续）、雪丘变燕子：在内存里换掉 动画.py 的几个量（不改那份文件）
#   原来的毛病：5.0–5.88 秒鳍几乎不动，6.0 秒一张弹成鸟（相邻两张差 20/255）。
#   改法：① 每个点的先后换了：下面那只翅膀先从鳍的底边分出来，头和肚子最后收（中间形一直是一片利的帆/鳍，不再缩成一团）；
#         ② 变形的进度每张画都在走，6.0 前后用 4 张画（5.875–6.25）过渡成鸟。
# =====================================================================
K.DELAY = [(0, 0.16), (4, 0.06), (8, 0.0), (12, 0.10), (19, 0.12), (26, 0.04), (30, 0.0), (34, 0.20), (38, 0.20)]
K.FACET, K.DLY = K._build_morph()
_TAU_KEYS = [(5.0, 0.10), (5.5, 0.255), (5.875, 0.36), (6.25, 0.525), (6.5, 0.635), (7.4, 1.0)]

def _tau(t):
    if t <= 5.0: return 0.0
    if t >= 7.4: return 1.0
    return float(kf(t, _TAU_KEYS))

_bird_frame0, _bird_flex0 = K.bird_frame, K.bird_flex

def _bird_frame(t):
    """成形以后（6.3–7.5 秒）不再钉住：往前（头的方向）飞一点，身子起伏一下。7.5 秒速度收回 0，接下面的飞行路线。"""
    x, y, s, rot = _bird_frame0(t)
    k = ease(u01(t, 6.3, 7.5))
    fwd = 0.07 * k
    bob = 0.022 * math.sin(2 * math.pi * k) * (1 - k * 0.3)
    hx, hy = -math.cos(rot), -math.sin(rot)                  # 头朝的方向
    return (x + hx * fwd, y + hy * fwd - bob, s, rot - 0.06 * math.sin(2 * math.pi * k))

def _bird_flex(t):
    """成形以后拍两下翅膀（6.6–7.6 秒），越拍越小。"""
    a = _bird_flex0(t)
    v = t - 6.55
    if 0 < v < 1.0: a += -0.20 * math.sin(2 * math.pi * v / 0.5) * (1 - v) * ease(v / 0.12)
    return a

K.morph_tau, K.bird_frame, K.bird_flex = _tau, _bird_frame, _bird_flex

# 5–6 秒不再是一片「鳍」。每一张画要么还是好看的雪脊，要么已经是鸟：
#   5.0–5.875 雪脊像浪一样往上涌、浪头往前（往左）卷；6.0 那张翅膀从浪头上分出来；6.125 起就是鸟（接原来的走法）。
T_SPLIT = 5.875
CURL_A, CURL_LIFT = -1.20, 0.62

def _curl_k(t): return ease(u01(t, 5.0, T_SPLIT))

def ridge_curl(k):
    """雪丘背光那个面（K.FACET）像浪一样涌起、卷过来。k 0–1。越靠浪头转得越多，所以浪头是一道卷过来的弧。"""
    P = K.FACET
    yb, yc = P[:, 1].max(), P[:, 1].min()
    ic = int(P[:, 1].argmin())
    C = P[ic] + np.array([0.02, 0.55 * (yb - yc)])
    h = np.clip((yb - P[:, 1]) / (yb - yc), 0, 1)
    th = CURL_A * k * (0.25 * h ** 1.5 + 0.75 * h ** 6)
    sc = 1 + CURL_LIFT * k * h ** 2
    d = (P - C) * sc[:, None]
    ct, st_ = np.cos(th), np.sin(th)
    return C + np.stack([d[:, 0] * ct - d[:, 1] * st_, d[:, 0] * st_ + d[:, 1] * ct], 1)

def _tau2(t):
    if t <= T_SPLIT: return 0.0
    if t < 6.125: return lerp(0.0, 0.52, (t - T_SPLIT) / 0.125)
    if t < 7.4: return 0.635 + 0.365 * (1 - (1 - (t - 6.125) / 1.275) ** 2)
    return 1.0

def bird_morph2(t, shade=0.0, front=None):
    tau = _tau2(t)
    fr = K.bird_frame(t); a = K.bird_flex(t)
    src = ridge_curl(_curl_k(t))
    mo = dict(front=front, shade=shade)
    if tau <= 0:
        return dict(poly=src, cuts=[], throat=None, belly=None, frame=fr, kc=0.30 * _curl_k(t), ki=0.0, kb=0.0, mound=mo)
    g_tail = float(kf(u01(tau, 0.43, 0.84), [(0, 0.0), (0.62, 1.07), (1, 1)]))
    fin = K.tfa(K.warp(K.tail_len(K.DL, g_tail), a), fr)
    span = 1 - K.DLY.max()
    e = kf(np.clip((tau - K.DLY) / span, 0, 1), K.MOVE)
    poly = src + (fin - src) * e[:, None]
    n = len(K.SW['cuts'])
    cut_g = [ease(u01(tau, 0.58 + 0.03 * i, 0.80 + 0.03 * i)) for i in range(n)]
    throat_g = float(kf(u01(tau, 0.66, 0.84), [(0, 0), (0.7, 1.12), (1, 1)]))
    belly_g = float(kf(t - K.T_POP, [(0.125, 0.0), (0.25, 0.46), (0.375, 0.82), (0.5, 1.0)]))
    cuts, throat, belly = K.bird_parts(fr, a, cut_g, throat_g, belly_g)
    return dict(poly=poly, cuts=cuts, throat=throat, belly=belly, frame=fr,
                kc=max(0.30, ease(u01(tau, 0.0, 0.55))), ki=ease(u01(tau, 0.15, 0.70)), ki2=ease(u01(tau, 0.40, 0.80)), kb=ease(u01(tau, 0.45, 0.9)),
                mound=mo if tau < 1 else None)

K.bird_morph = bird_morph2

def bird2(img, xb, B):
    """燕子再软一点、喷枪感重一点（形不变）。朝光那边利，背光那边喷开；
    身子里一大片从朝光边往里化开的亮钴蓝；白肚子、红喉不再是硬的细条，喷上去。"""
    M = K.MOUND
    poly = np.asarray(B['poly'], float)
    x0, y0 = poly.min(0); x1, y1 = poly.max(0)
    with K.Win(x0 - 0.13, y0 - 0.13, x1 + 0.13, y1 + 0.13) as w:
        if w.empty: return
        im = w.of(img)
        m0 = K.shapes([[tuple(p) for p in poly]])
        m = m0 * (1 - K.shapes(B['cuts'])) if B['cuts'] else m0
        kc, ki = B['kc'], B['ki']
        mo = B.get('mound')
        L = K.Layer()
        x, y, s_, rot = B['frame']; k = s_ / 0.6
        if mo is not None:
            d = D.split_d(xb); tg = D.ground_t(d)
            L.fill(m, D.mix(M['night'], lerp(M['shade'], K.SW_COL['body'], F(kc)), tg))
            if kc < 1:
                sh = mo['shade']
                L.tint(m * 0.9 * (1 - kc) * D.spray(D.sstep(0.42 + sh, -0.04 + sh, d), 0.3, 0, 0.3),
                       D.mix(M['night'], lerp(M['shade_deep'], K.SW_COL['body'], F(kc)), tg))
            if mo.get('front') is not None:
                K._contact(L, m, K.shapes([mo['front']]), tg)
            K._night_rims(L, m, tg)
        else:
            L.fill(m, K.SW_COL['body'])
        lit = D.edge(m0, D.LIGHT[0], D.LIGHT[1], 0.09 * k, 0.07 * k)
        L.tint(m * 0.55 * kc * D.spray(lit * 1.3, 0.3, 1, 0.8), SW_LIT)                                   # 朝光那边一大片亮（喷枪）
        ax = D.tf([(-0.30, 0.0), (0.30, 0.0)], x, y, s_, rot)
        al = D.along(ax[0], ax[1])
        across = ((D.X - ax[0][0]) * (ax[1][1] - ax[0][1]) - (D.Y - ax[0][1]) * (ax[1][0] - ax[0][0])) / np.hypot(ax[1][0] - ax[0][0], ax[1][1] - ax[0][1]) / s_
        if ki > 0:
            D.ink(L, m, D.rim(m0, 0.060 * k, 0.050 * k) * 1.5, 0.97 * ki, 1, 0.5)             # 背光的那半喷暖黑（更宽、更软）
            D.ink(L, m, np.exp(-(across / 0.10) ** 2) * D.sstep(-0.1, 0.25, al) * 0.80, 0.85 * B.get('ki2', ki), 0, 0.5)
        if B.get('belly') is not None:
            mb = np.clip(K.gblur(K.shapes([B['belly']]), 0.0032 * k) * 1.25, 0, 1) * m           # 白肚子：喷上去的，边是软的
            L.tint(mb * D.spray(mb, 0.3, 1, 0.6), K.SW_COL['belly'])
            D.ink(L, mb, D.sstep(0.20, 0.95, al), 0.8, 1, 0.5, col=K.SW_COL['belly_shade'])
        if B.get('throat') is not None:
            mt = np.clip(K.gblur(K.shapes([B['throat']]), 0.004 * k) * 1.3, 0, 1) * m
            L.tint(mt * D.spray(mt, 0.3, 0, 0.6), K.SW_COL['throat'])
        lx = -0.30 + 0.60 * al
        wts = np.maximum(D.sstep(1.45, 2.0, al), 0.85 * D.sstep(-0.12, -0.26, lx + 0.75 * across) * D.sstep(-0.15, -0.25, across))
        wts = np.maximum(wts * B['kb'], 0.65 * D.sstep(0.40, 0.85, D.away(m0, 0.010 * k, 0.008 * k)))      # 背光那一侧的边喷开
        D.comp(im, L, 0.007, wts)
SW_LIT = c(96, 112, 246)
K.bird = bird2

K.T_POP = 6.125          # 白肚子从 6.375 秒那张画才开始擦出来（6.25 秒那张鸟形还没稳，出白肚子像一道白缝）

def melt2(t):
    """雪退场：比 动画.py 的慢一倍、晚一张画开始，鸟飞起来以后雪才一层层压扁（主丘先，前面雪脊后）。"""
    k = [(0.0, 1.0), (0.35, 0.64), (0.65, 0.30), (0.85, 0.10), (1.0, 0.0)]
    return float(kf(t - M0, k)) if t > M0 else 1.0, float(kf(t - M1, k)) if t > M1 else 1.0

M0, M1 = 6.375, 6.5      # 雪压扁再晚半秒（鸟成形以后才压）

# =====================================================================
# 二、时间线：镜头、晨昏线、月亮
# =====================================================================
def cam_at(t):
    # 0–3 秒往下摇（从天上摇到雪丘）；3–5 慢慢推近一点；5–7.6 慢慢退回；7.6–10.5 往右横移跟燕子；10.5 以后慢慢漂；12.4 起推向燕子
    y = float(kf(t, [(0.0, -0.30), (3.0, 0.0), (20.0, 0.0)]))
    x = float(kf(t, [(0.0, 0.0), (6.3, 0.0), (7.5, 0.06), (10.6, 1.12), (12.4, 1.30), (13.0, 1.40)])) if t < 12.4 else \
        1.30 + 0.20 * ((min(t, 13.0) - 12.4) / 0.6) ** 1.6
    z = float(kf(t, [(0.0, 1.0), (2.6, 1.0), (5.0, 1.035), (7.6, 1.0), (10.6, 1.0), (12.4, 1.03)])) if t < 12.4 else \
        1.03 + 0.10 * ((min(t, 13.0) - 12.4) / 0.6) ** 1.8
    if t > 13.0:                       # 13 秒以后接着推（速度接上），横移慢慢收住；燕子扑过来时背景越推越近、越虚
        v = t - 13.0
        x += 0.533 * v - 0.12 * v * v
        z += 0.30 * v + 0.28 * v * v
    return (x, y, z)

P_SKY = 0.25

def line_at(t):
    xb = lerp(0.618 + 0.11 * (1 - ease(u01(t, 0.0, 3.8))), 0.5, ease(u01(t, 5.1, 8.3)))    # 片头夜更长：线从 0.728 慢慢退到 0.618
    open_ = 1 - ease(u01(t, 0.0, 5.0))                               # 片头：线斜一点、带弧，5 秒前慢慢收直（接下面的斜扫）
    tilt = D.TILT + 0.16 * open_ + 0.55 * math.sin(math.pi * ease(u01(t, 5.1, 7.9)))      # 斜着扫过来，再转正（参考片 0:30–0:35）
    tilt += (TILT_SPR - D.TILT) * ease(u01(t, 6.4, 8.4))             # 扫过去以后慢慢转成斜的，不转到竖直
    pan = ease(u01(t, 7.6, 13.0))                                    # 春分：跟着横移，线有一点透视变化（转一点、弯一点）
    tilt -= 0.07 * pan
    bend = BEND0 * open_ - 0.10 * pan
    front = float(kf(t, FRONT_KEYS)) if t > FRONT_KEYS[0][0] else FRONT_KEYS[0][1]      # 春天的前沿（天空那层的 x）
    if t >= FRONT_KEYS[-1][0]: front = FRONT_KEYS[-1][1]
    return xb, tilt, front, bend

BEND0 = -0.55
# 春天的前沿：提前了，5.25–5.85 秒扫过雪丘（鸟成形以前），不和鸟成形、雪压扁、草坡升挤在 6.0–6.5 同一段
FRONT_KEYS = [(4.6, 2.88), (5.25, 2.45), (5.85, 1.35), (6.6, 0.45), (7.6, -0.6), (8.6, -1.6)]
def edge_soft(t):
    """晨昏线两边喷开多宽（夜那边、白天那边）。片头宽、软，5 秒以后回到定标帧的样子。"""
    k = 1 - ease(u01(t, 2.0, 5.5))
    return lerp(0.12, 0.30, k), lerp(0.010, 0.060, k)

def sky_soft(img, P, dayc, sn, sd):
    """和 film.sky 一样，只是晨昏线两边喷开的宽度可以给（sn 夜那边、sd 白天那边）。"""
    X, Y = D.X, D.Y
    d = D.split_d(P['xb'])
    r = np.hypot(X - D.CX, Y - D.CY)
    g = P['glow'] * np.exp(-(np.abs(d) / P['glow_w']) ** 1.6)
    halo = P['halo'] * np.exp(-(np.maximum(r - D.R, 0) / P['halo_w']) ** 2)
    nightc = D.mix(D.INK, P['night'], D.spray(1 - (1 - g) * (1 - halo), 0.3, 0, 0.8))
    nightc = D.mix(nightc, P['night_hi'], P['hi_a'] * D.spray(np.exp(-(np.abs(d) / P['hi_w']) ** 1.6), 0.3, 1, 0.7))
    tt = D.sstep(-sn, sd, d)
    img[:] = D.mix(nightc, dayc, D.spray(tt, 0.3, 0, 0.55))
    bw = np.where(d > 0, np.exp(-(d / max(0.009, sd * 0.6)) ** 2), np.exp(-(np.abs(d) / P['band_w']) ** 1.5))
    D.put(img, P['band_a'] * D.spray(bw, 0.3, 1, 0.15), P['band'])

def moon_y(t):
    # 2.5–5 秒从雪丘后面升起来：起步快，越升越慢（参考片 0:03–0:06）
    return float(kf(t, [(0.0, 0.99), (2.5, 0.99), (3.4, 0.70), (4.4, 0.49), (5.2, 0.44), (20, 0.44)]))

def moon_light(t):
    """月亮照亮雪丘：一层一层亮起来（远的先亮）。"""
    return ease(u01(t, 2.9, 4.0)), ease(u01(t, 3.3, 4.5)), ease(u01(t, 3.7, 4.9))

SNOW, SNOW_SH, SNOW_DEEP = D.CREAM, c(170, 206, 236), c(132, 132, 232)
RIM_N = c(132, 118, 240)
GRASS, GRASS_SH, GRASS_HI = c(122, 170, 62), c(46, 104, 66), c(186, 196, 70)
PURPLE_G, PURPLE_SH = c(62, 42, 98), c(30, 24, 46)
OLIVE, OLIVE_SH = c(150, 128, 26), c(80, 70, 20)
WILLOW, WILLOW_SH = c(176, 186, 52), c(74, 120, 44)
BARK, BARK_RIM = c(40, 30, 46), c(150, 120, 230)
BERRY, BERRY_SH = D.RED, c(120, 24, 40)
CORAL = c(252, 118, 120)

# ---------------- 天空、星星、圆 ----------------
SKY1, SKY2 = K.sky_params(D.P1), K.sky_params(D.P2)

def draw_sky(img, t):
    k = ease(u01(t, 5.2, 7.9))
    P, C = K.breathe(K.mixP(SKY1, SKY2, k), K.mixP(K.CIR1, K.CIR2, k), t)
    P['xb'] = FR['xb']
    lift = u01(t, 2.6, 4.6)                                   # 月亮没升起来时，夜里的光晕小一点、晨昏线旁的钴蓝也暗一点
    P['halo'] = P['halo'] * (0.35 + 0.65 * lift); C['glow'] = C['glow'] * (0.3 + 0.7 * lift)
    P['glow'] = P['glow'] * (0.55 + 0.45 * max(lift, k)); P['hi_a'] = P['hi_a'] * (0.5 + 0.5 * max(lift, k))
    with View(FR['cam'], P_SKY):
        # 白天的颜色：冰蓝 → 粉，前沿一道珊瑚色的光（参考片 0:30 的红边）
        sk = spring_k(0.30)
        Xk, Yk = to_sky()
        win = D.ramp(Yk, [(-0.25, c(52, 70, 150)), (0.25, c(112, 160, 212)), (0.80, c(186, 222, 234))], 1, 0.9)   # 冬天的白天：上面深、下面亮
        # 白天那块里大的渐变：贴着晨昏线下半截一团亮（天快亮那种），离线越远越深
        dd = D.split_d(FR['xb'])
        glow_ = np.exp(-((dd - 0.10) / 0.42) ** 2) * np.exp(-((Yk - 0.62) / 0.42) ** 2)
        win = D.mix(win, c(34, 46, 122), 0.75 * D.spray(D.sstep(0.15, 1.25, dd + 0.35 * (0.6 - Yk)), 0.3, 0, 0.8))
        win = D.mix(win, c(214, 232, 238), 0.55 * D.spray(glow_, 0.3, 1, 0.8))
        spr = D.ramp(Yk, [(-0.05, c(176, 216, 236)), (0.42, c(244, 170, 214)), (0.95, c(252, 150, 158))], 1, 0.85)
        dayc = D.mix(win, spr, sk)
        e = FR['front']
        if -1.5 < e < 4:
            Xk, Yk = to_sky(); u = Xk - FR['fslant'] * (Yk - 0.5)
            band = np.exp(-((u - e - 0.05) / 0.07) ** 2) * (u > e - 0.012) + 0.5 * np.exp(-((u - e - 0.20) / 0.16) ** 2)
            dayc = D.mix(dayc, CORAL, 0.75 * D.spray(np.clip(band, 0, 1), 0.3, 0, 0.5))
        D.TILT = FR['tilt']
        sky_soft(img, P, dayc, *edge_soft(t))
        stars = [tuple(lerp(np.array(a[:3]), np.array(b[:3]), k)) for a, b in zip(D.P1['stars'], D.P2['stars'])]
        stars.append((0.52, 0.10, 0.008))
        K.draw_stars(img, stars, t, fine=True)
        D.TILT = 0.07
    FR['circleP'] = (P['xb'], C)

def draw_circle(img, t):
    with View(FR['cam'], P_SKY):
        D.TILT = FR['tilt']; D.CY = moon_y(t)
        K.circle(img, *FR['circleP'])
        D.CY = 0.44; D.TILT = 0.07

# ---------------- 远处的雪丘（冬）/ 山坡（春）----------------
DUNE_A = [(-0.7, 0.745), (-0.25, 0.70), (0.25, 0.735), (0.72, 0.685), (1.20, 0.712), (1.62, 0.630), (2.00, 0.560),
          (2.32, 0.490), (2.62, 0.545), (2.95, 0.600), (3.35, 0.640), (3.85, 0.60), (4.4, 0.645)]      # 右边高起来：片头右下是一层层的雪丘，不是一个楔子
DUNE_B = [(-0.8, 0.83), (-0.3, 0.80), (0.20, 0.835), (0.62, 0.79), (1.05, 0.815), (1.50, 0.775), (1.92, 0.745),
          (2.30, 0.70), (2.72, 0.735), (3.20, 0.70), (3.70, 0.74), (4.2, 0.71), (4.7, 0.74)]

def ridge_poly(pts, bottom=1.6):
    cr = D.curve(pts, 16)
    return D.poly(np.vstack([cr, [[cr[-1][0], bottom], [cr[0][0], bottom]]]))

def dune(img, pts, p, lit_k, far):
    """一层起伏的雪丘：夜那边暖黑、只有顶上一道月光；白天那边是雪（冰蓝的背光面）。春天扫过以后，雪变成草坡（夜那边是紫的）。"""
    v = View(FR['cam'], p)
    with v:
        xs = [q[0] for q in pts]
        with K.Win(min(xs), min(q[1] for q in pts) - 0.08, max(xs), 1.2) as w:
            if w.empty: return
            im = w.of(img)
            m = K.shapes([ridge_poly(pts)])
            d = d_line(); tg = D.ground_t(d); g = spring_k()
            cr = D.curve(pts, 16); dy = D.Y - np.interp(D.X, cr[:, 0], cr[:, 1])      # 离坡顶多深
            sheen = np.exp(-((dy - 0.028) / 0.040) ** 2)                               # 坡顶下面一道软的光（参考片 0:02–0:06 的沙丘）
            low = D.sstep(0.03, 0.15, dy)                                              # 越往下越暗
            nl = np.exp(-((D.X * v.a + v.bx - D.CX - 0.05) / 0.85) ** 2)
            day = D.mix(D.mix(SNOW, c(214, 228, 236), far), D.mix(GRASS, GRASS_HI, 0.4 * far), g)
            dsh = D.mix(D.mix(SNOW_SH, c(150, 150, 226), 0.5), GRASS_SH, g)
            nig = D.mix(D.mix(c(30, 26, 38), c(46, 40, 68), far), D.mix(c(34, 26, 52), c(52, 38, 84), far), g)
            L = K.Layer()
            L.fill(m, D.mix(nig, day, tg))
            # 夜：坡顶下一道灰紫的光（月亮升起来才亮），硬的坡顶一条细的亮边
            L.tint(m * (1 - tg) * (0.15 + 0.85 * lit_k) * 0.85 * D.spray(sheen * nl, 0.3, 0, 0.6), D.mix(c(124, 108, 176), c(150, 104, 204), g))
            L.tint(m * (1 - tg) * (0.2 + 0.8 * lit_k) * 0.8 * D.spray(D.edge(m, 0.25, -1, 0.010, 0.008) * 1.6 * nl, 0.3, 1, 0.4), D.mix(RIM_N, D.LILAC, 0.5))
            # 白天：坡顶亮，往下喷冰蓝 / 深绿
            L.tint(m * tg * 0.85 * D.spray(low, 0.3, 0, 0.5), dsh)
            L.tint(m * tg * 0.45 * D.spray(sheen, 0.3, 1, 0.6), D.mix(D.CREAM, c(210, 214, 96), g))
            D.comp(im, L, 0.010, D.away(m, 0.02, 0.02))

# ---------------- 春天的草坡（雪化掉以后从底下长上来）+ 草芽 ----------------
MEADOW = [(-0.6, 0.90), (0.10, 0.875), (0.70, 0.895), (1.30, 0.86), (1.90, 0.875), (2.45, 0.835), (3.00, 0.855),
          (3.55, 0.82), (4.10, 0.85), (4.7, 0.83)]

def meadow_rise(t): return float(kf(t, [(6.55, 0.0), (7.4, 0.72), (7.8, 1.03), (8.2, 1.0)])) if t > 6.6 else 0.0

def meadow(img, t):
    r = meadow_rise(t)
    if r <= 0: return
    pts = [(x, 1.25 - (1.25 - y) * r) for x, y in MEADOW]
    with View(FR['cam'], 1.0):
        with K.Win(-0.6, 0.70, 4.7, 1.3) as w:
            if w.empty: return
            im = w.of(img)
            m = K.shapes([ridge_poly(pts)])
            d = d_line(); tg = D.ground_t(d)
            cr = D.curve(pts, 16); dy = D.Y - np.interp(D.X, cr[:, 0], cr[:, 1])
            sheen = np.exp(-((dy - 0.03) / 0.045) ** 2); low = D.sstep(0.04, 0.22, dy)
            L = K.Layer()
            L.fill(m, D.mix(c(44, 32, 70), GRASS, tg))
            L.tint(m * 0.8 * D.spray(low, 0.3, 0, 0.5), D.mix(c(26, 20, 40), GRASS_SH, tg))
            L.tint(m * 0.75 * D.spray(sheen, 0.3, 1, 0.6), D.mix(c(140, 96, 200), c(204, 212, 90), tg))
            L.tint(m * (1 - tg) * 0.8 * D.spray(D.edge(m, 0.25, -1, 0.010, 0.008) * 1.6, 0.3, 1, 0.4), D.mix(RIM_N, D.LILAC, 0.5))
            D.comp(im, L, 0.012, D.away(m, 0.02, 0.02))
    sprouts(img, t, pts)

def crest_y(pts, x):
    cr = D.curve(pts, 16)
    return float(np.interp(x, cr[:, 0], cr[:, 1]))

# 草芽：（x、高、几秒冒出来）。从右往左一棵接一棵（春天从右边扫过来）
SPROUTS = [(3.62, 0.12, 6.80), (3.22, 0.10, 6.88), (2.74, 0.14, 6.96), (2.30, 0.11, 7.06), (1.86, 0.13, 7.18),
           (1.40, 0.10, 7.30), (0.95, 0.12, 7.42), (0.50, 0.10, 7.54)]

def blade(x, y, h, lean, w):
    cl = D.bez([(x, y + 0.01), (x + lean * 0.3, y - h * 0.55), (x + lean, y - h)], 16)
    return D.ribbon(cl, D.taper(16, w, 0.0015, 1.2))

def sprouts(img, t, pts):
    with View(FR['cam'], 1.0):
        polys = []
        for i, (x, h, t0) in enumerate(SPROUTS):
            g = float(kf(t - t0, [(0, 0), (0.25, 0.75), (0.4, 1.10), (0.6, 1.0)])) if t > t0 else 0.0
            if g <= 0.01: continue
            if i in FLOWER_AT and t > FLOWERS[FLOWER_AT[i]][4]: continue          # 这一棵长成了花
            y = crest_y(pts, x) + 0.004
            sw = 0.012 * math.sin(2 * math.pi * t / 1.6 + i)                          # 风里轻轻晃
            hh = h * g
            polys += [blade(x, y, hh, -0.025 * g + sw, 0.024), blade(x - 0.016, y, hh * 0.70, -0.065 * g + sw, 0.020),
                      blade(x + 0.016, y, hh * 0.62, 0.060 * g + sw, 0.019)]
        if not polys: return
        allp = np.concatenate([np.asarray(p) for p in polys])
        with K.Win(allp[:, 0].min() - 0.05, allp[:, 1].min() - 0.05, allp[:, 0].max() + 0.05, allp[:, 1].max() + 0.05) as w:
            if w.empty: return
            im = w.of(img)
            m = K.shapes(polys)
            tg = D.ground_t(d_line())
            L = K.Layer()
            L.fill(m, D.mix(c(120, 84, 170), GRASS_HI, tg))
            L.tint(m * 0.8 * D.spray(D.rim(m, 0.012, 0.008) * 1.4, 0.3, 0, 0.3), D.mix(PURPLE_SH, GRASS_SH, tg))
            D.comp(im, L, 0.003, D.away(m, 0.006, 0.005))

# ---------------- 雪丘 + 背光面变燕子（动画.py 的零件）----------------
def mound_and_morph(img, t):
    if t >= 7.0 and melt2(t)[1] <= 0.004 and t >= T_HAND: return
    with View(FR['cam'], 1.0):
        D.TILT = FR['tilt']
        xb = FR['xb']
        sh = K.mound_shade(t)
        if t < 5.0:
            st = dict(s0=1.0, s1=1.0, rim_a=0.0, warm=1.0, shade=sh)
            fp = D.outline(K.MOUND['lobes'][1]['edge'])
        else:
            s0, s1 = melt2(t)
            st = dict(s0=s0, s1=s1, rim_a=u01(t, 5.0, 5.5) ** 0.6, warm=1 - ease(u01(t, 5.0, 5.9)), shade=sh, thin=True)
            fp = D.outline(K.melt_pts(K.MOUND['lobes'][1]['edge'], s1, 1.0)) if s1 > 0.004 else None
        K.mound_main(img, xb, st)
        if t < T_HAND:
            K.bird(img, xb, K.bird_morph(t, sh, fp))
        K.mound_front(img, xb, st)
        D.TILT = 0.07

# ---------------- 燕子 ----------------
DIVE_OPEN, DIVE_KY = 0.22, 0.6
T_B0, HERO = 13.0, 2  # 13 秒起，第 2 只燕子（swallow_frames 的顺序）扑向镜头，变荷叶
T_HAND = 7.5          # 这以前燕子用 动画.py 的变形；这以后用下面的飞行路线

def glide(fr, a, ky=1.0):
    """飞着的燕子。ky<1：翅膀方向压扁（侧身转弯，翅膀看起来短了），照 film.bird_parts 的画法。"""
    if ky == 1.0:
        cuts, throat, belly = K.bird_parts(fr, a)
        return dict(poly=K.tfa(K.warp(K.DL, a), fr), cuts=cuts, throat=throat, belly=belly, frame=fr, kc=1.0, ki=1.0, kb=1.0, mound=None)
    T = lambda pts: K.tfa(K.warp(np.array([p[:2] for p in pts], float), a) * [1.0, ky], fr)
    s_ = fr[2]; cuts = []
    for ca, cb, w, bend, ln in K.SW['cuts']:
        pa, pb = T([ca, cb]); cuts.append(D.slit(pa, pb, w * s_ * (0.5 + 0.5 * ky), bend, bool(ln)))
    def flagged(pts):
        q = T(pts); return D.outline([tuple(q[i]) + tuple(pts[i][2:]) for i in range(len(pts))])
    return dict(poly=K.tfa(K.warp(K.DL, a) * [1.0, ky], fr), cuts=cuts, throat=flagged(K.SW['throat']), belly=flagged(K.SW['belly']),
                frame=fr, kc=1.0, ki=1.0, kb=1.0, mound=None)

def ang_unwrap(a, ref):
    while a - ref > math.pi: a -= 2 * math.pi
    while a - ref < -math.pi: a += 2 * math.pi
    return a

# 主燕子（世界坐标，p=1）：从变形落定的地方往左下一扎，兜一个弯，往右飞（镜头跟着），再往上绕到圆那边
S1_KEYS = dict(
    t=[7.5, 8.1, 8.75, 9.3, 9.9, 10.4, 10.9],
    x=[None, 1.42, 1.66, 2.10, 2.55, 2.90, 3.10],
    y=[None, 0.66, 0.76, 0.70, 0.60, 0.55, 0.48],
    s=[0.60, 0.53, 0.46, 0.41, 0.37, 0.34, 0.31])

def path_xy(keys, t):
    x0, y0, s0, _ = K.bird_frame(T_HAND)
    xs = [x0] + keys['x'][1:]; ys = [y0] + keys['y'][1:]
    tt = keys['t']
    return float(kf(t, list(zip(tt, xs)))), float(kf(t, list(zip(tt, ys)))), float(kf(t, list(zip(tt, keys['s']))))

# 绕圆飞（画面坐标，跟着圆走）：一个斜着的椭圆，后半圈小一点、在圆后面
ORBIT = dict(rx=0.46, ry=0.27, tilt=-0.18)

def orbit_pt(circ, ang, scale_base):
    cx, cy = circ
    ex, ey = ORBIT['rx'] * math.cos(ang), ORBIT['ry'] * math.sin(ang)
    ct, st_ = math.cos(ORBIT['tilt']), math.sin(ORBIT['tilt'])
    depth = math.sin(ang)                        # >0 下半圈（在圆前面），<0 上半圈（在圆后面）
    return cx + ex * ct - ey * st_, cy + ex * st_ + ey * ct, scale_base * (1 + 0.22 * depth), depth

def circ_screen(t):
    k = FR['skyv']
    return k.pt(D.CX, moon_y(t))

def flap(t, ph, amp=0.13, per=0.5):
    return amp * math.sin(2 * math.pi * (t + ph) / per)

def swallow_frames(t):
    """返回 [(画面上的 frame, 翅膀收放, 在圆后面吗)]。"""
    out = []
    cam = FR['cam']
    vz = View(cam, 1.0)
    circ = circ_screen(t)
    # --- 主燕子 ---
    if t >= T_HAND:
        def pos1(tt):
            x, y, s = path_xy(S1_KEYS, tt)
            return x, y, s
        def scr1(tt):
            camt = cam_at(tt); vv = View(camt, 1.0)
            x, y, s = pos1(tt)
            X, Y = vv.pt(x, y)
            return X, Y, s * vv.a
        # 10.4 秒起并进绕圆的轨道
        def orb(tt, ph, sb, k_sp=1.0):
            ang = 0.5 * math.pi + ph - 2 * math.pi * (tt - 10.5) / 3.2 * k_sp
            ci = circ_screen(tt) if tt == t else View(cam_at(tt), P_SKY).pt(D.CX, moon_y(tt))
            return orbit_pt(ci, ang, sb)
        def pos(tt):
            b = ease(u01(tt, 10.2, 11.0))
            X, Y, S = scr1(tt)
            if b > 0:
                ox, oy, os_, dp = orb(tt, -0.35, 0.30)
                X, Y, S = lerp(X, ox, b), lerp(Y, oy, b), lerp(S, os_, b)
            return X, Y, S
        X, Y, S = pos(t)
        # 头朝哪：看「世界里」往哪飞（画面上的速度 + 镜头的速度）
        dt = 0.16
        xa, ya, _ = pos(t - dt); xb_, yb, _ = pos(t + dt)
        vx = (xb_ - xa) / (2 * dt) + (cam_at(t + dt)[0] - cam_at(t - dt)[0]) / (2 * dt) * (1 - ease(u01(t, 10.2, 11.0)))
        vy = (yb - ya) / (2 * dt)
        rot_p = math.atan2(-vy, -vx)
        rot_m = K.bird_frame(T_HAND)[3]
        rot = ang_unwrap(rot_p, rot_m)
        # 兜弯（7.55–8.95 秒）：头朝向按匀的快慢转过去（每张画约 0.25 弧度），不跟着路线的切线走——切线在弯底转得太急，会一张画转 0.6 弧度
        r_turn = lerp(rot_m, ang_unwrap(-2.95, rot_m - 1.3), ease(u01(t, 7.55, 8.95)))
        rot = ang_unwrap(rot, r_turn)
        rot = lerp(r_turn, rot, ease(u01(t, 8.9, 9.5)))
        a = K.bird_flex(t) * (1 - ease(u01(t, T_HAND, 7.9))) + flap(t, 0.0) * ease(u01(t, 8.5, 8.9)) - 0.10 * math.sin(math.pi * u01(t, 7.6, 8.7))   # 兜弯时翅膀收着，转过来再扇
        behind = t > 10.6 and orb(t, -0.35, 0.3)[3] < -0.2
        ky = 1 - 0.32 * math.sin(math.pi * u01(t, 7.6, 8.95))        # 兜弯时侧过身：翅膀看起来短了（不是翻跟头）
        # 扎下去那两张（8.125、8.25）翅膀张开一点，不像一支镖
        bump = math.exp(-((t - 8.19) / 0.20) ** 2)
        a += DIVE_OPEN * bump
        ky = lerp(ky, 1.0, DIVE_KY * bump)
        out.append(((X, Y, S, rot), a, ky))
    # --- 另外两只：8.4 秒从右上飞进来，跟着往右，再一起绕圆 ---
    for j, (ph, sb, tin, y0) in enumerate([(2.0, 0.22, 8.3, 0.10), (4.1, 0.19, 9.2, 0.32)]):
        if t < tin: continue
        def posj(tt, ph=ph, sb=sb, tin=tin, y0=y0):
            # 先从画面右边外面飞进来（往左上兜），再并进轨道
            u = (tt - tin)
            X = D.AR + 0.15 - 0.42 * (1 - math.exp(-u / 0.7)) * 1.0 - 0.10 * u
            Y = y0 + 0.05 * math.sin(u * 2.0)
            S = sb * 1.05
            b = ease(u01(tt, 10.0 + 0.2 * j, 11.0 + 0.2 * j))
            if b > 0:
                ang = 0.5 * math.pi + ph - 2 * math.pi * (tt - 10.5) / 3.2
                ci = View(cam_at(tt), P_SKY).pt(D.CX, moon_y(tt))
                ox, oy, os_, dp = orbit_pt(ci, ang, sb)
                X, Y, S = lerp(X, ox, b), lerp(Y, oy, b), lerp(S, os_, b)
            return X, Y, S
        X, Y, S = posj(t)
        dt = 0.12
        xa, ya, _ = posj(t - dt); xb_, yb, _ = posj(t + dt)
        vx = (xb_ - xa) / (2 * dt) + (cam_at(t + dt)[0] - cam_at(t - dt)[0]) / (2 * dt) * 0.6 * (1 - ease(u01(t, 10.0, 11.0)))
        vy = (yb - ya) / (2 * dt)
        rot = math.atan2(-vy, -vx)
        ang = 0.5 * math.pi + ph - 2 * math.pi * (t - 10.5) / 3.2
        behind = t > 10.8 and math.sin(ang) < -0.2
        out.append(((X, Y, S, rot), flap(t, 0.17 * (j + 1)), 1.0))
    # 推镜头（13 秒前后）：燕子离镜头近，跟着放大
    z = cam[2]
    cx, cy = D.AR / 2, 0.5
    out = [((cx + (f[0] - cx) * z, cy + (f[1] - cy) * z, f[2] * z, f[3]), a, bh) for f, a, bh in out]
    if t > T_B0 and len(out) > HERO:
        out[HERO] = hero_frame(t, out[HERO])
    return out

def hero_frame(t, base):
    """13 秒起：中间那只燕子转过身（头朝上、翅膀张开），越飞越近，铺满画面。"""
    (X0, Y0, S0, r0), a0, ky0 = base
    k = ease(u01(t, T_B0, 13.6))
    S = hero_S(t)
    rot = lerp(r0, ang_unwrap(math.pi / 2, r0), k)
    a = lerp(a0, 0.30, k) + 0.07 * math.sin(2 * math.pi * (t - T_B0) / 0.5) * (1 - k)
    return ((lerp(X0, HERO_AT[0], k), lerp(Y0, HERO_AT[1], k), lerp(S0, S, ease(u01(t, T_B0, 13.4))), rot), a, 1.0)

HERO_AT = (D.AR / 2 + 0.04 if hasattr(D, 'AR') else 1.207, 0.50)

HERO_SK = [(13.0, math.log(0.247)), (13.3, math.log(0.29)), (14.375, math.log(1.80)), (14.9, math.log(2.05)), (15.5, math.log(2.15))]     # 铺满提前到 14.375，14.9 就开始拉远（满屏不到 1 秒）
def hero_S(t):
    """主角燕子的大小：对数上差不多匀速放大（每张画大 1.2 倍左右），14.5 秒铺满以后慢慢停。"""
    return math.exp(float(kf(t, HERO_SK))) if t > 13.0 else 0.247

def draw_swallows(img, t, behind):
    if behind: return                    # 试过把后半圈的燕子画在圆后面：被月亮的光晕洗淡、只剩一条，像坏帧。现在都画在前面，后半圈只变小
    for i, (fr, a, ky) in enumerate(FR['swallows']):
        if t > T_B0 and i == HERO: continue
        if fr[0] < -0.6 or fr[0] > D.AR + 0.6: continue
        K.bird(img, 0.5, glide(fr, a, ky))

# ---------------- 雪枝 + 红果 ----------------
# 雪枝：一根主枝，往上、往下各分一叉，一根短刺；粗细有变化，关节处鼓一点。
# 雪不是一整条，是一块一块积在枝上（枝根、分叉的地方积得多）。春天扫过时，雪化掉，红果裂开成粉白的花（红果变成花心）。
BR_MAIN = [(-0.16, 0.062), (0.10, 0.098), (0.30, 0.150), (0.48, 0.162), (0.70, 0.216), (0.92, 0.246)]
BR_FORKS = [  # 中线、根部宽、梢宽
    ([(0.30, 0.150), (0.39, 0.090), (0.50, 0.050), (0.63, 0.030)], 0.034, 0.008),
    ([(0.48, 0.162), (0.525, 0.235), (0.51, 0.305), (0.475, 0.352)], 0.032, 0.011),
    ([(0.70, 0.216), (0.755, 0.168), (0.83, 0.150)], 0.020, 0.006)]
# 雪块：（在哪根枝上 -1 主枝 / 0 1 2 分叉，从几成到几成，多厚）
SNOW_CLUMPS = [(-1, 0.00, 0.17, 0.056), (-1, 0.22, 0.40, 0.050), (-1, 0.46, 0.60, 0.036), (-1, 0.68, 0.80, 0.026),
               (0, 0.08, 0.50, 0.030), (0, 0.58, 0.80, 0.018), (2, 0.15, 0.70, 0.016)]
BERRIES = [(0.475, 0.398, 0.042, -1.0), (0.525, 0.386, 0.033, 0.40), (0.790, 0.298, 0.038, 0.85), (0.835, 0.306, 0.028, 1.30),
           (0.170, 0.190, 0.030, 1.75)]
BERRY_ANCHOR = [(0.475, 0.352), (0.49, 0.325), (0.775, 0.226), (0.815, 0.232), (0.165, 0.110)]
P_BR = 1.15
LB = np.array([0.45, 0.89]); LB = LB / np.hypot(*LB)          # 雪枝上的光从右下来（月亮那边）
PETAL, PETAL_PINK, PETAL_SH = c(250, 236, 236), c(246, 150, 196), c(176, 140, 214)

def rot_about(pts, o, a):
    ca, sa = math.cos(a), math.sin(a)
    return [(o[0] + (p[0] - o[0]) * ca - (p[1] - o[1]) * sa, o[1] + (p[0] - o[0]) * sa + (p[1] - o[1]) * ca) for p in pts]

def branch_shake(t):
    v = t - 3.45
    if v <= 0: return 0.0
    return 0.035 * math.exp(-v / 0.45) * math.sin(2 * math.pi * v / 0.55)

def spring_time(x):
    """春天的前沿什么时候扫到雪枝上的 x（画面上大约的位置）：右边先到。"""
    return 6.2 + 0.85 * (0.95 - x)          # 春天的前沿提前了，跟着改

def bloom(t, x):
    """红果变花：0 还是红果，1 开好了（冲过头一点再落回）。"""
    t0 = spring_time(x)
    return float(kf(t - t0, [(0, 0), (0.25, 0.55), (0.42, 1.12), (0.6, 0.97), (0.75, 1.0)])) if t > t0 else 0.0

def _limb(cl, w0, w1, p=0.85):
    n = len(cl); u = np.linspace(0, 1, n)
    wd = (w0 - w1) * (1 - u) ** p + w1
    wd = wd * (1 + 0.10 * np.exp(-((u - 0.45) / 0.06) ** 2))          # 关节处鼓一点
    return wd

def _normals(cl):
    tg_ = np.gradient(cl, axis=0); tg_ /= np.hypot(tg_[:, 0], tg_[:, 1])[:, None]
    return np.stack([tg_[:, 1], -tg_[:, 0]], 1)                         # 朝上的法线

def branch(img, t):
    if t > 9.2: return
    a = branch_shake(t)
    o = BR_MAIN[0]
    with View(FR['cam'], P_BR):
        limbs = [(np.array(rot_about(D.curve(BR_MAIN, 18), o, a)), 0.088, 0.016)]
        for pts, w0, w1 in BR_FORKS:
            limbs.append((np.array(rot_about(D.curve(pts, 12), o, a)), w0, w1))
        polys = []; widths = []
        for cl, w0, w1 in limbs:
            wd = _limb(cl, w0, w1); widths.append(wd); polys.append(D.ribbon(cl, wd))
        # 雪块：每块贴着枝子的上沿，两头圆、上沿起伏
        snows = []
        for li, f0, f1, h in SNOW_CLUMPS:
            cl, wd = limbs[li + 1][0], widths[li + 1]
            n = len(cl); i0, i1 = int(f0 * (n - 1)), max(int(f1 * (n - 1)), int(f0 * (n - 1)) + 2)
            seg = cl[i0:i1 + 1]; wseg = wd[i0:i1 + 1]
            if len(seg) < 3: continue
            # 抖落：外半截（主枝 0.55 以外、分叉梢）的雪抖掉大半；春天从枝梢往枝根化掉
            mid = (f0 + f1) / 2
            outer = (li == -1 and mid > 0.55) or (li >= 0 and mid > 0.5)
            k = (1 - 0.6 * ease(u01(t, 3.5, 3.8))) if outer else 1.0
            sx = float(seg[:, 0].mean())
            k *= 1 - ease(u01(t, spring_time(sx) + 0.1, spring_time(sx) + 0.6))
            if k < 0.03: continue
            sv = np.linspace(0, 1, len(seg))
            hh = h * k * np.sin(np.pi * sv) ** 0.45 * (0.86 + 0.14 * np.sin(sv * 9 + li * 2 + f0 * 7))
            nr = _normals(seg)
            top = seg + nr * (wseg / 2 + hh)[:, None]; bot = seg + nr * (wseg / 2 - 0.012)[:, None]
            snows.append(D.poly(np.vstack([top, bot[::-1]])))
        allp = np.vstack([np.asarray(q) for q in polys + snows])
        x0, y0 = allp.min(0); x1, y1 = allp.max(0)
        with K.Win(x0 - 0.10, y0 - 0.10, x1 + 0.10, max(y1, 0.46) + 0.10) as w:
            if not w.empty:
                im = w.of(img)
                mb = K.shapes(polys)
                L = K.Layer()
                L.fill(mb, BARK)
                L.tint(mb * 0.85 * D.spray(D.rim(mb, 0.008, 0.006, -LB) * 1.5, 0.3, 1, 0.3), BARK_RIM)        # 朝月亮那侧（右下）一道紫光
                L.tint(mb * 0.6 * D.spray(D.rim(mb, 0.02, 0.014, LB) * 1.2, 0.3, 0, 0.3), c(20, 16, 24))       # 背光那侧更暗
                # 果柄 + 红果 / 花
                stems, fruits = [], []
                for i, ((bx, by, br, t0), anc0) in enumerate(zip(BERRIES, BERRY_ANCHOR)):
                    g = float(kf(t - t0, [(0, 0), (0.18, 0.8), (0.30, 1.16), (0.5, 0.96), (0.65, 1.0)])) if t > t0 else 0.0
                    if g <= 0.01: continue
                    (bx, by), anc = rot_about([(bx, by), anc0], o, a)
                    sw = 1.5 * a + 0.035 * math.sin(2 * math.pi * t / 2.3 + i)
                    vx, vy = bx - anc[0], by - anc[1]
                    bx2 = anc[0] + vx * math.cos(sw) - vy * math.sin(sw); by2 = anc[1] + vx * math.sin(sw) + vy * math.cos(sw)
                    stems.append(D.ribbon(np.linspace(anc, (bx2, by2 - br * 0.7 * g), 6), D.taper(6, 0.010, 0.006)))
                    fruits.append((bx2, by2, br * g, bloom(t, bx2)))
                if stems:
                    L.fill(K.shapes(stems) * (1 - mb), BARK)
                for bx2, by2, rr, bl in fruits:
                    if bl > 0.01:
                        # 花：五片粉白的花瓣从红果里张开，红果缩成花心
                        pr = rr * 1.45 * bl
                        rot0 = 0.3 + bx2 * 3
                        pets = []
                        for k_ in range(5):
                            ang = rot0 + 2 * math.pi * k_ / 5
                            cx_, cy_ = bx2 + 0.52 * pr * math.cos(ang), by2 + 0.52 * pr * math.sin(ang)
                            e = np.array(D.ellipse_pts(0, 0, 0.56 * pr, 0.46 * pr, n=30))
                            R_ = np.array([[math.cos(ang), math.sin(ang)], [-math.sin(ang), math.cos(ang)]])
                            pets.append(D.poly(e @ R_ + [cx_, cy_]))
                        mp = K.shapes(pets)
                        L.fill(mp, PETAL)
                        rr_ = np.hypot(D.X - bx2, D.Y - by2) / max(pr, 1e-4)
                        L.tint(mp * 0.85 * D.spray(D.sstep(0.75, 0.15, rr_), 0.3, 1, 0.4), PETAL_PINK)      # 花心那一圈粉
                        L.tint(mp * 0.7 * D.spray(D.rim(mp, 0.25 * pr, 0.2 * pr, LB) * 1.2, 0.3, 0, 0.3), PETAL_SH)
                        core = rr * lerp(1.0, 0.38, min(bl, 1.0))
                    else:
                        core = rr
                    m = D.disc(bx2, by2, core, 0.8 / D.H)
                    L.fill(m, BERRY)
                    L.tint(m * 0.9 * D.spray(D.rim(m, 0.35 * core, 0.3 * core, LB) * 1.4, 0.3, 0, 0.3), BERRY_SH)
                    hl = np.exp(-(np.hypot(D.X - bx2 - 0.35 * core * LB[0], D.Y - by2 - 0.35 * core * LB[1]) / (0.30 * core)) ** 2)
                    L.tint(m * 0.55 * D.spray(hl, 0.3, 1, 0.3), c(255, 150, 110))
                msn = K.shapes(snows) if snows else np.zeros_like(mb)
                if snows:
                    L.fill(msn, SNOW)
                    L.tint(msn * 0.85 * D.spray(D.rim(msn, 0.014, 0.011, np.array([-0.3, 0.95])) * 1.3, 0.3, 0, 0.3), SNOW_SH)   # 雪的上面背光：冰蓝
                    L.tint(msn * 0.6 * D.spray(D.edge(msn, 0, 1, 0.007, 0.006) * 1.2, 0.3, 1, 0.3), c(118, 110, 200))         # 雪底下贴着枝子一道紫
                D.comp(im, L, 0.006, D.away(np.maximum(mb, msn), 0.01, 0.008, -LB))
        # 抖下来的雪：三团往下掉，越掉越虚
        clumps = [(0.78, 0.190, 0.030, 3.52), (0.88, 0.215, 0.024, 3.58), (0.60, 0.150, 0.020, 3.66)]
        for (sx, sy, sr, t0) in clumps:
            if t <= t0: continue
            v = t - t0
            (sx, sy), = rot_about([(sx, sy)], o, a)
            yy = sy - 0.01 + 0.25 * v + 0.9 * v * v; xx = sx + 0.03 * v
            if yy > 1.3: continue
            with K.Win(xx - sr * 3, yy - sr * 3, xx + sr * 3, yy + sr * 3) as w:
                if w.empty: continue
                im = w.of(img)
                L = K.Layer()
                m = D.disc(xx, yy, sr * (1 + 0.4 * v), 0.8 / D.H)
                L.fill(m, SNOW)
                D.comp(im, L, 0.002 + 0.012 * min(v, 1.0))

# ---------------- 前景：大雪片（虚）----------------
FLAKES = [  # x、第 0 秒在画面上的 y、半径、视差、虚、往下落的速度
    (0.30, 0.30, 0.062, 2.2, 0.026, 0.10), (1.70, 0.72, 0.050, 2.0, 0.020, 0.09), (2.15, 0.12, 0.072, 2.5, 0.032, 0.12),
    (0.92, 0.86, 0.030, 1.7, 0.012, 0.08), (1.98, 0.42, 0.022, 1.5, 0.007, 0.07), (0.62, 0.62, 0.020, 1.5, 0.007, 0.075),
    (1.40, 0.30, 0.011, 1.25, 0.002, 0.06), (0.95, 0.12, 0.010, 1.2, 0.002, 0.055), (2.28, 0.55, 0.012, 1.3, 0.003, 0.06)]

def flakes(img, t):
    if t > 7.0: return
    melt = 1 - ease(u01(t, 5.9, 6.8))                 # 春天来了，雪片化掉
    for i, (x0, y0, r, p, bl, vs) in enumerate(FLAKES):
        y = y0 - 0.30 * p + vs * t
        x = x0 + 0.035 * math.sin(2 * math.pi * t / (3.0 + i * 0.4) + i)
        rr = r * melt
        if rr < 0.002: continue
        with View(FR['cam'], p):
            with K.Win(x - r - 3 * bl - 0.01, y - r - 3 * bl - 0.01, x + r + 3 * bl + 0.01, y + r + 3 * bl + 0.01) as w:
                if w.empty: continue
                im = w.of(img)
                L = K.Layer()
                m = D.disc(x, y, rr, 0.8 / D.H)
                L.fill(m, SNOW)
                L.tint(m * 0.5 * D.spray(D.rim(m, 0.4 * rr, 0.3 * rr) * 1.3, 0.3, 0, 0.3), SNOW_SH)
                L.c *= 0.88; L.a *= 0.88
                D.comp(im, L, bl)

# ---------------- 柳条 ----------------
# 每条：x（世界）、长、视差、叶子大小、虚、晃的相位
WILLOWS = [(2.98, 0.60, 0.9, 1.1, 0.0, 1.3), (3.33, 0.78, 0.9, 1.0, 0.0, 2.2),
           (2.62, 0.50, 2.6, 2.1, 0.026, 0.4)]

def willow_strand(x, L_, t, ph, ls):
    """一条柳条：从画面上面外垂下来，像钟摆一样晃（越往下晃得越多、越晚）。返回叶子的多边形。"""
    n = 30
    s = np.linspace(0, 1, n)
    sw = 0.05 * np.sin(2 * math.pi * (t / 2.6) + ph - 1.2 * s) * s ** 1.4 + 0.025 * np.sin(2 * math.pi * t / 1.7 + ph * 2 - 2 * s) * s ** 2
    cl = np.stack([x + sw + 0.03 * s, -0.12 + (L_ + 0.12) * s], 1)
    polys = [D.ribbon(cl, D.taper(n, 0.009 * ls, 0.005 * ls))]
    nl = max(int(L_ / (0.058 * ls)), 3)
    for i in range(nl):
        f = 0.12 + 0.86 * i / (nl - 1)
        p = np.array([np.interp(f, s, cl[:, 0]), np.interp(f, s, cl[:, 1])])
        side = 1 if i % 2 == 0 else -1
        ang = math.pi / 2 - side * 0.42 + 0.3 * np.interp(f, s, sw) / 0.05 * 0.2
        ln = 0.115 * ls * (1 - 0.30 * f)
        tip = p + ln * np.array([math.cos(ang), math.sin(ang)])
        polys.append(D.slit(tuple(p), tuple(tip), 0.044 * ls * (1 - 0.25 * f), side * 0.12, True))
    return polys

def willows(img, t, near):
    if t < 7.4: return
    for (x, L_, p, ls, bl, ph) in WILLOWS:
        if (p > 1.2) != near: continue
        with View(FR['cam'], p) as v:
            polys = willow_strand(x, L_, t, ph, ls)
            allp = np.concatenate([np.asarray(q) for q in polys])
            with K.Win(allp[:, 0].min() - 0.06, -0.2, allp[:, 0].max() + 0.06, allp[:, 1].max() + 0.06) as w:
                if w.empty: continue
                im = w.of(img)
                m = K.shapes(polys)
                tg = D.ground_t(d_line())
                L = K.Layer()
                if bl: tg = 0.0 * tg + 1.0
                L.fill(m, D.mix(c(92, 70, 130), WILLOW if not bl else c(84, 120, 40), tg))
                L.tint(m * 0.85 * D.spray(D.rim(m, 0.014 * ls, 0.010 * ls) * 1.4, 0.3, 0, 0.3), D.mix(PURPLE_SH, WILLOW_SH, tg))
                D.comp(im, L, bl if bl else 0.004, None if bl else D.away(m, 0.008, 0.006))

# ---------------- 花：芽 → 花苞 → 开（参考片 0:17–0:24）----------------
# x（世界）、茎高、花宽、视差、几秒冒出来；FLOWER_AT：第几棵草芽长成它
FLOWERS = [(2.30, 0.22, 0.26, 1.0, 10.50), (2.74, 0.36, 0.44, 1.0, 10.85)]       # 减成两朵（12 秒太挤）
FLOWER_AT = {3: 0, 2: 1}

def flower_state(t, t0):
    u = t - t0
    stem = float(kf(u, [(0, 0), (0.5, 1.0)])) if u > 0 else 0.0
    bud = float(kf(u, [(0.25, 0), (0.55, 1.15), (0.75, 1.0)])) if u > 0.25 else 0.0
    opn = float(kf(u, [(0.8, 0), (1.15, 0.8), (1.35, 1.06), (1.6, 1.0)])) if u > 0.8 else 0.0
    return stem, bud, opn

def flower(img, t, F_):
    x, sh, fw, p, t0 = F_
    stem, bud, opn = flower_state(t, t0)
    if stem <= 0: return
    with View(FR['cam'], p):
        y0 = crest_y(MEADOW, x) + 0.01
        sw = 0.01 * math.sin(2 * math.pi * t / 2.1 + x * 3)
        top = (x + sw, y0 - sh * stem)
        cl = D.bez([(x, y0), (x + 0.02, y0 - sh * stem * 0.5), top], 20)
        polys = [D.ribbon(cl, D.taper(20, 0.016 * fw / 0.2, 0.010 * fw / 0.2))]
        # 两片叶子：从茎根往两边甩出去（像参考片的橄榄绿叶）
        lg = ease(u01(t - t0, 0.15, 0.6))
        if lg > 0:
            for sd in (-1, 1):
                # 参考片 0:21 的叶子：宽的橄榄绿带子，往两边伸出去，边走边起伏，梢往下垂
                for k_, (hy, rl, ph) in enumerate(((0.34, 0.78, 0.0), (0.10, 1.0, 1.4))):
                    ys = y0 - sh * hy * stem
                    n_ = 34; sv = np.linspace(0, 1, n_)
                    ln_ = fw * 1.10 * rl * lg
                    wob = 0.05 * fw * np.sin(2 * math.pi * (1.1 * sv) + ph + sd + 0.6 * math.sin(2 * math.pi * t / 2.4 + x)) * sv ** 0.8
                    q = np.stack([x + sd * ln_ * sv * (1 - 0.12 * sv ** 3), ys - fw * 0.20 * lg * np.sin(np.pi * sv * 0.75) + wob + fw * 0.30 * lg * sv ** 3], 1)   # 梢往下卷
                    polys.append(D.ribbon(q, D.leaf_w(n_, 0.22 * fw * rl * lg, 0.85, 0.25)))
        allp = np.concatenate([np.asarray(q) for q in polys])
        with K.Win(x - fw * 1.35, top[1] - fw * 0.6, x + fw * 1.35, y0 + 0.16) as w:
            if w.empty: return
            im = w.of(img)
            m = K.shapes(polys)
            L = K.Layer()
            L.fill(m, OLIVE)
            L.tint(m * 0.80 * D.spray(D.rim(m, 0.014, 0.010) * 1.4, 0.3, 0, 0.3), OLIVE_SH)
            # 叶子下沿翻过去的那一面——一道清楚的暗带（贴着下沿硬，往上喷开），上沿一道亮
            und = D.sstep(0.45, 0.95, D.edge(m, 0, 1, 0.020, 0.010) * 1.6)
            L.tint(m * 0.88 * D.spray(np.maximum(und, 0.60 * D.edge(m, 0, 1, 0.040, 0.026)), 0.3, 1, 0.6), c(50, 42, 12))
            L.tint(m * 0.50 * D.spray(D.edge(m, 0, -1, 0.030, 0.024) * 1.3, 0.3, 1, 0.8), c(200, 178, 60))        # 上沿的亮是一大片喷的，不是细线
            if bud > 0:
                # 花：没开时是一个圆的花苞；开的时候往两边摊开，变成一朵宽的、云一样的花（上奶白、下粉紫，中间一道红）
                bw = fw * lerp(0.22, 0.58, opn) * bud
                bh = fw * lerp(0.26, 0.19, opn) * bud
                cx, cy = top[0], top[1] - bh * 0.7
                lobes = []
                nlobe = 5
                for k in range(nlobe):
                    f = (k / (nlobe - 1)) * 2 - 1
                    lx = cx + f * bw * 0.78 * min(opn * 1.0, 1.06)
                    ly = cy - bh * 0.25 * (1 - f * f) * opn
                    r = bh * (1.0 - 0.25 * abs(f) * opn)
                    lobes.append(D.ellipse_pts(lx, ly, r * lerp(1.0, 0.85, opn), r, n=40))
                mf = K.shapes(lobes)
                L.fill(mf, D.CREAM)
                low = D.sstep(cy - bh * 0.2, cy + bh * 0.9, D.Y)
                L.tint(mf * 0.88 * D.spray(low, 0.3, 0, 0.7), c(238, 140, 230))
                if opn > 0.2:
                    mr = K.shapes([D.ellipse_pts(cx, cy - bh * 0.55, bw * 0.35 * opn, bh * 0.22, n=40)]) * mf
                    mr = np.clip(K.gblur(mr, 0.007) * 1.2, 0, 1) * mf                     # 花心是喷上去的一团红
                    L.tint(mr * D.spray(mr, 0.3, 1, 0.6), D.RED)
                    L.tint(mr * 0.6 * D.spray(D.sstep(cy - bh * 0.6, cy - bh * 0.3, D.Y), 0.3, 1, 0.6), BERRY_SH)
                m = np.maximum(m, mf)
            D.comp(im, L, 0.0050, D.sstep(0.3, 0.8, D.away(m, 0.012, 0.010)))       # 朝光那边利，背光那边喷开

def flowers(img, t):
    if t < 10.4: return
    for F_ in FLOWERS: flower(img, t, F_)

# =====================================================================
# 四、一张画
# =====================================================================
def scene(t):
    cam = cam_at(t)
    xb, tilt, front, bend = line_at(t)
    FR.clear()
    FR.update(cam=cam, xb=xb, tilt=tilt, front=front, bend=bend, fslant=0.75, skyv=View(cam, P_SKY))
    FR['swallows'] = swallow_frames(t)
    img = D.new_img()
    draw_sky(img, t)
    draw_swallows(img, t, True)          # 在圆后面的燕子
    draw_circle(img, t)
    la, lb, lc = moon_light(t)
    dune(img, DUNE_A, 0.45, la, 1.0)
    dune(img, DUNE_B, 0.65, lb, 0.5)
    meadow(img, t)
    mound_and_morph(img, t)
    flowers(img, t)
    willows(img, t, False)
    draw_swallows(img, t, False)
    branch(img, t)
    flakes(img, t)
    willows(img, t, True)
    return img

# =====================================================================
# 六、13–24 秒：燕子扑过来 → 翅膀张开铺满画面变荷叶 → 拉远成荷塘 → 太阳落到水面、一刀切成西瓜 → 5 粒瓜籽飞成 5 只雁
#   荷塘用一个透视镜头 PondCam（看水面）：荷叶、鱼、水波都画在水面上（水面坐标 x 横、z 往远），镜头的高、俯角一变，
#   从正上往下看（荷叶铺满画面）就一路拉成斜着看的荷塘——真的拉远，远近一起变。天、太阳、雁画在画面上。
# =====================================================================
T_OPEN = (13.4, 13.8)     # 荷叶从燕子身上张开（两半扇子，从两只翅膀那里往头、往尾巴展开）
T_COVER = 14.375              # 这一张起荷叶铺满画面（后面的春天不用再画）
T_PULL = (14.9, 18.5)       # 拉远成荷塘
T_CUT = 19.25               # 一刀
F_POND = 0.70               # 透视镜头的焦距（画面高）：广角，近处的荷叶圆一点、大一点，远近拉得开

class PondCam:
    """透视镜头：在 (cx, h, cz)（h 是离水面多高），往下俯 th 弧度。sh：画面整体往下挪多少（移轴，让地平线落在想要的高度）。"""
    def __init__(s, cx, h, cz, th, f=F_POND, sh=0.0):
        s.cx, s.h, s.cz, s.th, s.f, s.sh = cx, h, cz, th, f, sh
        s.sn, s.cs = math.sin(th), math.cos(th)
    @staticmethod
    def aim(th, X, Y, dep, P=(0.0, 0.0), f=F_POND, sh=0.0):
        """让水面上 P 那一点落在画面 (X, Y)、离镜头（沿视线）dep 远，反算镜头在哪。"""
        sn, cs = math.sin(th), math.cos(th)
        u, v = X - D.AR / 2, Y - 0.5 - sh
        dy, dz = -sn * f - cs * v, cs * f - sn * v
        k = dep / f
        return PondCam(P[0] - u * k, -dy * k, P[1] - dz * k, th, f, sh)
    def proj(s, x, z):
        rx, rz = np.asarray(x, float) - s.cx, np.asarray(z, float) - s.cz
        up = -s.h * s.cs + rz * s.sn
        fw = np.maximum(s.h * s.sn + rz * s.cs, 1e-3)
        return D.AR / 2 + s.f * rx / fw, 0.5 + s.sh - s.f * up / fw
    def depth(s, x, z): return s.h * s.sn + (z - s.cz) * s.cs
    def proj3(s, x, y, z):
        """水面上方 y 高的一点 → 画面。"""
        rx, ry, rz = np.asarray(x, float) - s.cx, np.asarray(y, float) - s.h, np.asarray(z, float) - s.cz
        up = ry * s.cs + rz * s.sn
        fw = np.maximum(-ry * s.sn + rz * s.cs, 1e-3)
        return D.AR / 2 + s.f * rx / fw, 0.5 + s.sh - s.f * up / fw
    def unproj(s, X, Y):
        u, v = X - D.AR / 2, Y - 0.5 - s.sh
        dy = -s.sn * s.f - s.cs * v
        ok = dy < -1e-4
        tau = s.h / np.where(ok, -dy, 1.0)
        return s.cx + tau * u, s.cz + tau * (s.cs * s.f - s.sn * v), ok, tau
    def horizon(s):
        return 0.5 + s.sh - s.f * s.sn / s.cs if s.cs > 1e-4 else -50.0

# ---------------- 镜头的时间线 ----------------
TH1, YH1 = 0.45, 0.42                         # 荷塘：俯角、地平线在画面多高
SH1 = YH1 - 0.5 + F_POND * math.tan(TH1)
HERO_B = (1.84, 0.84, 1.40)                    # 拉远以后，主角荷叶的叶心在画面哪里、多远

def leaf_Rs(t):
    """13–16 秒：荷叶在画面上多大（叶边那一圈的半径，画面高）。跟着燕子长；铺满以后慢慢再推一点。"""
    return 0.80 * hero_S(t)                     # 叶边 ≈ 翅尖（翅尖离身子 0.73–0.82）

def hub_screen(t):
    """13–16 秒：叶心在画面上的位置（跟着燕子；铺满以后慢慢漂）。"""
    if t <= 14.6:
        G_ = swallow_hero(t)
        return G_[0], G_[1]
    k = ease(u01(t, 14.6, T_PULL[0] + 0.3))
    return lerp(HERO_AT[0], HERO_AT[0] + 0.08, k), lerp(HERO_AT[1], HERO_AT[1] + 0.03, k)

_hero_cache = {}
def swallow_hero(t):
    key = round(t * 1000)
    if key not in _hero_cache:
        cam = cam_at(t)
        fr = swallow_frames_at(t)
        _hero_cache[key] = fr[HERO][0]
    return _hero_cache[key]

def swallow_frames_at(t):
    """算某一时刻的燕子（要用到 FR 里的天空那层）。"""
    keep = dict(FR)
    cam = cam_at(t); xb, tilt, front, bend = line_at(t)
    FR.update(cam=cam, xb=xb, tilt=tilt, front=front, bend=bend, fslant=0.75, skyv=View(cam, P_SKY))
    out = swallow_frames(t)
    FR.clear(); FR.update(keep)
    return out

def hero_rot(t):
    """荷叶自己转了多少（叶面坐标里，缺口朝尾巴）。"""
    if t <= 14.6:
        r = swallow_hero(t)[3]
        return ang_unwrap(r - math.pi / 2, 0.0)
    return ang_unwrap(swallow_hero(14.6)[3] - math.pi / 2, 0.0) + 0.22 * ease(u01(t, 14.6, 18.5)) + 0.20 * ease(u01(t, 14.2, 15.4))      # 铺满以后转（满屏那一秒转得快一点，不停住）

def pond_cam(t):
    if t < T_PULL[0]:
        X, Y = hub_screen(t)
        dep = F_POND / leaf_Rs(t)                 # 叶子半径是 1（水面单位）
        return PondCam.aim(math.pi / 2, X, Y, dep)
    k = float(kf(t, [(14.9, 0.0), (15.3, 0.20), (16.3, 0.50), (17.4, 0.82), (18.5, 1.0)]))         # 一开始就拉得开（15.3 秒四角露出水），后面越来越慢
    kth = float(kf(t, [(15.2, 0.0), (15.7, 0.08), (16.7, 0.48), (17.7, 0.86), (18.5, 1.0)])) if t > 15.2 else 0.0
    X0, Y0 = hub_screen(T_PULL[0]); d0 = F_POND / leaf_Rs(T_PULL[0])
    if t < 23.4:
        X1, Y1, d1 = HERO_B
        drift = float(kf(t, [(T_PULL[1], 0.0), (19.0, 0.06), (23.4, 1.0)])) if t > T_PULL[1] else 0.0     # 18.5 以后镜头慢慢往右移、往后退
        X1, Y1, d1 = X1 - 0.34 * drift, Y1 + 0.03 * drift, d1 * (1 + 0.20 * drift)
        X = lerp(X0, X1, k); Y = lerp(Y0, Y1, k); dep = math.exp(lerp(math.log(d0), math.log(d1), k))
        th = lerp(math.pi / 2, TH1, kth); sh = lerp(0.0, SH1, kth)
        return PondCam.aim(th, X, Y, dep, sh=sh)
    c0 = pond_cam(23.4 - 1e-6)                       # 23.4 秒起镜头不动、往上摇（地平线往下走）
    up = 0.06 * ((t - 23.4) / 0.6) ** 2 if t < 24.0 else 0.06 + 0.20 * (t - 24.0)        # 24 秒时往上摇的速度 0.20 弧度/秒
    return PondCam(c0.cx, c0.h, c0.cz, TH1 - up, F_POND, SH1)

# ---------------- 荷叶 ----------------
NV = 12                                      # 叶脉几道
NOTCH_A = math.pi / 2                         # 叶面坐标里缺口朝哪（朝下 = 朝尾巴 / 朝镜头）
LEAF_HUB = (0.03, -0.03)

def vein_list(seed):
    rs = np.random.RandomState(seed)
    out = []
    for k in range(NV):
        a = NOTCH_A + 0.16 + (2 * math.pi - 0.32) * (k + 0.5) / NV + rs.uniform(-0.05, 0.05)
        kind = k % 2
        out.append((a, 0.16 + rs.uniform(-0.02, 0.02), 1.32 if kind else 0.84 + rs.uniform(-0.04, 0.04), 0.040 + 0.012 * kind, kind))
    return out

def leaf_outline(veins, nw):
    """叶边一圈（叶面坐标，半径约 1）：两道脉中间鼓出去、脉上凹进来；缺口张开 nw。"""
    va = sorted([(v[0] - NOTCH_A) % (2 * math.pi) for v in veins])
    pts = []
    lo, hi = max(nw, 1e-3), 2 * math.pi - max(nw, 1e-3)
    pts.append((lo, 1.0))
    for i, a in enumerate(va):
        if lo + 0.05 < a < hi - 0.05: pts.append((a, 0.955))
        a2 = va[i + 1] if i + 1 < len(va) else None
        if a2 is not None:
            m = (a + a2) / 2
            if lo + 0.05 < m < hi - 0.05: pts.append((m, 1.045))
    pts.append((hi, 1.0))
    q = [(r * math.cos(NOTCH_A + a), r * math.sin(NOTCH_A + a)) for a, r in pts]
    n = len(q)
    q = [q[i] + ((1,) if i in (0, n - 1) else ()) for i in range(n)]
    hx, hy = LEAF_HUB
    if nw > 0.004:
        q.append((hx + 0.02 * math.cos(NOTCH_A), hy + 0.02 * math.sin(NOTCH_A), 1))
    return D.outline(q, 10)

def leaf_polar_l(lx, ly):
    hx, hy = LEAF_HUB
    vx, vy = lx - hx, ly - hy
    vh = vx * hx + vy * hy; hh = hx * hx + hy * hy
    r = (vh + np.sqrt(vh * vh + (1 - hh) * (vx * vx + vy * vy))) / (1 - hh)
    a = np.arctan2(vy + r * hy, vx + r * hx) % (2 * math.pi)
    return a, r

def pad_to_plane(pad, pts):
    """叶面坐标 → 水面坐标。"""
    p = np.asarray(pts, float)[:, :2]
    cr, sr = math.cos(pad['rot']), math.sin(pad['rot'])
    qx, qy = p[:, 0] * cr - p[:, 1] * sr, p[:, 0] * sr + p[:, 1] * cr
    return pad['x'] + pad['r'] * qx, pad['z'] - pad['r'] * qy

def plane_to_pad(pad, x, z):
    qx, qy = (x - pad['x']) / pad['r'], -(z - pad['z']) / pad['r']
    cr, sr = math.cos(pad['rot']), math.sin(pad['rot'])
    return qx * cr + qy * sr, -qx * sr + qy * cr

def to_screen(cam, pad, pts):
    x, z = pad_to_plane(pad, pts)
    X, Y = cam.proj(x, z)
    return [(float(a), float(b)) for a, b in zip(X, Y)]

LEAF_COL = dict(col=D.GREEN, lit=c(96, 168, 92), deep=c(14, 64, 50))
LEAF_GOLD = dict(col=c(206, 168, 46), lit=c(240, 206, 92), deep=c(110, 84, 18))
LEAF_NIGHT = dict(col=c(44, 36, 96), lit=c(128, 108, 220), deep=c(20, 16, 46))      # 夜那边的叶子：紫，和片头夜里的雪丘一个颜色

def draw_pad(img, cam, pad, t, open_=1.0, wing=None, blur=0.011):
    """画一片荷叶（透视，照 定标帧的 draw_leaf 的画法：每两道脉之间一个面，贴着一道脉暗、往另一道化开）。
    open_ / wing：13–14.4 秒从燕子身上张开时，叶面只露出两只翅膀方向的两把扇子。"""
    veins = pad['veins']; nw = pad.get('nw', 0.085)
    flat = pad.get('flat', 0.0)                    # 入秋：叶脉合上、叶面的褶子抹平，变成一块块软的金黄叶子（像一层层稻浪）
    nw = nw * (1 - flat)
    edge = to_screen(cam, pad, leaf_outline(veins, nw))
    E = np.asarray(edge)
    x0, y0 = E.min(0); x1, y1 = E.max(0)
    pad_b = 0.05 + 3 * blur
    with K.Win(max(x0 - pad_b, -0.01), max(y0 - pad_b, -0.01), min(x1 + pad_b, D.AR + 0.01), min(y1 + pad_b, 1.01)) as w:
        if w.empty: return
        im = w.of(img)
        m0 = K.shapes([edge])
        cuts = []
        for (a, r0, r1, wd, kind), gv in zip(veins, pad.get('vg', [1.0] * len(veins))):
            gv = gv * (1 - flat) ** 1.5
            if gv <= 0.01: continue
            rr = r0 + (r1 - r0) * gv
            A = (LEAF_HUB[0] * (1 - r0) + r0 * math.cos(a), LEAF_HUB[1] * (1 - r0) + r0 * math.sin(a))
            B = (LEAF_HUB[0] * (1 - rr) + rr * math.cos(a), LEAF_HUB[1] * (1 - rr) + rr * math.sin(a))
            cuts.append(to_screen(cam, pad, D.slit(A, B, wd * min(1.0, 0.4 + 0.6 * gv), 0.0, True)))
        mc = K.shapes(cuts) if cuts else 0.0
        tg = np.maximum(D.ground_t(D.split_d(FR.get('xb_b', 0.382)), 0.05), pad.get('day', 0.0))
        tgs = D.sstep(0.2, 0.8, tg) if np.ndim(tg) else tg
        m = m0 * (1 - mc * tgs)                        # 夜那边的叶子不开缝，一整块大形
        x, z, ok, tau = cam.unproj(D.X, D.Y)
        lx, ly = plane_to_pad(pad, x, z)
        a, r = leaf_polar_l(lx, ly)
        if wing is not None and open_ < 1.0:
            # 两把扇子：右边从 wing[0] 往两边展开，左边从 wing[1]；缺口在下（尾巴），头在上
            px = 1.0 / D.H / np.maximum(r * leaf_px(cam, pad), 1e-4)      # 一个像素是多少弧度
            def sector(c0, e_lo, e_hi):
                d_ = (a - c0 + math.pi) % (2 * math.pi) - math.pi
                return np.clip(np.minimum(d_ + e_lo, e_hi - d_) / px + 0.5, 0, 1)
            e = 0.16 + 0.84 * open_
            m = m * D.sstep(wing[1] - 0.04, wing[1] - 0.10, r)          # 从身子往翅尖长
            hR, hL = math.pi / 2 + wing[0], math.pi / 2 - wing[0]
            m = m * np.maximum(sector(wing[0], e * hR, e * (math.pi / 2 - wing[0])), sector(math.pi - wing[0], e * (math.pi / 2 - wing[0]), e * hR))
        va = np.array(sorted([v[0] % (2 * math.pi) for v in veins] + [(NOTCH_A - nw) % (2 * math.pi), (NOTCH_A + nw) % (2 * math.pi)]))
        i = np.searchsorted(va, a) - 1
        a0 = np.where(i < 0, va[-1] - 2 * math.pi, va[np.clip(i, 0, len(va) - 1)])
        a1 = np.where(i + 1 >= len(va), va[0] + 2 * math.pi, va[np.clip(i + 1, 0, len(va) - 1)])
        fr = np.clip((a - a0) / (a1 - a0), 0, 1)
        cx_, cy_ = cam.proj(pad['x'], pad['z'])
        sc = max(leaf_px(cam, pad), 1e-3)
        side = D.sstep(-0.9, 0.9, ((D.X - cx_) * D.LIGHT[0] + (D.Y - cy_) * D.LIGHT[1]) / sc)
        gold = pad.get('gold', 0.0)
        col = {k_: D.mix(LEAF_COL[k_], LEAF_GOLD[k_], gold) for k_ in LEAF_COL}
        col = {k_: D.mix(LEAF_NIGHT[k_], col[k_], tg[..., None] if np.ndim(tg) else tg) for k_ in col}
        L = K.Layer()
        L.fill(m, col['col'])
        pl0 = pad.get('pleat', 1.0)                      # 1：定标帧 3 的折扇褶子；0：近看的荷叶——浅碗形、叶脉是细的亮线
        pl = pl0 * tg                                    # 夜那边一律用后一种（简单的大形，不要折扇褶子）
        pf = (1 - flat)
        if np.max(pl) > 0:
            D.ink(L, m, (1 - fr) ** 1.6 * D.sstep(0.10, 0.45, r) * (1.05 - 0.45 * side), 0.95 * pf * pl, 0, 0.3, col['deep'])
            L.tint(m * 0.9 * pf * pl * D.spray(fr ** 2.2 * D.sstep(0.30, 0.75, r) * (0.35 + 0.65 * side), 0.3, 1, 0.3), col['lit'])
        if np.min(pl) < 1:
            q = (1 - pl) * (1 - flat)
            span_ = (a1 - a0)
            dv = np.minimum(fr, 1 - fr) * span_ * np.maximum(r, 1e-3)          # 离最近的叶脉多远（叶面单位）
            D.ink(L, m, D.sstep(0.95, 0.15, r) * (1.0 - 0.55 * side), 0.55 * q, 0, 0.4, col['deep'])                     # 碗：中间低、暗
            L.tint(m * q * (0.45 + 0.55 * tg) * D.spray((0.25 + 0.75 * side) * D.sstep(0.25, 0.92, r) * (0.55 + 0.45 * np.sin(np.pi * fr)), 0.3, 1, 0.5), col['lit'])   # 两道脉中间鼓起来、受光
            L.tint(m * q * 0.85 * tg * D.spray(D.sstep(0.15, 1.1, ((D.X - cx_) * D.LIGHT[0] + (D.Y - cy_) * D.LIGHT[1]) / (0.55 * sc)) * D.sstep(0.25, 0.80, r) * (0.55 + 0.45 * np.sin(np.pi * fr)), 0.3, 1, 0.7), c(228, 246, 204))   # 受光那半边一层淡的蜡光（亮部）
            vl = np.exp(-(dv / (0.004 + 0.009 * r)) ** 2) * D.sstep(0.06, 0.16, r) * D.sstep(1.0, 0.88, r)
            dlt = 0.11 * D.sstep(0.48, 1.0, r)                                    # 叶脉到外圈分叉（荷叶的脉是一分二的）
            vb = np.exp(-((np.minimum(fr, 1 - fr) * span_ - dlt) * np.maximum(r, 1e-3) / (0.003 + 0.006 * r)) ** 2) * D.sstep(0.50, 0.66, r) * D.sstep(1.0, 0.88, r)
            vl = np.maximum(vl * (1 - 0.5 * D.sstep(0.55, 0.9, r)), 0.75 * vb)
            L.tint(m * 0.6 * q * D.spray(vl, 0.3, 1, 0.3), D.mix(col['lit'], c(236, 240, 170), 0.35))                   # 叶脉：一道道细的亮线
            D.ink(L, m, np.exp(-((dv - 0.022) / 0.012) ** 2) * D.sstep(0.06, 0.2, r) * (fr > 0.5), 0.30 * q, 0, 0.3, col['deep'])   # 脉的一边一道浅影：凸起来
        D.ink(L, m, np.exp(-(r / 0.17) ** 2), 0.8 * pf, 1, 0.3, col['deep'])
        if flat > 0:
            # 抹平以后：上沿一道亮（受光的叶边翘起来），越往下（离镜头近、压在下一片底下）越暗
            D.ink(L, m, D.sstep(-0.1, 0.9, (D.Y - cy_) / max(sc * cam_squash(cam, pad), 1e-3)), 0.75 * flat, 0, 0.6, col['deep'])
            L.tint(m * 0.8 * flat * D.spray(D.edge(m0, 0, -1, 0.018 * sc, 0.016 * sc) * 1.4, 0.3, 1, 0.5), col['lit'])
        D.ink(L, m, D.rim(m0, 0.10 * sc, 0.07 * sc) * 1.2, 0.85, 1, 0.3, col['deep'])
        nt = (1 - tg) * (1 - flat)
        if np.max(nt) > 0.01:                        # 夜那边：一道受光的上沿，像片头夜里的雪丘
            L.tint(m * 0.85 * nt * D.spray(D.edge(m0, 0, -1, 0.06 * sc, 0.05 * sc) * 1.3, 0.3, 1, 0.5), col['lit'])
        D.comp(im, L, blur, D.sstep(-0.35, -0.85, (D.X - cx_) / sc - 0.6 * (D.Y - cy_) / sc))

def cam_squash(cam, pad):
    """这片叶子在画面上压扁成几成（竖 / 横）。"""
    d = max(cam.depth(pad['x'], pad['z']), 1e-3)
    return min(1.0, max(0.15, cam.h / math.hypot(cam.h, d)))

def leaf_px(cam, pad):
    """叶子半径在画面上大约多长（画面高）。"""
    return cam.f * pad['r'] / max(cam.depth(pad['x'], pad['z']), 1e-3)

# ---------------- 荷塘里的东西 ----------------
def hero_pad(t):
    veins = HERO_VEINS
    vg = []
    for k_, v in enumerate(veins):
        t0 = 15.0 + 0.06 * VEIN_ORDER[k_]
        vg.append(float(kf(t - t0, [(0, 0), (0.45, 0.85), (0.7, 1.0)])) if t > t0 else 0.0)     # 叶缝从叶心往外裂开（拉远时才裂，满屏时是凸起的叶脉）
    nw = 0.085 * ease(u01(t, 14.95, 15.45))
    shut = 1 - ease(u01(t, 21.9, 22.55))                  # 稻浪涌到跟前以前，叶缝合上（不从稻浪下沿露出蓝水）
    vg = [g_ * shut for g_ in vg]; nw *= shut
    bob = 0.015 * math.sin(2 * math.pi * t / 3.1) * ease(u01(t, 16.0, 17.0))
    return dict(x=0.0, z=0.0, r=(1.0 + bob) * (1 + 0.4 * ease(u01(t, 21.3, 23.4))), rot=hero_rot(t), veins=veins, vg=vg, nw=nw,
                gold=gold_at(t, 0.0), day=1 - ease(u01(t, 16.4, 17.4)), flat=0.0, pleat=ease(u01(t, 15.2, 16.9)))

HERO_VEINS = vein_list(5)
VEIN_ORDER = [5, 3, 7, 1, 9, 0, 11, 2, 10, 4, 8, 6]     # 叶脉长出来的先后（头那边先，往两边）

def gold_at(t, delay):
    return ease(u01(t, 21.3 + delay, 23.2 + delay))

# 别的荷叶：拉远以后在画面哪里（反算到水面上）、多大、怎么转、几秒浮出来
PADS_S = [(0.52, 0.70, 0.85, 0.6, 0.0), (1.28, 0.595, 0.78, 2.4, 0.0), (0.95, 0.545, 0.62, 4.0, 0.0), (2.18, 0.565, 0.85, 1.1, 0.0),
          (0.30, 0.975, 0.80, 4.9, 0.0, 1), (1.66, 0.535, 0.55, 5.2, 0.0)]

_cam_final = None
def cam_final():
    global _cam_final
    if _cam_final is None: _cam_final = PondCam.aim(TH1, *HERO_B, sh=SH1)
    return _cam_final

_pad_cache = {}
def pad_at_screen(X, Y, r):
    key = (X, Y, r)
    if key not in _pad_cache:
        cam = cam_final()
        x, z, ok, tau = cam.unproj(np.array([X]), np.array([Y]))
        _pad_cache[key] = (float(x[0]), float(z[0]))
    return _pad_cache[key]

def other_pads(t):
    out = []
    for i, (X, Y, r, rot, t0, *fg) in enumerate(PADS_S):          # PADS_C（合拢的金叶子）不画了，换成稻田
        x, z = pad_at_screen(X, Y, r)
        if t0 > 0:
            g = float(kf(t - t0, [(0, 0), (0.45, 1.06), (0.7, 1.0)])) if t > t0 else 0.0
        else:
            g = 1.0
        if g <= 0.01: continue
        grow = 1 + 0.55 * ease(u01(t, 21.3, 23.4)) if t0 == 0 else 1.0
        bob = 0.02 * math.sin(2 * math.pi * t / (2.7 + 0.3 * i) + i)
        veins = PAD_VEINS[i % len(PAD_VEINS)]
        flat = 0.0                                   # 不抹平了（像沙滩），金黄的荷叶被长起来的稻子盖住
        out.append(dict(x=x, z=z, r=r * g * grow, rot=rot + 0.10 * math.sin(2 * math.pi * t / 3.0 + i), veins=veins,
                        vg=[1.0] * len(veins), nw=0.085, gold=gold_at(t, 0.15 * (i % 4)), flat=flat, fg=bool(fg)))
    return out

PAD_VEINS = [vein_list(s_) for s_ in (11, 12, 13, 14)]

# ---------------- 稻田（照参考片 0:02–0:06 的沙丘，4–6 层大的稻浪；24 秒以后后段.py 接着用）----------------
# 每层是横在水面上的一道大稻浪：上沿一道软的弧（少量大的穗尖起伏），往下喷暗，越远越淡越扁；整片慢慢涌。
# 每层从自己的浪顶一直铺到前一层（更近那层）的根上，所以长好以后下面整片都是稻浪，看不到水。
# 层的位置按 paddy_rows_cam()（23.4 秒以后不动的那个镜头位置）定，水面坐标。
PADDY_D = [1.05, 1.75, 2.9, 4.9, 8.6, 16.0]      # 每层离镜头多远（水面上横着量）：0 最近
PADDY_ROWS = len(PADDY_D)
PADDY_H = [0.62, 0.60, 0.62, 0.66, 0.80, 1.10]   # 每层多高（水面单位；荷叶半径是 1）——远的高一点，画面上才不至于是一条线
PADDY_DAY = dict(col=c(224, 170, 48), lit=c(255, 226, 132), deep=c(78, 72, 20), mid=c(150, 128, 40))      # 金黄带一点绿褐，暗面偏橄榄
PADDY_NIGHT = dict(col=c(52, 42, 112), lit=c(150, 132, 240), deep=c(16, 12, 40), mid=c(36, 28, 84))
PADDY_T = (21.55, 23.55)                         # 从最远一层开始长，到最近一层长好
PADDY_P = 0.80                                   # 一团穗子在画面上大约多宽（近处；远处窄一点）
PADDY_AMP = [1.0, 0.95, 0.75, 0.45, 0.28, 0.20]
PADDY_SH = 1.15                                  # 浪面上大笔触的方向：从浪顶往左下压（风往右吹，稻子往右倒）

def paddy_grow(t, k):
    """第 k 层（0 最近）在 t 秒长了几成。最远一层先长。"""
    t0 = lerp(PADDY_T[0], PADDY_T[1] - 1.1, (PADDY_ROWS - 1 - k) / (PADDY_ROWS - 1))
    if k == 0: t0 -= 0.2                                 # 最近一层早一点，22.5–22.75 秒下沿不露蓝水（23.35 秒就全长好，24 秒不变）
    return float(kf(t - t0, [(0.0, 0.0), (0.75, 1.04), (1.1, 1.0)])) if t > t0 else 0.0

def paddy_rows_cam():
    return pond_cam(23.4 - 1e-6)

def paddy_clump(xs, t, k):
    """浪顶的「穗团」坐标：整数部分是第几团，小数部分 0–1 是在这一团里的位置。慢慢往右涌。"""
    d = PADDY_D[k]
    Pw = PADDY_P * (1.0 - 0.45 * D.sstep(1.5, 9.0, d)) * d / F_POND      # 水面单位（画面上近的宽、远的窄一点）
    x_ = xs - 0.045 * t * d ** 0.5
    return x_ / Pw + 0.22 * np.sin(0.9 * x_ / Pw + 1.7 * k)              # 每团宽窄不一样

def paddy_crest(xs, t, k, g):
    """第 k 层浪顶有多高（水面单位）。几团大的、圆的穗子（往右倒的弧），团和团之间一道 V 形的缝；底下一道大的慢起伏。"""
    ph = 1.9 * k + 0.7
    d = PADDY_D[k]
    f0 = 0.95 / d ** 0.55
    sw = np.sin(f0 * xs - 0.55 * t + ph) * 0.55 + np.sin(2.3 * f0 * xs + 0.35 * t + 2 * ph) * 0.20
    u = paddy_clump(xs, t, k)
    n = np.floor(u); fr = u - n
    pk = 0.70                                                             # 团顶偏右（往右倒）
    a = np.where(fr < pk, fr / pk, (1 - fr) / (1 - pk))
    arc = np.sqrt(np.clip(1 - (1 - a) ** 2, 0, 1))                        # 圆的团顶，团和团之间是尖的缝
    amp = 0.80 + 0.20 * np.sin(n * 2.39 + 1.3 * k)                        # 每团大小差一点
    flat = 1.0 / (1 + 0.10 * k)
    big = PADDY_AMP[k]                                                    # 近的几层团大，远的平一点（不碎）
    return PADDY_H[k] * (0.45 + 0.55 * g) * (0.50 + (0.46 * big * arc * amp + sw * 0.22) * flat)

def paddy(img, t, cam, xb, grow=None):
    """画稻田。cam：现在的镜头（PondCam）；xb：晨昏线；grow(t, k)：第 k 层长了几成（默认 paddy_grow，23.55 秒以后全长好）。
    t 只管稻浪慢慢涌和生长。浪顶是几团大的圆穗子，浪面上是被风压平的几道大笔触（喷枪），暗面偏橄榄。"""
    grow = paddy_grow if grow is None else grow
    c0 = paddy_rows_cam()
    yh = cam.horizon()
    for k in range(PADDY_ROWS - 1, -1, -1):          # 远的先画
        g = grow(t, k)
        if g <= 0.01: continue
        zr = c0.cz + PADDY_D[k]
        dep = cam.depth(0.0, zr)
        if dep < 0.05: continue
        half = (D.AR / 2 + 0.25) * dep / cam.f + 0.8
        xs = np.linspace(cam.cx - half, cam.cx + half, 900)
        zb = zr + 0.06 * PADDY_D[k] * np.sin(0.35 * xs / PADDY_D[k] ** 0.5 + 1.3 * k)
        hh = paddy_crest(xs, t, k, g)
        Xt, Yt = cam.proj3(xs, hh, zb)
        U = paddy_clump(xs, t, k)
        if k == 0:
            Yb = np.full_like(Yt, 1.2)
        else:
            zn = c0.cz + PADDY_D[k - 1]
            Xn, Yn = cam.proj(xs, zn + 0.06 * PADDY_D[k - 1] * np.sin(0.35 * xs / PADDY_D[k - 1] ** 0.5 + 1.3 * (k - 1)))
            Yb = np.interp(Xt, Xn, Yn)
        Yb = np.maximum(Yb, Yt + 1.0 / D.H)
        poly = list(zip(Xt.tolist(), Yt.tolist())) + list(zip(Xt[::-1].tolist(), Yb[::-1].tolist()))
        y0 = max(float(Yt.min()) - 0.03, yh - 0.02, -0.02); y1 = min(float(Yb.max()) + 0.04, 1.02)
        if y1 <= y0: continue
        with K.Win(-0.02, y0, D.AR + 0.02, y1) as w:
            if w.empty: continue
            im = w.of(img)
            m = K.shapes([poly])
            if not m.any(): continue
            yt = np.interp(D.X, Xt, Yt); yb = np.minimum(np.interp(D.X, Xt, Yb), 1.05)
            hgt = np.maximum(yb - yt, 2.0 / D.H)
            v = np.clip((D.Y - yt) / hgt, 0, 1.2)                                  # 0 浪顶，1 压到前一层底下
            # 浪面上的笔触：从每团穗子往左下压过去（风压平的方向），一团一道
            Hs = float(np.median(hgt))
            xs_ = D.X + PADDY_SH * (D.Y - yt) * np.minimum(1.0, 0.35 / max(Hs, 1e-3))
            us = np.interp(xs_, Xt, U)
            fs = us - np.floor(us)
            tg = D.ground_t(D.split_d(xb), 0.05)
            col = {k_: D.mix(PADDY_NIGHT[k_], PADDY_DAY[k_], tg[..., None]) for k_ in PADDY_DAY}
            hz = 0.60 * D.sstep(1.5, 16.0, PADDY_D[k])                         # 越远越淡
            if hz > 0:
                haze = D.mix(c(104, 92, 196), c(246, 214, 128), tg)
                col = {k_: D.mix(col[k_], haze, hz) for k_ in col}
            L = K.Layer()
            L.fill(m, col['col'])
            # 一团里：左边（朝光）亮，往右（压在下一团底下的那边）喷成绿褐、再喷成橄榄暗
            side = D.sstep(0.30, 0.98, fs)
            L.tint(m * 0.75 * D.spray(side * D.sstep(-0.1, 0.45, v), 0.3, 0, 0.8), col['mid'])
            D.ink(L, m, (side ** 1.8) * D.sstep(0.05, 0.60, v), 0.90 * (1 - 0.4 * hz) * PADDY_AMP[k] ** 0.5, 1, 0.6, col['deep'])
            D.ink(L, m, D.sstep(0.35, 1.0, v) ** 1.3, 0.85 * (1 - 0.4 * hz), 0, 0.6, col['deep'])               # 往下喷暗（大块）
            L.tint(m * 0.80 * D.spray(D.sstep(0.55, 0.0, fs) * D.sstep(0.50, 0.0, v) * (0.55 + 0.45 * tg), 0.3, 1, 0.7), col['lit'])   # 每团朝光那边一大块软亮
            gn = grow(t, k - 1) if k > 0 else 1.0
            fade = ease(min(g / 0.6, 1.0)) * (D.sstep(1.02, 0.55, v) * (1 - ease(min(gn, 1.0))) + ease(min(gn, 1.0)))
            L.c *= fade[..., None]; L.a *= fade
            D.comp(im, L, 0.003 + 0.010 * min(1.0, 1.2 / max(dep, 0.6)) ** 2,
                   D.sstep(0.2, 0.8, v))                                                                      # 浪顶硬，往下虚

# ---------------- 水 ----------------
WATER, WATER_N = c(62, 138, 214), c(30, 30, 120)
WATER_FAR, WATER_DEEP = c(160, 206, 236), c(26, 70, 150)

RIPPLES = [  # 画面上哪里（拉远以后的镜头下反算到水面上）、几秒开始、最大半径（水面单位）、多久
    (1.74, 0.625, 16.4, 0.8, 1.8), (1.74, 0.625, 17.0, 0.6, 1.6), (0.70, 0.78, 16.9, 0.6, 1.5), (2.05, 0.68, 17.5, 0.6, 1.6),
    (1.15, 0.90, 18.1, 0.6, 1.4), (0.40, 0.66, 18.6, 0.6, 1.5), (1.70, 0.74, 19.0, 0.7, 1.7), (0.95, 0.70, 19.6, 0.6, 1.5),
    (2.10, 0.92, 20.1, 0.6, 1.5), (0.30, 0.95, 20.6, 0.6, 1.5), (1.30, 0.66, 21.0, 0.6, 1.6), (0.75, 0.88, 21.5, 0.5, 1.4),
    (1.20, 0.60, 15.2, 0.5, 1.3), (1.00, 0.45, 15.7, 0.4, 1.2)]

def water(img, t, cam, xb):
    yh = cam.horizon()
    with K.Win(-0.01, max(yh - 0.01, -0.01), D.AR + 0.01, 1.01) as w:
        if w.empty: return
        im = w.of(img)
        x, z, ok, tau = cam.unproj(D.X, D.Y)
        okf = ok.astype(F)
        if yh > -5: okf = okf * D.sstep(0.0, 1.2 / D.H, D.Y - yh)
        fog = D.sstep(6.0, 30.0, tau)
        d = D.split_d(xb); tg = np.maximum(D.sstep(-0.10, 0.01, d), 1 - ease(u01(t, 16.2, 17.2)))     # 叶子铺满时叶缝里都是白天的蓝
        day = D.mix(WATER, WATER_DEEP, D.sstep(0.70, 1.0, D.Y))
        col = D.mix(D.mix(c(16, 18, 60), WATER_N, 0.8), day, D.spray(tg, 0.3, 0, 0.6))
        col = D.mix(col, D.mix(c(70, 70, 170), WATER_FAR, tg), D.spray(fog, 0.3, 1, 0.8))
        # 水面上斜的亮条（参考片 0:49 的湖），慢慢漂
        sh_ = np.sin(1.25 * x + 0.62 * z + 0.30 * t) * 0.6 + np.sin(0.55 * x - 0.9 * z - 0.22 * t + 1.3) * 0.4
        st = D.sstep(0.35, 0.95, sh_) * (1 - fog)
        col = D.mix(col, D.mix(c(96, 100, 210), c(176, 218, 244), tg), 0.60 * D.spray(st, 0.3, 1, 0.7))
        st2 = D.sstep(0.80, 1.0, sh_) * (1 - fog)                          # 亮条中间一道奶白（参考片湖面那种亮）
        col = D.mix(col, D.mix(c(150, 140, 230), c(236, 244, 236), tg), 0.55 * D.spray(st2, 0.3, 1, 0.6))
        # 远处贴着地平线一道亮的水边（参考片 0:52 湖的远沿）
        if yh > -5:
            rim_ = np.exp(-((D.Y - yh - 0.012) / 0.010) ** 2) + 0.5 * D.sstep(0.09, 0.0, D.Y - yh)
            col = D.mix(col, D.mix(c(130, 120, 230), c(226, 246, 248), tg), np.clip(0.85 * D.spray(rim_, 0.3, 1, 0.6), 0, 1))
        # 水波：一圈一圈荡开
        rings = np.zeros(D.X.shape, F)
        for rX, rY, t0, rm, life in RIPPLES:
            u = (t - t0) / life
            if not (0 < u < 1): continue
            rx, rz = pad_at_screen(rX, rY, 0.0)
            R_ = rm * (1 - (1 - u) ** 2)
            dist = np.hypot(x - rx, z - rz)
            wr = 0.025 + 0.02 * u
            amp = (1 - u) ** 1.3
            rings += amp * (np.exp(-((dist - R_) / wr) ** 2) + 0.6 * np.exp(-((dist - 0.62 * R_) / wr) ** 2) * (u > 0.15))
        rings = np.clip(rings, 0, 1) * (1 - fog)
        col = D.mix(col, D.mix(c(150, 140, 240), c(214, 236, 246), tg), 0.8 * D.spray(rings, 0.3, 1, 0.3))
        # 太阳在水里的倒影：一条条横的亮条
        col = sun_reflect(col, t, cam, tg)
        im[:] = im * (1 - okf[..., None]) + col * okf[..., None]

def sun_reflect(col, t, cam, tg):
    S_ = FR.get('sun')
    if not S_: return col
    cx, cy, R_, kref, hue = S_
    yh = cam.horizon()
    if yh < 0: return col
    out = col
    for k_ in range(7):
        y = yh + 0.012 + 0.024 * k_ * (1 + 0.25 * k_)
        hw = R_ * (0.95 - 0.11 * k_) * (0.85 + 0.15 * math.sin(2 * math.pi * t / 1.3 + k_ * 1.7))
        if hw <= 0.01: continue
        xc = cx + 0.025 * math.sin(2 * math.pi * t / 1.7 + k_ * 2.1)
        th_ = 0.006 + 0.002 * k_
        bar = np.exp(-((D.Y - y) / th_) ** 4) * D.sstep(hw, hw * 0.6, np.abs(D.X - xc))
        out = D.mix(out, hue, kref * (0.85 - 0.09 * k_) * D.spray(bar, 0.3, 1, 0.3))
    return out

# ---------------- 鱼（水下游）----------------
FISH = [  # 绕哪里游（x, z）、绕多大（a, b）、一圈几秒、起始相位、大小、颜色（位置在 fish_home 里按画面反算）
    (0.80, 0.80, 0.9, 0.45, 9.0, 0.0, 0.30, c(240, 226, 176)), (1.35, 0.70, 0.8, 0.4, 7.5, 2.0, 0.27, c(40, 36, 150)),
    (0.45, 0.62, 0.9, 0.45, 8.5, 4.0, 0.30, c(236, 110, 50)), (1.10, 0.95, 0.7, 0.4, 6.5, 1.0, 0.25, c(130, 96, 214)),
    (1.95, 0.60, 1.0, 0.45, 10.0, 3.0, 0.32, c(240, 226, 176)), (0.25, 0.85, 0.6, 0.3, 6.0, 5.0, 0.24, c(40, 36, 150))]

def fish_pts(L_, wig):
    n = 14; s_ = np.linspace(0, 1, n)
    cl = np.stack([L_ * (0.5 - s_), 0.05 * L_ * np.sin(math.pi * s_ * 1.2 + wig) * s_], 1)
    wd = L_ * 0.24 * np.sin(np.pi * np.clip(s_ * 1.05, 0, 1)) ** 0.7
    body = D.ribbon(cl, wd + 1e-4)
    tb = cl[-1]
    tail = [(tb[0] + 0.02 * L_, tb[1]), (tb[0] - 0.22 * L_, tb[1] + 0.16 * L_ + 0.05 * L_ * math.sin(wig)),
            (tb[0] - 0.15 * L_, tb[1]), (tb[0] - 0.22 * L_, tb[1] - 0.16 * L_ + 0.05 * L_ * math.sin(wig))]
    return [body, tail]

def fishes(img, t, cam):
    yh = cam.horizon()
    for i, (fX, fY, fa, fb, per, ph, sz, col) in enumerate(FISH):
        fx, fz = pad_at_screen(fX, fY, 0.0)
        ang = 2 * math.pi * t / per + ph
        x = fx + fa * math.cos(ang); z = fz + fb * math.sin(ang)
        hd = math.atan2(fb * math.cos(ang), -fa * math.sin(ang))     # 往哪游（水面坐标）
        polys = []
        for q in fish_pts(sz, 2 * math.pi * t / 0.6 + i):
            q = np.asarray(q, float)
            cr, sr = math.cos(hd), math.sin(hd)
            px = x + q[:, 0] * cr - q[:, 1] * sr; pz = z + q[:, 0] * sr + q[:, 1] * cr
            X, Y = cam.proj(px, pz)
            if np.any(cam.depth(px, pz) < 0.05): break
            polys.append(list(zip(X.tolist(), Y.tolist())))
        else:
            E = np.concatenate([np.asarray(p) for p in polys])
            if E[:, 1].max() < yh or E[:, 0].max() < -0.05 or E[:, 0].min() > D.AR + 0.05: continue
            with K.Win(E[:, 0].min() - 0.03, max(E[:, 1].min() - 0.03, yh), E[:, 0].max() + 0.03, E[:, 1].max() + 0.03) as w:
                if w.empty: continue
                im = w.of(img)
                m = K.shapes(polys)
                tg = D.sstep(-0.10, 0.01, D.split_d(FR['xb_b']))
                L = K.Layer()
                L.fill(m, D.mix(D.mix(col, c(30, 30, 90), 0.6), col, tg))
                L.tint(m * 0.6 * D.spray(D.rim(m, 0.01, 0.008) * 1.3, 0.3, 0, 0.3), c(20, 30, 90))
                L.c *= 0.78; L.a *= 0.78                   # 在水下：淡一点
                D.comp(im, L, 0.0025)

# 鱼跳出水面又落回去（落水溅一圈水波）。画面上从哪跳到哪（拉远以后的镜头下反算到水面）、几秒、多久、多高、多大、颜色
FISH_JUMP = [(0.98, 0.80, 1.30, 0.72, 18.6, 0.70, 0.62, 0.58, c(240, 120, 52)),
             (1.80, 0.68, 2.14, 0.65, 20.7, 0.72, 0.70, 0.62, c(244, 232, 190))]
RIPPLES += [(X0, Y0, t0, 0.5, 1.4) for X0, Y0, X1, Y1, t0, du, *_ in FISH_JUMP] + [(X1, Y1, t0 + du, 0.7, 1.6) for X0, Y0, X1, Y1, t0, du, *_ in FISH_JUMP]

def fish_jumps(img, t, cam):
    for X0, Y0, X1, Y1, t0, du, hgt, sz, col in FISH_JUMP:
        x0, z0 = pad_at_screen(X0, Y0, 0.0); x1, z1 = pad_at_screen(X1, Y1, 0.0)
        u = (t - t0) / du
        drops = []
        for tt0, (sx, sz_) in ((t0, (x0, z0)), (t0 + du, (x1, z1))):            # 出水、落水各溅几滴
            v = (t - tt0) / 0.42
            if 0 < v < 1:
                for j in range(6):
                    a_ = math.pi * (0.15 + 0.7 * j / 5)
                    dx_, dy_ = 0.22 * math.cos(a_) * v, 0.30 * math.sin(a_) * v - 0.55 * v * v
                    X_, Y_ = cam.proj3(sx + dx_, max(dy_, 0.0), sz_)
                    r_ = 0.016 * cam.f / max(cam.depth(sx, sz_), 0.1) * (1 - v)
                    if r_ * D.H > 0.6: drops.append(D.ellipse_pts(float(X_), float(Y_), r_, r_, n=10))
        if drops:
            P_ = np.concatenate([np.asarray(q) for q in drops])
            with K.Win(P_[:, 0].min() - 0.02, P_[:, 1].min() - 0.02, P_[:, 0].max() + 0.02, P_[:, 1].max() + 0.02) as w:
                if not w.empty: D.put(w.of(img), K.shapes(drops) * 0.9, c(236, 246, 250))
        if not (0 < u < 1): continue
        def at(uu):
            return lerp(x0, x1, uu), 4 * hgt * uu * (1 - uu) - 0.10 * sz, lerp(z0, z1, uu)
        p0 = cam.proj3(*at(u)); p1 = cam.proj3(*at(min(u + 0.02, 1.0))); pm = cam.proj3(*at(max(u - 0.02, 0.0)))
        X, Y = float(p0[0]), float(p0[1])
        ang = math.atan2(float(p1[1]) - float(pm[1]), float(p1[0]) - float(pm[0]))
        sc = cam.f / max(cam.depth(*at(u)[::2]), 0.1)
        polys = [D.place([tuple(q) for q in np.asarray(pp)[:, :2]], X, Y, sc, ang) for pp in fish_pts(sz, 2 * math.pi * t / 0.35)]
        E = np.concatenate([np.asarray(q) for q in polys])
        yh = cam.horizon()
        with K.Win(E[:, 0].min() - 0.03, E[:, 1].min() - 0.03, E[:, 0].max() + 0.03, E[:, 1].max() + 0.03) as w:
            if w.empty: continue
            im = w.of(img)
            m = K.shapes(polys)
            wy = cam.proj(*at(u)[::2])[1]                                    # 水面在这里的高度：水下的那截淡一点
            under = D.sstep(float(wy) - 0.004, float(wy) + 0.004, D.Y)
            L = K.Layer()
            L.fill(m, col)
            L.tint(m * 0.8 * D.spray(D.rim(m, 0.012, 0.009) * 1.4, 0.3, 0, 0.3), D.mix(col, c(120, 40, 30), 0.6))
            L.tint(m * 0.7 * D.spray(D.edge(m, 0, -1, 0.008, 0.006) * 1.3, 0.3, 1, 0.3), c(255, 246, 220))
            L.c *= (1 - 0.55 * under)[..., None]; L.a *= 1 - 0.55 * under
            D.comp(im, L, 0.0015)

# ---------------- 荷花：从水里长出来、开 ----------------
LOTUS = dict(X=1.74, Y=0.62, t0=16.2)
PET_C, PET_P, PET_D = c(250, 236, 226), c(244, 150, 190), c(214, 84, 150)

def lotus(img, t, cam):
    x, z = pad_at_screen(LOTUS['X'], LOTUS['Y'], 0.0)
    if t < LOTUS['t0']: return
    bx, by = cam.proj(x, z); bx, by = float(bx), float(by)
    dep = cam.depth(x, z)
    if dep < 0.05: return
    sc = cam.f / dep                                         # 1 个水面单位在画面上多长
    u = t - LOTUS['t0']
    stem = 1.35 * float(kf(u, [(0, 0), (0.6, 1.08), (0.85, 1.0)]))
    bud = float(kf(u, [(0.3, 0), (0.8, 1.1), (1.0, 1.0)])) if u > 0.3 else 0.0
    opn = float(kf(u, [(0.95, 0), (1.4, 0.75), (1.65, 1.08), (1.9, 1.0)])) if u > 0.95 else 0.0
    close = ease(u01(t, 21.5, 22.6))                          # 入秋：花瓣收起来，花往下沉进叶子里
    opn *= 1 - 0.8 * close
    sink = ease(u01(t, 22.0, 23.4))                            # 花收起来、沉进合拢的叶子里
    if sink >= 0.999: return
    stem *= 1 - sink; bud *= 1 - 0.6 * sink
    sway = 0.10 * math.sin(2 * math.pi * t / 1.9) + 0.03 * math.sin(2 * math.pi * t / 0.7)      # 被风吹着晃
    hs = 0.95 * sc * stem
    top = (bx + sway * hs, by - hs)
    polys = [D.ribbon(D.bez([(bx, by), (bx + 0.3 * sway * hs, by - 0.5 * hs), top], 16), D.taper(16, 0.045 * sc, 0.030 * sc))]
    pets = []
    if bud > 0:
        ps = 0.55 * sc * bud
        for k_, (ang0, ang1, ln, back) in enumerate([(0, 0, 1.0, 1), (-0.10, -0.55, 0.95, 1), (0.10, 0.55, 0.95, 1),
                                                       (-0.18, -1.05, 0.85, 0), (0.18, 1.05, 0.85, 0), (-0.05, -0.28, 1.0, 0), (0.05, 0.28, 1.0, 0)]):
            ang = lerp(ang0, ang1, opn) + 0.02 * math.sin(2 * math.pi * t / 1.9 + k_)
            tip = (top[0] + math.sin(ang) * ps * ln, top[1] - math.cos(ang) * ps * ln)
            base = (top[0], top[1] + 0.02 * ps)
            cl = D.bez([base, ((base[0] + tip[0]) / 2 + 0.12 * ps * math.sin(ang), (base[1] + tip[1]) / 2), tip], 18)
            wd = 0.34 * ps * np.sin(np.pi * np.linspace(0.02, 1, 18)) ** 0.75 * (1 - 0.35 * np.linspace(0, 1, 18) ** 3)
            pets.append((back, D.ribbon(cl, wd + 1e-4)))
    allp = np.concatenate([np.asarray(q) for q in polys + [p for _, p in pets]])
    with K.Win(allp[:, 0].min() - 0.05, allp[:, 1].min() - 0.05, allp[:, 0].max() + 0.05, allp[:, 1].max() + 0.03) as w:
        if w.empty: return
        im = w.of(img)
        tg = D.sstep(-0.10, 0.01, D.split_d(FR['xb_b']))
        L = K.Layer()
        ms = K.shapes(polys)
        L.fill(ms, D.mix(c(30, 60, 70), c(40, 120, 80), tg))
        L.tint(ms * 0.8 * D.spray(D.rim(ms, 0.008, 0.006) * 1.4, 0.3, 0, 0.3), c(14, 56, 44))
        mpa = np.zeros_like(ms)
        for layer in (1, 0):
            mp = K.shapes([p for b_, p in pets if b_ == layer])
            mpa = np.maximum(mpa, mp)
            if not mp.any(): continue
            L.fill(mp, D.mix(c(120, 90, 180), PET_C, tg))
            hb = D.sstep(top[1] + 0.01, top[1] - 0.30 * sc * bud, D.Y)              # 越往花瓣尖越粉
            L.tint(mp * 0.9 * D.spray(hb, 0.3, 1, 0.75), D.mix(c(150, 100, 210), PET_P, tg))
            L.tint(mp * 0.85 * D.spray(D.rim(mp, 0.012, 0.009) * 1.3 * (0.6 + 0.4 * layer), 0.3, 0, 0.3), D.mix(c(90, 60, 160), PET_D, tg))
        D.comp(im, L, 0.0075, D.away(np.maximum(ms, mpa), 0.016, 0.012))      # 背光那边喷开

# ---------------- 天：夏至的蓝 → 秋分的芥末黄 ----------------
SKY_S, SKY_A = K.sky_params(D.P3), K.sky_params(D.P4)

def xb_b(t): return lerp(0.382, 0.5, ease(u01(t, 21.0, 23.8)))

def sky_b(img, t, cam):
    k = ease(u01(t, 21.2, 23.6))
    P = K.mixP(SKY_S, SKY_A, k)
    P['xb'] = xb_b(t)
    yh = cam.horizon()
    yref = yh if yh > -5 else -5
    v = (D.Y - yref)
    hi_ = D.spray(D.sstep(-0.02, -0.55, v), 0.3, 0, 0.8)
    blue = D.mix(c(150, 206, 238), c(36, 96, 200), hi_)
    must = D.mix(c(204, 168, 52), c(124, 98, 16), hi_)
    fr_ = lerp(-0.15, 1.9, ease(u01(t, 21.2, 23.5)))                  # 芥末黄从晨昏线往右漫过去（一大片喷枪过渡）
    dayc = D.mix(blue, must, D.spray(D.sstep(fr_, fr_ - 0.55, D.split_d(P['xb'])), 0.3, 1, 0.85))
    sky_soft(img, P, dayc, 0.14, 0.026)                 # 白天那边也喷开一点
    for i, (sx, sy, ss) in enumerate(D.P3['stars']):
        sy_ = sy + (yh - YH1)                         # 星星跟着地平线走（镜头往上摇时一起往下）
        if sy_ < -0.05 or sy_ > yh - 0.03: continue
        tw = math.sin(2 * math.pi * t / K.STAR_PERIOD[i % 4])
        K.star(img, sx, sy_, ss * (1 + 0.2 * tw), 1 + 0.45 * tw, fine=True)

# ---------------- 亮云（照参考片 0:52，奶白的大云、粉的喷边）----------------
# 每朵：左右两头（画面 x）、底边离地平线多高、多厚、几个鼓包（中心 0–1、宽、高）、每秒往左漂多少
CLOUDS = [(1.30, 2.45, 0.030, 0.150, [(0.22, 0.30, 0.85), (0.55, 0.32, 1.0), (0.84, 0.22, 0.70)], 0.018),
          (1.80, 2.42, 0.250, 0.090, [(0.30, 0.40, 1.0), (0.72, 0.30, 0.75)], 0.040),
          (0.62, 1.05, 0.160, 0.060, [(0.35, 0.45, 1.0), (0.75, 0.30, 0.6)], 0.032)]
CLOUD_C, CLOUD_P, CLOUD_N = c(250, 244, 222), c(244, 150, 214), c(64, 52, 140)

def cloud_poly(x0, x1, yb, h, humps, n=60):
    us = np.linspace(0, 1, n)
    top = []
    for u in us:
        b = sum(hh * math.exp(-((u - cu) / (0.5 * wu)) ** 2) for cu, wu, hh in humps)
        end = math.sqrt(max(0.0, 1 - (2 * u - 1) ** 8))
        top.append((x0 + (x1 - x0) * u, yb - h * (0.35 + 0.65 * min(b, 1.1)) * end))
    bot = [(x0 + (x1 - x0) * u, yb + 0.006 * math.sin(9 * u) * math.sqrt(max(0.0, 1 - (2 * u - 1) ** 8))) for u in us[::-1]]
    return top + bot

def clouds_b(img, t, cam, xb):
    """天上的亮云：贴着地平线（跟着镜头摇），慢慢往左漂。白天那边奶白、底边喷粉；夜那边深紫、上沿一道淡紫。"""
    yh = cam.horizon()
    if yh < 0.05: return
    for x0, x1, dy, h, humps, v in CLOUDS:
        sh_ = -v * (t - 16.0)
        poly = cloud_poly(x0 + sh_, x1 + sh_, yh - dy, h, humps)
        P_ = np.asarray(poly)
        with K.Win(P_[:, 0].min() - 0.05, P_[:, 1].min() - 0.05, P_[:, 0].max() + 0.05, P_[:, 1].max() + 0.05) as w:
            if w.empty: continue
            im = w.of(img)
            m = K.shapes([poly])
            tg = D.sstep(-0.10, 0.01, D.split_d(xb))
            L = K.Layer()
            L.fill(m, D.mix(CLOUD_N, CLOUD_C, tg))
            low = D.sstep(-0.55, 0.15, (D.Y - (yh - dy)) / h)                      # 越往底边越粉
            L.tint(m * 0.9 * D.spray(low * (0.5 + 0.5 * D.edge(m, 0, 1, 0.03, 0.025)), 0.3, 1, 0.7), D.mix(c(110, 80, 190), CLOUD_P, tg))
            L.tint(m * 0.6 * D.spray(D.edge(m, 0.7, -0.7, 0.02, 0.02) * (1 - tg), 0.3, 1, 0.5), c(150, 130, 230))
            D.comp(im, L, 0.010)

# ---------------- 太阳 → 西瓜 ----------------
CUT_DIR = -1.22                               # 那一刀的方向（弧度）：改成差不多竖着切（斜 45 度像「禁止」标志）

def sun_y(t, yh):
    """太阳的圆心：拉远时在天上；18.5–19.1 落到水面（下沿碰到地平线）；21.6 以后沉下去。"""
    up = float(kf(t, [(16.0, 0.34), (18.4, 0.32), (19.15, 0.205), (21.5, 0.205), (23.3, -0.26)])) if t > 16 else 0.34
    return yh - up

def cut_state(t):
    knife = u01(t, T_CUT, T_CUT + 0.25)                     # 刀走到哪（0–1）
    flash = (1 - ease(u01(t, T_CUT + 0.25, T_CUT + 0.6))) if t > T_CUT else 0.0
    gap = float(kf(t, [(T_CUT + 0.1, 0.0), (T_CUT + 0.42, 1.10), (T_CUT + 0.7, 0.96), (T_CUT + 0.95, 1.0), (21.0, 1.06), (22.4, 1.18)])) if t > T_CUT + 0.1 else 0.0   # 两半真的分开（0–1，见 melon_half）
    face = ease(u01(t, T_CUT + 0.12, T_CUT + 0.75))           # 切面从刀口往外变成瓜瓤
    rind = ease(u01(t, T_CUT + 0.30, T_CUT + 0.95))
    seeds = [0.0] * 5
    for n, i in enumerate(K.SEED_ORDER):
        tt = t - (T_CUT + 0.85 + 0.125 * n)
        seeds[i] = float(kf(tt, [(0.0, 0.0), (0.125, 1.28), (0.25, 0.93), (0.375, 1.0)])) if tt > 0 else 0.0
    return dict(knife=knife, flash=flash, gap=gap, face=face, rind=rind, seeds=seeds)

MELON_SEP, MELON_SLIDE, MELON_TILT = 0.50, 0.20, 0.30      # 两半分开多远、顺着刀口错开多少（半径的几成）、各自往外转多少（弧度）

def melon_half(sd, cx, cy, gap, t=0.0):
    """切开以后的一半（sd = ±1）：圆心挪到哪、转了多少。gap 0–1：分开了几成。"""
    nx, ny = -math.sin(CUT_DIR), math.cos(CUT_DIR)
    ux, uy = math.cos(CUT_DIR), math.sin(CUT_DIR)
    R_ = D.R
    rock = 0.10 * math.sin(2 * math.pi * (t - T_CUT) / 1.9 + (0 if sd > 0 else 1.9)) * min(gap, 1.0)      # 两半像浮在水上，明显地晃
    ox = cx + sd * (nx * MELON_SEP * R_ / 2 + ux * MELON_SLIDE * R_ / 2) * gap
    oy = cy + sd * (ny * MELON_SEP * R_ / 2 + uy * MELON_SLIDE * R_ / 2) * gap + 0.06 * R_ * gap * (1 if sd > 0 else 0.4)
    oy += 0.012 * math.sin(2 * math.pi * (t - T_CUT) / 1.9 + (0.8 if sd > 0 else 2.7)) * min(gap, 1.0)       # 一起一伏
    return ox, oy, sd * MELON_TILT * gap + rock

def seed_home(i, cx, cy, gap, t=0.0):
    a = i * 2 * math.pi / 5 + 0.35
    px, py = D.P3['seed_r'] * D.R * math.cos(a), D.P3['seed_r'] * D.R * math.sin(a)
    nx, ny = -math.sin(CUT_DIR), math.cos(CUT_DIR)
    sd = 1 if px * nx + py * ny > 0 else -1
    if not gap: return cx + px, cy + py, a
    ox, oy, ph = melon_half(sd, cx, cy, gap, t)
    cr, sr = math.cos(ph), math.sin(ph)
    return ox + px * cr - py * sr, oy + px * sr + py * cr, a + ph

def sun_melon(img, t, cy):
    R_ = D.R; cx = D.CX
    st = cut_state(t)
    xb = FR['xb_b']
    hue_sun = D.mix(c(250, 150, 40), c(250, 200, 70), 0.3)
    FR['sun'] = (cx, cy, R_, 0.0 if t > 22.9 else (1 - ease(u01(t, 21.6, 22.9))) * ease(u01(t, 18.4, 19.1)), D.mix(hue_sun, c(236, 90, 80), st['face']))
    if cy - R_ > 1.05 or cy + R_ < -0.05: return
    if t < T_CUT + 0.1:
        D.CY = cy
        K.circle(img, xb, K.CIR3)
        D.CY = 0.44
    else:
        nx, ny = -math.sin(CUT_DIR), math.cos(CUT_DIR)
        with K.Win(cx - R_ - 0.12, cy - R_ - 0.12, cx + R_ + 0.12, cy + R_ + 0.12) as w:
            im = w.of(img)
            L = K.Layer()
            sft = 0.8 / D.H
            for sd in (1, -1):
                ox, oy, ph = melon_half(sd, cx, cy, st['gap'], t)
                cr, sr = math.cos(ph), math.sin(ph)
                dx, dy = (D.X - ox) * cr + (D.Y - oy) * sr, -(D.X - ox) * sr + (D.Y - oy) * cr      # 转回这一半自己的坐标
                half = D.sstep(-sft, sft, sd * (dx * nx + dy * ny))
                m = D.sstep(R_ + sft, R_ - sft, np.hypot(dx, dy)) * half
                r = np.hypot(dx, dy)
                u = (dx * D.LIGHT[0] + dy * D.LIGHT[1]) / R_
                dcut = np.abs(dx * nx + dy * ny)                         # 离刀口多远
                kface = D.sstep(st['face'] * R_ * 1.15 - 0.02, st['face'] * R_ * 1.15, dcut) if st['face'] < 1 else np.zeros_like(dcut)
                kface = 1 - kface
                # 太阳的面
                L.fill(m, D.RED)
                L.tint(m * (1 - kface) * 0.95 * D.spray(D.sstep(-0.25, 0.95, u), 0.3, 1, 0.3), K.CIR3['sun_light'])
                # 瓜的切面：瓜瓤、白瓤、瓜皮（从刀口往外换过去）
                L.tint(m * kface * 0.85 * D.spray(D.sstep(0.05, 0.95, u), 0.3, 1, 0.3), D.P3['flesh_light'])
                rk = st['rind']
                # 瓜瓤往外喷深，白瓤、瓜皮是喷出来的过渡（不是两道硬的细环）
                L.tint(m * kface * 0.55 * D.spray(D.sstep(0.35 * R_, 0.85 * R_, r) * D.sstep(0.5, -0.6, u), 0.3, 0, 0.8), c(176, 34, 44))
                if rk > 0:
                    ring_p = m * kface * D.sstep(R_ * (1 - 0.21 * rk), R_ * (1 - 0.13 * rk), r)
                    ring_r = m * kface * D.sstep(R_ * (1 - 0.115 * rk), R_ * (1 - 0.075 * rk), r)
                    L.tint(ring_p * D.spray(ring_p, 0.3, 1, 0.6), D.P3['pith'])
                    L.tint(ring_r * D.spray(ring_r, 0.3, 0, 0.6), D.P3['rind'])
                    L.tint(ring_r * 0.7 * D.spray(D.sstep(0.2, -0.8, u), 0.3, 0, 0.7), c(10, 60, 40))          # 瓜皮背光那边更深
                # 刀口那条直边：一道喷的暗，看得出是切开的两半
                L.tint(m * kface * 0.6 * D.spray(np.exp(-(dcut / 0.032) ** 2) * (st['gap'] > 0.02), 0.3, 0, 0.6), c(170, 40, 34))
            seeds = []
            for i in range(5):
                g = st['seeds'][i]
                if g <= 0.01 or t > SEED_FLY[i]: continue
                sx, sy, a = seed_home(i, cx, cy, st['gap'], t)
                seeds.append(D.place(K.SEED_PTS, sx, sy, D.P3['seed_size'] * g, a))
            if seeds:
                ms_ = np.clip(K.gblur(K.shapes_fine(seeds), 0.0022) * 1.3, 0, 1)
                L.tint(ms_, c(36, 22, 26))                                    # 籽也是软的
            D.comp(im, L, 0.012, D.sstep(-0.1, -0.9, ((D.X - cx) * D.LIGHT[0] + (D.Y - cy) * D.LIGHT[1]) / R_))
    # 刀光：一道奶白的细光斜着划过去
    if T_CUT < t < T_CUT + 0.6:
        ux, uy = math.cos(CUT_DIR), math.sin(CUT_DIR)
        L0 = 1.5 * R_
        k_ = st['knife']
        p0 = (cx + ux * L0, cy + uy * L0)
        p1 = (cx + ux * L0 * (1 - 2 * k_), cy + uy * L0 * (1 - 2 * k_))
        with K.Win(cx - L0 - 0.1, cy - L0 - 0.1, cx + L0 + 0.1, cy + L0 + 0.1) as w:
            im = w.of(img)
            n_ = np.array([-uy, ux])
            dx, dy = D.X - cx, D.Y - cy
            along = dx * ux + dy * uy; across = dx * n_[0] + dy * n_[1]
            seg = D.sstep(L0 + 0.01, L0 - 0.02, along) * D.sstep(L0 * (1 - 2 * k_) - 0.03, L0 * (1 - 2 * k_) + 0.01, along)
            line = seg * (np.exp(-(across / 0.0035) ** 2) + 0.45 * np.exp(-(across / 0.02) ** 2))
            D.put(im, np.clip(line * st['flash'] * 1.3, 0, 1), D.CREAM)

# ---------------- 瓜籽 → 雁 ----------------
SEED_FLY = [21.0 + 0.16 * n for n in range(5)]                                   # 每粒几秒离开瓜
SEED_FLY = [SEED_FLY[K.SEED_ORDER.index(i)] for i in range(5)]
GEESE_V = [(0.0, 0.0, 0.62), (-0.25, 0.075, 0.78), (0.25, 0.085, 0.78), (-0.52, 0.17, 0.92), (0.52, 0.185, 0.92)]   # 人字（离头雁、大小）
V_AT0 = (1.40, 0.15)               # 23 秒时头雁在哪
GOOSE_S = 0.29                     # 雁的大小（位置不变）
GOOSE_DAY = c(92, 40, 34)         # 白天的雁是深红褐（亮面红、暗面暖黑），不是一块平的黑
GOOSE_TILT = -0.26                 # 侧面剪影，朝右、抬头往右上飞（照 第二版定标帧 秋分那张，镜像）

def v_at(t):
    """雁阵的头雁：23 秒排好，往右上飞（24 秒还在飞）。"""
    v = t - 23.0
    return V_AT0[0] + 0.10 * v, V_AT0[1] - 0.085 * v

def goose_slots():
    """每粒籽去人字的哪个位置：按 x 排，左边的籽去左边，免得交叉。"""
    xs = [seed_home(i, D.CX, 0.3, 0)[0] for i in range(5)]
    order = sorted(range(5), key=lambda i: xs[i])
    slots = sorted(range(5), key=lambda j: GEESE_V[j][0])
    return {order[k]: slots[k] for k in range(5)}

def goose_state(i, t, cy):
    t0 = SEED_FLY[i]
    if t < t0: return None
    sx, sy, a = seed_home(i, D.CX, cy, cut_state(t0)['gap'], t0)
    j = goose_slots()[i]
    dx, dy, ks = GEESE_V[j]
    tf_ = 23.0
    u = ease(u01(t, t0, tf_))
    hx, hy = v_at(max(t, tf_)) if t > tf_ else v_at(tf_)
    gx, gy = hx + dx, hy + dy
    # 弧线：先往外、往上弹出去，再兜进人字
    mx, my = sx + (sx - D.CX) * 1.8, sy - 0.30
    x = (1 - u) ** 2 * sx + 2 * u * (1 - u) * mx + u * u * gx
    y = (1 - u) ** 2 * sy + 2 * u * (1 - u) * my + u * u * gy
    grow = ease(u01(t, t0, t0 + 1.4))
    size = lerp(D.P3['seed_size'] * 3.0, GOOSE_S * ks, grow)
    span = lerp(0.0, 1.0, ease(u01(t, t0 + 0.15, t0 + 1.3)))          # 脖子、翅膀从籽里长出来的几成
    rot = lerp(a, ang_unwrap(GOOSE_TILT, a), ease(u01(t, t0, t0 + 1.0)))   # 侧面飞：身子的转角（0 是平着朝右，负的是抬头往上飞）
    ph = 2 * math.pi * (t - t0) / 0.85 + 1.3 * j
    sweep = math.sin(ph)                                               # 拍翅：1 翅膀抬到最高，-1 压到最低
    return x, y, size, rot, sweep, span

def goose_side_pts(f, span=1.0):
    """大雁侧面剪影（照 第二版定标帧的 goose_pts，镜像成头朝右）。f：翅膀位置（1 抬到最高，-1 压到最低）；
    span：脖子和翅膀长出来几成（0 时只剩身子，是一粒籽的样子）。长约 1.3（喙尖到尾），身子中心在原点。"""
    nk = 0.25 + 0.75 * span
    polys = [D.ellipse_pts(-0.05, 0.0, 0.27, 0.09, n=40),
             [(-0.24, -0.05), (-0.47, -0.005), (-0.24, 0.055)]]                                         # 尾
    if span > 0.05:
        polys += [D.ribbon(D.bez([(0.14, -0.01), (0.14 + 0.24 * nk, -0.05 * nk), (0.14 + 0.48 * nk, -0.055 * nk)], 24), D.taper(24, 0.105, 0.05 + 0.02 * (1 - nk))),   # 长脖子往前伸
                  D.ellipse_pts(0.14 + 0.50 * nk, -0.058 * nk, 0.07, 0.048, n=20),                                                          # 小头
                  [(0.14 + 0.54 * nk, -0.085 * nk), (0.14 + 0.69 * nk, -0.05 * nk), (0.14 + 0.54 * nk, -0.03 * nk)]]                        # 喙
        for sc, dx in ((1.0, 0.0), (0.74, 0.08)):                                                       # 近的翅膀、远的翅膀
            sc = sc * span
            tip = (-0.34 * sc + dx, -0.62 * f * sc)
            lead = D.bez([(0.10 + dx, -0.02), (0.06 + dx, -0.30 * f * sc), (-0.08 + dx, -0.56 * f * sc), tip], 26)
            trail = D.bez([tip, (-0.28 * sc + dx, -0.30 * f * sc), (-0.22 + dx, -0.12 * f * sc), (-0.18 + dx, -0.01)], 26)
            polys.append(D.poly(np.concatenate([lead, trail])))
    return polys

def draw_goose(img, x, y, size, rot, sweep=0.0, span=1.0, xb=0.5):
    """画一只大雁：侧面飞的剪影，头朝右。夜那边奶白、白天那边暖黑，压线的那只一刀两色（照 第二版定标帧 秋分）。
    x, y：身子中心在画面哪里；size：大小（剪影从喙到尾约 0.8·size）；rot：身子转角（0 平着朝右，负的抬头）；
    sweep：拍翅（1 翅膀抬最高，-1 压最低）；span：脖子、翅膀长出来几成（0–1）；xb：晨昏线。"""
    s_ = 0.62 * size
    polys = [D.place(p, x, y, s_, rot) for p in goose_side_pts(sweep, span)]
    E = np.concatenate([np.asarray(p)[:, :2] for p in polys])
    with K.Win(E[:, 0].min() - 0.03, E[:, 1].min() - 0.03, E[:, 0].max() + 0.03, E[:, 1].max() + 0.03) as w:
        if w.empty: return
        im = w.of(img)
        m = K.shapes(polys)
        tday = D.sstep(-0.7 / D.H, 0.7 / D.H, D.split_d(xb))
        L = K.Layer()
        k = s_ / 0.10
        L.fill(m, D.mix(D.CREAM, GOOSE_DAY, tday))
        # 身子里是喷枪的大渐变——背上（朝光）亮，往肚子、往下压的翅膀化进暗里；不是平涂加细亮边
        acr = ((D.X - x) * math.sin(rot) - (D.Y - y) * math.cos(rot)) / (0.16 * s_)      # 正的是背上
        up = D.sstep(-0.6, 1.4, acr)
        L.tint(m * tday * 0.95 * D.spray(up, 0.3, 1, 0.8), D.P4['goose_d_lit'])
        L.tint(m * tday * 0.85 * D.spray(D.sstep(0.2, -1.6, acr), 0.3, 0, 0.8), D.INK)
        L.tint(m * (1 - tday) * 0.85 * D.spray(D.sstep(0.6, -1.4, acr), 0.3, 0, 0.8), D.P4['goose_n_shade'])      # 夜：肚子那边一大片淡紫
        D.comp(im, L, 0.0035 * k, D.away(m, 0.012 * k, 0.010 * k))                             # 朝光那边利，背光那边喷开

def geese_states(t, cy=0.7):
    """这一刻 5 只雁（籽飞出来以后）：[(x, y, size, rot, sweep, span)]。24 秒以后照 v_at 接着往右上飞。"""
    return [g for g in (goose_state(i, t, cy) for i in range(5)) if g is not None]

def geese(img, t, cy=0.7, xb=None):
    xb = FR['xb_b'] if xb is None else xb
    for g in sorted(geese_states(t, cy), key=lambda g: g[2]):            # 小的（远的）先画
        draw_goose(img, *g, xb=xb)

# ---------------- 13–24 秒的一张画 ----------------
def scene_b(t):
    FR.clear()
    if t < T_COVER:
        img = scene(t)                                   # 春天还在后面（燕子另外画）
        blur = 0.014 * ease(u01(t, T_B0, 14.2))
        if blur > 0: img[:] = K.gblur(img, blur)
        sw = FR['swallows'][HERO]
        fade = ease(u01(t, 13.26, 13.64))                # 翅膀变荷叶时，伸出叶子外面的尾羽、头尖收掉（身子被叶子盖住）
        if fade < 1:
            if fade > 0:
                tmp = img.copy(); K.bird(tmp, 0.5, glide(sw[0], sw[1], 1.0))
                hx, hy = hub_screen(t); R_ = leaf_Rs(t) * lerp(1.6, 0.55, fade)
                keep = D.sstep(R_ + 0.04, R_ - 0.02, np.hypot(D.X - hx, D.Y - hy))[..., None]
                img[:] = img + (tmp - img) * keep
            else:
                K.bird(img, 0.5, glide(sw[0], sw[1], 1.0))
        FR['xb_b'] = 0.382
    else:
        img = D.new_img()
        FR['xb_b'] = xb_b(t)
        FR['term'] = term_b(t)                           # 晨昏线会斜、会转
    cam = pond_cam(t)
    yh = cam.horizon()
    if t >= T_COVER:
        cy = sun_y(t, yh)
        if yh > -0.05:
            D.CY = cy; sky_b(img, t, cam); D.CY = 0.44
            clouds_b(img, t, cam, FR['xb_b'])
        if t >= T_PULL[0]: sun_melon(img, t, cy)
        else: FR['sun'] = None
        water(img, t, cam, FR['xb_b'])
        fishes(img, t, cam)
    else:
        cy = 0.3
    # 荷叶：远的先画
    pads = []
    if t >= T_PULL[0]:
        pads = other_pads(t)
    hp = hero_pad(t)
    pads.append(hp)
    pads.sort(key=lambda p: -cam.depth(p['x'], p['z']))
    for p in pads:
        if p is hp and t < 13.30: continue
        dep = cam.depth(p['x'], p['z'])
        near = 1.0 / max(dep, 0.3)
        blur = 0.011 if dep > 1.2 else 0.011 + 0.006 * (1.2 - dep)
        if p is hp:
            wing = (0.40, float(kf(t, [(13.30, 0.30), (13.45, 1.15)]))) if t < T_OPEN[1] + 0.05 else None
            op = float(kf(t, [(13.30, 0.0), (13.375, 0.45), (13.5, 0.86), (13.61, 1.0)])) if t > 13.30 else 0.0     # 从 13.375 那张起就开始合，分三张画合好（13.625 以后不变）     # 0.4 秒合成一整片，不停在「两把扇子」
            draw_pad(img, cam, p, t, op if wing else 1.0, wing, 0.006 if t < 16.0 else 0.011)
        else:
            draw_pad(img, cam, p, t, blur=0.026 if p.get('fg') else blur)        # 左下角最近的那片：前景，虚
        if p is hp and t >= T_PULL[0]:
            lotus_done = True
    if 18.5 <= t < 21.6: fish_jumps(img, t, cam)                 # 跳出水的鱼在荷叶上面
    if t >= T_PULL[0]:
        lotus(img, t, cam)
    if t >= PADDY_T[0]:
        paddy(img, t, cam, FR['xb_b'])
    if t >= 20.9:
        geese(img, t, cy)
    return img


def _graded(fn):
    def g(t): return grade(fn(t))
    g.__name__ = fn.__name__; g.raw = fn
    return g

SEGMENTS = [(0.0, 13.0, _graded(scene)), (13.0, 24.0, _graded(scene_b))]
END = 24.0

CAPTIONS = [(D.P1['text'], 2.9, 4.7), (D.P2['text'], 10.9, 12.8), (D.P3['text'], 16.9, 18.7)]
CAP_IN, CAP_OUT = 0.6, 0.5
_cap = {}

def captions(img, t):
    for text, t_in, t_out in CAPTIONS:
        a = ease(u01(t, t_in, t_in + CAP_IN)) * (1 - ease(u01(t, t_out, t_out + CAP_OUT)))
        if a <= 0: continue
        key = (text, D.H)
        if key not in _cap:
            tmp = np.zeros((D.H, D.W, 3), F)
            D.caption(tmp, text)
            m = tmp[..., 0] / D.CREAM[0]
            ys, xs = np.nonzero(m > 0)
            box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
            _cap[key] = (box, m[box[0]:box[1], box[2]:box[3]].copy())
        (y0, y1, x0, x1), m = _cap[key]
        D.put(img[y0:y1, x0:x1], m * a, D.CREAM)

def render(t, h=None, grain=True, seed=None):
    """给时间（秒）和画面高，出一张（uint8）。一拍三：颗粒种子 = 第几张画（t·8）。"""
    if h is not None and (getattr(D, 'H', None) != int(h) or SCR is None): setup(h)
    t = float(t)
    fn = SEGMENTS[-1][2]
    for t0, t1, f in SEGMENTS:
        if t0 <= t < t1: fn = f; break
    img = fn(t)
    captions(img, t)
    if grain: D.grain(img, int(round(t * 8)) if seed is None else int(seed))
    return D.to8(img)
