"""덴바 픽템 릴스 (형 12/25 "만들어"): 16시 주방·리빙(12/27부터 하루씩 번갈아), 19시 아이디어 가전(12/27부터) (한국만. 미국은 Walmart 승인 뒤).
data/picks-kr.json에서 오늘 제품을 차례로 고르고(최근 것 제외) 카드 + 영상(shorts_cute, Pixabay 생활 영상 + 쿠팡 대표 사진)을 만든다.
영상엔 링크·가격 없음. 캡션 끝에 쿠팡 파트너스 문구 한 줄, 링크는 프로필(블로그 덴바 픽템)로 안내.
영상이 안 만들어지면 아무것도 올리지 않는다.

  python pick.py --slot kitchen [--dry-run] [--pick chopper]
"""
import argparse, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
SLOT_KO = {"kitchen": "주방", "living": "리빙", "gadget": "아이디어 가전"}
DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."


def state(slot):
    p = os.path.join(ROOT, "state", f"pick_{slot}_kr.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def choose(slot, items, day):
    st = state(slot)
    for x in st:
        if x.get("date") == day.isoformat(): return x["key"]   # 오늘 이미 고름 → 같은 것
    used = [x["key"] for x in st]
    keys = [x["key"] for x in items]
    import weekly_pick
    wk = weekly_pick.first(slot, day, set(keys) - {x["key"] for x in st[-(len(keys) // 2):]})   # 형 12/30: 일요일 조사 추천 먼저 (최근 절반은 빼고)
    if wk: return wk
    fresh = [k for k in keys if k not in used]                    # 한 바퀴 다 돌 때까지 안 겹치게
    if fresh: return fresh[0]
    last = {x["key"] for x in st[-(len(keys) // 2):]}             # 한 바퀴 뒤엔 최근 절반 빼고 오래된 순
    for x in st:
        if x["key"] not in last: return x["key"]
    return keys[day.toordinal() % len(keys)]


def caption(p, slot):
    pts = "".join(f"✔️ {f[0]}\n" for f in (p.get("feats") or [])[:3])
    return (f"덴바 픽템 · {SLOT_KO[slot]}: {p['name']} 🛒\n{p['why']}\n{pts}"
            f"🔗 제품 정보는 프로필 링크 → 덴바 픽템에서 볼 수 있어요.\n\n#덴바픽템 #살림템 #{ {'kitchen': '주방템', 'living': '리빙템', 'gadget': '아이디어가전'}[slot] } #레드덴바\n\n{DISCLOSURE}")


def threads_caption(p, slot):
    """스레드는 글 안 링크가 눌림 → 쿠팡에 스레드가 등록된 뒤(data/pick-links.json threads=true)엔 링크를 바로. 그 전엔 프로필 안내."""
    on = json.load(open(os.path.join(ROOT, "data/pick-links.json"), encoding="utf-8")).get("threads") and p.get("url")
    pts = "".join(f"✔️ {f[0]}\n" for f in (p.get("feats") or [])[:3])
    tail = f"👉 {p['url']}" if on else "제품 정보는 프로필 링크 → 덴바 픽템에 있어요."
    return f"덴바 픽템 · {SLOT_KO[slot]}: {p['name']} 🛒\n{p['why']}\n{pts}{tail}\n\n{DISCLOSURE}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--slot", required=True, choices=list(SLOT_KO)); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pick")
    a = ap.parse_args(); region = "kr"; kind = f"pick_{a.slot}"
    sys.path.insert(0, ROOT); import pick_card, reel, reel_data
    day = dt.datetime.now(ZoneInfo("Asia/Seoul")).date()
    items = pick_card.load(a.slot)
    key = a.pick or choose(a.slot, items, day); p = dict(next(x for x in items if x["key"] == key)); p["hook"] = __import__("weekly_pick").hook(a.slot, key, day) or p.get("hook"); print("오늘의 덴바 픽템:", a.slot, day, key, p["name"])
    os.makedirs("out", exist_ok=True); os.makedirs("reel_out", exist_ok=True); os.makedirs("reel_in", exist_ok=True)
    ph = pick_card.photo(p["img"], os.path.abspath(f"reel_in/pick-{key}.jpg"))
    card = os.path.abspath(f"out/{kind}-{region}-{day}.jpg"); pick_card.render(a.slot, key, card, ph)
    p.update(day=day.isoformat(), slot=a.slot, photo=ph, cards=[card]); reel_data.save("pick", region, p)
    stem = f"reel_out/{kind}-{region}-{day}"
    if not reel.cute("pick", region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("덴바 픽템 영상을 못 만듦 → 오늘은 올리지 않음")
    if a.dry_run: print("(테스트) 영상만 만듦:", stem + ".mp4"); return
    import shutil; kc = stem + "-card.jpg"; shutil.copy(card, kc)
    vu, cu, ku = reel.upload([stem + ".mp4", stem + ".jpg", kc])
    meta = {"date": day.isoformat(), "image_url": ku, "caption": caption(p, a.slot), "title": p["name"], "key": key, "threads_caption": threads_caption(p, a.slot)}
    json.dump(meta, open(f"out/{kind}-{region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": meta["date"], "image_url": ku, "video_url": vu, "cover_url": cu}, open(f"reel_out/{region}-video.json", "w", encoding="utf-8"))
    st = [x for x in state(a.slot) if x.get("date") != meta["date"]] + [{"date": meta["date"], "key": key}]
    os.makedirs("state", exist_ok=True); json.dump(st[-60:], open(f"state/pick_{a.slot}_kr.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("덴바 픽템 준비 완료:", vu)


if __name__ == "__main__":
    main()
