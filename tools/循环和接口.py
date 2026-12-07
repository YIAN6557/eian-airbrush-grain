# 循环和接口差：首尾相接能循环（END 那一刻 = 0 秒那一刻），每个段落交界两边是同一张画。
# 对代码：720 高、不加颗粒、调过色，平均差 /255 都要 < 0.02。
# 交界不在画的时刻（n/8 秒）上时，那一刻不会出画：改比交界前后最近的两张画，差 ≤ 前后相邻两张画差的中位数 × 2 算过。
# 对视频：只能比最后一张画和第一张画（带颗粒），差不超过一般相邻两张的 1.5 倍算过，只当参考。
# 用法：python3 循环和接口.py <片子.py 或 片子.mp4> [高=720]
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _lib
a = sys.argv[1:]
if not a: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
sys.exit(0 if _lib.report_seams(_lib.load(a[0]), int(a[1]) if len(a) > 1 else 720) else 1)
