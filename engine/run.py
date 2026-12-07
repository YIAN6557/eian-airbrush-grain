# 喷枪颗粒风引擎 · 出片层：一支片 = 一个 Film。管段落表、字幕、出帧、预览、连续帧图、动检、接口检查、4K。
#
# 一拍三：每张画停 3 帧（一秒 8 张）。第 k 张画 = render(k*3/24, seed=k)，颗粒种子 = 第几张画。
#   所以动作照一秒 8 张设计，查帧都按 t = n/8 秒取。40 秒的片 k = 0…319，共 320 张。
# 顺序：段落画面 fn(t)（不加颗粒）→ grade() → 字幕 → 颗粒 → 转 8 位。
#
# 几个帮手同时写一支片（《圆》《光》的接段办法）：
#   主文件建 FILM = Film(...) 并登记自己的段；别的文件 import 主文件，在 attach() 里往 FILM.SEGMENTS 里插自己的段、
#   往 FILM.captions 里加自己的字；入口是最后接上的那个文件。每人一份文件，不改别人的。
#   交界那一刻两边必须是同一张画：`check` 会在每个段落交界量两边的差（不加颗粒，要 < 0.02/255），
#   还会量 END 那一刻和 0 秒（首尾相接能循环）。
import os, sys, time, subprocess
import numpy as np
from PIL import Image
from . import paint as D, fast as K, camera as F2
from .text import Captions

def _nice(cmd):
    return (['nice', '-n', '10'] + cmd) if os.name == 'posix' else cmd

ENC = ['-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', 'yuv420p',
       '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart']

class Film:
    def __init__(s, name='film', t0=0.0, end=40.0, fps=24, step=3, grade=True):
        s.name, s.T0, s.END, s.FPS, s.STEP, s.do_grade = name, float(t0), float(end), fps, step, grade
        s.SEGMENTS = []            # [(起, 止, fn)]，fn(t) 返回没加颗粒的画（H×W×3 float32，0–1）
        s.captions = Captions()
        s.overlays = []            # 字幕以后、颗粒以前还要画的东西：f(img, t)
        s.attach_hooks = []        # 别的文件的 attach()：第一次 render 前调

    # ---------------- 段落 ----------------
    def segment(s, t0, t1):
        """装饰器：@FILM.segment(0, 3) 登记一段。"""
        def deco(fn): s.add(t0, t1, fn); return fn
        return deco

    def add(s, t0, t1, fn):
        s.SEGMENTS.append((float(t0), float(t1), fn)); s.SEGMENTS.sort(key=lambda r: r[0])

    def attach(s):
        while s.attach_hooks: s.attach_hooks.pop(0)()

    def scene_at(s, t):
        s.attach()
        if not s.SEGMENTS: raise RuntimeError('还没有登记任何段（FILM.add / @FILM.segment）')
        for t0, t1, f in s.SEGMENTS:
            if t0 <= t < t1: return f
        return s.SEGMENTS[-1][2]          # END 那一刻、以后：最后一段

    def setup(s, h):
        if getattr(D, 'H', None) != int(h) or F2.SCR is None: F2.setup(int(h))

    def raw(s, t, fn=None):
        """没加字幕、没加颗粒、调过色的画（float）。"""
        img = (fn or s.scene_at(t))(float(t))
        return F2.grade(img) if s.do_grade else img

    def render(s, t, h=None, grain=True, seed=None, captions=True):
        """给时间（秒）和画面高，出一张（uint8）。"""
        if h is not None: s.setup(h)
        t = float(t)
        img = s.raw(t)
        if captions:
            s.captions.draw(img, t)
            for f in s.overlays: f(img, t)
        if grain: D.grain(img, int(round(t * 8)) if seed is None else int(seed))
        return D.to8(img)

    def drawing_times(s, t0=None, t1=None):
        """[t0, t1) 里每张画的时间（n/8 秒）。"""
        t0 = s.T0 if t0 is None else t0; t1 = s.END if t1 is None else t1
        k0, k1 = int(round(t0 * 8)), int(round(t1 * 8))
        return [k / 8.0 for k in range(k0, k1)]

    # ---------------- 出东西 ----------------
    def frame(s, t, h, out):
        s.setup(h); tic = time.time()
        Image.fromarray(s.render(t)).save(out); print('saved', out, '%.2f 秒' % (time.time() - tic))

    def video(s, out, h=360, t0=None, t1=None, crf=16):
        """一拍三预览，直接送进 ffmpeg（不落帧文件）。"""
        t0 = s.T0 if t0 is None else t0; t1 = s.END if t1 is None else t1
        s.setup(h)
        n0, n1 = int(round(t0 * s.FPS)), int(round(t1 * s.FPS))
        p = subprocess.Popen(_nice(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (D.W, D.H),
                                    '-r', str(s.FPS), '-i', '-', '-threads', '3', '-crf', str(crf)] + ENC + [out]), stdin=subprocess.PIPE)
        tic = time.time(); last = None
        try:
            for n in range(n0, n1):
                k = n // s.STEP
                if k != last: fr = s.render(k * s.STEP / s.FPS, seed=k).tobytes(); last = k
                p.stdin.write(fr)
                if (n - n0) % 24 == 23: print('  %d / %d 帧，%.0f 秒' % (n - n0 + 1, n1 - n0, time.time() - tic), flush=True)
        finally:
            p.stdin.close(); p.wait()
        print('ok', out, '%dx%d' % (D.W, D.H), '%.0f 秒' % (time.time() - tic))

    def sheet(s, out, h=360, t0=None, t1=None, dt=0.125, cols=8, tw=320, grain=True):
        """连续帧图：从 t0 到 t1 每 dt 秒一张（默认每张画都出）。"""
        s.setup(h)
        t0 = s.T0 if t0 is None else t0; t1 = (s.END - 0.125) if t1 is None else t1
        ts = np.arange(t0, t1 + 1e-6, dt)
        K.sheet([(float(t), s.render(float(t), grain=grain)) for t in ts], cols, out, tw)

    # ---------------- 检查 ----------------
    def seams(s, h=720):
        """每个段落交界：前一段的最后那一刻 对 后一段的第一刻（调过色、不加字幕颗粒），平均差 /255。还有 END 对 0 秒。"""
        s.attach(); s.setup(h)
        res = []
        for (a0, a1, fa), (b0, b1, fb) in zip(s.SEGMENTS[:-1], s.SEGMENTS[1:]):
            if abs(a1 - b0) > 1e-6: res.append(('%.3f 秒：段落表有空隙或重叠（%.3f / %.3f）' % (a1, a1, b0), float('nan'))); continue
            d = float(np.abs(s.raw(b0, fa) - s.raw(b0, fb)).mean() * 255)
            res.append(('%.3f 秒 段落交界' % b0, d))
        a = s.render(s.END, grain=False).astype(np.int16); b = s.render(s.T0, grain=False).astype(np.int16)
        res.append(('%.3f 秒 对 %.3f 秒（循环）' % (s.END, s.T0), float(np.abs(a - b).mean())))
        return res

    def check(s, h=360, quick=False):
        """全部自动检查（tools/ 里的）：接口和循环、动检、字幕对比度、暖黑和饱和度、暗紫。quick：不跑动检。"""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sys.path.insert(0, os.path.join(root, 'tools'))
        import _lib
        return _lib.check_all(_lib.FilmSource(s), h=h, motion=not quick)

    def motion(s, h=360, t0=None, t1=None):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sys.path.insert(0, os.path.join(root, 'tools'))
        import _lib
        return _lib.report_motion(_lib.FilmSource(s), h=h, t0=t0, t1=t1)

    # ---------------- 4K：每张画存 PNG，断了接着跑，齐了再合成 ----------------
    def frames(s, out_dir, h=1646, ks=None):
        """第 k 张画存成 out_dir/%04d.png；已有的跳过（断了重跑同一条接着来）。
        只改了几段时：把变了的那些 PNG 挪走（别删），再跑一次，只补那些张。
        一台 M 系列笔记本上（NUMBA_NUM_THREADS=4）4K 每张约 7 秒，320 张约 36 分钟。"""
        os.makedirs(out_dir, exist_ok=True)
        s.attach(); s.setup(h)
        n = int(round((s.END - s.T0) * 8)); k0 = int(round(s.T0 * 8))
        ks = list(range(k0, k0 + n)) if ks is None else ks
        tic = time.time(); done = 0
        for k in ks:
            p = os.path.join(out_dir, '%04d.png' % k)
            if os.path.exists(p): continue
            img = s.render(k * s.STEP / s.FPS, seed=k)
            tmp = p + '.tmp.png'
            Image.fromarray(img).save(tmp, compress_level=3); os.replace(tmp, p)
            done += 1
            if done % 8 == 0: print('  第 %d 张好了（这次 %d 张，%.0f 秒）' % (k, done, time.time() - tic), flush=True)
        have = len([f for f in os.listdir(out_dir) if f.endswith('.png') and not f.endswith('.tmp.png')])
        print('帧：%d / %d 张，这次用了 %.0f 秒' % (have, len(ks), time.time() - tic), flush=True)
        return have == len(ks)

    def encode(s, frames_dir, out, crf=16):
        """PNG（一秒 8 张）合成 24 帧的无声母版；合完查帧数、时长、尺寸。已存在不覆盖。"""
        if os.path.exists(out): raise SystemExit('已存在，不覆盖：%s' % out)
        k0 = int(round(s.T0 * 8))
        subprocess.run(_nice(['ffmpeg', '-v', 'error', '-framerate', '8', '-start_number', str(k0), '-i', os.path.join(frames_dir, '%04d.png'),
                              '-r', str(s.FPS), '-threads', '3', '-crf', str(crf)] + ENC + [out]), check=True)
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                            'stream=width,height,nb_read_frames:format=duration', '-of', 'default=nw=1', out], capture_output=True, text=True)
        print('ok', out); print(r.stdout.strip())

    # ---------------- 命令行 ----------------
    USAGE = '''用法（Python 用自带 numpy、Pillow、numba 的那个）：
  film.py frame <秒> [高=360] <out.png>              出一张（带字幕、颗粒）
  film.py video <out.mp4> [高=360] [起] [止]          一拍三预览
  film.py sheet <out.jpg> [高=360] [起] [止] [隔几秒=0.125] [几列=8] [每格宽=320]
  film.py check [高=360] [quick]                      全部自动检查（接口、循环、动检、字幕、暖黑饱和度、暗紫）
  film.py 动检 [高=360] [起] [止]
  film.py 4K <帧目录> [高=1646]                        每张画存 PNG，断了重跑接着来
  film.py 合成 <帧目录> <out.mp4>'''

    def main(s, argv=None):
        a = sys.argv[1:] if argv is None else list(argv)
        cmd = a[0] if a else ''
        f = lambda i, d, typ=float: typ(a[i]) if len(a) > i else d
        if cmd == 'frame' and len(a) >= 3:
            if len(a) == 3: s.frame(float(a[1]), 360, a[2])
            else: s.frame(float(a[1]), int(a[2]), a[3])
        elif cmd == 'video' and len(a) >= 2: s.video(a[1], f(2, 360, int), f(3, None), f(4, None))
        elif cmd == 'sheet' and len(a) >= 2:
            s.sheet(a[1], f(2, 360, int), f(3, None), f(4, None), f(5, 0.125), f(6, 8, int), f(7, 320, int))
        elif cmd == 'check':
            ok = s.check(f(1, 360, int), quick='quick' in a); sys.exit(0 if ok else 1)
        elif cmd in ('动检', 'motion'): s.motion(f(1, 360, int), f(2, None), f(3, None))
        elif cmd == '4K' and len(a) >= 2: s.frames(a[1], f(2, 1646, int))
        elif cmd == '合成' and len(a) >= 3: s.encode(a[1], a[2])
        else: print(s.USAGE)
