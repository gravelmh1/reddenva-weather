"""오늘의 AI 지식 / TODAY IN AI 캐러셀 4장 (1080x1350, 인스타 4:5). 크림색 + 남색 글 + 주황 라벨, 형 원본 스티커.
  1 표지: 위 = 실제 사진(Pixabay, 없으면 남색 무늬), 아래 3분의 1 = 날짜 아이콘 + 시리즈 + 큰 제목 (형 12/11 섬네일 규칙)
  2 오늘의 소식 + 알아두기 3개(번호)
  3 어떻게 되는 걸까?(원리, 쉬운 비유) + 알아둘 점(영향·한계) — 형 12/17: 광고 X, 중립적 지식
  4 한 장 정리: 제목·알아두기·원리·알아둘 점·출처 — 릴스 마지막 장면도 이 카드
"""
import io, os, sys
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
from shorts_cute import CREAM, NAVY, ORANGE, SOFT, BLUE, spr, fit_spr, tag, wrap, date_tile, ko_clean, title_fill
from shorts_video import sticker

W, H = 1080, 1350
LINE = (240, 200, 160)
SERIES = ("오늘의 AI 지식", "TODAY IN AI")
# 형 12/20: 화요일 바뀌는 법과 세금, 수요일 피부 상식도 같은 틀 → c["_labels"](explainer.labels)가 있으면 그 이름표를 씀
AI_L = {True: dict(series=SERIES[0], what="오늘의 소식", points="알아두기", know="어떻게 되는 걸까?", know_short="어떻게?", note="알아둘 점", src="출처", save="저장해 두고 다시 보기",
                  sticker=("a03", "a14", "a19", "a16"), fallback_q=["smartphone", "laptop"], topic="AI"),
        False: dict(series=SERIES[1], what="TODAY'S NEWS", points="KEY FACTS", know="HOW DOES IT WORK?", know_short="HOW IT WORKS", note="GOOD TO KNOW", src="Source", save="Save it for later",
                   sticker=("a03", "a14", "a19", "a16"), fallback_q=["smartphone", "laptop"], topic="AI")}


def L(c, ko):
    d = dict(AI_L[ko]); x = c.get("_labels") or {}
    d.update(x)
    if x: d["topic"] = x.get("topic") or d["series"]
    return d


def _base(ko, day, page, n=4, series=None):
    im = Image.new("RGBA", (W, H), CREAM + (255,)); dr = ImageDraw.Draw(im)
    t = tag(series or SERIES[0 if ko else 1], ORANGE, 38); im.alpha_composite(t, (60, 62))  # 형 12/20: 날짜 아이콘 없이
    im.alpha_composite(spr("@reddenva.kr" if ko else "@reddenva.us", 28, SOFT), (52, 62 + t.height - 4))
    pg = spr(f"{page}/{n}", 30, SOFT, "Bold"); im.alpha_composite(pg, (W - pg.width - 50, 70))
    dr.rounded_rectangle([26, 26, W - 26, H - 26], 40, outline=LINE, width=6)
    return im, dr


def _para(im, text, size, x, y, maxw, fill=NAVY, gap=24, maxl=6):
    for l in wrap(ko_clean(text), size, maxw)[:maxl]:
        s = spr(l, size, fill); im.alpha_composite(s, (x, y)); y += s.height - gap
    return y


def _photo(q):
    """표지 사진: Pixabay 이미지 (무료, 출처 표기 불필요). 실패하면 None."""
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key: return None
    import requests
    bad = {"robot", "android", "cyborg", "hologram", "3d", "render", "abstract", "brain", "illustration", "vector", "graphic", "text", "logo", "money", "bitcoin", "woman", "girl", "model",
           "panda", "animal", "wildlife", "zoo", "statue", "buddha", "hospital", "doctor", "massage", "bikini", "shell"}
    for qq in q:
        try:
            r = requests.get("https://pixabay.com/api/", params={"key": key, "q": qq, "image_type": "photo", "orientation": "horizontal", "per_page": 30, "safesearch": "true", "order": "popular"}, timeout=30)
            r.raise_for_status()
            for h in r.json().get("hits", []):
                tags = set(" ".join(t.strip().lower() for t in h.get("tags", "").split(",")).split())
                if tags & bad or h.get("imageWidth", 0) < 1600: continue
                b = requests.get(h["largeImageURL"], timeout=60).content
                print("  표지 사진:", qq, h["id"]); return Image.open(io.BytesIO(b)).convert("RGB")
        except Exception as e: print("  표지 사진 실패:", qq, str(e)[:60])
    return None


def _cover_bg(c):
    q = [" ".join(x) if isinstance(x, list) else x for x in (c.get("q") or [[]])[:2]] + [x for x in ((c.get("q") or [[]])[0] or [])] + L(c, True)["fallback_q"]
    ph = _photo([x for x in dict.fromkeys(q) if x])
    if ph is None:  # 남색 + 은은한 회로 점선
        ph = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(ph)
        for k in range(0, W, 60):
            for j in range(0, H, 60): d.ellipse([k + 28, j + 28, k + 32, j + 32], fill=(52, 66, 104))
        return ph
    k = max(W / ph.width, H / ph.height); ph = ph.resize((int(ph.width * k) + 1, int(ph.height * k) + 1), Image.LANCZOS)
    x0 = (ph.width - W) // 2; return ph.crop((x0, 0, x0 + W, H))


def cover(c, ko, day, out):
    im = _cover_bg(c).convert("RGBA")
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    for y in range(H):
        a = int(90 * (1 - y / 300) ** 1.4) if y < 300 else 0
        d.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    im.alpha_composite(sh)
    # 아래 3분의 1: 제목 박스 (격자 3:4 크롭선 안쪽, 좌우 40)
    bx, bw, bh = 40, W - 80, 470; by = H - 60 - bh
    box = Image.new("RGBA", (bw + 60, bh + 60), (0, 0, 0, 0)); bs = Image.new("RGBA", box.size, (0, 0, 0, 0))
    ImageDraw.Draw(bs).rounded_rectangle([30, 44, 30 + bw, 44 + bh], 50, fill=(0, 0, 0, 130)); box.alpha_composite(bs.filter(ImageFilter.GaussianBlur(16)))
    ImageDraw.Draw(box).rounded_rectangle([30, 30, 30 + bw, 30 + bh], 50, fill=title_fill(day) + (252,), outline=(255, 255, 255, 255), width=5)
    im.alpha_composite(box, (bx - 30, by - 30))
    t = tag(L(c, ko)["series"], ORANGE, 42); im.alpha_composite(t, (bx + 30, by + 110))  # 형 12/20: 날짜 아이콘 없이
    mw = bw - 80
    h1 = fit_spr(c["hook"] if ko else c["hook"].upper(), 112 if ko else 104, mw, fill=NAVY, big=not ko)
    y = by + 230; im.alpha_composite(h1, (bx + 24, y - 10)); y += h1.height - 30
    if c.get("hook2"):
        h2 = fit_spr(c["hook2"], 48, mw, fill=ORANGE); im.alpha_composite(h2, (bx + 26, y))
    st = sticker(L(c, ko)["sticker"][0], 250)
    if st: im.alpha_composite(st, (W - st.width - 20, by - st.height + 90))
    im.convert("RGB").save(out, quality=92); return out


def what(c, ko, day, out):
    lb = L(c, ko); im, dr = _base(ko, day, 2, series=lb["series"])
    st = sticker(lb["sticker"][1], 210)
    if st: im.alpha_composite(st, (W - st.width - 30, 150))
    br = tag(c.get("topic") or lb["topic"], NAVY, 40); im.alpha_composite(br, (60, 230))
    y = 320; im.alpha_composite(fit_spr(lb["what"], 76, 960, fill=ORANGE, big=not ko), (46, y)); y += 110
    y = _para(im, c["what"], 50 if ko else 44, 60, y, 920, NAVY, 22 if ko else 20) + 40
    for i, p in enumerate(c["points"][:3]):
        dr.rounded_rectangle([56, y, W - 56, y + 140], 32, fill=(255, 255, 255, 255), outline=LINE, width=4)
        dr.ellipse([84, y + 34, 156, y + 106], fill=ORANGE + (255,))
        n = spr(str(i + 1), 46, (255, 255, 255), "Black"); im.alpha_composite(n, (120 - n.width // 2, y + 70 - n.height // 2))
        ls = wrap(ko_clean(p), 44 if ko else 38, 760)[:2]; yy = y + 70 - (len(ls) * (58 if ko else 50)) // 2 - 4
        for l in ls:
            s = spr(l, 44 if ko else 38, NAVY); im.alpha_composite(s, (176, yy)); yy += 58 if ko else 50
        y += 164
    im.convert("RGB").save(out, quality=92); return out


def life(c, ko, day, out):
    lb = L(c, ko); im, dr = _base(ko, day, 3, series=lb["series"])
    st = sticker(lb["sticker"][2], 210)
    if st: im.alpha_composite(st, (W - st.width - 30, 140))
    y = 330; im.alpha_composite(fit_spr(lb["know"], 72 if ko else 64, 760, fill=ORANGE, big=not ko), (46, y)); y += 115
    y = _para(im, c["know"], 52 if ko else 46, 60, y, 940, NAVY, 22 if ko else 20) + 50
    # 알아둘 점 (영향·한계, 중립)
    ls = wrap(ko_clean(c["note"]), 46 if ko else 40, 880)[:5]; bh = 150 + len(ls) * (68 if ko else 60) + 30
    dr.rounded_rectangle([50, y, W - 50, y + bh], 44, fill=(255, 237, 222, 255), outline=ORANGE + (255,), width=7)
    im.alpha_composite(tag(lb["note"], ORANGE, 44), (90, y + 40)); yy = y + 140
    for l in ls:
        s = spr(l, 46 if ko else 40, NAVY); im.alpha_composite(s, (96, yy)); yy += 64 if ko else 56

    if y + bh < H - 150:
        sv = spr(lb["save"], 38, SOFT, "Bold"); im.alpha_composite(sv, (60, H - 130))
    im.convert("RGB").save(out, quality=92); return out


def recap(c, ko, day, out, k=1.0):
    """한 장 정리 (릴스 마지막 장면 + Threads 한 장). 글이 길면 글자를 줄여 다시 (스티커·출처와 안 겹치게)."""
    lb = L(c, ko); im, dr = _base(ko, day, 4, series=lb["series"]); f = lambda n: int(n * k)
    y = 220; h1 = fit_spr(c["hook"] if ko else c["hook"].upper(), 92 if ko else 84, 940, fill=NAVY, big=not ko); im.alpha_composite(h1, (44, y)); y += h1.height - 20
    if c.get("hook2"): s = fit_spr(c["hook2"], 44, 940, fill=ORANGE); im.alpha_composite(s, (48, y)); y += s.height
    y += 20; im.alpha_composite(tag(lb["points"], NAVY, 38), (60, y)); y += 86
    for p in c["points"][:3]:
        dr.ellipse([66, y + 26, 84, y + 44], fill=ORANGE + (255,)); y = _para(im, p, f(42 if ko else 38), 92, y, 900, NAVY, 20, 2) + 4
    y += 30; im.alpha_composite(tag(lb["know_short"], NAVY, 38), (60, y)); y += 86
    y = _para(im, c["know"], f(40 if ko else 36), 70, y, 930, NAVY, 20, 4) + 30
    im.alpha_composite(tag(lb["note"], ORANGE, 38), (60, y)); y += 86
    y = _para(im, c["note"], f(40 if ko else 36), 70, y, 760, NAVY, 20, 4) + 10
    if y > H - 120 and k > 0.7: return recap(c, ko, day, out, k - 0.06)
    src = f"{lb['src']}: " + c.get("src", "")
    s = fit_spr(src, 30, 700, fill=SOFT); im.alpha_composite(s, (60, H - 110))
    st = sticker(lb["sticker"][-1], 200)
    if st: im.alpha_composite(st, (W - st.width - 30, H - st.height - 34))
    print("  정리 카드 글 끝 y", y, "글자 배율", round(k, 2))
    im.convert("RGB").save(out, quality=92); return out


def render_all(c, region, stem, day):
    ko = region == "kr"
    return [cover(c, ko, day, f"{stem}-1.jpg"), what(c, ko, day, f"{stem}-2.jpg"), life(c, ko, day, f"{stem}-3.jpg"), recap(c, ko, day, f"{stem}-4.jpg")]


if __name__ == "__main__":
    import datetime as dt, json
    c = json.load(open(sys.argv[1], encoding="utf-8")); r = sys.argv[2]
    print(render_all(c, r, sys.argv[3], dt.date.fromisoformat(c.get("day") or dt.date.today().isoformat())))
