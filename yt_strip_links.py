"""형 12/23: 쇼츠 설명란 링크는 어차피 안 눌림 → 이미 올린 쇼츠 설명에서 링크 줄을 빼고 "프로필에 링크" 한 줄로 바꾼다.
  python yt_strip_links.py --region kr [--dry] [--limit 60]
- 3분 넘는 영상(롱폼)은 건드리지 않음: 롱폼 설명란 링크는 눌림.
- 제목·태그·카테고리·언어는 그대로 두고 설명만 바꿈. 여러 번 돌려도 안전 (링크 줄 없는 영상은 건너뜀).
- 쿼터: 영상 한 편당 videos.update 50. --limit 만큼만 바꾸고, 쿼터가 바닥나면(403 quotaExceeded) 바로 멈춤 → 다음 실행이 이어서.
"""
import argparse, json, re, sys
import requests
import yt_meta, yt_post

API = "https://www.googleapis.com/youtube/v3"
ap = argparse.ArgumentParser()
ap.add_argument("--region", required=True, choices=["kr", "us"])
ap.add_argument("--dry", action="store_true")
ap.add_argument("--limit", type=int, default=60)
a = ap.parse_args()
R = a.region

token = yt_post.access_token(R)
if not token:
    sys.exit("YouTube 토큰 없음")
H = {"Authorization": f"Bearer {token}"}
HJ = {**H, "Content-Type": "application/json"}


def get(path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers=H, timeout=30); r.raise_for_status(); return r.json()


def seconds(iso):   # PT1M5S → 65
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def clean(desc):
    lines = desc.splitlines()
    kept = [l for l in lines if "http://" not in l and "https://" not in l]
    if len(kept) == len(lines):
        return None
    # 해시태그 줄 앞에 안내 한 줄
    if yt_meta.CUE[R] not in kept:
        i = next((k for k in range(len(kept) - 1, -1, -1) if kept[k].strip().startswith("#")), len(kept))
        kept[i:i] = [yt_meta.CUE[R], ""]
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return out


ch = get("channels", part="contentDetails,snippet", mine="true")["items"][0]
print("채널:", ch["snippet"]["title"])
uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
vids, tok = [], None
while True:
    j = get("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50, **({"pageToken": tok} if tok else {}))
    vids += [it["contentDetails"]["videoId"] for it in j.get("items", [])]
    tok = j.get("nextPageToken")
    if not tok:
        break
print("영상", len(vids), "편")

done = left = long_ = 0
for i in range(0, len(vids), 50):
    for v in get("videos", part="snippet,contentDetails", id=",".join(vids[i:i + 50])).get("items", []):
        sn = v["snippet"]
        if seconds(v["contentDetails"].get("duration")) > 180:
            long_ += 1; continue
        new = clean(sn.get("description", ""))
        if new is None:
            continue
        if done >= a.limit:
            left += 1; continue
        print(f"  ✎ {v['id']} {sn['title'][:60]!r}")
        if a.dry:
            done += 1; continue
        snip = {k: sn[k] for k in ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if sn.get(k)}
        snip["description"] = new
        r = requests.put(f"{API}/videos", params={"part": "snippet"}, headers=HJ, data=json.dumps({"id": v["id"], "snippet": snip}), timeout=30)
        if r.ok:
            done += 1
        elif r.status_code == 403 and "quota" in r.text.lower():
            print("::warning::쿼터 바닥 → 여기서 멈춤 (다음 실행이 이어서)"); left += 1; break
        else:
            print("::warning::설명 바꾸기 실패", v["id"], r.status_code, r.text[:300])
    else:
        continue
    break
print(f"RESULT {R}: 바꿈 {done}, 남음 {left}, 롱폼(안 건드림) {long_}")
