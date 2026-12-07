# 暖黑面积和饱和度（《光》的教训：画面里要有压得住的颜色，暖黑占两三成）。
# 用法：python3 量色.py <片子.mp4 或 片子.py> [高=360] [隔几秒=0.5]
#   视频直接量；片子代码会按 t 每隔几秒出一张（带颗粒）。过：暖黑 ≥ 15%、平均饱和度 ≤ 0.45。
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _lib
a = sys.argv[1:]
if not a: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
sys.exit(0 if _lib.report_color(_lib.load(a[0]), int(a[1]) if len(a) > 1 else 360, float(a[2]) if len(a) > 2 else 0.5) else 1)
