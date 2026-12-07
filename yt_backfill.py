"""놓친 쇼츠 한 편을 나중에 올린다 (YouTube 연결 전에 지나간 릴스 등).

  python yt_backfill.py --region us --kind wrap --date 2026-12-05 --slot wrap

- 영상 = releases/reels/{kind}-{region}-{date}.mp4 (Instagram에 올린 것과 같은 파일), 캡션 = out/{kind}-{region}-latest.json
- 중복 금지: state/{region}_yt_bf_{kind}_{date}.txt 가 있으면 건너뜀. 같은 날이면 state/{region}_yt_{slot}.txt도 기록(자동 실행이 다시 올리지 않게).
"""
import argparse, json, os, re
import requests
import yt_post

ap = argparse.ArgumentParser()
ap.add_argument("--region", required=True); ap.add_argument("--kind", required=True)
ap.add_argument("--date", required=True); ap.add_argument("--slot", default="")
ap.add_argument("--thumb-only", default="", help="이미 올린 영상 ID: 섬네일만 인스타 표지로 바꿈")
a = ap.parse_args()
cover = f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'gravelmh1/reddenva-weather')}/releases/download/reels/{a.kind}-{a.region}-{a.date}.jpg"
if a.thumb_only == "all":   # 밀린 섬네일 전부 다시 시도
    yt_post.retry_thumbs(yt_post.access_token(a.region), a.region); raise SystemExit(0)
if a.thumb_only:
    yt_post.set_thumb(yt_post.access_token(a.region), a.thumb_only, cover); raise SystemExit(0)
if a.kind not in yt_post.YT_KINDS:
    raise SystemExit(f"쇼츠 대상 아님: {a.kind}")
mark = f"state/{a.region}_yt_bf_{a.kind}_{a.date}.txt"
sf = f"state/{a.region}_yt_{a.slot or a.kind}.txt"
if os.path.exists(mark) or (os.path.exists(sf) and open(sf).read().strip() == a.date):
    print("이미 올림 → 건너뜀"); raise SystemExit(0)
meta = json.load(open(f"out/{a.kind}-{a.region}-latest.json", encoding="utf-8"))
cap = meta.get("caption", "") if meta.get("date") == a.date else ""
if not cap:
    raise SystemExit("그날 캡션을 못 찾음")
url = f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'gravelmh1/reddenva-weather')}/releases/download/reels/{a.kind}-{a.region}-{a.date}.mp4"
os.makedirs("reel_out", exist_ok=True); path = f"reel_out/yt-bf-{a.region}.mp4"
with requests.get(url, stream=True, timeout=120) as r:
    r.raise_for_status()
    with open(path, "wb") as f:
        for c in r.iter_content(1 << 20): f.write(c)
token = yt_post.access_token(a.region)
if not token:
    raise SystemExit("YouTube 토큰 없음")
import yt_meta
pid = yt_meta.playlist_for(token, a.region, a.kind)
m = yt_meta.build(a.kind, a.region, cap, a.date, pid)
vid = yt_post.upload(token, path, m["title"], m["description"], "ko" if a.region == "kr" else "en", m["tags"], m["categoryId"])
print(f"YouTube Shorts 게시 완료: https://youtube.com/shorts/{vid}")
yt_meta.add_to_playlist(token, pid, vid); yt_meta.remember(a.region, vid, a.kind, a.date)
yt_post.set_thumb(token, vid, cover, a.region)
os.makedirs("state", exist_ok=True); open(mark, "w").write(vid)
if a.slot: open(sf, "w").write(a.date)
lp = f"state/links-{a.region}.json"
d = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
d.setdefault(f"{a.slot or a.kind}-{a.date}", {})["youtube"] = f"https://youtube.com/shorts/{vid}"
json.dump(d, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
