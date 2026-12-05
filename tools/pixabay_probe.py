"""아기 동물 검색어별 Pixabay 영상 수 (태그에 단어 전부 포함, 4초 이상). 사용: python tools/pixabay_probe.py"""
import os, sys, requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cute_scenes import BABY_POOL
key = os.environ["PIXABAY_API_KEY"]
EXTRA = ["otter", "otters", "hedgehog", "hamster", "baby monkey", "koala", "red panda", "seal pup", "baby seal", "fawn", "cub", "puppy dog", "golden retriever puppy", "baby chicken", "gosling", "cygnet", "kid goat", "llama", "alpaca", "capybara", "guinea pig", "panda", "penguin", "baby duck"]
for q in [x for p in BABY_POOL for x in p[2]] + EXTRA:
    hits = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 200, "safesearch": "true"}, timeout=30).json().get("hits", [])
    kw = set(q.split()); good = [h for h in hits if kw <= set(" ".join(t.strip().lower() for t in h["tags"].split(",")).split()) and h["duration"] >= 4]
    print(f"{q:25s} {len(good):4d}")
