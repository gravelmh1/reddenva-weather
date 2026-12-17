"""시리즈별 조회·반응 모으기 (읽기만, 게시 안 함). 지난 30일 IG 게시물 인사이트 + 유튜브 쇼츠 조회수 → stats/*.json
  python tools/content_stats.py kr|us
"""
import datetime as dt, json, os, sys
import requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ig_post import IG_IDS
import publish, yt_post

r = sys.argv[1]; tok = os.environ[f"IG_TOKEN_{r.upper()}"]; B = publish.ig_base(tok); H = {"Authorization": f"Bearer {tok}"}
since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30); out = {"ig": [], "yt": []}
url, params = f"{B}/{IG_IDS[r]}/media", {"fields": "id,timestamp,media_product_type,media_type,caption,like_count,comments_count", "limit": 50}
while url:
    j = requests.get(url, params=params, headers=H, timeout=30).json(); params = None
    stop = False
    for m in j.get("data", []):
        ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        if ts < since: stop = True; break
        ins = {}
        for met in ("views,reach,saved,shares,total_interactions", "reach,saved,shares,total_interactions", "reach,saved"):
            x = requests.get(f"{B}/{m['id']}/insights", params={"metric": met}, headers=H, timeout=30).json()
            if "data" in x:
                ins = {d["name"]: (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value")) for d in x["data"]}; break
        out["ig"].append(dict(ts=m["timestamp"], type=m.get("media_product_type"), cap=(m.get("caption") or "")[:80], likes=m.get("like_count"), comments=m.get("comments_count"), **ins))
    url = None if stop else (j.get("paging") or {}).get("next")
print("IG", len(out["ig"]))
try:
    at = yt_post.access_token(r)
    if at:
        Y = {"Authorization": f"Bearer {at}"}; api = "https://www.googleapis.com/youtube/v3"
        up = requests.get(f"{api}/channels", params={"part": "contentDetails", "mine": "true"}, headers=Y, timeout=30).json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, tokp = [], None
        while len(ids) < 300:
            j = requests.get(f"{api}/playlistItems", params={"part": "contentDetails", "playlistId": up, "maxResults": 50, **({"pageToken": tokp} if tokp else {})}, headers=Y, timeout=30).json()
            ids += [i["contentDetails"]["videoId"] for i in j.get("items", [])]; tokp = j.get("nextPageToken")
            if not tokp: break
        for k in range(0, len(ids), 50):
            j = requests.get(f"{api}/videos", params={"part": "snippet,statistics", "id": ",".join(ids[k:k + 50])}, headers=Y, timeout=30).json()
            for v in j.get("items", []):
                s = v["statistics"]; out["yt"].append(dict(ts=v["snippet"]["publishedAt"], title=v["snippet"]["title"][:80], views=int(s.get("viewCount", 0)), likes=int(s.get("likeCount", 0))))
        print("YT", len(out["yt"]))
except Exception as e: print("YT 실패:", e)
os.makedirs("stats", exist_ok=True); json.dump(out, open(f"stats/{r}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
