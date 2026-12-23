"""유튜브 채널 정리 (형 12/7: 쇼츠 구독자 늘리기). 손으로 한 번 / 가끔 실행.

  python yt_channel.py --region kr          # 지난 쇼츠 제목·설명 새 형식으로 + 시리즈 재생목록 + 채널 홈 선반 + 채널 키워드
  python yt_channel.py --region us --dry    # 바꿀 내용만 출력

- 이미 새 형식(설명에 블로그 링크 있음)인 영상은 건너뜀 → 여러 번 돌려도 안전.
- 쿼터: 영상 한 편당 videos.update 50 + playlistItems.insert 50. 하루 10,000 안에서 충분.
"""
import argparse, datetime as dt, json, os, re, sys
import requests
import yt_post, yt_meta

API = yt_meta.API
ap = argparse.ArgumentParser()
ap.add_argument("--region", required=True, choices=["kr", "us"])
ap.add_argument("--dry", action="store_true")
ap.add_argument("--force", action="store_true", help="이미 새 형식이어도 다시 씀")
a = ap.parse_args()
R = a.region
token = yt_post.access_token(R)
if not token:
    sys.exit("YouTube 토큰 없음")
H = {"Authorization": f"Bearer {token}"}
HJ = {**H, "Content-Type": "application/json"}


def get(path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers=H, timeout=30); r.raise_for_status(); return r.json()


# ---- 영상별 시리즈 알아내기 ----
WEEKLY = {0: "books", 1: "news", 2: "dart", 3: "deriv", 4: "trip", 5: "facts", 6: "netflix"}
known = {}
p = f"state/yt_videos-{R}.json"
if os.path.exists(p):
    known.update({v: d["kind"] for v, d in json.load(open(p, encoding="utf-8")).items()})
lp = f"state/links-{R}.json"
if os.path.exists(lp):
    for key, v in json.load(open(lp, encoding="utf-8")).items():
        u = v.get("youtube", "")
        if not u:
            continue
        vid = u.rstrip("/").split("/")[-1]
        slot, day = key[:-11], key[-10:]
        if slot == "weekly":
            slot = WEEKLY[dt.date.fromisoformat(day).weekday()]
        known.setdefault(vid, slot)
GUESS = [("아기 동물", "baby"), ("baby animal", "baby"), ("주말", "mood"), ("weekend", "mood"), ("디저트", "dessert"), ("dessert", "dessert"),
         ("넷플릭스", "netflix"), ("netflix", "netflix"), ("동물 상식", "facts"), ("ostrich", "facts"), ("yes or no", "yesno"),
         ("cpi", "ahead"), ("다음 주", "ahead"), ("week ahead", "ahead"), ("주간", "wrap"), ("yawn", "wrap")]


def kind_of(vid, title):
    if vid in known:
        return known[vid]
    t = title.lower()
    return next((k for w, k in GUESS if w in t), "")


# ---- 1) 지난 쇼츠 제목·설명·재생목록 ----
ch = get("channels", part="contentDetails,brandingSettings,snippet", mine="true")["items"][0]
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
in_pl = {}   # 재생목록 → 이미 든 영상들


def pl_items(pid):
    if pid not in in_pl:
        s, t = set(), None
        while True:
            try:
                j = get("playlistItems", part="contentDetails", playlistId=pid, maxResults=50, **({"pageToken": t} if t else {}))
            except requests.HTTPError as e:   # 방금 만든 재생목록은 잠깐 404 → 비어 있는 것으로
                if e.response is not None and e.response.status_code == 404:
                    break
                raise
            s |= {it["contentDetails"]["videoId"] for it in j.get("items", [])}
            t = j.get("nextPageToken")
            if not t:
                break
        in_pl[pid] = s
    return in_pl[pid]


used_pls = []
for i in range(0, len(vids), 50):
    for v in get("videos", part="snippet,status", id=",".join(vids[i:i + 50])).get("items", []):
        vid, sn = v["id"], v["snippet"]
        kind = kind_of(vid, sn["title"])
        if not kind or kind not in yt_meta.SERIES:
            print(f"  ? {vid} 시리즈 모름 → 건너뜀: {sn['title']}"); continue
        pid = "" if a.dry else yt_meta.playlist_for(token, R, kind)
        if pid and pid not in used_pls:
            used_pls.append(pid)
        new_fmt = yt_meta.CUE[R] in sn.get("description", "") or yt_meta.LINKS[R][0][1] in sn.get("description", "")
        if not new_fmt or a.force:
            cap = sn.get("description", "")
            if new_fmt:   # 이미 새 형식이면 첫 줄 + 해시태그 줄만 캡션으로
                ls = [l for l in cap.splitlines() if l.strip()]
                cap = ls[0] + "\n\n" + ls[-1]
            else:
                cap = re.sub(r"\n*#Shorts\s*$", "", cap.strip())
            day = sn["publishedAt"][:10]
            if R == "kr":   # 게시 시각(UTC) → 서울 날짜
                day = (dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00")) + dt.timedelta(hours=9)).date().isoformat()
            else:
                day = (dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00")) - dt.timedelta(hours=8)).date().isoformat()
            m = yt_meta.build(kind, R, cap, day, pid)
            print(f"  ✎ {vid} [{kind}] {sn['title']!r}\n      → {m['title']!r}")
            if not a.dry:
                body = {"id": vid, "snippet": {"title": m["title"], "description": m["description"], "tags": m["tags"],
                                               "categoryId": m["categoryId"],
                                               "defaultLanguage": sn.get("defaultLanguage", "ko" if R == "kr" else "en"),
                                               "defaultAudioLanguage": sn.get("defaultAudioLanguage", "ko" if R == "kr" else "en")}}
                r = requests.put(f"{API}/videos", params={"part": "snippet"}, headers=HJ, data=json.dumps(body), timeout=30)
                if r.ok:
                    print("      저장됨")
                else:
                    print("::warning::제목 바꾸기 실패", vid, r.status_code, r.text[:300])
        if pid and vid not in pl_items(pid):
            yt_meta.add_to_playlist(token, pid, vid); in_pl[pid].add(vid)
        if not a.dry:
            yt_meta.remember(R, vid, kind, sn["publishedAt"][:10]) if vid not in known else None

# ---- 2) 채널 키워드 ----
KEYWORDS = {
    "kr": '레드덴바 "Red Denva" 레서판다 아기동물 귀여운동물 미국증시 코스피 주식 경제 반도체 디저트 여행 힐링 쇼츠',
    "us": '"Red Denva" "red panda" "baby animals" "cute animals" "stock market" economy dessert travel "weekend mood" shorts',
}
bs = ch.get("brandingSettings", {})
chs = bs.get("channel", {})
if chs.get("keywords") != KEYWORDS[R]:
    chs["keywords"] = KEYWORDS[R]
    chs.setdefault("defaultLanguage", "ko" if R == "kr" else "en")
    chs.setdefault("country", "KR" if R == "kr" else "US")
    print("채널 키워드:", KEYWORDS[R])
    if not a.dry:
        r = requests.put(f"{API}/channels", params={"part": "brandingSettings"}, headers=HJ,
                         data=json.dumps({"id": ch["id"], "brandingSettings": {"channel": chs}}), timeout=30)
        print("  저장됨" if r.ok else f"::warning::채널 키워드 실패 {r.status_code} {r.text[:300]}")

# ---- 3) 채널 홈 선반 (시리즈 재생목록) ----
if not a.dry:
    try:
        secs = get("channelSections", part="snippet,contentDetails", mine="true").get("items", [])
        have = {pl for s in secs for pl in (s.get("contentDetails", {}) or {}).get("playlists", [])}
        # 많이 올라오는 시리즈부터
        order = ["baby", "mood", "dessert", "city", "morning", "close", "netflix", "facts", "books", "trip", "wrap", "ahead", "yesno", "news", "dart"]
        plmap = json.load(open(yt_meta._pl_path(R), encoding="utf-8")) if os.path.exists(yt_meta._pl_path(R)) else {}
        pos = len(secs)
        for k in order:
            s = yt_meta.SERIES[k][R]
            pid = plmap.get(s[0])
            if not pid or pid in have or pos >= 10:
                continue
            body = {"snippet": {"type": "singlePlaylist", "position": pos}, "contentDetails": {"playlists": [pid]}}
            r = requests.post(f"{API}/channelSections", params={"part": "snippet,contentDetails"}, headers=HJ, data=json.dumps(body), timeout=30)
            if r.ok:
                print("채널 홈 선반 추가:", s[0]); have.add(pid); pos += 1
            else:
                print(f"::warning::채널 선반 실패 {s[0]} {r.status_code} {r.text[:300]}")
    except Exception as e:
        print("::warning::채널 선반 단계 실패(무시):", e)
print("끝")
