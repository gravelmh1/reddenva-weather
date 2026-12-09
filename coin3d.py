"""수요일 동전 던지기 — 진짜처럼 빙글빙글 도는 금화 (형 12/9: "동전이 막 돌고 그런 화면").

- 금화 앞면 = 이번 주 결과(오른다/UP), 뒷면 = 반대. 던지면 공중에서 세로로 휙휙 돌고(옆면 두께·반짝임 보임),
  떨어져 '팅' 한 번 튀고, 흔들흔들하다 결과 면이 정면으로 멈춤 → 빛 퍼짐 + 결과 글자.
- 그림은 전부 코드로 그린 금속 질감(그라데이션·톱니 테두리·양각 글자). 캐릭터는 안 그림(진행은 형 스티커).
- 효과음(던질 때 '핑', 떨어질 때 '쨍')도 여기서 직접 합성 → 저작권 걱정 없음, 비용 0.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__)); FONTS = os.path.join(ROOT, "fonts")
GOLD_HI, GOLD, GOLD_LO, GOLD_DK = (255, 236, 160), (240, 192, 74), (196, 138, 30), (120, 78, 12)


def _font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def _radial(D, c0, c1, cx=.38, cy=.32, power=1.0):
    """원판 금속 그라데이션 (왼쪽 위가 밝음)."""
    y, x = np.mgrid[0:D, 0:D].astype(np.float32) / D
    r = np.clip(np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / .85, 0, 1) ** power
    a = np.array(c0, np.float32); b = np.array(c1, np.float32)
    img = a[None, None, :] * (1 - r[..., None]) + b[None, None, :] * r[..., None]
    return Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")


def _emboss(base, mask, light=(255, 246, 200), dark=(110, 70, 10), fill=None, d=5):
    """양각: 아래·오른쪽 그림자, 위·왼쪽 빛, 가운데 채움."""
    sh = Image.new("RGBA", base.size, dark + (0,)); sh.putalpha(mask.point(lambda v: int(v * .85)))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(d * .4)), (d, d))
    hl = Image.new("RGBA", base.size, light + (0,)); hl.putalpha(mask.point(lambda v: int(v * .9)))
    base.alpha_composite(hl.filter(ImageFilter.GaussianBlur(d * .3)), (-d // 2, -d // 2))
    if fill is not None:
        if isinstance(fill, Image.Image): f = fill.copy()
        else: f = Image.new("RGBA", base.size, fill + (255,))
        f.putalpha(mask); base.alpha_composite(f)


def face(word, arrow_up, enamel, D=560, ko=True, rim_text="RED DENVA ★ COIN FLIP ★ "):
    """금화 한 면 (RGBA, 지름 D). 4배로 그리고 줄여서 매끈하게."""
    S = 2; D2 = D * S; c = D2 / 2
    out = Image.new("RGBA", (D2, D2), (0, 0, 0, 0))
    circ = Image.new("L", (D2, D2), 0); ImageDraw.Draw(circ).ellipse([0, 0, D2 - 1, D2 - 1], fill=255)
    coin = _radial(D2, GOLD_HI, GOLD_LO, power=.9)
    d = ImageDraw.Draw(coin)
    # 톱니 테두리 (바깥 8%)
    rr = c * .92
    d.ellipse([c - c, c - c, c + c - 1, c + c - 1], outline=GOLD_DK + (255,), width=int(c * .02))
    for k in range(120):
        a = 2 * math.pi * k / 120
        x0, y0 = c + math.cos(a) * rr, c + math.sin(a) * rr; x1, y1 = c + math.cos(a) * c * .985, c + math.sin(a) * c * .985
        d.line([(x0, y0), (x1, y1)], fill=(150, 100, 20, 150), width=int(D2 * .006))
    # 볼록한 안쪽 테 + 안쪽 판(살짝 오목: 반대 방향 그라데이션)
    ring = Image.new("L", (D2, D2), 0); rd = ImageDraw.Draw(ring)
    r1, r2 = c * .885, c * .815
    rd.ellipse([c - r1, c - r1, c + r1, c + r1], fill=255); rd.ellipse([c - r2, c - r2, c + r2, c + r2], fill=0)
    _emboss(coin, ring, d=int(D2 * .008), fill=_radial(D2, (255, 228, 140), (214, 156, 40), power=1.2))
    field = Image.new("L", (D2, D2), 0); ImageDraw.Draw(field).ellipse([c - r2 + 2, c - r2 + 2, c + r2 - 2, c + r2 - 2], fill=255)
    f2 = _radial(D2, (236, 178, 60), (255, 224, 132), cx=.62, cy=.7, power=1.1); f2.putalpha(field); coin.alpha_composite(f2)
    # 둘레 글자 (양각)
    tm = Image.new("L", (D2, D2), 0); fnt = _font("LuckiestGuy.ttf", int(D2 * .052)); n = len(rim_text) * 2
    txt = (rim_text * 2)[:n]
    for k, ch in enumerate(txt):
        a = -math.pi / 2 + 2 * math.pi * k / n; rad = c * .72
        g = Image.new("L", (int(D2 * .09), int(D2 * .09)), 0)
        ImageDraw.Draw(g).text((g.width / 2, g.height / 2), ch, font=fnt, fill=255, anchor="mm")
        g = g.rotate(-math.degrees(a) - 90, resample=Image.BICUBIC)
        tm.paste(255, (int(c + math.cos(a) * rad - g.width / 2), int(c + math.sin(a) * rad - g.height / 2)), g)
    _emboss(coin, tm, d=int(D2 * .004), fill=(198, 140, 34))
    # 가운데: 화살표(색 에나멜) + 글자 (양각)
    am = Image.new("L", (D2, D2), 0); ad = ImageDraw.Draw(am)
    w, h, cy = D2 * .30, D2 * .22, c - D2 * .07
    if arrow_up: pts = [(c, cy - h / 2), (c + w / 2, cy + h / 2 - h * .25), (c + w * .2, cy + h / 2 - h * .25), (c + w * .2, cy + h / 2 + h * .12), (c - w * .2, cy + h / 2 + h * .12), (c - w * .2, cy + h / 2 - h * .25), (c - w / 2, cy + h / 2 - h * .25)]
    else: pts = [(x, 2 * cy - y) for x, y in [(c, cy - h / 2), (c + w / 2, cy + h / 2 - h * .25), (c + w * .2, cy + h / 2 - h * .25), (c + w * .2, cy + h / 2 + h * .12), (c - w * .2, cy + h / 2 + h * .12), (c - w * .2, cy + h / 2 - h * .25), (c - w / 2, cy + h / 2 - h * .25)]]
    ad.polygon(pts, fill=255); am = am.filter(ImageFilter.GaussianBlur(1.2))
    _emboss(coin, am, d=int(D2 * .01), fill=tuple(min(255, int(v * 1.0)) for v in enamel))
    gl = Image.new("L", (D2, D2), 0); ImageDraw.Draw(gl).polygon(pts, fill=255)   # 에나멜 위 유리 광택
    gl = Image.composite(gl, Image.new("L", gl.size, 0), Image.linear_gradient("L").resize((D2, D2)).point(lambda v: 255 if v < 120 else 0))
    shine = Image.new("RGBA", (D2, D2), (255, 255, 255, 0)); shine.putalpha(gl.point(lambda v: int(v * .28))); coin.alpha_composite(shine)
    wm = Image.new("L", (D2, D2), 0); wd = ImageDraw.Draw(wm)
    f = _font("Jua.ttf" if ko else "LuckiestGuy.ttf", int(D2 * (.15 if ko else .16)))
    while wd.textlength(word, font=f) > D2 * .56: f = f.font_variant(size=int(f.size * .92))
    wd.text((c, c + D2 * .175), word, font=f, fill=255, anchor="mm")
    _emboss(coin, wm, d=int(D2 * .007), fill=_radial(D2, (176, 112, 18), (132, 82, 8), cx=.5, cy=.4))
    coin.putalpha(circ); out.alpha_composite(coin)
    return out.resize((D, D), Image.LANCZOS)


class Coin:
    """앞면·뒷면을 한 번 만들어 두고, 각도마다 납작하게 눌러 옆면 두께를 붙인다."""

    def __init__(self, front, back, D=560, thick=0.075):
        self.f, self.b, self.D = front, back, D; self.T = int(D * thick); self.cache = {}
        # 옆면 색 줄 (톱니 모양: 세로줄 반복)
        e = np.zeros((1, D, 4), np.uint8)
        x = np.arange(D) / D; shade = .55 + .45 * np.sin(np.pi * x) ** .7
        ridge = .86 + .14 * (np.sin(x * D * .9) > 0)
        for i, cc in enumerate(GOLD): e[0, :, i] = np.clip(cc * shade * ridge * .9, 0, 255)
        e[0, :, 3] = 255; self.edge_row = Image.fromarray(e, "RGBA")

    def draw(self, theta, roll=0.0, blur=0.0):
        """theta = 세로로 뒤집히는 각도(0 = 앞면 정면), roll = 화면 안에서 기울기(도). 반환 RGBA."""
        D, T = self.D, self.T
        ct, st = math.cos(theta), math.sin(theta)
        hh = max(2, int(abs(ct) * D)); off = int(abs(st) * T)
        im = Image.new("RGBA", (D, D + T + 4), (0, 0, 0, 0))
        top = (D + T - hh - off) // 2
        # 옆면: 위 면 타원과 아래 면 타원 사이를 채운 띠
        if off > 0:
            band = Image.new("L", im.size, 0); bd = ImageDraw.Draw(band)
            # 화면 쪽 면이 아래로 off 만큼 내려가 보이게: 뒤쪽 면 타원 ~ 앞쪽 면 타원 사이
            bd.ellipse([0, top, D - 1, top + hh], fill=255); bd.ellipse([0, top + off, D - 1, top + off + hh], fill=255)
            bd.rectangle([0, top + hh // 2, D - 1, top + off + hh // 2], fill=255)
            edge = self.edge_row.resize((D, im.height))
            im.paste(edge, (0, 0), band)
        flat = (self.f if ct >= 0 else self.b).resize((D, hh), Image.BILINEAR if blur else Image.LANCZOS)
        if ct < 0: flat = flat.transpose(Image.FLIP_TOP_BOTTOM).transpose(Image.FLIP_TOP_BOTTOM)  # 뒷면도 글자가 바로 서게
        # 빛: 면이 비스듬할수록 어둡게, 지나가는 반짝임 띠
        k = .62 + .38 * abs(ct) ** .6
        arr = np.asarray(flat).astype(np.float32); arr[..., :3] *= k
        gl = math.sin(theta * 2 + .6)
        if gl > .55:
            y = np.linspace(0, 1, hh)[:, None]; x = np.linspace(0, 1, D)[None, :]
            pos = (gl - .55) / .45; band = np.exp(-((x + y * .6 - (pos * 1.8 - .2)) ** 2) / .012) * .55
            arr[..., :3] += (255 - arr[..., :3]) * band[..., None]
        flat = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA")
        im.alpha_composite(flat, (0, top + (off if st < 0 else 0)))
        if blur > .5: im = im.filter(ImageFilter.GaussianBlur(blur))
        if abs(roll) > .1: im = im.rotate(roll, resample=Image.BICUBIC, expand=True)
        return im


def ping_wav(path, kind="toss"):
    """금속 '핑'(던질 때) / '쨍'(떨어질 때) — 비조화 배음 + 빠른 감쇠. ffmpeg로 바로 합성."""
    from shorts_video import run
    if kind == "toss":
        expr = "0.35*sin(2*PI*2350*t)*exp(-9*t)+0.22*sin(2*PI*3920*t)*exp(-12*t)+0.14*sin(2*PI*6100*t)*exp(-16*t)+0.08*sin(2*PI*8700*t)*exp(-22*t)"; d = 0.7
    elif kind == "tink":
        expr = "0.22*sin(2*PI*2900*t)*exp(-20*t)+0.14*sin(2*PI*4700*t)*exp(-26*t)+0.08*sin(2*PI*6900*t)*exp(-34*t)"; d = 0.4
    else:
        expr = ("0.42*sin(2*PI*1860*t)*exp(-7*t)+0.30*sin(2*PI*3410*t)*exp(-9*t)+0.20*sin(2*PI*5230*t)*exp(-13*t)"
                "+0.12*sin(2*PI*7480*t)*exp(-18*t)+0.25*(random(0)*2-1)*exp(-90*t)"); d = 0.9
    run("-f", "lavfi", "-i", f"aevalsrc='{expr}':s=44100:d={d}", "-af", f"afade=t=out:st={d - .15:.2f}:d=0.15", path)
