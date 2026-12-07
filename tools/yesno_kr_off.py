"""형 12/7: 한국판 YES OR NO 끔 → 12/7 올라간 Threads 글·유튜브 쇼츠 지우기 (인스타는 형이 직접 지움, API 삭제 불가)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests, yt_post

L = json.load(open("state/links-kr.json", encoding="utf-8")).get("yesno-2026-12-07", {}); print("링크:", L)
tok = yt_post.access_token("kr")
vid = (re.search(r"shorts/([\w-]+)", L.get("youtube", "")) or [None, None])[1]
if tok and vid:
    r = requests.delete("https://www.googleapis.com/youtube/v3/videos", params={"id": vid}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    print("유튜브 삭제:", vid, r.status_code, r.text[:300])
tt = os.environ.get("THREADS_TOKEN_KR", "").strip(); code = (re.search(r"/post/([\w-]+)", L.get("threads", "")) or [None, None])[1]
if tt and code:
    j = requests.get("https://graph.threads.net/v1.0/me/threads", params={"fields": "id,permalink", "limit": 50}, headers={"Authorization": f"Bearer {tt}"}, timeout=30).json()
    mid = next((m["id"] for m in j.get("data", []) if code in (m.get("permalink") or "")), None)
    print("Threads 글 id:", mid)
    if mid:
        r = requests.delete(f"https://graph.threads.net/v1.0/{mid}", headers={"Authorization": f"Bearer {tt}"}, timeout=30)
        print("Threads 삭제:", r.status_code, r.text[:300])
