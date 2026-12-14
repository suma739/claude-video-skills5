"""일러스트 진행자 캐릭터 '꿀팁 언니' — 상반신, 입 모양(립싱크)·눈 깜빡임·제스처.

host_frame(mouth, blink, pose, accent) -> RGBA (520x600)
  mouth: 0.0(닫힘) ~ 1.0(크게 벌림)
  blink: True면 눈 감음
  pose : "idle" | "thumb" | "wave"   (손 제스처)
"""
from functools import lru_cache
from PIL import Image, ImageDraw

SS = 2                     # supersampling
CW, CH = 520, 600          # 출력 크기
SKIN = (255, 222, 200)
SKIN_SH = (240, 196, 172)
HAIR = (58, 36, 30)
HAIR_HI = (96, 62, 50)
EYE = (52, 34, 30)
LIP = (214, 92, 100)
MOUTH_IN = (120, 30, 45)
TONGUE = (236, 120, 130)
BLUSH = (255, 150, 150, 90)
WHITE = (255, 255, 255)

def _s(v): return int(v * SS)
def _box(x0, y0, x1, y1): return [_s(x0), _s(y0), _s(x1), _s(y1)]

def _shade(c, k): return tuple(max(0, min(255, int(v * k))) for v in c[:3])

@lru_cache(maxsize=16)
def _body(accent):
    im = Image.new("RGBA", (_s(CW), _s(CH)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # long hair behind
    d.rounded_rectangle(_box(120, 150, 400, 520), radius=_s(120), fill=HAIR)
    # shoulders / cardigan
    top = _shade(accent, 0.95)
    d.rounded_rectangle(_box(60, 430, 460, 720), radius=_s(110), fill=top)
    # t-shirt neckline (white, modest crew neck)
    d.polygon([(_s(205), _s(432)), (_s(315), _s(432)), (_s(290), _s(520)), (_s(230), _s(520))], fill=WHITE)
    d.ellipse(_box(222, 418, 298, 462), fill=SKIN_SH)
    # cardigan edges
    d.line([(_s(205), _s(432)), (_s(235), _s(600))], fill=_shade(accent, 0.7), width=_s(6))
    d.line([(_s(315), _s(432)), (_s(285), _s(600))], fill=_shade(accent, 0.7), width=_s(6))
    # neck
    d.rounded_rectangle(_box(232, 360, 288, 445), radius=_s(20), fill=SKIN)
    d.rectangle(_box(232, 405, 288, 425), fill=SKIN_SH)
    # face
    d.ellipse(_box(150, 120, 370, 400), fill=SKIN)
    # ears
    d.ellipse(_box(140, 245, 172, 300), fill=SKIN_SH); d.ellipse(_box(348, 245, 380, 300), fill=SKIN_SH)
    # blush
    bl = Image.new("RGBA", im.size, (0, 0, 0, 0)); bd = ImageDraw.Draw(bl)
    bd.ellipse(_box(180, 300, 230, 328), fill=BLUSH); bd.ellipse(_box(290, 300, 340, 328), fill=BLUSH)
    im.alpha_composite(bl)
    # nose
    d.arc(_box(250, 280, 270, 305), 20, 160, fill=SKIN_SH, width=_s(4))
    # bangs (side-swept)
    d.pieslice(_box(140, 95, 380, 330), 180, 360, fill=HAIR)
    d.polygon([(_s(150), _s(215)), (_s(260), _s(150)), (_s(205), _s(240))], fill=HAIR)
    d.polygon([(_s(240), _s(150)), (_s(370), _s(215)), (_s(330), _s(250)), (_s(300), _s(190))], fill=HAIR)
    d.arc(_box(185, 110, 335, 200), 200, 300, fill=HAIR_HI, width=_s(8))
    # side hair locks over shoulders
    d.rounded_rectangle(_box(140, 220, 180, 470), radius=_s(20), fill=HAIR)
    d.rounded_rectangle(_box(340, 220, 380, 470), radius=_s(20), fill=HAIR)
    # hair clip
    d.rounded_rectangle(_box(300, 168, 345, 184), radius=_s(8), fill=(255, 210, 60))
    # eyebrows
    d.arc(_box(185, 205, 240, 230), 200, 330, fill=HAIR, width=_s(6))
    d.arc(_box(280, 205, 335, 230), 210, 340, fill=HAIR, width=_s(6))
    return im

def _eyes(d, blink):
    for cx in (212, 308):
        if blink:
            d.arc(_box(cx - 24, 248, cx + 24, 272), 200, 340, fill=EYE, width=_s(6))
        else:
            d.ellipse(_box(cx - 22, 236, cx + 22, 282), fill=WHITE)
            d.ellipse(_box(cx - 17, 240, cx + 17, 282), fill=EYE)
            d.ellipse(_box(cx - 9, 246, cx + 1, 256), fill=WHITE)
            d.ellipse(_box(cx + 4, 266, cx + 9, 271), fill=WHITE)
            d.arc(_box(cx - 26, 232, cx + 26, 270), 200, 340, fill=EYE, width=_s(5))  # lash line

def _mouth(d, m):
    cx, cy = 260, 340
    if m < 0.12:
        d.arc(_box(cx - 24, cy - 14, cx + 24, cy + 10), 20, 160, fill=LIP, width=_s(6))  # smile
        return
    h = 8 + 34 * m; w = 26 + 8 * m
    d.ellipse(_box(cx - w, cy - h * 0.35, cx + w, cy + h * 0.65), fill=MOUTH_IN, outline=LIP, width=_s(4))
    if m > 0.35:
        d.ellipse(_box(cx - w * 0.6, cy + h * 0.2, cx + w * 0.6, cy + h * 0.62), fill=TONGUE)
    d.rectangle(_box(cx - w * 0.6, cy - h * 0.35 + 3, cx + w * 0.6, cy - h * 0.35 + 9), fill=WHITE)  # teeth

def _hand(d, pose):
    if pose == "idle": return
    # right hand raised beside face (viewer's right)
    hx, hy = 430, 330
    d.rounded_rectangle(_box(hx - 24, hy + 30, hx + 24, 520), radius=_s(24), fill=SKIN_SH)  # forearm
    if pose == "wave": d.ellipse(_box(hx - 38, hy - 10, hx + 38, hy + 60), fill=SKIN)  # palm
    if pose == "thumb":   # 엄지 척
        d.rounded_rectangle(_box(hx - 40, hy - 5, hx + 36, hy + 62), radius=_s(26), fill=SKIN)   # fist
        for k in range(3):
            d.line([(_s(hx - 2), _s(hy + 12 + k * 15)), (_s(hx + 30), _s(hy + 12 + k * 15))], fill=SKIN_SH, width=_s(3))
        d.rounded_rectangle(_box(hx - 38, hy - 62, hx - 12, hy + 20), radius=_s(13), fill=SKIN)  # thumb up
    elif pose == "wave":  # 손바닥 펴기
        for dx in (-27, -9, 9, 27):
            d.rounded_rectangle(_box(hx + dx - 8, hy - 60 + abs(dx) * 0.4, hx + dx + 8, hy + 10), radius=_s(8), fill=SKIN)
        d.rounded_rectangle(_box(hx - 52, hy - 5, hx - 34, hy + 40), radius=_s(9), fill=SKIN)

@lru_cache(maxsize=256)
def host_frame(mouth_q, blink, pose, accent):
    im = _body(accent).copy()
    d = ImageDraw.Draw(im)
    _eyes(d, blink)
    _mouth(d, mouth_q / 10)
    _hand(d, pose)
    return im.resize((CW, CH), Image.LANCZOS)

if __name__ == "__main__":
    row = Image.new("RGBA", (CW * 4, CH), (30, 30, 40, 255))
    for i, (m, b, p) in enumerate([(0, False, "idle"), (6, False, "thumb"), (10, True, "wave"), (3, False, "idle")]):
        row.alpha_composite(host_frame(m, b, p, (255, 120, 30)), (CW * i, 0))
    row.save("/tmp/host_preview.png")
