"""귀엽고 유머러스한 영상형 쇼츠/릴스 시안 — 레드덴바가 진행하는 마감 브리프 (1080x1920).

shorts_video.py(방송형)의 엔진(배경 영상·목소리·합치기)을 그대로 쓰고, 화면·대본만 '레드덴바 진행' 버전으로.
- 진행자 = 형의 원본 스티커(assets/poses). 장면마다 내용에 맞는 표정으로 바뀌고, 하는 말은 말풍선(=자막).
- 크림색 둥근 카드 + 통통 튀는 등장, 큰 숫자, 작은 '뽁' 효과음, 밝은 배경음악(bgm.py light).
- 배경 실사 영상은 내용 따라: 1등 업종(헬스케어→병원 등), 내일 날씨(비→비 오는 거리 등).
- 첫 화면 = 모든 시리즈 공통 섬네일 틀: 크림 카드 + 날짜 아이콘 + 큰 시리즈 제목 + 핵심 한 줄 + 스티커.

  python shorts_cute.py --json out/close-us-2026-12-04.json --card out/close-us-2026-12-04.jpg --out shorts/close-us-cute.mp4 [--offline]
"""
import argparse, datetime as dt, json, math, os, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import shorts_video as sv
from shorts_video import (W, H, FPS, F, ease, back, with_alpha, put, pct_pill, spark_img, sticker, date_tile, center_x, col,
                          ffmpeg, run, duration, tts, kokoro_tts, fake_words, align, pixabay, bg_clip, SECTOR_SAY, SECTOR_SHOW)

NAVY = (28, 38, 66); CREAM = (255, 248, 236); ORANGE = (238, 106, 40); SOFT = (120, 128, 148)
LG_PATHS = [os.environ.get("LUCKIEST", ""), "/tmp/fonts/LuckiestGuy.ttf", os.path.join(ROOT, "fonts", "LuckiestGuy.ttf")]
_LG = {}


def LG(size):
    if size not in _LG:
        p = next((p for p in LG_PATHS if p and os.path.exists(p)), None)
        _LG[size] = ImageFont.truetype(p, size) if p else F("Black", size)
    return _LG[size]


def spr(text, font, fill=NAVY, pad=16):
    d0 = ImageDraw.Draw(Image.new("L", (1, 1))); l, t, r, b = d0.textbbox((0, 0), text, font=font)
    im = Image.new("RGBA", (int(r - l) + pad * 2, int(b - t) + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=font, fill=fill); im.info["pad"] = pad
    return im


def card(w, h, r=46, fill=CREAM):
    im = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([40, 54, 40 + w, 54 + h], r, fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    ImageDraw.Draw(im).rounded_rectangle([40, 40, 40 + w, 40 + h], r, fill=fill + (250,), outline=(255, 255, 255, 255), width=5)
    return im


def tag(text, bg=ORANGE, size=40, fg=(255, 255, 255)):
    f = F("Black", size); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); l, t, r, b = d0.textbbox((0, 0), text, font=f)
    px, py = int(size * .55), int(size * .32); w, h = int(r - l) + px * 2, int(b - t) + py * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=bg + (255,)); d.text((px - l, py - t), text, font=f, fill=fg)
    return im


def pop_in(canvas, sprite, x, y, t, delay=0.0, dur=0.42):
    """통통 튀며 커지는 등장 (back 이징)."""
    p = (t - delay) / dur
    if p <= 0: return
    k = back(p) if p < 1 else 1.0
    s = sprite if abs(k - 1) < 1e-3 else sprite.resize((max(1, int(sprite.width * k)), max(1, int(sprite.height * k))), Image.LANCZOS)
    canvas.alpha_composite(with_alpha(s, min(1, p * 2.2)), (int(x + (sprite.width - s.width) / 2), int(y + (sprite.height - s.height) / 2)))


# ------------------------------------------------------------------ 대본 (미국 마감, 내용 따라 말이 바뀜. 표정은 시큰둥해도 뜻은 긍정)
PUN = {"Health": "health care stayed healthy", "Energy": "energy had energy to spare", "Real estate": "real estate held its ground",
       "Staples": "consumer staples kept it steady", "Tech": "tech kept its cool", "Utilities": "utilities kept the lights on",
       "Financials": "banks were in a good mood", "Materials": "materials were rock solid", "Industrials": "industrials got to work",
       "Comm.": "communication stocks had lots to say", "Discret.": "shoppers' favorites stepped up"}
SECTOR_Q = {"Health": ["hospital", "doctor", "laboratory"], "Tech": ["computer", "technology"], "Energy": ["oil refinery", "wind turbine"],
            "Real estate": ["house", "suburb"], "Staples": ["supermarket", "grocery"], "Financials": ["bank", "money"], "Utilities": ["power lines", "electricity"],
            "Materials": ["mining", "steel"], "Industrials": ["factory", "construction"], "Comm.": ["smartphone", "phone"], "Discret.": ["shopping mall", "shopping"]}
WX_Q = {"sun": ["palm trees", "los angeles sunny"], "part": ["los angeles", "palm trees"], "cloud": ["clouds", "cloudy sky"],
        "rain": ["rain window", "rain street"], "storm": ["thunderstorm", "rain"], "fog": ["fog city", "fog"], "snow": ["snow"]}


def pct1(p): return f"{abs(p):.1f}"


def scenes(d):
    day = dt.date.fromisoformat(d.get("day") or d["hero"]["date"]); wd = day.strftime("%A")
    charts = next((s["items"] for s in d["sections"] if s["type"] == "charts"), [d["hero"]]); q = {x["name"]: x for x in charts}
    ndx, dow, sox = d["hero"], q.get("Dow"), q.get("Semis (SOX)")
    sec = sorted(d.get("sectors", []), key=lambda x: -x["pct"]); news = d.get("news") or []; wx = d.get("wx")
    S = [dict(id="title", say=f"Hi, it's Red Denva! Here's your {wd} close.", pose="a05", q=["manhattan skyline", "new york skyline"], min=3.0)]
    p = ndx["pct"]
    if p >= 1: s, pose = f"The Nasdaq climbed {pct1(p)} percent today. Love to see it!", "a04"
    elif p > 0.05: s, pose = f"The Nasdaq rose {pct1(p)} percent today. Slow and steady!", "a12"
    elif p > -0.05: s, pose = "The Nasdaq barely moved today. A very chill day.", "a05"
    elif p > -1: s, pose = f"The Nasdaq eased {pct1(p)} percent today. Just a little stretch.", "a02"
    else: s, pose = f"The Nasdaq slipped {pct1(p)} percent today. Deep breaths, everyone.", "a15"
    S.append(dict(id="hero", say=s, pose=pose, q=["manhattan night", "new york night"] if p < 0 else ["new york sunrise", "manhattan skyline"], data=ndx))
    if sox and dow:
        p = sox["pct"]
        if p <= -3: s, pose = f"Chip stocks dropped {pct1(p)} percent. Even chips need a nap sometimes.", "a22"
        elif p < -0.05: s, pose = f"Chip stocks dipped {pct1(p)} percent. Taking a short coffee break.", "a05"
        elif p >= 3: s, pose = f"Chip stocks jumped {pct1(p)} percent. Somebody's on fire!", "a04"
        else: s, pose = f"Chip stocks rose {pct1(p)} percent. Nice and easy.", "a12"
        S.append(dict(id="pair", say=s, pose=pose, q=["microchip", "circuit board"], data=[dow, sox]))
    if sec:
        b = sec[0]
        if b["pct"] > 0:
            s = f"But {PUN.get(b['name'], SECTOR_SAY.get(b['name'], b['name']) + ' stepped up')}, up {pct1(b['pct'])} percent!"
            s = s[0].upper() + s[1:]
        else: s = f"The steadiest spot was {SECTOR_SAY.get(b['name'], b['name'])}, only {pct1(b['pct'])} percent lower."
        S.append(dict(id="sectors", say=s, pose="a16", q=SECTOR_Q.get(b["name"], ["skyscrapers"]) + ["skyscrapers"], data=sec))
    if news:
        S.append(dict(id="news", say=f"In the news: {(news[0].get('line') or news[0]['head']).rstrip('.')}.", pose="a08", q=["new york street", "city street people"], data=news[:2]))
    if wx:
        hi, rain, ic = wx["hi"], wx["rain"], wx["icon"]
        wear = "Grab an umbrella!" if rain >= 50 or ic in ("rain", "storm") else "Sunscreen time!" if hi >= 85 else "Hoodie weather!" if hi <= 68 else "T-shirt weather!"
        S.append(dict(id="wx", say=f"Tomorrow in L.A., {wx['sky'].lower()}, high of {hi}. {wear}", pose=wx.get("pose", "w03"), q=WX_Q.get(ic, ["los angeles"]) + ["los angeles"], data=wx))
    S.append(dict(id="outro", say="That's a wrap! Follow for more, and see you at the next bell!", pose="a23", q=None, min=4.5))
    return day, S


# ------------------------------------------------------------------ 말풍선 자막
class Bubble:
    def __init__(self, words):
        self.groups, g, m = [], [], []
        for w in words:  # "6.4 percent"처럼 숫자와 단위는 한 덩어리로
            if m and re.match(r"(?i)percent|degrees", w[2]): m[-1] = (m[-1][0], w[1], m[-1][2] + " " + w[2])
            else: m.append(w)
        for w in m:
            g.append(w); n = len(" ".join(x[2] for x in g))
            if (re.search(r"[,.!?:]$", w[2]) and n > 8) or n > 22: self.groups.append(g); g = []
        if g: self.groups.append(g)
        self.cache = {}

    def sprite(self, gi):
        if gi in self.cache: return self.cache[gi]
        text = " ".join(x[2] for x in self.groups[gi]); f = F("ExtraBold", 54); d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
        lines, cur = [], ""
        for w in text.split():
            tr = (cur + " " + w).strip()
            if d0.textlength(tr, font=f) > 470 and cur: lines.append(cur); cur = w
            else: cur = tr
        lines.append(cur)
        lh = 68; tw = max(d0.textlength(l, font=f) for l in lines); bw, bh = max(300, int(tw) + 80), lh * len(lines) + 50
        im = Image.new("RGBA", (bw + 90, bh + 50), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
        def shape(dr, fill, oy=0):
            dr.rounded_rectangle([60, 20 + oy, 60 + bw, 20 + bh + oy], 40, fill=fill)
            dr.polygon([(70, 20 + bh - 80 + oy), (70, 20 + bh - 24 + oy), (4, 20 + bh + 6 + oy)], fill=fill)   # 꼬리 → 왼쪽 레드덴바
        shape(ds, (0, 0, 0, 110), 8); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        d = ImageDraw.Draw(im); shape(d, (255, 255, 255, 255))
        for i, l in enumerate(lines): d.text((60 + bw / 2, 20 + 25 + lh * i + lh / 2), l, font=f, fill=NAVY, anchor="mm")
        self.cache[gi] = im; return im

    def draw(self, cv, t, x, bottom):
        for gi, g in enumerate(self.groups):
            nxt = self.groups[gi + 1][0][0] if gi + 1 < len(self.groups) else g[-1][1] + 0.9
            if g[0][0] - 0.08 <= t < nxt:
                sp = self.sprite(gi); p = (t - g[0][0] + 0.08) / 0.22
                pop_in(cv, sp, x, bottom - sp.height, 1, 0, 1) if p >= 1 else pop_in(cv, sp, x, bottom - sp.height, p * 0.42, 0, 0.42)
                return


# ------------------------------------------------------------------ 화면
class Painter:
    def __init__(self, d, day, S, card_path):
        self.d, self.day, self.S, self.card_path = d, day, S, card_path; self.cache = {}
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
        tile = self.c("mtile", lambda: date_tile(self.day, 112)); cv.alpha_composite(tile, (44, 92))
        t1 = self.c("h1", lambda: tag("CLOSING BRIEF", ORANGE, 40)); cv.alpha_composite(t1, (190, 112))
        t2 = self.c("h2", lambda: spr("@reddenva.us", F("ExtraBold", 32), (255, 255, 255)))
        cv.alpha_composite(t2, (190 - t2.info["pad"] + 6, 112 + t1.height + 2))

    def host(self, cv, sc, ts):
        st = self.c(("st", sc["pose"]), lambda: sticker(sc["pose"], 360))
        if not st: return
        bob = int(7 * math.sin(ts * 3.4))
        pop_in(cv, st, 30, 1170 + bob, ts, 0.0, 0.45)

    # --- 공통 섬네일 틀 (모든 시리즈 같은 자리: 날짜 아이콘 · 큰 제목 2줄 · 핵심 한 줄 · 스티커)
    def title(self, cv, t, sc):
        cv.alpha_composite(self.c("tdim", lambda: Image.new("RGBA", (W, H), (20, 14, 10, 90))))
        C = self.c("tcard", lambda: card(900, 1050, 60)); cv.alpha_composite(C, (center_x(C), 330 - 40))
        tile = self.c("ttile", lambda: date_tile(self.day, 230)); cv.alpha_composite(tile, (center_x(tile), 380))
        a = self.c("t1", lambda: spr("CLOSING", LG(170), NAVY)); b = self.c("t2", lambda: spr("BRIEF", LG(220), ORANGE))
        cv.alpha_composite(a, (center_x(a), 640)); cv.alpha_composite(b, (center_x(b), 800))
        sub = self.c("ts", lambda: spr("U.S. MARKET  ·  " + self.day.strftime("%a, %b ").upper() + str(self.day.day), F("ExtraBold", 40), SOFT))
        cv.alpha_composite(sub, (center_x(sub), 1040))
        h = self.d["hero"]; lab = self.c("tk", lambda: spr("NASDAQ", F("Black", 60), NAVY)); pp = self.c("tp", lambda: pct_pill(h["pct"], 60))
        x = (W - (lab.width - 32 + 20 + pp.width)) // 2
        cv.alpha_composite(lab, (x - 16, 1140 - 16 + 6)); cv.alpha_composite(pp, (x + lab.width - 32 + 20, 1140))
        st = self.c("tst", lambda: sticker(self.d.get("pose", "a05"), 330))
        if st: cv.alpha_composite(st, (center_x(st), 1290 + int(6 * math.sin(t * 3.2))))

    def hero(self, cv, t, sc):
        q = sc["data"]; C = self.c("hc", lambda: card(920, 580)); pop_in(cv, C, 40 - 40, 320 - 40, t, 0.05)
        if t < 0.2: return
        lab = self.c("hl", lambda: tag("NASDAQ", NAVY, 44)); pop_in(cv, lab, 110, 380, t, 0.2)
        k = ease((t - 0.3) / 0.9); val = q["prev"] + (q["last"] - q["prev"]) * k
        num = spr(f"{val:,.2f}", LG(150), NAVY); put(cv, num, 100, 470, t, 0.25, 0.3, 20)
        pp = self.c("hp", lambda: pct_pill(q["pct"], 70)); pop_in(cv, pp, 110, 650, t, 0.7)
        if t > 0.9: cv.alpha_composite(spark_img(q.get("spark") or [], 820, 150, q["pct"], ease((t - 0.9) / 1.0)), (90, 760))

    def pair(self, cv, t, sc):
        for i, q in enumerate(sc["data"]):
            y = 320 + i * 330; dl = 0.05 + i * 0.35
            C = self.c("pc", lambda: card(920, 290)); pop_in(cv, C, 0, y - 40, t, dl)
            if t < dl + 0.15: continue
            name = {"Semis (SOX)": "CHIP STOCKS", "Dow": "DOW"}.get(q["name"], q["name"].upper())
            lab = self.c(("pl", i), lambda: tag(name, NAVY if i == 0 else ORANGE, 38)); pop_in(cv, lab, 100, y + 40, t, dl + 0.15)
            num = self.c(("pn", i), lambda: spr(f"{q['last']:,.{0 if q['last'] > 10000 else 2}f}", LG(104), NAVY)); put(cv, num, 92, y + 110, t, dl + 0.2, 0.3, 20)
            pp = self.c(("pp", i), lambda: pct_pill(q["pct"], 54)); pop_in(cv, pp, 590, y + 46, t, dl + 0.45)
            if t > dl + 0.5: cv.alpha_composite(spark_img(q.get("spark") or [], 330, 150, q["pct"], ease((t - dl - 0.5) / 0.9), line=6), (580, y + 125))

    def sectors(self, cv, t, sc):
        sec = sc["data"]; pick = sec[:3] + [x for x in sec[-2:] if x not in sec[:3]]
        C = self.c("sc", lambda: card(920, 150 + 112 * len(pick))); pop_in(cv, C, 0, 320 - 40, t, 0.05)
        if t < 0.2: return
        lab = self.c("sl", lambda: tag("SECTORS TODAY", NAVY, 40)); pop_in(cv, lab, 100, 370, t, 0.2)
        mx = max(abs(x["pct"]) for x in pick) or 1
        for i, q in enumerate(pick):
            y = 470 + i * 112; dl = 0.3 + i * 0.12
            if i == 0:
                star = self.c("star", lambda: tag("TOP", ORANGE, 30)); pop_in(cv, star, 820 - star.width, 380, t, 0.9)
            nm = self.c(("sn", i), lambda: spr(SECTOR_SHOW.get(q["name"], q["name"]), F("ExtraBold", 46), NAVY)); put(cv, nm, 100 - 16, y - 16, t, dl, 0.3, 20)
            pv = self.c(("sv", i), lambda: spr(f"{q['pct']:+.2f}%", F("Black", 50), col(q["pct"]))); put(cv, pv, 940 - pv.width + 16, y - 16, t, dl, 0.3, 20)
            bw = int(540 * abs(q["pct"]) / mx * ease((t - dl - 0.1) / 0.6))
            if bw > 2: ImageDraw.Draw(cv).rounded_rectangle([100, y + 64, 100 + bw, y + 82], 9, fill=col(q["pct"]) + (255,))

    def news(self, cv, t, sc):
        y = 320
        for i, n in enumerate(sc["data"]):
            def mk(n=n, big=(i == 0)):
                f = F("Black" if big else "ExtraBold", 68 if big else 48); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); lines, cur = [], ""
                for w in n["head"].split():
                    tr = (cur + " " + w).strip()
                    if d0.textlength(tr, font=f) > 780 and cur: lines.append(cur); cur = w
                    else: cur = tr
                lines.append(cur); lh = int(f.size * 1.2); top = 110 if big else 50
                C = card(920, top + lh * len(lines) + 90); d = ImageDraw.Draw(C)
                if big: C.alpha_composite(tag("IN THE NEWS", ORANGE, 36), (100, 80))
                for j, l in enumerate(lines): d.text((100, 40 + top + 20 + j * lh), l, font=f, fill=NAVY)
                d.text((100, 40 + top + 30 + len(lines) * lh), (n.get("src") or "").upper(), font=F("Bold", 28), fill=SOFT)
                return C
            C = self.c(("nc", i), mk); pop_in(cv, C, 0, y - 40, t, 0.05 + i * 0.45); y += C.height - 50

    def wx(self, cv, t, sc):
        w = sc["data"]; C = self.c("wc", lambda: card(920, 560)); pop_in(cv, C, 0, 320 - 40, t, 0.05)
        if t < 0.2: return
        lab = self.c("wl", lambda: tag("TOMORROW IN LA", NAVY, 42)); pop_in(cv, lab, 100, 370, t, 0.2)
        hi = self.c("wh", lambda: spr(f"{w['hi']}°", LG(250), ORANGE)); pop_in(cv, hi, 84, 450, t, 0.3, 0.5)
        lo = self.c("wlo", lambda: spr(f"low {w['lo']}°", F("ExtraBold", 54), SOFT)); put(cv, lo, 560, 520, t, 0.5, 0.3, 20)
        sky = self.c("ws", lambda: tag(w["sky"], (70, 140, 230), 50)); pop_in(cv, sky, 576, 620, t, 0.6)
        rn = self.c("wr", lambda: spr(f"rain {w['rain']}%", F("ExtraBold", 46), SOFT)); put(cv, rn, 560, 720, t, 0.7, 0.3, 20)

    def outro(self, cv, t, sc):
        cv.alpha_composite(self.c("odim", lambda: Image.new("RGBA", (W, H), (20, 14, 10, 80))))
        if self.card_path:
            def mk():
                im = Image.open(self.card_path).convert("RGBA"); k = 1040 / im.width; im = im.resize((1040, int(im.height * k)), Image.LANCZOS)
                m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 26, fill=255); im.putalpha(m)
                o = card(im.width, im.height, 26, (255, 255, 255)); o.alpha_composite(im, (40, 40)); return o
            c = self.c("oc", mk); pop_in(cv, c, center_x(c), 250, t, 0.05, 0.5)   # 형: 마지막 브리프 시트는 화면 가득 (글자가 작아서)
        fl = self.c("of", lambda: tag("Follow @reddenva.us", ORANGE, 44)); pop_in(cv, fl, center_x(fl), 130, t, 0.6)

    def frame(self, si, ts):
        sc = self.S[si]; cv = Image.new("RGBA", (W, H), (0, 0, 0, 0)); cv.alpha_composite(self.shade)
        getattr(self, sc["id"])(cv, ts, sc)
        if sc["id"] != "title":
            if sc["id"] != "outro": self.header(cv)
            if sc["id"] != "outro":  # 끝 장면은 브리프 시트만 크게
                self.host(cv, sc, ts)
                sc["bub"].draw(cv, ts - sc["v0"], 360, 1400)
        return cv


# ------------------------------------------------------------------ 합치기 (shorts_video.build와 같은 순서)
def pop_wav(path):
    run("-f", "lavfi", "-i", "aevalsrc='0.6*sin(2*PI*(420+1600*t)*t)*exp(-38*t)':s=44100:d=0.16", "-af", "afade=t=out:st=0.1:d=0.06", path)


def build(d, card_path, out, offline=False, voice="edge:en-US-AnaNeural", cache=None):
    day, S = scenes(d); tmp = tempfile.mkdtemp(prefix="cute-")
    for i, sc in enumerate(S):
        mp3 = os.path.join(tmp, f"v{i}.mp3")
        if offline: words, vlen = fake_words(sc["say"]); sc["mp3"] = None
        elif voice.startswith("kokoro:"): mp3 = mp3.replace(".mp3", ".wav"); words, vlen = kokoro_tts(sc["say"], voice[7:], mp3); sc["mp3"] = mp3
        else:
            try: words, vlen = tts(sc["say"], voice.split(":", 1)[-1], mp3, rate="+0%"); sc["mp3"] = mp3
            except Exception as e:  # MS 서버가 막히면 우리 러너의 Kokoro(C)로 대신
                print("::warning::edge 목소리 실패 → Kokoro:", e); mp3 = mp3.replace(".mp3", ".wav"); words, vlen = kokoro_tts(sc["say"], "af_heart", mp3); sc["mp3"] = mp3
        sc["v0"] = 0.3; sc["dur"] = round(max(sc.get("min", 2.4), sc["v0"] + vlen + 0.45), 2)
        sc["bub"] = Bubble(align(sc["say"], words)); print(f"  {sc['id']}: {sc['dur']:.2f}s  “{sc['say']}”")
    total = sum(s["dur"] for s in S); print(f"총 {total:.1f}초")
    used, parts = set(), []
    for i, sc in enumerate(S):
        part = os.path.join(tmp, f"bg{i}.mp4"); src, sl = None, 0
        cached = cache and os.path.join(cache, f"cute-{sc['id']}.mp4")
        if cached and os.path.exists(cached): src, sl = cached, duration(cached)
        elif sc["q"] and not offline:
            try:
                src, sl = pixabay(sc["q"], sc["dur"] + 3, used, tmp, i)
                if src and cache: os.makedirs(cache, exist_ok=True); shutil.copy(src, cached)
            except Exception as e: print("  배경 실패:", e)
        if not src and sc["id"] == "outro" and parts and not offline:
            src = (cache and os.path.join(cache, "cute-title.mp4")) or os.path.join(tmp, "src0.mp4"); src = src if os.path.exists(src) else None
        bg_clip(src, sl, sc["dur"], part, i); parts.append(part)
    lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    bg = os.path.join(tmp, "bg.mp4"); run("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", bg)
    P = Painter(d, day, S, card_path); silent = os.path.join(tmp, "silent.mp4")
    cmd = [ffmpeg(), "-y", "-v", "error", "-i", bg, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), silent]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE); starts, acc = [], 0.0
    for sc in S: starts.append(acc); acc += sc["dur"]
    for f in range(int(round(total * FPS))):
        t = f / FPS; si = max(i for i, s0 in enumerate(starts) if s0 <= t + 1e-6)
        pr.stdin.write(P.frame(si, t - starts[si]).tobytes())
    pr.stdin.close(); pr.wait()
    if pr.returncode: raise RuntimeError("ffmpeg overlay 실패")
    run("-i", silent, "-frames:v", "1", "-q:v", "2", out.replace(".mp4", "-cover.jpg"))
    pop = os.path.join(tmp, "pop.wav"); pop_wav(pop)
    ins, flt, k = [], [], 0
    for i, sc in enumerate(S):
        if sc.get("mp3"):
            ins += ["-i", sc["mp3"]]; ms = int((starts[i] + sc["v0"]) * 1000)
            flt.append(f"[{k + 1}:a]aresample=44100,adelay={ms}|{ms},apad[a{k}]"); k += 1
        if i > 0:  # 장면 바뀔 때 '뽁'
            ins += ["-i", pop]; ms = int(starts[i] * 1000) + 40
            flt.append(f"[{k + 1}:a]volume=0.35,adelay={ms}|{ms},apad[a{k}]"); k += 1
    music = None
    try:
        import bgm; bgm.ensure(); music = os.path.join(tmp, "bgm.wav"); bgm.render(f"{day}-shorts-cute", total, music, "light")
    except Exception as e: print("배경음악 건너뜀:", e)
    if music: ins += ["-i", music]; flt.append(f"[{k + 1}:a]volume=1.5,apad[m]")
    mix = "".join(f"[a{j}]" for j in range(k)) + ("[m]" if music else "")
    flt.append(f"{mix}amix=inputs={k + (1 if music else 0)}:normalize=0:duration=longest,atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    run("-i", silent, *ins, "-filter_complex", ";".join(flt), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", out)
    print("완성:", out, f"{total:.1f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True); ap.add_argument("--card"); ap.add_argument("--out", required=True)
    ap.add_argument("--offline", action="store_true"); ap.add_argument("--voice", default="edge:en-US-AnaNeural", help="형 12/5: 미국 = Ana(어린이), 한국 = Supertonic F2"); ap.add_argument("--cache")
    a = ap.parse_args(); d = json.load(open(a.json, encoding="utf-8"))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    build(d, a.card, a.out, a.offline, a.voice, a.cache)


if __name__ == "__main__":
    main()
