"""Make는 하루 두 번(아침 날씨 시각, 낮 1시 주간 시각) 항상 같은 워크플로(post-{region}.yml)를 깨우고,
항상 같은 파일(out/{region}-post.json)을 읽는다. 어떤 카드를 낼지는 여기서 현지 시각으로 정한다.
(Make 안에 시간 수식을 두면 편집하다 깨지기 쉬워서 전부 이쪽으로 옮김)

  python post_slot.py kr              → 'slot=weather/weekly/morning/close/wrap/ahead' (토·일 아침 = 주간 정리·다음 주 일정) 출력 ($GITHUB_OUTPUT 용)
  python post_slot.py kr --clear      → post.json을 '게시할 것 없음'으로 (주간 시각 시작할 때. 실패해도 아침 날씨가 다시 올라가지 않게)
  python post_slot.py kr --write SLOT → 오늘 게시할 카드 정보를 post.json에 기록 (baby = 매일 10시 아기 동물, baby-daily-*.yml)
"""
import datetime as dt, json, os, shutil, sys
from zoneinfo import ZoneInfo

region = sys.argv[1]
now = dt.datetime.now(ZoneInfo({"kr": "Asia/Seoul", "us": "America/Los_Angeles"}[region])); day = now.date().isoformat()
post = f"out/{region}-post.json"
NONE = {"date": "none", "image_url": "", "image_url2": "", "image_url3": "", "caption": "", "title": ""}


def today(path):
    return os.path.exists(path) and json.load(open(path, encoding="utf-8")).get("date") == day


if len(sys.argv) == 2:
    # 낮 12~13시대 = 주간(월 책·화 바뀌는 법과 세금·수 피부 상식·목 파생 브리핑·금 주말 여행·토 동물 상식·일 넷플릭스) 시각. 한국판은 미국 서머타임 때 12시에 깨워지므로 12시도 포함.
    # 모닝·마감 브리프: Make 무료 요금제는 켜 둘 수 있는 시나리오가 2개뿐이라, 기존 두 시나리오에 시각만 더 넣고 여기서 구분한다.
    # Make 시계(미국 동부) 기준 — 한국: 16시 날씨 · 17시 모닝 · 02시 마감 · 23시 주간 / 미국: 09:05 날씨 · 09:30 모닝 · 16:00 주간 · 16:15 마감
    et = now.astimezone(ZoneInfo("America/New_York"))
    if region == "kr":
        slot = ("wrap" if now.weekday() == 5 else "ahead" if now.weekday() == 6 else "morning") if et.hour == 17 else "close" if et.hour in (2, 3) else "weekly" if now.hour in (12, 13) else "weather"
    else:
        slot = ("wrap" if now.weekday() == 5 else "ahead" if now.weekday() == 6 else "morning") if et.hour == 9 and et.minute >= 20 else "close" if et.hour == 16 and et.minute >= 10 else "weekly" if now.hour in (12, 13) else "weather"
    if slot == "weather":  # 형 12/20 "매일 아침 레드덴바 날씨 없애자" → 아침 날씨 게시 안 함 (Make가 깨워도 바로 끝남)
        print("slot="); sys.exit(0)
    if slot == "close" and now.weekday() >= 5:  # 주말엔 마감이 없음 → 그 자리에 "주말 감성" 영상 (형 12/5). 다른 게시 단계는 건너뛰게 slot은 비움
        print("slot="); print("mood=1")
    else:
        print("slot=" + slot)
elif sys.argv[2] == "--clear":
    json.dump(NONE, open(post, "w", encoding="utf-8")); print("post.json 비움")
elif sys.argv[2] == "--write":
    slot = sys.argv[3]
    src = [f"out/{region}-latest.json"] if slot == "weather" else [f"out/{slot}-{region}-latest.json"] if slot in ("morning", "close", "wrap", "ahead", "baby") else [f"out/books-{region}-latest.json", f"out/law-{region}-latest.json", f"out/skin-{region}-latest.json", f"out/puppy-{region}-latest.json", f"out/deriv-{region}-latest.json", f"out/trip-{region}-latest.json", f"out/facts-{region}-latest.json", f"out/netflix-{region}-latest.json"]
    for p in src:
        if today(p):
            m = json.load(open(p, encoding="utf-8")); m.setdefault("image_url2", ""); m.setdefault("image_url3", "")  # 2·3장이면 Make가 캐러셀로
            json.dump(m, open(post, "w", encoding="utf-8"), ensure_ascii=False); print("post.json ←", p); break
    else:
        json.dump(NONE, open(post, "w", encoding="utf-8")); print("오늘 게시할 카드 없음 → post.json 비움")
