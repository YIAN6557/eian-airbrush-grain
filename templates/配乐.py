#!/usr/bin/env python3
"""配乐模板（喷枪颗粒风三支片的剪曲子办法，做成通用的）：把一首曲子按真实的拍剪成片长，合进无声母版。

用法（Python 要有 numpy；要有 ffmpeg、ffprobe）：
  python3 配乐.py beats    节拍追踪整首曲子，打印每一拍（#编号、秒、起音强弱），存一份 拍.json。先跑这个，照着拍挑剪点
  python3 配乐.py plan     只算排法和检查（剪点吸到最近的起音、每块在片里的位置、要对画面的那几下差多少），不写文件
  python3 配乐.py build    写配乐 wav（响度两遍法到约 -14 LUFS）+ 画面 -c:v copy 合进母版 + 接口检查 + 接口波形图

做法（三支片都这么剪的）：
- 曲子不是固定速度（同一首里 122.5 → 125.6 BPM 都有），不能按节拍格子算：先节拍追踪，剪点放在真实的拍上。
- 每个剪点在两边各找最近的鼓起音（±15 ms）对齐（1 ms 精修），20 ms 等功率交叉淡化，淡化在起音前 4 ms 结束。
  后一块的入点那一拍，落在前一块「下一拍本该出现」的位置（= 前一块出点），所以跨接口的拍距和当地拍距一样。
- 拼法只填下面一张 PIECES 表；要对画面的那几下写进 marks 和 VISUAL，plan 会报差多少毫秒。
- 响度两遍法：先量，要加的增益会让真峰值超 -1.2 dBTP 就先在 4 倍采样下轻轻限幅，再 loudnorm 两遍（linear，只做整体增益）。
- 已存在的文件不覆盖。
"""
import os, subprocess, sys, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda p: p if (not p or os.path.isabs(p)) else os.path.join(HERE, p)

# ======================= 要填的 =======================
SONG = P('')                         # 曲子（wav 最好）。必填，只读
MASTER = P('')                       # 无声母版（或预览）mp4。build 合成要用
OUT_WAV = P('配乐_40秒.wav')          # 剪好的配乐
OUT_MP4 = P('成片_带配乐.mp4')         # 带配乐的成片（画面 -c:v copy）
OUT_PNG = P('配乐接口.png')           # 接口波形图
BEATS_JSON = P('拍.json')             # beats 存的拍
FILM = 40.0                          # 片长（秒）
BPM = 124.0                          # 曲子大概多快（节拍追踪的起点；差 10% 以内都行）
TARGET_I, TARGET_TP = -14.0, -1.2    # 响度、真峰值

# 拼法表：每一行是曲子里连着的一块（曲子秒数，写节拍追踪出来的拍，#编号写在注释里方便对）。
#   src_in / src_out：入点、出点（出点 = 下一块入点那一拍「本该出现」的地方，一般是这一块里某一拍）
#   marks：块里要对画面的那几下（名字, 曲子秒），只用来报它们落在片里哪一秒
#   snap_in=False / snap_out=False：这个剪点不吸到起音（比如安静段的起音太弱，用前几拍连线推出来的拍更准）
# 例（《圆》的拼法，曲子是 120 多 BPM 的管弦配鼓）：
#   dict(src_in=0.0,     src_out=11.9538, marks=[('鼓进来', 8.0098)]),
#   dict(src_in=29.6328, src_out=37.4698, marks=[('副歌重拍', 31.5688)]),
#   dict(src_in=94.7348, src_out=100.7438, snap_out=False),   # 安静段：出点的起音很弱，用推出来的拍
PIECES = [
]
VISUAL = {}                          # 画面上那几下在片里的秒：{'鼓进来': 8.93, ...}
TOL = 0.12                           # marks 对 VISUAL 允许差多少秒
HEAD = 'auto'                        # 片头：'auto' = 片长减各块长度之和当静音；0.0 = 第一块从片的 0 秒起（再用 FADE_IN 淡入）
SNAP = True                          # 剪点吸到 ±15 ms 内最近的起音
XF, PRE = 0.020, 0.004               # 等功率交叉淡化长度；淡化在起音前多少秒结束
FADE_IN, FADE_OUT = 0.005, 0.030     # 第一块淡入（前奏是连着的垫音时用 0.4 秒）、最后淡出
SR = 48000
# ======================================================

def need(path, what):
    if not path or not os.path.exists(path): sys.exit('先在文件开头填 %s（现在是 %r，文件不在）' % (what, path))

def decode(path, ss=None, t=None):
    cmd = ['ffmpeg', '-v', 'error']
    if ss is not None: cmd += ['-ss', str(ss)]
    if t is not None: cmd += ['-t', str(t)]
    cmd += ['-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)

def onset_strength(m, N=256, H=24):
    win = np.hanning(N); nn = (len(m) - N) // H
    idx = np.arange(nn)[:, None] * H + np.arange(N)[None, :]
    S = np.log1p(100 * np.abs(np.fft.rfft(m[idx] * win, axis=1)))
    return np.r_[0, np.maximum(S[1:] - S[:-1], 0).sum(1)], (np.arange(nn) * H + N / 2) / SR

def onset_near(m, tc, r=0.04):
    """tc 附近 ±r 秒里最强的起音（频谱通量的峰）。"""
    a = max(tc - r - 0.006, 0.0)
    seg = m[int(a * SR):int((tc + r + 0.006) * SR)]
    f, tf = onset_strength(seg); tf = tf + a
    s = np.abs(tf - tc) <= r
    return float(tf[np.argmax(np.where(s, f, -1))]) if s.any() else tc

def track_beats(m, bpm=BPM, alpha=100.0):
    """整首曲子的拍：动态规划节拍追踪（5 ms 一格），再用 1 ms 精修到起音。回 [曲子秒]。"""
    Pb = 60.0 / bpm; N, H = 1024, 240; win = np.hanning(N)
    nfr = (len(m) - N) // H; Fl = np.zeros(nfr); prev = None
    for a in range(0, nfr, 4000):
        idx = (np.arange(a, min(a + 4000, nfr))[:, None] * H + np.arange(N)[None, :])
        S = np.log1p(100 * np.abs(np.fft.rfft(m[idx] * win, axis=1)))
        SS = S if prev is None else np.vstack([prev, S])
        dd = np.maximum(SS[1:] - SS[:-1], 0).sum(1)
        Fl[a + (1 if prev is None else 0):a + len(S)] = dd; prev = S[-1:]
    t = (np.arange(nfr) * H + N // 2) / SR
    k = int(2 / (H / SR)); c = np.cumsum(np.r_[0, Fl]); c2 = np.cumsum(np.r_[0, Fl * Fl])
    i0 = np.clip(np.arange(nfr) - k // 2, 0, nfr); i1 = np.clip(np.arange(nfr) + k // 2, 0, nfr)
    mu = (c[i1] - c[i0]) / (i1 - i0); sd = np.sqrt(np.maximum((c2[i1] - c2[i0]) / (i1 - i0) - mu * mu, 1e-9))
    on = np.maximum((Fl - mu) / sd, 0)
    Pn = Pb / (H / SR); lo, hi = int(round(0.75 * Pn)), int(round(1.33 * Pn))
    score = on.copy(); back = -np.ones(nfr, int)
    for i in range(hi, nfr):
        taus = np.arange(i - hi, i - lo + 1)
        s = score[taus] - alpha * np.log((i - taus) / Pn) ** 2
        j = np.argmax(s); score[i] = on[i] + s[j]; back[i] = taus[j]
    i = nfr - hi + np.argmax(score[-hi:]); beats = []
    while i >= 0: beats.append(t[i]); i = back[i]
    beats = np.array([onset_near(m, b, 0.015) for b in beats[::-1]])
    strength = np.interp(beats, t, on)
    return beats, strength

def beats_cmd():
    need(SONG, 'SONG（曲子路径）')
    m = decode(SONG).mean(1)
    b, st = track_beats(m)
    iv = np.diff(b)
    print('共 %d 拍；拍距中位 %.3f 秒（%.1f BPM），最快 %.1f、最慢 %.1f BPM' % (len(b), np.median(iv), 60 / np.median(iv), 60 / np.percentile(iv, 5), 60 / np.percentile(iv, 95)))
    for i, (x, s) in enumerate(zip(b, st)):
        print('#%-4d %9.4f  %s' % (i, x, '█' * int(min(s, 12))))
    if os.path.exists(BEATS_JSON): print('已存在，不覆盖：', BEATS_JSON)
    else: json.dump(dict(song=os.path.basename(SONG), beats=[round(float(x), 4) for x in b]), open(BEATS_JSON, 'w')); print('存了', BEATS_JSON)

def pieces(m=None):
    """剪点吸到最近的起音（SNAP）以后的拼法表。"""
    out = []
    for i, p in enumerate(PIECES):
        q = dict(p)
        if SNAP and m is not None:
            for k in ('src_in', 'src_out'):
                if k == 'src_out' and i == len(PIECES) - 1: continue          # 最后一块的出点是「收住」的地方，不是起音
                if q.get('snap_' + k[4:], True) and q[k] > 0.05: q[k] = round(onset_near(m, q[k], 0.015), 4)
        out.append(q)
    return out

def layout(ps):
    lens = [p['src_out'] - p['src_in'] for p in ps]
    head = FILM - sum(lens) if HEAD == 'auto' else float(HEAD)
    starts, t = [], head
    for L in lens: starts.append(t); t += L
    return head, starts, lens

def plan(verbose=True):
    need(SONG, 'SONG（曲子路径）')
    if not PIECES: sys.exit('PIECES 还是空的：先跑 beats，照着拍挑剪点，填进 PIECES')
    m = decode(SONG).mean(1)
    ps = pieces(m); head, starts, lens = layout(ps); ok = head >= -1e-6
    if verbose:
        print('片头 %.3f 秒%s；各块加起来 %.3f 秒，片长 %.1f' % (head, '（静音）' if HEAD == 'auto' else '', sum(lens), FILM))
        for i, (p0, p, f0, L) in enumerate(zip(PIECES, ps, starts, lens)):
            sh = '  吸到起音：入 %+.1f ms，出 %+.1f ms' % (1000 * (p['src_in'] - p0['src_in']), 1000 * (p['src_out'] - p0['src_out'])) if SNAP else ''
            print('  块%d: 曲子 %.4f–%.4f  片 %.4f–%.4f  长 %.4f%s' % (i + 1, p['src_in'], p['src_out'], f0, f0 + L, L, sh))
            for name, s in p.get('marks', []):
                ff = f0 + (s - p['src_in']); v = VISUAL.get(name)
                bad = v is not None and abs(ff - v) > TOL; ok &= not bad
                print('      %s：曲子 %.3f → 片 %.3f%s' % (name, s, ff, '' if v is None else '  画面 %.3f  差 %+.0f ms%s' % (v, 1000 * (ff - v), '  <-- 超出' if bad else '')))
    if head < -1e-6: print('各块加起来比片长还长 %.3f 秒' % -head)
    if starts[-1] + lens[-1] > FILM + 1e-6: ok = False; print('最后一块超出片长')
    print('排法可以' if ok else '排法有问题：不出文件')
    return ok, ps, head, starts, lens

def build_mix(ps, starts, lens):
    x = decode(SONG); n = int(round(FILM * SR)); out = np.zeros((n, 2)); nx = int(round(XF * SR))
    for i, (p, f0) in enumerate(zip(ps, starts)):
        off = p['src_in'] - f0                                   # 曲子秒 = 片秒 + off
        a = f0 - PRE - XF if i > 0 else f0
        b = f0 + lens[i] - PRE if i < len(ps) - 1 else FILM
        ia, ib = max(int(round(a * SR)), 0), min(int(round(b * SR)), n)
        ja = ia + int(round(off * SR)); jb = min(ib + int(round(off * SR)), len(x))
        if ja < 0: ia -= ja; ja = 0
        seg = x[ja:jb].copy(); g = np.ones(len(seg))
        if i == 0:
            k = int(FADE_IN * SR); g[:k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        else:
            g[:nx] *= np.sin(np.linspace(0, np.pi / 2, nx))
        if i < len(ps) - 1:
            g[-nx:] *= np.cos(np.linspace(0, np.pi / 2, nx))
        else:
            k = int(FADE_OUT * SR); g[-k:] *= np.linspace(1, 0, k)
        out[ia:ia + len(seg)] += seg * g[:, None]
    return out

def measure(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    s = r[r.rfind('Summary:'):]
    return float(s.split('I:')[1].split('LUFS')[0]), float(s.split('Peak:')[1].split('dBFS')[0])

def loudness(raw, dst):
    I0, TP0 = measure(raw); gain = TARGET_I - I0
    print('拼好未归一：%.1f LUFS，真峰值 %.1f dBTP；要加 %+.2f dB' % (I0, TP0, gain))
    if TP0 + gain <= TARGET_TP:
        subprocess.run(['ffmpeg', '-v', 'error', '-i', raw, '-af', 'volume=%.3fdB' % gain, '-c:a', 'pcm_s24le', '-ar', str(SR), dst], check=True)
        return
    # 真峰值会超：先在 4 倍采样下压掉最尖的几下，再 loudnorm 两遍法（linear，只做整体增益，不抽吸）
    pre = raw.replace('.wav', '_限幅.wav'); lim = 10 ** ((TARGET_TP - 0.3 - gain) / 20)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', 'aresample=192000,alimiter=limit=%.4f:attack=1:release=60:level=disabled,aresample=%d' % (min(lim, 1.0), SR),
                    '-c:a', 'pcm_f32le', pre], check=True)
    f1 = 'loudnorm=I=%g:TP=%g:LRA=20:print_format=json' % (TARGET_I, TARGET_TP)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', pre, '-af', f1, '-f', 'null', '-'], capture_output=True, text=True)
    js = json.loads(r.stderr[r.stderr.rfind('{'):r.stderr.rfind('}') + 1])
    f2 = ('loudnorm=I=%g:TP=%g:LRA=20:linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:'
          'measured_thresh={input_thresh}:offset={target_offset}:print_format=json' % (TARGET_I, TARGET_TP)).format(**js)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', pre, '-af', f2 + ',aresample=%d' % SR, '-c:a', 'pcm_s24le', '-ar', str(SR), dst], capture_output=True, text=True)
    js2 = json.loads(r.stderr[r.stderr.rfind('{'):r.stderr.rfind('}') + 1])
    if js2.get('normalization_type') != 'linear': print('提醒：loudnorm 退成了 %s 模式（会抽吸），限幅再压一点' % js2.get('normalization_type'))

def interval_check(mix, ps, starts):
    """每个接口前后各 4 拍：拍取曲子的追踪拍换到片里，在成片配乐里 ±12 ms 内量实际起音，比跨接口的拍距和当地拍距。"""
    beats, _ = track_beats(decode(SONG).mean(1)); m = mix.mean(1)
    for j in range(1, len(ps)):
        A, B, T = ps[j - 1], ps[j], starts[j]
        offA = A['src_in'] - starts[j - 1]; offB = B['src_in'] - T
        bA = beats[beats < A['src_out'] - 0.1][-4:] - offA; bB = beats[beats > B['src_in'] - 0.1][:5] - offB
        found = [onset_near(m, e, 0.012) for e in np.r_[bA, bB]]
        if len(found) < 6: print('  接口%d 片 %.3f：拍不够，跳过' % (j, T)); continue
        iv = np.diff(found); k = len(bA) - 1
        local = np.median(np.r_[iv[:k], iv[k + 1:]])
        print('  接口%d 片 %.3f：拍距(ms) %s；跨接口 %.0f，当地 %.0f，差 %+.0f ms' % (j, T, ' '.join('%.0f' % (v * 1000) for v in iv), iv[k] * 1000, local * 1000, (iv[k] - local) * 1000))

def waveform_png(mix, starts, path):
    from PIL import Image, ImageDraw
    pts = [('head', max(starts[0], 0.1))] + [('cut%d' % j, starts[j]) for j in range(1, len(starts))] + [('tail', FILM - 0.1)]
    W, Hh = 900, 220; pk = np.abs(mix).max() + 1e-9
    img = Image.new('RGB', (W * 2, Hh * ((len(pts) + 1) // 2)), 'white'); d = ImageDraw.Draw(img)
    for i, (name, T) in enumerate(pts):
        x0, y0 = (i % 2) * W, (i // 2) * Hh; a = T - 0.1
        for ch, col in ((0, (40, 40, 160)), (1, (180, 60, 60))):
            seg = mix[max(int(a * SR), 0):int((T + 0.1) * SR), ch]
            for xx, cc in enumerate(np.array_split(seg, W - 20)):
                if len(cc) == 0: continue
                yc = y0 + 80 + ch * 85
                d.line([(x0 + 10 + xx, yc - cc.max() / pk * 40), (x0 + 10 + xx, yc - cc.min() / pk * 40)], fill=col)
        xm = x0 + 10 + (W - 20) / 2; d.line([(xm, y0 + 25), (xm, y0 + Hh - 10)], fill=(0, 170, 0))
        d.text((x0 + 12, y0 + 6), '%s  %.3fs  (+-100ms)' % (name, T), fill='black')
        d.rectangle([x0, y0, x0 + W - 1, y0 + Hh - 1], outline=(200, 200, 200))
    img.save(path)

def md5_video(path):
    return subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:v', '-c', 'copy', '-f', 'md5', '-'], capture_output=True, text=True, check=True).stdout.strip()

def build():
    need(MASTER, 'MASTER（无声母版路径）')
    ok, ps, head, starts, lens = plan()
    if not ok: sys.exit(1)
    for p in (OUT_WAV, OUT_MP4, OUT_PNG):
        if os.path.exists(p): sys.exit('已存在，不覆盖：%s' % p)
    mix = build_mix(ps, starts, lens)
    raw = os.path.join(os.environ.get('TMPDIR', '/tmp'), '配乐_未归一_%d.wav' % os.getpid())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f64le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_f32le', raw], input=mix.astype('<f8').tobytes(), check=True)
    loudness(raw, OUT_WAV)
    I, TP = measure(OUT_WAV); print('配乐实测 %.1f LUFS，真峰值 %.1f dBTP' % (I, TP))
    subprocess.run(['ffmpeg', '-v', 'error', '-i', MASTER, '-i', OUT_WAV, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k',
                    '-ar', str(SR), '-map_metadata', '-1', '-shortest', '-movflags', '+faststart', OUT_MP4], check=True)
    fin = decode(OUT_WAV)
    interval_check(fin, ps, starts)
    waveform_png(fin, starts, OUT_PNG); print('接口波形图', OUT_PNG)
    a, b = md5_video(MASTER), md5_video(OUT_MP4)
    print('画面没动过（md5 一样）' if a == b else '画面 md5 不一样！母版 %s 成片 %s' % (a, b))

if __name__ == '__main__':
    {'beats': beats_cmd, 'plan': plan, 'build': build}.get(sys.argv[1] if len(sys.argv) > 1 else '', lambda: print(__doc__))()
