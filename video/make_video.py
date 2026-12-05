"""클로드 영상 스킬 5종 — 9:16 숏폼 (TikTok/Reels/Shorts) 생성기.
python3 video/make_video.py  ->  video/claude-video-skills5.mp4
"""
import math, os, random, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, DUR = 1080, 1920, 30, 20.0
N = int(FPS * DUR)
BPM = 128
BEAT = 60 / BPM
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude-video-skills5.mp4")
TMP = os.path.join(os.path.dirname(OUT), "_audio.wav")
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
KR = 1  # TTC index: Noto Sans CJK KR
_fc = {}
def F(sz):
    if sz not in _fc: _fc[sz] = ImageFont.truetype(BOLD, sz, index=KR)
    return _fc[sz]

ORANGE = (217, 119, 87)
SKILLS = [
    ("01", "HyperFrames",   "HTML 넣으면 모션그래픽 영상 완성", "★ 62.1k", (255, 92, 60)),
    ("02", "onetake",       "컷 없이 이어지는 원테이크 영상",   "★ 2.2k",  (60, 170, 255)),
    ("03", "Collage B-roll","종이 콜라주가 살아 움직인다",       "★ 1.4k",  (255, 196, 40)),
    ("04", "Claude Animation", "마스코트 Clawd 손그림 카툰",     "★ 1.1k",  (120, 230, 120)),
    ("05", "Lemo-Opuscar",  "43가지 필름 스타일 단편 영상",      "★ 2.1k",  (200, 110, 255)),
]
# timeline (seconds)
T_HOOK1, T_HOOK2, T_LIST = 0.0, 1.4, 2.8
T_SK0 = 4.2
SK_LEN = 2.6
T_CTA = T_SK0 + SK_LEN * 5  # 17.2
CUTS = [T_HOOK2, T_LIST, *[T_SK0 + i * SK_LEN for i in range(5)], T_CTA]

def ease_out(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def ease_back(x):
    x = min(max(x, 0), 1); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

def text_img(txt, size, fill, stroke=0, stroke_fill=(0, 0, 0)):
    f = F(size)
    l, t, r, b = f.getbbox(txt, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 20, b - t + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - l, 10 - t), txt, font=f, fill=fill,
                            stroke_width=stroke, stroke_fill=stroke_fill)
    return im

def paste_c(base, im, cx, cy, scale=1.0, rot=0.0, alpha=1.0):
    if alpha <= 0 or scale <= 0.01: return
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        im = im.copy(); a = im.getchannel("A").point(lambda v: int(v * alpha)); im.putalpha(a)
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def fit(txt, size, maxw, **kw):
    im = text_img(txt, size, **kw)
    while im.width > maxw and size > 20:
        size -= 4; im = text_img(txt, size, **kw)
    return im

def bg(t, col):
    # dark radial-ish gradient + diagonal speed stripes
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(0, 1, W)[None, :]
    d = np.sqrt((x - 0.5) ** 2 + (y - 0.45) ** 2 * 0.6)
    k = np.clip(1.0 - d * 1.6, 0, 1)[..., None]
    c = np.array(col, float) * 0.55
    img = (np.array([12, 10, 18], float) * (1 - k) + c * k)
    stripe = ((x * W + y * H * 0.5 + t * 900) % 160 < 18).astype(float)[..., None]
    img = img + stripe * 18
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

def beat_pulse(t):
    ph = (t % BEAT) / BEAT
    return math.exp(-ph * 7)

def rgb_split(im, amt):
    if amt < 1: return im
    a = np.array(im); o = a.copy()
    s = int(amt)
    o[:, s:, 0] = a[:, :-s, 0]; o[:, :-s, 2] = a[:, s:, 2]
    return Image.fromarray(o)

# pre-render static texts
TX = {}
def T(key, *a, **k):
    if key not in TX: TX[key] = fit(*a, **k)
    return TX[key]

def frame(i):
    t = i / FPS
    since_cut = min([t - c for c in CUTS if t >= c] or [t])
    shake = 0
    if since_cut < 0.25: shake = (1 - since_cut / 0.25) * 28
    pulse = beat_pulse(t)

    if t < T_HOOK2:
        col = (255, 40, 40); im = bg(t, col); lt = t - T_HOOK1
        paste_c(im, T("h1", "아직도", 130, 1000, fill="white", stroke=8), W/2, 700, ease_back(lt*4))
        paste_c(im, T("h2", "영상을 직접", 150, 1000, fill="white", stroke=8), W/2, 900, ease_back((lt-0.2)*4))
        paste_c(im, T("h3", "편집해?", 210, 1000, fill=(255, 70, 70), stroke=10), W/2, 1140,
                ease_back((lt-0.45)*4) * (1 + 0.06*pulse), rot=-4)
    elif t < T_LIST:
        col = ORANGE; im = bg(t, col); lt = t - T_HOOK2
        paste_c(im, T("c1", "이제 그거", 110, 1000, fill="white", stroke=6), W/2, 650, ease_out(lt*5))
        paste_c(im, T("c2", "클로드가", 200, 1000, fill=ORANGE, stroke=10, stroke_fill="white"), W/2, 880,
                ease_back((lt-0.15)*4) * (1 + 0.05*pulse))
        paste_c(im, T("c3", "만들어 줍니다", 140, 1000, fill="white", stroke=8), W/2, 1110, ease_back((lt-0.4)*4))
    elif t < T_SK0:
        col = (255, 210, 0); im = bg(t, col); lt = t - T_LIST
        paste_c(im, T("l1", "영상 퀄리티 미친", 100, 1000, fill="white", stroke=6), W/2, 600, ease_out(lt*5))
        s = ease_back((lt-0.1)*3.5)
        paste_c(im, T("l2", "5", 560, 1000, fill=(255, 220, 0), stroke=14), W/2, 960, s*(1+0.08*pulse), rot=6*(1-s))
        paste_c(im, T("l3", "클로드 영상 스킬", 110, 1000, fill="white", stroke=6), W/2, 1340, ease_out((lt-0.35)*5))
    elif t < T_CTA:
        k = int((t - T_SK0) // SK_LEN); lt = (t - T_SK0) - k * SK_LEN
        num, name, tag, star, col = SKILLS[k]
        im = bg(t, col)
        # giant faded number behind
        paste_c(im, T("bn"+num, num, 900, 2000, fill=col + (38,)), W/2 + 120*(1-ease_out(lt*2)), 820, 1.0)
        s = ease_back(lt*4)
        paste_c(im, T("n"+num, num, 260, 1000, fill=col, stroke=12, stroke_fill="white"), W/2, 560,
                s*(1+0.07*pulse), rot=-8*(1-s))
        xs = (1 - ease_out((lt-0.2)*4)) * W
        paste_c(im, T("nm"+num, name, 150, 980, fill="white", stroke=8), W/2 + xs, 860)
        paste_c(im, T("tg"+num, tag, 72, 960, fill="white", stroke=5), W/2, 1060, 1.0, alpha=ease_out((lt-0.55)*4))
        bs = ease_back((lt-0.9)*4)
        if bs > 0:
            pill = T("st"+num, " " + star + " GitHub ", 68, 900, fill=(20, 20, 20))
            box = Image.new("RGBA", (pill.width + 40, pill.height + 20), (0, 0, 0, 0))
            ImageDraw.Draw(box).rounded_rectangle([0, 0, box.width-1, box.height-1], radius=box.height//2, fill=col)
            box.alpha_composite(pill, (20, 10))
            paste_c(im, box, W/2, 1240, bs, rot=3)
        # counter dots
        d = ImageDraw.Draw(im)
        for j in range(5):
            cx = W/2 + (j - 2) * 70
            d.ellipse([cx-18, 1420-18, cx+18, 1420+18], fill=col if j <= k else (70, 70, 80))
    else:
        col = ORANGE; im = bg(t, col); lt = t - T_CTA
        paste_c(im, T("e1", "설치 방법 + 레포 주소", 92, 1000, fill="white", stroke=6), W/2, 560, ease_out(lt*5))
        paste_c(im, T("e2", "한 페이지에", 150, 1000, fill="white", stroke=8), W/2, 760, ease_back((lt-0.2)*4))
        paste_c(im, T("e3", "정리했어요", 150, 1000, fill=ORANGE, stroke=8, stroke_fill="white"), W/2, 940,
                ease_back((lt-0.4)*4)*(1+0.05*pulse))
        a = ease_out((lt-0.9)*3)
        paste_c(im, T("e4", "지금 저장하고", 96, 1000, fill="white", stroke=6), W/2, 1180, 1.0, alpha=a)
        paste_c(im, T("e5", "댓글에 \"스킬\" 남기기", 96, 1000, fill=(255, 220, 0), stroke=6), W/2, 1310,
                1.0 + 0.05*pulse if a > 0.9 else 1.0, alpha=a)

    # top progress bar + brand tag
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, int(W * t / DUR), 14], fill=ORANGE)
    paste_c(im, T("tagline", "CLAUDE CODE · VIDEO SKILLS", 40, 900, fill=(255, 255, 255, 170)), W/2, 230)

    im = im.convert("RGB")
    if shake:
        dx, dy = random.uniform(-shake, shake), random.uniform(-shake, shake)
        im = im.transform(im.size, Image.AFFINE, (1, 0, dx, 0, 1, dy), fillcolor=(0, 0, 0))
    im = rgb_split(im, shake * 0.6 + pulse * 4)
    # white flash on cuts
    if since_cut < 0.1 and t > 0.05:
        a = 1 - since_cut / 0.1
        im = Image.blend(im, Image.new("RGB", im.size, "white"), 0.75 * a)
    return im

# ---------------- audio ----------------
SR = 44100
def audio():
    n = int(SR * DUR); out = np.zeros(n)
    tt = np.arange(n) / SR
    def add(sig, at):
        s = int(at * SR); e = min(n, s + len(sig))
        if e > s: out[s:e] += sig[:e - s]
    # kick
    kl = int(0.35 * SR); kt = np.arange(kl) / SR
    kick = np.sin(2*np.pi*(45*kt + 120*(1-np.exp(-kt*30))/30)) * np.exp(-kt*9) * 0.9
    hl = int(0.05 * SR); hat = np.random.randn(hl) * np.exp(-np.arange(hl)/SR*80) * 0.15
    hat = np.diff(hat, prepend=0)
    sl = int(0.2 * SR); st = np.arange(sl)/SR
    snare = (np.random.randn(sl)*0.35 + np.sin(2*np.pi*190*st)*0.3) * np.exp(-st*18)
    nb = int(DUR / BEAT) + 1
    roots = [55.0, 55.0, 43.65, 49.0]  # A, A, F, G
    for b in range(nb):
        at = b * BEAT
        intro = at < T_HOOK2
        if not intro or b % 2 == 0: add(kick, at)
        add(hat, at + BEAT/2)
        if b % 2 == 1 and not intro: add(snare, at)
        # bass: offbeat saw
        if at >= T_HOOK2:
            f = roots[(b // 4) % 4]; bl = int(BEAT/2*SR); bt = np.arange(bl)/SR
            saw = (2*((bt*f) % 1) - 1) * np.exp(-bt*6) * 0.28
            add(saw, at + BEAT/2)
        # arp lead
        if at >= T_SK0:
            f = roots[(b // 4) % 4] * 8; al = int(BEAT/4*SR); a_t = np.arange(al)/SR
            for q, m in enumerate([1, 1.5, 2, 1.5]):
                add(np.sign(np.sin(2*np.pi*f*m*a_t)) * np.exp(-a_t*25) * 0.05, at + q*BEAT/4)
    # risers & impacts on cuts
    for c in CUTS:
        rl = int(0.5 * SR); rt = np.arange(rl)/SR
        riser = np.random.randn(rl) * (rt/0.5)**2 * 0.12
        add(riser, max(0, c - 0.5))
        il = int(0.8 * SR); it = np.arange(il)/SR
        boom = np.sin(2*np.pi*(38*it + 80*(1-np.exp(-it*12))/12)) * np.exp(-it*4) * 0.8
        add(boom + np.random.randn(il)*np.exp(-it*20)*0.25, c)
    # fade out last 0.6s
    fo = int(0.6*SR); out[-fo:] *= np.linspace(1, 0, fo)
    out = np.tanh(out * 1.3) * 0.85
    pcm = (out * 32767).astype(np.int16)
    with wave.open(TMP, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

if __name__ == "__main__":
    random.seed(7); np.random.seed(7)
    audio()
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", TMP, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", OUT], stdin=subprocess.PIPE)
    for i in range(N):
        p.stdin.write(frame(i).tobytes())
    p.stdin.close(); p.wait(); os.remove(TMP)
    print("wrote", OUT)
