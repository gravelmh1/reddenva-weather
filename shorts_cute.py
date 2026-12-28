"""레드덴바가 진행하는 귀여운 영상 릴스 (1080x1920) — 형 12/5 새 컨셉: "전문적·똑똑한데 귀엽고 유머러스".

- 진행자 = 형의 원본 스티커(assets/poses). 장면마다 내용에 맞는 표정, 하는 말은 말풍선(=자막).
- 크림색 둥근 카드 + 통통 튀는 등장, 큰 숫자(Luckiest Guy / 한글은 주아체), 장면 전환 '뽁', 밝은 배경음악(bgm.py).
- 배경: Pixabay 무료 실사 영상, 내용 따라(1등 업종·날씨 등). 실패하면 그라데이션.
- 목소리: 미국 = edge-tts Ana(어린이, 형 선택) → 실패 시 Kokoro / 한국 = Supertonic 3 F2(형 선택, 러너에서 직접).
- 첫 화면 = 모든 시리즈 공통 섬네일 틀(크림 카드 + 날짜 아이콘 + 큰 제목 + 핵심 한 줄 + 스티커). 끝 = 원래 카드 화면 가득.
- 시리즈별 대본·장면은 cute_scenes.py.

  python shorts_cute.py --kind close --json out/close-us-2026-12-04.json --card out/close-us-2026-12-04.jpg --out x.mp4 [--offline]
  reel.py가 make(kind, region, d, out_mp4, out_jpg)를 부르고, 실패하면 기존 릴스로 대체한다.
"""
import argparse, itertools, json, math, os, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
FONTS = os.path.join(ROOT, "fonts")
os.environ.setdefault("MONTSERRAT", os.path.join(FONTS, "Montserrat.ttf"))
from shorts_video import (W, H, FPS, F, ease, back, with_alpha, put, pct_pill, spark_img, sticker, center_x, col,
                          ffmpeg, run, duration, tts, kokoro_tts, fake_words, align, pixabay, bg_clip)

NAVY = (28, 38, 66); CREAM = (255, 248, 236); DAYGRAY = (226, 229, 234); ORANGE = (238, 106, 40); SOFT = (120, 128, 148); BLUE = (70, 140, 230)
KO_WD = "월화수목금토일"
HANGUL = re.compile(r"[가-힣]")
_FC = {}


def _ttf(name, size):
    k = (name, size)
    if k not in _FC:
        p = os.path.join(FONTS, name)
        _FC[k] = ImageFont.truetype(p, size) if os.path.exists(p) else F("Black", size)
    return _FC[k]


def LG(size): return _ttf("LuckiestGuy.ttf", size)
def JUA(size):
    """한글 = 고운돋움 (형 12/5). 굵기가 하나뿐이라 같은 색 외곽선으로 살짝 두껍게 (형: 잘 안 보임)."""
    f = _ttf("GowunDodum.ttf", size); f._thick = max(1, round(size * 0.035)); return f


_text0 = ImageDraw.ImageDraw.text


def _text_thick(self, xy, text, fill=None, font=None, *a, **kw):
    w = getattr(font, "_thick", 0)
    if w and "stroke_width" not in kw: kw.update(stroke_width=w, stroke_fill=fill)
    return _text0(self, xy, text, fill, font, *a, **kw)


ImageDraw.ImageDraw.text = _text_thick


def ko_clean(text):
    """주아체에 없는 글자(·, ° 등) 바꾸기."""
    if not HANGUL.search(text): return text
    for a, b in (("美 ", "미국 "), ("美", "미국 "), (" – ", " ~ "), ("–", "~"), ("—", "~"), (" · ", "   "), ("·", "/"), ("°", "도"), ("…", "...")): text = text.replace(a, b)
    return text


def TF(text, size, weight="ExtraBold", big=False):
    """글자에 맞는 글꼴: 한글 → 주아체, 큰 숫자·영문 제목 → Luckiest Guy, 나머지 → 몽세라."""
    if HANGUL.search(text): return JUA(int(size * 1.08))
    if big: return LG(size)
    return F(weight, size)


def spr(text, size, fill=NAVY, weight="ExtraBold", big=False, pad=16):
    text = ko_clean(text); f = TF(text, size, weight, big); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); l, t, r, b = d0.textbbox((0, 0), text, font=f)
    im = Image.new("RGBA", (int(r - l) + pad * 2, int(b - t) + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=fill); im.info["pad"] = pad
    return im


def fit_spr(text, size, maxw, **kw):
    while size > 30:
        s = spr(text, size, **kw)
        if s.width - 32 <= maxw: return s
        size -= 4
    return spr(text, size, **kw)


def _fit2(text, size, maxw):
    """한 줄에 안 들어가면 두 줄로 (가는 법처럼 긴 글이 카드 밖으로 나가지 않게)."""
    s = fit_spr(text, size, maxw, fill=NAVY)
    if s.width - 32 <= maxw: return s
    ls = wrap(ko_clean(text), 34, maxw)[:2]; sp = [spr(l, 34, NAVY) for l in ls]
    out = Image.new("RGBA", (max(x.width for x in sp), sum(x.height - 22 for x in sp) + 22), (0, 0, 0, 0)); y = 0
    for x in sp: out.alpha_composite(x, (0, y)); y += x.height - 22
    return out


def _max_size(text, maxw, start=160):
    size = start
    while size > 40 and spr(text, size, big=True).width - 32 > maxw: size -= 4
    return size


def title_fill(day):
    """형 12/6: 격자에서 날짜 구분 — 섬네일 제목 박스를 하루는 아이보리, 다음 날은 연회색, 번갈아 (현지 날짜 기준)."""
    return CREAM if day.toordinal() % 2 == 0 else DAYGRAY


def card(w, h, r=46, fill=CREAM):
    im = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([40, 54, 40 + w, 54 + h], r, fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    ImageDraw.Draw(im).rounded_rectangle([40, 40, 40 + w, 40 + h], r, fill=fill + (250,), outline=(255, 255, 255, 255), width=5)
    return im


def fit_tag(text, size, maxw, bg=NAVY):
    while True:
        t = tag(text, bg, size)
        if t.width <= maxw or size <= 26: return t
        size -= 2


def tag(text, bg=ORANGE, size=40, fg=(255, 255, 255)):
    text = ko_clean(text); f = TF(text, size, "Black"); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); l, t, r, b = d0.textbbox((0, 0), text, font=f)
    px, py = int(size * .55), int(size * .32); w, h = int(r - l) + px * 2, int(b - t) + py * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=bg + (255,)); d.text((px - l, py - t), text, font=f, fill=fg)
    return im


def wrap(text, size, maxw):
    """글자 폭 기준 줄바꿈 (한글은 주아체 기준)."""
    if not text: return []
    f = TF(text, size); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); out, cur = [], ""
    for w in text.split():
        tr = (cur + " " + w).strip()
        if d0.textlength(tr, font=f) > maxw and cur: out.append(cur); cur = w
        else: cur = tr
    return out + ([cur] if cur else [])


def chg_pill(q, size=64):
    """등락 알약: 금리처럼 bp로 보는 지표는 bp, 나머지는 %."""
    if q.get("kind") == "bp" and q.get("bp") is not None:
        bp = q["bp"]; t = tag(f"{bp:+.1f}bp", col(bp), int(size * .82)); return t
    return pct_pill(q["pct"], size)


GPU_COL = [(255, 120, 60), (52, 120, 235), (46, 170, 110), (150, 90, 220)]


def multi_chart(series, w, h, prog=1.0):
    """여러 선을 시작=100으로 맞춰 한 차트에 (GPU 임대료). series = [(이름, 값들, 색)]"""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    reb = [(n, [x / v[0] * 100 for x in v if x], c) for n, v, c in series if v and v[0]]
    allv = [x for _, v, _ in reb for x in v]
    if not allv: return im
    lo, hi = min(allv), max(allv); rng = (hi - lo) or 1
    for k in range(4):
        y = 12 + k * (h - 24) / 3; d.line([(10, y), (w - 10, y)], fill=(200, 200, 210, 120), width=2)
    for n, v, c in reb:
        pts = [(i / (len(v) - 1) * (w - 20) + 10, 12 + (1 - (x - lo) / rng) * (h - 24)) for i, x in enumerate(v)]
        pts = pts[:max(2, int(len(pts) * prog))]
        d.line(pts, fill=c + (255,), width=6, joint="curve"); x, y = pts[-1]; d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=c + (255,))
    return im


# 형 12/20: 릴스·쇼츠는 날짜순이 아니라 아무 때나 뜸 → 날짜가 꼭 필요한 시리즈만 날짜 아이콘.
# 날씨·모닝·마감·주간 정리·다음 주 일정·파생 + YES OR NO(이번 주 질문/금요일 정답). 나머지는 날짜 없이.
DATED = {"weather", "morning", "close", "wrap", "ahead", "deriv", "yesno"}


def dated(kind):
    return kind in DATED


def date_tile(day, size, ko):
    im = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([20, 30, 20 + size, 30 + size], int(size * .16), fill=(0, 0, 0, 140))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(im); x = y = 20; r = int(size * .16); band = int(size * .3)
    d.rounded_rectangle([x, y, x + size, y + size], r, fill="white")
    d.rounded_rectangle([x, y, x + size, y + band + r], r, fill=(214, 66, 26)); d.rectangle([x, y + band, x + size, y + band + r], fill="white")
    top = f"{day.month}월 {KO_WD[day.weekday()]}" if ko else day.strftime("%b %a").upper()
    d.text((x + size / 2, y + band / 2 + 2), top, font=(JUA(int(size * .2)) if ko else F("ExtraBold", int(size * .17))), fill="white", anchor="mm")
    d.text((x + size / 2, y + band + (size - band) / 2 + 4), str(day.day), font=F("Black", int(size * .5)), fill=(18, 30, 52), anchor="mm")
    return im


def wx_icon(kind, s=110):
    """간단한 날씨 아이콘 (해·구름·비·눈·번개·안개)."""
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im); k = s / 110
    SUN, CL, DCL, RAIN = (255, 186, 40), (200, 208, 222), (150, 160, 182), (70, 140, 230)
    def sun(cx, cy, r):
        for a in range(0, 360, 45):
            x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
            d.line([cx + x * (r + 6 * k), cy + y * (r + 6 * k), cx + x * (r + 16 * k), cy + y * (r + 16 * k)], fill=SUN, width=int(6 * k))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=SUN)
    def cloud(y0, col):
        d.ellipse([18 * k, y0 + 14 * k, 58 * k, y0 + 50 * k], fill=col); d.ellipse([38 * k, y0, 86 * k, y0 + 48 * k], fill=col)
        d.ellipse([66 * k, y0 + 16 * k, 98 * k, y0 + 50 * k], fill=col); d.rounded_rectangle([24 * k, y0 + 30 * k, 92 * k, y0 + 50 * k], int(10 * k), fill=col)
    if kind == "sun": sun(55 * k, 55 * k, 24 * k)
    elif kind == "part": sun(40 * k, 38 * k, 18 * k); cloud(42 * k, CL)
    elif kind in ("cloud", "fog"):
        cloud(26 * k, DCL if kind == "cloud" else CL)
        if kind == "fog":
            for y in (88, 100): d.line([22 * k, y * k, 92 * k, y * k], fill=CL, width=int(6 * k))
    else:
        cloud(14 * k, DCL)
        for i, x in enumerate((34, 56, 78)):
            if kind == "snow": d.ellipse([(x - 6) * k, (80 + i % 2 * 10) * k, (x + 6) * k, (92 + i % 2 * 10) * k], fill=RAIN)
            elif kind == "storm" and i == 1: d.polygon([(60 * k, 70 * k), (46 * k, 92 * k), (58 * k, 92 * k), (50 * k, 108 * k), (70 * k, 84 * k), (58 * k, 84 * k)], fill=SUN)
            else: d.line([x * k, 74 * k, (x - 7) * k, 96 * k], fill=RAIN, width=int(7 * k))
    return im


def week_card(wk, ko):
    """어제·오늘·주간을 한 장에: 요일 / 아이콘 / 최고 / 온도 막대 / 최저 / 비 확률. 오늘 칸 강조, 어제는 흐리게."""
    wk = wk[:7]; n = len(wk); cw = 132; W0 = cw * n + 20; H0 = 700; O = 40  # card() 그림자 여백
    C = card(W0, H0, 46, (255, 255, 255)); d = ImageDraw.Draw(C)
    lo_all = min(x["lo"] for x in wk); hi_all = max(x["hi"] for x in wk); span = max(1, hi_all - lo_all)
    y_top, y_bot = O + 330, O + 520   # 막대 영역
    RED, LO, GRAY = (214, 70, 40), (50, 100, 200), (150, 156, 170)
    for i, x in enumerate(wk):
        x0 = O + 10 + i * cw; cx = x0 + cw // 2; f = x.get("faded"); tod = x.get("today")
        if tod: d.rounded_rectangle([x0 + 4, O + 16, x0 + cw - 4, O + H0 - 16], 30, fill=(255, 232, 214))
        lab = x["d"] if ko else {"어제": "Yday", "오늘": "Today"}.get(x["d"], x["d"])
        a = fit_spr(lab, 50 if ko else 44, cw - 12, fill=ORANGE if tod else (GRAY if f else NAVY)); C.alpha_composite(a, (cx - a.width // 2, O + 30))
        ic = wx_icon(_wx_kind(x["code"]), 112)
        if f: ic.putalpha(ic.getchannel("A").point(lambda v: v * 0.55))
        C.alpha_composite(ic, (cx - 56, O + 116))
        yh = y_top + (hi_all - x["hi"]) / span * (y_bot - y_top); yl = y_top + (hi_all - x["lo"]) / span * (y_bot - y_top)
        bar = GRAY if f else (240, 150, 90)
        d.rounded_rectangle([cx - 11, yh, cx + 11, max(yl, yh + 22)], 11, fill=bar)
        h = spr(f"{x['hi']}°", 46, GRAY if f else RED, big=True); C.alpha_composite(h, (cx - h.width // 2, int(yh) - h.height + 6))
        l = spr(f"{x['lo']}°", 46, GRAY if f else LO, big=True); C.alpha_composite(l, (cx - l.width // 2, int(max(yl, yh + 22)) - 6))
        if x.get("rain", 0) >= 40 and not f:
            r = spr(f"{x['rain']}%", 38, BLUE); C.alpha_composite(r, (cx - r.width // 2, O + H0 - 96))
    return C


def _wx_kind(code):
    c = int(code or 0)
    return "sun" if c <= 1 else "part" if c == 2 else "cloud" if c == 3 else "fog" if c in (45, 48) else "snow" if 71 <= c <= 77 or c in (85, 86) else "storm" if c >= 95 else "rain"


def pop_in(canvas, sprite, x, y, t, delay=0.0, dur=0.42):
    p = (t - delay) / dur
    if p <= 0: return
    k = back(p) if p < 1 else 1.0
    s = sprite if abs(k - 1) < 1e-3 else sprite.resize((max(1, int(sprite.width * k)), max(1, int(sprite.height * k))), Image.LANCZOS)
    canvas.alpha_composite(with_alpha(s, min(1, p * 2.2)), (int(x + (sprite.width - s.width) / 2), int(y + (sprite.height - s.height) / 2)))


# ------------------------------------------------------------------ 한국어 읽기 (Supertonic이 숫자·영문을 또박또박 읽게)
DIG = "영일이삼사오육칠팔구"


def ko_int(n):
    n = int(n)
    if n == 0: return "영"
    out = []
    for u, name in ((10 ** 12, "조"), (10 ** 8, "억"), (10 ** 4, "만"), (1, "")):
        q, n = divmod(n, u)
        if not q: continue
        s = ""
        for p, nm in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
            dgt, q = divmod(q, p)
            if dgt: s += ("" if dgt == 1 and nm else DIG[dgt]) + nm
        out.append(("" if s == "일" and name == "만" else s) + name)
    return " ".join(out)


def ko_num(s):
    s = s.replace(",", "")
    if "." in s:
        a, b = s.split(".", 1); return ko_int(a or 0) + " 점 " + " ".join(DIG[int(c)] for c in b)
    return ko_int(s)


ALPHA = [("D램", "디램"), ("DDR5", "디디알 파이브"), ("GPU", "지피유"), ("H100", "에이치 백"), ("B200", "비 이백"), ("A100", "에이 백"), ("SK", "에스케이"),
         ("KORU", "코루"), ("S&P", "에스앤피"), ("AI", "에이아이"), ("VIX", "빅스"), ("TSMC", "티에스엠씨"), ("LA", "엘에이"), ("K200", "코스피 이백"), ("美", "미국 "), ("WTI", "더블유티아이"), ("SOX", "삭스")]


def ko_speak(text):
    for k, v in ALPHA: text = text.replace(k, v)
    text = re.sub(r"([+-]?\d+(?:\.\d+)?)\s*bp", lambda m: ko_num(m.group(1).lstrip("+-")) + " 비피", text)
    text = re.sub(r"(\d[\d,]*)\s*억", lambda m: ko_num(m.group(1)) + " 억", text)
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*%", lambda m: ko_num(m.group(1)) + " 퍼센트", text)
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*°", lambda m: ko_num(m.group(1)) + " 도", text)
    text = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)", lambda m: ko_num(m.group(1)) + " 달러", text)
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)", lambda m: ko_num(m.group(1)), text)
    return text


# ------------------------------------------------------------------ 목소리
_ST = {}
ST_DIR = os.environ.get("SUPERTONIC_DIR", os.path.expanduser("~/.supertonic"))


SLOW = {"on": False}  # 형 12/6 "너무 빨라 천천히": 취미(영상) 시리즈는 말도 천천히


def _trim_voice(a, sr):
    """형 12/9 "말 끊기던데": 예측 길이로 자르면 끝 음절이 잘리고 앞 무음이 길어 문장 사이가 뜸.
    → 생성된 소리 전체에서 실제 말소리 구간만 남기고(앞 0.03초·뒤 0.15초 여유) 끝을 부드럽게."""
    import numpy as np
    a = np.asarray(a, dtype=np.float32); w = max(1, int(sr * .02))
    if len(a) < w * 4: return a
    env = np.sqrt(np.convolve(a ** 2, np.ones(w) / w, mode="same")); thr = max(env.max() * .04, 1e-4)
    on = np.where(env > thr)[0]
    if not len(on): return a
    s0 = max(0, on[0] - int(sr * .03)); s1 = min(len(a), on[-1] + int(sr * .15)); a = a[s0:s1].copy()
    f = min(len(a) // 4, int(sr * .06)); a[-f:] *= np.linspace(1, 0, f) ** 2; g = min(len(a) // 8, int(sr * .01)); a[:g] *= np.linspace(0, 1, g)
    return a


def supertonic(text, wav, voice="F2"):
    """Supertonic 3 (ONNX, CPU). 문장마다 따로 만들어 문장 시각을 알고, 문장 안은 글자 수 비율로 단어 시각."""
    import numpy as np, soundfile as sf
    if "tts" not in _ST:
        sys.path.insert(0, os.path.join(ST_DIR, "py")); import helper
        _ST["tts"] = helper.load_text_to_speech(os.path.join(ST_DIR, "assets", "onnx"), False)

        class _Pad:  # 형 12/9 말 끊김: 길이 예측이 빠듯해 끝 음절이 잘림 → 0.25초 여유를 주고(_trim_voice가 남는 무음 정리)
            def __init__(self, o): self.o = o
            def run(self, *a, **k):
                out = self.o.run(*a, **k); out[0] = out[0] + 0.25; return out
        _ST["tts"].dp_ort = _Pad(_ST["tts"].dp_ort)
        _ST["style"] = helper.load_voice_style([os.path.join(ST_DIR, "assets", "voice_styles", f"{voice}.json")])
    tt, style = _ST["tts"], _ST["style"]; sr = tt.sample_rate
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    parts, words, t = [], [], 0.0
    for s in sents:
        w, dur = tt(ko_speak(s), "ko", style, 10, 1.02 if SLOW["on"] else 1.15)
        a = _trim_voice(w[0], sr); L = len(a) / sr
        toks = s.split(); tot = sum(len(x) for x in toks) or 1; c = 0
        for x in toks: words.append((t + L * c / tot, t + L * (c + len(x)) / tot, x)); c += len(x)
        parts += [a, np.zeros(int(sr * .12), dtype=a.dtype)]; t += L + .12
    sf.write(wav, np.concatenate(parts), sr)
    return words, duration(wav)


def speak(sc, ko, i, tmp, offline, voice):
    if not sc.get("say"): return None, [], 0.0   # 말 없는 장면 (아기 동물 쭉 보여주기)
    if offline: return (None, *fake_words(sc["say"]))
    if ko:
        wav = os.path.join(tmp, f"v{i}.wav"); words, L = supertonic(sc["say"], wav); return wav, words, L
    mp3 = os.path.join(tmp, f"v{i}.mp3")
    try:
        words, L = tts(sc.get("speak") or sc["say"], voice, mp3, rate="+6%" if SLOW["on"] else "+28%"); return mp3, words, L
    except Exception as e:
        print("::warning::Ana 목소리 실패 → Kokoro:", e); wav = mp3.replace(".mp3", ".wav")
        words, L = kokoro_tts(sc.get("speak") or sc["say"], "af_heart", wav); return wav, words, L


# ------------------------------------------------------------------ 말풍선
class Bubble:
    def __init__(self, words, ko):
        self.ko = ko; self.groups, g, m = [], [], []
        for w in words:
            if m and re.match(r"(?i)percent|degrees", w[2]): m[-1] = (m[-1][0], w[1], m[-1][2] + " " + w[2])
            else: m.append(w)
        lim = 16 if ko else 22
        for w in m:
            g.append(w); n = len(" ".join(x[2] for x in g))
            if (re.search(r"[,.!?:]$", w[2]) and n > 6) or n > lim: self.groups.append(g); g = []
        if g: self.groups.append(g)
        self.cache = {}

    def sprite(self, gi):
        if gi in self.cache: return self.cache[gi]
        text = ko_clean(" ".join(x[2] for x in self.groups[gi])); f = JUA(62) if self.ko else F("ExtraBold", 54)
        d0 = ImageDraw.Draw(Image.new("L", (1, 1))); lines, cur = [], ""
        for w in text.split():
            tr = (cur + " " + w).strip()
            if d0.textlength(tr, font=f) > 470 and cur: lines.append(cur); cur = w
            else: cur = tr
        lines.append(cur)
        lh = 70; tw = max(d0.textlength(l, font=f) for l in lines); bw, bh = max(300, int(tw) + 80), lh * len(lines) + 50
        im = Image.new("RGBA", (bw + 90, bh + 50), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        def shape(dr, fill, oy=0):
            dr.rounded_rectangle([60, 20 + oy, 60 + bw, 20 + bh + oy], 40, fill=fill)
            dr.polygon([(70, 20 + bh - 80 + oy), (70, 20 + bh - 24 + oy), (4, 20 + bh + 6 + oy)], fill=fill)
        shape(ImageDraw.Draw(sh), (0, 0, 0, 110), 8); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        d = ImageDraw.Draw(im); shape(d, (255, 255, 255, 255))
        for i, l in enumerate(lines): d.text((60 + bw / 2, 20 + 25 + lh * i + lh / 2), l, font=f, fill=NAVY, anchor="mm")
        self.cache[gi] = im; return im

    def draw(self, cv, t, x, bottom):
        for gi, g in enumerate(self.groups):
            nxt = self.groups[gi + 1][0][0] if gi + 1 < len(self.groups) else g[-1][1] + 0.9
            if g[0][0] - 0.08 <= t < nxt:
                sp = self.sprite(gi); p = (t - g[0][0] + 0.08) / 0.22
                pop_in(cv, sp, x, bottom - sp.height, min(1, p) * 0.42, 0, 0.42); return


# ------------------------------------------------------------------ 화면
def fx_icon(name, t, S=230):
    """덴바 픽템 특징 그림 (형 12/26 "1·2 넣어"): 직접 그린 도식·화살표가 움직이며 특징을 보여줌. 제품 사진이 아닌 우리 그림."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2; r = S / 2 - 6
    d.ellipse([6, 6, S - 6, S - 6], fill=(255, 255, 255, 255), outline=ORANGE + (255,), width=7)
    N = NAVY + (255,); O = ORANGE + (255,); B = BLUE + (255,); w = 10; k = max(0.0, min(1.0, t / 0.6)); ph = t * 2 * math.pi
    kind, _, arg = name.partition(":")
    if kind == "blade":   # 다섯 겹 칼날이 돈다
        for i in range(5):
            a = ph * 0.6 + i * 2 * math.pi / 5
            d.line([c, c, c + 72 * math.cos(a), c + 72 * math.sin(a)], fill=N if i % 2 else O, width=12)
        d.ellipse([c - 16, c - 16, c + 16, c + 16], fill=N)
    elif kind == "plug":  # 플러그에 금지선 → 전기·선 없이
        d.rounded_rectangle([c - 34, c - 20, c + 34, c + 40], 10, fill=N); d.line([c - 16, c - 20, c - 16, c - 52], fill=N, width=12); d.line([c + 16, c - 20, c + 16, c - 52], fill=N, width=12)
        d.line([c, c + 40, c, c + 70], fill=N, width=10)
        e = k; d.line([c - 70, c - 70, c - 70 + 140 * e, c - 70 + 140 * e], fill=O, width=14)
    elif kind == "size":  # 상자와 커지는 화살표
        g = 40 + 22 * (0.5 + 0.5 * math.sin(ph * 0.8)); d.rounded_rectangle([c - g, c - g + 10, c + g, c + g + 10], 12, outline=N, width=w)
        d.line([c + g - 10, c - g + 20, c + 70, c - 66], fill=O, width=10); d.polygon([(c + 76, c - 74), (c + 46, c - 70), (c + 72, c - 44)], fill=O)
    elif kind in ("count", "two", "three"):  # 숫자로 보여주기 (몇 개, 두 가지)
        txt = {"two": "×2", "three": "×3"}.get(kind) or ("×" + arg)
        sc = 0.7 + 0.3 * math.sin(min(1, t / 0.5) * math.pi / 2)
        sp = spr(txt, int((92 if len(txt) <= 3 else 66) * sc), O, "Black", pad=0); im.alpha_composite(sp, (int(c - sp.width / 2), int(c - sp.height / 2)))
    elif kind == "glass":  # 유리병 + 반짝 지나감
        d.rounded_rectangle([c - 44, c - 50, c + 44, c + 64], 18, outline=N, width=w); d.rectangle([c - 30, c - 70, c + 30, c - 50], fill=N)
        x = c - 40 + 80 * ((t * 0.7) % 1); d.line([x, c - 36, x - 14, c + 50], fill=B, width=8)
    elif kind == "stack":  # 차곡차곡 쌓임
        for i in range(3):
            y = c + 46 - i * 40 - max(0, 30 * (1 - min(1, max(0, t - i * 0.25) / 0.35)))
            d.rounded_rectangle([c - 58, y - 16, c + 58, y + 16], 8, fill=O if i == 1 else N)
    elif kind == "spray":  # 분무: 점이 퍼짐
        d.rounded_rectangle([c - 70, c - 10, c - 30, c + 66], 10, fill=N); d.rectangle([c - 60, c - 30, c - 40, c - 10], fill=N)
        for i in range(9):
            q = (t * 1.2 + i / 9) % 1; a = (i % 3 - 1) * 0.35; x = c - 26 + 100 * q; y = c - 22 + 100 * q * math.sin(a)
            rr = 6 + 4 * (1 - q); d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=B)
    elif kind == "shield":  # 방패 + 체크
        d.polygon([(c, c - 70), (c + 60, c - 46), (c + 52, c + 24), (c, c + 70), (c - 52, c + 24), (c - 60, c - 46)], fill=N)
        p1, p2, p3 = (c - 28, c), (c - 6, c + 24), (c + 32, c - 22); e = k
        d.line([p1, (p1[0] + (p2[0] - p1[0]) * min(1, e * 2), p1[1] + (p2[1] - p1[1]) * min(1, e * 2))], fill=O, width=12)
        if e > .5: d.line([p2, (p2[0] + (p3[0] - p2[0]) * (e - .5) * 2, p2[1] + (p3[1] - p2[1]) * (e - .5) * 2)], fill=O, width=12)
    elif kind == "drop":  # 물방울이 떨어져 스며듦
        y = c - 70 + 90 * ((t * 0.8) % 1); d.polygon([(c, y - 26), (c + 18, y + 4), (c - 18, y + 4)], fill=B); d.ellipse([c - 18, y - 10, c + 18, y + 22], fill=B)
        d.rounded_rectangle([c - 70, c + 40, c + 70, c + 60], 8, fill=N)
    elif kind == "wave":  # 센서: 물결이 퍼짐
        d.ellipse([c - 16, c - 16, c + 16, c + 16], fill=N)
        for i in range(3):
            q = (t * 0.8 + i / 3) % 1; rr = 24 + 60 * q; a = int(255 * (1 - q))
            d.arc([c - rr, c - rr, c + rr, c + rr], 200, 340, fill=ORANGE + (a,), width=9); d.arc([c - rr, c - rr, c + rr, c + rr], 20, 160, fill=ORANGE + (a,), width=9)
    elif kind == "rotate":  # 도는 화살표 (회전·다시 쓰기)
        a0 = math.degrees(ph * 0.5)
        for j in (0, 180):
            d.arc([c - 62, c - 62, c + 62, c + 62], a0 + j, a0 + j + 140, fill=N if j else O, width=13)
            a = math.radians(a0 + j + 140); x, y = c + 62 * math.cos(a), c + 62 * math.sin(a); n = a + math.pi / 2
            d.polygon([(x + 18 * math.cos(n), y + 18 * math.sin(n)), (x + 16 * math.cos(a), y + 16 * math.sin(a)), (x - 16 * math.cos(a), y - 16 * math.sin(a))], fill=N if j else O)
    elif kind == "temp":  # 온도: 막대가 오르내림
        for i, col_ in enumerate((O, B)):
            x = c - 34 + i * 68; hgt = 30 + 60 * (0.5 + 0.5 * math.sin(ph * 0.7 + i * 2))
            d.rounded_rectangle([x - 16, c - 66, x + 16, c + 50], 14, outline=N, width=6); d.rounded_rectangle([x - 8, c + 44 - hgt, x + 8, c + 44], 8, fill=col_)
            d.ellipse([x - 22, c + 36, x + 22, c + 76], fill=col_)
    elif kind == "steam":  # 김이 모락모락
        d.rounded_rectangle([c - 60, c + 20, c + 60, c + 60], 16, fill=N)
        for i in range(3):
            x = c - 34 + i * 34; pts = [(x + 10 * math.sin(ph + yy / 12 + i), c + 10 - yy) for yy in range(0, 80, 6)]
            d.line(pts, fill=O, width=8)
    elif kind == "lock":  # 자물쇠가 잠김
        sh = 16 * (1 - k); d.arc([c - 34, c - 66 - sh, c + 34, c + 2 - sh], 180, 360, fill=N, width=12)
        d.line([c - 34, c - 32 - sh, c - 34, c - 6], fill=N, width=12); d.line([c + 34, c - 32 - sh, c + 34, c - 6], fill=N, width=12)
        d.rounded_rectangle([c - 52, c - 10, c + 52, c + 62], 12, fill=O); d.ellipse([c - 9, c + 12, c + 9, c + 30], fill=N)
    elif kind == "wind":  # 바람을 막는 벽
        for i in range(3):
            x = c - 80 + 70 * ((t * 0.9 + i * 0.33) % 1); y = c - 40 + i * 40; d.line([x - 40, y, min(x, c + 10), y], fill=B, width=9)
        d.rounded_rectangle([c + 14, c - 70, c + 38, c + 70], 10, fill=O)
    elif kind == "compress":  # 양쪽에서 눌러 납작하게
        g = 60 - 26 * (0.5 + 0.5 * math.sin(ph * 0.7)); d.rounded_rectangle([c - 50, c - g / 1.2, c + 50, c + g / 1.2], 14, fill=N)
        for s_ in (-1, 1):
            y = c + s_ * (g / 1.2 + 30); d.polygon([(c - 22, y - s_ * 0), (c + 22, y), (c, y - s_ * -0 + s_ * -26)], fill=O)
    elif kind == "star":  # 소재·좋은 점: 반짝이
        for i, (dx, dy, sz) in enumerate(((0, 0, 58), (-52, -44, 24), (50, 40, 20))):
            z = sz * (0.8 + 0.25 * math.sin(ph + i)); x, y = c + dx, c + dy
            d.polygon([(x, y - z), (x + z * .3, y - z * .3), (x + z, y), (x + z * .3, y + z * .3), (x, y + z), (x - z * .3, y + z * .3), (x - z, y), (x - z * .3, y - z * .3)], fill=O if i == 0 else N)
    else:  # check
        p1, p2, p3 = (c - 50, c), (c - 14, c + 40), (c + 56, c - 40); e = k
        d.line([p1, (p1[0] + (p2[0] - p1[0]) * min(1, e * 2), p1[1] + (p2[1] - p1[1]) * min(1, e * 2))], fill=O, width=18)
        if e > .5: d.line([p2, (p2[0] + (p3[0] - p2[0]) * (e - .5) * 2, p2[1] + (p3[1] - p2[1]) * (e - .5) * 2)], fill=O, width=18)
    return im



class Painter:
    def __init__(self, meta, S, card_path):
        self.m, self.S, self.card_path = meta, S, card_path; self.cache = {}; self.ko = meta["ko"]; self.day = meta["day"]
        self.dated = dated(meta.get("kind"))
        self.shade = self.mk_shade()

    def c(self, k, fn):
        if k not in self.cache: self.cache[k] = fn()
        return self.cache[k]

    @staticmethod
    def mk_shade():
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for y in range(H):
            a = int(120 * (1 - y / 420) ** 1.5) if y < 420 else int(150 * ((y - 1250) / (H - 1250)) ** 1.4) if y > 1250 else 0
            d.line([(0, y), (W, y)], fill=(0, 0, 0, a))
        return im

    def header(self, cv):
        x = 190
        if self.dated: tile = self.c("mtile", lambda: date_tile(self.day, 112, self.ko)); cv.alpha_composite(tile, (44, 92))
        else: x = 60
        t1 = self.c("h1", lambda: tag(self.m["series"], ORANGE, 40)); cv.alpha_composite(t1, (x, 108))
        t2 = self.c("h2", lambda: spr(self.m["handle"], 32, (255, 255, 255)))
        cv.alpha_composite(t2, (x - 16 + 6, 108 + t1.height + 2))

    def host(self, cv, sc, ts):
        lt = self.m.get("see") and not sc.get("end")  # 끝인사는 크게. 형 12/5: 영상이 주인공인 시리즈는 레드덴바·글을 작게, 아래로 (영상 가리지 않게)
        st = self.c(("st", sc["pose"]), lambda: sticker(sc["pose"], 230 if lt else 360))
        if st: pop_in(cv, st, 24, (1420 if lt else 1170) + int(7 * math.sin(ts * 3.4)), ts, 0.0, 0.45)

    # --- 공통 섬네일 틀 (모든 시리즈 같은 자리)
    def title(self, cv, t, sc):
        """공통 섬네일 틀 (형 12/11): 제목 박스는 위쪽 3분의 1, 글씨는 크게 → 아래 3분의 2에 영상이 보임.
        인스타 격자(3:4)는 위아래 240px을 자르므로 박스는 y 290부터. 박스 크기·자리는 모든 시리즈 같음 (key 있으면 한 줄 더)."""
        cv.alpha_composite(self.c("tdim", lambda: Image.new("RGBA", (W, H), (20, 14, 10, 40))))
        # 12/11 형: 박스는 아래쪽 3분의 1. 아래 끝 y 1580 = 격자(3:4, y 240~1680) 안 + 릴스 캡션(아래 ~320px) 위.
        # 폭 920, 왼쪽 정렬(x 40~960) → 오른쪽 좋아요·댓글 버튼 줄(x 960~) 안 가림
        C = self.c("tcard", self._hook_box if self.m.get("hook") else self._title_box); y0 = 1580 + 40 - C.height
        self._cover_photo(cv, y0); cv.alpha_composite(C, (0, y0))
        st = self.c("tst", lambda: sticker(self.m["pose"], 220))
        if st: cv.alpha_composite(st, (40 + 920 - st.width + 10, y0 + 40 - st.height + 60 + int(5 * math.sin(t * 3.2))))

    title_top = title

    def yt_cover(self, cv):
        """유튜브 쇼츠 섬네일 (형 12/12): 인스타 표지와 같은 자리·크기의 제목 박스, 날짜 아이콘 없이 주제 제목 두 줄."""
        C = self._hook_box() if self.m.get("hook") else self._yt_box(); y0 = 1580 + 40 - C.height
        self._cover_photo(cv, y0); cv.alpha_composite(C, (0, y0))
        st = sticker(self.m["pose"], 220)
        if st: cv.alpha_composite(st, (40 + 920 - st.width + 10, y0 + 40 - st.height + 60))

    def _yt_box(self):
        """윗줄(남색) + 큰 아랫줄(주황), 가운데 정렬. 아랫줄은 한 줄/두 줄 중 글씨가 더 큰 쪽 (형: 글씨는 크게). 박스는 인스타 표지와 같은 920x520."""
        l1, l2 = self.m["yt"]["thumb"]; Wb, Hb = 920, 520; mw = Wb - 120; gap = 26
        lay = [[l2]]
        ws = l2.split()
        if len(ws) > 1:
            cut = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(" ".join(ws[k:]))))
            lay.append([" ".join(ws[:cut]), " ".join(ws[cut:])])

        def build(lines, cap):
            sz = min([cap] + [_max_size(x, mw, cap) for x in lines])
            while True:
                b = [spr(x, sz, ORANGE, big=True) for x in lines]
                a = spr(l1, min(108, max(60, int(sz * .7)), _max_size(l1, mw, 108)), NAVY, big=True)
                rows = [a] + b; hh = sum(x.height for x in rows) - gap * (len(rows) - 1) - 24
                if hh <= Hb - 70 or sz <= 60: return sz, rows, hh
                sz -= 6
        if HANGUL.search(l2):  # 한글은 두 글자짜리가 혼자 떨어지면 어색함("분홍색인 / 이유") → 그럴 땐 한 줄
            lay = [L for L in lay if len(L) == 1 or min(len(x.replace(" ", "")) for x in L) >= 3]
        res = [build(L, 196 if len(L) == 1 else 180) for L in lay]
        best = max(res, key=lambda r: r[0])
        _, rows, hh = best
        C = card(Wb, Hb, 54, CREAM); y = 40 + (Hb - hh) // 2 - 16
        for x in rows: C.alpha_composite(x, (40 + (Wb - x.width) // 2, y)); y += x.height - gap
        return C

    def _cover_photo(self, cv, y0):
        """형 12/27: 덴바 픽템 첫 화면 = 제품 사진(쿠팡 대표 사진)을 질문 박스 바로 위에."""
        p = self.m.get("cover_photo")
        if not p or not os.path.exists(p): return
        try:
            P = self._photo_box(("cvp", p), p, 700); cv.alpha_composite(P, ((W - P.width) // 2, max(250, y0 + 40 - P.height + 16)))
        except Exception as e: print("첫 화면 제품 사진 건너뜀:", e)

    def _hook_box(self):
        """형 12/27 '이렇게 바꿔': 시리즈 제목은 위에 작은 남색 이름표, 가운데 큰 글씨 = 질문 한 줄(길면 두 줄: 남색 → 주황).
        자리·폭은 예전 제목 박스와 같음(아래 끝 y 1580, 폭 920) → 표지 검사·인스타 격자 그대로. 날짜 아이콘 없음."""
        h = self.m["hook"]; Wb = 920; mw = Wb - 100; key = self.m.get("key")
        tg = fit_tag(self.m["series"], 44, mw)
        # 형 12/27 '글자가 너무 작지않아?': 격자에서도 읽히게 — 여백 줄이고 최대 세 줄까지 나눠 가장 크게 (위 줄 남색, 마지막 줄 주황)
        ws = h.split(); CAP = 200; best = {}
        for n in range(1, min(4, len(ws)) + 1):  # 형 12/27 '폰트를 키우면될듯': 네 줄까지
            for cuts in itertools.combinations(range(1, len(ws)), n - 1):
                ix = (0,) + cuts + (len(ws),)
                ls = [" ".join(ws[ix[i]:ix[i + 1]]) for i in range(n)]
                sz = min([CAP] + [_max_size(l, mw, CAP) for l in ls])
                if sz > best.get(n, (0, None))[0]: best[n] = (sz, ls)
        top = max(v[0] for v in best.values())
        n = min(k for k, v in best.items() if v[0] >= top * 0.95)  # 거의 같은 크기면 줄 수 적게
        sz, ls = best[n]
        rows = [spr(l, sz, ORANGE if i == len(ls) - 1 else NAVY, big=True) for i, l in enumerate(ls)]
        gap = 20
        th = sum(r.height - gap for r in rows) + gap
        Hb = max(470, 46 + tg.height + 4 + th + 34 + (120 if key else 0))
        C = card(Wb, Hb, 54, title_fill(self.day)); y = 40 + 46
        C.alpha_composite(tg, (40 + 50, y)); y += tg.height + 4
        if not key: y += max(0, (Hb - 46 - tg.height - 4 - th - 40) // 2)
        for r in rows: C.alpha_composite(r, (40 + 50 - 16, y)); y += r.height - gap
        if key:
            lab = spr(key[0], 66, NAVY, "Black"); pp = pct_pill(key[1], 66)
            x = 40 + (Wb - (lab.width - 32 + 20 + pp.width)) // 2; yk = 40 + Hb - 40 - pp.height
            C.alpha_composite(lab, (x - 16, yk - 16 + (pp.height - lab.height + 32) // 2)); C.alpha_composite(pp, (x + lab.width - 32 + 20, yk))
        return C

    def _title_box(self):
        key = self.m.get("key"); Wb, Hb = 920, 520 + (110 if key else 0); C = card(Wb, Hb, 54, title_fill(self.day))
        tile = date_tile(self.day, 210, self.ko) if self.dated else None  # 형 12/20: 날짜 필요 없는 시리즈는 아이콘 없이 제목 크게
        x0 = 40 + 36 + tile.width + 10 if tile else 40 + 70; mw = Wb - (x0 - 40) - 40 - (0 if tile else 30)
        l1, l2 = self.m["title"]
        a = fit_spr(l1, 150, mw, fill=NAVY, big=True); b = fit_spr(l2, 200, mw, fill=ORANGE, big=True)
        sub = fit_spr(self.m["sub"], 46, mw, fill=SOFT)
        hh = a.height - 30 + b.height - 30 + sub.height - 8; y = 40 + (520 - hh) // 2 - 6
        if tile: C.alpha_composite(tile, (40 + 36, 40 + (520 - tile.height) // 2 - 30))
        C.alpha_composite(a, (x0, y)); y += a.height - 30; C.alpha_composite(b, (x0, y)); y += b.height - 30; C.alpha_composite(sub, (x0 + 4, y + 12))
        if key:  # 그날 핵심 숫자 (코스피 +1.2% 등) — 박스 아래 줄 가운데
            lab = spr(key[0], 66, NAVY, "Black"); pp = pct_pill(key[1], 66)
            x = 40 + (Wb - (lab.width - 32 + 20 + pp.width)) // 2; yk = 40 + 520 - 10
            C.alpha_composite(lab, (x - 16, yk - 16 + (pp.height - lab.height + 32) // 2)); C.alpha_composite(pp, (x + lab.width - 32 + 20, yk))
        return C

    def big(self, cv, t, sc):
        q = sc["data"]; C = self.c(("bc", sc["i"]), lambda: card(920, 580)); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c(("bl", sc["i"]), lambda: tag(sc["label"], NAVY, 44)); pop_in(cv, lab, 110, 380, t, 0.2)
        k = ease((t - 0.3) / 0.9); val = q["prev"] + (q["last"] - q["prev"]) * k
        dp = 0 if q["last"] >= 100000 else 3 if q.get("kind") == "bp" else 2
        num = fit_spr(f"{val:,.{dp}f}" + ("%" if q.get("kind") == "bp" else ""), 150, 800, fill=NAVY, big=True); put(cv, num, 100, 470, t, 0.25, 0.3, 20)
        pp = self.c(("bp", sc["i"]), lambda: chg_pill(q, 70)); pop_in(cv, pp, 110, 650, t, 0.7)
        if sc.get("extra"):
            ex = self.c(("bx", sc["i"]), lambda: fit_spr(sc["extra"], 46, 760 - pp.width, fill=SOFT)); put(cv, ex, 110 + pp.width + 24 - 16, 660, t, 0.8, 0.3, 20)
        if t > 0.9 and q.get("spark"): cv.alpha_composite(spark_img(q["spark"], 820, 150, q.get("bp", q["pct"]), ease((t - 0.9) / 1.0)), (90, 760))

    def pair(self, cv, t, sc):
        for i, (lab_t, q) in enumerate(sc["data"]):
            y = 320 + i * 330; dl = 0.05 + i * 0.35
            C = self.c("pc", lambda: card(920, 290)); pop_in(cv, C, 0, y - 40, t, dl)
            if t < dl + 0.15: continue
            lab = self.c(("pl", sc["i"], i), lambda: tag(lab_t, NAVY if i == 0 else ORANGE, 38)); pop_in(cv, lab, 100, y + 40, t, dl + 0.15)
            dp = 0 if q["last"] >= 10000 else 3 if q.get("kind") == "bp" else 2
            num = self.c(("pn", sc["i"], i), lambda: fit_spr(f"{q['last']:,.{dp}f}" + ("%" if q.get("kind") == "bp" else ""), 104, 470, fill=NAVY, big=True)); put(cv, num, 92, y + 110, t, dl + 0.2, 0.3, 20)
            pp = self.c(("pp", sc["i"], i), lambda: chg_pill(q, 54)); pop_in(cv, pp, 590, y + 46, t, dl + 0.45)
            if t > dl + 0.5 and q.get("spark"): cv.alpha_composite(spark_img(q["spark"], 330, 150, q.get("bp", q["pct"]), ease((t - dl - 0.5) / 0.9), line=6), (580, y + 125))

    def rows(self, cv, t, sc):
        """이름 + 값(색) + 막대. data = [(이름, 표시값, 부호값)]"""
        rows = sc["data"]; C = self.c(("rc", sc["i"]), lambda: card(920, 150 + 112 * len(rows))); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c(("rl", sc["i"]), lambda: tag(sc["label"], NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        mx = max(abs(v) for _, _, v in rows) or 1
        for i, (nm_t, val_t, v) in enumerate(rows):
            y = 470 + i * 112; dl = 0.3 + i * 0.12
            nm = self.c(("rn", sc["i"], i), lambda: fit_spr(nm_t, 46, 520, fill=NAVY)); put(cv, nm, 100 - 16, y - 16, t, dl, 0.3, 20)
            pv = self.c(("rv", sc["i"], i), lambda: spr(val_t, 50, col(v), "Black")); put(cv, pv, 940 - pv.width + 16, y - 16, t, dl, 0.3, 20)
            bw = int(540 * abs(v) / mx * ease((t - dl - 0.1) / 0.6))
            if bw > 2: ImageDraw.Draw(cv).rounded_rectangle([100, y + 64, 100 + bw, y + 82], 9, fill=col(v) + (255,))

    def agenda(self, cv, t, sc):
        """일정표: data = [(언제, 무엇)]"""
        if self.m.get("see") and not sc.get("_in"):  # 형 12/6: 영상 가리지 않게 78%로 줄여 위쪽에
            L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); self.agenda(L, t, dict(sc, _in=True))
            L = L.crop((0, 260, W, min(H, 300 + 150 + 118 * len(sc["data"]) + 40)))
            L = L.resize((int(L.width * .78), int(L.height * .78)), Image.LANCZOS); cv.alpha_composite(L, (2, 240)); return
        rows = sc["data"]; C = self.c(("ac", sc["i"]), lambda: card(920, 150 + 118 * len(rows))); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c(("al", sc["i"]), lambda: tag(sc["label"], NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        for i, (when, what) in enumerate(rows):
            y = 475 + i * 118; dl = 0.3 + i * 0.15
            w = self.c(("aw", sc["i"], i), lambda: tag(when, ORANGE if i == 0 else BLUE, 34)); pop_in(cv, w, 100, y, t, dl)
            n = self.c(("an", sc["i"], i), lambda: _fit2(what, 46, 880 - 130 - w.width)); put(cv, n, 100 + w.width + 14, y - 8 - max(0, n.height - 90) // 2, t, dl + 0.05, 0.3, 16)

    # --- 취미 시리즈 (아기 동물·넷플릭스·책·여행·좋은 뉴스 등)
    def nametag(self, cv, t, sc):
        """말 없이 영상만: 아래쪽에 작은 이름표 하나."""
        tg = self.c(("nt", sc["i"]), lambda: tag(ko_clean(sc["name"]), ORANGE, 46)); pop_in(cv, tg, 60, 1560, t, 0.15)

    def bare(self, cv, t, sc):
        """영상이 주인공: 위 헤더·레드덴바·말풍선만."""
        if sc.get("share"): self.share(cv, t)

    def hook(self, cv, t, sc):
        """12/12 시안: 첫 0초부터 동물 영상 화면 가득. 날짜 아이콘+시리즈 제목은 왼쪽 위에 작게, 1초 뒤 사라짐 (영상 안 가리게)."""
        hold = 2.0 if self.m.get("hook") else 1.0   # 형 12/27: 질문 한 줄이 있으면 2초 (첫 화면 2초 규칙)
        a = 1.0 if t < hold else max(0.0, 1 - (t - hold) / 0.3)
        if a <= 0: return
        def mk():
            L = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
            x = 168
            if self.dated: tile = date_tile(self.day, 100, self.ko); L.alpha_composite(tile, (44, 96))
            else: x = 60
            t1 = tag(self.m["series"], ORANGE, 40); L.alpha_composite(t1, (x, 104))
            t2 = spr(self.m["sub"], 32, (255, 255, 255)); L.alpha_composite(t2, (x - 16 + 8, 104 + t1.height + 2))
            if self.m.get("hook"):
                L2 = Image.new("RGBA", (W, 520), (0, 0, 0, 0)); L2.alpha_composite(L, (0, 0))
                hq = fit_tag(self.m["hook"], 64, W - 120, ORANGE); L2.alpha_composite(hq, (60, 104 + t1.height + 70)); return L2
            return L
        L = self.c("hookL", mk); cv.alpha_composite(L if a >= 1 else with_alpha(L, a), (0, 0))

    def share(self, cv, t):
        """끝 장면 위쪽 작은 알약: 친구에게 보내기 (팔로우·영업 멘트 X, 공유만)."""
        def mk():
            txt = "이 영상 보면 웃을 친구에게 보내기" if self.ko else "Send this to someone who needs a smile"
            p = tag(txt, (255, 255, 255), 38, fg=NAVY); ic = 74
            im = Image.new("RGBA", (p.width + ic + 14, max(p.height, ic)), (0, 0, 0, 0))
            d = ImageDraw.Draw(im); d.ellipse([0, (im.height - ic) // 2, ic, (im.height + ic) // 2], fill=ORANGE + (255,))
            cx, cy, r = ic // 2, im.height // 2, ic * .3   # 종이비행기
            d.polygon([(cx - r, cy - r * .15), (cx + r, cy - r * .9), (cx + r * .35, cy + r)], fill=(255, 255, 255, 255))
            d.polygon([(cx - r * .05, cy + r * .1), (cx + r, cy - r * .9), (cx + r * .1, cy + r * .55)], fill=(255, 214, 190, 255))
            im.alpha_composite(p, (ic + 14, (im.height - p.height) // 2)); return im
        pl = self.c("share", mk); pop_in(cv, pl, center_x(pl), 250, t, 0.5, 0.45)

    def spot(self, cv, t, sc):
        """위쪽 작은 이름표: 배지 + 큰 이름 (+ 한 줄). 영상·사진이 잘 보이게 작게."""
        def mk():
            nm = fit_spr(ko_clean(sc["name"]), 104 if len(sc["name"]) <= 12 else 80, 820, fill=NAVY, big=not self.ko)
            ln = [spr(ko_clean(x), 42, SOFT) for x in wrap(sc.get("line") or "", 42, 820)[:2]]
            h = 150 + nm.height - 12 + sum(l.height - 22 for l in ln) + 30
            C = card(920, h); C.alpha_composite(tag(ko_clean(sc["badge"]), sc.get("badge_bg", ORANGE), 38), (100, 70))
            y = 140; C.alpha_composite(nm, (84, y)); y += nm.height - 12
            for l in ln: C.alpha_composite(l, (84, y)); y += l.height - 22
            return C
        if self.m.get("see"):
            C = self.c(("sps", sc["i"]), lambda: (lambda c: c.resize((int(c.width * .7), int(c.height * .7)), Image.LANCZOS))(mk())); pop_in(cv, C, 40, 230, t, 0.05)
        else:
            C = self.c(("sp", sc["i"]), mk); pop_in(cv, C, 0, 250, t, 0.05)

    def bookcover(self, cv, t, sc):
        """형 12/6 '진짜 자료': 실제 책 표지를 크게 (영상 위에 살짝 떠 있는 느낌) + 배지·제목·출처."""
        def mk():
            im = Image.open(sc["cover"]).convert("RGB"); h = 760; w = int(im.width * h / im.height)
            if w > 600: w = 600; h = int(im.height * w / im.width)
            im = im.resize((w, h), Image.LANCZOS)
            out = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0)); sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle([40, 52, 40 + w, 52 + h], 10, fill=(0, 0, 0, 150)); sh = sh.filter(ImageFilter.GaussianBlur(18))
            out.alpha_composite(sh); m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 8, fill=255)
            out.paste(im, (40, 40), m); return out
        C = self.c(("bk", sc["i"]), mk)
        k = 1 + 0.025 * min(1, max(0, t - 0.4) / 3)  # 아주 천천히 다가옴
        S2 = C if t < 0.4 else C.resize((int(C.width * k), int(C.height * k)), Image.LANCZOS)
        pop_in(cv, S2, (W - S2.width) // 2, 270 - (S2.height - C.height) // 2 + int(6 * math.sin(t * 2.2)), t, 0.05, 0.5)
        if t < 0.4: return
        bd = self.c(("bkb", sc["i"]), lambda: tag(ko_clean(sc["badge"]), ORANGE, 38)); pop_in(cv, bd, center_x(bd), 270 + C.height - 30, t, 0.35)
        cr = self.c(("bkc", sc["i"]), lambda: spr(sc["credit"], 26, (255, 255, 255), "Bold")); put(cv, cr, (W - cr.width) // 2, 270 + C.height - 30 + bd.height - 4, t, 0.6, 0.3, 10)

    def _photo_box(self, key, path, size):
        """덴바 픽템: 쿠팡 대표 사진을 흰 둥근 상자에 (그림이 설명을 끈다, 형 12/26)."""
        def mk():
            im = Image.open(path).convert("RGB"); im.thumbnail((size - 40, size - 40), Image.LANCZOS)
            out = Image.new("RGBA", (size + 60, size + 60), (0, 0, 0, 0)); sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle([30, 40, 30 + size, 40 + size], 36, fill=(0, 0, 0, 120)); out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
            ImageDraw.Draw(out).rounded_rectangle([30, 30, 30 + size, 30 + size], 36, fill=(255, 255, 255, 255))
            out.paste(im, (30 + (size - im.width) // 2, 30 + (size - im.height) // 2)); return out
        return self.c(key, mk)

    def feat(self, cv, t, sc):
        """덴바 픽템 특징 하나: 위에 제품 사진, 아래 카드에 '특징 n' 라벨 + 큰 한마디(주황 밑줄) + 짧은 한 줄."""
        P = self._photo_box(("fp", sc["pimg"]), sc["pimg"], 470); pop_in(cv, P, (W - P.width) // 2, 250 + int(5 * math.sin(t * 2)), t, 0.02, 0.3)
        def mk():
            f = 86 if len(sc["cap"]) <= 9 else 72
            mw = 560 if sc.get("icon") else 800   # 오른쪽에 움직이는 그림 자리
            if sc.get("icon") and len(sc["cap"]) > 7: f = 68
            ls = [spr(l, f, NAVY) for l in wrap(ko_clean(sc["cap"]), f, mw)[:2]]
            sub = []   # 형 12/23 글 최소화: 설명 문장은 말풍선(목소리)으로만, 카드엔 큰 한마디 + 밑줄
            C = card(920, 150 + sum(x.height - 26 for x in ls) + 30 + sum(x.height - 20 for x in sub) + (40 if sub else 10))
            C.alpha_composite(tag(ko_clean(sc["label"]), ORANGE, 38), (100, 60)); y = 140
            for x in ls: C.alpha_composite(x, (84, y)); y += x.height - 26
            ImageDraw.Draw(C).rounded_rectangle([100, y + 2, 100 + min(720, max(x.width for x in ls) - 32), y + 14], 6, fill=ORANGE + (255,)); y += 30
            for x in sub: C.alpha_composite(x, (84, y)); y += x.height - 20
            return C
        C = self.c(("ft", sc["i"]), mk); pop_in(cv, C, 0, 800, t, 0.18)
        if sc.get("icon") and t > 0.25:   # 형 12/26 "1·2 넣어": 특징을 직접 그린 그림·화살표로 움직여 보여줌
            ic = fx_icon(sc["icon"], t - 0.25); cv.alpha_composite(ic, (W - 80 - ic.width - 20, 800 + max(20, (C.height - ic.height) // 2)))

    def vs(self, cv, t, sc):
        """덴바 픽템 '뭐가 달라서 좋은지': 보통은(회색) → 이건(주황 밑줄) 두 줄 비교."""
        P = self._photo_box(("fp", sc["pimg"]), sc["pimg"], 380); pop_in(cv, P, (W - P.width) // 2, 250, t, 0.02, 0.3)
        def row(lab, txt, bg, fg, ul):
            tg = tag(lab, bg, 36); ls = [spr(l, 50, fg) for l in wrap(ko_clean(txt), 50, 780)[:2]]
            h = tg.height + 8 + sum(x.height - 22 for x in ls) + (20 if ul else 0)
            R = Image.new("RGBA", (920, h), (0, 0, 0, 0)); R.alpha_composite(tg, (100, 0)); y = tg.height + 4
            for x in ls: R.alpha_composite(x, (84, y)); y += x.height - 22
            if ul: ImageDraw.Draw(R).rounded_rectangle([100, y + 2, 100 + min(720, max(x.width for x in ls) - 32), y + 12], 5, fill=ORANGE + (255,))
            return R
        A = self.c(("va", sc["i"]), lambda: row(sc["base_lab"], sc["base"], (150, 156, 170), SOFT, False))
        B = self.c(("vb", sc["i"]), lambda: row(sc["this_lab"], re.sub(r"^이건\s*", "", sc["this"]), ORANGE, NAVY, True))
        C = self.c(("vc", sc["i"]), lambda: (lambda c: (c.alpha_composite(tag(ko_clean(sc["label"]), NAVY, 40), (100, 50)), c)[1])(card(920, 150 + A.height + 40 + B.height + 40)))
        y0 = 700; pop_in(cv, C, 0, y0, t, 0.12)
        if t < 0.3: return
        put(cv, A, 0, y0 + 140, t, 0.3, 0.3, 16)
        put(cv, B, 0, y0 + 140 + A.height + 40, t, 1.1, 0.35, 20)

    def text(self, cv, t, sc):
        """라벨 + 짧은 글(최대 5줄)."""
        if sc.get("cap"):   # 형 12/23 "휙휙 넘기니 그림·영상으로 사로잡고 글 최소화": 라벨 + 큰 글씨 한마디만, 나머지는 목소리로
            def mk_cap():
                f = 92 if len(sc["cap"]) <= 10 else 76
                ls = wrap(ko_clean(sc["cap"]), f, 800)[:2]; sp = [spr(l, f, NAVY, big=not self.ko) for l in ls]
                # 형 12/23 "설명이 음성에만 있고 볼 게 없어": 큰 한마디 밑에 본문 첫 문장을 한 줄 더 (주황 밑줄로 눈에 띄게)
                first = re.split(r"(?<=[.!?。])\s+|(?<=요\.)\s*", str(sc.get("body") or "").replace("\n", " ").strip())[0]
                sub = [spr(l, 44, SOFT) for l in wrap(ko_clean(first), 44, 780)[:2]] if first and first != sc["cap"] else []
                C = card(920, 170 + sum(x.height - 26 for x in sp) + (24 + sum(x.height - 20 for x in sub) if sub else 0) + 30)
                C.alpha_composite(tag(ko_clean(sc["label"]), sc.get("label_bg", NAVY), 38), (100, 70)); y = 160
                for x in sp: C.alpha_composite(x, (84, y)); y += x.height - 26
                if sub:
                    ImageDraw.Draw(C).rounded_rectangle([100, y + 2, 100 + min(560, sp[-1].width), y + 12], 5, fill=ORANGE + (255,)); y += 24
                    for x in sub: C.alpha_composite(x, (84, y)); y += x.height - 20
                return C
            C = self.c(("txc", sc["i"]), mk_cap); pop_in(cv, C, 0, 280, t, 0.05); return
        def mk():
            f = 54 if len(sc["body"]) < 70 else 46; ls = [l for para in str(sc["body"]).split("\n") for l in wrap(ko_clean(para), f, 780)][:7 if self.m.get("see") else 5]  # 줄바꿈(\n) = 항목 나누기 (AI 핵심 3가지)
            sp = [spr(l, f, NAVY) for l in ls]; h = 170 + sum(x.height - 26 for x in sp) + 40
            if sc.get("by"): h += 60
            C = card(920, h); C.alpha_composite(tag(ko_clean(sc["label"]), sc.get("label_bg", NAVY), 38), (100, 70)); y = 160
            for x in sp: C.alpha_composite(x, (84, y)); y += x.height - 26
            if sc.get("by"): C.alpha_composite(spr(ko_clean(sc["by"]), 36, SOFT), (84, y + 6))
            return C
        if self.m.get("see"):  # 형 12/6: 영상 중요한 시리즈는 글 카드도 작게 위로 (가운데 영상 보이게)
            C = self.c(("txs", sc["i"]), lambda: (lambda c: c.resize((int(c.width * .78), int(c.height * .78)), Image.LANCZOS))(mk())); pop_in(cv, C, 40, 240, t, 0.05); return
        C = self.c(("tx", sc["i"]), mk); pop_in(cv, C, 0, 280, t, 0.05)

    def dram(self, cv, t, sc):
        """D램 현물가: 값 + 1주 변동 + 큰 차트 (형: 반도체 현물가는 꼭 차트)."""
        q = sc["data"]; C = self.c("dc", lambda: card(920, 720)); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c("dl", lambda: tag(sc["label"], NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        val = self.c("dv", lambda: spr(f"${q['last']:.2f}", 130, NAVY, big=True)); put(cv, val, 84, 450, t, 0.3, 0.3, 20)
        pv = q.get("w1") if q.get("w1") is not None else q["pct"]
        pp = self.c("dp", lambda: pct_pill(pv, 56)); pop_in(cv, pp, 600, 478, t, 0.5)
        wk = self.c("dw", lambda: spr(sc["week"], 34, SOFT)); put(cv, wk, 600 - 16, 556, t, 0.6, 0.3, 10)
        if t > 0.7 and q.get("spark"): cv.alpha_composite(spark_img(q["spark"], 820, 330, pv, ease((t - 0.7) / 1.2)), (90, 630))
        rng = self.c("dr", lambda: spr(sc.get("span", ""), 30, SOFT)); put(cv, rng, 84, 950, t, 0.9, 0.3, 10)

    def gpu(self, cv, t, sc):
        """GPU 임대료: 시작=100 한 차트 + 종류별 시간당 값 (원래 카드 차트처럼)."""
        G = sc["data"]; C = self.c("gc", lambda: card(920, 640 + 70 * len(G))); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c("gl", lambda: tag(sc["label"], NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        ser = [(g["name"], g.get("spark") or [], GPU_COL[i % 4]) for i, g in enumerate(G)]
        if t > 0.3: cv.alpha_composite(multi_chart(ser, 820, 330, ease((t - 0.3) / 1.2)), (90, 450))
        rng = self.c("gr", lambda: spr(sc.get("span", ""), 30, SOFT)); put(cv, rng, 84, 790, t, 0.5, 0.3, 10)
        for i, g in enumerate(G):
            y = 850 + i * 70; dl = 0.6 + i * 0.12
            ImageDraw.Draw(cv).rounded_rectangle([100, y + 22, 128, y + 50], 8, fill=GPU_COL[i % 4] + (255,)) if t > dl else None
            nm = self.c(("gn", i), lambda: spr(f"{g['name']}  {sc['per_hour'].format(g['last'])}", 44, NAVY)); put(cv, nm, 130, y, t, dl, 0.3, 20)
            pv = self.c(("gp", i), lambda: spr(f"{g['pct']:+.2f}%", 44, col(g["pct"]), "Black")); put(cv, pv, 940 - pv.width + 16, y, t, dl, 0.3, 20)

    def topic(self, cv, t, sc):
        """핵심 뉴스 한 꼭지: 번호 + 굵은 제목 + 내용 2~3줄 + 출처."""
        def mk():
            hd = [spr(ko_clean(x), 62, NAVY, "Black") for x in wrap(ko_clean(sc["head"]), 62, 780)[:2]]
            bd = [spr(ko_clean(x), 44, (70, 74, 90)) for x in wrap(ko_clean(sc.get("body") or ""), 44, 780)[:4]]
            h = 160 + sum(x.height - 22 for x in hd) + 16 + sum(x.height - 22 for x in bd) + 70
            C = card(920, h); C.alpha_composite(tag(sc["label"], ORANGE, 36), (100, 70)); y = 150
            for x in hd: C.alpha_composite(x, (84, y)); y += x.height - 22
            y += 16
            for x in bd: C.alpha_composite(x, (84, y)); y += x.height - 22
            if sc.get("src"): C.alpha_composite(spr(ko_clean(sc["src"]), 28, SOFT, "Bold"), (84, y + 4))
            return C
        C = self.c(("tp", sc["i"]), mk); pop_in(cv, C, 0, 280, t, 0.05)

    def duo(self, cv, t, sc):
        """두 지수를 한 장에: 왼쪽 4:3 차트, 오른쪽 이름·값·등락 (형 12/5: 코스피·코스닥 한 장, 그래프 4:3)."""
        for i, (lab_t, q) in enumerate(sc["data"]):
            y = 270 + i * 450; dl = 0.05 + i * 0.35
            C = self.c(("dc", i), lambda: card(920, 430)); pop_in(cv, C, 0, y - 40, t, dl)
            if t < dl + 0.15: continue
            if t > dl + 0.3 and q.get("spark"): cv.alpha_composite(spark_img(q["spark"], 480, 360, q["pct"], ease((t - dl - 0.3) / 1.0), line=6), (80, y + 15))
            lab = self.c(("dl", i), lambda: tag(lab_t, NAVY if i == 0 else ORANGE, 40)); pop_in(cv, lab, 590, y + 40, t, dl + 0.15)
            dp = 0 if q["last"] >= 100000 else 2
            num = self.c(("dn", i), lambda: fit_spr(f"{q['last']:,.{dp}f}", 84, 360, fill=NAVY, big=True)); put(cv, num, 576, y + 120, t, dl + 0.2, 0.3, 20)
            pp = self.c(("dp", i), lambda: pct_pill(q["pct"], 56)); pop_in(cv, pp, 590, y + 250, t, dl + 0.45)

    def board(self, cv, t, sc):
        """지표 한 장: 묶음 제목 + (이름, 값, 부호) 줄. 막대 없이 숫자 크게."""
        groups = sc["data"]; n = sum(1 + len(g[1]) for g in groups)
        C = self.c(("bdc", sc["i"]), lambda: card(920, 120 + 84 * n)); pop_in(cv, C, 0, 270, t, 0.05)
        if t < 0.2: return
        y, k = 340, 0
        for gi, (gt, rows) in enumerate(groups):
            g = self.c(("bg", sc["i"], gi), lambda: tag(gt, NAVY, 34)); pop_in(cv, g, 100, y + 10, t, 0.2 + k * 0.05); y += 84; k += 1
            for ri, (nm_t, val_t, v) in enumerate(rows):
                dl = 0.25 + k * 0.06
                nm = self.c(("bn", sc["i"], gi, ri), lambda: fit_spr(nm_t, 46, 460, fill=NAVY)); put(cv, nm, 100 - 16, y - 6, t, dl, 0.3, 20)
                pv = self.c(("bv", sc["i"], gi, ri), lambda: spr(val_t, 50, col(v) if v is not None else NAVY, "Black")); put(cv, pv, 940 - pv.width + 16, y - 10, t, dl, 0.3, 20)
                y += 84; k += 1

    def flows(self, cv, t, sc):
        """누적 순매수처럼 0을 지나는 선 여러 개: 0선 + 선(왼쪽부터) + 이름·마지막 값 (12/10 파생 브리핑)."""
        L = sc["data"]; C = self.c(("fc", sc["i"]), lambda: card(920, 640 + 76 * len(L))); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c(("fl", sc["i"]), lambda: fit_spr(sc["label"], 40, 820, fill=NAVY)); put(cv, lab, 84, 350, t, 0.2, 0.3, 10)
        if t > 0.3:
            w, h = 820, 400; im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            allv = [x for _, v, _, _ in L for x in v] + [0]; lo, hi = min(allv), max(allv); rng = (hi - lo) or 1
            Y = lambda x: 14 + (1 - (x - lo) / rng) * (h - 28)
            d.line([(10, Y(0)), (w - 10, Y(0))], fill=(150, 155, 170, 200), width=3)
            pr = ease((t - 0.3) / 1.3)
            for _, v, c, _ in L:
                if len(v) < 2: continue
                pts = [(i / (len(v) - 1) * (w - 40) + 10, Y(x)) for i, x in enumerate(v)]; pts = pts[:max(2, int(len(pts) * pr))]
                d.line(pts, fill=tuple(c) + (255,), width=7, joint="curve"); x, y = pts[-1]; d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=tuple(c) + (255,))
            cv.alpha_composite(im, (90, 430))
        for i, (nm_t, v, c, val_t) in enumerate(L):
            y = 860 + i * 76; dl = 0.6 + i * 0.12
            if t > dl: ImageDraw.Draw(cv).rounded_rectangle([100, y + 22, 130, y + 52], 8, fill=tuple(c) + (255,))
            nm = self.c(("fn", sc["i"], i), lambda: spr(nm_t, 46, NAVY)); put(cv, nm, 134, y, t, dl, 0.3, 20)
            pv = self.c(("fv", sc["i"], i), lambda: spr(val_t, 48, col(v[-1]), "Black")); put(cv, pv, 940 - pv.width + 16, y - 2, t, dl, 0.3, 20)

    def topics(self, cv, t, sc):
        """주요 뉴스 두 꼭지를 한 장에 (형: 뉴스 비중 있게 2장)."""
        y = 270
        for i, x in enumerate(sc["data"]):
            def mk(x=x):
                hd = [spr(ko_clean(l), 56, NAVY, "Black") for l in wrap(ko_clean(x["head"]), 56, 780)[:2]]
                bd = [spr(ko_clean(l), 42, (70, 74, 90)) for l in wrap(ko_clean(x.get("desc") or x.get("line") or ""), 42, 780)[:3]]
                h = 140 + sum(a.height - 20 for a in hd) + 10 + sum(a.height - 22 for a in bd) + 60
                C = card(920, h); C.alpha_composite(tag(x["label"], ORANGE, 32), (100, 66)); yy = 130
                for a in hd: C.alpha_composite(a, (84, yy)); yy += a.height - 20
                yy += 10
                for a in bd: C.alpha_composite(a, (84, yy)); yy += a.height - 22
                if x.get("src"): C.alpha_composite(spr(ko_clean(x["src"]), 26, SOFT, "Bold"), (84, yy + 2))
                return C
            C = self.c(("tps", sc["i"], i), mk); pop_in(cv, C, 0, y - 40, t, 0.05 + i * 0.5); y += C.height - 50

    def chips(self, cv, t, sc):
        """D램 현물가 + GPU 임대료 (MarketBrief 최우선 칸)."""
        dram, gpu = sc["data"]; C = self.c("cc", lambda: card(920, 330 + 96 * len(gpu))); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c("cl", lambda: tag(sc["label"], NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        if dram:
            nm = self.c("cdn", lambda: spr(sc["dram_label"], 40, SOFT)); put(cv, nm, 84, 450, t, 0.3, 0.3, 20)
            val = self.c("cdv", lambda: spr(f"${dram['last']:.2f}", 110, NAVY, big=True)); put(cv, val, 84, 500, t, 0.35, 0.3, 20)
            pv = dram.get("w1") if dram.get("w1") is not None else dram["pct"]
            pp = self.c("cdp", lambda: pct_pill(pv, 52)); pop_in(cv, pp, 560, 512, t, 0.6)
            wk = self.c("cdw", lambda: spr(sc["week"], 34, SOFT)); put(cv, wk, 560 - 16, 586, t, 0.7, 0.3, 10)
        for i, g in enumerate(gpu):
            y = 660 + i * 96; dl = 0.7 + i * 0.12
            nm = self.c(("cgn", i), lambda: spr(f"{g['name']}  {sc['per_hour'].format(g['last'])}", 46, NAVY)); put(cv, nm, 84, y, t, dl, 0.3, 20)
            pv = self.c(("cgp", i), lambda: spr(f"{g['pct']:+.2f}%", 46, col(g["pct"]), "Black")); put(cv, pv, 940 - pv.width + 16, y, t, dl, 0.3, 20)

    def news(self, cv, t, sc):
        y = 320
        for i, n in enumerate(sc["data"]):
            def mk(n=dict(n, head=ko_clean(n["head"])), big=(i == 0)):
                f = TF(n["head"], 68 if big else 48, "Black" if big else "ExtraBold"); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); lines, cur = [], ""
                for w in n["head"].split():
                    tr = (cur + " " + w).strip()
                    if d0.textlength(tr, font=f) > 780 and cur: lines.append(cur); cur = w
                    else: cur = tr
                lines.append(cur); lh = int(f.size * 1.2); top = 110 if big else 50
                C = card(920, top + lh * len(lines) + 90); d = ImageDraw.Draw(C)
                if big: C.alpha_composite(tag(sc["label"], ORANGE, 36), (100, 80))
                for j, l in enumerate(lines): d.text((100, 40 + top + 20 + j * lh), l, font=f, fill=NAVY)
                src = (n.get("src") or "").upper()
                if src: d.text((100, 40 + top + 30 + len(lines) * lh), src, font=TF(src, 28, "Bold"), fill=SOFT)
                return C
            C = self.c(("nc", sc["i"], i), mk); pop_in(cv, C, 0, y - 40, t, 0.05 + i * 0.45); y += C.height - 50

    def week(self, cv, t, sc):
        """주간 날씨 그림 (형 12/5: 글자 목록 말고 어제~주간을 한눈에). data = brief week 목록."""
        C = self.c(("wkc", sc["i"]), lambda: week_card(sc["data"], self.ko)); pop_in(cv, C, center_x(C), 300, t, 0.05, 0.5)

    def wx(self, cv, t, sc):
        w = sc["data"]; C = self.c("wc", lambda: card(920, 560)); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c("wl", lambda: tag(sc["label"], NAVY, 42)); pop_in(cv, lab, 100, 370, t, 0.2)
        hi = self.c("wh", lambda: spr(f"{w['hi']}°", 250, ORANGE, big=True)); pop_in(cv, hi, 84, 450, t, 0.3, 0.5)
        lo = self.c("wlo", lambda: spr(sc["lo"], 54, SOFT)); put(cv, lo, 560, 520, t, 0.5, 0.3, 20)
        sky = self.c("ws", lambda: tag(w["sky"], BLUE, 50)); pop_in(cv, sky, 576, 620, t, 0.6)
        rn = self.c("wr", lambda: spr(sc["rain"], 46, SOFT)); put(cv, rn, 560, 720, t, 0.7, 0.3, 20)

    # --- YES OR NO? (미국판 월 질문·금 정답, 형 12/6)
    def ask(self, cv, t, sc):
        """질문 카드: 라벨 + 큰 질문 + 지금 값."""
        def mk():
            ls = wrap(sc["body"], 66, 800)[:4]; sp = [spr(l, 66, NAVY, "Black") for l in ls]
            info = spr(sc["info"], 44, SOFT, "Bold") if sc.get("info") else None
            h = 170 + sum(x.height - 26 for x in sp) + (info.height + 10 if info else 0) + 30
            C = card(920, h); C.alpha_composite(tag(sc["label"], sc.get("label_bg", ORANGE), 40), (100, 70)); y = 160
            for x in sp: C.alpha_composite(x, (84, y)); y += x.height - 26
            if info: C.alpha_composite(info, (84, y + 14))
            return C
        C = self.c(("ask", sc["i"]), mk); pop_in(cv, C, 0, 280, t, 0.05)

    def graph(self, cv, t, sc):
        """차트 카드: 라벨 + 큰 값 + 기준선 차트(왼쪽부터 그려짐)."""
        import yesno_render
        c = sc["data"]; C = self.c(("gc", sc["i"]), lambda: card(920, 820)); pop_in(cv, C, 0, 280, t, 0.05)
        if t < 0.2: return
        lab = self.c(("gl", sc["i"]), lambda: tag(sc["label"], NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        big = self.c(("gb", sc["i"]), lambda: fit_spr(sc["big"], 120, 800, fill=NAVY, big=True)); put(cv, big, 84, 440, t, 0.3, 0.3, 20)
        if t > 0.5: cv.alpha_composite(yesno_render.chart(c, 840, 470, ease((t - 0.5) / 1.4), scale=1.2), (80, 600))

    def vote(self, cv, t, sc):
        """YES / NO 큰 버튼 두 개 + '금요일에 정답'."""
        def btn(txt, colr):
            im = Image.new("RGBA", (440, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle([20, 34, 420, 284], 70, fill=tuple(int(v * .72) for v in colr) + (255,))
            d.rounded_rectangle([20, 14, 420, 264], 70, fill=colr + (255,), outline=(255, 255, 255, 255), width=6)
            d.text((220, 139), txt, font=LG(130), fill=(255, 255, 255), anchor="mm"); return im
        for i, (txt, colr) in enumerate((("YES", (30, 170, 105)), ("NO", (226, 70, 56)))):
            b = self.c(("vb", i), lambda: btn(txt, colr)); bob = int(10 * math.sin(t * 5 + i * 1.6)) if t > 1 else 0
            pop_in(cv, b, 90 + i * 470, 420 + bob, t, 0.1 + i * 0.25, 0.5)
        lab = self.c(("vl", sc["i"]), lambda: tag(sc["label"], NAVY, 46)); pop_in(cv, lab, center_x(lab), 790, t, 0.7)

    def reveal(self, cv, t, sc):
        """정답: 차트 카드 위에 YES/NO 도장 '쾅'."""
        self.graph(cv, t, sc)
        if t < sc.get("stamp_at", 1.6): return
        yes = sc["data"].get("yes"); colr = (30, 170, 105) if yes else (226, 70, 56)
        def st():
            f = LG(220); txt = "YES" if yes else "NO"; d0 = ImageDraw.Draw(Image.new("L", (1, 1))); w = int(d0.textlength(txt, font=f)) + 120
            im = Image.new("RGBA", (w + 40, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle([20, 20, w + 20, 310], 50, fill=(255, 255, 255, 235), outline=colr + (255,), width=18)
            d.text((w / 2 + 20, 172), txt, font=f, fill=colr, anchor="mm"); return im.rotate(-8, expand=True, resample=Image.BICUBIC)
        S = self.c(("rs", sc["i"]), st); pop_in(cv, S, center_x(S), 700, t, sc.get("stamp_at", 1.6), 0.35)

    def lastweek(self, cv, t, sc):
        """지난주 동전: 무엇에 걸었나(금화) → 지수 실제 등락(숫자 굴러감 + 그래프) → 적중/빗나감 도장 + 누적 전적."""
        import coin3d
        ko = self.ko; up = sc["up"]; hit = sc["hit"]
        UPC, DNC = ((226, 58, 52), (52, 110, 226)) if ko else ((34, 170, 90), (226, 64, 56))
        C = self.c(("lc", sc["i"]), lambda: card(920, 860)); pop_in(cv, C, 0, 270, t, 0.05)
        if t < 0.2: return
        lab = self.c(("ll", sc["i"]), lambda: tag("지난주 동전" if ko else "LAST WEEK'S COIN", ORANGE, 42)); pop_in(cv, lab, 100, 350, t, 0.2)
        def coin_small():
            f = coin3d.face(("오른다" if up else "내린다") if ko else ("UP" if up else "DOWN"), up, UPC if up else DNC, D=170, ko=ko)
            return f
        cs = self.c(("lcs", sc["i"]), coin_small); pop_in(cv, cs, 96, 430, t, 0.35, .45)
        bet = self.c(("lb", sc["i"]), lambda: fit_spr((f"‘{'오른다' if up else '내린다'}’에 걸었어요" if ko else f"Bet: {'UP' if up else 'DOWN'}"), 66, 600, fill=NAVY, big=not ko))
        put(cv, bet, 290, 470, t, 0.45, 0.3, 20)
        if t < 1.0: return
        il = self.c(("li", sc["i"]), lambda: tag(sc["idx"] if ko else sc["idx"].upper(), NAVY, 40)); pop_in(cv, il, 100, 640, t, 1.0)
        k = ease((t - 1.1) / 1.2); val = sc["entry"] + (sc["exit"] - sc["entry"]) * k
        num = fit_spr(f"{val:,.2f}", 120, 560, fill=NAVY, big=True); put(cv, num, 92, 702, t, 1.1, 0.3, 20)
        frm = self.c(("lf", sc["i"]), lambda: fit_spr((f"{sc['entry']:,.2f}에서" if ko else f"from {sc['entry']:,.2f}"), 38, 400, fill=SOFT)); put(cv, frm, 100, 845, t, 1.2, 0.3, 16)
        if t > 2.2:
            pp = self.c(("lp", sc["i"]), lambda: pct_pill(sc["pct"], 62)); pop_in(cv, pp, 940 - pp.width, 720, t, 2.2)
        path = sc.get("path") or [sc["entry"], sc["exit"]]
        if t > 1.1: cv.alpha_composite(spark_img(path, 820, 150, sc["pct"], ease((t - 1.1) / 1.2)), (90, 895))
        st_at = sc.get("stamp_t", 3.2)
        if t >= st_at:
            colr = ORANGE if hit else (120, 128, 148)
            def stamp():
                txt = ("적중!" if ko else "HIT!") if hit else ("빗나감" if ko else "MISS"); f = JUA(120) if ko else LG(120)
                d0 = ImageDraw.Draw(Image.new("L", (1, 1))); w = int(d0.textlength(txt, font=f)) + 90
                im = Image.new("RGBA", (w + 30, 210), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
                d.rounded_rectangle([15, 15, w + 15, 195], 36, fill=(255, 255, 255, 230), outline=colr + (255,), width=14)
                d.text((w / 2 + 15, 108), txt, font=f, fill=colr, anchor="mm"); return im.rotate(10, expand=True, resample=Image.BICUBIC)
            S2 = self.c(("lst", sc["i"]), stamp); pop_in(cv, S2, 960 - S2.width, 830, t, st_at, .35)
            rec = sc["rec"]
            rl = self.c(("lr", sc["i"]), lambda: tag((f"누적 {rec.get('hit', 0)}승 {rec.get('miss', 0)}패" if ko else f"RECORD {rec.get('hit', 0)}-{rec.get('miss', 0)}"), NAVY, 40))
            pop_in(cv, rl, 940 - rl.width, 1052, t, st_at + .25)

    def flip(self, cv, t, sc):
        """형 12/9: 동전이 진짜 빙글빙글 — 레드덴바 손에서 휙 던져 공중에서 돌고, 떨어져 '쨍' 튀고, 흔들흔들 멈추면 결과 면."""
        import coin3d
        ko = self.ko; up = sc["up"]
        def colors():
            return ((226, 58, 52), (52, 110, 226)) if ko else ((34, 170, 90), (226, 64, 56))
        def mk():
            cu, cd = colors(); wu, wd = ("오른다", "내린다") if ko else ("UP", "DOWN")
            fu = coin3d.face(wu, True, cu, ko=ko); fd = coin3d.face(wd, False, cd, ko=ko)
            return coin3d.Coin(fu, fd) if up else coin3d.Coin(fd, fu)
        C = self.c("coin", mk)
        cv.alpha_composite(self.c("fdim", lambda: Image.new("RGBA", (W, H), (12, 10, 24, 120))))
        T0, TP, TL = sc["toss"], sc["toss"] + .72, sc["toss"] + 1.5          # 던짐·꼭대기·착지
        X0, Y0, XP, YP, XL, YL = 300, 1150, 520, 450, 540, 790
        N, TILT = 6, .75
        if t < T0:   # 손 위에서 살짝 흔들 (곧 던질 준비)
            k = ease(t / .35); x, y, s = X0, Y0 + 30 * (1 - k) - 10 * math.sin(t * 9), .42 * k + .01; th = .35 * math.sin(t * 6); roll = -12; blur = 0
        elif t < TL:
            u = (t - T0) / (TL - T0); x = X0 + (XL - X0) * (1 - (1 - u) ** 1.6)
            y = (Y0 + (YP - Y0) * (1 - (1 - (t - T0) / (TP - T0)) ** 2)) if t < TP else (YP + (YL - YP) * ((t - TP) / (TL - TP)) ** 2)
            s = .42 + .58 * ease(u); th = (2 * math.pi * N + TILT) * (1 - (1 - u) ** 1.35)
            om = (2 * math.pi * N + TILT) * 1.35 * (1 - u) ** .35 / (TL - T0); blur = min(2.6, om * .07); roll = -12 + 22 * u - 10 * math.sin(u * math.pi)
        else:
            tau = t - TL; x, s = XL, 1.0; blur = 0
            y = YL - 95 * abs(math.sin(math.pi * tau / .34)) * math.exp(-3.2 * tau) if tau < 1.0 else YL
            th = TILT * math.exp(-3.6 * tau) * math.cos(10.5 * tau); roll = 10 * math.exp(-3 * tau) * math.cos(7 * tau)
        settled = t - TL > .95
        if settled:  # 빛 퍼짐 (살살 도는 금빛 줄기 + 원광)
            g = ease((t - TL - .95) / .5)
            def rays():
                im = Image.new("RGBA", (1300, 1300), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
                for k in range(16):
                    a = 2 * math.pi * k / 16; b = a + .11
                    d.polygon([(650, 650), (650 + 700 * math.cos(a), 650 + 700 * math.sin(a)), (650 + 700 * math.cos(b), 650 + 700 * math.sin(b))], fill=(255, 232, 140, 100))
                glow = Image.new("RGBA", (1300, 1300), (0, 0, 0, 0)); ImageDraw.Draw(glow).ellipse([330, 330, 970, 970], fill=(255, 214, 110, 150))
                im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(70))); return im.filter(ImageFilter.GaussianBlur(3))
            R = self.c("rays", rays).rotate((t - TL) * 14, resample=Image.BICUBIC)
            R = with_alpha(R, g); cv.alpha_composite(R, (XL - 650, YL + 20 - 650))
        # 바닥 그림자 (높이 떠 있을수록 작고 흐리게)
        hgt = max(0.0, min(1.0, (YL - y) / (YL - YP))) if t >= T0 else 1.0
        if t >= T0:
            sw = int(420 * (1 - .55 * hgt)); sa = int(130 * (1 - .8 * hgt))
            sh = Image.new("RGBA", (sw + 80, 120), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([40, 40, 40 + sw, 80], fill=(0, 0, 0, sa))
            sh = sh.filter(ImageFilter.GaussianBlur(14)); cv.alpha_composite(sh, (XL - sh.width // 2, YL + 300))
        im = C.draw(th, roll, blur)
        if s < .999: im = im.resize((max(2, int(im.width * s)), max(2, int(im.height * s))), Image.BILINEAR)
        cv.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))
        if settled:  # 반짝 별 몇 개 + 결과 글자
            g = (t - TL - .95)
            for k, (dx, dy, ph) in enumerate(((-250, -230, 0), (260, -170, .9), (-210, 230, 1.7), (240, 250, 2.5), (10, -320, 3.3))):
                a = max(0, math.sin(g * 4 + ph)); 
                if a < .05: continue
                r = 18 + 22 * a; d = ImageDraw.Draw(cv); cx, cy = XL + dx, YL + dy
                d.polygon([(cx, cy - r), (cx + r * .25, cy - r * .25), (cx + r, cy), (cx + r * .25, cy + r * .25), (cx, cy + r), (cx - r * .25, cy + r * .25), (cx - r, cy), (cx - r * .25, cy - r * .25)], fill=(255, 246, 200, int(255 * a)))
            cu, cd = colors(); wd = sc["word"]
            lab = self.c("fres", lambda: tag(wd, cu if up else cd, 84)); pop_in(cv, lab, center_x(lab), YL + 305, t, TL + 1.05, .45)

    def outro(self, cv, t, sc):
        cv.alpha_composite(self.c("odim", lambda: Image.new("RGBA", (W, H), (20, 14, 10, 80))))
        cp = sc.get("card") or self.card_path  # 12/10: 카드가 두 장인 시리즈(파생)는 장면마다 다른 카드
        if cp and os.path.exists(cp):
            def mk():
                im = Image.open(cp).convert("RGBA"); k = 1040 / im.width; im = im.resize((1040, int(im.height * k)), Image.LANCZOS)
                if im.height > 1500: k2 = 1500 / im.height; im = im.resize((int(im.width * k2), 1500), Image.LANCZOS)
                m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 26, fill=255); im.putalpha(m)
                o = card(im.width, im.height, 26, (255, 255, 255)); o.alpha_composite(im, (40, 40)); return o
            c = self.c(("oc", cp), mk); pop_in(cv, c, center_x(c), 250, t, 0.05, 0.5)   # 형: 마지막 시트는 화면 가득 (글자가 작아서)
        # 형 12/23: 계정 이름 + "프로필 링크" 안내 (설명란 링크는 안 눌림)
        fl = self.c("of", lambda: tag(self.m["handle"] + ("  |  프로필 링크에서 더 보기" if self.ko else "  |  Links in our profile"), ORANGE, 40)); pop_in(cv, fl, center_x(fl), 130, t, 0.6)

    def frame(self, si, ts):
        sc = self.S[si]; cv = Image.new("RGBA", (W, H), (0, 0, 0, 0)); cv.alpha_composite(self.shade)
        getattr(self, sc["type"])(cv, ts, sc)
        if sc.get("credit") and sc["type"] != "bookcover":  # 실제 사진 출처 (위키미디어 공용 등) — 맨 아래 작게
            cr = self.c(("cr", sc["i"]), lambda: fit_spr("사진: " + sc["credit"] if self.ko else "Photo: " + sc["credit"], 24, 1000, fill=(255, 255, 255), weight="Bold"))
            cv.alpha_composite(cr, ((W - cr.width) // 2, H - 70))
        if sc["type"] not in ("title", "outro"):
            if not self.m.get("clean"): self.header(cv)
            if sc.get("say"):
                self.host(cv, sc, ts); see = self.m.get("see") and not sc.get("end")
                sc["bub"].draw(cv, ts - sc["v0"], 250 if see else 360, 1620 if see else 1400)
        return cv


# ------------------------------------------------------------------ 합치기
def pop_wav(path):
    run("-f", "lavfi", "-i", "aevalsrc='0.6*sin(2*PI*(420+1600*t)*t)*exp(-38*t)':s=44100:d=0.16", "-af", "afade=t=out:st=0.1:d=0.06", path)


def own_clip(src, ss, secs, fx, out):
    """시리즈 영상 → 1080x1920 (주인공 쪽 fx 기준으로 자름). 짧으면 마지막 장면에서 멈춤."""
    vf = (f"scale=-2:{H}:flags=lanczos,crop={W}:{H}:'max(0,min(iw-{W},iw*{fx:.3f}-{W // 2}))':0,fps={FPS},"
          f"eq=saturation=1.06:contrast=1.03,tpad=stop_mode=clone:stop_duration={secs:.2f},format=yuv420p")
    n = duration(src) or 0
    if n and ss > n - 1: ss = ss % max(1.0, n - 1)  # 영상보다 길면 처음부터 다시
    run("-stream_loop", "-1", "-ss", f"{ss:.2f}", "-i", src, "-t", f"{secs:.3f}", "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out)


def own_photo(src, secs, fx, fy, out):
    """사진 → 세로 화면 가득, 아주 느린 확대(흐리게 하지 않음)."""
    n = int(round(secs * FPS))
    vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,"
          f"crop={W * 2}:{H * 2}:'max(0,min(iw-{W * 2},iw*{fx:.3f}-{W}))':'max(0,min(ih-{H * 2},ih*{fy:.3f}-{H}))',"
          f"zoompan=z='1+0.06*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},format=yuv420p")
    run("-loop", "1", "-i", src, "-t", f"{secs:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", out)


def read_time(sc, ko):
    """화면 글을 다 읽을 시간 (형 12/6: 글 읽기 전에 넘어감). 한국어 초당 7자, 영어 초당 14자 + 1.5초."""
    txt = " ".join(str(sc.get(k) or "") for k in ("name", "line", "body", "head", "label", "badge"))
    txt += " ".join(" ".join(map(str, r)) for r in (sc.get("data") or []) if isinstance(r, (list, tuple)))
    n = len(re.sub(r"\s+", "", txt))
    return 0 if not n else min(9.0, 1.5 + n / (7 if ko else 14))


def cover_problem(path):
    """표지(첫 화면)에 밝은 제목 박스가 제자리에 있는지. 문제 없으면 "" (아이보리·연회색 둘 다 통과)."""
    try:
        im = Image.open(path).convert("RGB")
        if im.size != (W, H): return f"크기 {im.size}"
        # 글씨가 절대 안 오는 박스 테두리 안쪽 여백만 본다: 왼쪽 위·왼쪽 아래(x 52~72, 글씨는 x 90부터)·맨 아래 줄.
        #   12/20: 제목이 커져 (100,1450) 자리에 글씨가 옴 → 왼쪽 여백으로. 12/28: 질문 글씨를 네 줄까지 키우자 (100,1520) 자리에도
        #   글씨가 와서 멀쩡한 한국 디저트·요리·AI 표지가 떨어짐 → 글씨가 올 수 있는 자리는 검사하지 않음.
        for box in ((52, 1150, 72, 1330), (52, 1330, 72, 1530), (700, 1568, 880, 1576)):
            px = list(im.crop(box).resize((12, 12)).getdata())
            r, g, b = (sum(p[i] for p in px) / len(px) for i in range(3))
            if min(r, g, b) < 195 or max(r, g, b) - min(r, g, b) > 45:
                return f"제목 박스 없음 {box} 평균색 ({r:.0f},{g:.0f},{b:.0f})"
        return ""
    except Exception as e:
        return f"표지 못 읽음: {e}"


def render(meta, S, card_path, out, cover=None, offline=False, voice="en-US-AnaNeural"):
    ko = meta["ko"]; tmp = tempfile.mkdtemp(prefix="cute-")
    import shorts_video as _sv
    _sv.UP, _sv.DN = ((235, 64, 52), (52, 120, 235)) if ko else ((46, 204, 113), (255, 82, 82))  # 한국: 오르면 빨강·내리면 파랑
    S[:] = [s for s in S if s]; SLOW["on"] = bool(meta.get("see"))
    # 형 12/23 "프로필을 유도해": 마지막 끝인사에 한마디 (영상 설명란 링크는 안 눌려서 프로필 링크 모음으로)
    outs = [s for s in S if s["type"] == "outro"]
    if outs and not meta.get("no_cue"):
        cue = "더 보고 싶으면 프로필 링크를 눌러 보세요!" if ko else "Want more? Tap the link in our profile!"
        o = outs[-1]; o["say"] = (str(o.get("say") or "").rstrip() + " " + cue).strip()
        if o.get("speak"): o["speak"] = o["speak"].rstrip() + " " + cue
    for i, sc in enumerate(S):
        sc["i"] = i
        sc["mp3"], words, vlen = speak(sc, ko, i, tmp, offline, voice)
        sc["v0"] = 0.2; sc["dur"] = round(max(sc.get("min", 2.2), sc["v0"] + vlen + (1.0 if SLOW["on"] else 0.3), read_time(sc, ko) if SLOW["on"] else 0), 2)
        if sc.get("stamp_word") and words:
            hitw = next((w for w in words if sc["stamp_word"].lower() in w[2].lower()), None)
            if hitw: sc["stamp_t"] = round(sc["v0"] + hitw[0], 2)
        sc["bub"] = Bubble(align(sc["say"], words), ko) if sc.get("say") else None; print(f"  {sc['type']}: {sc['dur']:.2f}s  “{sc['say']}”")
    total = sum(s["dur"] for s in S); print(f"총 {total:.1f}초")
    used, parts, first_src, acc0, seen = set(meta.get("used") or ()), [], None, 0.0, []
    _sv.ALLOW = set(meta.get("allow") or ()); _sv.BAN = set(meta.get("ban") or ()); _sv.NEED = set(meta.get("need") or ()); _sv.PEXELS["on"] = bool(meta.get("pexels")); _sv.COLOR["on"] = bool(meta.get("color"))
    for i, sc in enumerate(S):
        part = os.path.join(tmp, f"bg{i}.mp4"); src, sl = None, 0; at = acc0; acc0 += sc["dur"]
        if sc.get("clip") and os.path.exists(sc["clip"]):  # 시리즈 자체 영상(아기 동물 등) — 장면이 바뀌어도 이어서 재생
            try: own_clip(sc["clip"], at if sc.get("cont") else sc.get("ss", 0.0), sc["dur"], sc.get("fx", .5), part); parts.append(part); continue
            except Exception as e: print("  자체 영상 실패:", e)
        if sc.get("photo") and os.path.exists(sc["photo"]):  # 시리즈 사진(책 표지·여행지 등) — 천천히 확대
            try: own_photo(sc["photo"], sc["dur"], sc.get("fx", .5), sc.get("fy", .5), part); parts.append(part); continue
            except Exception as e: print("  사진 실패:", e)
        if sc.get("q") and not offline:
            try: src, sl = pixabay(sc["q"], sc["dur"] + 3, used, tmp, i)
            except Exception as e: print("  배경 실패:", e)
        if not src and sc["type"] == "outro" and first_src: src = first_src; sl = duration(src)
        if not src and seen: src, sl = seen[i % len(seen)]  # 같은 동물 영상이 모자라면 앞 영상 다시 (그라데이션 X)
        if src and (src, sl) not in seen: seen.append((src, sl))
        first_src = first_src or src
        bg_clip(src, sl, sc["dur"], part, i); parts.append(part)
    if meta.get("need_footage") and not seen and not offline: raise RuntimeError("이 동물 영상이 없음 → 기존 릴스로")
    lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    bg = os.path.join(tmp, "bg.mp4"); run("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", bg)
    P = Painter(meta, S, card_path); silent = os.path.join(tmp, "silent.mp4")
    cmd = [ffmpeg(), "-y", "-v", "error", "-i", bg, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-r", str(FPS), silent]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE); starts, acc = [], 0.0
    for sc in S: starts.append(acc); acc += sc["dur"]
    for f in range(int(round(total * FPS))):
        t = f / FPS; si = max(i for i, s0 in enumerate(starts) if s0 <= t + 1e-6)
        pr.stdin.write(P.frame(si, t - starts[si]).tobytes())
    pr.stdin.close(); pr.wait()
    if pr.returncode: raise RuntimeError("ffmpeg overlay 실패")
    run("-i", silent, "-frames:v", "1", "-q:v", "2", cover or out.replace(".mp4", "-cover.jpg"))
    if meta.get("cover_title"):  # 12/12 시안: 영상은 동물부터 시작, 표지(격자·섬네일)는 지금처럼 날짜+시리즈 제목 카드
        f0 = os.path.join(tmp, "f0.png"); run("-ss", "0.6", "-i", bg, "-frames:v", "1", f0)
        cv = Image.open(f0).convert("RGBA"); cv.alpha_composite(P.shade); P.title(cv, 0.6, {})
        cv.convert("RGB").save(cover or out.replace(".mp4", "-cover.jpg"), quality=92)
    if meta.get("yt"):  # 형 12/12: 유튜브 쇼츠 섬네일 = 같은 첫 장면 + 날짜 없는 주제 제목 (…-yt.jpg, reel.upload가 같이 올림)
        try:
            f0 = os.path.join(tmp, "f0yt.png"); run("-ss", "0.6", "-i", bg, "-frames:v", "1", f0)
            cv = Image.open(f0).convert("RGBA"); cv.alpha_composite(P.shade); P.yt_cover(cv)
            yp = (cover or out.replace(".mp4", "-cover.jpg"))[:-4] + "-yt.jpg"; cv.convert("RGB").save(yp, quality=92); print("유튜브 섬네일:", yp, meta["yt"])
        except Exception as e: print("::warning::유튜브 섬네일 실패(인스타 표지로 대신):", e)
    if S and (S[0]["type"] == "title" or meta.get("cover_title")):  # 형 12/7: 게시 전 표지 검사 — 제목 박스가 없으면 실패로 (reel.cute가 한 번 더 만듦)
        bad = cover_problem(cover or out.replace(".mp4", "-cover.jpg"))
        if bad: raise RuntimeError("표지 검사 실패: " + bad)
    pop = os.path.join(tmp, "pop.wav"); pop_wav(pop)
    import bgm as _bgm; mood = meta.get("mood", "light")
    ins, flt, k = [], [], 0
    for i, sc in enumerate(S):
        if sc.get("mp3"):
            ins += ["-i", sc["mp3"]]; ms = int((starts[i] + sc["v0"]) * 1000)
            flt.append(f"[{k + 1}:a]aresample=44100,volume={_bgm.voice_gain(sc['mp3']):.1f}dB,adelay={ms}|{ms},apad[a{k}]"); k += 1
        for off, kind in sc.get("sfx") or ():  # 동전 '핑'·'쨍' 같은 장면 효과음
            import coin3d; w = os.path.join(tmp, f"sfx-{kind}.wav")
            if not os.path.exists(w): coin3d.ping_wav(w, kind)
            ins += ["-i", w]; ms = int((starts[i] + off) * 1000)
            flt.append(f"[{k + 1}:a]volume={sc.get('sfx_gain', 0.55)},adelay={ms}|{ms},apad[a{k}]"); k += 1
        if i > 0 and not meta.get("nopop"):
            ins += ["-i", pop]; ms = int(starts[i] * 1000) + 40
            flt.append(f"[{k + 1}:a]volume=0.35,adelay={ms}|{ms},apad[a{k}]"); k += 1
    music = None
    try:
        _bgm.ensure(); music = os.path.join(tmp, "bgm.wav"); _bgm.render(f"{meta['day']}-{meta['kind']}-cute", total, music, mood)
    except Exception as e: raise RuntimeError(f"배경음악 실패 — 무음 릴스는 만들지 않음 (형 12/7): {e}")
    if music: ins += ["-i", music]; flt.append(f"[{k + 1}:a]volume={_bgm.music_gain(mood):.1f}dB,apad[m]")
    flt += _bgm.duck_mix([f"[a{j}]" for j in range(k)], "[m]" if music else None, total)  # 목소리가 확실히 위, 말할 땐 음악 더 작게
    run("-i", silent, *ins, "-filter_complex", ";".join(flt), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", out)
    shutil.rmtree(tmp, ignore_errors=True)
    _bgm.require_audio(out)
    print("완성:", out, f"{total:.1f}s"); return total


# ------------------------------------------------------------------ 진입점
def make(kind, region, d, out, cover=None, offline=False):
    import cute_scenes
    meta, S = cute_scenes.build(kind, region, d)
    S = [sc for sc in S if sc]  # 12/9: 뉴스가 비면 news_scene이 None → 새 컨셉 릴스 전체가 실패했음
    for sc in S:  # 형 12/5: 첫 섬네일(제목) 장면은 짧게, 인사말 없이. 12/23 "너무 짧아서 주제를 못 읽겠어, 2초면 될까?" → 2초
        if sc["type"] == "title": sc.update(say="", min=2.0)
    card_path = (d.get("cards") or [d.get("card")])[0]
    try:  # 형 12/12: 유튜브는 날짜 대신 주제 제목 (yt_topic.py). 날짜가 필요한 시리즈는 None
        import yt_topic; t = yt_topic.topic(kind, region, yt_topic.ident_from_data(kind, d), meta["day"])
        if t: meta["yt"] = t
    except Exception as e: print("유튜브 주제 제목 실패(무시):", e)
    return render(meta, S, card_path, out, cover, offline)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True); ap.add_argument("--json", required=True); ap.add_argument("--card"); ap.add_argument("--out", required=True)
    ap.add_argument("--offline", action="store_true"); ap.add_argument("--region")
    a = ap.parse_args(); d = json.load(open(a.json, encoding="utf-8"))
    if a.card: d["cards"] = [os.path.abspath(a.card)]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    make(a.kind, a.region or d.get("region", "us"), d, a.out, offline=a.offline)


if __name__ == "__main__":
    main()
