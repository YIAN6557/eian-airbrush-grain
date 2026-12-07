# 检查工具共用的部分：读片子（视频，或者片子的代码），量东西，给出 过 / 不过。
# 片子的来源三种：
#   视频（.mp4 / .mov）：用 ffmpeg 抽「每张画」（一拍三：第 k 张画 = 第 3k、3k+1、3k+2 帧，取中间那帧）。
#   用引擎写的片子代码（.py，里面有 FILM = run.Film(...)）。
#   老写法的片子代码（.py，模块里有 render(t, h, grain, seed)、SEGMENTS、CAPTIONS，可能还有 attach()、TITLE）。
import os, sys, json, math, glob, importlib.util, subprocess
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)

THR_MOTION = 4.41          # 动检门槛：《圆》第二版每秒「相邻两张平均差」的下四分位（360 高、不加颗粒）。只当下限。
THR_PURPLE = 0.01          # 成块暗紫：每张都要 < 1%
THR_INK = 0.15             # 暖黑面积：参考片 30%、《圆》23%、《光》改后 18%；低于 15% 不过，低于 20% 提醒
THR_SAT = 0.45             # 平均饱和度：参考片 0.45、《圆》0.41、《光》改前 0.51（被说「浓妆艳抹」）
THR_SEAM = 0.02            # 接口差（/255，不加颗粒）：交界那一刻必须是同一张画
SEAM_JUMP = 2.0            # 交界不在 n/8 秒上时：跨交界那两张画的差 ≤ 前后相邻两张画差的中位数 × 这个倍数
THR_CONTRAST = 3.0         # 字幕对比度（WCAG）：低于 3:1 不过；《光》大寒米白字在冰蓝上 1.36:1，改暖黑字后 10.6:1

def say(ok, text):
    print(('  过    ' if ok else '  不过  ') + text, flush=True); return ok

# =====================================================================
# 一、来源
# =====================================================================
def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate,color_space:format=duration', '-of', 'json', path], capture_output=True, text=True, check=True)
    js = json.loads(r.stdout); st = js['streams'][0]
    n, d = st['r_frame_rate'].split('/')
    return dict(w=int(st['width']), h=int(st['height']), fps=float(n) / float(d), dur=float(js['format']['duration']),
                cs=st.get('color_space', ''))

class VideoSource:
    kind = 'video'
    def __init__(s, path):
        s.path = path; s.info = probe(path)
        s.T0, s.END = 0.0, s.info['dur']
    def drawings(s, h=360, every=1, t0=None, t1=None):
        """[(t, uint8 图)]：每 every 张画取一张（一拍三的第 k 张画取第 3k+1 帧）。"""
        w = int(h * 7 / 3) if abs(s.info['w'] / s.info['h'] - 7 / 3) < 0.02 else int(round(h * s.info['w'] / s.info['h']))
        t0 = 0.0 if t0 is None else t0; t1 = s.END if t1 is None else t1
        k0 = int(round(t0 * 8)); n = 3 * every
        sc = 'scale=%d:%d:flags=area' % (w, h) + (':in_color_matrix=bt709:in_range=tv' if s.info['cs'] == 'bt709' else '')
        cmd = ['ffmpeg', '-v', 'error', '-ss', '%.4f' % (k0 / 8.0), '-t', '%.4f' % (t1 - k0 / 8.0), '-i', s.path,
               '-vf', "select='eq(mod(n\\,%d)\\,1)',%s" % (n, sc), '-vsync', '0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE); out = []; sz = w * h * 3; i = 0
        while True:
            b = p.stdout.read(sz)
            if len(b) < sz: break
            out.append(((k0 + i * every) / 8.0, np.frombuffer(b, np.uint8).reshape(h, w, 3))); i += 1
        p.wait(); return out

class FilmSource:
    """用引擎写的片子：一个 run.Film。"""
    kind = 'code'
    def __init__(s, film):
        s.film = film; film.attach(); s.T0, s.END = film.T0, film.END
    def render(s, t, h, grain=True, captions=True):
        return s.film.render(t, h, grain=grain, captions=captions)
    def drawings(s, h=360, every=1, t0=None, t1=None, grain=True):
        return [(t, s.render(t, h, grain)) for t in s.film.drawing_times(t0, t1)[::every]]
    def segments(s): return s.film.SEGMENTS
    def raw(s, t, fn, h):
        s.film.setup(h); return s.film.raw(t, fn)
    def caption_items(s):
        out = []
        for it in s.film.captions.items:
            out.append(dict(text=it['text'], t_in=it['t_in'], t_out=it['t_out'], d_in=it['d_in'], d_out=it['d_out'],
                            at=it['at'], size=it['size'], anchor=it['anchor']))
        return out

class LegacySource(FilmSource):
    """老写法的片子代码（模块里有 render、SEGMENTS、CAPTIONS）。"""
    def __init__(s, mod):
        s.mod = mod
        if hasattr(mod, 'attach'): mod.attach()
        s.base = mod if hasattr(mod, 'SEGMENTS') else getattr(mod, 'L')
        s.T0 = float(getattr(s.base, 'T0', 0.0)); s.END = float(getattr(s.base, 'END', 40.0))
    def render(s, t, h, grain=True, captions=True):
        return s.mod.render(t, h, grain)
    def drawings(s, h=360, every=1, t0=None, t1=None, grain=True):
        t0 = s.T0 if t0 is None else t0; t1 = s.END if t1 is None else t1
        return [(k / 8.0, s.render(k / 8.0, h, grain)) for k in range(int(round(t0 * 8)), int(round(t1 * 8)), every)]
    def segments(s): return s.base.SEGMENTS
    def raw(s, t, fn, h):
        from engine import camera as F2
        s.render(s.T0, h, False)                  # 让它自己 setup 到这个高
        return F2.grade(fn(float(t)))
    def caption_items(s):
        out = []
        for c in getattr(s.base, 'CAPTIONS', []):
            text, t_in, t_out = c[:3]; d_in, d_out = (c[3], c[4]) if len(c) >= 5 else (0.6, 0.5)
            out.append(dict(text=text, t_in=t_in, t_out=t_out, d_in=d_in, d_out=d_out, at=None, size=None, anchor='ls'))
        for m in (s.mod, s.base):
            if hasattr(m, 'TITLE'):
                text, t_in, t_out = m.TITLE[:3]
                out.append(dict(text=text, t_in=t_in, t_out=t_out, d_in=0.6, d_out=0.5, at=('mid', 0.895), size=0.050, anchor='ms')); break
        return out

def load(path):
    """按文件名认来源。.py：有 FILM 就是引擎写的，没有就按老写法。"""
    if os.path.splitext(path)[1].lower() in ('.mp4', '.mov', '.mkv', '.m4v'): return VideoSource(path)
    path = os.path.abspath(path); d = os.path.dirname(path)
    if d not in sys.path: sys.path.insert(0, d)
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path); mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod; spec.loader.exec_module(mod)
    return FilmSource(mod.FILM) if hasattr(mod, 'FILM') else LegacySource(mod)

# =====================================================================
# 二、颜色：暖黑面积、饱和度（量法照《光》审片：缩到 420×180、BOX，再模糊 1 像素）
# =====================================================================
def color_stats(img):
    im = Image.fromarray(img).resize((420, 180), Image.BOX).filter(ImageFilter.GaussianBlur(1.0))
    a = np.asarray(im, dtype=np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(-1); mn = a.min(-1)
    V = mx; S = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    L = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return dict(S=float(S.mean()), V=float(V.mean()), L=float(L.mean()),
                vivid=float(((S > 0.55) & (V > 0.7)).mean()),          # 鲜亮：饱和 > 0.55 且亮 > 0.7
                ink=float(((V < 0.32) & (S < 0.45)).mean()),           # 暖黑：亮度 V < 0.32 且饱和 < 0.45
                calm=float(((S < 0.25) | ((V < 0.32) & (S < 0.45))).mean()))   # 压得住：暖黑 + 米白、灰

def report_color(src, h=360, dt=0.5):
    print('暖黑和饱和度（每 %.2f 秒一张；淡入淡出的黑场不算）' % dt, flush=True)
    every = max(1, int(round(dt * 8)))
    rows = [(t, color_stats(im)) for t, im in src.drawings(h, every)]
    rows = [(t, r) for t, r in rows if r['L'] >= 0.06]
    if not rows: return say(False, '一张也没量到')
    m = {k: float(np.mean([r[k] for _, r in rows])) for k in rows[0][1]}
    print('  %d 张：饱和度 %.2f  亮度 %.2f  鲜亮 %.0f%%  暖黑 %.0f%%  压得住 %.0f%%' % (len(rows), m['S'], m['V'], 100 * m['vivid'], 100 * m['ink'], 100 * m['calm']))
    print('  对照：参考片 饱和度 0.45 暖黑 30%；《圆》0.41 / 23%；《光》改前 0.51 / 1%，改后 0.42 / 18%')
    lo = sorted(rows, key=lambda r: r[1]['ink'])[:3]
    print('  暖黑最少的几张：' + '，'.join('%.2f 秒 %.0f%%' % (t, 100 * r['ink']) for t, r in lo))
    ok1 = say(m['ink'] >= THR_INK, '暖黑面积 %.0f%%（要 ≥ %.0f%%，最好两三成）%s' % (100 * m['ink'], 100 * THR_INK, '' if m['ink'] >= 0.20 else '——偏少，画面可能压不住'))
    ok2 = say(m['S'] <= THR_SAT, '平均饱和度 %.2f（要 ≤ %.2f）' % (m['S'], THR_SAT))
    return ok1 and ok2

# =====================================================================
# 三、成块的暗紫（暖黑上薄喷钴蓝会混出 #261E36 这种暗紫）
# =====================================================================
def purple(img, rs=Image.BILINEAR):
    """缩到 420×180；色相 252–320°、饱和 > 0.25、亮度（HSV 的 V）0.08–0.45；3×3 腐蚀一次以后还剩的比例 = 成块的暗紫。
    回 (腐蚀前的比例, 成块的比例)。"""
    a = np.asarray(Image.fromarray(img).convert('RGB').resize((420, 180), rs)).astype(np.float32) / 255
    mx = a.max(2); mn = a.min(2); d = mx - mn; nz = d > 1e-6; dd = np.where(nz, d, 1)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hh = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60; hh = np.where(nz, hh, 0)
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    m = (hh >= 252) & (hh <= 320) & (s > 0.25) & (mx >= 0.08) & (mx <= 0.45)
    e = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 0
    return float(m.mean()), float(e.mean())

def report_purple(src, h=360):
    print('成块的暗紫（每张画都量）', flush=True)
    rows = [(t,) + purple(im) for t, im in src.drawings(h, 1)]
    bad = [(t, e) for t, _, e in rows if e >= THR_PURPLE]
    worst = max(rows, key=lambda r: r[2])
    print('  %d 张；成块暗紫最多的是 %.3f 秒 %.2f%%（腐蚀前 %.2f%%）' % (len(rows), worst[0], 100 * worst[2], 100 * worst[1]))
    if bad: print('  超过 1% 的：' + '，'.join('%.3f 秒 %.1f%%' % (t, 100 * e) for t, e in bad[:20]) + ('……' if len(bad) > 20 else ''))
    return say(not bad, '每张成块暗紫 < 1%%（%d 张超了）' % len(bad))

# =====================================================================
# 四、动检：每一秒都在动
# =====================================================================
def report_motion(src, h=360, t0=None, t1=None):
    t0 = src.T0 if t0 is None else t0; t1 = src.END if t1 is None else t1
    if src.kind == 'video':
        print('动检（视频：带颗粒，数会偏大，只当参考；准的要对代码跑）', flush=True)
        ims = src.drawings(h, 1, t0, t1)
    else:
        print('动检（360 高、不加颗粒；每秒 8 张，相邻两张平均差）', flush=True)
        ims = [(t, im) for t, im in src.drawings(h, 1, t0, t1 + 0.125, grain=False)]
    d = [float(np.abs(a[1].astype(np.int16) - b[1].astype(np.int16)).mean()) for a, b in zip(ims[:-1], ims[1:])]
    bad = []
    for s_ in range(int(round(t1 - t0))):
        seg = d[8 * s_:8 * s_ + 8]
        if not seg: break
        a = float(np.mean(seg))
        if a < THR_MOTION: bad.append(t0 + s_)
        print('  %4.1f–%4.1f 秒  %.2f（最小 %.2f）%s' % (t0 + s_, t0 + s_ + 1, a, min(seg), '' if a >= THR_MOTION else '  动得少'))
    return say(not bad, '每一秒相邻两张平均差 ≥ %.2f（没过的秒：%s）' % (THR_MOTION, bad if bad else '没有'))

# =====================================================================
# 五、字幕对比度：WCAG 量法，字芯的中位亮度 对 字外一圈（含影子）的中位亮度
# =====================================================================
def _lum(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

def _lums(px):
    c = np.asarray(px, float) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return (c * np.array([0.2126, 0.7152, 0.0722])).sum(-1)

def contrast(a, b):
    la, lb = _lum(a), _lum(b); hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def text_mask(it, h):
    from engine import paint as D
    w = int(h * 7 / 3); ss = 3 if h < 1000 else 2
    at = it['at'] or D.CAP_AT
    if at[0] == 'mid': at = (w / h / 2, at[1])
    fnt = D.find_font(int((it['size'] or D.CAP_SIZE) * h * ss))
    im = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(im).text((at[0] * h * ss, at[1] * h * ss), it['text'], font=fnt, fill=255, anchor=it['anchor'])
    return np.asarray(im.resize((w, h), Image.BOX)).astype(np.float32) / 255

def report_captions(src, h=720):
    print('字幕对比度（%d 高、不加颗粒；在每条字全亮那段的正中间量）' % h, flush=True)
    if src.kind == 'video': return say(False, '要对片子代码跑（视频里分不出哪些是字）')
    items = src.caption_items()
    if not items: print('  没有字幕'); return True
    ok = True
    for it in items:
        t = (it['t_in'] + it['d_in'] + it['t_out']) / 2
        img = src.render(t, h, grain=False).astype(np.float32)
        m = text_mask(it, h)
        core = m >= 0.7 * m.max()                     # 字芯（笔画中间，不算抗锯齿的边）
        r = max(2, int(round(0.006 * h)))
        near = np.asarray(Image.fromarray(((m > 0.02) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))) > 0
        ring = near & (m <= 0.02)                      # 字外一圈（含影子）
        lf = float(np.median(_lums(img[core]))); lb = float(np.median(_lums(img[ring])))
        cr = (max(lf, lb) + 0.05) / (min(lf, lb) + 0.05)
        fg = np.median(img[core], 0); bg = np.median(img[ring], 0)
        ok &= say(cr >= THR_CONTRAST, '%-28s %.2f 秒  字 (%d,%d,%d) 对 旁边 (%d,%d,%d)  %.1f:1' % (it['text'], t, *fg, *bg, cr))
    return ok

# =====================================================================
# 六、循环和接口差
# =====================================================================
def _seam_off_grid(src, segs, b0, h, n=4):
    """交界不在画的时刻（n/8 秒）上：片子里交界那一刻不会出画，前一段最后一张画直接换成后一段第一张画。
    比这两张画的差，和交界前后各 n 张画里相邻两张的差（不跨交界）的中位数比，不大于 SEAM_JUMP 倍算过。"""
    k = int(math.floor(b0 * 8 + 1e-9))                       # 交界前最后一张画是第 k 张
    ts = [(k + i) / 8.0 for i in range(1 - n, n + 1)]        # 第 k-n+1 … k+n 张
    def fn_at(t):
        f = segs[-1][2]
        for t0, t1, g in segs:
            if t0 <= t < t1: return g
        return f
    ims = [src.raw(t, fn_at(t), h) for t in ts]
    ds = [float(np.abs(a - b).mean() * 255) for a, b in zip(ims[:-1], ims[1:])]
    d = ds[n - 1]; med = float(np.median(ds[:n - 1] + ds[n:]))
    return say(d <= SEAM_JUMP * med, '%.3f 秒 段落交界不在画的时刻上：比交界前后最近的两张画（%.3f → %.3f 秒）差 %.2f，'
               '前后相邻两张画差的中位数 %.2f（要 ≤ %g 倍）' % (b0, ts[n - 1], ts[n], d, med, SEAM_JUMP))

def report_seams(src, h=720):
    if src.kind == 'video':
        print('循环（视频：只能比最后一张画和第一张画，带颗粒；准的要对代码跑）', flush=True)
        ims = src.drawings(360, 1)
        d = [float(np.abs(a[1].astype(np.int16) - b[1].astype(np.int16)).mean()) for a, b in zip(ims[:-1], ims[1:])]
        last = float(np.abs(ims[-1][1].astype(np.int16) - ims[0][1].astype(np.int16)).mean())
        med = float(np.median(d))
        return say(last <= 1.5 * med, '最后一张 → 第一张 差 %.2f，一般相邻两张差 %.2f（要 ≤ 1.5 倍）' % (last, med))
    print('接口和循环（%d 高、不加颗粒、调过色，平均差 /255）' % h, flush=True)
    segs = src.segments(); ok = True
    for (a0, a1, fa), (b0, b1, fb) in zip(segs[:-1], segs[1:]):
        if abs(a1 - b0) > 1e-6:
            ok &= say(False, '%.3f 秒：段落表有空隙或重叠（前一段到 %.3f，后一段从 %.3f）' % (a1, a1, b0)); continue
        if abs(b0 * 8 - round(b0 * 8)) > 1e-6:
            ok &= _seam_off_grid(src, segs, b0, h); continue
        d = float(np.abs(src.raw(b0, fa, h) - src.raw(b0, fb, h)).mean() * 255)
        ok &= say(d < THR_SEAM, '%.3f 秒 段落交界：前一段 对 后一段 %.4f' % (b0, d))
    a = src.render(src.END, h, grain=False).astype(np.int16); b = src.render(src.T0, h, grain=False).astype(np.int16)
    d = float(np.abs(a - b).mean())
    ok &= say(d < THR_SEAM, '%.3f 秒 对 %.3f 秒（首尾相接能循环）%.4f' % (src.END, src.T0, d))
    return ok

# =====================================================================
# 七、检查图：按 t = n/8 秒抽帧拼图（一拍三，每张画单看）；视频还查是不是真的一拍三
# =====================================================================
def contact(ims, cols, tw, out):
    from engine import fast as K
    h0, w0 = ims[0][1].shape[:2]; th = int(round(tw * h0 / w0)); gap = 6
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new('RGB', (cols * (tw + gap) + gap, rows * (th + gap) + gap), (20, 18, 18)); d = ImageDraw.Draw(sh)
    for i, (t, im) in enumerate(ims):
        x, y = gap + (i % cols) * (tw + gap), gap + (i // cols) * (th + gap)
        sh.paste(Image.fromarray(im).resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x + 5, y + 3), '%.3fs' % t, fill=(255, 255, 255))
    sh.save(out, quality=90)

def report_on3(path, t0=0.0, t1=None):
    """视频：每张画的 3 帧该一样，换张的地方该不一样。"""
    info = probe(path); t1 = info['dur'] if t1 is None else t1
    h = 180; w = int(round(h * info['w'] / info['h']))
    cmd = ['ffmpeg', '-v', 'error', '-ss', '%.4f' % t0, '-t', '%.4f' % (t1 - t0), '-i', path, '-vf', 'scale=%d:%d:flags=area' % (w, h),
           '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.int16)
    n = len(f) - len(f) % 3; f = f[:n]
    same = [float(np.abs(f[i] - f[i + 1]).mean()) for i in range(n - 1) if i % 3 != 2]
    chg = [float(np.abs(f[i] - f[i + 1]).mean()) for i in range(n - 1) if i % 3 == 2]
    a, b = float(np.median(same)), float(np.median(chg))
    return say(b > 3 * max(a, 0.05), '一拍三：同一张画里相邻帧差 %.3f，换张处 %.3f（换张处要明显更大）' % (a, b))

# =====================================================================
# 八、全部
# =====================================================================
def check_all(src, h=360, motion=True):
    res = []
    res.append(('接口和循环', report_seams(src, 720 if src.kind == 'code' else h)))
    if motion: res.append(('动检', report_motion(src, 360)))
    res.append(('字幕对比度', report_captions(src, 720)))
    res.append(('暖黑和饱和度', report_color(src, h)))
    res.append(('暗紫', report_purple(src, h)))
    print('总结：' + '，'.join('%s %s' % (n, '过' if o else '不过') for n, o in res), flush=True)
    return all(o for _, o in res)
