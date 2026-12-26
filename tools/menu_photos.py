"""블로그 메뉴 버튼용 사진 후보 받기 (형 12/25: 아이콘 메뉴가 이질감 → 전문적인 사진 버튼).
Pixabay 무료 사진(출처 표시 필요 없음)을 메뉴마다 몇 장 받아 menu/cand/ 에 저장. 사람이 골라 블로그 assets로 옮긴다.
  PIXABAY_API_KEY=... python tools/menu_photos.py
"""
import json, os, requests
Q = {
    "cook": ["home cooking kitchen", "baking cookies", "pasta cooking"],
    "living": ["cozy living room", "clean bathroom towels", "laundry folded"],
    "travel": ["seoul night", "travel city street", "beach travel"],
    "culture": ["books coffee", "movie night popcorn", "reading book"],
    "animal": ["puppy", "kitten", "baby rabbit"],
    "brief": ["newspaper coffee", "morning coffee laptop", "stock market screen"],
}
key = os.environ["PIXABAY_API_KEY"].strip()
os.makedirs("menu/cand", exist_ok=True); info = {}
for m, qs in Q.items():
    n = 0
    for q in qs:
        r = requests.get("https://pixabay.com/api/", params={"key": key, "q": q, "image_type": "photo", "orientation": "horizontal", "safesearch": "true", "per_page": 6, "order": "popular"}, timeout=30)
        r.raise_for_status()
        for h in r.json().get("hits", [])[:4]:
            f = f"menu/cand/{m}-{n:02d}.jpg"
            open(f, "wb").write(requests.get(h["webformatURL"], timeout=30).content)
            info[f] = {"q": q, "page": h["pageURL"], "tags": h["tags"]}; n += 1
json.dump(info, open("menu/cand/info.json", "w"), indent=1)
print(len(info), "장")
