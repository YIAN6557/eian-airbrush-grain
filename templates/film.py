#!/usr/bin/env python3
# 新片骨架（喷枪颗粒风）。复制到新片的 03_工具/ 里，改名、改内容。能直接跑，但不是成品：
#   示例画面只有 晨昏线 + 一个圆 + 一道前景的丘 + 颗粒，40 秒慢慢转一圈，首尾相接能循环。
# 用法：
#   python3 film.py frame 2 720 某处.png         出一张（带字幕、颗粒）
#   python3 film.py video 某处.mp4 360 0 40       一拍三预览（直接送 ffmpeg）
#   python3 film.py sheet 某处.jpg 360 0 5        连续帧图（默认每张画都出，t = n/8 秒）
#   python3 film.py check [360] [quick]           全部自动检查（接口、循环、动检、字幕、暖黑饱和度、暗紫）
#   python3 film.py 4K 帧目录 && python3 film.py 合成 帧目录 母版.mp4    正式渲（先问过再跑）
# 单位：x 从 0 到 AR（7/3），y 从 0 到 1（画面高），y 往下是正。时间 t 就是全片的秒。
# Python 要有 numpy、Pillow、numba。引擎在哪：环境变量 AIRBRUSH_GRAIN_HOME，没设就按下面 _find_engine() 的顺序找。
import os, sys, math

def _find_engine():
    cands = [os.environ.get('AIRBRUSH_GRAIN_HOME', '')]
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):                                   # 模板放在 skill 里面跑的时候
        cands.append(d); d = os.path.dirname(d)
    cands += [os.path.expanduser('~/.agents/skills/eian-airbrush-grain'), os.path.expanduser('~/.claude/skills/eian-airbrush-grain')]
    for c_ in cands:
        if c_ and os.path.isfile(os.path.join(c_, 'engine', 'paint.py')): return c_
    raise SystemExit('找不到引擎（engine/paint.py）。设环境变量 AIRBRUSH_GRAIN_HOME=skill 根目录。')
sys.path.insert(0, _find_engine())

import numpy as np
from engine import paint as D, fast as K, camera as F2, run

c = D.c
lerp, u01, ease, kf = K.lerp, K.u01, K.ease, K.kf
sstep, mix, spray, put = D.sstep, D.mix, D.spray, D.put

# ---------------- 配色：暖黑、米白，再两三种 ----------------
INK, CREAM, SKY, ICE, PINK = D.INK, D.CREAM, D.SKY, D.ICE, D.PINK
DAY = [(-0.10, SKY), (0.95, ICE)]                 # 白天：上天蓝、下冰蓝
HILL, HILL_SH = c(70, 150, 96), c(34, 110, 78)    # 前景的丘：叶绿，背光喷深绿再喷暖黑

FILM = run.Film(name='新片', t0=0.0, end=40.0)

# ---------------- 镜头：横移再回来（周期都是 40 秒的整数分之一，首尾才一样）----------------
def cam_at(t):
    ph = 2 * math.pi * t / 40.0
    return (0.25 * math.sin(4 * ph), 0.03 * math.sin(8 * ph), 1.0 + 0.08 * (1 - math.cos(4 * ph)))

# ---------------- 示例的一段：把这里换成自己的段 ----------------
@FILM.segment(0.0, 40.0)
def scene_demo(t):
    img = D.new_img()
    ph = 2 * math.pi * t / 40.0
    cam = cam_at(t)
    # 1. 天（远景，p = 0.3）：大块暗处纯暖黑（暖黑上薄喷钴蓝、丁香都会混出成块的暗紫，tools/量紫.py 会查出来）；白天一个 ramp
    with F2.View(cam, 0.3):
        xb = 0.5 + 0.118 * math.sin(4 * ph)               # 晨昏线在 0.382–0.618 之间走
        d = F2.term_dist(xb, a=-0.25 * math.sin(4 * ph), bend=-0.30)
        dayc = D.ramp(D.Y, DAY)
        img[:] = mix(INK, dayc, spray(sstep(-0.10, 0.01, d), 0.3, 0, 0.55))
        bw = np.where(d > 0, np.exp(-(d / 0.009) ** 2), np.exp(-(np.abs(d) / 0.05) ** 1.5))
        put(img, 0.85 * spray(bw, 0.3, 1, 0.15), PINK)    # 晨昏线上一道光边：白天那侧利，夜那侧喷开
    # 2. 圆（中景，p = 0.6）：平涂米白，背光那侧喷冷色，背光的边虚开（一边硬一边虚）
    with F2.View(cam, 0.6):
        cx, cy, r = D.AR / 2 + 0.35 * math.sin(2 * ph), 0.40 - 0.08 * math.cos(8 * ph), 0.17
        with K.Win(cx - r - 0.1, cy - r - 0.1, cx + r + 0.1, cy + r + 0.1) as w:
            im = w.of(img)
            m = D.disc(cx, cy, r)
            u = ((D.X - cx) * D.LIGHT[0] + (D.Y - cy) * D.LIGHT[1]) / r      # 朝光那侧是正
            L = K.Layer(); L.fill(m, CREAM)
            L.tint(m * 0.85 * spray(sstep(0.35, -1.0, u), 0.3, 0, 0.3), c(150, 172, 206))
            D.comp(im, L, 0.016, sstep(-0.1, -0.9, u))
    # 3. 前景的丘（p = 1.3，离镜头近，动得快）：手调轮廓，背光喷暖黑
    with F2.View(cam, 1.3):
        sw = 0.06 * math.sin(10 * ph)
        m = D.shapes([D.outline([(-0.6, 1.3, 1), (-0.3, 0.92 + sw), (0.5, 0.80), (1.3, 0.88 - sw), (2.2, 0.86), (3.0, 0.95), (3.2, 1.3, 1)])])
        L = K.Layer(); L.fill(m, HILL)
        D.ink(L, m, D.rim(m, 0.06, 0.04) * 1.4, 0.9, 0, 0.3, col=HILL_SH)
        D.ink(L, m, sstep(0.84, 0.97, D.Y), 0.95, 1, 0.3)       # 下沿压成暖黑：左下角的字落在暗底上
        D.comp(img, L, 0.010, D.away(m, 0.04, 0.03))
    return img

# 注意：这段示例动得少，`check` 里动检会不过——这是对的。真片每 2.5–3.5 秒换一个画面，每一秒都要有东西在动。

# ---------------- 画面字：中英双语，左下角；停下来后淡入、变之前淡出 ----------------
FILM.captions.add('立春  Beginning of Spring', 1.0, 4.5)
FILM.captions.title('片名  Title', 36.5, 39.0, style='dark')     # 亮底上用暖黑字（米白字在冰蓝上看不见）

# 第二个文件接段（几个帮手同时写一支片时）：
#   import film as A
#   def attach(): A.FILM.add(20.0, 30.0, scene_b); A.FILM.captions.add('夏至  Summer Solstice', 22, 25)
#   A.FILM.attach_hooks.append(attach)
#   if __name__ == '__main__': A.FILM.main()

if __name__ == '__main__':
    FILM.main()
