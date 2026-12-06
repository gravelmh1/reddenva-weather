"""도시 검색어별 Pixabay 영상 수 (태그에 단어 전부, 8초 이상, 선명) + 상위 3개 태그. 사용: python tools/city_probe.py [검색어...]"""
import os, sys, requests
key = os.environ["PIXABAY_API_KEY"]
import time
for q in sys.argv[1:]:
    time.sleep(0.7)
    try:
        hits = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 200, "safesearch": "true"}, timeout=30).json().get("hits", [])
    except Exception as e: print(q, "오류", e); continue
    kw = set(q.split()); good = [h for h in hits if kw <= set(" ".join(t.strip().lower() for t in h["tags"].split(",")).split()) and h["duration"] >= 8]
    sharp = [h for h in good if (h["videos"].get("large") or {}).get("height", 0) >= 1920]
    print(f"{q:22s} {len(good):4d}  선명 {len(sharp):3d}  | " + " / ".join(h["tags"][:50] for h in sharp[:3]))
