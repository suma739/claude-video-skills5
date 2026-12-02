"""AI 진행자 영상(Canva 등) 위에 큰 헤드라인 + 자막을 입힌다.

python3 video/overlay.py <input.mp4> <overlay.json> <output.mp4>
overlay.json: {"label": "아침 루틴", "items": [{"start":0,"end":3,"big":"눈 뜨자마자\n[폰 보는 사람]","cap":"눈 뜨자마자 폰 봐요?"}, ...]}
헤드라인은 화면 위쪽(얼굴 위), 자막은 가슴 높이에 배치.
"""
import json, subprocess, sys, os
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shorts import rich_block, pill, paste_c, font, ease_back, YELLOW

W, H, FPS = 1080, 1920, 30

def main(src, spec_path, out):
    spec = json.load(open(spec_path, encoding="utf8"))
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", src]).decode())
    items = spec["items"]
    for it in items:
        it["big_im"] = rich_block(it["big"], size=120, maxh=380) if it.get("big") else None
        if it.get("cap"):
            f = font(58); c = it["cap"]; w = int(f.getlength(c)); a, d = f.getmetrics()
            ci = Image.new("RGBA", (w + 56, a + d + 30), (0, 0, 0, 0))
            dr = ImageDraw.Draw(ci)
            dr.rounded_rectangle([0, 0, ci.width - 1, ci.height - 1], radius=20, fill=(0, 0, 0, 190))
            dr.text((28, 12), c, font=f, fill="white")
            it["cap_im"] = ci
        else:
            it["cap_im"] = None
    label = pill(spec["label"], 40, (0, 0, 0, 150)) if spec.get("label") else None

    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", src, "-vf",
                            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?",
                            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", out],
                           stdin=subprocess.PIPE)
    fs = W * H * 3; i = 0
    while True:
        buf = dec.stdout.read(fs)
        if len(buf) < fs: break
        t = i / FPS; i += 1
        im = Image.fromarray(np.frombuffer(buf, np.uint8).reshape(H, W, 3)).convert("RGBA")
        # 상단 어둡게 (글씨 가독성)
        shade = Image.new("RGBA", (W, 620), (0, 0, 0, 0))
        sa = np.zeros((620, W, 4), np.uint8); sa[..., 3] = np.linspace(150, 0, 620)[:, None].astype(np.uint8)
        im.alpha_composite(Image.fromarray(sa))
        cur = [it for it in items if it["start"] <= t < it["end"]]
        if cur:
            it = cur[-1]; lt = t - it["start"]
            if it["big_im"] is not None:
                s = 1.0 if it["start"] == 0 else ease_back(lt * 5)
                paste_c(im, it["big_im"], W / 2, 300 + it["big_im"].height / 2 * 0, s)
            if it["cap_im"] is not None:
                paste_c(im, it["cap_im"], W / 2, 1380)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 10], fill=(40, 40, 50)); d.rectangle([0, 0, int(W * t / dur), 10], fill=YELLOW)
        if label: paste_c(im, label, W / 2, 140)
        enc.stdin.write(im.convert("RGB").tobytes())
    enc.stdin.close(); enc.wait(); dec.wait()
    print("wrote", out)

if __name__ == "__main__":
    main(*sys.argv[1:4])
