"""오늘의 도시 카드 (릴스 끝 장면 + Threads/블로그용 한 장). 1080 폭 크림색.
  python city_card.py paris kr out.jpg [2026-12-08]
"""
import datetime as dt, json, os, sys
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
from shorts_cute import CREAM, NAVY, ORANGE, SOFT, spr, fit_spr, tag, wrap, date_tile, ko_clean
from shorts_video import sticker

W, H = 1080, 1440
BLUE = (52, 120, 235)


def load(region, key):
    return json.load(open(os.path.join(ROOT, "data", "cities.json"), encoding="utf-8"))[region][key]


def render(key, region, out, day=None):
    d = load(region, key); ko = region == "kr"; day = day or dt.date.today(); L = "ko" if ko else "en"
    im = Image.new("RGBA", (W, H), CREAM + (255,)); dr = ImageDraw.Draw(im)
    im.alpha_composite(date_tile(day, 150, ko), (50, 50))
    im.alpha_composite(tag("오늘의 도시" if ko else "CITY OF THE DAY", ORANGE, 40), (230, 70))
    im.alpha_composite(spr("@reddenva.kr" if ko else "@reddenva.us", 30, SOFT), (222, 132))
    nm = fit_spr(d["name_" + L] if ko else d["name_" + L].upper(), 112, 760, fill=NAVY, big=not ko); im.alpha_composite(nm, (44, 220))
    y = 220 + nm.height - 10
    sub = fit_spr(f"{d['where_' + L]}  ·  {d['line_' + L]}", 40, 960, fill=SOFT); im.alpha_composite(sub, (46, y)); y += sub.height + 10
    im.alpha_composite(tag("가볼 곳" if ko else "WHERE TO GO", NAVY, 36), (60, y)); y += 86
    for i, sp in enumerate(d["spots"]):
        dr.ellipse([62, y + 10, 122, y + 70], fill=ORANGE + (255,))
        n = spr(str(i + 1), 40, (255, 255, 255), "Black"); im.alpha_composite(n, (92 - n.width // 2, y + 40 - n.height // 2))
        t = fit_spr(sp["name_" + L], 44, 860, fill=NAVY, weight="Black"); im.alpha_composite(t, (140, y - 4)); y += t.height - 22
        for l in wrap(ko_clean(sp[L]), 34, 860)[:2]:
            s = spr(l, 34, SOFT); im.alpha_composite(s, (140, y)); y += s.height - 20
        y += 20
    im.alpha_composite(tag("알고 가요" if ko else "GOOD TO KNOW", NAVY, 36), (60, y)); y += 86
    tags = [tag(a, BLUE, 32) for a, _ in d["know_" + L]]; tw = max(t.width for t in tags)
    for ta, (a, b) in zip(tags, d["know_" + L]):
        im.alpha_composite(ta, (60, y))
        s = fit_spr(b, 38, 960 - 80 - tw, fill=NAVY); im.alpha_composite(s, (60 + tw + 18, y + (ta.height - s.height) // 2)); y += max(ta.height, s.height - 20) + 8
    st = sticker("a16", 200)
    if st: im.alpha_composite(st, (W - st.width - 36, 30))
    h = min(H, max(1080, y + 60)); im = im.crop((0, 0, W, h))
    ImageDraw.Draw(im).rounded_rectangle([28, 28, W - 28, h - 28], 40, outline=(240, 200, 160), width=6)
    im.convert("RGB").save(out, quality=92); print("도시 카드:", out, "높이 사용", y)
    return out


if __name__ == "__main__":
    k, r, o = sys.argv[1:4]
    render(k, r, o, dt.date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else None)
