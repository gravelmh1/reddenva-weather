"""Instagram / Threads 공식 API로 이미지 한 장을 게시한다. (컨테이너 생성 → 게시 2단계)"""
import os
import time
import requests

IG = "https://graph.instagram.com/v21.0"
FB = "https://graph.facebook.com/v21.0"  # EAA… 토큰(시스템 사용자, 만료 없음)은 이쪽 주소를 쓴다


def ig_base(token: str) -> str:
    return FB if token.startswith("EAA") else IG
TH = "https://graph.threads.net/v1.0"


# 컨테이너 만들기(/media, /threads)는 실패해도 아무것도 안 올라가서 여러 번 다시 해도 중복이 안 생김.
# 12/14 KST 13~14시 Meta 서버가 500을 몇 분씩 내서 책·디저트가 통째로 빠짐(30초 안에 3번만 다시 해서) →
# 서버 오류(5xx)면 약 8분 동안 간격을 늘려 가며 다시 해 봄. 게시(_publish)는 중복 위험이 있어 예전처럼 3번만.
PATIENT_WAITS = (5, 10, 20, 30, 45, 60, 90, 120, 120)


def _post(url, data, token, retries=3):
    safe = not url.endswith("_publish")
    waits = PATIENT_WAITS if safe else tuple(5 * (i + 1) for i in range(retries))
    last = None
    for i, w in enumerate(waits + (0,)):
        try:
            r = requests.post(url, data=data, headers={"Authorization": f"Bearer {token}"}, timeout=60)
        except requests.RequestException as e:
            if not safe: raise
            print(f"연결 오류 → {w}초 뒤 다시: {e}"); last = None
        else:
            if r.ok:
                return r.json()
            last = r
            if safe and r.status_code < 500 and i >= retries - 1: break  # 요청 자체 문제(4xx)는 오래 기다려도 소용없음
            if safe and r.status_code >= 500 and i < len(waits): print(f"서버 오류 {r.status_code} → {w}초 뒤 다시 ({i + 1}번째)")
        if i == len(waits): break
        time.sleep(w)
    raise RuntimeError(f"{url} 실패: {last.status_code} {last.text[:300]}" if last is not None else f"{url} 연결 실패")


def instagram(region: str, image_url: str, caption: str) -> str:
    uid, token = os.environ[f"IG_USER_ID_{region.upper()}"], os.environ[f"IG_TOKEN_{region.upper()}"]
    B = ig_base(token)
    c = _post(f"{B}/{uid}/media", {"image_url": image_url, "caption": caption}, token)["id"]
    _ig_wait(c, token)
    return _post(f"{B}/{uid}/media_publish", {"creation_id": c}, token)["id"]


def _ig_wait(c: str, token: str):
    for _ in range(12):  # 컨테이너가 FINISHED 될 때까지 최대 ~60초
        s = requests.get(f"{ig_base(token)}/{c}", params={"fields": "status_code"}, headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
        if s.get("status_code") == "FINISHED": return
        if s.get("status_code") == "ERROR": raise RuntimeError(f"Instagram 컨테이너 오류: {s}")
        time.sleep(5)


def url_ok(url: str) -> bool:
    """주소에 파일이 실제로 있나. 없는 표지 주소를 주면 인스타가 영상까지 오류 2207052로 거절함 (12/29 한국 모닝·미국 책: 보관함이 꽉 차 mp4만 올라가고 표지는 못 올라감)."""
    for i in range(3):
        try:
            r = requests.head(url, allow_redirects=True, timeout=30)
            if r.ok: return True
            if r.status_code == 404: return False
        except requests.RequestException: pass
        time.sleep(3)
    return True   # 확인을 못 한 것뿐이면(서버 오류 등) 예전처럼 그대로 넘김


def instagram_reel(region: str, video_url: str, cover_url: str, caption: str) -> str:
    """세로 영상을 릴스로. 피드에도 보이게 share_to_feed.
    Instagram 쪽 영상 처리가 가끔 5분을 넘김(12/5 한국 아침 날씨가 그래서 그림으로 올라감) →
    한 번에 최대 12분 기다리고, 안 끝나거나 오류면 새 컨테이너로 한 번 더(최대 10분)."""
    uid, token = os.environ[f"IG_USER_ID_{region.upper()}"], os.environ[f"IG_TOKEN_{region.upper()}"]
    B = ig_base(token)
    data = {"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true"}
    if cover_url and url_ok(cover_url): data["cover_url"] = cover_url
    elif cover_url: print("::warning::표지 파일이 없음 → 영상 첫 장면을 표지로 씀:", cover_url)
    last = None
    for attempt, minutes in ((1, 12), (2, 10)):
        c = _post(f"{B}/{uid}/media", data, token)["id"]
        t0 = time.time()
        while time.time() - t0 < minutes * 60:
            s = requests.get(f"{B}/{c}", params={"fields": "status_code,status"}, headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
            if s.get("status_code") == "FINISHED":
                pid = _post(f"{B}/{uid}/media_publish", {"creation_id": c}, token)["id"]
                ig_thank(region, pid)
                return pid
            if s.get("status_code") == "ERROR":
                last = f"릴스 영상 처리 오류: {s}"; break
            time.sleep(10)
        else:
            last = f"릴스 영상 처리가 {minutes}분 안에 안 끝남"
        print(f"릴스 {attempt}번째 시도 실패: {last}")
    raise RuntimeError(last)


THANKS = {"kr": "감사합니다🧡", "us": "Thank you🧡"}   # 형 12/23: 릴스·쇼츠 올리면 우리 계정으로 댓글 하나. 12/26 형 "감사합니다 하트만"


def ig_thank(region: str, media_id: str) -> bool:
    """새 릴스에 '봐주셔서 감사합니다' 댓글. 실패해도 게시는 그대로 (권한 없으면 경고만)."""
    try:
        token = os.environ[f"IG_TOKEN_{region.upper()}"]
        r = requests.post(f"{ig_base(token)}/{media_id}/comments", data={"message": THANKS[region]}, headers={"Authorization": f"Bearer {token}"}, timeout=30)
        if r.ok:
            print("인스타 감사 댓글 달았음:", r.json().get("id")); return True
        print(f"::warning::인스타 감사 댓글 실패 {r.status_code}: {r.text[:300]}")
    except Exception as e:
        print("::warning::인스타 감사 댓글 실패:", e)
    return False


def instagram_delete(region: str, media_id: str) -> bool:
    """잘못 올라간 게시물 지우기 (릴스 대신 그림으로 올라갔을 때 바꿔 올리기용)."""
    token = os.environ[f"IG_TOKEN_{region.upper()}"]
    r = requests.delete(f"{ig_base(token)}/{media_id}", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    print("삭제 응답:", r.status_code, r.text[:300])
    return r.ok


def instagram_carousel(region: str, image_urls: list, caption: str) -> str:
    """2~3장 카드를 Instagram 캐러셀로. (Make의 2장/3장 경로와 같은 역할)"""
    uid, token = os.environ[f"IG_USER_ID_{region.upper()}"], os.environ[f"IG_TOKEN_{region.upper()}"]
    B = ig_base(token)
    kids = []
    for u in image_urls:
        k = _post(f"{B}/{uid}/media", {"image_url": u, "is_carousel_item": "true"}, token)["id"]
        _ig_wait(k, token); kids.append(k)
    c = _post(f"{B}/{uid}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption}, token)["id"]
    _ig_wait(c, token)
    return _post(f"{B}/{uid}/media_publish", {"creation_id": c}, token)["id"]


def fit_threads(text: str, limit: int = 500) -> str:
    """Threads 글자 수 제한(500자)에 맞춘다. 넘치면 해시태그 줄 → 💬 줄 순서로 빼고, 그래도 넘치면 끝을 …로 자른다."""
    paras = text.split("\n\n")
    for drop in ("#", "💬"):
        if len("\n\n".join(paras)) <= limit: break
        if len(paras) > 1 and paras[-1].lstrip().startswith(drop): paras.pop()
    out = "\n\n".join(paras)
    return out if len(out) <= limit else out[: limit - 1].rstrip() + "…"


def th_thank(region: str, post_id: str) -> bool:
    """형 12/26 "스레드엔 땡큐하지말자 스크롤너무 길어진다" → 꺼 둠 (어디서 불러도 아무것도 안 함)."""
    print("스레드 감사 댓글 꺼 둠 (형 12/26)"); return False
    try:
        uid, token = os.environ[f"THREADS_USER_ID_{region.upper()}"], os.environ[f"THREADS_TOKEN_{region.upper()}"]
        h = {"Authorization": f"Bearer {token}"}
        c = requests.post(f"{TH}/{uid}/threads", data={"media_type": "TEXT", "text": THANKS[region], "reply_to_id": post_id}, headers=h, timeout=30)
        if c.ok:
            time.sleep(5)
            p = requests.post(f"{TH}/{uid}/threads_publish", data={"creation_id": c.json()["id"]}, headers=h, timeout=30)
            if p.ok:
                print("스레드 감사 댓글 달았음:", p.json().get("id")); return True
            c = p
        print(f"::warning::스레드 감사 댓글 실패 {c.status_code}: {c.text[:300]}")
    except Exception as e:
        print("::warning::스레드 감사 댓글 실패:", e)
    return False


def threads(region: str, image_url: str, text: str) -> str:
    uid, token = os.environ[f"THREADS_USER_ID_{region.upper()}"], os.environ[f"THREADS_TOKEN_{region.upper()}"]
    c = _post(f"{TH}/{uid}/threads", {"media_type": "IMAGE", "image_url": image_url, "text": fit_threads(text)}, token)["id"]
    time.sleep(10)  # 컨테이너 준비 대기
    pid = _post(f"{TH}/{uid}/threads_publish", {"creation_id": c}, token)["id"]
    return pid


def threads_video(region: str, video_url: str, text: str) -> str:
    """영상 한 개를 Threads 동영상 글로 (주말 감성 등). 영상 처리가 끝날 때까지(FINISHED) 기다렸다 게시."""
    uid, token = os.environ[f"THREADS_USER_ID_{region.upper()}"], os.environ[f"THREADS_TOKEN_{region.upper()}"]
    c = _post(f"{TH}/{uid}/threads", {"media_type": "VIDEO", "video_url": video_url, "text": fit_threads(text)}, token)["id"]
    for _ in range(60):  # 최대 ~5분
        time.sleep(5)
        s = requests.get(f"{TH}/{c}", params={"fields": "status,error_message"}, headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
        if s.get("status") == "FINISHED": break
        if s.get("status") in ("ERROR", "EXPIRED"): raise RuntimeError(f"Threads 영상 컨테이너 오류: {s}")
    else:
        raise RuntimeError("Threads 영상 처리 시간 초과")
    return _post(f"{TH}/{uid}/threads_publish", {"creation_id": c}, token)["id"]


def threads_carousel(region: str, image_urls: list, text: str) -> str:
    """여러 장(목요일 파생 브리핑 2장 등)을 Threads 캐러셀로."""
    uid, token = os.environ[f"THREADS_USER_ID_{region.upper()}"], os.environ[f"THREADS_TOKEN_{region.upper()}"]
    kids = [_post(f"{TH}/{uid}/threads", {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true"}, token)["id"] for u in image_urls]
    time.sleep(10)
    c = _post(f"{TH}/{uid}/threads", {"media_type": "CAROUSEL", "children": ",".join(kids), "text": fit_threads(text)}, token)["id"]
    time.sleep(10)
    pid = _post(f"{TH}/{uid}/threads_publish", {"creation_id": c}, token)["id"]
    return pid
