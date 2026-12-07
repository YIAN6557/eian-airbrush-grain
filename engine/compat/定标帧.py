# 兼容壳：老代码 `import 定标帧 as D` 拿到的就是 engine.paint 本身（同一个模块对象，读写都通）。
# 《圆》专用的画面（P1–P5、雪丘、燕子、荷叶、雁……）不在引擎里，老代码要用请改 import 原来的文件。
import os, sys
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))     # skill 根目录
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)
from engine import paint as _m
sys.modules[__name__] = _m
