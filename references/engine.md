# 引擎说明（engine/、templates/、tools/）

这份管：画图引擎有哪些函数、怎么起一支新片、命令怎么跑、检查工具怎么用、出 4K 要多久。
画面怎么设计、规矩和教训，看同目录的 style.md、design.md、pitfalls.md、production.md。

## 一、是什么

- 全用 numpy 逐像素算，Pillow 画形状和字，numba 加速模糊。不用 Blender，不花钱。
- 要的东西：Python 3.9 以上，numpy、Pillow、numba；ffmpeg、ffprobe；一个中文字体（见「五、字体」）。
- 函数是从《圆》的代码原样搬来的。三支片的画法都靠它，改一个数，三支片的画面都会变（见「八、改引擎的规矩」）。

```
engine/
  paint.py    画笔：画布、配色、喷点、一边硬一边虚、形状、图层、字体、颗粒
  fast.py     加速和动画：快模糊、窗口 Win、kf / ease、星星、连续帧图
  camera.py   setup(h)、视差层 View、晨昏线 term_dist、grade()
  text.py     画面字 Captions（亮底垫影子 / 暖黑字）、片名
  motifs.py   现成小画法：plume（热气、雾带）、maple_poly（枫叶）
  run.py      Film：段落表、字幕、出帧、预览、检查、4K
  compat/     老代码的同名壳：定标帧.py、film.py、film2.py、film2_b.py
examples/圆/  《圆》全片的代码（入口 film.py；画法.py、动画.py、前段.py、后段.py；配乐.py；回归基准/）
templates/
  film.py     新片骨架（能直接跑）
  配乐.py     剪曲子模板
tools/
  量色.py  量紫.py  动检.py  字幕对比度.py  循环和接口.py  检查图.py  逐像素对比.py
```

## 二、起一支新片

1. 把 `templates/film.py` 复制到新片的代码目录，改个名（比如 `雪.py`）。
2. 告诉它引擎在哪：设环境变量 `AIRBRUSH_GRAIN_HOME=skill 根目录`。不设的话，它会在自己上面几层、`~/.agents/skills/eian-airbrush-grain`、`~/.claude/skills/eian-airbrush-grain` 里找。
3. 先跑一张：`python3 雪.py frame 2 720 某处.png`。
4. 把示例那一段 `scene_demo` 换成自己的段。每段一个函数 `scene_xxx(t)`，返回没加颗粒的画，用 `@FILM.segment(起, 止)` 登记。
5. 字幕：`FILM.captions.add('立春  Beginning of Spring', 淡入起, 淡出起)`；片名 `FILM.captions.title(...)`。
6. 每改一轮跑 `check`。

画一段的样子（示例段就是这么写的）：

```python
from engine import paint as D, fast as K, camera as F2, run
FILM = run.Film(name='雪', t0=0.0, end=40.0)

@FILM.segment(0.0, 3.0)
def scene_a(t):
    img = D.new_img()
    with F2.View(cam_at(t), 0.3):          # 远景，视差 0.3
        ...                                  # 天、晨昏线
    with F2.View(cam_at(t), 1.0):           # 主角那层
        with K.Win(x0, y0, x1, y1) as w:     # 只在这个窗口里画（快很多）
            im = w.of(img)
            m = D.disc(cx, cy, r)
            L = K.Layer(); L.fill(m, D.CREAM)
            L.tint(m * 0.85 * D.spray(D.sstep(0.35, -1.0, u), 0.3, 0, 0.3), 冷色)   # 背光那侧喷冷色
            D.comp(im, L, 0.016, D.sstep(-0.1, -0.9, u))                            # 背光的边虚开
    return img
```

## 三、命令

都在片子代码的目录里跑。`高` 是画面高：360 查帧、720 预览、1646 成片（宽 = int(高 × 7/3)，21:9）。

| 命令 | 做什么 |
|---|---|
| `python3 片.py frame <秒> [高] <out.png>` | 出一张（带字幕、颗粒） |
| `python3 片.py video <out.mp4> [高] [起] [止]` | 一拍三预览，直接送 ffmpeg，不落帧文件。720 高全片约几分钟 |
| `python3 片.py sheet <out.jpg> [高] [起] [止] [隔几秒] [几列] [每格宽]` | 连续帧图，默认每张画都出 |
| `python3 片.py check [高] [quick]` | 全部自动检查，quick 不跑动检 |
| `python3 片.py 动检 [高] [起] [止]` | 只跑动检 |
| `python3 片.py 4K <帧目录> [高=1646]` | 正式渲：每张画存 PNG，断了重跑同一条接着来。**先问过用户再跑** |
| `python3 片.py 合成 <帧目录> <out.mp4>` | PNG 合成 24 帧无声母版，合完报帧数、时长、尺寸 |

## 四、要记住的几件事

- **单位**：x 从 0 到 AR（7/3），y 从 0 到 1，都按「画面高」算，y 往下是正。同一份代码出 360 和 1646。
- **一拍三**：每张画停 3 帧，一秒 8 张。第 k 张画 = `render(k*3/24, seed=k)`，颗粒种子 = 第几张画。动作照一秒 8 张设计，查帧按 t = n/8 秒取。
- **出一张的顺序**：段落画面（不加颗粒）→ `grade()` → 字幕 → 颗粒 → 8 位。`grade()` 每段都要套，接口才接得上（Film 已经排好）。
- **setup**：一支片只调 `F2.setup(h)`（Film 会自己调）。它先用 FFT 模糊算喷点底噪，再把模糊换成快的 numba 版。别直接调 `D.setup`。
- **View 是临时换模块里的东西**：在 `with F2.View(...)` 里，`D.X`、`D.Y`、`D.shapes`、`K.shapes`、`K.Win`、`K.gblur`、`D.gblur`、`D.shift` 都换成这一层的。所以 View 里要写 `D.shapes(...)`、`K.Win(...)`，不要在文件开头写 `shapes = D.shapes` 再用（那样拿到的是没换过的）。`F2.CUR` 是现在的 View；`F2.scr()` 回每个像素在画面上的坐标。
- **Win**：只在一个框里画，框里 `D.X`、`D.Y`、喷点底噪都是裁过的。框要比形状大出模糊的范围。框里用 `K.Layer()`（框大小），整幅用 `K.Layer()` 也行（没进框时就是整幅）。
- **几个帮手同时写一支片**：主文件建 `FILM`，别的文件 import 它，在 `attach()` 里 `FILM.add(起, 止, 段)`、`FILM.captions.add(...)`，再 `FILM.attach_hooks.append(attach)`。每人一份文件，不改别人的。交界那一刻两边必须是同一张画，`check` 会量（< 0.02/255）。交界最好放在 n/8 秒上；不在上面时，`check` 改比交界前后最近的两张画，差不大于附近相邻两张差的中位数 × 2 算过。
- **循环**：END 那一刻要等于 0 秒那一刻（`check` 量 `render(END)` 对 `render(0)`）。

## 五、主要的函数

`D` = paint，`K` = fast，`F2` = camera。

**颜色**：`D.c(r, g, b)` 把 0–255 换成 0–1。常量 `INK` 暖黑 (45,38,38)、`CREAM` 米白 (247,241,218)、`COBALT` 钴蓝、`ICE` 冰蓝、`SKY` 天蓝、`LILAC` 丁香、`PURPLE` 紫、`PINK` 粉、`RED` 橙红、`YELLOW` 黄、`MUSTARD` 芥末黄、`GREEN` 深绿、`LEAF` 叶绿、`SPRING` 草绿。`D.LIGHT` 光的方向（从右上来）。

**算数**：`D.sstep(a, b, x)` 平滑台阶；`D.mix(a, b, t)` 插颜色；`K.lerp`、`K.u01(t, t0, t1)`（0–1 的进度）、`K.ease`（慢起慢停）、`K.kf(x, [(时间, 值), ...])`（关键帧，不自己冲过头，要回弹就把冲过头的值写成关键帧）、`K.wave(t, 周期, t0)`。

**喷枪**：`D.spray(a, k=0.28, f=0, smooth=0.2)` 把平滑的量（0–1）变成一粒粒的喷点，平均值不变，几乎所有明暗都走它；`D.stip` 是纯喷点；`f` 选两张底噪里的哪一张。`D.ink(L, m, field, a, f, smooth, col)` 往形状里喷暖黑（或 col）。`D.ramp(u, [(位置, 颜色), ...])` 大面积的两色喷枪过渡（天）。`D.ground_t(d)` 形状上的昼夜过渡。

**一边硬一边虚**：`D.rim(m, off, sig)` 背光那一侧往里收的一圈；`D.edge(m, dx, dy, off, sig)` 贴着某一侧的一圈；`D.away(m, off, sig)` 背光那侧是 1；`D.inside(m, sig)` 离边多深；`D.comp(img, L, blur, w)` 合成图层，给了 w 就只在 w=1 那侧虚。

**形状**：`D.shapes([多边形...])`（超采样抗锯齿）、`K.shapes`（在窗口里）、`K.shapes_fine`（很小的东西，点位更准）；`D.disc(cx, cy, r)`；`D.outline([(x, y), (x, y, 1), ...])` 手调的闭合轮廓，第三个数是 1 就是尖角；`D.curve` 穿过一串点的开口曲线；`D.bez` 贝塞尔；`D.ribbon(中线, 宽)` 带子；`D.slit(a, b, w, bend, lens)` 一道切口（梳齿、叶脉镂空）；`D.tf(pts, x, y, s, rot, sy, flip)` 把形状自己坐标的点放到画面上；`D.ellipse_pts`、`D.place`、`D.taper`、`D.leaf_w`、`D.spline`、`D.poly`、`D.along`、`D.star_pts`。

**图层**：`L = K.Layer()`；`L.fill(m, 颜色)` 平涂；`L.tint(m, 颜色)` 在已有的形状里改色，不改形状。`D.put(img, m, 颜色)` 直接涂到画上。`D.shift(a, dx, dy)` 平移。

**镜头和天**：`F2.View(cam, p)`，cam = (x, y, 缩放)；`v.pt(x, y)` 世界点到画面、`v.inv` 反过来。`F2.term_dist(xb, a, bend, py)` 到晨昏线的距离（负是夜、正是白天），xb 在 0.382–0.618 之间（北纬 39.9° 冬至 0.618、二分 0.5、夏至 0.382）。`F2.grade(img)` 整体调色。

**加速**：`K.gblur(a, s)`（s 是画面高）；`with K.Win(x0, y0, x1, y1) as w:`，`w.of(img)` 是框里那块，`w.empty` 框在画外。

**现成小画法**（`from engine import motifs`）：`motifs.plume(img, 中线, 宽, soft, a, root_y, brk, seed, shadow)` 一股热气 / 雾带（朝光那侧利、背光那侧化开，brk 散成雪片）；`motifs.maple_poly(x, y, s, rot, flip, sq)`、`motifs.maple_veins(...)` 枫叶。

**字**：`FILM.captions.add(字, 淡入起, 淡出起, d_in=0.6, d_out=0.5, style='light')`。`light`：米白字，亮底上垫暖黑软影子（只在底亮的地方出现）。`dark`：暖黑字，不要影子，字周围不落雪——整片亮底（冰蓝雪地）上用它。`title()` 片名在画面正中偏下。

**出东西**：`FILM.render(t, h, grain, seed, captions)`、`frame`、`video`、`sheet`、`seams`、`check`、`frames`（4K PNG）、`encode`。`K.sheet([(t, 图), ...], 列, out, 每格宽)` 拼图。`D.to8`、`D.grain(img, seed)`、`D.new_img()`。

## 六、字体

找字体的顺序：`D.set_font(路径, ttc里第几个)` → 环境变量 `AIRBRUSH_FONT`（`AIRBRUSH_FONT_INDEX`）→ 苹方（macOS 自带，三支片都用它）→ 常见的开源中文字体（Noto Sans CJK、思源黑体、文泉驿、微软雅黑……）。用的不是苹方时会打印一句提醒（字形和三支片不一样）。都找不到就报错，告诉你怎么装（Linux：`sudo apt install fonts-noto-cjk`）或怎么指定。

## 七、检查工具（tools/）

都能对新片的视频或代码直接跑，给出 过 / 不过（退出码 0 / 1）。`check` 命令一次跑完前五个。

| 工具 | 查什么 | 门槛 | 对《光》跑的结果（2026-12-06） |
|---|---|---|---|
| `量色.py <视频或代码> [高] [隔几秒]` | 暖黑面积、平均饱和度（缩到 420×180 量；暖黑 = 亮度 < 0.32 且饱和 < 0.45） | 暖黑 ≥ 15%（最好两三成，< 20% 提醒）；饱和度 ≤ 0.45 | 成片：暖黑 22%、饱和度 0.40，过（审片试改时 24 张量的是 18%、0.42） |
| `量紫.py <视频或代码> [高]` | 成块的暗紫（色相 252–320°、饱和 > 0.25、亮度 0.08–0.45，3×3 腐蚀后的面积），每张画都量 | 每张 < 1% | 成片：最多 38.5 秒 0.29%，过（返工后对代码量是同一张 0.38%） |
| `动检.py <代码> [起] [止]` | 每秒 8 张，相邻两张平均差（360 高、不加颗粒） | 每秒 ≥ 4.41（只当下限） | 代码：40 秒全过，最低 19–20 秒 5.27 |
| `字幕对比度.py <代码> [高]` | WCAG：字芯的中位亮度 对 字外一圈（含影子）的中位亮度，在每条字全亮那段的正中间量 | ≥ 3:1 | 大寒 10.2:1（暖黑字；原来记的 10.3）、寒露 3.3、大暑 7.8、惊蛰 10.6、片名 12.0，过 |
| `循环和接口.py <代码或视频> [高]` | 每个段落交界两边、END 对 0 秒（720 高、不加颗粒） | 平均差 < 0.02/255（交界不在 n/8 秒上时：前后最近两张的差 ≤ 附近相邻两张差的中位数 × 2） | 代码：9.0、30.0 秒交界和 40=0 都是 0.0000，过 |
| `检查图.py <视频或代码> <输出目录> [起] [止]` | 按 t = n/8 秒拼图，每 5 秒一张；视频还查是不是真的一拍三 | 换张处的差要明显大于同一张画里 | 成片：同一张画里 0.000、换张处 17.1，过 |
| `逐像素对比.py <旧入口> <新入口> <高> <秒...>` | 改了引擎以后，同一支片新旧两份代码出的图是不是一模一样 | 全部 0 | 见下一节 |

视频上量动检、循环带着颗粒，只当参考；准的要对代码跑。字幕对比度只能对代码跑。

## 八、改引擎的规矩

- 引擎里的函数体不要随手改。改了以后跑回归：`python3 examples/圆/film.py 回归`。它在 7 个时刻（0、6、14.375、24、32、37.5、40 秒，360 高、不加颗粒、带字幕和片名）出图，和 `examples/圆/回归基准/` 里存的逐像素比，全部相同才算过（退出码 0）。
- 回归基准是在 macOS、苹方、numpy 2.0.2、Pillow 11.3 上做的。换了机器、字体或这几样的版本，没改引擎时也可能不同：**改引擎以前**先跑一次 `回归`；不同的话，先 `python3 examples/圆/film.py 回归 存` 在本机存一份基准（默认放 `examples/圆/输出/回归基准_本机/`），改完再 `python3 examples/圆/film.py 回归 examples/圆/输出/回归基准_本机` 比。
- 要看具体哪里变了：`tools/逐像素对比.py <旧入口> <新入口> <高> <秒...>` 让改前、改后两份代码各出图逐像素比（两份入口都支持 `frame <秒> <高> <out.png>`）。
- 2026-12-06 抽引擎时：《圆》全片 320 张画在 180 高、360 高逐张 md5 相同，12 个时刻 360 高、2 个时刻 720 高（含字幕、片名）逐像素相同；还用另外两支片验过。
- 要加新本事，加新函数，不动老函数。
- 老代码（三支片当年的写法 `import 定标帧 as D`、`import film as K`、`import film2 as F2`）：把 `engine/compat/` 放到它的 `sys.path` 上就能不改一行跑。壳拿到的就是引擎模块本身。《圆》专用的画面（雪丘、燕子、西瓜……）不在引擎里，在 `examples/圆/`。
- 《圆》的命令（在 `examples/圆/` 里跑，不给输出路径就放到 `输出/`，它不进 git）：`python3 film.py frame 14.375 360`、`python3 film.py video`（360 高全片预览）、`python3 film.py check`、`python3 film.py 4K` 再 `python3 film.py 合成`、`python3 film.py 回归`。说明见 `examples/圆/README.md`。

## 九、出 4K 和速度

- 一台 M 系列笔记本上：`NUMBA_NUM_THREADS=4 python3 片.py 4K 帧目录`，4K 每张约 7 秒，320 张约 36 分钟。**先问过用户再跑。**一次只跑一个重任务，跑完查一下有没有残留的 python / ffmpeg。
- 360 高每张约 0.3–1 秒，720 高约 0.6–1.7 秒；720 全片预览几分钟。
- 只改了几段：把变了的那些 PNG 挪走（别删），再跑一次 `4K`，只补那些张，然后 `合成`。
- 云端多路出：每路跑一部分 k（`FILM.frames(目录, 1646, ks=[...])`），代码一行不改；字体用 `AIRBRUSH_FONT` 指过去。先在云端和本机各出几张 720 高的比一下（字边上可能差一点，是 freetype 版本不同）。
- 合成参数：`-framerate 8 → -r 24`，crf 16、preset slow、yuv420p、bt709。

## 十、配乐（templates/配乐.py）

复制到新片目录，在文件开头填曲子路径 `SONG`、母版 `MASTER`、片长、大概的 BPM。

1. `python3 配乐.py beats`：节拍追踪整首曲子，列出每一拍（#编号、秒、起音强弱），存 `拍.json`。
2. 照着拍和画面挑剪点，填 `PIECES`（每块 src_in、src_out、marks）和 `VISUAL`（画面上那几下在片里的秒）。
3. `python3 配乐.py plan`：剪点吸到 ±15 ms 内最近的起音，报每块在片里的位置、对画面差多少毫秒。
4. `python3 配乐.py build`：拼（20 ms 等功率交叉淡化，在起音前 4 ms 结束）→ 响度两遍法到约 −14 LUFS、真峰值 ≤ −1.2 → 画面 `-c:v copy` 合进母版 → 量每个接口前后的拍距 → 出接口波形图 → 核对画面 md5 没变。已存在的文件不覆盖。

《圆》的拼法在 `examples/圆/配乐.py`（它直接用这个模板，只填了 PIECES）。用它试过：片头静音 0.405 秒（原来 0.404），−14.1 LUFS、真峰值 −1.6 dBTP（原来 −14.2、−1.6），接口跨拍和当地拍差 +12、−9、+7、+5 ms。
