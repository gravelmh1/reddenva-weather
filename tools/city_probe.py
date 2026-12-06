"""도시 검색어별 Pixabay 영상 (태그에 단어 전부, 8초 이상). 사용: python tools/city_probe.py [--list] [검색어...]
--list: 영상 번호·페이지 주소·태그를 전부 출력 (장면에 쓸 영상을 직접 고를 때, cities.json에 pb:번호)."""
import os, sys, time, requests
key = os.environ["PIXABAY_API_KEY"]; lst = "--list" in sys.argv
for q in [a for a in sys.argv[1:] if a != "--list"]:
    time.sleep(0.7)
    try:
        hits = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 200, "safesearch": "true"}, timeout=30).json().get("hits", [])
    except Exception as e: print(q, "오류", e); continue
    kw = set(q.split()); good = [h for h in hits if kw <= set(" ".join(t.strip().lower() for t in h["tags"].split(",")).split()) and h["duration"] >= 8]
    sharp = [h for h in good if (h["videos"].get("large") or {}).get("height", 0) >= 1920]
    print(f"{q:22s} {len(good):4d}  선명 {len(sharp):3d}  | " + " / ".join(h["tags"][:50] for h in sharp[:3]))
    if lst:
        for h in (hits if not good else good):
            b = h["videos"].get("large") or {}
            print(f"   #{h['id']} {b.get('width')}x{b.get('height')} {h['duration']}s {h['pageURL']} | {h['tags']}")
