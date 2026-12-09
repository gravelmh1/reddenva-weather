"""동전 던지기 회전 장면 시안용 재료 (형 12/9) — 실제 state/dart_*.json 기록으로 reel_in/dart-{r}.json 만듦. 게시 안 함."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dart

os.makedirs("reel_in", exist_ok=True)
for r in ("kr", "us"):
    ko = r == "kr"; st = json.load(open(f"state/dart_{r}.json", encoding="utf-8"))["picks"]
    new = st[-1]; done = [p for p in st[:-1] if "result" in p]; last = done[-1] if done else None
    if not last and r == "us":  # 미국은 아직 1주차 → 시안용으로 12/2 동전(내린다)을 오늘 지수로 채점한 모습
        import datetime as dt
        c0, now = dart.closes(r); e = new["entry"]; x = c0[max(c0)]
        last = dict(new, exit=x, result=x / e - 1, hit=(x / e - 1 > 0) == (new["call"] == "up")); new = dict(week=2, date="2026-12-09", call="up", entry=x)
        st = [last, new]
    if last:
        import datetime as dt
        try:
            c0, _ = dart.closes(r); d0 = dt.date.fromisoformat(last["date"]); d1 = d0 + dt.timedelta(days=7)
            last = dict(last, path=[c0[k] for k in sorted(c0) if d0 <= k <= d1])
        except Exception as ex: print("지수 흐름 못 가져옴:", ex)
    c = dict(region=r, day=new["date"], handle=f"@reddenva.{r}", week=new["week"], new=new, last=last, rec=dart.record(st[:-1]),
             index_name=dart.CFG[r]["index_name"])
    card = f"out/dart-{r}-{new['date']}.jpg"
    if not os.path.exists(card): card = sorted(x for x in os.listdir("out") if x.startswith(f"dart-{r}-20") and x.endswith(".jpg"))[-1]; card = "out/" + card
    json.dump({"c": c, "cards": [os.path.abspath(card)], "day": new["date"]}, open(f"reel_in/dart-{r}.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(r, c["new"], c["rec"])
