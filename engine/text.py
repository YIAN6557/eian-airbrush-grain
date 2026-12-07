# 喷枪颗粒风引擎 · 画面字（《水》《光》改进过的那套）。
#   角落小字：左下，米白，苹方，中文字高约 0.026 画面高。淡入 0.6 秒、淡出 0.5 秒。
#   style='light'（默认）：米白字，字下垫一层暖黑软影子（σ 0.005 画面高，浓 0.55），
#                          影子只在底色亮的地方出现（乘 sstep(0.55, 0.85, 底的亮度)），暗底上和《圆》一样。
#   style='dark'：暖黑字、不要影子（《光》大寒：整片冰蓝亮底，米白字只有 1.36:1，改成暖黑字到 10.6:1）。
#                 字周围一小圈里比底亮的碎点（雪）先抹回底色，雪不压字、不贴字。
#   片名 title()：画面正中偏下（基线 0.895），字号 0.050，米白 0.92。
# 字的形状只排一次（按 字、画面高 缓存）。都在 grade() 之后、颗粒之前画（run.Film.render 已经排好顺序）。
import numpy as np
from . import paint as D, fast as K

F = np.float32
SHADOW_SIG = 0.005        # 影子的模糊（画面高）
SHADOW_A = 0.55           # 影子的浓度
TITLE_AT, TITLE_SIZE = 0.895, 0.050

class Captions:
    def __init__(s):
        s.items = []
        s._cache = {}

    def add(s, text, t_in, t_out, d_in=0.6, d_out=0.5, style='light', at=None, size=None, anchor='ls', opacity=0.9):
        """一条字：t_in 开始淡入（淡 d_in 秒），t_out 开始淡出（淡 d_out 秒）。at、size 不给就是左下角小字。"""
        assert style in ('light', 'dark'), style
        s.items.append(dict(text=text, t_in=t_in, t_out=t_out, d_in=d_in, d_out=d_out, style=style,
                            at=at, size=size, anchor=anchor, opacity=opacity))
        return s.items[-1]

    def title(s, text, t_in, t_out, d_in=0.6, d_out=0.5, style='light'):
        """片名：画面正中偏下。别压在主体和明暗交界上。"""
        return s.add(text, t_in, t_out, d_in, d_out, style, at=('mid', TITLE_AT), size=TITLE_SIZE, anchor='ms', opacity=0.92)

    @staticmethod
    def alpha(it, t):
        return K.ease(K.u01(t, it['t_in'], it['t_in'] + it['d_in'])) * (1 - K.ease(K.u01(t, it['t_out'], it['t_out'] + it['d_out'])))

    def shape(s, it):
        """(框, 字的覆盖, 影子, 不落雪的一圈)，框外扩 4σ，影子不被框切掉。"""
        key = (it['text'], it['at'], it['size'], D.H)
        if key not in s._cache:
            at = it['at']
            if at is not None and at[0] == 'mid': at = (D.AR / 2, at[1])
            m = D.text_mask(it['text'], at, it['size'], it['anchor'])
            ys, xs = np.nonzero(m > 0)
            pd = int(4 * SHADOW_SIG * D.H) + 2
            box = (max(ys.min() - pd, 0), min(ys.max() + 1 + pd, D.H), max(xs.min() - pd, 0), min(xs.max() + 1 + pd, D.W))
            mc = m[box[0]:box[1], box[2]:box[3]].copy()
            s._cache[key] = (box, mc, K.gblur(mc * it['opacity'], SHADOW_SIG), D.sstep(0.03, 0.12, K.gblur(mc * it['opacity'], 2 * SHADOW_SIG)))
        return s._cache[key]

    def draw(s, img, t):
        for it in s.items:
            a = s.alpha(it, t)
            if a <= 0: continue
            (y0, y1, x0, x1), m, sh, zone = s.shape(it)
            sub = img[y0:y1, x0:x1]
            if it['style'] == 'dark':
                base = np.median(sub.reshape(-1, 3), axis=0).astype(F)
                snow = D.sstep(0.02, 0.07, sub.mean(2) - float(base.mean()))
                D.put(sub, zone * snow * a, base)
                D.put(sub, m * a, D.INK)
                continue
            b = D.sstep(0.55, 0.85, sub.mean(2))
            D.put(sub, sh * (SHADOW_A * a) * b, D.INK)
            D.put(sub, m * it['opacity'] * a, D.CREAM)

    def masks(s, h=None):
        """给检查工具用：[(条目, 整幅大小的字的覆盖 0–1)]。要先 setup。"""
        out = []
        for it in s.items:
            (y0, y1, x0, x1), m, _, _ = s.shape(it)
            full = np.zeros((D.H, D.W), F); full[y0:y1, x0:x1] = m
            out.append((it, full))
        return out
