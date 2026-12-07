#!/usr/bin/env python3
"""《圆》的配乐：办法全用 templates/配乐.py（节拍追踪、剪点对到鼓的起音、等功率交叉淡化、两遍响度），这里只填《圆》的拼法。

这是给一首约 124 BPM、有鼓有铜管的曲子剪的：PIECES 里的秒数都是那首曲子上的真实拍（节拍追踪 + 1 ms 精修）。
曲子不附带，路径由你填在下面的 SONG。换一首曲子，PIECES 要重新挑：先跑 beats，照着拍挑入点、出点。
VISUAL 是画面上那几下（段落开始）在片里的秒，画面没改就不用动。

用法（要有 numpy、ffmpeg、ffprobe）：
  python3 配乐.py beats    节拍追踪整首曲子，存 输出/拍.json
  python3 配乐.py plan     只算排法和检查，不写文件
  python3 配乐.py build    写配乐 wav（约 -14 LUFS）+ 画面 -c:v copy 合进母版（默认 输出/圆_4K.mp4，film.py 合成出来的）
已存在的文件不覆盖。
"""
import os, sys, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '输出')

# ======================= 要填的 =======================
SONG = ''                                            # 曲子（wav 最好）的路径。必填，只读
MASTER = os.path.join(OUT, '圆_4K.mp4')              # 无声母版（也可以填预览 mp4 先试）

# 《圆》的拼法（曲子秒数）。marks 是块里每一段的起点，只用来报它落在片里哪一秒。
PIECES = [
    dict(src_in=0.0,      src_out=11.9538,  marks=[('段1', 0.0), ('段2', 8.0098)]),       # 开头连着两段
    dict(src_in=29.6328,  src_out=37.4698,  marks=[('段3', 29.6328), ('段4', 31.5688)]),
    dict(src_in=43.3433,  src_out=47.2663,  marks=[('段5', 43.3433)]),
    dict(src_in=94.7348,  src_out=100.7438, snap_out=False, marks=[('段6', 94.7348)]),    # 安静段：出点的起音很弱，用推出来的拍
    dict(src_in=179.9068, src_out=189.780,  marks=[('段7', 179.9068)]),                   # 最后一块：出点就是片尾，不吸
]
VISUAL = {'段1': 0.952, '段2': 8.932, '段3': 12.797, '段4': 14.730, '段5': 20.525, '段6': 24.389, '段7': 30.185}
TOL = 0.65                                           # 段落起点和画面允许差多少秒（这支片对的是段落，不是单个重拍）
BPM = 124.0
HEAD = 'auto'                                        # 片头空出 片长 − 各块之和 的静音（约 0.4 秒）
FADE_IN, FADE_OUT = 0.005, 0.030
# ======================================================

def _template():
    """找 skill 里的 templates/配乐.py，当模块载进来。"""
    d = HERE
    for _ in range(6):
        p = os.path.join(d, 'templates', '配乐.py')
        if os.path.isfile(p): break
        d = os.path.dirname(d)
    else:
        root = os.environ.get('AIRBRUSH_GRAIN_HOME', '')
        p = os.path.join(root, 'templates', '配乐.py')
        if not os.path.isfile(p): sys.exit('找不到 templates/配乐.py。设环境变量 AIRBRUSH_GRAIN_HOME=skill 根目录。')
    spec = importlib.util.spec_from_file_location('配乐模板', p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

M = _template()
M.SONG, M.MASTER = SONG, MASTER
M.OUT_WAV, M.OUT_MP4 = os.path.join(OUT, '配乐_40秒.wav'), os.path.join(OUT, '圆_带配乐.mp4')
M.OUT_PNG, M.BEATS_JSON = os.path.join(OUT, '配乐接口.png'), os.path.join(OUT, '拍.json')
M.FILM, M.BPM, M.PIECES, M.VISUAL, M.TOL, M.HEAD = 40.0, BPM, PIECES, VISUAL, TOL, HEAD
M.FADE_IN, M.FADE_OUT = FADE_IN, FADE_OUT

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd in ('beats', 'build'): os.makedirs(OUT, exist_ok=True)
    {'beats': M.beats_cmd, 'plan': M.plan, 'build': M.build}.get(cmd, lambda: print(__doc__))()
