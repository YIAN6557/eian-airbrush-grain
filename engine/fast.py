# 喷枪颗粒风引擎 · 加速层（原来《圆》的 film.py 里共用的部分）。
# 管：快的高斯模糊 gblur（numba，和 paint.gblur 的 FFT 结果一样）、只在一个窗口里画 Win、窗口里的 shapes / Layer、
#     动画小工具 lerp / u01 / ease / kf / wave、星星 star、连续帧图 sheet。
# 用法：import 引擎时写 `from engine import paint as D, fast as K, camera as F2`（三支片都这么叫）。
# 函数体是从《圆》原样搬来的，改了要重新对《水》《光》逐像素比（tools/逐像素对比.py）。
import sys, os, math, time, subprocess
import numpy as np
from PIL import Image
import numba
from . import paint as D

F = np.float32
FPS = 24

numba.set_num_threads(min(6, numba.config.NUMBA_NUM_THREADS))     # 笔记本上别把核全占满

# =====================================================================
# 一、加速（不改画面）：模糊换成「小的直接卷、大的先缩小再卷」；每样东西只在它自己的窗口里画
# =====================================================================
@numba.njit(parallel=True, fastmath=True, cache=True)
def _sep(ap, k, r):
    """两趟一维卷积。ap 已经在四边各垫了 r。"""
    h, w = ap.shape[0] - 2 * r, ap.shape[1] - 2 * r
    tmp = np.empty((h + 2 * r, w), np.float32)
    for y in numba.prange(h + 2 * r):
        for x in range(w):
            s = np.float32(0.0)
            for j in range(2 * r + 1):
                s += ap[y, x + j] * k[j]
            tmp[y, x] = s
    out = np.empty((h, w), np.float32)
    for y in numba.prange(h):
        for x in range(w):
            s = np.float32(0.0)
            for j in range(2 * r + 1):
                s += tmp[y + j, x] * k[j]
            out[y, x] = s
    return out

_kern = {}

def _g2(a, sp):
    """一个通道的高斯模糊，sp 是像素。"""
    if sp < 1.5:
        # 很小的模糊：原来的算法是在频率上乘高斯，这里用同一个频率响应反算出来的核，结果才对得上
        key = round(sp, 4)
        if key not in _kern:
            r = 12; f = (np.arange(4096) + 0.5) / 4096 - 0.5
            g = np.exp(-2 * (np.pi * sp) ** 2 * f * f)
            k = np.array([(g * np.cos(2 * np.pi * f * j)).mean() for j in range(-r, r + 1)], F)
            _kern[key] = (k / k.sum(), r)
        k, r = _kern[key]
        return _sep(np.pad(a, r, mode='edge'), k, r)
    if sp < 6.0:
        r = int(4 * sp) + 1
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / sp) ** 2).astype(F); k /= k.sum()
        return _sep(np.pad(a, r, mode='edge'), k, r)
    f = 2 ** int(math.floor(math.log2(sp / 3)))          # 缩小 f 倍以后，σ 还有 3–6 个像素
    h, w = a.shape
    ph, pw = (-h) % f, (-w) % f
    ap = np.pad(a, ((f, f + ph), (f, f + pw)), mode='edge')   # 外面多垫一圈 f：缩小以后最外一圈正好是边上那排像素
    lo = ap.reshape(ap.shape[0] // f, f, ap.shape[1] // f, f).mean((1, 3), dtype=F)
    s2 = (sp * sp - (f * f - 1) / 12.0 - f * f / 6.0) / (f * f)   # 扣掉缩小（盒子）和放大（线性插值）自己带的模糊
    sl = math.sqrt(s2)
    r = int(4 * sl) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sl) ** 2).astype(F); k /= k.sum()
    lo = _sep(np.pad(lo, r, mode='edge'), k, r)
    up = Image.fromarray(lo).resize((lo.shape[1] * f, lo.shape[0] * f), Image.BILINEAR)
    return np.asarray(up)[f:f + h, f:f + w].astype(F)

def gblur(a, s):
    """和 paint.gblur（FFT）一样的结果（差在千分之几以内），快很多。s 的单位是画面高。"""
    sp = s * D.H
    if sp < 0.05: return a
    a = np.ascontiguousarray(a, F)
    if a.ndim == 2: return _g2(a, sp)
    return np.stack([_g2(np.ascontiguousarray(a[..., i]), sp) for i in range(a.shape[2])], -1)

_gblur_fft = D.gblur
WIN = None            # 现在的窗口（像素）：y0, y1, x0, x1。None 是整幅

def setup(h):
    D.gblur = _gblur_fft              # 喷点的底噪用原来的算法算，保证每次是同一张
    D.setup(h)
    D.gblur = gblur
    global FULL
    FULL = (D.X, D.Y, D.NS)
    _cache.clear()

class Win:
    """只在一个窗口里画。窗口里 D.X / D.Y / 喷点底噪 都换成裁过的，paint 里的工具照常用。
    窗口要比形状大出模糊的范围；贴着画面边的地方照常按边缘处理。"""
    def __init__(s, x0, y0, x1, y1):
        H, W = D.H, D.W
        s.w = (max(int(math.floor(y0 * H)), 0), min(int(math.ceil(y1 * H)), H),
               max(int(math.floor(x0 * H)), 0), min(int(math.ceil(x1 * H)), W))
        s.empty = s.w[1] - s.w[0] < 2 or s.w[3] - s.w[2] < 2
    def __enter__(s):
        global WIN
        y0, y1, x0, x1 = s.w
        D.X, D.Y = FULL[0][y0:y1, x0:x1], FULL[1][y0:y1, x0:x1]
        D.NS = [n[y0:y1, x0:x1] for n in FULL[2]]
        WIN = s.w
        return s
    def __exit__(s, *a):
        global WIN
        D.X, D.Y, D.NS = FULL; WIN = None
    def of(s, img):
        y0, y1, x0, x1 = s.w
        return img[y0:y1, x0:x1]

def wshape():
    return (D.H, D.W) if WIN is None else (WIN[1] - WIN[0], WIN[3] - WIN[2])

def shapes(polys):
    """和 paint.shapes 一样，但画在现在的窗口里。"""
    H, SS = D.H, D.SS
    wh, ww = wshape(); oy, ox = (0, 0) if WIN is None else (WIN[0], WIN[2])
    out = np.zeros((wh, ww), F)
    polys = [p for p in polys if len(p) > 2]
    if not polys: return out
    allp = np.concatenate([np.asarray(p, F) for p in polys]) * H
    x0 = int(max(math.floor(allp[:, 0].min()) - 2, ox)); x1 = int(min(math.ceil(allp[:, 0].max()) + 2, ox + ww))
    y0 = int(max(math.floor(allp[:, 1].min()) - 2, oy)); y1 = int(min(math.ceil(allp[:, 1].max()) + 2, oy + wh))
    if x1 <= x0 or y1 <= y0: return out
    from PIL import ImageDraw
    im = Image.new('L', ((x1 - x0) * SS, (y1 - y0) * SS), 0)
    d = ImageDraw.Draw(im)
    for p in polys:
        d.polygon([((x * H - x0) * SS, (y * H - y0) * SS) for x, y in p], fill=255)
    out[y0 - oy:y1 - oy, x0 - ox:x1 - ox] = np.asarray(im.resize((x1 - x0, y1 - y0), Image.BOX)).astype(F) / 255
    return out

def shapes_fine(polys, ss=24):
    """和 shapes 一样，但是点的位置准到 1/ss 个像素（shapes 只准到 1/3 个像素，很小的东西慢慢变大变小时会一跳一跳）。
    只给很小的形状用（星星、瓜籽）：每个形状在它自己的外框里放大 ss 倍来画。
    shapes 画出来的形状会胖出 0.1 个像素左右（PIL 画多边形时连边线一起涂），这里照样补上：量过，面积和 shapes 的差在千分之三以内。"""
    from PIL import ImageDraw, ImageFilter
    H = D.H
    wh, ww = wshape(); oy, ox = (0, 0) if WIN is None else (WIN[0], WIN[2])
    out = np.zeros((wh, ww), F)
    for p in polys:
        if len(p) < 3: continue
        q = np.asarray(p, F) * H
        x0 = int(max(math.floor(q[:, 0].min()) - 1, ox)); x1 = int(min(math.ceil(q[:, 0].max()) + 1, ox + ww))
        y0 = int(max(math.floor(q[:, 1].min()) - 1, oy)); y1 = int(min(math.ceil(q[:, 1].max()) + 1, oy + wh))
        if x1 <= x0 or y1 <= y0: continue
        im = Image.new('L', ((x1 - x0) * ss, (y1 - y0) * ss), 0)
        ImageDraw.Draw(im).polygon([(math.floor((x - x0) * ss + 0.5), math.floor((y - y0) * ss + 0.5)) for x, y in q], fill=255)
        im = im.filter(ImageFilter.MaxFilter(2 * int(round(ss * FAT / D.SS)) + 1))
        sub = out[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
        np.maximum(sub, np.asarray(im.resize((x1 - x0, y1 - y0), Image.BOX)).astype(F) / 255, out=sub)
    return out

FAT = 0.3

class Layer(D.Layer):
    def __init__(s):
        wh, ww = wshape()
        s.c = np.zeros((wh, ww, 3), F); s.a = np.zeros((wh, ww), F)

_cache = {}

# =====================================================================
# 二、动画的小工具
# =====================================================================
def lerp(a, b, k): return a + (b - a) * k

def u01(t, t0, t1): return min(max((t - t0) / (t1 - t0), 0.0), 1.0)

def ease(x):
    """慢起慢停（0–1）。"""
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)

def kf(x, keys):
    """关键帧曲线：keys = [(时间, 值), ...]。两头速度是 0；中间不会自己多冲出去（保形三次插值），
    想要回弹就把冲过头的那个值写成一个关键帧。x 可以是一个数，也可以是一串数。"""
    xs = np.array([k[0] for k in keys], float); ys = np.array([k[1] for k in keys], float)
    h = np.diff(xs); dl = np.diff(ys) / h
    m = np.zeros(len(xs))
    for i in range(1, len(xs) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    x = np.clip(np.asarray(x, float), xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x, side='right') - 1, 0, len(xs) - 2)
    t = (x - xs[i]) / h[i]
    return ((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i]
            + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])

def wave(t, period, t0=2.5):
    """很慢的来回：sin，在 t0 那一刻正好是 0。"""
    return math.sin(2 * math.pi * (t - t0) / period)

def mixP(A, B, k):
    """两套参数（字典，值是数或颜色）按 k 插值。"""
    return {key: lerp(np.asarray(A[key], F), np.asarray(B[key], F), F(k)) for key in A}

def star(img, x, y, s, amp=1.0, b=0.0012, col=None, fine=False):
    """fine=True：星星的形状画得更准，闪的时候不会有 1 个像素的跳。不给就和原来一模一样。"""
    col = D.ICE if col is None else col
    with Win(x - 5.5 * s - 0.006, y - 5.5 * s - 0.006, x + 5.5 * s + 0.006, y + 5.5 * s + 0.006) as w:
        if w.empty: return
        im = w.of(img)
        L = Layer()
        L.fill((shapes_fine if fine else shapes)([D.place(D.star_pts(), x, y, s, 0.2)]), col)
        D.put(im, D.spray(0.30 * amp * np.exp(-(np.hypot(D.X - x, D.Y - y) / (1.5 * s)) ** 2), 0.3, 1, 0.3), col)
        D.comp(im, L, b)

def ffmpeg_pipe(out, w, h):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-r', str(FPS), '-i', '-',
                             '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-pix_fmt', 'yuv420p',
                             '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', out], stdin=subprocess.PIPE)

STEP = 3                            # 一拍三：每 3 帧换一张画

def sheet(frames, cols, out, tw, label=True):
    """把几帧拼成一张连续帧图。frames：[(时间, 图), ...]。"""
    from PIL import ImageDraw, ImageFont
    th = int(round(tw * D.H / D.W)); gap = 6
    rows = (len(frames) + cols - 1) // cols
    sh = Image.new('RGB', (cols * (tw + gap) + gap, rows * (th + gap) + gap), (20, 18, 18))
    d = ImageDraw.Draw(sh)
    try: fnt = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 15)
    except Exception: fnt = None
    for i, (t, im) in enumerate(frames):
        x, y = gap + (i % cols) * (tw + gap), gap + (i // cols) * (th + gap)
        sh.paste(Image.fromarray(im).resize((tw, th), Image.LANCZOS), (x, y))
        if label: d.text((x + 6, y + 4), '%.2fs' % t, fill=(255, 255, 255), font=fnt)
    sh.save(out, quality=90)
    print('saved', out, sh.size)
