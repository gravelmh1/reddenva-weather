"""out/{region}-post.json(post_slot.py가 정한 '지금 올릴 카드')을 Instagram에 직접 올린다.
예전에는 Make가 이 파일을 읽어 올렸지만(실행마다 5크레딧), 이제 Make는 워크플로만 깨우고(1크레딧) 게시는 여기서 한다.

- 워크플로 입력 ig=true 일 때만 호출된다 (Make 본문에서 켜고 끔 → 전환 전에는 중복 게시 없음).
- IG_TOKEN_{KR,US}: 시스템 사용자 토큰(EAA…, 만료 없음) 또는 Instagram 로그인 방식 장기 토큰(IGAA…).
- state/{region}_ig_{slot}.txt 에 오늘 날짜가 있으면 다시 올리지 않는다.

  python ig_post.py --region us --slot weather
"""
import argparse, calendar, datetime as dt, json, os, time
from zoneinfo import ZoneInfo
import requests
import publish, weather

# Instagram 비즈니스 계정 번호 (공개 정보, Meta 개발자 화면·Make에 보이는 값)
IG_IDS = {"kr": "17841415970047103", "us": "17841468623391374"}


def already_up(region, token, caption, hours=20):
    """최근 20시간 안에 똑같은 캡션으로 올라간 게시물이 있으면 그 게시물. 확인 못 하면 None(그냥 진행)."""
    try:
        r = requests.get(f"{publish.ig_base(token)}/{IG_IDS[region]}/media", params={"fields": "id,timestamp,permalink,caption", "limit": 20},
                         headers={"Authorization": f"Bearer {token}"}, timeout=30); r.raise_for_status()
        for m in r.json().get("data", []):
            age = time.time() - calendar.timegm(time.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))
            if (m.get("caption") or "").strip() == caption.strip() and age < hours * 3600: return m
    except Exception as e: print("중복 확인 실패(무시):", e)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True, choices=list(weather.REGIONS))
    ap.add_argument("--slot", required=True)
    a = ap.parse_args()
    R = a.region.upper()
    day = dt.datetime.now(ZoneInfo(weather.REGIONS[a.region]["tz"])).date().isoformat()
    token = os.environ.get(f"IG_TOKEN_{R}", "").strip()
    if not token:
        raise SystemExit(f"IG_TOKEN_{R} 비밀값이 없어요. 게시하지 못함")
    # 아기 동물은 자기 카드 파일을 직접 읽는다. post.json은 다른 실행(날씨 다시 올리기 등)이 기다리는 사이 덮어쓸 수 있음 (12/1 미국: 10시에 아기 동물 대신 날씨 카드가 올라감)
    mp = f"out/{a.slot}-{a.region}-latest.json" if a.slot in ("baby", "mood", "yesno", "dessert", "dish", "city", "ai", "pick_kitchen", "pick_living", "pick_gadget", "story") else f"out/{a.region}-post.json"
    meta = json.load(open(mp, encoding="utf-8")); meta.setdefault("image_url2", ""); meta.setdefault("image_url3", "")
    if meta.get("date") != day or not meta.get("image_url"):
        print(f"오늘 올릴 카드 없음({meta.get('date')}). 건너뜀"); return
    sf = f"state/{a.region}_ig_{a.slot}.txt"
    if meta.get("title") == "netflix of the week":  # 형 12/30 "넷플릭스는빼": 인스타 조회수 1~4회라 인스타엔 안 올림 (유튜브·스레드는 그대로)
        print("Instagram: 넷플릭스 카드는 인스타에 안 올림 (형 12/30). 건너뜀")
        open(sf, "w").write(day + "\n"); return
    if os.path.exists(sf) and open(sf).read().strip() == day:
        print("Instagram: 오늘 이 시각 카드는 이미 게시함. 건너뜀"); return
    if token.startswith("EAA"):  # 시스템 사용자 토큰: 계정 번호를 직접 지정
        me = requests.get(f"{publish.FB}/{IG_IDS[a.region]}", params={"fields": "username"},
                          headers={"Authorization": f"Bearer {token}"}, timeout=30)
        me.raise_for_status(); me = me.json(); me["user_id"] = IG_IDS[a.region]
    else:
        r = requests.get(f"{publish.IG}/me", params={"fields": "user_id,username"},
                         headers={"Authorization": f"Bearer {token}"}, timeout=30)
        r.raise_for_status(); me = r.json()
    os.environ[f"IG_USER_ID_{R}"] = str(me.get("user_id") or me["id"])
    import reel
    vf, v = f"reel_out/{a.region}-video.json", {}  # reel.py가 같은 실행에서 만든 영상 (같은 카드일 때만)
    if os.path.exists(vf): v = json.load(open(vf, encoding="utf-8"))
    if v.get("date") == day and v.get("image_url") == meta["image_url"]: meta.update(video_url=v["video_url"], cover_url=v.get("cover_url"))
    if reel.enabled(a.region) and not meta.get("video_url"):  # 형: 인스타는 반드시 릴스 → 카드 그림으로 대신 올리지 않고 누락으로 남겨 재시도
        print("::error::릴스 영상이 없어 인스타 게시 안 함 (다시 만들어 올림)"); return
    dup = already_up(a.region, token, meta["caption"])
    if dup:  # 지난 실행이 올려 놓고 응답만 못 받은 경우 → 다시 올리면 중복
        print("Instagram: 같은 글이 이미 계정에 있음 → 건너뜀", dup["permalink"]); import links
        links.save(a.region, f"{a.slot}-{day}", "instagram", dup["id"]); open(sf, "w").write(day + "\n"); return
    import claim as _claim   # 형 12/21: only one of two runs that wake together may post (KR AI went up twice)
    prev = open(sf).read().strip() if os.path.exists(sf) else ""
    if not _claim.claim(sf, day):
        print("Instagram: 다른 실행이 오늘 이 카드를 이미 올렸거나 올리는 중. 건너뜀"); return
    try:
        urls = [u for u in (meta["image_url"], meta.get("image_url2"), meta.get("image_url3")) if u]
        pid = None
        if meta.get("video_url"):
            try:
                pid = publish.instagram_reel(a.region, meta["video_url"], meta.get("cover_url"), meta["caption"])
            except Exception as e:  # 그림으로 대신 올리지 않음 → 매일 게시 점검(daily_check.py)이 계정을 확인하고 다시 올림
                print("::error::릴스 게시 실패 → 이번엔 안 올림:", e); _claim.release(sf, day, prev); return
            print("릴스로 게시")
        elif len(urls) > 1:
            pid = publish.instagram_carousel(a.region, urls, meta["caption"])
        else:
            pid = publish.instagram(a.region, urls[0], meta["caption"])
        print(f"Instagram 게시 완료: @{me.get('username')} {pid}")
    except BaseException:
        _claim.release(sf, day, prev); raise
    import links; links.save(a.region, f"{a.slot}-{day}", "instagram", pid)
    os.makedirs("state", exist_ok=True)
    open(sf, "w").write(day + "\n")   # same bytes as claim.py


if __name__ == "__main__":
    main()
