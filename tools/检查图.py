# 检查图：按 t = n/8 秒抽帧拼图（一拍三：每张画都要单看立得住）。每 5 秒一张图，8 列。
# 对视频还查是不是真的一拍三（同一张画的 3 帧一样，换张的地方不一样）。
# 用法：python3 检查图.py <片子.mp4 或 片子.py> <输出目录> [起=0] [止=片尾] [每格宽=320] [隔几张=1]
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _lib
a = sys.argv[1:]
if len(a) < 2: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
src = _lib.load(a[0]); out = a[1]; os.makedirs(out, exist_ok=True)
t0 = float(a[2]) if len(a) > 2 else src.T0; t1 = float(a[3]) if len(a) > 3 else src.END
tw = int(a[4]) if len(a) > 4 else 320; every = int(a[5]) if len(a) > 5 else 1
ok = True
if src.kind == 'video': ok = _lib.report_on3(a[0], t0, t1)
s = t0
while s < t1 - 1e-6:
    e = min(s + 5.0, t1)
    ims = src.drawings(360, every, s, e)
    p = os.path.join(out, '检查图_%05.2f-%05.2f秒.jpg' % (s, e))
    if os.path.exists(p): print('  已存在，不覆盖：', p)
    else: _lib.contact(ims, 8, tw, p); print('  saved', p, len(ims), '张', flush=True)
    s = e
sys.exit(0 if ok else 1)
