"""喷枪颗粒风引擎（eian-airbrush-grain）。

    from engine import paint as D, fast as K, camera as F2     # 三支片都这么叫：D 画笔、K 加速和动画、F2 镜头和调色
    from engine import motifs, run                               # 现成小画法（热气、枫叶）；出片（Film）

paint   画布、配色、喷点 stip/spray、一边硬一边虚、形状、图层、ramp、字体、颗粒
fast    快模糊 gblur、窗口 Win、窗口里的 shapes/Layer、lerp/u01/ease/kf/wave、star、sheet
camera  setup(h)、视差层 View、晨昏线 term_dist、grade()
text    画面字 Captions（亮底垫暖黑软影子；dark 样式是暖黑字）、片名
motifs  plume（热气 / 雾带）、maple_poly / maple_veins（枫叶）
run     Film：段落表、字幕、render、frame/video/sheet/check/动检/4K/合成 命令
compat  老代码的同名壳（定标帧、film、film2、film2_b），让《水》《光》原代码不改一行就能跑
说明见 references/engine.md。
"""
