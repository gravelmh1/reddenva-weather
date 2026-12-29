"""핀터레스트용 세로 핀 1000x1500 (미국판, 형 12/29 "핀터레스트는 관리 왜 안 해"): 사진 + 큰 제목 + 블로그 주소.
릴스용 레시피 카드를 그대로 올리면 사진이 없어 안 눌러 봐서, 메뉴·도시마다 사진 핀을 한 장씩 만든다.
사진 = Pixabay 무료 사진. data/pin_photos.json에 사람이 고른 번호가 있으면 그것, 없으면(새 메뉴) 태그에 이름이 들어간 세로 사진 중 인기 1위.
맞는 사진이 없으면 만들지 않는다 → 블로그 피드가 그 글은 원래 카드로 올린다.
  PIXABAY_API_KEY=... python pin_card.py        # 없는 것만 만든다 → pins/{kind}-{key}.jpg
"""
import hashlib, io, json, os, re, sys, unicodedata
from PIL import Image, ImageDraw, ImageOps
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
W, H = 1000, 1500
FILES = {"dessert": "desserts.json", "dish": "dishes.json"}
API = "https://pixabay.com/api/"
SKIPW = {"classic", "homemade", "fluffy", "creamy", "rich", "fudgy", "vanilla", "easy", "crispy", "one", "bowl", "and", "al", "e", "the", "bbq", "pan", "seared", "beef", "korean", "japanese", "portuguese"}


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
