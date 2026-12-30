"""매일 17시(서울 KST / LA) "오늘의 요리" 릴스 (형 12/14: 디저트 반응이 좋아서 요리도).
한국판 = 한국인이 좋아하는 음식, 미국판 = 미국인이 좋아하는 음식 (나라 음식에 한정 X: 파스타·스테이크·김치볶음밥 등).
data/dishes.json에서 오늘 요리를 고르고(regions에 있는 나라만, 최근 것·다른 나라 최근 것 제외) 레시피 카드 + 영상(shorts_cute, Pixabay 실제 요리 영상)을 만든다.
영상이 안 만들어지면 아무것도 올리지 않는다. 구조는 dessert.py와 같음.

  python dish.py --region kr [--dry-run] [--pick aglio]
"""
import argparse, datetime as dt, json, os, random, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
RECENT = 90   # 일(형 12/29)


def pool(region=None):
    d = json.load(open(os.path.join(ROOT, "data", "dishes.json"), encoding="utf-8"))
    return {k: v for k, v in d.items() if not k.startswith("_") and (region is None or region in v.get("regions", ["kr", "us"]))}


def state(r):
    p = os.path.join(ROOT, "state", f"dish_{r}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def pick(region, day):
    P = pool(region); mine, other = state(region), state("us" if region == "kr" else "kr")
    if any(x.get("date") == day.isoformat() for x in mine):  # 오늘 이미 고름 → 같은 것
        return next(x["key"] for x in mine if x.get("date") == day.isoformat())
    # 형 12/29 "계속 중복": 90일 안에 나온 건 다시 안 고르고, 한 번도 안 나온 것 먼저. 목록은 tools/fresh_refill.py가 매주 채움.
    cut = (day - dt.timedelta(days=RECENT)).isoformat(); seen = {x["key"] for x in mine} | {x["key"] for x in other}
    recent = {x["key"] for x in mine if x.get("date", "") >= cut} | {x["key"] for x in other[-2:]}
    import weekly_pick
    wk = weekly_pick.first(f"dish_{region}", day, set(P) - recent)   # 형 12/30: 일요일 조사 추천 먼저 (90일 안에 나온 건 빼고)
    if wk: return wk
    rnd = random.Random(day.toordinal() * (5 if region == "kr" else 7))
    for c in ([k for k in P if k not in recent and k not in seen], [k for k in P if k not in recent]):
        if c: return rnd.choice(sorted(c))
    last = {}
    for x in mine: last[x["key"]] = x.get("date", "")
    return min(sorted(P), key=lambda k: last.get(k, ""))   # 다 90일 안이면 제일 오래전에 나온 것


def caption(d, ko):
    if ko:
        return f"오늘의 요리: {d['ko']} 🍳\n{d['why_ko']} 레시피는 마지막 장면에!\n\n#오늘의요리 #집밥 #요리 #레시피 #저녁메뉴 #레드덴바"
    return f"What's for dinner? {d['en']} 🍳\n{d['why_en']} Full recipe at the end!\n\n#whatsfordinner #easyrecipe #homecooking #dinnerideas #reddenva"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pick")
    a = ap.parse_args(); ko = a.region == "kr"
    sys.path.insert(0, ROOT); import dessert_card, reel, reel_data
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date()
    key = a.pick or pick(a.region, day); d = dict(pool()[key]); print("오늘의 요리:", a.region, day, key)
    os.makedirs("out", exist_ok=True); os.makedirs("reel_out", exist_ok=True)
    card = os.path.abspath(f"out/dish-{a.region}-{day}.jpg"); dessert_card.render(key, a.region, card, day, kind="dish")
    d.update(day=day.isoformat(), key=key, cards=[card]); reel_data.save("dish", a.region, d)
    stem = f"reel_out/dish-{a.region}-{day}"
    if not reel.cute("dish", a.region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("요리 영상을 못 만듦 → 오늘은 올리지 않음")
    if a.dry_run: print("(테스트) 영상만 만듦:", stem + ".mp4"); return
    import shutil; kc = stem + "-card.jpg"; shutil.copy(card, kc)
    vu, cu, ku = reel.upload([stem + ".mp4", stem + ".jpg", kc])
    meta = {"date": day.isoformat(), "image_url": ku, "caption": caption(d, ko), "title": d["ko" if ko else "en"], "key": key}
    json.dump(meta, open(f"out/dish-{a.region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": meta["date"], "image_url": ku, "video_url": vu, "cover_url": cu}, open(f"reel_out/{a.region}-video.json", "w", encoding="utf-8"))
    st = [x for x in state(a.region) if x.get("date") != meta["date"]] + [{"date": meta["date"], "key": key}]
    os.makedirs("state", exist_ok=True); json.dump(st[-500:], open(f"state/dish_{a.region}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("오늘의 요리 준비 완료:", vu)


if __name__ == "__main__":
    main()
