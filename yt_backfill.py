"""놓친 쇼츠 한 편을 나중에 올린다 (YouTube 연결 전에 지나간 릴스 등).

  python yt_backfill.py --region us --kind wrap --date 2026-12-05 --slot wrap

- 영상 = releases/reels/{kind}-{region}-{date}.mp4 (Instagram에 올린 것과 같은 파일), 캡션 = out/{kind}-{region}-latest.json
- 중복 금지: state/{region}_yt_bf_{kind}_{date}.txt 가 있으면 건너뜀. 채널에 같은 제목이 이미 있어도 건너뜀. state/{region}_yt_{slot}.txt도 기록(자동 실행이 다시 올리지 않게).
- daily_check.py가 '유튜브만 빠짐'일 때 yt-backfill.yml로 부름 (12/27)
"""
import argparse, datetime as dt, json, os
from zoneinfo import ZoneInfo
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
slot = a.slot or a.kind
mark = f"state/{a.region}_yt_bf_{a.kind}_{a.date}.txt"
sf = f"state/{a.region}_yt_{slot}.txt"
lp = f"state/links-{a.region}.json"
rec = lambda p: open(p, encoding="utf-8").read().strip() if os.path.exists(p) else ""
links = lambda: json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
if rec(mark) or rec(sf) == a.date or links().get(f"{slot}-{a.date}", {}).get("youtube"):
    print("이미 올림 → 건너뜀"); raise SystemExit(0)
meta = json.load(open(f"out/{a.kind}-{a.region}-latest.json", encoding="utf-8"))
cap = meta.get("caption", "") if meta.get("date") == a.date else ""
if not cap:
    raise SystemExit("그날 캡션을 못 찾음")
token = yt_post.access_token(a.region)
if not token:
    raise SystemExit("YouTube 토큰 없음")
import claim, yt_meta, yt_topic


def on_channel(title):
    """채널에 그날 이후 같은 제목의 영상이 이미 있으면 그 ID (올라갔는데 기록만 빠진 경우 중복 금지). 확인을 못 하면 예외 → 올리지 않음."""
    h = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{yt_meta.API}/channels", params={"part": "contentDetails", "mine": "true"}, headers=h, timeout=30); r.raise_for_status()
    up = r.json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    r = requests.get(f"{yt_meta.API}/playlistItems", params={"part": "snippet", "playlistId": up, "maxResults": 50}, headers=h, timeout=30); r.raise_for_status()
    start = dt.datetime.combine(dt.date.fromisoformat(a.date), dt.time(), ZoneInfo(yt_post.weather.REGIONS[a.region]["tz"]))
    sns = [it["snippet"] for it in r.json().get("items", [])]
    print(f"채널 최근 영상 {len(sns)}편 확인")
    return next((s["resourceId"]["videoId"] for s in sns if s["title"].strip() == title.strip()
                 and dt.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")) >= start), "")


def record(vid):
    if rec(sf) < a.date: open(sf, "w").write(a.date + "\n")   # 오늘분을 이미 올렸으면 어제로 되돌리지 않음 (되돌리면 오늘분이 두 번 올라감)
    d = links(); d.setdefault(f"{slot}-{a.date}", {})["youtube"] = f"https://youtube.com/shorts/{vid}"
    json.dump(d, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


pid = yt_meta.playlist_for(token, a.region, a.kind)
m = yt_meta.build(a.kind, a.region, cap, a.date, pid, ident=yt_topic.ident_from_post(a.kind, meta))
if not claim.claim(mark, a.date):
    print("다른 실행이 올리는 중 → 건너뜀"); raise SystemExit(0)
try:
    vid = on_channel(m["title"])
    if vid:
        print(f"채널에 이미 있음 → 기록만 고침: https://youtube.com/shorts/{vid}"); record(vid); raise SystemExit(0)
    path = yt_post.fetch_video(cover[:-4] + ".mp4", f"reel_out/yt-bf-{a.region}.mp4")
    vid = yt_post.upload(token, path, m["title"], m["description"], "ko" if a.region == "kr" else "en", m["tags"], m["categoryId"])
except Exception:
    claim.release(mark, a.date); raise
print(f"YouTube Shorts 게시 완료: https://youtube.com/shorts/{vid}  제목: {m['title']}")
record(vid)
yt_meta.add_to_playlist(token, pid, vid); yt_meta.remember(a.region, vid, a.kind, a.date)
yt_post.wait_processed(token, vid)
yt_post.thank(token, vid, a.region)
yt_post.set_thumb(token, vid, yt_post.yt_cover(cover) if m.get("topic") else cover, a.region)
