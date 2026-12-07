# eian-airbrush-grain

**喷枪颗粒风短片 · 纯代码 · 给 Claude Code 和 Codex 用的 Skill**

大块平涂色面，明暗是从一侧喷上去的粗颗粒，形状一边硬一边虚，颜色很少。画面一直在变，一个图案变成另一个图案，不切镜头。一拍三，整片盖一层黑白胶片颗粒，21:9 宽银幕。

全部用 numpy 逐像素算出来。不用 Blender，不用 AI 生成画面，不花钱，同一份代码能出 360 高的检查帧，也能出 4K 成片。

## 里面有什么

```
SKILL.md        给 AI 看的总入口：先读什么、做一支片的步骤
engine/         画图引擎：喷点、一边硬一边虚、手调轮廓和镂空、视差镜头、晨昏线、调色、画面字、颗粒、出帧和出 4K
templates/      新片骨架 film.py（能直接跑）、剪配乐模板 配乐.py
tools/          自动检查：暖黑占比和饱和度、暗紫、动检、字幕对比度、交界和循环、连续帧图、逐像素对比
references/     规矩和教训：画法和配色、怎么设计一支新片、试过不行的画法、做片流程、引擎说明
examples/圆/    一支完整的例子片《圆》Full Circle（40 秒节气片）的全部代码
```

## 它不是一键出片

每个画面怎么变成下一个画面，每支片都要重新设计、重新写。这个 skill 让新片从对的地方起步：引擎已经会画这个风格，规矩里写着三支片做下来踩过的坑，检查工具会把「颜色太艳」「暗处混出紫」「某一秒停住了」「字在亮底上看不见」这些问题量出来。

最适合的题目：主角是干脆的几何形（圆、月亮、太阳、水滴、一点光），题目本身是慢慢渐变的（节气、昼夜、四季）。

## 例子片《圆》

40 秒，冬至 → 春分 → 夏至 → 秋分 → 冬至，首尾相接能循环。主角一直是一个圆：月亮 → 日月各半 → 西瓜 → 满月 → 汤圆 → 回到月亮。代码在 `examples/圆/`，怎么出帧、出预览、出 4K 见那里的 `README.md`。

## 安装

需要：
- Python 3.9 以上，装好 `numpy`、`Pillow`、`numba`
- `ffmpeg`、`ffprobe`
- 一个中文字体：macOS 自带的苹方会自动找到；别的系统装一个开源 CJK 字体（比如 Linux 上 `sudo apt install fonts-noto-cjk`），或用环境变量 `AIRBRUSH_FONT` 指定

装进 Claude Code：

```bash
git clone https://github.com/YIAN6557/eian-airbrush-grain.git ~/.claude/skills/eian-airbrush-grain
```

装进 Codex：

```bash
git clone https://github.com/YIAN6557/eian-airbrush-grain.git ~/.agents/skills/eian-airbrush-grain
```

装好以后，在对话里说「用喷枪颗粒风做一支 40 秒的短片，题目是……」就行。

先试一下引擎能不能跑：

```bash
cd ~/.claude/skills/eian-airbrush-grain/templates
python3 film.py frame 2 720 试一张.png
```

## 致谢

这个风格的手法，是逐帧研究 Ordinary Folk 的动画短片《Creation》学来的。参考片是别人的作品，本仓库不附带，也不教人复刻它的内容。

## 许可证

[MIT](LICENSE)
