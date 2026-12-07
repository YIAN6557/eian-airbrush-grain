# 《圆》让定标帧动起来的零件：天空参数插值、圆和光晕、雪丘、燕子从雪丘的背光面长出来、星星。
# 不单独跑：film.py 把这份放进 engine.fast 里执行（只加名字），所以这里直接用 shapes、Win、gblur、Layer 这些引擎里的名字，D 是 engine.paint。
# 单位和引擎一样：x 从 0 到 AR，y 从 0 到 1（画面高）。



def sky_params(P):
    """把 画法.py 里一张画面的天空参数补全（缺的填默认值），这样两张之间可以直接插值。"""
    return dict(xb=P['xb'], night=P['night'], night_hi=P['night_hi'], hi_a=P.get('hi_a', 0.6), hi_w=P.get('hi_w', 0.11),
                band=P['band'], band_a=P.get('band_a', 0.85), band_w=P.get('band_w', 0.05), day=P['day'],
                glow=P.get('glow', 1.0), glow_w=P.get('glow_w', 0.20), halo=P.get('halo', 0.5), halo_w=P.get('halo_w', 0.13))


def circle(img, xb, C):
    """那个不动的圆。夜那边是月亮，白天那边是太阳；晨昏线扫到哪里，哪里换。
    C['k']：0 是冬至那张的算法，1 是春分那张的算法（只差在光晕怎么被白天截掉）。"""
    CX, CY, R = D.CX, D.CY, D.R
    with Win(CX - R - 0.40, CY - R - 0.40, CX + R + 0.40, CY + R + 0.40) as w:
        im = w.of(img)
        d = D.split_d(xb)
        tday = D.sstep(-0.7 / D.H, 0.7 / D.H, d)
        r = np.hypot(D.X - CX, D.Y - CY)
        gd = 1 - 0.75 * D.sstep(-0.05, 0.08, d)
        gcut = gd + ((1 - tday) - gd) * C['k']
        D.put(im, D.spray(C['glow'] * gcut * np.exp(-((r - R) / C['glow_w']) ** 2) * (r > R), 0.3, 1, 0.8), D.CREAM)
        m = D.disc(CX, CY, R); u = D.moon_side()
        L = Layer()
        L.fill(m * (1 - tday), D.CREAM)
        L.tint(m * (1 - tday) * C['shade_a'] * D.spray(D.sstep(0.35, C['shade_lo'], u), 0.3, 0, 0.3), C['moon_shadow'])
        L.tint(D.spray(D.rim(m, 0.07, 0.04), 0.3, 1, 0.3) * (1 - tday) * C['deep_a'], C['moon_deep'])
        if float((m * tday).max()) > 0:
            L.fill(m * tday, D.RED)
            L.tint(m * tday * 0.95 * D.spray(D.sstep(-0.25, 0.95, u), 0.3, 1, 0.3), C['sun_light'])
            L.tint(m * tday * 0.55 * D.spray(D.sstep(0.06, -0.01, d), 0.3, 0, 0.3), C['sun_deep'])
        D.comp(im, L, 0.016, D.sstep(-0.1, -0.9, u))

# ---------------- 雪丘 ----------------
MOUND = D.P1['mound']
Y_FLOOR = 1.08                      # 雪丘的底（在画面下沿外面）

def melt_pts(pts, s, xc, spread=0.22):
    """雪往下化：朝底边压扁（s 从 1 到 0），同时往两边摊开一点。"""
    return [(xc + (p[0] - xc) * (1 + spread * (1 - s)), Y_FLOOR - (Y_FLOOR - p[1]) * s) + tuple(p[2:]) for p in pts]

def _night_rims(L, m, tg, a=1.0):
    M = MOUND
    nl = np.exp(-((D.X - D.CX - 0.10) / 0.42) ** 2)
    L.tint(m * (1 - tg) * 0.9 * a * D.spray(D.edge(m, 0.2, -1, 0.05, 0.03) * 1.4 * nl, 0.3, 0, 0.4), M['rim_n'])
    L.tint(m * (1 - tg) * 0.55 * a * D.spray(D.edge(m, 0.2, -1, 0.018, 0.012) * 1.5 * nl, 0.3, 1, 0.4), D.LILAC)

def _contact(L, m, front, tg, a=1.0):
    """前面的雪包压着的地方：贴着它的硬边喷暗，往外化开。"""
    M = MOUND
    cs = D.shift(gblur(front, 0.045), 0.02, 0.03) * (1 - front) * m
    cs = np.clip(cs * 2.2, 0, 1)
    L.tint(cs * 0.85 * a * D.spray(cs, 0.3, 1, 0.3), D.mix(M['night'], M['shade_deep'], tg))

def _thin(s):
    """雪压扁到很薄时（退场），喷影跟着收掉，只剩一条干净的雪。s：还剩多高。没压扁时是 1。"""
    return 1.0 if s >= 0.999 else float(D.sstep(0.45, 0.95, s))

def _mound_blur_w():
    return np.maximum(D.sstep(1.05, 0.40, D.X), 0.8 * D.sstep(2.12, 2.36, D.X))

def mound_main(img, xb, st):
    """主丘，不带背光的那个面（那个面由 bird() 画，因为它后来变成燕子）。st：s0 主丘还剩多高，s1 前面那道雪脊还剩多高，
    rim_a 背光面走了以后丘身上的软喷影，warm 右下角的暖色。thin=True（可以不给）：压扁退场时把喷影收掉。"""
    M = MOUND; lb = M['lobes'][0]
    if st['s0'] <= 0.004: return
    e0 = melt_pts(lb['edge'], st['s0'], 2.0); e1 = melt_pts(M['lobes'][1]['edge'], st['s1'], 1.0)
    with Win(0.80, 0.28, D.AR, 1.0) as w:
        im = w.of(img)
        d = D.split_d(xb); tg = D.ground_t(d)
        m = shapes([D.outline(e0)]); front = shapes([D.outline(e1)])
        L = Layer()
        L.fill(m, D.mix(M['night'], M['lit'], tg))
        th = _thin(st['s0']) if st.get('thin') else 1.0      # st 里给了 thin=True 才收喷影（退场用）；不给就和原来一模一样
        a, b, wd, bend = lb['scoop']
        a, b = melt_pts([a, b], st['s0'], 2.0)
        mg = shapes([D.slit(a, b, wd * st['s0'], bend)]) * m
        L.tint(mg * 0.9 * th * D.spray(D.edge(mg, 0.3, -1, 0.045, 0.03) * 1.5, 0.3, 1, 0.3), M['shade'])
        L.tint(m * tg * 0.55 * st['warm'] * D.spray(D.sstep(0.70, 1.02, D.Y) * D.sstep(1.7, 2.1, D.X), 0.3, 0, 0.4), M['lit_warm'])
        if st['rim_a'] > 0:
            L.tint(m * 0.85 * st['rim_a'] * th * D.spray(D.rim(m, 0.09, 0.06) * 1.3, 0.3, 0, 0.3), D.mix(M['night'], M['shade'], tg))
        if th > 0: _contact(L, m, front, tg, th)
        _night_rims(L, m, tg, th)
        D.comp(im, L, M['blur'], _mound_blur_w())

def mound_front(img, xb, st):
    """前面那道长长的雪脊。"""
    M = MOUND
    if st['s1'] <= 0.004: return
    e1 = melt_pts(M['lobes'][1]['edge'], st['s1'], 1.0)
    with Win(0.0, 0.68, 2.15, 1.0) as w:
        im = w.of(img)
        d = D.split_d(xb); tg = D.ground_t(d)
        m = shapes([D.outline(e1)])
        L = Layer()
        L.fill(m, D.mix(M['night'], M['lit'], tg))
        th = _thin(st['s1']) if st.get('thin') else 1.0
        L.tint(m * 0.85 * th * D.spray(D.rim(m, 0.09 + st['shade'] * 0.25, 0.06) * 1.3, 0.3, 0, 0.3), D.mix(M['night'], M['shade'], tg))
        _night_rims(L, m, tg, th)
        D.comp(im, L, M['blur'], _mound_blur_w())

# ---------------- 燕子（也是雪丘背光的那个面）----------------
SW = D.SWALLOW
NSEG = 14                                               # outline() 每个控制点之间的点数
DL = np.array(D.outline(SW['edge'], NSEG), float)       # 燕子的轮廓，燕子自己的坐标，532 个点

SW_COL = dict(body=D.P2['swallow'], throat=D.P2['swallow_throat'], belly=D.P2['swallow_belly'], belly_shade=D.c(150, 130, 200))

def tfa(p, fr):
    """把燕子自己坐标里的一串点（N×2）放到画面上。和 定标帧的 tf 一样的算法。"""
    x, y, s, rot = fr; cr, sr = math.cos(rot), math.sin(rot)
    p = np.asarray(p, float)
    return np.stack([x + s * (p[:, 0] * cr - p[:, 1] * sr), y + s * (p[:, 0] * sr + p[:, 1] * cr)], 1)

def warp(p, a):
    """翅膀收放：a>0 张开一点，a<0 收一点（翅尖同时往后掠）。身子不动。"""
    p = np.asarray(p, float)
    if a == 0: return p
    ay = np.abs(p[:, 1]); k = np.clip((ay - 0.09) / 0.12, 0, 1); k = k * k * (3 - 2 * k)
    q = p.copy()
    q[:, 1] = p[:, 1] * (1 + a * k)
    q[:, 0] = p[:, 0] - 0.6 * a * np.maximum(ay - 0.09, 0)
    return q

def bird(img, xb, B):
    """画燕子。B：
      poly   轮廓（画面坐标，N×2）
      cuts   梳齿的切口（多边形的列表）
      throat / belly  红喉、白肚子的多边形（没有就是 None）
      frame  燕子的位置（x, y, 大小, 转角），明暗跟着它
      kc     颜色：0 是雪丘背光面的冰蓝，1 是燕子的钴蓝      ki  暖黑喷了多少（ki2：翅根和腰那一道，不给就和 ki 一样）      kb  虚焦用了多少
      mound  还是雪丘的一部分时给 dict(front=前面雪脊的轮廓, shade=喷影移了多少)；飞起来以后是 None"""
    M = MOUND
    poly = np.asarray(B['poly'], float)
    x0, y0 = poly.min(0); x1, y1 = poly.max(0)
    with Win(x0 - 0.13, y0 - 0.13, x1 + 0.13, y1 + 0.13) as w:
        if w.empty: return
        im = w.of(img)
        m0 = shapes([[tuple(p) for p in poly]])
        m = m0 * (1 - shapes(B['cuts'])) if B['cuts'] else m0
        kc, ki = B['kc'], B['ki']
        mo = B.get('mound')
        L = Layer()
        if mo is not None:
            d = D.split_d(xb); tg = D.ground_t(d)
            L.fill(m, D.mix(M['night'], lerp(M['shade'], SW_COL['body'], F(kc)), tg))
            if kc < 1:                                   # 雪丘背光的面：越往夜那边越深
                sh = mo['shade']
                L.tint(m * 0.9 * (1 - kc) * D.spray(D.sstep(0.42 + sh, -0.04 + sh, d), 0.3, 0, 0.3),
                       D.mix(M['night'], lerp(M['shade_deep'], SW_COL['body'], F(kc)), tg))
            if mo.get('front') is not None:
                _contact(L, m, shapes([mo['front']]), tg)
            _night_rims(L, m, tg)
        else:
            L.fill(m, SW_COL['body'])
        x, y, s, rot = B['frame']; k = s / 0.6
        ax = D.tf([(-0.30, 0.0), (0.30, 0.0)], x, y, s, rot)
        al = D.along(ax[0], ax[1])
        across = ((D.X - ax[0][0]) * (ax[1][1] - ax[0][1]) - (D.Y - ax[0][1]) * (ax[1][0] - ax[0][0])) / np.hypot(ax[1][0] - ax[0][0], ax[1][1] - ax[0][1]) / s
        if ki > 0:
            D.ink(L, m, D.rim(m0, 0.050 * k, 0.034 * k) * 1.5, 0.97 * ki, 1, 0.3)            # 背光的那半喷暖黑
            D.ink(L, m, np.exp(-(across / 0.085) ** 2) * D.sstep(-0.1, 0.25, al) * 0.85, 0.9 * B.get('ki2', ki), 0, 0.3)   # 翅根、腰
        if B.get('belly') is not None:
            mb = shapes([B['belly']]) * m
            L.fill(mb, SW_COL['belly'])
            D.ink(L, mb, D.sstep(0.30, 0.95, al), 0.8, 1, 0.3, col=SW_COL['belly_shade'])
        if B.get('throat') is not None:
            L.fill(shapes([B['throat']]) * m, SW_COL['throat'])
        lx = -0.30 + 0.60 * al
        wts = np.maximum(D.sstep(1.45, 2.0, al), 0.85 * D.sstep(-0.12, -0.26, lx + 0.75 * across) * D.sstep(-0.15, -0.25, across))
        D.comp(im, L, 0.008, wts * B['kb'])

# 燕子滑翔：以第 11 秒（定标帧 2）为准，前后慢慢动
T_MORPH = (5.0, 7.4)                # 雪丘背光的面变成燕子：从几秒到几秒
T_POP = 6.0                         # 起飞的那一张画：这以前每一张都是「一片翘起来的雪脊」，从这一张起每一张都是鸟
T_FLY = T_POP + 0.35                # 扇翅的节拍从这里算（起飞前 0.4 秒开始）

def morph_tau(t):
    """变形走到几成（0–1）。一拍三以后，中间那几张「又不是雪脊又不是鸟」的形（0.36–0.52）不停留，一张带过：
    5.0–5.75 秒：丘顶翘起来，起步就快，越来越慢（到 0.335，是一片翘起的雪脊）；5.75–5.875：往回坐一点，蓄力；
    6.0 秒：弹出去，已经是鸟（0.56，翅膀正好冲过头一点）；以后慢慢落定，细节一样一样长出来。
    0.10 以前画面上看不出动（不到 1 个像素），所以一开始就从 0.10 走，第一张画就在动。"""
    if t <= T_MORPH[0]: return 0.0
    if t < 5.75: return 0.10 + 0.235 * (1 - (1 - (t - 5.0) / 0.75) ** 1.7)
    if t < 5.875: return lerp(0.335, 0.300, ease((t - 5.75) / 0.125))
    if t < T_POP: return lerp(0.300, 0.56, ((t - 5.875) / 0.125) ** 2)
    if t < T_MORPH[1]: return 0.56 + 0.44 * (1 - (1 - (t - T_POP) / (T_MORPH[1] - T_POP)) ** 2)
    return 1.0

def bird_frame(t):
    x, y, s, rot = D.P2['swallow_at']
    u = t - 11.0
    fwd = 0.012 * u                                      # 略微前移（朝头的方向）
    bob = 0.010 * wave(t, 4.25)                          # 身体缓缓起伏
    rot = rot - 0.014 * wave(t, 4.25)
    tau = morph_tau(t)
    if tau < 1:                                          # 刚从雪里起来时头是抬着的，成形以后一压头，滑出去（冲过一点再回来）
        rot += float(kf(tau, [(0.0, 0.24), (0.40, 0.20), (0.66, -0.045), (1.0, 0.0)]))
    return (x - math.cos(rot) * fwd, y - math.sin(rot) * fwd - bob, s, rot)

def bird_flex(t):
    a = 0.040 * wave(t, 17 / 6.0)                        # 翅膀微微收放
    if t > T_FLY - 0.4:                                  # 成形以后先扇两下，越扇越小，再进入滑翔
        v = t - (T_FLY - 0.4)
        a += -0.16 * math.exp(-v / 0.55) * math.sin(2 * math.pi * v / 0.80) * ease(v / 0.2) * (1 - ease(u01(v, 1.4, 2.4)))
    return a

def clip_half(poly, p0, n):
    """把多边形切掉一半：只留 (p - p0)·n <= 0 的那一侧。"""
    P = np.asarray(poly, float); d = (P - np.asarray(p0, float)) @ np.asarray(n, float)
    out = []
    for i in range(len(P)):
        j = (i + 1) % len(P)
        if d[i] <= 0: out.append(tuple(P[i]))
        if (d[i] <= 0) != (d[j] <= 0):
            k = d[i] / (d[i] - d[j]); out.append(tuple(P[i] + (P[j] - P[i]) * k))
    return out

def bird_parts(fr, a, cut_g=None, throat_g=1.0, belly_g=1.0):
    """燕子身上除了轮廓以外的东西：切口、红喉、白肚子（画面坐标）。cut_g：每道切口开了多少（0–1）。
    belly_g：白肚子从胸口往尾巴擦出来多少（一道斜的边扫过去，不是从一个点长大）。"""
    T = lambda pts: tfa(warp(np.array([p[:2] for p in pts], float), a), fr)
    s = fr[2]
    cuts = []
    for i, (ca, cb, w, bend, ln) in enumerate(SW['cuts']):
        g = 1.0 if cut_g is None else cut_g[i]
        if g <= 0.01: continue
        pa, pb = T([ca, cb])
        if ln: cuts.append(D.slit(pa, pb, w * s * g, bend, True))
        else: cuts.append(D.slit(pa, pa + (pb - pa) * g, w * s * min(1.0, 0.35 + 0.65 * g), bend, False))
    def flagged(pts, g=1.0):
        q = T(pts)
        if g != 1.0: q = q.mean(0) + (q - q.mean(0)) * g
        return D.outline([tuple(q[i]) + tuple(pts[i][2:]) for i in range(len(pts))])
    throat = flagged(SW['throat'], throat_g) if throat_g > 0.01 else None
    if belly_g <= 0.01: return cuts, throat, None
    belly = flagged(SW['belly'])
    if belly_g < 1.0:
        xs = [p[0] for p in SW['belly']]
        xw = min(xs) + (max(xs) - min(xs) + 0.06) * belly_g
        e0, e1 = T([(xw, 0.0), (xw - 0.06, 0.10)])       # 擦的那道边：斜的，和白肚子自己的两头一个斜法
        nx, ny = e1[1] - e0[1], -(e1[0] - e0[0])
        if (T([(xw + 1.0, 0.0)])[0] - e0) @ np.array([nx, ny]) < 0: nx, ny = -nx, -ny
        belly = clip_half(belly, e0, (nx, ny))
        if len(belly) < 3: belly = None
    return cuts, throat, belly


# ---------------- 雪丘背光的面 → 燕子 ----------------
def _arc(p):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])

def _facet_loop():
    """雪丘背光那个面的边：坡（左下角 → 丘顶）、脊线（丘顶 → 底）、底边（回到左下角）。"""
    lb = MOUND['lobes'][0]
    lobe = np.array(D.outline(lb['edge'], NSEG), float)
    ipk = [i for i, p in enumerate(lb['edge']) if tuple(p[:2]) == tuple(lb['ridge'][0][:2])][0]
    slope = lobe[:NSEG * ipk + 1]
    ridge = np.asarray(D.curve(lb['ridge'], 20), float)
    bottom = np.linspace(ridge[-1], slope[0], 40)
    return slope, ridge, bottom

# 燕子轮廓上的控制点，对到雪丘那个面的边上的哪里：('s' 坡 / 'r' 脊线 / 'b' 底边, 走到这条边的几成)
ANCHOR = [(0, 's', 0.0), (4, 's', 0.45), (8, 's', 1.0),            # 嘴尖 ← 左下角；上翅的前缘 ← 坡；上翅尖 ← 丘顶
          (12, 'r', 0.36), (16, 'r', 0.43), (19, 'r', 0.50), (22, 'r', 0.57), (26, 'r', 0.62),   # 尾巴两根叉 ← 收在脊线中段，后来才长出来
          (30, 'r', 1.0), (34, 'b', 0.417), (38, 'b', 1.0)]         # 下翅尖 ← 脊线落到底的那个角；肚子 ← 底边
# 每个地方晚多久才动（占整个变形的几成）：丘顶先翘起来，头和肚子跟上，尾巴最后甩出来
DELAY = [(0, 0.16), (4, 0.06), (8, 0.0), (12, 0.10), (19, 0.12), (26, 0.13), (30, 0.10), (34, 0.14), (38, 0.16)]
# 每个点自己的快慢：先慢慢蓄一下，中间很快，冲过头一点点，再慢慢落回去（照参考片 0:42 月亮变鸟量的：约 1 秒长出来，冲过头 2% 左右）
MOVE = [(0.0, 0.0), (0.12, 0.02), (0.42, 0.80), (0.56, 1.035), (1.0, 1.0)]

def _build_morph():
    slope, ridge, bottom = _facet_loop()
    seg = {'s': slope, 'r': ridge, 'b': bottom}
    off = {'s': 0.0, 'r': _arc(slope)[-1], 'b': _arc(slope)[-1] + _arc(ridge)[-1]}
    loop = np.vstack([slope, ridge[1:], bottom[1:]]); la = _arc(loop)
    sw = _arc(np.vstack([DL, DL[:1]]))                        # 燕子轮廓上每个点走了多远
    A = np.zeros_like(DL)
    for (c0, k0, f0), (c1, k1, f1) in zip(ANCHOR[:-1], ANCHOR[1:]):
        u0 = off[k0] + f0 * _arc(seg[k0])[-1]; u1 = off[k1] + f1 * _arc(seg[k1])[-1]
        i0, i1 = c0 * NSEG, c1 * NSEG
        f = (sw[i0:i1] - sw[i0]) / (sw[i1] - sw[i0])
        u = u0 + f * (u1 - u0)
        A[i0:i1, 0] = np.interp(u, la, loop[:, 0]); A[i0:i1, 1] = np.interp(u, la, loop[:, 1])
    dl = np.interp(np.arange(len(DL)) / NSEG, [k[0] for k in DELAY], [k[1] for k in DELAY])
    ker = np.hanning(29); ker /= ker.sum()
    dl = np.convolve(np.concatenate([dl[-14:], dl, dl[:14]]), ker, mode='valid')     # 把拐点抹圆
    return A, dl

FACET, DLY = _build_morph()

# 尾巴的两根叉：跟着身子一起成形时只是一个很小的叉，后来才甩长（参考片里鸟的细节也是这样后长出来的）
_t0, _t1 = 12 * NSEG, 26 * NSEG                       # 尾巴在轮廓上是第 12 到第 26 个控制点
TAIL_BASE = DL.copy()                                 # 尾巴还没长出来时：两个尾根之间一条平的边
TAIL_BASE[_t0:_t1 + 1] = DL[_t0] + (DL[_t1] - DL[_t0]) * (np.arange(_t1 - _t0 + 1) / float(_t1 - _t0))[:, None]

def tail_len(p, g):
    """尾巴长到几成（g=1 是定标帧里的样子，g=0 是没有尾巴）。"""
    if g == 1: return p
    return TAIL_BASE + (p - TAIL_BASE) * g

def bird_morph(t, shade=0.0, front=None):
    """雪丘背光的面变成燕子。每个点从雪丘上的位置走到燕子身上的位置，各有各的先后。"""
    tau = morph_tau(t)
    fr = bird_frame(t); a = bird_flex(t)
    if tau <= 0:
        return dict(poly=FACET, cuts=[], throat=None, belly=None, frame=fr, kc=0.0, ki=0.0, kb=0.0, mound=dict(front=front, shade=shade))
    g_tail = float(kf(u01(tau, 0.43, 0.84), [(0, 0.0), (0.62, 1.07), (1, 1)]))
    fin = tfa(warp(tail_len(DL, g_tail), a), fr)
    span = 1 - DLY.max()
    e = kf(np.clip((tau - DLY) / span, 0, 1), MOVE)
    poly = FACET + (fin - FACET) * e[:, None]
    # 梳齿一根一根打开；白肚子从头往尾抹出来；红喉最后点上去
    n = len(SW['cuts'])
    cut_g = [ease(u01(tau, 0.58 + 0.03 * i, 0.80 + 0.03 * i)) for i in range(n)]
    throat_g = float(kf(u01(tau, 0.66, 0.84), [(0, 0), (0.7, 1.12), (1, 1)]))
    belly_g = float(kf(t - T_POP, [(0.125, 0.0), (0.25, 0.46), (0.375, 0.82), (0.5, 1.0)]))   # 起飞后第 2 张画才出，一出来就是一小半（像白胸脯），不是一个小点
    cuts, throat, belly = bird_parts(fr, a, cut_g, throat_g, belly_g)
    return dict(poly=poly, cuts=cuts, throat=throat, belly=belly, frame=fr,
                kc=ease(u01(tau, 0.04, 0.55)), ki=ease(u01(tau, 0.25, 0.75)), ki2=ease(u01(tau, 0.46, 0.80)), kb=ease(u01(tau, 0.5, 0.9)),
                mound=dict(front=front, shade=shade) if tau < 1 else None)

CIR1 = dict(k=0.0, glow=0.28, glow_w=0.10, shade_a=0.85, shade_lo=-1.0, deep_a=0.80,
            moon_shadow=D.P1['moon_shadow'], moon_deep=D.P1['moon_deep'], sun_light=D.P2['sun_light'], sun_deep=D.P2['sun_deep'])
CIR2 = dict(k=1.0, glow=0.26, glow_w=0.10, shade_a=0.88, shade_lo=-0.9, deep_a=0.75,
            moon_shadow=D.P2['moon_shadow'], moon_deep=D.P2['moon_deep'], sun_light=D.P2['sun_light'], sun_deep=D.P2['sun_deep'])
STAR_PERIOD = [17 / 5.0, 17 / 7.0, 17 / 6.0, 17 / 8.0]

def breathe(P, C, t, amp=1.0):
    """月亮的光晕慢慢呼吸（全片一直在动，4.25 秒一次）。amp：呼吸的幅度（转场快到头时收到 0，正好停在定标帧上）。"""
    b = wave(t, 4.25) * amp
    P = dict(P); C = dict(C)
    P['halo'] = P['halo'] * (1 + 0.24 * b); P['halo_w'] = P['halo_w'] * (1 + 0.16 * b)
    C['glow'] = C['glow'] * (1 + 0.32 * b); C['glow_w'] = C['glow_w'] * (1 + 0.14 * b)
    return P, C

def draw_stars(img, pts, t, fine=False):
    """星星轻轻闪：每颗的快慢不一样。fine=True：不会有 1 个像素的跳（见 star）。"""
    for i, p in enumerate(pts):
        tw = wave(t, STAR_PERIOD[i % 4]) * (1 if i % 2 == 0 else -1)
        star(img, p[0], p[1], p[2] * (1 + 0.20 * tw), 1 + 0.45 * tw, fine=fine)

def mound_shade(t): return 0.085 * wave(t, 12.0)        # 雪丘背光面的喷影慢慢移（5 秒里一直朝一个方向）


# ---------------- 圆：太阳 → 西瓜 ----------------
CIR3 =dict(CIR2, glow=0.0, moon_shadow=D.P2['moon_shadow'], moon_deep=D.P2['moon_deep'])
SEED_PTS = [(-1.15, 0), (-0.55, -0.44), (0.2, -0.50), (0.85, -0.26), (1.1, 0), (0.85, 0.26), (0.2, 0.50), (-0.55, 0.44)]
SEED_ORDER = [4, 0, 1, 2, 3]                      # 瓜籽冒出来的先后：从右上那粒起，顺时针一粒接一粒
