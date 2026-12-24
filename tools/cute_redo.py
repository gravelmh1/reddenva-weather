"""새 컨셉 릴스(shorts_cute) 다시 만들어 올리기 — 아무 시리즈나 (12/12: 첫 화면 제목 박스 위치 바꾼 뒤 신기한 동물 상식 재게시).
cute-redo.yml이 먼저 그 시리즈 카드 스크립트를 --dry-run --force로 돌려 reel_in 재료를 만든다.
1) reel_in 재료로 새 영상 → Release 'reels' 같은 이름으로 교체
2) 유튜브: 새로 올리고 예전 쇼츠 지움
3) 인스타: 형이 앱에서 예전 게시물을 지울 때까지 기다렸다가(최대 50분) 새 릴스 게시 — 중복 금지. API로는 인스타 삭제가 안 됨."""
import argparse, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests
import reel_data, shorts_cute, reel, yt_post, publish, links
from ig_post import IG_IDS

ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True); ap.add_argument("--kind", required=True); ap.add_argument("--slot", default="weekly")
ap.add_argument("--wait-min", type=int, default=10)   # 12/23: 50분 기다리다 실패 → Actions 시간 낭비. 형이 지운 뒤 다시 실행
a = ap.parse_args(); R = a.region; K = a.kind
d = reel_data.load(K, R)
if not d: raise SystemExit("릴스 재료(reel_in)가 없음 → 다시 올리지 않음")
meta = json.load(open(f"out/{K}-{R}-latest.json", encoding="utf-8")); day = meta["date"]
lp = f"state/links-{R}.json"; L = json.load(open(lp, encoding="utf-8")); key = f"{a.slot}-{day}"; old = L.get(key, {})
print("예전 링크:", old)

stem = f"reel_out/{K}-{R}-{day}"; os.makedirs("reel_out", exist_ok=True)
shorts_cute.make(K, R, d, stem + ".mp4", stem + ".jpg")
bad = shorts_cute.cover_problem(stem + ".jpg")
if bad: raise SystemExit("표지 검사 실패 → 안 올림: " + bad)
vu, cu = reel.upload([stem + ".mp4", stem + ".jpg"]); print("새 영상:", vu)

# 유튜브: 새 쇼츠를 먼저 올리고(제목·설명은 yt_post와 같게) 예전 것을 지움
tok = yt_post.access_token(R)
if tok:
    import yt_meta, yt_topic
    oid = (re.search(r"shorts/([\w-]+)", old.get("youtube", "")) or [None, None])[1]
    pid = yt_meta.playlist_for(tok, R, K)
    m = yt_meta.build(K, R, meta.get("caption", ""), day, pid, ident=yt_topic.ident_from_post(K, meta))
    vid = yt_post.upload(tok, stem + ".mp4", m["title"], m["description"], "ko" if R == "kr" else "en", m["tags"], m["categoryId"])
    print("유튜브 새 쇼츠:", vid, m["title"]); L = json.load(open(lp, encoding="utf-8")); L.setdefault(key, {})["youtube"] = f"https://youtube.com/shorts/{vid}"
    json.dump(L, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if oid:
        r = requests.delete("https://www.googleapis.com/youtube/v3/videos", params={"id": oid}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        print("유튜브 예전 쇼츠 삭제:", oid, r.status_code, r.text[:200])
    try:
        yt_meta.add_to_playlist(tok, pid, vid); yt_post.wait_processed(tok, vid); yt_post.thank(tok, vid, R)
        yt_post.set_thumb(tok, vid, yt_post.yt_cover(cu) if m.get("topic") else cu, R)
    except Exception as e: print("::warning::재생목록·섬네일 실패:", e)

# 인스타: 예전 게시물이 지워질 때까지 기다림
os.environ[f"IG_USER_ID_{R.upper()}"] = IG_IDS[R]; token = os.environ[f"IG_TOKEN_{R.upper()}"]; B = publish.ig_base(token)
code = (re.search(r"/(?:reel|p)/([\w-]+)", old.get("instagram", "")) or [None, None])[1]
def present():
    j = requests.get(f"{B}/{IG_IDS[R]}/media", params={"fields": "permalink", "limit": 25}, headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
    return any(code and code in (m.get("permalink") or "") for m in j.get("data", []))
t0 = time.time()
while code and present():
    if time.time() - t0 > a.wait_min * 60: raise SystemExit("예전 인스타 게시물이 아직 있음 → 중복 막으려고 안 올림 (형이 지운 뒤 다시 실행)")
    print("예전 인스타 게시물이 아직 있음 → 형이 지우길 기다리는 중…"); time.sleep(30)
pid = publish.instagram_reel(R, vu, cu, meta["caption"]); print("인스타 새 릴스:", pid)
links.save(R, key, "instagram", pid)
