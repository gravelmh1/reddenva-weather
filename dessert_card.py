"""오늘의 디저트 레시피 카드 (릴스 끝 장면 + Threads/블로그용 한 장). 1080x1440 크림색.
  python dessert_card.py gingerbread kr out.jpg [2026-12-06]
"""
import datetime as dt, json, os, sys
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
from shorts_cute import CREAM, NAVY, ORANGE, SOFT, spr, fit_spr, tag, wrap, date_tile, ko_clean
from shorts_video import sticker

W, H = 1080, 1440
BROWN = (122, 72, 40)


FILES = {"dessert": "desserts.json", "dish": "dishes.json"}   # 오늘의 요리(형 12/14)도 같은 카드
TAGS = {"dessert": ("오늘의 디저트", "TODAY'S DESSERT"), "dish": ("오늘의 요리", "WHAT'S FOR DINNER?")}


def load(key, kind="dessert"):
    return json.load(open(os.path.join(ROOT, "data", FILES[kind]), encoding="utf-8"))[key]


def render(key, region, out, day=None, kind="dessert"):
    d = load(key, kind); ko = region == "kr"; day = day or dt.date.today(); L = "ko" if ko else "en"
    im = Image.new("RGBA", (W, H), CREAM + (255,)); dr = ImageDraw.Draw(im)
    im.alpha_composite(date_tile(day, 150, ko), (50, 50))
    im.alpha_composite(tag(TAGS[kind][0 if ko else 1], ORANGE, 40), (230, 70))
    im.alpha_composite(spr("@reddenva.kr" if ko else "@reddenva.us", 30, SOFT), (222, 132))
    nm = fit_spr(d[L] if ko else d[L].upper(), 104, 960, fill=NAVY, big=not ko); im.alpha_composite(nm, (44, 220))
    y = 220 + nm.height - 10
    info = fit_spr(d["info_" + L], 40, 960, fill=SOFT); im.alpha_composite(info, (46, y)); y += info.height + 16
    # 재료 (두 줄 칸)
    im.alpha_composite(tag("재료" if ko else "INGREDIENTS", NAVY, 36), (60, y)); y += 80
    ing = d["ing_" + L]; half = (len(ing) + 1) // 2; y0 = y
    for c, col in enumerate((ing[:half], ing[half:])):
        yy = y0
        for x in col:
            s = fit_spr(x, 36, 430, fill=NAVY); x0 = 60 + c * 500
            dr.ellipse([x0 + 4, yy + s.height // 2 - 7, x0 + 18, yy + s.height // 2 + 7], fill=ORANGE + (255,))
            im.alpha_composite(s, (x0 + 20, yy)); yy += s.height - 20
        y = max(y, yy)
    y += 24
    im.alpha_composite(tag("만드는 법" if ko else "HOW TO", NAVY, 36), (60, y)); y += 84
    for i, st in enumerate(d["steps"]):
        dr.ellipse([62, y + 14, 122, y + 74], fill=ORANGE + (255,))
        n = spr(str(i + 1), 40, (255, 255, 255), "Black"); im.alpha_composite(n, (92 - n.width // 2, y + 44 - n.height // 2))
        lines = wrap(ko_clean(st[L]), 36, 860)[:3]
        for l in lines:
            s = spr(l, 36, NAVY); im.alpha_composite(s, (140, y + 4)); y += s.height - 20
        y = max(y, y) + 18
    tip = d["tip_" + L]; y += 6
    for l in wrap(ko_clean(tip), 38, 780)[:2]:
        s = spr(l, 36, BROWN); im.alpha_composite(s, (50, y)); y += s.height - 18
    st = sticker("a12", 190)
    if st: im.alpha_composite(st, (W - st.width - 36, 36))
    h = min(H, max(1080, y + 60)); im = im.crop((0, 0, W, h))
    ImageDraw.Draw(im).rounded_rectangle([28, 28, W - 28, h - 28], 40, outline=(240, 200, 160), width=6)
    im.convert("RGB").save(out, quality=92); print("레시피 카드:", out, "높이 사용", y)
    return out


if __name__ == "__main__":
    k, r, o = sys.argv[1:4]
    render(k, r, o, dt.date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else None)
