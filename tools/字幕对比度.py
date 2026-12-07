# 字幕在亮底上看不看得见：每条字（含片名）在它全亮那段的正中间出一张（不加颗粒），
# 量字的颜色 对 字旁边一圈（含软影子）的颜色，算 WCAG 对比度。低于 3:1 不过。
# 用法：python3 字幕对比度.py <片子.py> [高=720]   （要对代码跑：视频里分不出哪些是字）
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _lib
a = sys.argv[1:]
if not a: print(open(__file__, encoding='utf-8').read().split('\nimport')[0]); sys.exit(2)
sys.exit(0 if _lib.report_captions(_lib.load(a[0]), int(a[1]) if len(a) > 1 else 720) else 1)
