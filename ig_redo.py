"""릴스 대신 그림으로 올라간 Instagram 게시물을 릴스로 바꿔 올린다 (ig-redo-reel.yml에서 수동 실행).
1) 잘못된 게시물을 API로 지운다. 못 지우면 중복이 되므로 여기서 멈춘다.
2) 이미 만들어 둔 영상(Release 'reels')으로 릴스를 올리고 링크를 저장한다."""
import argparse, json, os, requests
import publish, links
from ig_post import IG_IDS

ap = argparse.ArgumentParser()
ap.add_argument("--region", required=True)
ap.add_argument("--kind", default="weather")       # 영상 이름 앞부분 (weather-kr-2026-12-05.mp4)
ap.add_argument("--latest", default="")            # 캡션을 읽을 파일 (기본 out/{region}-latest.json)
ap.add_argument("--slot", default="weather")
ap.add_argument("--delete-id", default="")
a = ap.parse_args()
R = a.region.upper()
os.environ[f"IG_USER_ID_{R}"] = IG_IDS[a.region]
meta = json.load(open(a.latest or f"out/{a.region}-latest.json", encoding="utf-8"))
base = f"https://github.com/gravelmh1/reddenva-weather/releases/download/reels/{a.kind}-{a.region}-{meta['date']}"
assert requests.head(base + ".mp4", allow_redirects=True, timeout=30).ok, "영상 없음: " + base
if a.delete_id and not publish.instagram_delete(a.region, a.delete_id):
    raise SystemExit("기존 그림 게시물을 지우지 못함 → 중복 막으려고 릴스 안 올림")
from ig_post import already_up
dup = already_up(a.region, os.environ[f"IG_TOKEN_{R}"].strip(), meta["caption"], hours=36)
if dup:   # 이미 계정에 있음 → 다시 올리면 중복. 기록만 남김
    print("같은 글이 이미 계정에 있음 → 건너뜀", dup["permalink"]); pid = dup["id"]
else: pid = publish.instagram_reel(a.region, base + ".mp4", base + ".jpg", meta["caption"])
print("릴스 게시 완료:" if not dup else "기록:", pid)
links.save(a.region, f"{a.slot}-{meta['date']}", "instagram", pid)
# 오늘 올렸다고 기록 → 같은 날 다른 실행이 또 올리지 않게. 지난 날짜 것이면 더 최근 기록을 덮지 않음
sf = f"state/{a.region}_ig_{a.slot}.txt"; prev = open(sf).read().strip() if os.path.exists(sf) else ""
if meta["date"] > prev: open(sf, "w").write(meta["date"] + "\n")
