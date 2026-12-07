#!/usr/bin/env python3
# 《圆》Full Circle 的入口：40 秒的节气片，冬至 → 春分 → 夏至 → 秋分 → 冬至，最后一张就是第一张，能循环。
# 命令和 templates/film.py 一样（引擎的 run.Film），只多一个「回归」。不给输出路径就放到本目录的 输出/（不进 git）。
#   python3 film.py frame 14.375 [高=360] [out.png]       出一张（带字幕、颗粒）
#   python3 film.py video [out.mp4] [高=360] [起] [止]     一拍三预览（直接送 ffmpeg，不落帧文件）
#   python3 film.py sheet [out.jpg] [高=360] [起] [止]     连续帧图（默认每张画都出，t = n/8 秒）
#   python3 film.py check [高=360] [quick]                全部自动检查（接口、循环、动检、字幕、暖黑饱和度、暗紫）
#   python3 film.py 4K [帧目录] && python3 film.py 合成 [帧目录] [out.mp4]     正式渲（先问过再跑）
#   python3 film.py 回归 [基准目录]                         改了引擎以后跑：和 回归基准/ 比，全部逐像素相同才算过
#   python3 film.py 回归 存 [目录]                          在本机先存一份基准（换了机器、字体、numpy 版本时用）
#
# 代码怎么分的（都是《圆》当年的代码，函数体一字没改，只删了出图对比、量参考片这些开发时的工具）：
#   画法.py  雪丘、燕子、荷叶、雁、汤圆这些定标帧（P1–P5）的参数和画法      → 放进 engine.paint 里执行
#   动画.py  天空插值、圆、雪丘融化、燕子变形、星星                          → 放进 engine.fast 里执行
#   前段.py  0–24 秒：镜头、冬至雪丘 → 春分燕子 → 夏至荷塘、西瓜、鱼、稻田、雁 → 放进 engine.camera 里执行
#   后段.py  24–40 秒：稻浪、满月、红叶、汤圆、片名、回到冬至                 普通模块，import 引擎
# 为什么前三份要「放进引擎模块里执行」：《圆》是引擎的出处，这些代码当年和引擎写在同一个文件里，
#   直接用 X、Y、H、shapes、gblur 这些引擎的全局名字；镜头（camera.View）会临时换掉这些名字。
#   放进同一个模块里执行，名字就和当年一样指到同一处，画面逐像素不变。只加名字，不改引擎的文件。
#   新片别学这个：照 templates/film.py 那样 import 引擎、写 D.X、D.Y。
import os, sys, hashlib, json

def _find_engine():
    cands = [os.environ.get('AIRBRUSH_GRAIN_HOME', '')]
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        cands.append(d); d = os.path.dirname(d)
    cands += [os.path.expanduser('~/.agents/skills/eian-airbrush-grain'), os.path.expanduser('~/.claude/skills/eian-airbrush-grain')]
    for c_ in cands:
        if c_ and os.path.isfile(os.path.join(c_, 'engine', 'paint.py')): return c_
    raise SystemExit('找不到引擎（engine/paint.py）。设环境变量 AIRBRUSH_GRAIN_HOME=skill 根目录。')
sys.path.insert(0, _find_engine())

import numpy as np
from PIL import Image
from engine import paint as D, fast as K, camera as F, run

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '输出')                       # 默认的输出目录（.gitignore 里有）
BASE = os.path.join(HERE, '回归基准')

def _merge(mod, name):
    """把本目录的一份代码放进引擎模块的命名空间里执行（只加名字）。"""
    p = os.path.join(HERE, name)
    exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), mod.__dict__)

if not getattr(D, '_YUAN_MERGED', False):
    _merge(D, '画法.py'); _merge(K, '动画.py'); _merge(F, '前段.py')
    D._YUAN_MERGED = True
if HERE not in sys.path: sys.path.insert(0, HERE)
import 后段 as B
B.attach()                                           # 24–40 秒的段和秋分的字接到 F.SEGMENTS、F.CAPTIONS 后面，END = 40

class Yuan(run.Film):
    """出画用《圆》自己的 F.render（段 → 字 → 颗粒）。段落函数自己已经调过色，所以 grade=False。"""
    def render(s, t, h=None, grain=True, seed=None, captions=True):
        if captions: return F.render(t, h, grain, seed)
        with B.patch(F, CAPTIONS=[]), B.patch(B, TITLE=(B.TITLE[0], 1e9, 1e9)):
            return F.render(t, h, grain, seed)

FILM = Yuan(name='圆', t0=0.0, end=40.0, grade=False)
FILM.SEGMENTS = F.SEGMENTS                           # 同一个列表：(起, 止, fn)
# 字幕只登记位置给检查工具量对比度（画字还是 F.captions / B.title，和当年一样）
for text, t_in, t_out in F.CAPTIONS: FILM.captions.add(text, t_in, t_out, F.CAP_IN, F.CAP_OUT)
FILM.captions.add(B.TITLE[0], B.TITLE[1], B.TITLE[2], F.CAP_IN, F.CAP_OUT, at=('mid', B.TITLE_Y), size=B.TITLE_SIZE, anchor='ms')

# ---------------- 回归：改了引擎以后证明《圆》的画面一点没变 ----------------
REG_T = [0.0, 6.0, 14.375, 24.0, 32.0, 37.5, 40.0]    # 冬至、雪丘变燕子、荷叶铺满、24 秒接口、碗、片名、回到片头
REG_H = 360

def _md5(img): return hashlib.md5(np.ascontiguousarray(img).tobytes()).hexdigest()

def regress_save(d):
    """在 d 里存每个时刻的图（360 高、不加颗粒、带字）和 md5。已有的不覆盖。"""
    os.makedirs(d, exist_ok=True)
    FILM.setup(REG_H); info = {}
    for t in REG_T:
        p = os.path.join(d, '%06.3f.png' % t)
        img = FILM.render(t, grain=False)
        info['%.3f' % t] = _md5(img)
        if os.path.exists(p): print('已有，不覆盖：', p); continue
        Image.fromarray(img).save(p, optimize=True)
    jp = os.path.join(d, 'md5.json')
    if os.path.exists(jp): print('已有，不覆盖：', jp)
    else:
        info['_环境'] = dict(numpy=np.__version__, pillow=Image.__version__, 字体=os.path.basename(getattr(D.find_font(int(D.CAP_SIZE * D.H * D.SS)), 'path', '')), 高=REG_H, 颗粒='不加')
        json.dump(info, open(jp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('存好了：', d)

def regress(d):
    """和 d 里的基准逐像素比。全部相同才算过。"""
    ref = json.load(open(os.path.join(d, 'md5.json'), encoding='utf-8'))
    FILM.setup(REG_H); ok = True
    for t in REG_T:
        img = FILM.render(t, grain=False)
        same = _md5(img) == ref['%.3f' % t]
        msg = '相同'
        if not same:
            p = os.path.join(d, '%06.3f.png' % t)
            if os.path.exists(p):
                df = np.abs(img.astype(np.int16) - np.asarray(Image.open(p).convert('RGB')).astype(np.int16))
                msg = '不同：最大差 %d，不同的像素 %d / %d' % (df.max(), int((df.max(2) > 0).sum()), df.shape[0] * df.shape[1])
            else: msg = '不同'
        ok &= same
        print('  %s  %7.3f 秒  %s' % ('过  ' if same else '不过', t, msg), flush=True)
    print('过：全部逐像素相同' if ok else '不过：有不同的。先在没改引擎时跑一次「回归」：那时就不同，是环境（字体、numpy、Pillow）和做基准的机器不一样，'
          '先用「回归 存」在本机存一份基准再改引擎；那时相同、改完不同，就是引擎改动改变了画面。')
    return ok

# ---------------- 命令行：没给输出路径就用 输出/ ----------------
def _isnum(v):
    try: float(v); return True
    except ValueError: return False

def main(a):
    cmd = a[0] if a else ''
    if cmd == '回归':
        if len(a) > 1 and a[1] == '存': return regress_save(a[2] if len(a) > 2 else os.path.join(OUT, '回归基准_本机'))
        sys.exit(0 if regress(a[1] if len(a) > 1 else BASE) else 1)
    if cmd == 'frame' and len(a) >= 2:
        h = a[2] if len(a) > 2 and a[2].isdigit() else '360'
        if len(a) <= 2 or (len(a) == 3 and a[2].isdigit()):
            os.makedirs(OUT, exist_ok=True); a = ['frame', a[1], h, os.path.join(OUT, '帧_%s_%06.3f.png' % (h, float(a[1])))]
    elif cmd in ('video', 'sheet') and (len(a) == 1 or _isnum(a[1])):
        os.makedirs(OUT, exist_ok=True)
        h = a[1] if len(a) > 1 else '360'
        a = [cmd, os.path.join(OUT, ('预览_%s.mp4' if cmd == 'video' else '连续帧_%s.jpg') % h)] + a[1:]
    elif cmd == '4K' and (len(a) == 1 or a[1].isdigit()):
        a = ['4K', os.path.join(OUT, '4K帧')] + a[1:]
    elif cmd == '合成':
        if len(a) == 1: a = a + [os.path.join(OUT, '4K帧')]
        if len(a) == 2: a = a + [os.path.join(OUT, '圆_4K.mp4')]
    FILM.main(a)

if __name__ == '__main__':
    main(sys.argv[1:])
