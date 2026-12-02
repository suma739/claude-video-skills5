"""숏폼 생성기 v2 — 첫 1초 훅 + 한국어 내레이션 + 큰 키네틱 자막.

사용법:  python3 video/shorts.py video/scripts/<id>.json
출력:    video/out/<id>.mp4

스크립트 JSON 예시는 video/scripts/ 폴더 참고.
  scenes[].type : hook | bad | good | item | twist | cta
  scenes[].big  : 화면 큰 글씨. 줄바꿈은 \n, [대괄호] 안 단어는 강조색.
  scenes[].say  : 내레이션(TTS). 자막으로도 나옴.
  scenes[].emoji: 큰 이모지 1개 (선택)
"""
import json, math, os, random, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from host import host_frame

W, H, FPS = 1080, 1920, 30
SR = 44100
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
HERE = os.path.dirname(os.path.abspath(__file__))
YELLOW = (255, 221, 0)
STYLE = {  # type -> (tint color, badge text, badge color)
    "hook":  (None, None, None),
    "bad":   ((235, 50, 50), "이러면 손해", (235, 50, 50)),
    "good":  ((40, 200, 110), "이렇게 하세요", (40, 200, 110)),
    "item":  (None, None, None),
    "twist": ((150, 80, 255), "근데 진짜는", (150, 80, 255)),
    "cta":   (None, None, None),
}

_fc = {}
def font(sz):
    if sz not in _fc: _fc[sz] = ImageFont.truetype(BOLD, sz, index=1)  # KR
    return _fc[sz]

def ease_out(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def ease_back(x):
    x = min(max(x, 0), 1); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

# ---------------- text rendering ----------------
def rich_line(line, size, stroke):
    """'사진 [지우지 마세요]' -> RGBA, 대괄호 구간은 노란색."""
    parts, cur, hi = [], "", False
    for ch in line:
        if ch in "[]":
            if cur: parts.append((cur, hi))
            cur, hi = "", ch == "["
        else: cur += ch
    if cur: parts.append((cur, hi))
    f = font(size)
    widths = [f.getlength(p) for p, _ in parts]
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (int(sum(widths)) + 2 * stroke + 20, asc + desc + 2 * stroke + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); x = stroke + 10
    for (p, h), w in zip(parts, widths):
        d.text((x, stroke + 5), p, font=f, fill=YELLOW if h else "white", stroke_width=stroke, stroke_fill="black")
        x += w
    return im

def rich_block(text, maxw=980, size=150, minsize=60, maxh=540):
    lines = text.split("\n")
    while True:
        st = max(6, size // 14)
        ims = [rich_line(l, size, st) for l in lines]
        hgt = sum(i.height for i in ims) + int(size * 0.08) * (len(ims) - 1)
        if (max(i.width for i in ims) <= maxw and hgt <= maxh) or size <= minsize: break
        size -= 6
    gap = int(size * 0.08)
    out = Image.new("RGBA", (max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)), (0, 0, 0, 0))
    y = 0
    for i in ims:
        out.alpha_composite(i, ((out.width - i.width) // 2, y)); y += i.height + gap
    return out

_ec = {}
def emoji_img(e, px=300):
    key = (e, px)
    if key not in _ec:
        f = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((80, 80), e, font=f, embedded_color=True, anchor="mm")
        bb = im.getbbox() or (0, 0, 160, 160)
        im = im.crop(bb)
        s = px / max(im.size)
        _ec[key] = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    return _ec[key]

def pill(text, size, bg, fg="white"):
    f = font(size); w = int(f.getlength(text)); asc, desc = f.getmetrics()
    im = Image.new("RGBA", (w + size, asc + desc + size // 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=im.height // 2, fill=bg)
    d.text((size // 2, size // 4), text, font=f, fill=fg)
    return im

def paste_c(base, im, cx, cy, scale=1.0, rot=0.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.02: return
    if abs(scale - 1) > 1e-3:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

# ---------------- background ----------------
_yy = np.linspace(0, 1, H)[:, None]; _xx = np.linspace(0, 1, W)[None, :]
_dist = np.sqrt((_xx - 0.5) ** 2 + (_yy - 0.42) ** 2 * 0.55)
def background(t, col, pulse):
    k = np.clip(1.05 - _dist * (1.7 - 0.25 * pulse), 0, 1)[..., None]
    img = np.array([10, 8, 16], float) * (1 - k) + np.array(col, float) * 0.6 * k
    stripe = (((_xx * W + _yy * H * 0.55 + t * 700) % 170) < 16).astype(float)[..., None]
    img = img + stripe * 16
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

def rgb_split(im, amt):
    s = int(amt)
    if s < 1: return im
    a = np.asarray(im); o = a.copy()
    o[:, s:, 0] = a[:, :-s, 0]; o[:, :-s, 2] = a[:, s:, 2]
    return Image.fromarray(o)

# ---------------- audio ----------------
def tts(text, path, speed):
    from gtts import gTTS
    raw = path + ".mp3"
    gTTS(text, lang="ko").save(raw)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af",
                    f"silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,atempo={speed}",
                    "-ar", str(SR), "-ac", "1", path], check=True)
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768

def music(n, bpm, cuts):
    out = np.zeros(n); beat = 60 / bpm
    def add(sig, at):
        s = int(at * SR); e = min(n, s + len(sig))
        if e > s and s >= 0: out[s:e] += sig[:e - s]
    kt = np.arange(int(0.3 * SR)) / SR
    kick = np.sin(2 * np.pi * (45 * kt + 110 * (1 - np.exp(-kt * 30)) / 30)) * np.exp(-kt * 10)
    hl = int(0.04 * SR); hat = np.diff(np.random.randn(hl) * np.exp(-np.arange(hl) / SR * 90), prepend=0) * 0.25
    roots = [55.0, 43.65, 49.0, 41.2]
    for b in range(int(n / SR / beat) + 1):
        at = b * beat
        add(kick * 0.8, at); add(hat, at + beat / 2)
        f = roots[(b // 4) % 4]; bt = np.arange(int(beat / 2 * SR)) / SR
        add((2 * ((bt * f) % 1) - 1) * np.exp(-bt * 7) * 0.22, at + beat / 2)
    for c in cuts:
        rt = np.arange(int(0.35 * SR)) / SR
        add(np.random.randn(len(rt)) * (rt / 0.35) ** 2 * 0.15, max(0, c - 0.35))
        it = np.arange(int(0.6 * SR)) / SR
        add(np.sin(2 * np.pi * (40 * it + 70 * (1 - np.exp(-it * 12)) / 12)) * np.exp(-it * 5) * 0.7, c)
    return out

# ---------------- main ----------------
def build(spec_path):
    spec = json.load(open(spec_path, encoding="utf8"))
    vid = spec["id"]; accent = tuple(spec.get("accent", [255, 90, 60]))
    speed = spec.get("tts_speed", 1.3)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    out_path = os.path.join(HERE, "out", f"{vid}.mp4")
    tmp = tempfile.mkdtemp()
    random.seed(vid); np.random.seed(abs(hash(vid)) % 2**31)

    # 1) narration -> scene timing
    voices, t0, scenes = [], 0.0, []
    for i, sc in enumerate(spec["scenes"]):
        v = tts(sc["say"], os.path.join(tmp, f"v{i}.wav"), speed)
        pad = 0.15 if i < len(spec["scenes"]) - 1 else 0.6
        dur = len(v) / SR + pad
        scenes.append(dict(sc, start=t0, dur=dur)); voices.append((t0 + 0.05, v)); t0 += dur
    total = t0
    n = int(total * SR)
    cuts = [s["start"] for s in scenes[1:]]

    # 2) audio mix: voice + ducked music
    vtrack = np.zeros(n)
    for at, v in voices:
        s = int(at * SR); e = min(n, s + len(v)); vtrack[s:e] += v[:e - s]
    m = music(n, spec.get("bpm", 132), cuts)
    mix = vtrack * 1.0 + m * 0.16
    mix = np.tanh(mix * 1.2) * 0.9
    fo = int(0.3 * SR); mix[-fo:] *= np.linspace(1, 0, fo)
    apath = os.path.join(tmp, "mix.wav")
    with wave.open(apath, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    # 3) pre-render scene assets
    for i, sc in enumerate(scenes):
        sc["big_im"] = rich_block(sc["big"], size=sc.get("size", 150))
        sc["emo_im"] = emoji_img(sc["emoji"], 300) if sc.get("emoji") else None
        tint, badge, bcol = STYLE.get(sc["type"], STYLE["item"])
        sc["tint"] = tint or accent
        sc["badge_im"] = pill(sc.get("badge", badge), 54, bcol) if (sc.get("badge") or badge) else None
        if sc["type"] == "item" and sc.get("num"):
            sc["badge_im"] = pill(sc["num"], 64, accent)
        # caption chunks (2~3 어절)
        words = sc["say"].split()
        chunks, cur = [], []
        for wd in words:
            cur.append(wd)
            if len(" ".join(cur)) >= 9: chunks.append(" ".join(cur)); cur = []
        if cur: chunks.append(" ".join(cur))
        total_chars = sum(len(c) for c in chunks)
        acc, timed = 0.0, []
        speech = sc["dur"] - (0.6 if i == len(scenes) - 1 else 0.15)
        for c in chunks:
            timed.append((sc["start"] + 0.05 + acc / total_chars * speech, c)); acc += len(c)
        sc["caps"] = timed
    global X_STAMP; X_STAMP = emoji_img("❌", 150)
    # lip-sync envelope (0..10 per video frame)
    spf = SR // FPS
    env = np.array([np.sqrt(np.mean(vtrack[i * spf:(i + 1) * spf] ** 2)) if i * spf < n else 0
                    for i in range(int(total * FPS) + 2)])
    ref = np.percentile(env[env > 1e-4], 90) if np.any(env > 1e-4) else 1
    mouth = np.clip(env / ref, 0, 1)
    mouth = np.where(mouth < 0.08, 0, mouth)
    POSE = {"good": "thumb", "item": "thumb", "cta": "wave"}
    use_host = spec.get("host", True)
    label_im = pill(spec.get("label", ""), 40, (0, 0, 0, 140)) if spec.get("label") else None
    cap_cache = {}

    def frame(t):
        k = max(i for i, s in enumerate(scenes) if s["start"] <= t + 1e-6)
        sc = scenes[k]; lt = t - sc["start"]
        beat = 60 / spec.get("bpm", 132); pulse = math.exp(-((t % beat) / beat) * 7)
        im = background(t, sc["tint"], pulse)
        hook = sc["type"] == "hook"
        # emoji
        if sc["emo_im"] is not None:
            s = ease_back(lt * 5) if not hook else 1.0
            bob = math.sin(t * 6) * 12
            ex = 800 if use_host else W / 2
            paste_c(im, sc["emo_im"], ex, 470 + bob, s * (0.8 if use_host else 1) * (1 + 0.06 * pulse), rot=math.sin(t * 4) * 6)
        if use_host:
            fi = int(t * FPS); mq = int(round(mouth[min(fi, len(mouth) - 1)] * 10))
            blink = ((t + 1.6) % 3.3) < 0.12
            pose = POSE.get(sc["type"], "idle") if lt > 0.15 else "idle"
            hop = -40 * math.exp(-lt * 10) if k > 0 else 0
            hi = host_frame(mq, blink, pose, tuple(sc["tint"]))
            paste_c(im, hi, 330, 505 + math.sin(t * 3.5) * 8 + hop, 0.85, rot=math.sin(t * 2.2) * 2.5)
        # badge
        if sc["badge_im"] is not None:
            paste_c(im, sc["badge_im"], 800 if use_host else W / 2, 690 if use_host else 715, ease_back((lt - 0.05) * 6), rot=-3)
        # headline (hook: visible from frame 0, punches in)
        s = (1.1 - 0.1 * ease_out(lt * 6)) if hook else ease_back((lt - 0.08) * 5)
        paste_c(im, sc["big_im"], W / 2, 790 + sc["big_im"].height / 2, s * (1 + 0.035 * pulse))
        if sc["type"] == "bad" and lt > 0.3:  # X stamp over emoji
            paste_c(im, X_STAMP, (880 if use_host else W / 2 + 110), 410, 2.2 - 1.2 * ease_out((lt - 0.3) * 6), rot=-12,
                    alpha=ease_out((lt - 0.3) * 6))
        # caption
        cur = [c for ts, c in sc["caps"] if ts <= t]
        if cur:
            c = cur[-1]
            if c not in cap_cache:
                f = font(62); w = int(f.getlength(c)); a, dsc = f.getmetrics()
                ci = Image.new("RGBA", (w + 60, a + dsc + 34), (0, 0, 0, 0))
                ImageDraw.Draw(ci).rounded_rectangle([0, 0, ci.width - 1, ci.height - 1], radius=22, fill=(0, 0, 0, 200))
                ImageDraw.Draw(ci).text((30, 14), c, font=f, fill="white")
                cap_cache[c] = ci
            paste_c(im, cap_cache[c], W / 2, 1490)
        # top bar + label
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 12], fill=(40, 40, 50)); d.rectangle([0, 0, int(W * t / total), 12], fill=YELLOW)
        if label_im: paste_c(im, label_im, W / 2, 230)
        im = im.convert("RGB")
        since = min([t - c for c in cuts if t >= c] or [99])
        shake = (1 - since / 0.22) * 26 if since < 0.22 else 0
        if hook: shake = (1 - lt / 0.3) * 30 if 0.07 < lt < 0.3 else 0
        if shake:
            im = im.transform(im.size, Image.AFFINE, (1, 0, random.uniform(-shake, shake), 0, 1, random.uniform(-shake, shake)), fillcolor=(0, 0, 0))
        if not (hook and lt < 0.07): im = rgb_split(im, shake * 0.5 + pulse * 3)
        if since < 0.08:
            im = Image.blend(im, Image.new("RGB", im.size, "white"), 0.6 * (1 - since / 0.08))
        return im

    nf = int(total * FPS)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", apath,
                          "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", out_path],
                         stdin=subprocess.PIPE)
    for i in range(nf):
        p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    if p.returncode: sys.exit("ffmpeg failed")
    print(f"wrote {out_path} ({total:.1f}s)")
    return out_path

if __name__ == "__main__":
    build(sys.argv[1])
