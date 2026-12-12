"""영상형 쇼츠/릴스 시안: 마감 브리프를 '카드 넘기기'가 아니라 진짜 영상처럼 (1080x1920, 20~30초).

- 배경: Pixabay 무료 실사 영상(월가·뉴욕·반도체·LA). 라이선스상 무료·출처 표시 불필요.
- 목소리: edge-tts 무료 AI 음성(영어 = en-US-AvaMultilingualNeural). 단어별 타이밍으로 자막을 맞춘다.
- 화면: 큰 숫자·짧은 자막 위주, 차트는 잠깐. 첫 프레임 = 날짜 아이콘 + 큰 시리즈 제목(격자 섬네일용).
- 음악: bgm.py(직접 작곡, 저작권 없음)를 목소리 밑에 작게.
- 캐릭터는 형의 원본 스티커(assets/poses)만 사용.

  python shorts_video.py --json out/close-us-2026-12-04.json --card out/close-us-2026-12-04.jpg --out shorts/close-us.mp4
  --offline : 인터넷 없이 레이아웃만 시험 (배경=그라데이션, 무음)
"""
import argparse, asyncio, datetime as dt, json, math, os, random, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
UP, DN, FLAT = (46, 204, 113), (255, 82, 82), (200, 205, 215)
ACC = (255, 122, 48)          # 레드덴바 주황
YEL = (255, 214, 64)          # 자막 강조
VOICE = {"us": "en-US-AvaMultilingualNeural", "kr": "ko-KR-SunHiNeural"}
MONT = [os.environ.get("MONTSERRAT", ""), "/tmp/fonts/Montserrat.ttf", os.path.join(ROOT, "fonts", "Montserrat.ttf")]
SECTOR_SAY = {"Tech": "tech", "Health": "health care", "Comm.": "communication stocks", "Discret.": "consumer discretionary", "Staples": "consumer staples",
              "Financials": "financials", "Industrials": "industrials", "Energy": "energy", "Materials": "materials", "Utilities": "utilities", "Real estate": "real estate"}
SECTOR_SHOW = {"Comm.": "Communication", "Discret.": "Discretionary", "Health": "Health care"}


def ffmpeg():
    return shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()


def run(*a):
    subprocess.run([ffmpeg(), "-y", "-v", "error", *a], check=True)


def duration(path):
    err = subprocess.run([ffmpeg(), "-i", path], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


# ------------------------------------------------------------------ 글꼴
_FC = {}


def F(weight, size):
    k = (weight, size)
    if k not in _FC:
        p = next((p for p in MONT if p and os.path.exists(p)), None)
        if p:
            f = ImageFont.truetype(p, size); f.set_variation_by_name(weight)
        else:
            sys.path.insert(0, ROOT); from render import font
            f = font("Black" if weight in ("Black", "ExtraBold") else "Bold", size)
        _FC[k] = f
    return _FC[k]


def fitF(text, weight, size, maxw, mn=30):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    while size > mn and d.textlength(text, font=F(weight, size)) > maxw: size -= 2
    return F(weight, size)


# ------------------------------------------------------------------ 움직임
def ease(t): t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3
def back(t): t = max(0.0, min(1.0, t)); c = 1.6; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def with_alpha(im, a):
    if a >= 0.999: return im
    im = im.copy(); al = im.getchannel("A").point(lambda v: int(v * a)); im.putalpha(al); return im


def put(canvas, sprite, x, y, t, delay=0.0, dur=0.38, dy=46, scale_in=False):
    """sprite를 (x,y)에 붙인다. delay 이후 dur 동안 아래에서 올라오며 나타남."""
    p = (t - delay) / dur
    if p <= 0: return
    a = ease(p); oy = int((1 - a) * dy)
    s = sprite
    if scale_in and p < 1:
        k = 0.85 + 0.15 * back(p); s = sprite.resize((max(1, int(sprite.width * k)), max(1, int(sprite.height * k))), Image.LANCZOS)
        x += (sprite.width - s.width) // 2; y += (sprite.height - s.height) // 2
    canvas.alpha_composite(with_alpha(s, a), (int(x), int(y + oy)))


# ------------------------------------------------------------------ 그림 조각 (sprite)
def text_sprite(text, weight, size, fill=(255, 255, 255), stroke=0, stroke_fill=(0, 0, 0), shadow=True, track=0, font=None):
    f = font or F(weight, size)
    d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    if track:
        w = sum(d0.textlength(c, font=f) for c in text) + track * (len(text) - 1)
    else:
        w = d0.textlength(text, font=f)
    asc, desc = f.getmetrics(); h = asc + desc
    pad = 24 + stroke
    im = Image.new("RGBA", (int(w) + pad * 2, h + pad * 2), (0, 0, 0, 0))
    def draw(dr, off, col, sw=0, sf=None):
        x = pad + off[0]
        if track:
            for c in text:
                dr.text((x, pad + off[1]), c, font=f, fill=col, stroke_width=sw, stroke_fill=sf); x += d0.textlength(c, font=f) + track
        else:
            dr.text((x, pad + off[1]), text, font=f, fill=col, stroke_width=sw, stroke_fill=sf)
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); draw(ImageDraw.Draw(sh), (0, 4), (0, 0, 0, 150), stroke, (0, 0, 0, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    draw(ImageDraw.Draw(im), (0, 0), fill, stroke, stroke_fill)
    im.info["pad"] = pad
    return im


def panel(w, h, r=16, alpha=212, border=0):
    im = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([40, 52, 40 + w, 52 + h], r, fill=(0, 0, 0, 110))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([40, 40, 40 + w, 40 + h], 16, fill=(13, 22, 42, max(alpha, 212)))
    d.rounded_rectangle([40, 40, 40 + 12, 40 + h], 6, fill=ACC + (255,))      # 방송 그래픽 느낌: 왼쪽 주황 띠
    d.line([(56, 41), (40 + w - 16, 41)], fill=(255, 255, 255, 40), width=2)
    return im


def pill(text, col, size=64, padx=34, pady=16, txt=(255, 255, 255)):
    f = F("Black", size); d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = d0.textbbox((0, 0), text, font=f)
    w, h = int(r - l) + padx * 2, int(b - t) + pady * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=col + (255,))
    d.text((padx - l, pady - t), text, font=f, fill=txt)
    return im


def arrow(p): return "▲" if p > 0 else "▼" if p < 0 else "•"
def col(p): return UP if p > 0.004 else DN if p < -0.004 else FLAT


def pct_pill(p, size=64):
    # 몽세라에 ▲▼ 글자가 없어서 삼각형을 직접 그린다
    txt = f"{abs(p):.2f}%"; f = F("Black", size); d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = d0.textbbox((0, 0), txt, font=f); th = b - t
    tri = int(th * .9); padx, pady, gap = int(size * .5), int(size * .26), int(size * .25)
    w, h = tri + gap + int(r - l) + padx * 2, th + pady * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=col(p) + (255,))
    cx, cy = padx + tri / 2, h / 2
    if p > 0: d.polygon([(cx - tri / 2, cy + tri * .4), (cx + tri / 2, cy + tri * .4), (cx, cy - tri * .45)], fill="white")
    elif p < 0: d.polygon([(cx - tri / 2, cy - tri * .4), (cx + tri / 2, cy - tri * .4), (cx, cy + tri * .45)], fill="white")
    else: d.ellipse([cx - tri / 4, cy - tri / 4, cx + tri / 4, cy + tri / 4], fill="white")
    d.text((padx + tri + gap - l, pady - t), txt, font=f, fill="white")
    return im


def spark_img(vals, w, h, p, prog=1.0, line=7):
    """분봉 선 + 아래 채움. prog(0~1)만큼만 왼쪽부터 그린다."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    v = [x for x in vals if x is not None]
    if len(v) < 2: return im
    lo, hi = min(v), max(v); rng = (hi - lo) or 1
    pts = [(i / (len(v) - 1) * (w - 20) + 10, 12 + (1 - (x - lo) / rng) * (h - 24)) for i, x in enumerate(v)]
    n = max(2, int(len(pts) * prog)); pts = pts[:n]
    c = col(p)
    fill = Image.new("RGBA", (w, h), (0, 0, 0, 0)); fd = ImageDraw.Draw(fill)
    fd.polygon(pts + [(pts[-1][0], h), (pts[0][0], h)], fill=c + (255,))
    mask = Image.new("L", (w, h)); md = ImageDraw.Draw(mask)
    for y in range(h): md.line([(0, y), (w, y)], fill=int(90 * (1 - y / h)))
    fill.putalpha(Image.composite(mask, Image.new("L", (w, h)), fill.getchannel("A")))
    im.alpha_composite(fill)
    d = ImageDraw.Draw(im)
    d.line(pts, fill=c + (255,), width=line, joint="curve")
    x, y = pts[-1]; d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(255, 255, 255, 255)); d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=c + (255,))
    # 전일 종가 점선
    return im


def sticker(name, height):
    p = os.path.join(ROOT, "assets", "poses", f"{name}.png")
    if not os.path.exists(p): return None
    im = Image.open(p).convert("RGBA"); k = height / im.height
    im = im.resize((int(im.width * k), height), Image.LANCZOS)
    out = Image.new("RGBA", (im.width + 40, im.height + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, 120), (20, 30), im)
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10))); out.alpha_composite(im, (20, 20))
    return out


def date_tile(day, size):
    """달력 아이콘 (datetile.py와 같은 모양, 영어판은 몽세라)."""
    im = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([20, 30, 20 + size, 30 + size], int(size * .16), fill=(0, 0, 0, 140))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(im); x = y = 20; r = int(size * .16); band = int(size * .3)
    d.rounded_rectangle([x, y, x + size, y + size], r, fill="white")
    d.rounded_rectangle([x, y, x + size, y + band + r], r, fill=(214, 66, 26))
    d.rectangle([x, y + band, x + size, y + band + r], fill="white")
    d.text((x + size / 2, y + band / 2 + 2), day.strftime("%b %a").upper(), font=F("ExtraBold", int(size * .17)), fill="white", anchor="mm")
    d.text((x + size / 2, y + band + (size - band) / 2 + 4), str(day.day), font=F("Black", int(size * .5)), fill=(18, 30, 52), anchor="mm")
    return im


def center_x(sp): return (W - sp.width) // 2


# ------------------------------------------------------------------ 장면 만들기 (마감 브리프, 미국판)
def verb(p, big=1.5, mid=0.5):
    if p >= big: return "jumped"
    if p >= mid: return "rose"
    if p > 0.04: return "edged up"
    if p > -0.04: return "held flat"
    if p > -mid: return "eased"
    if p > -big: return "dipped"
    return "slid"


def say_pct(p):
    if -0.04 < p < 0.04: return ""
    a = abs(p); return f" {a:.1f} percent" if a >= 0.95 else f" {a:.2f} percent".replace("0.", "point ") if a < 0.1 else f" {a:.1f} percent"


def scenes_us_close(d):
    day = dt.date.fromisoformat(d["day"]) if "day" in d else dt.date.fromisoformat(d["hero"]["date"])
    wd = day.strftime("%A")
    charts = next((s["items"] for s in d["sections"] if s["type"] == "charts"), [d["hero"]])
    q = {x["name"]: x for x in charts}
    ndx = d["hero"]; dow = q.get("Dow"); sox = q.get("Semis (SOX)")
    sec = sorted(d.get("sectors", []), key=lambda x: -x["pct"])
    news = d.get("news") or []; wx = d.get("wx")
    S = []
    S.append(dict(id="title", say=f"Here's how the market closed this {wd}.", q=["new york stock exchange", "manhattan skyline", "new york skyline"], min=3.2))
    S.append(dict(id="hero", say=f"The Nasdaq {verb(ndx['pct'])}{say_pct(ndx['pct'])}, closing at {ndx['last']:,.0f}.", q=["manhattan night", "new york night", "new york aerial"], data=ndx))
    if dow and sox:
        S.append(dict(id="pair", say=f"The Dow {verb(dow['pct'])}{say_pct(dow['pct'])}, and chip stocks {verb(sox['pct'], 3, 1)}{say_pct(sox['pct'])}.",
                      q=["circuit board", "microchip", "semiconductor", "technology server"], data=[dow, sox]))
    if sec:
        b = sec[0]; nm = SECTOR_SAY.get(b["name"], b["name"].lower())
        if b["pct"] > 0:
            ups = [SECTOR_SAY.get(x["name"], x["name"].lower()) for x in sec[1:3] if x["pct"] > 0]
            say = f"The bright spot? {nm.capitalize()}, up {b['pct']:.1f} percent."
        else:
            say = f"The steadiest corner was {nm}, only {abs(b['pct']):.1f} percent lower."
        S.append(dict(id="sectors", say=say, q=["skyscrapers", "office building", "city skyline"], data=sec))
    if news:
        line = news[0].get("line") or news[0]["head"]
        S.append(dict(id="news", say=f"The big story: {line.rstrip('.')}.", q=["new york street", "city street people", "office people working"], data=news[:2]))
    if wx:
        sky = wx["sky"].lower()
        S.append(dict(id="wx", say=f"And tomorrow in L.A., {sky}, with a high of {wx['hi']} degrees.", q=["los angeles downtown", "los angeles", "palm trees"], data=wx))
    S.append(dict(id="outro", say=f"That's your close for {wd}. See you at the next bell.", q=None, min=3.0))
    return day, S


# ------------------------------------------------------------------ 목소리 (edge-tts)
async def _tts(text, voice, mp3, rate):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(mp3, "wb") as fh:
        async for ch in c.stream():
            if ch["type"] == "audio": fh.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
    return words


def tts(text, voice, mp3, rate="+6%"):
    for i in range(3):
        try:
            words = asyncio.run(_tts(text, voice, mp3, rate))
            if os.path.getsize(mp3) > 1000: return words, duration(mp3)
        except Exception as e:
            print("TTS 재시도:", e)
    raise RuntimeError("TTS 실패")


_KP = {}


def kokoro_tts(text, voice, wav):
    """Kokoro-82M (Apache-2.0, 러너 CPU에서 직접 돌림 → 외부 서비스 의존 없음)."""
    from kokoro import KPipeline
    import numpy as np, soundfile as sf
    if "a" not in _KP: _KP["a"] = KPipeline(lang_code="a")
    audio, words, t = [], [], 0.0
    for r in _KP["a"](text, voice=voice, speed=1.0):
        a = r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio)
        for tok in (r.tokens or []):
            if tok.start_ts is None: continue
            if re.fullmatch(r"\W+", tok.text) and words: words[-1] = (words[-1][0], words[-1][1], words[-1][2] + tok.text); continue
            words.append((t + tok.start_ts, t + (tok.end_ts or tok.start_ts + .2), tok.text))
        audio.append(a); t += len(a) / 24000
    sf.write(wav, np.concatenate(audio), 24000)
    if not words:  # 타이밍 없으면 글자 수 비율로
        ws = text.split(); tot = sum(len(w) for w in ws); c = 0.0
        for w in ws: words.append((t * c / tot, t * (c + len(w)) / tot, w)); c += len(w)
    return words, duration(wav)


def align(say, words):
    """자막은 대본 원문(문장부호 포함)으로, 시각은 음성 단어 시각으로. 단어 수가 달라도 비율로 맞춘다."""
    toks = say.split()
    if not words: return []
    if len(words) == len(toks): return [(a, b, tk) for (a, b, _), tk in zip(words, toks)]
    r = len(words) / len(toks); out = []
    for i, tk in enumerate(toks):
        j = min(len(words) - 1, int(i * r)); out.append((words[j][0], words[min(len(words) - 1, int((i + 1) * r) - 1)][1], tk))
    return out


def fake_words(text):
    t, out = 0.15, []
    for w in text.split():
        dur = 0.12 + 0.055 * len(w); out.append((t, t + dur, w.strip(",.!?"))); t += dur + 0.04
    return out, t + 0.2


# ------------------------------------------------------------------ 배경 영상 (Pixabay)
ALLOW = set()  # 금지어 중 이번 영상에선 허용할 것 (동물 영상은 forest·village 괜찮음)
BAN = set()   # 시리즈별 추가 금지 태그 (디저트: 피자·DJ 믹서 등)
NEED = set()  # 시리즈별 필수 태그(하나 이상) — 디저트는 음식·주방 영상만
PEXELS = {"on": False}  # 오늘의 도시(12/6): Pixabay에 없는 도시·명소는 Pexels(무료)에서 찾음


COLOR = {"on": False}  # 12/12 아기 동물 시안: 흑백·우울한 톤 영상 빼기 (회색 강아지 클로즈업이 슬퍼 보였음)


def colorful(path):
    """영상 3군데 프레임의 평균 채도가 너무 낮으면(흑백·회색 톤) False."""
    try:
        from PIL import Image
        n = duration(path) or 6; sats = []
        for k in (.2, .5, .8):
            f = path + f".{k}.png"; run("-ss", f"{n * k:.2f}", "-i", path, "-frames:v", "1", "-vf", "scale=160:-1", f)
            px = list(Image.open(f).convert("HSV").getdata()); sats.append(sum(p[1] for p in px) / len(px) / 255); os.remove(f)
        return sum(sats) / len(sats) >= 0.14
    except Exception as e:
        print("  채도 검사 실패(통과):", e); return True


def baby_ok(path, what):
    """12/12 아기 동물 시안: 장면 3개를 Gemini에게 보여주고 '아기 동물이 주인공이고 귀여운지' 확인 (어른 고양이 코 클로즈업 같은 컷 빼기).
    키가 없거나 Gemini가 안 되면 통과."""
    import base64, json as _j, requests
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key: return True
    try:
        from books import models
        n = duration(path) or 6; parts = []
        for k in (.15, .5, .85):
            f = path + f".g{k}.jpg"; run("-ss", f"{n * k:.2f}", "-i", path, "-frames:v", "1", "-vf", "crop='min(iw,ih*9/16)':ih,scale=360:-2", "-q:v", "4", f)  # 릴스에 실제로 보이는 세로 화면
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(f, "rb").read()).decode()}}); os.remove(f)
        prompt = (f"These are 3 moments of one stock video found with the search '{what}', cropped exactly as viewers will see them in a vertical reel. "
                  "It will be a cut in a cheerful 'Baby animal of the day' reel, and only the cutest clips may pass. Be a strict photo editor. "
                  "Answer ok=true ONLY if in ALL moments: the main subject is a clearly YOUNG baby animal (puppy/kitten-age: round face, small body; NOT an adult or adolescent); "
                  "the baby is big in frame and mostly inside the picture (not a tiny dot, not cut off at the edge, not an extreme close-up of a nose or eye); "
                  "its face is visible and it looks sweet (reject bare teeth, wide-open mouth, play-biting, rough play, blur, dark or dull footage); "
                  "and the mood is cute and happy (not sad, sick, caged, dirty, scary). "
                  'Return ONLY JSON {"ok": true|false, "why": "short"}')
        ms = models(key); ms = [m for m in ms if "lite" not in m][:2] + [m for m in ms if "lite" in m][:1]  # 판단은 lite보다 엄격한 모델로
        for m in ms:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}] + parts}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}, timeout=60)
            if not r.ok: continue
            j = _j.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if not j.get("ok"): print("   ", j.get("why", ""))
            return bool(j.get("ok"))
    except Exception as e: print("  Gemini 확인 실패(통과):", e)
    return True


def pixabay(queries, need, used, tmp, idx):
    import requests
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key: raise RuntimeError("PIXABAY_API_KEY 없음")
    for qu, strict in [(q, True) for q in queries] + [(q, False) for q in queries]:
        if qu.startswith("pb:"):  # Pixabay 영상 번호로 고정 (사람이 눈으로 확인한 명소 영상)
            if strict and int(qu[3:]) not in used:
                got = pixabay_id(int(qu[3:]), need, used, tmp, idx)
                if got[0]: return got
            continue
        if qu.startswith("px:"):  # Pexels에서만 (Pixabay 태그가 엉뚱한 명소: 브루클린 브리지 → 맨해튼 브리지 등)
            if strict and PEXELS["on"]:
                got = pexels(qu[3:], need, used, tmp, idx)
                if got[0]: return got
            continue
        r = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": qu, "per_page": 30, "safesearch": "true", "order": "popular"}, timeout=30)
        r.raise_for_status()
        BAD = {"text", "news", "fake", "map", "world", "globe", "clock", "typography", "words", "letters", "animation", "3d", "render", "abstract", "logo", "graphic", "cartoon", "hologram", "bitcoin", "crypto", "coin", "cryptocurrency", "village", "palace", "forest",
               "boar", "teeth", "fangs", "aggressive", "angry", "growl", "growling", "barking", "attack", "hunting", "prey", "dead", "blood", "gun", "knife", "weapon", "murder", "horror", "zombie", "skull", "creepy", "scary", "corpse"}  # 무섭거나 어른 동물(형 12/5 박쥐 무섭다)
        BAD = (BAD | BAN) - ALLOW
        kw = set(qu.lower().split())
        def ok(h):
            tags = {t.strip().lower() for t in h.get("tags", "").split(",")}; words = set(" ".join(tags).split())
            v = h["videos"]; big = v.get("large") or {}
            sharp = big.get("height", 0) >= 2160 or (big.get("height", 0) > big.get("width", 0) and big.get("height", 0) >= 1920)
            return (sharp or not strict) and not (words & BAD) and kw <= words and (not NEED or words & NEED) and h.get("type", "film") == "film"
        hits = [h for h in r.json().get("hits", []) if h["id"] not in used and h.get("duration", 0) >= need + 1 and ok(h)]
        # 세로 영상 우선, 아니면 해상도 높은 것 (가운데를 세로로 잘라 쓰므로)
        def score(h):
            v = h["videos"]; big = v.get("large") or {}; med = v.get("medium") or {}
            vert = (big.get("height", 0) or med.get("height", 0)) > (big.get("width", 0) or med.get("width", 0))
            return (vert, big.get("height", 0) >= 2160 or (vert and big.get("height", 0) >= 1920), h.get("downloads", 0))
        hits.sort(key=score, reverse=True)
        for h in hits[:8 if COLOR["on"] else 4]:
            v = h["videos"]; pick = next((v[k] for k in ("large", "medium") if v.get(k, {}).get("url") and v[k].get("height", 0) >= 1080), None)
            if not pick: continue
            out = os.path.join(tmp, f"src{idx}.mp4")
            with requests.get(pick["url"], stream=True, timeout=120) as resp:
                resp.raise_for_status()
                with open(out, "wb") as fh:
                    for chunk in resp.iter_content(1 << 20): fh.write(chunk)
            used.add(h["id"])
            if COLOR["on"] and not colorful(out): print(f"  배경 {idx}: #{h['id']} 흑백·칙칙한 영상 → 건너뜀"); continue
            if COLOR["on"] and not baby_ok(out, qu): print(f"  배경 {idx}: #{h['id']} 아기 아님·안 귀여움(Gemini) → 건너뜀"); continue
            print(f"  배경 {idx}: '{qu}' #{h['id']} {pick['width']}x{pick['height']} {h['duration']}s by {h.get('user')}")
            return out, h.get("duration", need + 2)
        if PEXELS["on"] and strict:
            got = pexels(qu, need, used, tmp, idx)
            if got[0]: return got
    return None, 0


def pixabay_id(vid, need, used, tmp, idx):
    import requests
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    try:
        r = requests.get("https://pixabay.com/api/videos/", params={"key": key, "id": vid}, timeout=30); r.raise_for_status()
        h = (r.json().get("hits") or [None])[0]
        v = h["videos"]; pick = next((v[k] for k in ("large", "medium") if v.get(k, {}).get("url") and v[k].get("height", 0) >= 1080), None)
        if not pick: return None, 0
        out = os.path.join(tmp, f"src{idx}.mp4")
        with requests.get(pick["url"], stream=True, timeout=120) as resp:
            resp.raise_for_status()
            with open(out, "wb") as fh:
                for chunk in resp.iter_content(1 << 20): fh.write(chunk)
        used.add(vid); print(f"  배경 {idx}: 고정 #{vid} {pick['width']}x{pick['height']} {h['duration']}s")
        return out, h.get("duration", need + 2)
    except Exception as e:
        print("  고정 영상 실패:", vid, e); return None, 0


def pexels(qu, need, used, tmp, idx):
    """Pexels 무료 영상 (태그가 없어서 영상 주소 설명에 검색어 단어가 다 들어간 것만)."""
    import requests
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key: return None, 0
    try:
        r = requests.get("https://api.pexels.com/videos/search", params={"query": qu, "per_page": 30, "size": "large"}, headers={"Authorization": key}, timeout=30)
        r.raise_for_status(); vids = r.json().get("videos", [])
    except Exception as e: print("  Pexels 실패:", e); return None, 0
    kw = set(qu.lower().split()); bad = (BAN | {"ai", "generated", "animation", "3d", "render", "map", "drawing"}) - ALLOW
    def words(v): return set(re.sub(r"[^a-z]+", " ", v.get("url", "").lower().rstrip("/").rsplit("/", 1)[-1]).split())
    ok = [v for v in vids if f"px{v['id']}" not in used and v.get("duration", 0) >= need + 1 and kw <= words(v) and not (words(v) & bad)]
    def best(v):
        fs = [f for f in v.get("video_files", []) if f.get("link") and (f.get("height") or 0) >= 1080 and (f.get("width") or 0) <= 4096]
        return min(fs, key=lambda f: abs((f.get("height") or 0) - (1920 if f["height"] > f["width"] else 1080)), default=None)
    ok.sort(key=lambda v: (v["height"] > v["width"], v["height"] >= 1920), reverse=True)
    for v in ok[:4]:
        f = best(v)
        if not f: continue
        out = os.path.join(tmp, f"src{idx}.mp4")
        try:
            with requests.get(f["link"], stream=True, timeout=120) as resp:
                resp.raise_for_status()
                with open(out, "wb") as fh:
                    for chunk in resp.iter_content(1 << 20): fh.write(chunk)
        except Exception as e: print("  Pexels 받기 실패:", e); continue
        used.add(f"px{v['id']}"); print(f"  배경 {idx}: Pexels '{qu}' #{v['id']} {f['width']}x{f['height']} {v['duration']}s")
        return out, v.get("duration", need + 2)
    return None, 0


def bg_clip(src, src_len, secs, out, seed, still=None):
    """원본 → 1080x1920 세로, 30fps, 정확한 길이. 살짝 어둡게·대비, 아주 느린 확대(살아있는 느낌)."""
    zoom = f"scale=w='iw*(1+0.05*t/{secs:.2f})':h=-2:eval=frame,crop={W}:{H}"
    grade = "eq=contrast=1.06:saturation=1.08:brightness=-0.03"
    if src:
        start = max(0.0, min(2.0, src_len - secs - 0.5)) if src_len else 0.0
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{zoom},fps={FPS},{grade},format=yuv420p"
        run("-stream_loop", "-1", "-ss", f"{start:.2f}", "-i", src, "-t", f"{secs:.3f}", "-an", "-vf", vf,  # 영상이 장면보다 짧으면(앞 영상 다시 쓸 때) 처음부터 반복 → 길이 정확히
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out)
    elif still:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,eq=brightness=-0.25,{zoom},fps={FPS},format=yuv420p"
        run("-loop", "1", "-i", still, "-t", f"{secs:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", out)
    else:  # 오프라인 시험용 그라데이션
        rnd = random.Random(seed); c1 = "0x%02x%02x%02x" % tuple(rnd.randint(20, 70) for _ in range(3)); c2 = "0x%02x%02x%02x" % tuple(rnd.randint(60, 140) for _ in range(3))
        run("-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={c1}:c1={c2}:speed=0.02:d={secs:.3f}:r={FPS}", "-t", f"{secs:.3f}", "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", out)


# ------------------------------------------------------------------ 화면 그리기
class Caps:
    """방송 자막: 한 번에 한 구절(최대 2줄), 흰 글씨 + 반투명 검은 띠. 말하는 시점에 맞춰 바뀜."""
    def __init__(self, words):
        self.groups, g = [], []
        for w in words:
            g.append(w)
            n = len(" ".join(x[2] for x in g))
            if (re.search(r"[,.!?:]$", w[2]) and n > 12) or n > 34:
                self.groups.append(g); g = []
        if g: self.groups.append(g)
        self.cache = {}

    def sprite(self, gi):
        if gi in self.cache: return self.cache[gi]
        text = " ".join(x[2] for x in self.groups[gi]); f = F("Bold", 56); d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
        lines, cur = [], ""
        for w in text.split():
            tr = (cur + " " + w).strip()
            if d0.textlength(tr, font=f) > 860 and cur: lines.append(cur); cur = w
            else: cur = tr
        lines.append(cur)
        lh = 72; tw = max(d0.textlength(l, font=f) for l in lines)
        im = Image.new("RGBA", (int(tw) + 64, lh * len(lines) + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], 14, fill=(0, 0, 0, 150))
        for i, l in enumerate(lines): d.text((im.width / 2, 15 + lh * i + lh / 2), l, font=f, fill="white", anchor="mm")
        self.cache[gi] = im; return im

    def draw(self, cv, t, y):
        for gi, g in enumerate(self.groups):
            nxt = self.groups[gi + 1][0][0] if gi + 1 < len(self.groups) else g[-1][1] + 0.8
            if g[0][0] - 0.08 <= t < nxt:
                sp = self.sprite(gi); a = min(1, (t - g[0][0] + 0.08) / 0.1)
                cv.alpha_composite(with_alpha(sp, a), ((W - sp.width) // 2, int(y - sp.height / 2)))
                return


def shade():
    """위·아래 어둡게 (글자 잘 보이게)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for y in range(H):
        a = 0
        if y < 520: a = int(170 * (1 - y / 520) ** 1.6)
        if y > 1050: a = max(a, int(205 * ((y - 1050) / (H - 1050)) ** 1.3))
        d.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    return im


class Painter:
    def __init__(self, d, day, S, card):
        self.d, self.day, self.S = d, day, S
        self.shade = shade(); self.full_dark = Image.new("RGBA", (W, H), (6, 8, 14, 120))
        self.card = card
        self.brand = text_sprite("RED DENVA  ·  CLOSING BRIEF", "ExtraBold", 30, fill=(255, 255, 255, 235), track=3, shadow=True)
        self.dlabel = text_sprite(day.strftime("%a, %b ").upper() + str(day.day), "Bold", 30, fill=(255, 255, 255, 200), track=2)
        self.cache = {}

    def c(self, key, fn):
        if key not in self.cache: self.cache[key] = fn()
        return self.cache[key]

    def ticker_sprite(self):
        """방송 하단 띠처럼 흐르는 시세 줄: 지수 + 업종."""
        charts = next((x["items"] for x in self.d["sections"] if x["type"] == "charts"), [self.d["hero"]])
        items = [({"Semis (SOX)": "SOX"}.get(q["name"], q["name"]).upper(), f"{q['last']:,.2f}", q["pct"]) for q in charts]
        items += [(SECTOR_SHOW.get(q["name"], q["name"]).upper(), "", q["pct"]) for q in sorted(self.d.get("sectors", []), key=lambda x: -x["pct"])]
        fN, fV = F("ExtraBold", 34), F("Bold", 34); d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
        segs = []
        for n, v, p in items:
            segs += [(n + "  ", fN, (255, 255, 255)), ((v + "  ") if v else "", fV, (220, 226, 236)), (f"{p:+.2f}%", fN, col(p)), ("      ", fN, (0, 0, 0))]
        w = int(sum(d0.textlength(t, font=f) for t, f, _ in segs)) + 10
        im = Image.new("RGBA", (w, 64), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 0
        for t, f, c in segs:
            if t.strip(): d.text((x, 32), t, font=f, fill=c, anchor="lm")
            x += d0.textlength(t, font=f)
        return im

    def chrome(self, cv, si, ts):
        """방송 화면 틀: 왼쪽 위 채널 로고, 오른쪽 위 날짜, 그 아래 흐르는 시세 띠."""
        d = ImageDraw.Draw(cv)
        logo = self.c("logo", lambda: pill("RED DENVA", ACC, 30, 20, 10))
        cv.alpha_composite(logo, (60, 96))
        cl = self.c("cl", lambda: text_sprite("CLOSING BRIEF", "ExtraBold", 30, fill=(255, 255, 255, 240), track=3))
        cv.alpha_composite(cl, (60 + logo.width + 18 - cl.info["pad"], 96 + (logo.height - cl.height) // 2 + 2))
        cv.alpha_composite(self.dlabel, (W - 60 - self.dlabel.width + self.dlabel.info["pad"], 96 + (logo.height - self.dlabel.height) // 2 + 2))
        y = 172; d.rectangle([0, y, W, y + 64], fill=(8, 14, 28, 225))
        tk = self.c("tk", self.ticker_sprite)
        t = sum(s["dur"] for s in self.S[:si]) + ts
        off = int(t * 95) % tk.width
        strip = Image.new("RGBA", (W, 64), (0, 0, 0, 0)); strip.alpha_composite(tk, (-off, 0))
        if tk.width - off < W: strip.alpha_composite(tk, (tk.width - off, 0))
        cv.alpha_composite(strip, (0, y))
        tab = self.c("tab", lambda: pill("MARKETS", ACC, 28, 18, 14))
        bx = Image.new("RGBA", (tab.width + 26, 64), (8, 14, 28, 255)); bx.alpha_composite(tab, (14, (64 - tab.height) // 2))
        cv.alpha_composite(bx, (0, y))

    # --- 장면별
    def title(self, cv, t, sc):
        cv.alpha_composite(self.c("tdark", lambda: Image.new("RGBA", (W, H), (8, 10, 18, 70))))
        tile = self.c("tile", lambda: date_tile(self.day, 260))
        cv.alpha_composite(tile, (center_x(tile), 250))
        k1 = self.c("k1", lambda: text_sprite("CLOSING", "Black", 178, stroke=0))
        k2 = self.c("k2", lambda: text_sprite("BRIEF", "Black", 236, fill=ACC))
        cv.alpha_composite(k1, (center_x(k1), 560)); cv.alpha_composite(k2, (center_x(k2), 720))
        sub = self.c("sub", lambda: text_sprite("U.S. MARKET  ·  " + self.day.strftime("%a, %b ").upper() + str(self.day.day), "ExtraBold", 44, fill=(255, 255, 255, 235), track=3))
        cv.alpha_composite(sub, (center_x(sub), 1000))
        h = self.d["hero"]
        lab = self.c("hl", lambda: text_sprite("NASDAQ", "Black", 64))
        pp = self.c("hp", lambda: pct_pill(h["pct"], 64))
        gap = 22; tw = lab.width - 2 * lab.info["pad"] + gap + pp.width; x = (W - tw) // 2
        cv.alpha_composite(lab, (x - lab.info["pad"], 1130 - lab.info["pad"] + 4)); cv.alpha_composite(pp, (x + lab.width - 2 * lab.info["pad"] + gap, 1130))
        st = self.c("st", lambda: sticker(self.d.get("pose", "a05"), 300))
        if st:
            bob = int(6 * math.sin(t * 3.2))
            cv.alpha_composite(st, (center_x(st), 1290 + bob))

    def hero(self, cv, t, sc):
        q = sc["data"]; P = self.c("hpanel", lambda: panel(920, 760))
        put(cv, P, 80 - 40, 380 - 40, t, 0.0, 0.35, 30)
        lab = self.c("hlab", lambda: text_sprite("NASDAQ COMPOSITE", "ExtraBold", 46, fill=ACC, track=4, shadow=False))
        put(cv, lab, 140 - lab.info["pad"], 440 - lab.info["pad"], t, 0.08)
        # 숫자 올라가기
        k = ease((t - 0.15) / 0.9); val = q["prev"] + (q["last"] - q["prev"]) * k if t < 1.05 else q["last"]
        num = text_sprite(f"{val:,.2f}", "Black", 150, shadow=False)
        put(cv, num, 140 - num.info["pad"], 505 - num.info["pad"], t, 0.12)
        pp = self.c("hpp", lambda: pct_pill(q["pct"], 70))
        put(cv, pp, 140, 705, t, 0.5, 0.4, 30, scale_in=True)
        chg = self.c("hchg", lambda: text_sprite(f"{q['chg']:+,.2f} pts", "Bold", 46, fill=(255, 255, 255, 210), shadow=False))
        put(cv, chg, 140 + pp.width + 26 - chg.info["pad"], 718 - chg.info["pad"], t, 0.6)
        if t > 0.7:
            sp = spark_img(q.get("spark") or [], 800, 260, q["pct"], ease((t - 0.7) / 1.1))
            cv.alpha_composite(sp, (140, 840))
        tag = self.c("htag", lambda: text_sprite("TODAY · 5-MIN", "Bold", 26, fill=(255, 255, 255, 140), track=2, shadow=False))
        put(cv, tag, 940 - tag.width + tag.info["pad"], 1095 - tag.info["pad"], t, 0.9)

    def pair(self, cv, t, sc):
        for i, q in enumerate(sc["data"]):
            y = 380 + i * 390; dl = i * 0.45
            P = self.c("pp", lambda: panel(920, 350))
            put(cv, P, 40, y - 40, t, dl, 0.35, 30)
            name = {"Semis (SOX)": "CHIP STOCKS (SOX)", "Dow": "DOW JONES"}.get(q["name"], q["name"].upper())
            lab = self.c(("pl", i), lambda: text_sprite(name, "ExtraBold", 42, fill=ACC, track=4, shadow=False))
            put(cv, lab, 130 - lab.info["pad"], y + 50 - lab.info["pad"], t, dl + 0.08)
            num = self.c(("pn", i), lambda: text_sprite(f"{q['last']:,.{0 if q['last'] > 10000 else 2}f}", "Black", 96, shadow=False))
            put(cv, num, 130 - num.info["pad"], y + 112 - num.info["pad"], t, dl + 0.12)
            pp = self.c(("ppp", i), lambda: pct_pill(q["pct"], 58))
            put(cv, pp, 130, y + 245, t, dl + 0.4, 0.4, 24, scale_in=True)
            if t > dl + 0.5:
                sp = spark_img(q.get("spark") or [], 330, 170, q["pct"], ease((t - dl - 0.5) / 0.9), line=6)
                cv.alpha_composite(sp, (620, y + 120))

    def sectors(self, cv, t, sc):
        sec = sc["data"]; pick = [x for x in sec[:3]] + [x for x in sec[-2:] if x not in sec[:3]]
        P = self.c("spanel", lambda: panel(920, 140 + 118 * len(pick)))
        put(cv, P, 40, 380 - 40, t, 0, 0.35, 30)
        lab = self.c("slab", lambda: text_sprite("SECTORS TODAY", "ExtraBold", 44, fill=ACC, track=4, shadow=False))
        put(cv, lab, 130 - lab.info["pad"], 425 - lab.info["pad"], t, 0.05)
        mx = max(abs(x["pct"]) for x in pick) or 1
        for i, q in enumerate(pick):
            y = 520 + i * 118; dl = 0.15 + i * 0.12
            nm = self.c(("sn", i), lambda: text_sprite(SECTOR_SHOW.get(q["name"], q["name"]), "Bold", 46, shadow=False))
            put(cv, nm, 130 - nm.info["pad"], y - nm.info["pad"], t, dl)
            pv = self.c(("sv", i), lambda: text_sprite(f"{q['pct']:+.2f}%", "Black", 50, fill=col(q["pct"]), shadow=False))
            put(cv, pv, 950 - pv.width + pv.info["pad"], y - pv.info["pad"], t, dl)
            bw = int(560 * abs(q["pct"]) / mx * ease((t - dl - 0.1) / 0.6))
            if bw > 2:
                ImageDraw.Draw(cv).rounded_rectangle([130, y + 66, 130 + bw, y + 84], 9, fill=col(q["pct"]) + (235,))
            if i == 2 and len(pick) > 3:
                ImageDraw.Draw(cv).line([(130, y + 106), (950, y + 106)], fill=(255, 255, 255, 50), width=2)

    def news(self, cv, t, sc):
        lab = self.c("nlab", lambda: text_sprite("THE BIG STORY", "ExtraBold", 44, fill=ACC, track=4))
        put(cv, lab, 100 - lab.info["pad"], 400 - lab.info["pad"], t, 0.0)
        y = 480
        for i, n in enumerate(sc["data"]):
            def mk(n=n, big=(i == 0)):
                f = F("Black" if big else "ExtraBold", 74 if big else 52); words = n["head"].split(); lines, cur = [], ""
                d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
                for w in words:
                    trial = (cur + " " + w).strip()
                    if d0.textlength(trial, font=f) > 800 and cur: lines.append(cur); cur = w
                    else: cur = trial
                lines.append(cur)
                lh = int(f.size * 1.18); h = lh * len(lines) + 110
                P = panel(920, h, alpha=170); d = ImageDraw.Draw(P)
                for j, l in enumerate(lines): d.text((40 + 50, 40 + 40 + j * lh), l, font=f, fill="white")
                d.text((40 + 50, 40 + 50 + len(lines) * lh), (n.get("src") or "").upper(), font=F("Bold", 28), fill=(255, 255, 255, 150))
                return P
            P = self.c(("np", i), mk)
            put(cv, P, 40, y - 40, t, 0.12 + i * 0.5, 0.4, 40)
            y += P.height - 40

    def wx(self, cv, t, sc):
        w = sc["data"]
        P = self.c("wpanel", lambda: panel(920, 720))
        put(cv, P, 40, 380 - 40, t, 0, 0.35, 30)
        lab = self.c("wlab", lambda: text_sprite("TOMORROW IN LA", "ExtraBold", 46, fill=ACC, track=4, shadow=False))
        put(cv, lab, 130 - lab.info["pad"], 440 - lab.info["pad"], t, 0.05)
        hi = self.c("whi", lambda: text_sprite(f"{w['hi']}°", "Black", 230, shadow=False))
        put(cv, hi, 120 - hi.info["pad"], 500 - hi.info["pad"], t, 0.15, 0.45, 40)
        lo = self.c("wlo", lambda: text_sprite(f"low {w['lo']}°", "Bold", 56, fill=(255, 255, 255, 200), shadow=False))
        put(cv, lo, 130 - lo.info["pad"], 790 - lo.info["pad"], t, 0.3)
        sky = self.c("wsky", lambda: pill(w["sky"], (60, 130, 230), 54))
        put(cv, sky, 130, 890, t, 0.45, 0.4, 24, scale_in=True)
        rain = self.c("wrain", lambda: text_sprite(f"rain {w['rain']}%", "Bold", 46, fill=(255, 255, 255, 190), shadow=False))
        put(cv, rain, 130 + sky.width + 26 - rain.info["pad"], 898 - rain.info["pad"], t, 0.55)
        st = self.c("wst", lambda: sticker(w.get("pose", "w03"), 330))
        if st: put(cv, st, 930 - st.width, 470 + int(5 * math.sin(t * 3)), t, 0.35, 0.45, 30, scale_in=True)

    def outro(self, cv, t, sc):
        cv.alpha_composite(self.full_dark)
        if self.card:
            def mk():
                im = Image.open(self.card).convert("RGBA"); k = 860 / im.width; im = im.resize((860, int(im.height * k)), Image.LANCZOS)
                m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 28, fill=255); im.putalpha(m)
                out = Image.new("RGBA", (im.width + 80, im.height + 80), (0, 0, 0, 0))
                sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([40, 56, 40 + im.width, 56 + im.height], 28, fill=(0, 0, 0, 170))
                out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22))); out.alpha_composite(im, (40, 40)); return out
            c = self.c("card", mk)
            p = ease(t / 0.5); k = 0.92 + 0.08 * p + 0.012 * max(0, t - 0.5)
            s = c.resize((int(c.width * k), int(c.height * k)), Image.LANCZOS)
            cv.alpha_composite(with_alpha(s, p), ((W - s.width) // 2, 200 + (c.height - s.height) // 2))
        fl = self.c("follow", lambda: pill("Follow @reddenva.us", ACC, 50))
        put(cv, fl, center_x(fl), 1370, t, 0.5, 0.4, 30, scale_in=True)

    def frame(self, si, ts):
        sc = self.S[si]; cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cv.alpha_composite(self.shade)
        getattr(self, sc["id"])(cv, ts, sc)
        if sc["id"] not in ("title", "outro"): self.chrome(cv, si, ts)
        if sc["id"] != "title": sc["caps"].draw(cv, ts - sc["v0"], 1250 if sc["id"] != "outro" else 1530)
        return cv


# ------------------------------------------------------------------ 합치기
def build(d, card, out, offline=False, region="us", voice="edge:en-US-AndrewMultilingualNeural", cache=None):
    day, S = scenes_us_close(d)
    tmp = tempfile.mkdtemp(prefix="shorts-")
    print("장면", len(S))
    # 1) 목소리 → 장면 길이
    for i, sc in enumerate(S):
        mp3 = os.path.join(tmp, f"v{i}.mp3")
        if offline: words, vlen = fake_words(sc["say"]); sc["mp3"] = None
        elif voice.startswith("kokoro:"): mp3 = mp3.replace(".mp3", ".wav"); words, vlen = kokoro_tts(sc["say"], voice[7:], mp3); sc["mp3"] = mp3
        else: words, vlen = tts(sc["say"], voice.split(":", 1)[-1], mp3, rate="+0%"); sc["mp3"] = mp3
        sc["v0"] = 0.25 if i == 0 else 0.2
        sc["dur"] = round(max(sc.get("min", 2.4), sc["v0"] + vlen + 0.35), 2)
        sc["caps"] = Caps(align(sc["say"], words)); print(f"  {sc['id']}: {sc['dur']:.2f}s  “{sc['say']}”")
    total = sum(s["dur"] for s in S); print(f"총 {total:.1f}초")
    # 2) 배경
    used, parts = set(), []
    for i, sc in enumerate(S):
        part = os.path.join(tmp, f"bg{i}.mp4"); src, sl = None, 0
        cached = cache and os.path.join(cache, f"{sc['id']}.mp4")
        if cached and os.path.exists(cached):
            src, sl = cached, duration(cached)
        elif sc["q"] and not offline:
            try:
                src, sl = pixabay(sc["q"], sc["dur"] + 3, used, tmp, i)
                if src and cache: os.makedirs(cache, exist_ok=True); shutil.copy(src, cached)
            except Exception as e: print("  배경 실패:", e)
        if not src and sc["id"] == "outro" and not offline and parts:
            src, sl = (os.path.join(cache, "title.mp4") if cache else os.path.join(tmp, "src0.mp4")), 0  # 끝 장면: 첫 장면 배경 재사용
            if not os.path.exists(src): src = None
        bg_clip(src, sl, sc["dur"], part, i)
        parts.append(part)
    lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    bg = os.path.join(tmp, "bg.mp4"); run("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", bg)
    # 3) 글자·그래프 덧씌우기 (파이썬으로 프레임을 그려 ffmpeg에 바로 넘김)
    P = Painter(d, day, S, card)
    silent = os.path.join(tmp, "silent.mp4")
    cmd = [ffmpeg(), "-y", "-v", "error", "-i", bg, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), silent]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    starts, acc = [], 0.0
    for sc in S: starts.append(acc); acc += sc["dur"]
    nf = int(round(total * FPS)); cover = None
    for f in range(nf):
        t = f / FPS; si = max(i for i, s0 in enumerate(starts) if s0 <= t + 1e-6)
        im = P.frame(si, t - starts[si])
        if f == 0: cover = im
        pr.stdin.write(im.tobytes())
    pr.stdin.close(); pr.wait()
    if pr.returncode: raise RuntimeError("ffmpeg overlay 실패")
    # 섬네일(첫 프레임) 따로 저장
    run("-i", silent, "-frames:v", "1", "-q:v", "2", out.replace(".mp4", "-cover.jpg"))
    # 4) 소리: 목소리(장면 시작+v0) + 배경음악(작게, 말할 땐 더 작게)
    sys.path.insert(0, ROOT); import bgm as _bgm
    ins, flt, k = [], [], 0
    for i, sc in enumerate(S):
        if sc.get("mp3"):
            ins += ["-i", sc["mp3"]]; ms = int((starts[i] + sc["v0"]) * 1000)
            flt.append(f"[{k + 1}:a]aresample=44100,volume={_bgm.voice_gain(sc['mp3']):.1f}dB,adelay={ms}|{ms},apad[a{k}]"); k += 1
    music = None
    try:
        _bgm.ensure(); music = os.path.join(tmp, "bgm.wav"); _bgm.render(f"{day}-shorts-close", total, music, "calm")
    except Exception as e: raise RuntimeError(f"배경음악 실패 — 무음 릴스는 만들지 않음 (형 12/7): {e}")
    if k or music:
        if music: ins += ["-i", music]; flt.append(f"[{k + 1}:a]volume={_bgm.music_gain('calm'):.1f}dB,apad[m]")
        flt += _bgm.duck_mix([f"[a{j}]" for j in range(k)], "[m]" if music else None, total)
        run("-i", silent, *ins, "-filter_complex", ";".join(flt), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", out)
    else:
        shutil.copy(silent, out)
    json.dump([{k: v for k, v in s.items() if k in ("id", "say", "dur")} for s in S], open(out.replace(".mp4", "-script.json"), "w"), indent=1)
    print("완성:", out, f"{total:.1f}s")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True); ap.add_argument("--card"); ap.add_argument("--out", required=True)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--voice", default="edge:en-US-AndrewMultilingualNeural", help="edge:<이름> 또는 kokoro:<이름>")
    ap.add_argument("--cache", help="배경 영상 보관 폴더 (목소리만 바꿔 다시 만들 때 같은 영상)")
    a = ap.parse_args()
    d = json.load(open(a.json, encoding="utf-8"))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    build(d, a.card, a.out, a.offline, d.get("region", "us"), a.voice, a.cache)


if __name__ == "__main__":
    main()
