"""일요일 vidIQ 조사에서 고른 이번 주 추천 (형 12/30 "연결해야지 당연히").
data/weekly-picks.json을 매주 일요일 저녁(LA) Claude 예약 작업이 채운다. pick.py·dish.py가 순서대로 고르기 전에 먼저 본다.
파일이 없거나, 지난주 것이거나, 목록에 없는 key면 그냥 원래 순서대로 → 게시는 절대 안 멈춘다.

{"week_start": "2027-01-04",  월요일. 그 주 월~일에만 씀
 "evidence": "조사 한 줄",
 "kitchen": [{"key": "ovenfryer", "hook": "질문 한 줄(22자까지)"}], "living": [...], "gadget": [...],   data/picks-kr.json에 있는 key만
 "dish_kr": [{"key": "gambas"}], "dish_us": [{"key": "lasagna"}]}                                     data/dishes.json에 있는 key만

  python weekly_pick.py   파일 검사 (무시될 것이 있으면 이유를 적고 1로 끝남)
"""
import datetime as dt, json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(ROOT, "data", "weekly-picks.json")
SLOTS = ("kitchen", "living", "gadget", "dish_kr", "dish_us")
BAD = re.compile(r"꿀템|\d\s*원|만원|가격|최저가|할인|세일|특가|완치|치료|100%|써\s?봤|써\s?보니|내돈내산|https?:|[#$₩]")


def hook_ok(h):
    h = h.strip() if isinstance(h, str) else ""
    return h if 4 <= len(h) <= 22 and not BAD.search(h) else ""


def picks(slot, day):
    """이번 주 추천 [{key, hook}] (없으면 [])."""
    try:
        d = json.load(open(FILE, encoding="utf-8")); start = dt.date.fromisoformat(d["week_start"])
        if not start <= day <= start + dt.timedelta(days=6): return []
        return [{"key": x["key"], "hook": hook_ok(x.get("hook"))} for x in d.get(slot) or [] if isinstance(x, dict) and isinstance(x.get("key"), str)]
    except Exception as e:
        print("이번 주 추천 안 씀:", str(e)[:100]); return []


def first(slot, day, allowed):
    """allowed(지금 써도 되는 key) 안에 있는 첫 추천 key, 없으면 None."""
    k = next((x["key"] for x in picks(slot, day) if x["key"] in allowed), None)
    if k: print("이번 주 조사 추천:", slot, k)
    return k


def hook(slot, key, day):
    return next((x["hook"] for x in picks(slot, day) if x["key"] == key), "")


def check():
    d = json.load(open(FILE, encoding="utf-8")); bad = []; n = 0
    P = json.load(open(os.path.join(ROOT, "data", "picks-kr.json"), encoding="utf-8")); D = json.load(open(os.path.join(ROOT, "data", "dishes.json"), encoding="utf-8"))
    ok = {s: {x["key"] for x in P[s]} for s in SLOTS[:3]}
    for r in ("kr", "us"): ok["dish_" + r] = {k for k, v in D.items() if not k.startswith("_") and r in v.get("regions", ["kr", "us"])}
    if dt.date.fromisoformat(d["week_start"]).weekday() != 0: bad.append("week_start가 월요일이 아님")
    for s, v in d.items():
        if s in ("week_start", "evidence"): continue
        if s not in SLOTS or not isinstance(v, list): bad.append(f"{s}: 모르는 칸"); continue
        for x in v:
            n += 1
            if not isinstance(x, dict) or x.get("key") not in ok[s]: bad.append(f"{s}: 목록에 없는 key {x!r}"); continue
            if x.get("hook") and not hook_ok(x["hook"]): bad.append(f"{s}/{x['key']}: 질문이 22자를 넘거나 금지어 {x['hook']!r}")
    print("\n".join(bad) if bad else f"이번 주 추천 OK: {n}개, {d['week_start']} 주"); return 1 if bad else 0


if __name__ == "__main__": sys.exit(check())
