"""시험용: 저장된 hobby-data(reel_in)에 실제 책 표지·넷플릭스 포스터를 붙인다 (게시 X)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import books, netflix, reel_data, requests, re
try:  # 알라딘 검색 구조 확인용
    t = requests.get("https://www.aladin.co.kr/search/wsearchresult.aspx", params={"SearchTarget": "Book", "SearchWord": "운수 좋은 날 현진건"}, headers=books.UA, timeout=20).text
    print("알라딘 검색", len(t), "ss_book_box" in t, re.findall(r"image\.aladin\.co\.kr/product/[^\"' >]+", t)[:3])
except Exception as e: print("알라딘 검색 실패", e)

for r in ("kr", "us"):
    try:
        d = reel_data.load("books", r)
        if d:
            lst = books.aladin_list() if r == "kr" else books.nyt_list()
            b = next((x for x in lst if x["title"] == d["c"]["title"]), {"title": d["c"]["title"], "author": d["c"].get("author", "")})
            ph = books.cover_photo(b, r); d["weeks"] = b.get("weeks")
            reel_data.save("books", r, d, photos=ph)
    except Exception as e: print("books", r, type(e).__name__, e)
    try:
        d = reel_data.load("netflix", r)
        if d:
            q = d["c"]["title"]
            reel_data.save("netflix", r, d, photos=netflix.tmdb_photos(q, r))
    except Exception as e: print("netflix", r, type(e).__name__, e)

import news
for r in ("kr", "us"):
    try:
        d = reel_data.load("news", r)
        if d:
            ph, cr = news.real_photos(d["c"]["items"], r); d["credits"] = cr
            reel_data.save("news", r, d, photos=ph)
    except Exception as e: print("news", r, type(e).__name__, e)

import trips, trips_data
for r in ("kr", "us"):
    try:
        d = reel_data.load("trip", r)
        if d:
            sp = next((x for x in (trips_data.KR if r == "kr" else trips_data.US) if x["name"] == d["spot"]["name"]), d["spot"])
            d.update(trips.real_video(sp, r)); reel_data.save("trip", r, d)
    except Exception as e: print("trip", r, type(e).__name__, e)
