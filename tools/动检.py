# 动检：每一秒都有东西在动。每秒 8 张画，相邻两张的平均差（360 高、不加颗粒），每秒的平均要 ≥ 4.41。
# 4.41 是《圆》第二版每秒「相邻两张平均差」的下四分位，只当下限：过了不等于动得够好看。
# 用法：python3 动检.py <片子.py 或 片子.mp4> [起] [止]
#   对代码跑才准；对视频跑带着颗粒，数偏大，只当参考。
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _lib
a = sys.argv[1:]
if not a: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
sys.exit(0 if _lib.report_motion(_lib.load(a[0]), 360, float(a[1]) if len(a) > 1 else None, float(a[2]) if len(a) > 2 else None) else 1)
