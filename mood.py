"""주말 16시(서울) / 13:15(LA) "주말 감성" 릴스 (형 12/5): 계절 장면을 말·글자 없이 잔잔한 음악과 함께.
마감 브리프가 없는 주말 마감 자리에 post-kr/us가 깨운다(mood-weekend.yml). 카드가 없어서 영상 표지를 카드 자리에 쓴다.
영상이 안 만들어지면 아무것도 올리지 않는다(사진으로 대신 올리지 않음).

  python mood.py --region kr [--dry-run]
"""
import argparse, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo
import reel, reel_data

CAP = {"winter": ("눈 내리는 주말 ❄️", "Snowy weekend ❄️", "#겨울 #눈", "#winter #snow"),
       "spring": ("꽃 피는 주말 🌸", "Spring weekend 🌸", "#봄 #꽃", "#spring #flowers"),
       "summer": ("여름밤 🌙", "Summer nights 🌙", "#여름 #여름밤", "#summer #summernights"),
       "fall": ("가을 산책 🍂", "Autumn walk 🍂", "#가을 #단풍", "#autumn #fallvibes")}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(); ko = a.region == "kr"
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date()
    m = day.month; season = "winter" if m in (12, 1, 2) else "spring" if m in (3, 4, 5) else "summer" if m in (6, 7, 8) else "fall"
    reel_data.save("mood", a.region, {"day": day.isoformat()})
    os.makedirs("reel_out", exist_ok=True); stem = f"reel_out/mood-{a.region}-{day}"
    if not reel.cute("mood", a.region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("주말 감성 영상을 못 만듦 → 이번 주는 올리지 않음")
    if a.dry_run: print("(테스트) 영상만 만듦:", stem + ".mp4"); return
    vu, cu = reel.upload([stem + ".mp4", stem + ".jpg"])
    c = CAP[season]
    cap = (f"{c[0]}\n\n#주말감성 {c[2]} #힐링 #주말 #레드덴바" if ko else f"{c[1]}\n\n#weekendmood {c[3]} #cozy #weekend #reddenva")
    meta = {"date": day.isoformat(), "image_url": cu, "video_url": vu, "threads_video": True, "caption": cap, "title": "weekend mood"}
    json.dump(meta, open(f"out/mood-{a.region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": meta["date"], "image_url": cu, "video_url": vu, "cover_url": cu}, open(f"reel_out/{a.region}-video.json", "w", encoding="utf-8"))
    print("주말 감성 준비 완료:", vu)


if __name__ == "__main__":
    main()
