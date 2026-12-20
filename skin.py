"""수요일 시리즈 "피부 좋아지는 상식" / "SKIN SMARTS" (형 12/20: 동전 던지기 대신, 실용 팁 하나를 자세히).

- 팁 내용은 아래 목록에 사람이 미리 정리해 둔 것만 쓴다 (미국피부과학회 AAD가 공개한 일반 피부 관리 팁 수준).
  AI는 이 글을 레드덴바 말투로 쉽게 풀기만 하고, 사실 검사(explainer.verify)로 한 번 더 대조한다.
- 의학적 주장·치료·제품·브랜드 금지. 화면·캡션에 날짜·요일 없음.
- 한국판·미국판 같은 주에 같은 팁 (각자 언어로). 지난 팁은 다시 쓰지 않음 (목록을 다 돌면 처음부터).

  python skin.py --region kr [--dry-run] [--force] [--tip moisturize_fast]
"""
import argparse, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import explainer

SRC = {"kr": "미국피부과학회(AAD) 피부 관리 팁", "us": "AAD skin care tips"}

# (키, 사실 정리) — 사람이 확인한 일반 상식만. 숫자는 AAD 안내에 있는 것만.
TIPS = [
    ("moisturize_fast", "Apply moisturizer right after washing your face or showering, while the skin is still slightly damp (within a few minutes). "
     "Moisturizers work by trapping existing moisture in the skin, so putting it on damp skin locks in more water. Pat skin dry with a towel first instead of rubbing."),
    ("sunscreen_cloudy", "Wear sunscreen even on cloudy or cold days. Up to 80% of the sun's UV rays can pass through clouds, and UV rays still reach the skin in winter. "
     "Snow, sand and water reflect UV rays and can increase exposure. Use a broad-spectrum sunscreen with SPF 30 or higher on skin not covered by clothing."),
    ("reapply_2h", "Sunscreen wears off, so reapply it about every two hours when outdoors, and right after swimming or sweating. "
     "Even water-resistant sunscreen needs reapplying after time in water. Most adults need about 1 ounce of sunscreen (enough to fill a shot glass) to cover the body."),
    ("lukewarm_water", "Wash your face with lukewarm water, not hot water. Hot water strips away the skin's natural oils and can leave skin dry and irritated. "
     "Apply a gentle cleanser with your fingertips; using a washcloth or sponge to scrub can irritate skin."),
    ("pat_dry", "After washing, gently pat your skin dry with a clean, soft towel instead of rubbing. Rubbing can irritate the skin. "
     "Leaving a little moisture on the skin before moisturizing helps the moisturizer work better."),
    ("short_shower", "Keep showers and baths short, about 5 to 10 minutes, and use warm rather than hot water. Long, hot showers remove the skin's natural oils and can dry out skin, especially in winter. "
     "Apply moisturizer within a few minutes after drying off."),
    ("humidifier", "In dry winter air, a humidifier at home can help. Heating dries indoor air, and dry air pulls moisture from the skin. "
     "Adding moisture to the air, for example in the bedroom while you sleep, can help skin feel less dry."),
    ("lip_balm_spf", "Lips can get sunburned too. Use a lip balm with SPF 30 or higher when you're outside, and reapply it often. "
     "For dry, chapped lips, choose a balm that does not sting or burn when you apply it, and avoid licking your lips, which dries them more."),
    ("patch_test", "Before using a new skin care product all over your face, test it first. Apply a small amount to a small area (for example the inner arm or a small spot) twice a day for several days. "
     "If no redness, itching or other reaction appears, the product is less likely to irritate your skin. Try new products one at a time so you can tell which one causes a problem."),
    ("no_popping", "Don't pop, squeeze or pick at pimples. Popping can push bacteria and pus deeper into the skin, causing more swelling and redness, and it can leave scars or dark spots that last longer than the pimple. "
     "Let pimples heal on their own or see a dermatologist for stubborn acne."),
    ("wash_after_sweat", "Wash your face after sweating, for example after exercise. Sweat, especially under a hat or helmet, can make acne worse when it stays on the skin. "
     "Wash as soon as you can with a gentle cleanser and lukewarm water."),
    ("hands_off_face", "Try not to touch your face throughout the day. Hands pick up dirt, oil and bacteria, and touching the face can spread them to the skin and cause flare-ups. "
     "Resting your chin or cheek on your hand is a common habit to notice and stop."),
    ("makeup_off", "Remove makeup before going to bed. Sleeping in makeup can clog pores. "
     "Use a gentle cleanser or makeup remover, wash with lukewarm water, and pat the skin dry before applying moisturizer."),
    ("fragrance_free", "If your skin is dry or sensitive, choose skin care products labeled fragrance-free. Fragrance is a common cause of skin irritation and allergic reactions. "
     "Note that 'unscented' is not always the same as fragrance-free: unscented products can contain masking fragrances."),
    ("gentle_exfoliate", "Exfoliating can remove dead skin cells, but more is not better. Exfoliate gently and not too often; how often depends on your skin type, and sensitive or dry skin needs it less often. "
     "Over-exfoliating can cause redness and irritation. Apply moisturizer after exfoliating, and skip it if you have a sunburn or open cuts."),
    ("shade_midday", "Seek shade when the sun's rays are strongest, usually between 10 a.m. and 2 p.m. "
     "A simple check: if your shadow is shorter than you are, the sun's rays are strong. Shade, a wide-brimmed hat and sunglasses add protection on top of sunscreen."),
    ("hand_cream", "Apply hand cream or ointment after each time you wash your hands. Frequent hand washing removes natural oils and can leave hands dry and cracked, especially in winter. "
     "Wearing gloves outdoors in cold weather and when using household cleaners helps protect hands."),
    ("cleanse_twice", "Wash your face twice a day, in the morning and at night, and after sweating. Washing more often than that, or scrubbing hard, can irritate skin. "
     "Use a gentle, non-abrasive cleanser and your fingertips rather than a rough cloth."),
]

RULES = {
    True: ("이 시리즈는 '피부 좋아지는 상식'이에요. 무엇 칸 = 오늘 해 볼 팁 하나, 왜 그럴까 칸 = 그 팁이 왜 효과가 있는지 쉬운 비유로, 알아둘 점 칸 = 주의할 점이나 흔한 실수, "
           "그리고 피부가 계속 불편하면 피부과에 물어보라는 한 마디를 짧게. 질병 진단·치료·약·의학적 효과 장담 금지('낫는다', '치료' X). 제품·브랜드·성분 이름 금지. "
           "자료에 없는 숫자는 쓰지 마세요."),
    False: ("This series is 'Skin Smarts'. WHAT = one tip to try, KNOW = why it works with an easy analogy, NOTE = a common mistake or caution plus a short line to ask a dermatologist if skin trouble continues. "
            "No medical claims, no diagnosing or treating conditions, no 'cures'. No product, brand or ingredient names. No numbers that are not in the SOURCE."),
}


def pick(region, day, force_key=None):
    if force_key: return next(t for t in TIPS if t[0] == force_key)
    seen = [x.get("key") for x in explainer.used("skin", "kr") + explainer.used("skin", "us")]
    iso = day.isocalendar(); order = TIPS   # 목록 순서대로 (첫 주 = 세안 후 보습 타이밍)
    fresh = [t for t in order if t[0] not in seen[-(len(TIPS) - 1):]]   # 다 돌면 처음부터
    # 같은 주에는 한국·미국이 같은 팁 (먼저 만든 쪽 기록을 따라감)
    wk = f"{iso[0]}-W{iso[1]:02d}"
    for x in reversed(explainer.used("skin", "kr") + explainer.used("skin", "us")):
        if x.get("week") == wk: return next((t for t in TIPS if t[0] == x.get("key")), (fresh or order)[0])
    return (fresh or order)[0]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"])
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true"); ap.add_argument("--tip")
    a = ap.parse_args(); region = a.region; ko = region == "kr"
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date(); ds = day.isoformat()
    if not a.force and day.weekday() != 2: print("수요일이 아님 → 건너뜀"); return
    if not a.force and explainer.done_before("skin", region, ds): print("오늘 이미 만들었음. 건너뜀"); return
    key, fact = pick(region, day, a.tip)
    print("오늘의 팁:", key)
    c = None
    for attempt in range(3):
        try:
            c = explainer.write("skin", ko, RULES[ko], SRC[region], fact)
            if explainer.complete(c): break
            print("  내용 부족 → 다시"); c = None
        except Exception as e: print("  정리 실패:", str(e)[:100])
    if not c: raise SystemExit("피부 상식 카드를 못 만듦 → 이번 주는 올리지 않음")
    c = explainer.verify(c, ko, RULES[ko], SRC[region], fact)
    c.update(src=SRC[region], key=key, q=explainer.clean_q("skin", c.get("q")))
    print(json.dumps(c, ensure_ascii=False, indent=1))
    cards = explainer.render("skin", region, c, day)
    explainer.save_reel("skin", region, c, cards, day)
    print("캡션:\n" + explainer.caption("skin", c, ko))
    if a.dry_run: print("(시안) 게시 안 함:", cards); return
    iso = day.isocalendar()
    explainer.publish("skin", region, c, cards, day, {"key": key, "week": f"{iso[0]}-W{iso[1]:02d}", "title": c["hook"]})


if __name__ == "__main__":
    main()
