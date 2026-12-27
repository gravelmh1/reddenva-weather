"""latest.json의 오늘 카드를 Threads에 올린다. (Make가 깨운 실행에서만 호출)
- 토큰으로 사용자 ID를 직접 조회하므로 THREADS_USER_ID 비밀값이 필요 없다.
- state/{region}_threads.txt 에 오늘 날짜가 있으면 중복 게시하지 않는다.
"""
import argparse, datetime as dt, json, os, re, sys, time
from zoneinfo import ZoneInfo
import requests
import publish, weather


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True, choices=list(weather.REGIONS)); ap.add_argument("--kind", default="", help="books 처럼 접두어(예: books-)")
    a = ap.parse_args()
    reg = weather.REGIONS[a.region]
    day = dt.datetime.now(ZoneInfo(reg["tz"])).date().isoformat()
    token = os.environ.get(f"THREADS_TOKEN_{a.region.upper()}", "").strip()
    if not token:
        print("Threads 토큰이 없어서 건너뜀"); return
    lp = f"out/{a.kind}{a.region}-latest.json"
    if not os.path.exists(lp):
        print(f"{lp} 아직 없음. 건너뜀"); return
    meta = json.load(open(lp, encoding="utf-8"))
    if meta.get("date") != day:
        print(f"오늘 카드가 아님({meta.get('date')} != {day}). 건너뜀"); return
    sf = f"state/{a.kind.replace('-','_')}{a.region}_threads.txt"
    if os.path.exists(sf) and open(sf).read().strip() == day:
        print("Threads: 오늘 이미 게시함. 건너뜀"); return
    import claim as _claim   # 형 12/21: only one of two runs that wake together may post (KR AI went up twice)
    prev = open(sf).read().strip() if os.path.exists(sf) else ""
    if not _claim.claim(sf, day):
        print("Threads: 다른 실행이 오늘 이 카드를 이미 올렸거나 올리는 중. 건너뜀"); return
    try:
        r = requests.get("https://graph.threads.net/v1.0/me", params={"fields": "id,username"},
                         headers={"Authorization": f"Bearer {token}"}, timeout=30)
        r.raise_for_status()
        me = r.json()
        os.environ[f"THREADS_USER_ID_{a.region.upper()}"] = me["id"]
        pid = None
        if meta.get("threads_caption"): meta["caption"] = meta["threads_caption"]   # 덴바 픽템: 스레드는 글 안 링크가 눌려서 따로 (12/26)
        if meta.get("threads_video") and meta.get("video_url"):
            try:
                pid = publish.threads_video(a.region, meta["video_url"], meta["caption"])
            except Exception as e:
                print("Threads 영상 실패 → 표지 그림으로 대신:", e)
        if not pid:   # 형 12/27 "스레드에 이문구는 필요없잖아": 그림 한 장(카드)엔 레시피가 이미 보임 → 영상 끝 안내 문구 뺌
            meta["caption"] = re.sub(r"\s*(레시피는 마지막 장면에!|레시피는 영상 끝에 있어요\.?|Full recipe at the end!)", "", meta["caption"])
        if pid:
            pass
        elif meta.get("image_url2"):
            pid = publish.threads_carousel(a.region, [u for u in (meta["image_url"], meta["image_url2"], meta.get("image_url3")) if u], meta["caption"])
        else:
            pid = publish.threads(a.region, meta["image_url"], meta["caption"])
        print(f"Threads 게시 완료: @{me.get('username')} {pid}")
        # 형 12/26 "스레드엔 땡큐하지말자 스크롤너무 길어진다" → 스레드 감사 댓글 안 함
    except BaseException:
        _claim.release(sf, day, prev); raise
    import links; links.save(a.region, f"{a.kind.rstrip('-') or 'weather'}-{day}", "threads", pid)
    os.makedirs("state", exist_ok=True)
    open(sf, "w").write(day + "\n")   # same bytes as claim.py


if __name__ == "__main__":
    main()
