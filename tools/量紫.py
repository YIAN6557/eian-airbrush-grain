# 成块的暗紫（暖黑上薄薄喷一层钴蓝会混出 #261E36 这种暗紫，这个风格不要紫）。每张画都量，每张都要 < 1%。
# 量法：缩到 420×180；色相 252–320°、饱和 > 0.25、亮度 0.08–0.45；3×3 腐蚀一次以后还剩的比例。
# 用法：python3 量紫.py <片子.mp4 或 片子.py> [高=360]
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _lib
a = sys.argv[1:]
if not a: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
sys.exit(0 if _lib.report_purple(_lib.load(a[0]), int(a[1]) if len(a) > 1 else 360) else 1)
