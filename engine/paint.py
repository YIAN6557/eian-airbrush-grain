# 喷枪颗粒风引擎 · 画笔层（原来《圆》的 定标帧.py 里共用的部分）。纯 numpy + PIL。
# 管：画布网格、配色常量、喷点 stip / spray、一边硬一边虚（rim / away / edge / comp 的 w）、
#     形状（shapes / outline / slit / bez / ribbon / tf）、图层 Layer、大面积喷枪过渡 ramp、画面字 caption、胶片颗粒 grain。
# 单位：x 从 0 到 AR（7/3），y 从 0 到 1，都按「画面高」算；y 往下是正。同一份代码能出 360、720、1646 高。
# 状态放在模块全局（H、W、X、Y、SS、NS……），setup(h) 时算好；fast.Win 和 camera.View 会临时换掉 X、Y、NS、shapes、gblur、shift。
# 新片不要直接调这里的 setup，调 camera.setup(h)（它会先算喷点底噪，再换成快的模糊）。
# 函数体是从《圆》原样搬来的，改一个数就会让《水》《光》的画面变：要改，先跑 tools/逐像素对比 那一套（见 references/engine.md）。
import sys, os, math, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

F = np.float32

# ---------------- 配色（《圆》定的；暖黑、米白是从参考片量的）----------------
def c(r, g, b): return np.array([r, g, b], F) / 255
INK, CREAM = c(45, 38, 38), c(247, 241, 218)
COBALT, ICE, SKY = c(42, 34, 170), c(176, 221, 232), c(62, 138, 214)
LILAC, PURPLE, PINK = c(236, 150, 240), c(120, 78, 170), c(244, 150, 190)
RED, YELLOW, MUSTARD = c(240, 84, 40), c(248, 180, 20), c(150, 125, 20)
GREEN, LEAF, SPRING = c(34, 110, 78), c(70, 150, 96), c(168, 178, 48)

LIGHT = np.array([0.75, -0.66])  # 光从右上来（白天那边）
LIGHT = LIGHT / np.hypot(*LIGHT)

# 质感（量过参考片定的）
SIG_STIP = 1.6 / 2160            # 喷点的颗粒大小（高斯 σ，画面高）。第二轮调细：参考片缩到 720 高时喷点约 1 像素
SIG_GRAIN = 1.2 / 2160           # 胶片颗粒的模糊（4K 下 1.2 像素）
KMUL = 2.0                       # 喷点软硬（越大越软）。第二轮调软：参考片是细喷点 + 软渐变
G2W = 0.0                        # 喷点里成团的大颗粒占多少。第二轮去掉：成团会像海绵拍的，参考片没有
GRAIN_4K = 0.062                 # 颗粒强度（4K 下每像素标准差 / 亮度，参考片 5.5%–6.4%）；别的分辨率按 √(H/2160) 换算

# ---------------- 画布 ----------------
def setup(h):
    global H, W, AR, X, Y, CX, SS, NS
    global DS
    H = int(h); W = int(H * 7 / 3); AR = W / H
    DS = 0.3 * math.sqrt(max((2160 / H) ** 2 - 1, 0))
    CX = AR / 2
    SS = 3 if H < 1000 else 2
    yy, xx = np.mgrid[0:H, 0:W].astype(F)
    X, Y = (xx + 0.5) / H, (yy + 0.5) / H
    NS = [stip_field(11), stip_field(23)]

def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def mix(a, b, t):
    a, b = np.asarray(a, F), np.asarray(b, F)
    t = np.asarray(t, F)
    if t.ndim == 2: t = t[..., None]
    return a + (b - a) * t

def gblur(a, s):
    """高斯模糊，s 的单位是画面高。FFT 做，边缘用复制填充。"""
    sp = s * H
    if sp < 0.05: return a
    pad = int(3 * sp) + 2
    if a.ndim == 2:
        ap = np.pad(a, pad, mode='edge')
    else:
        ap = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), mode='edge')
    h, w = ap.shape[:2]
    fy = np.fft.fftfreq(h).astype(F)[:, None]; fx = np.fft.rfftfreq(w).astype(F)[None, :]
    G = np.exp(-2 * (np.pi * sp) ** 2 * (fx * fx + fy * fy))
    if a.ndim == 2:
        o = np.fft.irfft2(np.fft.rfft2(ap) * G, s=(h, w))
    else:
        o = np.fft.irfft2(np.fft.rfft2(ap, axes=(0, 1)) * G[..., None], s=(h, w), axes=(0, 1))
    return o[pad:pad + a.shape[0], pad:pad + a.shape[1]].astype(F)

def stip_field(seed):
    rs = np.random.RandomState(seed)
    g = gblur(rs.standard_normal((H, W)).astype(F), SIG_STIP)
    g /= g.std()
    g2 = gblur(rs.standard_normal((H, W)).astype(F), SIG_STIP * 3.5)
    g = g + G2W * g2 / g2.std()
    r = np.empty(g.size, F)
    r[np.argsort(g.ravel())] = np.linspace(0, 1, g.size, dtype=F)
    return r.reshape(g.shape)

def stip(a, k=0.28, f=0):
    """喷枪喷点：把平滑的量变成一粒一粒的，平均值不变。"""
    n = NS[f]; k = k * KMUL
    o = sstep(n - k, n + k, np.clip(a, 0, 1) * (1 + 2 * k) - k)
    if DS > 0.05: o = gblur(o, DS / H)          # 低于 4K 时，模拟「4K 画好再缩小」
    return o

def spray(a, k=0.28, f=0, smooth=0.2):
    return smooth * np.clip(a, 0, 1) + (1 - smooth) * stip(a, k, f)

def shift(a, dx, dy):
    """返回 a(p + (dx,dy))，dx dy 是画面高。"""
    ix, iy = int(round(dx * H)), int(round(dy * H))
    p = max(abs(ix), abs(iy)) + 1
    ap = np.pad(a, p, mode='edge')
    return ap[p + iy:p + iy + a.shape[0], p + ix:p + ix + a.shape[1]]

def rim(m, off, sig, light=LIGHT):
    """贴着形状背光那一侧的边，往里收的阴影量（0–1）。"""
    B = gblur(m, sig)
    return m * np.clip(1 - shift(B, -off * light[0], -off * light[1]), 0, 1)

def put(img, m, col):
    m = np.clip(m, 0, 1)[..., None]
    img += (np.asarray(col, F) - img) * m

# ---------------- 形状 ----------------
def shapes(polys):
    """多个多边形的覆盖（超采样抗锯齿，只画在外框里）。"""
    polys = [p for p in polys if len(p) > 2]
    if not polys: return np.zeros((H, W), F)
    allp = np.concatenate([np.asarray(p, F) for p in polys]) * H
    x0 = int(max(math.floor(allp[:, 0].min()) - 2, 0)); x1 = int(min(math.ceil(allp[:, 0].max()) + 2, W))
    y0 = int(max(math.floor(allp[:, 1].min()) - 2, 0)); y1 = int(min(math.ceil(allp[:, 1].max()) + 2, H))
    out = np.zeros((H, W), F)
    if x1 <= x0 or y1 <= y0: return out
    im = Image.new('L', ((x1 - x0) * SS, (y1 - y0) * SS), 0)
    d = ImageDraw.Draw(im)
    for p in polys:
        d.polygon([((x * H - x0) * SS, (y * H - y0) * SS) for x, y in p], fill=255)
    out[y0:y1, x0:x1] = np.asarray(im.resize((x1 - x0, y1 - y0), Image.BOX)).astype(F) / 255
    return out

def disc(cx, cy, r, soft=None):
    s = soft if soft is not None else 0.8 / H
    return 1 - sstep(-s, s, np.hypot(X - cx, Y - cy) - r)

def bez(pts, n=40):
    """二次或三次贝塞尔。"""
    t = np.linspace(0, 1, n)[:, None]
    P = [np.array(p, float) for p in pts]
    if len(P) == 3:
        q = (1 - t) ** 2 * P[0] + 2 * (1 - t) * t * P[1] + t ** 2 * P[2]
    else:
        q = (1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3]
    return q

def ribbon(cl, widths):
    """沿中线 cl（N×2）按宽度 widths（N）做成多边形。"""
    cl = np.asarray(cl, float); w = np.broadcast_to(np.asarray(widths, float), (len(cl),))
    tg = np.gradient(cl, axis=0); tg /= np.hypot(tg[:, 0], tg[:, 1])[:, None] + 1e-9
    nr = np.stack([-tg[:, 1], tg[:, 0]], 1)
    L = cl + nr * (w / 2)[:, None]; Rt = cl - nr * (w / 2)[:, None]
    return [tuple(p) for p in np.concatenate([L, Rt[::-1]])]

def taper(n, w0, w1, p=1.0):
    t = np.linspace(0, 1, n)
    return w0 + (w1 - w0) * t ** p

def leaf_w(n, w, p=0.75, skew=0.0):
    t = np.linspace(0, 1, n)
    return w * np.sin(np.pi * np.clip(t + skew * t * (1 - t), 0, 1)) ** p + 1e-4

def place(pts, x, y, s, rot=0.0, flip=False):
    cr, sr = math.cos(rot), math.sin(rot)
    out = []
    for px, py in pts:
        if flip: py = -py
        out.append((x + s * (px * cr - py * sr), y + s * (px * sr + py * cr)))
    return out

def ellipse_pts(cx, cy, rx, ry, a0=0, a1=2 * math.pi, n=120, wob=None):
    a = np.linspace(a0, a1, n)
    k = 1 + (wob(a) if wob else 0)
    return list(zip(cx + rx * k * np.cos(a), cy + ry * k * np.sin(a)))

# ---------------- 图层（预乘 alpha）----------------
class Layer:
    def __init__(s):
        s.c = np.zeros((H, W, 3), F); s.a = np.zeros((H, W), F)
    def fill(s, m, col):
        m = np.clip(m, 0, 1); col = np.asarray(col, F)
        s.c = s.c * (1 - m[..., None]) + col * m[..., None]; s.a = s.a * (1 - m) + m
    def tint(s, m, col):
        """在已有的形状里改颜色，不改形状。"""
        k = np.clip(m, 0, 1)[..., None]
        s.c += (np.asarray(col, F) * s.a[..., None] - s.c) * k

def comp(img, L, blur=0.0, w=None):
    """合成图层。blur 是虚焦（画面高）；w 给了就只在 w=1 的那一侧虚（一边硬一边虚）。"""
    cc, a = L.c, L.a
    if blur:
        cb, ab = gblur(cc, blur), gblur(a, blur)
        if w is None: cc, a = cb, ab
        else:
            cc = cc + (cb - cc) * w[..., None]; a = a + (ab - a) * w
    img[:] = img * (1 - a[..., None]) + cc

# ---------------- 第二轮加的工具 ----------------
def spline(pts, n=24, closed=True):
    """穿过控制点的圆滑曲线（Catmull-Rom）。n 是每段的点数。"""
    P = np.asarray(pts, float)
    if closed:
        get = lambda i: P[i % len(P)]; segs = len(P)
    else:
        P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); segs = len(P) - 3
        get = lambda i: P[i + 1]
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = []
    for i in range(segs):
        p0, p1, p2, p3 = get(i - 1), get(i), get(i + 1), get(i + 2)
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    q = np.concatenate(out)
    if not closed: q = np.vstack([q, P[-2]])
    return q

def poly(q): return [tuple(p) for p in q]

def along(p0, p1):
    """每个像素在 p0→p1 这根轴上的位置（p0 是 0，p1 是 1）。"""
    ax, ay = p1[0] - p0[0], p1[1] - p0[1]
    return ((X - p0[0]) * ax + (Y - p0[1]) * ay) / (ax * ax + ay * ay)

def away(m, off=0.03, sig=0.02, light=None):
    """形状上背光那一侧是 1、朝光那一侧是 0。用来做「一边硬一边虚」。"""
    light = LIGHT if light is None else light
    return sstep(0.25, 0.6, shift(gblur(m, sig), off * light[0], off * light[1]))

def ink(L, m, field, a=0.95, f=0, smooth=0.3, col=None):
    """往形状里喷暖黑（或别的暗色）：field 是 0–1 的软渐变。"""
    L.tint(np.clip(m, 0, 1) * a * spray(field, 0.3, f, smooth), INK if col is None else col)

# ---------------- 第三轮加的工具：手调的轮廓、切口 ----------------
def _cr(p0, p1, p2, p3, n):
    """向心 Catmull-Rom 的一段（p1→p2）。不容易鼓包、打结。"""
    def tj(ti, a, b): return ti + max(float(np.hypot(*(b - a))), 1e-9) ** 0.5
    t0 = 0.0; t1 = tj(t0, p0, p1); t2 = tj(t1, p1, p2); t3 = tj(t2, p2, p3)
    t = np.linspace(t1, t2, n, endpoint=False)[:, None]
    A1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
    A2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
    A3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
    B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
    B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
    return (t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2

def curve(pts, n=14):
    """穿过一串点的开口曲线。"""
    P = np.asarray([p[:2] for p in pts], float)
    if len(P) == 2: return np.linspace(P[0], P[1], n + 1)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = [_cr(P[i], P[i + 1], P[i + 2], P[i + 3], n) for i in range(len(P) - 3)]
    return np.vstack(out + [P[-2:-1]])

def outline(pts, n=14):
    """手调的闭合轮廓。点写 (x, y) 是圆滑的，写 (x, y, 1) 是尖角。"""
    xy = [np.array(p[:2], float) for p in pts]
    cor = [i for i, p in enumerate(pts) if len(p) > 2 and p[2]]
    N = len(xy)
    if not cor:
        return poly(np.vstack([_cr(xy[(i - 1) % N], xy[i], xy[(i + 1) % N], xy[(i + 2) % N], n) for i in range(N)]))
    out = []
    for a, b in zip(cor, cor[1:] + [cor[0] + N]):
        out.append(curve([xy[i % N] for i in range(a, b + 1)], n)[:-1])
    return poly(np.vstack(out))

def tf(pts, x, y, s, rot=0.0, sy=1.0, flip=False):
    """把形状自己坐标里的点放到画面上：先压扁 sy，再转 rot，再放大 s，再挪到 (x, y)。尖角记号留着。"""
    cr, sr = math.cos(rot), math.sin(rot); out = []
    for p in pts:
        px, py = p[0], p[1] * sy * (-1 if flip else 1)
        out.append((x + s * (px * cr - py * sr), y + s * (px * sr + py * cr)) + tuple(p[2:]))
    return out

def slit(a, b, w, bend=0.0, lens=False, n=18):
    """一道切口：从 a（宽 w）切到 b（尖）。bend：往一侧弯多少。lens：两头尖、中间宽。"""
    a = np.array(a[:2], float); b = np.array(b[:2], float); v = b - a
    nr = np.array([-v[1], v[0]])
    cl = bez([a, (a + b) / 2 + bend * nr, b], n)
    t = np.linspace(0, 1, n)
    wd = w * np.sin(np.pi * t) ** 0.8 if lens else w * (1 - t) ** 0.8
    return ribbon(cl, wd + 1e-4)

def edge(m, dx, dy, off, sig):
    """形状里贴着某一侧的边的那一圈（0–1）。(dx, dy) 指向那一侧：(0,-1) 是上沿。"""
    return rim(m, off, sig, np.array([-dx, -dy], float))

def inside(m, sig):
    """离形状的边有多深（0 在边上，1 在里面）。"""
    return np.clip(2 * gblur(m, sig) - 1, 0, 1) * m

def ground_t(d, w=0.07):
    """形状上的昼夜过渡：白天那侧较利，夜那侧喷开，和底色的晨昏线对上。"""
    s = sstep(-w, 0.025, d)
    return 0.5 * s + 0.5 * stip(s, 0.32, 1)

def ramp(u, stops, f=1, smooth=0.85):
    """两种颜色的大面积喷枪过渡。stops：[(位置, 颜色), ...]。"""
    col = np.empty((H, W, 3), F); col[:] = stops[0][1]
    for (p0, _), (p1, c1) in zip(stops[:-1], stops[1:]):
        col = mix(col, c1, spray(sstep(p0, p1, u), 0.3, f, smooth))
    return col

def star_pts(n=8, inner=0.36):
    return [((1 if i % 2 == 0 else inner) * math.cos(i * math.pi / n),
             (1 if i % 2 == 0 else inner) * math.sin(i * math.pi / n)) for i in range(2 * n)]

# ---------------- 画面字 ----------------
CAP_SIZE = 0.0285          # 画面字的字号（画面高）；中文字高约 0.026
CAP_AT = (0.07, 0.948)     # 左下角，基线（画面坐标）
# 字体：先用使用者指定的（set_font() 或环境变量 AIRBRUSH_FONT / AIRBRUSH_FONT_INDEX），
# 再找苹方（macOS 系统自带；三支片用的都是它，ttc 里第 3 个 = PingFang SC 常规），
# 都没有就退到常见的开源 CJK 字体（Linux、Windows 上），退的时候打印一句提醒（字形和三支片不一样）。
PINGFANG = [('/System/Library/Fonts/PingFang.ttc', 3),
            ('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/PingFang.ttc', 3)]      # 新的 macOS 在第二处
FALLBACK = [('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 2),          # Debian / Ubuntu：fonts-noto-cjk（2 = SC）
            ('/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc', 2),               # Arch / Fedora
            ('/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc', 2),
            ('/usr/share/fonts/**/NotoSansSC-Regular.*', 0),
            ('/usr/share/fonts/**/SourceHanSansSC-Regular.otf', 0),
            ('/usr/share/fonts/**/wqy-microhei.ttc', 0),                            # 文泉驿微米黑
            ('C:/Windows/Fonts/msyh.ttc', 0),                                       # 微软雅黑
            ('~/Library/Fonts/NotoSansCJK*.ttc', 2),
            ('/System/Library/Fonts/Hiragino Sans GB.ttc', 0)]                      # macOS 上找不到苹方时
_FONT_SET = None
_FONTS = {}

def set_font(path, index=0):
    """指定画面字用的字体（ttf / otf / ttc；ttc 要给第几个）。在 setup 之前调。"""
    global _FONT_SET
    _FONT_SET = (path, int(index)); _FONTS.clear()

def _cands():
    out = []
    if _FONT_SET: out.append(_FONT_SET)
    if os.environ.get('AIRBRUSH_FONT'): out.append((os.environ['AIRBRUSH_FONT'], int(os.environ.get('AIRBRUSH_FONT_INDEX', '0'))))
    n_user = len(out)
    for lst in (PINGFANG, FALLBACK):
        for g, ix in lst:
            g = os.path.expanduser(g)
            out += [(f, ix) for f in (sorted(glob.glob(g, recursive=True)) if ('*' in g) else [g])]
    return out, n_user

def find_font(size, index=None):
    """画面字的字体（按上面的顺序找第一个能打开的）。index 只给《圆》的老写法留着，一般不用给。"""
    key = int(size)
    if key in _FONTS: return _FONTS[key]
    cands, n_user = _cands(); tried = []
    for i, (fp, ix) in enumerate(cands):
        try:
            fnt = ImageFont.truetype(fp, key, index=ix)
        except Exception as e:
            tried.append('%s（%s）' % (fp, type(e).__name__)); continue
        if i >= n_user and 'PingFang' not in fp and not getattr(find_font, '_warned', False):
            print('提醒：没找到苹方，画面字用的是 %s（字形和三支片不一样）。要换就 set_font() 或设 AIRBRUSH_FONT。' % fp, flush=True)
            find_font._warned = True
        _FONTS[key] = fnt; return fnt
    raise RuntimeError('找不到能写中文的字体。试过：%s。\n'
                       '办法：装一个中文字体（Linux：sudo apt install fonts-noto-cjk），'
                       '或者把字体文件路径告诉引擎：paint.set_font(路径, ttc里第几个) 或环境变量 AIRBRUSH_FONT=路径（AIRBRUSH_FONT_INDEX=第几个）。'
                       % ('；'.join(tried[:12]) or '没有候选'))

def text_mask(text, at=None, size=None, anchor='ls'):
    """一行字的覆盖（0–1，整幅大小）。at：位置（画面坐标）；size：字号（画面高）。超采样 SS 倍再缩小。"""
    at = CAP_AT if at is None else at
    fnt = find_font(int((CAP_SIZE if size is None else size) * H * SS))
    im = Image.new('L', (W * SS, H * SS), 0)
    ImageDraw.Draw(im).text((at[0] * H * SS, at[1] * H * SS), text, font=fnt, fill=255, anchor=anchor)
    return np.asarray(im.resize((W, H), Image.BOX)).astype(F) / 255

def caption(img, text):
    """《圆》的画面字：左下角米白小字（不带影子）。新片用 text.Captions（亮底垫影子、可换暖黑字）。"""
    if not text: return
    put(img, text_mask(text) * 0.9, CREAM)

# ---------------- 胶片颗粒（每张画换一次：种子 = 第几张画）----------------

def grain(img, seed):
    g = gblur(np.random.RandomState(1000 + seed).standard_normal((H, W)).astype(F), SIG_GRAIN)
    g /= g.std()
    lum = img.mean(2)
    img *= (1 + GRAIN_4K * (H / 2160) ** 0.5 * (1 - 0.40 * sstep(0.6, 0.92, lum)) * g)[..., None]

def new_img(): return np.zeros((H, W, 3), F)

def to8(img): return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
