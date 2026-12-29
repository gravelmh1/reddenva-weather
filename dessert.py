"""매일 14시(서울 KST / LA) "오늘의 디저트" 릴스 (형 12/6, 사모님 요청: 레드덴바가 디저트 하나씩 추천).
data/desserts.json에서 오늘 디저트를 고르고(제철 우선, 최근 것·다른 나라 최근 것 제외) 레시피 카드 + 영상(shorts_cute, Pixabay 실제 베이킹 영상)을 만든다.
영상이 안 만들어지면 아무것도 올리지 않는다(사진으로 대신 올리지 않음).

  python dessert.py --region kr [--dry-run] [--pick gingerbread]
"""
import argparse, datetime as dt, json, os, random, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
RECENT = 90   # 90일 안에 나온 디저트는 다시 안 나옴 (형 12/29)


def pool():
    d = json.load(open(os.path.join(ROOT, "data", "desserts.json"), encoding="utf-8"))
    return {k: v for k, v in d.items() if not k.startswith("_")}


def state(r):
    p = os.path.join(ROOT, "state", f"dessert_{r}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def pick(region, day):
    P = pool(); mine, other = state(region), state("us" if region == "kr" else "kr")
    if any(x.get("date") == day.isoformat() for x in mine):  # 오늘 이미 고름 → 같은 것 (다시 실행해도 바뀌지 않게)
        return next(x["key"] for x in mine if x.get("date") == day.isoformat())
    seas = [k for k, v in P.items() if day.month in (v.get("season") or [])]
    year = [k for k, v in P.items() if not v.get("season")]
    # 형 12/29 "계속 중복": 90일 안에 나온 건 다시 안 고르고, 한 번도 안 나온 것 먼저. 목록은 tools/fresh_refill.py가 매주 채움.
    cut = (day - dt.timedelta(days=RECENT)).isoformat(); seen = {x["key"] for x in mine} | {x["key"] for x in other}
    recent = {x["key"] for x in mine if x.get("date", "") >= cut} | {x["key"] for x in other[-2:]}
    rnd = random.Random(day.toordinal() * (2 if region == "kr" else 3))
    for new_only in (True, False):
        for cand in (seas, year, list(P)):
            c = [k for k in cand if k not in recent and (k not in seen or not new_only)]
            if c:
                # 제철 디저트는 3일에 한 번 정도만 (계속 쿠키만 나오지 않게)
                if cand is seas and rnd.random() > 0.35: continue
                return rnd.choice(sorted(c))
    last = {}
    for x in mine: last[x["key"]] = x.get("date", "")
    return min(sorted(P), key=lambda k: last.get(k, ""))


def caption(d, ko):
    if ko:
        return f"오늘의 디저트: {d['ko']} 🍰\n{d['why_ko']} 레시피는 마지막 장면에!\n\n#오늘의디저트 #홈베이킹 #베이킹 #디저트레시피 #레드덴바"
    return f"Today's dessert: {d['en']} 🍰\n{d['why_en']} Full recipe at the end!\n\n#todaysdessert #homebaking #baking #dessertrecipe #reddenva"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pick")
    a = ap.parse_args(); ko = a.region == "kr"
    sys.path.insert(0, ROOT); import dessert_card, reel, reel_data
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date()
    key = a.pick or pick(a.region, day); d = dict(pool()[key]); print("오늘의 디저트:", a.region, day, key)
    os.makedirs("out", exist_ok=True); os.makedirs("reel_out", exist_ok=True)
    card = os.path.abspath(f"out/dessert-{a.region}-{day}.jpg"); dessert_card.render(key, a.region, card, day)
    d.update(day=day.isoformat(), key=key, cards=[card]); reel_data.save("dessert", a.region, d)
    stem = f"reel_out/dessert-{a.region}-{day}"
    if not reel.cute("dessert", a.region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("디저트 영상을 못 만듦 → 오늘은 올리지 않음")
    if a.dry_run: print("(테스트) 영상만 만듦:", stem + ".mp4"); return
    import shutil; kc = stem + "-card.jpg"; shutil.copy(card, kc)   # 표지(stem.jpg)와 이름이 겹치지 않게
    vu, cu, ku = reel.upload([stem + ".mp4", stem + ".jpg", kc])
    meta = {"date": day.isoformat(), "image_url": ku, "caption": caption(d, ko), "title": d["ko" if ko else "en"], "key": key}
    json.dump(meta, open(f"out/dessert-{a.region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": meta["date"], "image_url": ku, "video_url": vu, "cover_url": cu}, open(f"reel_out/{a.region}-video.json", "w", encoding="utf-8"))
    st = [x for x in state(a.region) if x.get("date") != meta["date"]] + [{"date": meta["date"], "key": key}]
    os.makedirs("state", exist_ok=True); json.dump(st[-500:], open(f"state/dessert_{a.region}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("오늘의 디저트 준비 완료:", vu)


if __name__ == "__main__":
    main()
