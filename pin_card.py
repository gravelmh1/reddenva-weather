"""핀터레스트용 세로 핀 1000x1500 (미국판, 형 12/29 "핀터레스트는 관리 왜 안 해"): 사진 + 큰 제목 + 블로그 주소.
릴스용 레시피 카드를 그대로 올리면 사진이 없어 안 눌러 봐서, 메뉴·도시마다 사진 핀을 한 장씩 만든다.
사진 = Pixabay 무료 사진. data/pin_photos.json에 사람이 고른 번호가 있으면 그것, 없으면(새 메뉴) 태그에 이름이 들어간 세로 사진 중 인기 1위.
맞는 사진이 없으면 만들지 않는다 → 블로그 피드가 그 글은 원래 카드로 올린다.
  PIXABAY_API_KEY=... python pin_card.py        # 없는 것만 만든다 → pins/{kind}-{key}.jpg
"""
import io, json, os, re, sys, unicodedata
from PIL import Image, ImageDraw, ImageOps
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
W, H = 1000, 1500
FILES = {"dessert": "desserts.json", "dish": "dishes.json"}
API = "https://pixabay.com/api/"
SKIPW = {"classic", "homemade", "fluffy", "creamy", "rich", "fudgy", "vanilla", "easy", "crispy", "one", "bowl", "and", "al", "e", "the", "bbq", "pan", "seared", "beef", "korean", "japanese", "portuguese"}
RAW = {"uncooked", "raw", "dry", "dough"}   # 완성된 요리가 아닌 재료 사진 (12/30 라자냐 핀에 마른 면 사진이 뽑혔음)


def js(*p): return json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))


def words(t):
    t = unicodedata.normalize("NFD", t.lower()); t = "".join(c for c in t if not unicodedata.combining(c))
    return [w[:-1] if w.endswith("s") and len(w) > 4 else w for w in re.findall(r"[a-z]+", t)]


def targets():
    out = []
    for kind, f in FILES.items():
        out += [(kind, k, d) for k, d in js("data", f).items() if k[0] != "_" and "us" in d.get("regions", ["us"])]
    return out + [("city", k, d) for k, d in js("data", "cities.json")["us"].items()]


def name(kind, d): return d["name_en"] if kind == "city" else d["en"]


def queries(kind, k, d):
    n = name(kind, d); core = " ".join(w for w in words(n) if w not in SKIPW) or n.lower()
    qs = [" ".join(words(n)), core] + [q for q in d.get("q_hero", []) if not q.startswith(("pb:", "px:"))][:2]
    return list(dict.fromkeys(qs))


def search(S, key, qs, n, orient="vertical"):
    seen, out = set(), []
    for q in qs:
        r = S.get(API, params={"key": key, "q": q[:100], "image_type": "photo", "orientation": orient, "safesearch": "true", "per_page": 30, "order": "popular"}, timeout=30); r.raise_for_status()
        for h in r.json().get("hits", []):
            if h["id"] not in seen and not h.get("isAiGenerated"): seen.add(h["id"]); out.append(h)
        if len(out) >= n: break
    return out[:n]


def photo(S, key, kind, k, d):
    """고른 번호가 있으면 그 사진. 없으면 이름 단어가 태그에 전부 있는 사진만 (엉뚱한 사진 방지). 없으면 None."""
    got = js("data", "pin_photos.json").get(kind, {}).get(k)
    if got == 0: return None
    if got:
        r = S.get(API, params={"key": key, "id": got}, timeout=30); r.raise_for_status(); hits = r.json().get("hits", [])
        return hits[0] if hits else None
    need = {w for w in words(name(kind, d)) if w not in SKIPW} or set(words(name(kind, d)))
    q = queries(kind, k, d)[:2]
    for h in search(S, key, q, 40) + search(S, key, q, 40, "horizontal"):
        tags = words(h["tags"])
        if need <= set(tags) and not RAW & set(tags) and h["imageWidth"] >= 1000: return h
    return None


def render(kind, d, img, out):
    from shorts_cute import CREAM, NAVY, ORANGE, SOFT, spr, fit_spr, tag, fit_tag, _max_size
    from shorts_video import sticker
    PH = 1010   # 사진 높이. 휴대폰 두 줄 화면에서도 음식이 먼저 보이게 위 2/3
    im = Image.new("RGBA", (W, H), CREAM + (255,))
    cy = 0.7 if kind != "city" and img.height > img.width * 1.2 else 0.5   # 세로 음식 사진은 음식이 아래쪽에 있는 경우가 많다
    im.paste(ImageOps.fit(img.convert("RGB"), (W, PH), Image.LANCZOS, centering=(0.5, cy)), (0, 0))
    dr = ImageDraw.Draw(im); dr.rectangle([0, PH, W, PH + 10], fill=ORANGE + (255,))
    city = kind == "city"
    info = d.get("info_en", ""); easy = "EASY " if info.startswith("Easy") else ""
    kick = "CITY GUIDE" if city else easy + ("DESSERT RECIPE" if kind == "dessert" else "DINNER RECIPE")
    im.alpha_composite(tag(kick, NAVY, 44), (46, PH - 38))
    st = sticker("a12", 190)
    if st: im.alpha_composite(st, (W - st.width - 40, PH - 150))
    t = "".join(c for c in unicodedata.normalize("NFD", name(kind, d).upper()) if not unicodedata.combining(c))
    ws = t.split(); lines = [t]
    if len(ws) > 1 and _max_size(t, 900, 150) < 120:   # 한 줄이면 작아지는 제목은 두 줄로 고르게
        lines = min(([" ".join(ws[:i]), " ".join(ws[i:])] for i in range(1, len(ws))), key=lambda p: max(map(len, p)))
    size = min(_max_size(l, 900, 150 if len(lines) == 1 else 124) for l in lines)
    sp = [spr(l, size, NAVY, big=True) for l in lines]
    sub = " · ".join(s["name_en"] for s in d["spots"][:3]) if city else " · ".join(info.split(" · ")[1:] or [info])
    sb = [fit_spr(sub, 40, 910, fill=SOFT)]
    th = sum(s.height - 14 for s in sp) + 12 + sum(s.height - 18 for s in sb); y = PH + 44 + max(0, (H - 150 - PH - 44 - th) // 2)
    for s in sp: im.alpha_composite(s, (34, y)); y += s.height - 14
    y += 12
    for s in sb: im.alpha_composite(s, (34, y)); y += s.height - 18
    im.alpha_composite(fit_tag(("See the guide" if city else "Get the full recipe") + " at reddenva.com", 40, 780, bg=ORANGE), (46, H - 122))
    im.convert("RGB").save(out, quality=88, optimize=True, progressive=True)


def main():
    import requests
    key = os.environ["PIXABAY_API_KEY"].strip(); S = requests.Session(); n = 0
    os.makedirs(os.path.join(ROOT, "pins"), exist_ok=True)
    for kind, k, d in targets():
        out = os.path.join(ROOT, "pins", f"{kind}-{k}.jpg")
        if os.path.exists(out): continue
        try:
            h = photo(S, key, kind, k, d)
            if not h: print("맞는 사진 없음 → 원래 카드 사용:", kind, k); continue
            r = S.get(h.get("largeImageURL") or h["webformatURL"], timeout=40); r.raise_for_status()
            render(kind, d, Image.open(io.BytesIO(r.content)), out); n += 1; print("핀:", kind, k, h["id"], h["tags"][:60])
        except Exception as e: print(f"::warning::핀 실패 {kind} {k}: {str(e).replace(key, '***')[:200]}")   # 하나 실패해도 나머지는 계속
    print("새 핀", n)


if __name__ == "__main__":
    main()
