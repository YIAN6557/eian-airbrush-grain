# 兼容壳：老代码 `import film2 as F2` 拿到的就是 engine.camera 本身。
import os, sys
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))     # skill 根目录
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)
from engine import camera as _m
sys.modules[__name__] = _m
