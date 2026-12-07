# 改了引擎以后，证明画面没变：同一支片的两份入口（旧的 / 新的）在几个时刻各出一张，逐像素比。
# 两份入口都要支持 `入口.py frame <秒> <高> <out.png>`（引擎的 Film 和三支片的老写法都支持）。
# 用法：python3 逐像素对比.py <旧入口.py> <新入口.py> <高> <秒> [秒 ...] [--out 存图的目录]
#   每个时刻打印 最大差、不同的像素数；全部为 0 才算过。出图放 --out（不给就放系统临时目录）。
import sys, os, subprocess, tempfile
import numpy as np
from PIL import Image
a = sys.argv[1:]
out = None
if '--out' in a: i = a.index('--out'); out = a[i + 1]; a = a[:i] + a[i + 2:]
if len(a) < 4: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
old, new, h, ts = os.path.abspath(a[0]), os.path.abspath(a[1]), a[2], a[3:]
out = os.path.abspath(out) if out else tempfile.mkdtemp(prefix='逐像素对比_'); os.makedirs(out, exist_ok=True)
env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
ok = True
for t in ts:
    ims = []
    for tag, entry in (('旧', old), ('新', new)):
        p = os.path.join(out, '%s_%s_%s.png' % (tag, h, t))
        r = subprocess.run([sys.executable, os.path.basename(entry), 'frame', t, h, p], cwd=os.path.dirname(entry), env=env, capture_output=True, text=True)
        if r.returncode or not os.path.exists(p): print(r.stdout[-800:], r.stderr[-1500:]); sys.exit('出图失败：%s %s 秒' % (entry, t))
        ims.append(np.asarray(Image.open(p)).astype(np.int16))
    if ims[0].shape != ims[1].shape:
        ok = False; print('%8s 秒  尺寸不同 %s %s' % (t, ims[0].shape, ims[1].shape)); continue
    d = np.abs(ims[0] - ims[1]); n = int((d.max(2) > 0).sum())
    ok &= n == 0
    print('%8s 秒  %s  最大差 %d  不同的像素 %d / %d' % (t, '相同' if n == 0 else '不同', d.max(), n, d.shape[0] * d.shape[1]), flush=True)
print('图在', out)
print('过：全部逐像素相同' if ok else '不过：有不同的')
sys.exit(0 if ok else 1)
