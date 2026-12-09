"""수요일 동전 던지기 릴스 다시 만들기 (dart-redo.yml). 12/9 형: 옛 게시물 지웠으니 새 버전(금화 회전·지난주 결과 먼저)으로 다시.
state/dart_{region}.json의 실제 기록 + 지난주 지수 흐름으로 새 컨셉 영상을 만들어 Release 'reels'에 덮어쓴다."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dart

region = sys.argv[1]
if len(sys.argv) > 2 and sys.argv[2] == "yt-prep":  # yt_post.py(weekly)가 읽는 파일을 동전 던지기로 맞춤 (저장소엔 안 올림)
    m = json.load(open(f"out/dart-{region}-latest.json", encoding="utf-8"))
    base = f"https://github.com/gravelmh1/reddenva-weather/releases/download/reels/dart-{region}-{m['date']}"
    json.dump(m, open(f"out/{region}-post.json", "w", encoding="utf-8"), ensure_ascii=False)
    os.makedirs("reel_out", exist_ok=True)
    json.dump(dict(date=m["date"], image_url=m["image_url"], video_url=base + ".mp4", cover_url=base + ".jpg"), open(f"reel_out/{region}-video.json", "w", encoding="utf-8"))
    sf = f"state/{region}_yt_weekly.txt"
    if os.path.exists(sf): os.remove(sf)
    print("쇼츠 준비:", base); sys.exit(0)
st = json.load(open(f"state/dart_{region}.json", encoding="utf-8"))["picks"]
new = st[-1]; day = new["date"]; done = [p for p in st[:-1] if "result" in p]; last = done[-1] if done else None
if last:
    try:
        c0, _ = dart.closes(region); d0 = dt.date.fromisoformat(last["date"]); d1 = d0 + dt.timedelta(days=7)
        last = dict(last, path=[c0[k] for k in sorted(c0) if d0 <= k <= d1])
    except Exception as e: print("지수 흐름 못 가져옴 (그래프는 두 점으로):", e)
import reel, shorts_cute
c = dict(region=region, day=day, handle=f"@reddenva.{region}", week=new["week"], new=new, last=last, rec=dart.record(st[:-1]),
         index_name=dart.CFG[region]["index_name"])
card = os.path.abspath(f"out/dart-{region}-{day}.jpg"); assert os.path.exists(card), card
os.makedirs("reel_out", exist_ok=True)
mp4, jpg = f"reel_out/dart-{region}-{day}.mp4", f"reel_out/dart-{region}-{day}.jpg"
shorts_cute.make("dart", region, {"c": c, "cards": [card], "day": day}, mp4, cover=jpg)
print(reel.upload([mp4, jpg]))
