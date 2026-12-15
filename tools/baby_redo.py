"""오늘의 아기 동물 릴스 다시 만들기 (baby-redo.yml). 12/7 한국판이 키 누락으로 보라색 기존 릴스로 올라간 것 복구용.
- 그날 고른 같은 영상(state/baby_{region}.json의 pick)으로 카드·새 컨셉 영상을 다시 만들어 Release에 덮어쓴다.
- 유튜브 쇼츠: 잘못 올라간 것을 지우고(links 기록) 새 영상으로 다시 올림 (yt_post가 하도록 state만 비움).
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
region, day, step = sys.argv[1], sys.argv[2], sys.argv[3]
if step == "prep":  # animals.py가 '이번 주 사진 재사용'으로 같은 영상을 쓰게 자리표시 사진을 둔다(영상 장면으로 다시 뽑힘)
    pk = json.load(open(f"state/baby_{region}.json", encoding="utf-8"))["pick"]
    assert pk["week"] == f"{region}-{day}", pk["week"]
    if not pk.get("video"):  # 12/15: 영상 대신 사진으로 나간 날 → 같은 동물을 영상으로 다시 찾게 오늘 기록(사진·동물 묶음)을 뺀다
        sf = f"state/baby_{region}.json"; st = json.load(open(sf, encoding="utf-8"))
        st["used"] = [u for u in st.get("used", []) if u != pk["id"]]
        if st.get("recent_groups"): st["recent_groups"] = st["recent_groups"][:-1]
        if st.get("recent"): st["recent"] = st["recent"][:-1]
        json.dump(st, open(sf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("사진으로 나갔던 날 → 영상으로 다시 찾음")
    os.makedirs("reel_in", exist_ok=True)
    from PIL import Image
    Image.new("RGB", (8, 8)).save(f"reel_in/baby-photo-{region}-{day}.jpg")
    print("같은 동물:", pk["name_ko"], pk["id"])
elif step == "caption":  # 12/15: 다시 고른 동물이 달라졌으면(카피바라→알파카) 인스타 캡션·유튜브 제목도 새 동물로
    import animals
    np_ = json.load(open("/tmp/baby_newpick.json", encoding="utf-8"))["pick"]
    lp = f"out/baby-{region}-latest.json"; meta = json.load(open(lp, encoding="utf-8"))
    cap = animals.build(region, np_, day, "", daily=True)[1]
    if cap != meta.get("caption"):
        meta["caption"] = cap; json.dump(meta, open(lp, "w", encoding="utf-8"), ensure_ascii=False)
        print("캡션 바꿈:", cap.splitlines()[0])
elif step == "yt":
    import requests, yt_post
    L = json.load(open(f"state/links-{region}.json", encoding="utf-8")).get(f"baby-{day}", {})
    vid = (re.search(r"shorts/([\w-]+)", L.get("youtube", "")) or [None, None])[1]
    tok = yt_post.access_token(region)
    if tok and vid:
        r = requests.delete("https://www.googleapis.com/youtube/v3/videos", params={"id": vid}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        print("유튜브 삭제:", vid, r.status_code, r.text[:200])
    sf = f"state/{region}_yt_baby.txt"
    if os.path.exists(sf): os.remove(sf)
