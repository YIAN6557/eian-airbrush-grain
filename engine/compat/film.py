# 兼容壳：老代码 `import film as K` 拿到的就是 engine.fast 本身。
import os, sys
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))     # skill 根目录
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)
from engine import fast as _m
sys.modules[__name__] = _m
