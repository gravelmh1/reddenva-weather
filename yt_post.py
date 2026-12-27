"""Instagram에 올린 릴스 영상(mp4)을 YouTube Shorts에도 그대로 올린다.

- ig_post.py와 같은 영상(reel_out/{region}-video.json)만 사용. 오늘 같은 카드의 영상이 없으면 건너뜀(카드 이미지는 쇼츠로 안 올림).
- 비밀값(YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_{KR,US})이 없으면 조용히 건너뜀 → 연결 전엔 아무 일도 안 일어남.
- state/{region}_yt_{slot}.txt 에 오늘 날짜가 있으면 다시 올리지 않는다(중복 금지).
- 실패해도 Instagram/Threads에는 영향 없음(워크플로에서 continue-on-error).

  python yt_post.py --region kr --slot weather
"""
import argparse, datetime as dt, json, os, re, sys
from zoneinfo import ZoneInfo
import requests
import weather
import yt_meta

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
# 쇼츠에 올리는 시리즈 (형 12/6: 주말 감성 mood 포함. 12/5: 날씨 단독 영상은 빼기. 파생은 옛 카드 슬라이드라 제외)
YT_KINDS = {"story", "pick", "ai", "dessert", "dish", "city", "yesno", "baby", "mood", "puppy", "morning", "close", "wrap", "ahead", "netflix", "books", "trip", "facts", "news", "dart", "law", "skin"}


def access_token(region: str) -> str:
    cid, sec = os.environ.get("YT_CLIENT_ID", "").strip(), os.environ.get("YT_CLIENT_SECRET", "").strip()
    rt = os.environ.get(f"YT_REFRESH_{region.upper()}", "").strip()
    if not (cid and sec and rt):
        return ""
    r = requests.post(TOKEN_URL, data={"client_id": cid, "client_secret": sec, "refresh_token": rt,
                                       "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def make_title(caption: str) -> str:
    """캡션 첫 줄(핵심 한 줄) + #Shorts. 링크·꺾쇠는 빼고 100자 이내."""
    first = next((l.strip() for l in caption.splitlines() if l.strip() and not l.strip().startswith("#")), "Red Denva")
    first = re.sub(r"https?://\S+|[<>]", "", first).strip()
    return (first[:88].rstrip() + " #Shorts")[:100]


def make_description(caption: str) -> str:
    d = re.sub(r"https?://\S+|[<>]", "", caption).strip()
    return (d + "\n\n#Shorts")[:4900]


def fetch_video(url: str, path: str) -> str:
    """Release에서 영상 받기. GitHub 일시 오류(12/26 미국 요리: 502 한 번에 쇼츠가 빠짐)는 네 번까지 다시 시도."""
    import time
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for i in range(4):
        try:
            with requests.get(url, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(path, "wb") as f:
                    for c in r.iter_content(1 << 20): f.write(c)
            return path
        except requests.RequestException as e:
            code = getattr(getattr(e, "response", None), "status_code", 0)
            if i == 3 or (400 <= code < 500 and code != 429): raise
            print(f"영상 받기 실패({code or type(e).__name__}) → 다시 시도 {i + 1}"); time.sleep(10 * (i + 1))


def upload(token: str, path: str, title: str, desc: str, lang: str, tags: list, cat: str = "22") -> str:
    body = {"snippet": {"title": title, "description": desc, "tags": tags[:20], "categoryId": cat,
                        "defaultLanguage": lang, "defaultAudioLanguage": lang},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "embeddable": True}}
    size = os.path.getsize(path)
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}
    r = requests.post(UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status"},
                      headers=h, data=json.dumps(body), timeout=60)
    r.raise_for_status()
    loc = r.headers["Location"]
    with open(path, "rb") as f:
        r = requests.put(loc, headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
                         data=f, timeout=600)
    r.raise_for_status()
    j = r.json()
    st = j.get("status", {})
    if st.get("privacyStatus") != "public":
        print(f"::warning::YouTube가 영상을 '{st.get('privacyStatus')}'로 묶음 (앱 검수 전이면 정상). 검수 통과 후엔 공개로 올라감")
    return j["id"]


def _todo_path(region: str) -> str:
    return f"state/yt_thumb_todo-{region}.json"


def set_thumb(token: str, vid: str, cover_url: str, region: str = "") -> bool:
    """Instagram 릴스 표지(첫 제목 장면 jpg)를 유튜브 섬네일로 (형 12/6: 섬네일이 인스타와 다름).
    채널 쇼츠 탭·검색·공유 링크에 이 섬네일이 나온다 (쇼츠 피드는 영상이 바로 재생돼 섬네일 없음).
    채널 전화 인증 전이면 403 → state/yt_thumb_todo-{region}.json에 적어 두고 다음 실행 때 다시 시도."""
    if not cover_url:
        return False
    try:
        img = requests.get(cover_url, timeout=60); img.raise_for_status()
        r = requests.post("https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                          params={"videoId": vid, "uploadType": "media"},
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
                          data=img.content, timeout=120)
        r.raise_for_status()
        print("YouTube 섬네일 = 인스타 표지:", vid)
        ok = True
    except Exception as e:
        print("::warning::YouTube 섬네일 설정 실패(영상은 올라감, 나중에 다시 시도):", e, getattr(getattr(e, "response", None), "text", "")[:300])
        ok = False
        if getattr(getattr(e, "response", None), "status_code", 0) == 404:   # 지워진 영상 → 목록에서 뺌
            ok = None
    if region:
        p = _todo_path(region)
        todo = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        if ok is not False: todo.pop(vid, None)
        else: todo[vid] = cover_url
        os.makedirs("state", exist_ok=True); json.dump(todo, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return bool(ok) if ok is not None else None


def yt_cover(cover_url: str) -> str:
    """형 12/12: 날짜 없는 주제 제목 섬네일(표지 옆 …-yt.jpg)이 있으면 그걸, 없으면 인스타 표지."""
    if not cover_url.endswith(".jpg"): return cover_url
    yu = cover_url[:-4] + "-yt.jpg"
    try:
        if requests.head(yu, allow_redirects=True, timeout=30).ok: return yu
    except Exception:
        pass
    print("유튜브 주제 섬네일 없음 → 인스타 표지로")
    return cover_url


def thank(token: str, vid: str, region: str) -> bool:
    """형 12/23: 새 쇼츠에 우리 채널 이름으로 '봐주셔서 감사합니다' 댓글. 권한(youtube.force-ssl)이 없으면 경고만."""
    import publish
    body = {"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": publish.THANKS[region]}}}}
    try:
        r = requests.post("https://www.googleapis.com/youtube/v3/commentThreads", params={"part": "snippet"},
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, data=json.dumps(body), timeout=30)
        if r.ok:
            print("유튜브 감사 댓글 달았음:", r.json().get("id")); return True
        print(f"::warning::유튜브 감사 댓글 실패 {r.status_code}: {r.text[:300]}")
    except Exception as e:
        print("::warning::유튜브 감사 댓글 실패:", e)
    return False


def wait_processed(token: str, vid: str, limit: int = 300) -> None:
    """유튜브가 영상 처리를 끝낼 때까지 기다림(최대 5분). 실패해도 그냥 넘어감."""
    import time
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            j = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"id": vid, "part": "status,processingDetails"},
                             headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
            it = (j.get("items") or [{}])[0]
            ps = (it.get("processingDetails") or {}).get("processingStatus"); us = (it.get("status") or {}).get("uploadStatus")
            if ps in ("succeeded", "failed", "terminated") or (ps is None and us == "processed"):
                print("YouTube 처리 완료:", ps or us, f"{time.time() - t0:.0f}초"); return
        except Exception as e:
            print("처리 상태 확인 실패(무시):", e)
        time.sleep(15)
    print("YouTube 처리 기다리기 시간 초과 → 그래도 섬네일 넣고 다음 실행 때 다시 넣음")


def retry_thumbs(token: str, region: str) -> None:
    """섬네일 못 바꾼 지난 쇼츠를 다시 시도 (채널 인증되면 자동으로 전부 고쳐짐). 첫 실패에서 멈춤."""
    p = _todo_path(region)
    todo = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    for vid, cu in list(todo.items()):
        if set_thumb(token, vid, cu, region) is False:   # 권한 없음(403) 등 → 멈춤. 404(지워진 영상)는 넘어감
            break


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True, choices=list(weather.REGIONS))
    ap.add_argument("--slot", required=True)
    a = ap.parse_args()
    day = dt.datetime.now(ZoneInfo(weather.REGIONS[a.region]["tz"])).date().isoformat()
    sf = f"state/{a.region}_yt_{a.slot}.txt"
    if os.path.exists(sf) and open(sf).read().strip() == day:
        print("YouTube: 오늘 이 시각 영상은 이미 올림. 건너뜀"); return
    try:
        token = access_token(a.region)
    except Exception as e:
        print("::warning::YouTube 토큰 받기 실패 → 건너뜀:", e); return
    if not token:
        print(f"YouTube 연결 전(YT_REFRESH_{a.region.upper()} 없음) → 건너뜀"); return
    retry_thumbs(token, a.region)
    mp = f"out/{a.slot}-{a.region}-latest.json" if a.slot in ("baby", "yesno", "mood", "dessert", "dish", "city", "ai", "pick_kitchen", "pick_living", "pick_gadget", "story") else f"out/{a.region}-post.json"
    meta = json.load(open(mp, encoding="utf-8"))
    vf = f"reel_out/{a.region}-video.json"
    if meta.get("date") != day or not os.path.exists(vf):
        print("오늘 릴스 영상 없음 → 쇼츠 건너뜀"); return
    name = os.path.basename(meta.get("image_url", ""))
    kind = "pick" if a.slot.startswith("pick_") else a.slot if a.slot in ("baby", "yesno", "mood", "dessert", "dish", "city", "story") else next((k for k in sorted(YT_KINDS | {"weather", "deriv", "news", "dart"}, key=len, reverse=True) if name.startswith(k + "-")), "weather")
    if kind not in YT_KINDS:
        print(f"쇼츠 대상 아님({kind}) → 건너뜀"); return
    v = json.load(open(vf, encoding="utf-8"))
    if v.get("date") != day or v.get("image_url") != meta.get("image_url") or not v.get("video_url"):
        print("영상이 오늘 카드와 다름 → 쇼츠 건너뜀"); return
    import claim as _claim   # 형 12/21: only one of two runs that wake together may post (KR AI went up twice)
    prev = open(sf).read().strip() if os.path.exists(sf) else ""
    if not _claim.claim(sf, day):
        print("YouTube: 다른 실행이 오늘 이 카드를 이미 올렸거나 올리는 중. 건너뜀"); return
    try:
        path = fetch_video(v["video_url"], f"reel_out/yt-{a.region}.mp4")
        cap = meta.get("caption", "")
        cap = re.sub(r"💬 댓글에 '링크'[^\n]*", "제품 정보는 프로필 링크 → 덴바 픽템에 있어요.", cap)   # 덴바 픽템: 댓글 DM은 인스타만 (12/26)
        # 형 12/7: 구독자 늘리기 → 시리즈 이름·날짜·검색어 제목, 링크·재생목록 설명, 시리즈 재생목록
        pid = yt_meta.playlist_for(token, a.region, kind)
        import yt_topic
        m = yt_meta.build(kind, a.region, cap, day, pid, ident=yt_topic.ident_from_post(kind, meta))
        vid = upload(token, path, m["title"], m["description"], "ko" if a.region == "kr" else "en", m["tags"], m["categoryId"])
    except BaseException:
        _claim.release(sf, day, prev); raise
    print(f"YouTube Shorts 게시 완료: https://youtube.com/shorts/{vid}  제목: {m['title']}")
    yt_meta.add_to_playlist(token, pid, vid)
    yt_meta.remember(a.region, vid, kind, day)
    # 형 12/7: 올리자마자 섬네일을 넣으면(영상 처리 중) 쇼츠 탭 목록용 섬네일이 안 만들어져 영상 중간 장면이 보임
    # → 처리 끝날 때까지 기다렸다 넣고, 다음 실행 때 한 번 더 넣도록 목록에도 남겨 둠
    wait_processed(token, vid)
    thank(token, vid, a.region)
    cu = yt_cover(v.get("cover_url") or "") if m.get("topic") else (v.get("cover_url") or "")
    set_thumb(token, vid, cu, a.region)
    if cu:
        p = _todo_path(a.region); todo = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        todo[vid] = cu; json.dump(todo, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lp = f"state/links-{a.region}.json"  # 게시물 주소 기록 (links.py와 같은 파일)
    try:
        d = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
        d.setdefault(f"{a.slot}-{day}", {})["youtube"] = f"https://youtube.com/shorts/{vid}"
        os.makedirs("state", exist_ok=True); json.dump(d, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception as e:
        print("링크 기록 실패(무시):", e)
    os.makedirs("state", exist_ok=True)
    open(sf, "w").write(day + "\n")   # same bytes as claim.py


if __name__ == "__main__":
    try:
        main()
    except requests.HTTPError as e:
        print("::warning::YouTube 업로드 실패:", e, getattr(e.response, "text", "")[:500]); sys.exit(0)
