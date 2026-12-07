# 兼容壳：《水》用了《圆》film2_b 里的三样：P5（只读 steam_shadow 和 steam）、plume（热气）、leaf_poly / leaf_veins（枫叶）。
# 引擎里对应 engine.motifs.plume / maple_poly / maple_veins。这里只留这几样，画法一样。
# 老代码会写 `FB.P5 = dict(FB.P5, steam_shadow=...)` 换影子颜色，所以 plume 每次从本模块的 P5 里读。
import os, sys
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))     # skill 根目录
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)
import numba
from engine import paint as D, fast as K, camera as F, motifs as _M
numba.set_num_threads(min(3, numba.config.NUMBA_NUM_THREADS))     # 原文件 import 时设 3 线程（只影响快慢）
c = D.c

# 《圆》定标帧.py 的 P5（汤圆那张），原样留着
P5 = dict(
    xb=0.618, night=D.COBALT, night_hi=c(92, 80, 220), band=D.LILAC, day=c(176, 221, 232),
    stars=[(0.30, 0.20, 0.012), (0.14, 0.60, 0.010)],
    bowl_y=0.535, bowl_rx=0.50, rim_ry=0.125, bowl_bot=0.90, foot_hw=0.17, foot_y=0.935, foot=False,
    bowl=D.RED, bowl_light=c(255, 150, 110), bowl_inner=c(150, 40, 36),
    soup=c(250, 228, 184), soup_deep=c(236, 184, 120), tang_shadow=c(226, 200, 170), water=0.560,
    in_bowl=False,
    steam=dict(path=[(0.850, 0.56), (0.800, 0.43), (0.845, 0.30), (0.800, 0.17), (0.700, 0.05), (0.630, -0.10)],
               width=[0.100, 0.110, 0.125, 0.140, 0.160, 0.180], soft=0.022, a=0.94),
    steam_shadow=c(176, 170, 226),
    shadow=(0.940, 0.34, 0.030, 0.75),
    text='',
)

def plume(img, cl, w, soft, a, root_y=None, brk=0.0, seed=0):
    return _M.plume(img, cl, w, soft, a, root_y, brk, seed, shadow=P5['steam_shadow'])

MAPLE, MAPLE_VEINS = _M.MAPLE, _M.MAPLE_VEINS
leaf_poly = _M.maple_poly
leaf_veins = _M.maple_veins
