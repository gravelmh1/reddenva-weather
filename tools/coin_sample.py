"""동전 던지기 회전 장면 시안용 재료 (형 12/9) — 실제 state/dart_*.json 기록으로 reel_in/dart-{r}.json 만듦. 게시 안 함."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dart

os.makedirs("reel_in", exist_ok=True)
for r in ("kr", "us"):
    ko = r == "kr"; st = json.load(open(f"state/dart_{r}.json", encoding="utf-8"))["picks"]
    new = st[-1]; done = [p for p in st[:-1] if "result" in p]; last = done[-1] if done else None
    c = dict(region=r, day=new["date"], handle=f"@reddenva.{r}", week=new["week"], new=new, last=last, rec=dart.record(st[:-1]),
             index_name=dart.CFG[r]["index_name"])
    card = f"out/dart-{r}-{new['date']}.jpg"
    if not os.path.exists(card): card = sorted(x for x in os.listdir("out") if x.startswith(f"dart-{r}-20") and x.endswith(".jpg"))[-1]; card = "out/" + card
    json.dump({"c": c, "cards": [os.path.abspath(card)], "day": new["date"]}, open(f"reel_in/dart-{r}.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(r, c["new"], c["rec"])
