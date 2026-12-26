"""덴바 픽템 카드 (릴스 끝 장면 + Threads용 한 장). 1080x1350 크림색, 쿠팡 대표 사진 하나 + 이름 + 한 줄.
가격·링크는 넣지 않음 (형 규칙: 가격 X, 링크는 프로필 → 블로그 덴바 픽템).
  python pick_card.py kitchen spatula out.jpg
"""
import io, json, os, sys
import requests
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
from shorts_cute import CREAM, NAVY, ORANGE, SOFT, spr, fit_spr, tag, wrap, ko_clean
from shorts_video import sticker

W, H = 1080, 1350
PINK = (232, 87, 122)
SLOT_KO = {"kitchen": "주방", "living": "리빙", "gadget": "아이디어 가전"}


def load(slot, key=None):
    d = json.load(open(os.path.join(ROOT, "data", "picks-kr.json"), encoding="utf-8"))[slot]
    return d if key is None else next(x for x in d if x["key"] == key)


def photo(url, path):
    """쿠팡 대표 사진 받기 (한 번 받으면 다시 안 받음)."""
    if not os.path.exists(path):
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"}); r.raise_for_status()
        Image.open(io.BytesIO(r.content)).convert("RGB").save(path, quality=94)
    return path


def render(slot, key, out, img_path):
    p = load(slot, key)
    im = Image.new("RGBA", (W, H), CREAM + (255,)); dr = ImageDraw.Draw(im)
    im.alpha_composite(tag(f"덴바 픽템 · {SLOT_KO[slot]}", PINK, 40), (60, 70))
    im.alpha_composite(spr("@reddenva.kr", 30, SOFT), (52, 132))
    # 제품 사진: 흰 카드 위에 크게
    ph = Image.open(img_path).convert("RGB"); s = 640; ph.thumbnail((s, s), Image.LANCZOS)
    box = Image.new("RGBA", (720, 720), (0, 0, 0, 0)); sh = Image.new("RGBA", box.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([20, 34, 700, 714], 36, fill=(0, 0, 0, 70)); box.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    ImageDraw.Draw(box).rounded_rectangle([20, 20, 700, 700], 36, fill=(255, 255, 255, 255))
    box.paste(ph, (20 + (680 - ph.width) // 2, 20 + (680 - ph.height) // 2))
    im.alpha_composite(box, ((W - 720) // 2, 190))
    y = 190 + 720 + 6
    nm = fit_spr(p["name"], 96, 960, fill=NAVY); im.alpha_composite(nm, ((W - nm.width) // 2, y)); y += nm.height - 14
    for l in wrap(ko_clean(p["why"]), 42, 900)[:2]:
        s2 = spr(l, 42, SOFT); im.alpha_composite(s2, ((W - s2.width) // 2, y)); y += s2.height - 18
    cta = tag("제품 정보는 프로필 링크 → 덴바 픽템", NAVY, 36); im.alpha_composite(cta, ((W - cta.width) // 2, H - cta.height - 70))
    st = sticker("a05", 170)
    if st: im.alpha_composite(st, (W - st.width - 40, 40))
    ImageDraw.Draw(im).rounded_rectangle([28, 28, W - 28, H - 28], 40, outline=(246, 201, 214), width=6)
    im.convert("RGB").save(out, quality=92); print("픽템 카드:", out)
    return out


if __name__ == "__main__":
    sl, k, o = sys.argv[1:4]
    p = load(sl, k); ip = photo(p["img"], f"/tmp/pick-{k}.jpg"); render(sl, k, o, ip)
