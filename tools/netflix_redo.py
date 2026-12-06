"""넷플릭스 릴스 다시 올리기 (형 12/6: 실제 포스터 없이 나간 걸 지우고 새로).
1) reel_in(netflix.py --dry-run --force가 TMDB 포스터와 함께 만든 재료)로 새 영상 → Release 'reels' 같은 이름으로 교체
2) 유튜브: 예전 쇼츠 지우고 새로 올림
3) 인스타: 형이 앱에서 예전 게시물을 지울 때까지 기다렸다가(최대 50분) 새 릴스 게시 — 중복 금지. API로는 인스타 삭제가 안 됨."""
import argparse, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests
import reel_data, shorts_cute, reel, yt_post, publish, links
from ig_post import IG_IDS

ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True); ap.add_argument("--slot", default="weekly")
ap.add_argument("--wait-min", type=int, default=50)
a = ap.parse_args(); R = a.region
d = reel_data.load("netflix", R)
if not d or not d.get("poster"): raise SystemExit("실제 포스터(TMDB) 재료가 없음 → 다시 올리지 않음")
meta = json.load(open(f"out/netflix-{R}-latest.json", encoding="utf-8")); day = meta["date"]
lp = f"state/links-{R}.json"; L = json.load(open(lp, encoding="utf-8")); key = f"{a.slot}-{day}"; old = L.get(key, {})
print("예전 링크:", old)

stem = f"reel_out/netflix-{R}-{day}"; os.makedirs("reel_out", exist_ok=True)
shorts_cute.make("netflix", R, d, stem + ".mp4", stem + ".jpg")
vu, cu = reel.upload([stem + ".mp4", stem + ".jpg"]); print("새 영상:", vu)

# 유튜브
tok = yt_post.access_token(R)
if tok:
    oid = (re.search(r"shorts/([\w-]+)", old.get("youtube", "")) or [None, None])[1]
    if oid:
        r = requests.delete("https://www.googleapis.com/youtube/v3/videos", params={"id": oid}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        print("유튜브 예전 쇼츠 삭제:", oid, r.status_code, r.text[:200])
    cap = meta.get("caption", ""); tags = [t.lstrip("#") for t in re.findall(r"#\S+", cap)] + ["Shorts", "RedDenva"]
    vid = yt_post.upload(tok, stem + ".mp4", yt_post.make_title(cap), yt_post.make_description(cap), "ko" if R == "kr" else "en", tags)
    print("유튜브 새 쇼츠:", vid); L = json.load(open(lp, encoding="utf-8")); L.setdefault(key, {})["youtube"] = f"https://youtube.com/shorts/{vid}"
    json.dump(L, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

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
