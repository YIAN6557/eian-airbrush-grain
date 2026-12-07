# 喷枪颗粒风引擎 · 镜头层（原来《圆》的 film2.py 里共用的部分）。
# 管：setup(h)（一支片只调这一个）、视差层 View(cam, p)、晨昏线 term_dist、整体调色 grade()。
#
# View：镜头 cam = (x, y, z)，视差系数 p。p = 1 跟镜头走，< 1 是远景（动得慢），> 1 是前景（动得快）。
#   在 `with View(cam, p):` 里画东西，坐标都写「这一层自己的世界坐标」，View 负责换到画面上：
#   形状、窗口 Win、模糊半径、shift 的偏移都跟着换（喷点底噪 NS 不跟着换，还是画面坐标）。
#   做法是临时换掉 paint / fast 模块里的 X、Y、shapes、Win、gblur、shift，出了 with 换回来。
#   所以 View 里面要写 D.shapes、K.Win、K.gblur（经过模块取），不要在模块外先存一份函数再用。
#
# 函数体是从《圆》原样搬来的，改了要重新对《水》《光》逐像素比（tools/逐像素对比.py）。
import sys, os, math, time
import numpy as np
from PIL import Image

from . import fast as K
from . import paint as D
import numba
numba.set_num_threads(min(6, numba.config.NUMBA_NUM_THREADS))

F = np.float32

c = D.c
lerp, u01, ease, kf, wave = K.lerp, K.u01, K.ease, K.kf, K.wave

# =====================================================================
# 一、镜头和视差层
# =====================================================================
SCR = None          # 画面的网格（setup 时存）

def setup(h):
    """一支片开画前调一次（换分辨率时再调）。h 是画面高：360 查帧、720 预览、1646 成片（宽 = int(h·7/3)）。"""
    global SCR, ORIG
    K.setup(h)
    SCR = K.FULL
    ORIG = dict(Ks=K.shapes, Kf=K.shapes_fine, Ds=D.shapes, Win=K.Win, Kg=K.gblur, Dg=D.gblur, Dsh=D.shift)

class View:
    """镜头 cam=(x, y, z) 下、视差 p 的一层。画面 = 中心 + (世界 - 中心 - cam·p) · z^p。"""
    def __init__(s, cam, p):
        z = cam[2] ** p; ox, oy = cam[0] * p, cam[1] * p
        cx, cy = D.AR / 2, 0.5
        s.a = z; s.bx = cx - (cx + ox) * z; s.by = cy - (cy + oy) * z; s.p = p
    def pt(s, x, y): return x * s.a + s.bx, y * s.a + s.by
    def inv(s, x, y): return (x - s.bx) / s.a, (y - s.by) / s.a
    def fr(s, f):
        x, y = s.pt(f[0], f[1]); return (x, y, f[2] * s.a, f[3])
    def __enter__(s):
        global CUR
        CUR = s
        a, bx, by = s.a, s.bx, s.by
        Xw = (SCR[0] - bx) / a; Yw = (SCR[1] - by) / a
        K.FULL = (Xw, Yw, SCR[2]); D.X, D.Y = Xw, Yw
        def tp(polys): return [[(p[0] * a + bx, p[1] * a + by) for p in q] for q in polys]
        K.shapes = lambda polys: ORIG['Ks'](tp(polys))
        K.shapes_fine = lambda polys, ss=24: ORIG['Kf'](tp(polys), ss)
        D.shapes = K.shapes
        class VW(ORIG['Win']):
            def __init__(w, x0, y0, x1, y1):
                ORIG['Win'].__init__(w, x0 * a + bx, y0 * a + by, x1 * a + bx, y1 * a + by)
        K.Win = VW
        K.gblur = lambda arr, sg: ORIG['Kg'](arr, sg * a)
        D.gblur = K.gblur
        D.shift = lambda arr, dx, dy: ORIG['Dsh'](arr, dx * a, dy * a)
        return s
    def __exit__(s, *e):
        global CUR
        CUR = None
        K.FULL = SCR; D.X, D.Y = SCR[0], SCR[1]
        K.shapes, K.shapes_fine, D.shapes, K.Win = ORIG['Ks'], ORIG['Kf'], ORIG['Ds'], ORIG['Win']
        K.gblur, D.gblur, D.shift = ORIG['Kg'], ORIG['Dg'], ORIG['Dsh']

CUR = None          # 现在在哪个 View 里（None 是没有镜头，画面坐标）

def scr():
    """现在这层（窗口里）每个像素在画面上的坐标。在 View 里也对。"""
    v = CUR
    return (D.X * v.a + v.bx, D.Y * v.a + v.by) if v else (D.X, D.Y)

# =====================================================================
# 二、晨昏线（夜左昼右）
# =====================================================================
# 线 = 过点 (xb·AR, py)、方向转了 a 弧度的直线，再沿线弯 bend。到线的距离：负是夜，正是白天。
#   a = 0 竖直（白天在右）；a < 0 是「\」；a > 0 是「/」；a 转到 -π/2 时线横过来、白天在上面。
#   bend < 0：中间鼓向白天（《圆》片头那条大弧）。
#   xb 是真的数：北纬 39.9° 冬至白天占一天 38.2%、夏至 61.8%、二分 50% → 冬至 0.618、二分 0.5、夏至 0.382。
def term_dist(xb, a=0.0, bend=0.0, py=0.5, X=None, Y=None):
    """到晨昏线的距离（画面单位）。X、Y 不给就用现在的画面网格 D.X、D.Y。"""
    X = D.X if X is None else X; Y = D.Y if Y is None else Y
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = X - xb * D.AR, Y - py
    u = dx * ca + dy * sa                    # 垂直于线（正 = 白天）
    w = -dx * sa + dy * ca                   # 沿着线
    return u - bend * w * w

# =====================================================================
# 三、整体调色：三支片每段都套它，接口才接得上
# =====================================================================
GRADE_K = 0.16
def grade(img):
    """对比轻轻加强、暗部多一点——只压暗部和中间偏暗的地方，亮度 0.82 以上几乎不动，不发灰。
    按亮度算一个倍数乘到三个通道上（颜色不变淡）。"""
    L = np.clip(img.mean(2), 1e-4, 1.0)
    f = 1 - (GRADE_K * (1 - L) ** 1.6 * D.sstep(0.0, 0.10, L) + 0.03 * D.sstep(0.35, 0.0, L)) * D.sstep(0.82, 0.55, L)
    img *= f[..., None]
    return img
