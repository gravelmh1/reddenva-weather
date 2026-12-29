""""오늘의 도시" 릴스 (형 12/6): 한국판 = 세계 도시 여행지, 미국판 = 미국 도시. 하루 한 도시.
data/cities.json에서 오늘 도시를 고르고(제철 우선, 최근 것 제외) 도시 카드 + 영상(shorts_cute, Pixabay·Pexels 실제 도시 영상)을 만든다.
영상이 안 만들어지면 아무것도 올리지 않는다.

  python city.py --region kr [--dry-run] [--pick paris]
"""
import argparse, datetime as dt, json, os, random, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
RECENT = 90   # 일 (형 12/29)


def pool(region):
    return json.load(open(os.path.join(ROOT, "data", "cities.json"), encoding="utf-8"))[region]


def state(r):
    p = os.path.join(ROOT, "state", f"city_{r}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def pick(region, day):
    P = pool(region); mine = state(region)
    if any(x.get("date") == day.isoformat() for x in mine):
        return next(x["key"] for x in mine if x.get("date") == day.isoformat())
    # 형 12/29 "모든 컨텐츠!": 90일 안에 나온 도시는 다시 안 고르고, 한 번도 안 나온 도시 먼저. 목록은 tools/fresh_refill.py가 매주 채움.
    cut = (day - dt.timedelta(days=RECENT)).isoformat(); seen = {x["key"] for x in mine}
    recent = {x["key"] for x in mine if x.get("date", "") >= cut}
    rnd = random.Random(day.toordinal() * (2 if region == "kr" else 3))
    seas = [k for k, v in P.items() if day.month in (v.get("season") or [])]
    for new_only in (True, False):
        for cand in (seas, list(P)):
            c = [k for k in cand if k not in recent and (k not in seen or not new_only)]
            if c: return rnd.choice(sorted(c))
    last = {}
    for x in mine: last[x["key"]] = x.get("date", "")
    return min(sorted(P), key=lambda k: last.get(k, ""))


def caption(d, ko):
    if ko:
        return f"오늘의 도시: {d['name_ko']} ✈️\n{d['say_ko']}\n\n#오늘의도시 #세계여행 #여행지추천 #{d['name_ko']}여행 #레드덴바"
    tagn = d["name_en"].replace(" ", "").lower()
    return f"City of the day: {d['name_en']} ✈️\n{d['say_en']}\n\n#cityoftheday #ustravel #travelusa #{tagn} #reddenva"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pick")
    a = ap.parse_args(); ko = a.region == "kr"
    sys.path.insert(0, ROOT); import city_card, reel, reel_data
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date()
    key = a.pick or pick(a.region, day); d = dict(pool(a.region)[key]); print("오늘의 도시:", a.region, day, key)
    os.makedirs("out", exist_ok=True); os.makedirs("reel_out", exist_ok=True)
    card = os.path.abspath(f"out/city-{a.region}-{day}.jpg"); city_card.render(key, a.region, card, day)
    d.update(day=day.isoformat(), key=key, cards=[card]); reel_data.save("city", a.region, d)
    stem = f"reel_out/city-{a.region}-{day}"
    if not reel.cute("city", a.region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("도시 영상을 못 만듦 → 오늘은 올리지 않음")
    if a.dry_run: print("(테스트) 영상만 만듦:", stem + ".mp4"); return
    import shutil; kc = stem + "-card.jpg"; shutil.copy(card, kc)   # 표지(stem.jpg)와 이름이 겹치지 않게
    vu, cu, ku = reel.upload([stem + ".mp4", stem + ".jpg", kc])
    meta = {"date": day.isoformat(), "image_url": ku, "caption": caption(d, ko), "title": d["name_ko" if ko else "name_en"], "key": key}
    json.dump(meta, open(f"out/city-{a.region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": meta["date"], "image_url": ku, "video_url": vu, "cover_url": cu}, open(f"reel_out/{a.region}-video.json", "w", encoding="utf-8"))
    st = [x for x in state(a.region) if x.get("date") != meta["date"]] + [{"date": meta["date"], "key": key}]
    os.makedirs("state", exist_ok=True); json.dump(st[-500:], open(f"state/city_{a.region}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("오늘의 도시 준비 완료:", vu)


if __name__ == "__main__":
    main()
