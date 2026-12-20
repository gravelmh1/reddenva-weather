"""화요일 시리즈 "바뀌는 법과 세금" / "NEW RULES" (형 12/20: 좋은 뉴스 대신. 한 주에 하나를 자세히, 재밌고 쉽게).

- 한국판 = 한국에서 바뀌는 법과 세금·제도 하나, 미국판 = 미국 연방(또는 LA가 있는 캘리포니아) 규칙 하나.
- 정부 발표·통과·시행이 확정된 것만 (발의·검토·논쟁 중인 안 X). 정치 공방·의견·정당 X, 중립적으로 '무엇이 언제 누구에게 바뀌나'만.
- 무료 RSS(정책브리핑·구글 뉴스)에서 지난 2주 기사를 모아 Gemini가 '보통 사람에게 쓸모 있는' 하나를 고르고,
  원문 본문에 있는 사실만으로 정리 → 사실 검사(explainer.verify) 한 번 더. 날짜는 '시행일'처럼 규칙 자체의 날짜만 (오늘 날짜·요일 X).

  python law.py --region kr [--dry-run] [--force]
"""
import argparse, datetime as dt, json, os, re, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import explainer, news

g = lambda q, ko: news.gnews(q, ko).replace("when%3A7d", "when%3A14d")
FEEDS = {
    "kr": [g("site:korea.kr 달라지는 OR 시행 OR 개정 OR 세제", True),   # 정책브리핑 RSS 주소는 404 (12/20) → 구글 뉴스로 정책브리핑 글
           g("달라지는 세법 OR 세금 바뀐다 OR 공제 확대 OR 비과세", True),
           g("1월부터 달라지는 OR 내년부터 달라지는 OR 이렇게 달라집니다 OR 새해 달라지는", True),
           g("시행령 개정 시행 OR 법 개정안 시행 OR 개정법 시행", True)],
    "us": [g("site:irs.gov", False), g("site:ca.gov new law OR takes effect OR minimum wage", False),   # IRS RSS 주소 404 (12/20)
           g("IRS announces 2027 OR \"tax year 2027\" OR \"for 2027\" IRS", False),
           g("\"new law\" \"takes effect\" OR \"new laws\" January 1 2027", False),
           g("California new laws 2027 OR \"California law\" takes effect", False)],
}
WORD = {"kr": r"달라|바뀌|바꾼|개정|시행|세법|세금|과세|비과세|공제|감면|환급|인상|인하|확대|신설|폐지|의무|과태료|지원금|수당|요금",
        "us": r"\blaw\b|\blaws\b|takes effect|effective|IRS|tax|deduction|credit|refund|rule|minimum wage|benefit|fee|limit|threshold|bracket"}
BAD = {"kr": r"탄핵|여야|공방|논란|의혹|수사|검찰|재판|구속|선거|후보|대선|총선|지방선거|정쟁|반발|규탄|시위|파업|사망|사고|화재|살인|전쟁|북한|트럼프|윤석열|이재명|국민의힘|민주당|추진 중|검토|발의|추진한다|할 방침|예정이다",
       "us": r"\bTrump\b|\bBiden\b|\bHarris\b|\bVance\b|Republican|Democrat|\bGOP\b|election|campaign|lawsuit|sues|sued|court|judge|indict|scandal|protest|strike|shooting|war\b|immigration|deport|\bICE\b|proposed|proposal|would\b|could\b|considering|bill would"}
POL = {"kr": r"트럼프|윤석열|이재명|국민의힘|민주당|탄핵|대선|총선",   # 완성된 카드에 남으면 안 되는 말 (정치)
       "us": r"\bTrump\b|\bBiden\b|\bHarris\b|\bVance\b|Republican|Democrat|\bGOP\b"}
SRC = {"korea": "대한민국 정책브리핑", "irs": "IRS", "yna": "연합뉴스"}


def gather(region, since):
    seen = {re.sub(r"\W+", "", (x.get("title") or "").lower())[:40] for x in explainer.used("law", region)}
    items = []
    for u in FEEDS[region]:
        for it in news.fetch_feed(u, since):
            k = re.sub(r"\W+", "", it["title"].lower())[:40]
            if not k or k in seen: continue
            txt = it["title"] + " " + it["text"][:400]
            if not re.search(WORD[region], txt, re.I): continue
            if re.search(BAD[region], it["title"], re.I): continue
            if re.search(r"site%3A(korea\.kr|irs\.gov|ca\.gov)", u) or re.search(r"정책브리핑|국세청|기획재정부|\bIRS\b|Internal Revenue|\.gov\b", it["src"]): it["official"] = True
            seen.add(k); items.append(it)
    print(f"후보 {len(items)}건 (정부 발표 {sum(1 for i in items if i.get('official'))}건)"); return items


def shortlist(items, ko):
    lst = "\n".join(f"[{i}] ({'OFFICIAL ' if it.get('official') else ''}{it['src']}) {it['title']}" + (f" — {it['text'][:200]}" if it["text"] else "") for i, it in enumerate(items))
    where = "South Korea (national rules)" if ko else "the United States (federal rules, or California rules since the account is LA-based)"
    p = f"""You pick ONE law, tax or official rule change for a weekly explainer for ordinary people in {where}.
Rank the 6 best candidates. BEST = an OFFICIALLY decided change (passed, announced by the government/agency, or already published with an effective date) that many ordinary people,
families, workers, renters, drivers or small shop owners will actually feel (tax brackets, deductions, refunds, credits, minimum wage, benefits, fees, fines, consumer rules), with concrete details (who, how much, from when).
Prefer official government sources (marked OFFICIAL), then major news outlets; avoid blogs, finance-app or shopping content, and promotional pages.
REJECT: proposals, bills not yet passed, plans 'under review', political fights or opinions, anything about a politician or party, court cases, crime, corporate-only or industry-only rules,
investment/stock tips, vague trend pieces, listicles of many changes without details, anything sad or scary.
Return ONLY JSON: {{"ids":[up to 6 numbers, best first]}}

{lst[:24000]}"""
    try: ids = news.gem(p, 0.2)["ids"]
    except Exception as e: print("1차 선별 실패:", str(e)[:80]); ids = list(range(min(6, len(items))))
    return [i for i in dict.fromkeys(int(x) for x in ids) if 0 <= i < len(items)][:6]


RULES = {
    True: ("이 시리즈는 '바뀌는 법과 세금'이에요. 딱 하나의 바뀌는 규칙만 자세히. 무엇이 바뀌나요 칸 = 무엇이 언제부터 어떻게 바뀌는지(시행일은 규칙의 날짜라 써도 돼요), "
           "핵심 3가지 = 누가·얼마나·언제 같은 구체적인 사실, 쉽게 말하면 칸 = 법률 용어 없이 생활 비유로, 나한테 해당될까 칸 = 누가 해당되는지 + '일반 정보라 내 상황은 공식 안내나 전문가에게 확인' 한 마디 (세금이면 세무사, 다른 분야면 그 분야 기관). "
           "정부가 확정·발표했거나 시행이 정해진 내용만. 발의·검토 중이면 ok=false. 좋다/나쁘다 평가·정치 의견·정당·정치인 이름 금지. 법 조항 번호·어려운 법률 용어 금지(꼭 필요하면 쉬운 말로 풀어서). "
           "자료에 없는 금액·조건·날짜는 절대 쓰지 마세요."),
    False: ("This series is 'New Rules': exactly ONE changing law or tax rule, explained in detail. WHAT = what changes, how, and from when (the rule's own effective date is fine), "
            "KEY POINTS = concrete facts like who, how much, when, IN PLAIN WORDS = no legal jargon, an everyday analogy, DOES IT APPLY TO ME = who it applies to plus a short 'general info, check the official site or a pro' line (a tax pro only if it is about taxes). "
            "Only officially decided or announced changes with an effective date; if it is a proposal or under review, set ok=false. Say whether it is federal or California. "
            "No judgment of good/bad, no political opinions, no politician or party names, no section numbers or legal jargon. Never write amounts, conditions or dates not in the SOURCE."),
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"])
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(); region = a.region; ko = region == "kr"
    import ai_news
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date(); ds = day.isoformat()
    if not a.force and day.weekday() != 1: print("화요일이 아님 → 건너뜀"); return
    if not a.force and explainer.done_before("law", region, ds): print("오늘 이미 만들었음. 건너뜀"); return
    items = gather(region, dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=15))
    if not items: raise SystemExit("바뀌는 법 후보 없음 → 이번 주는 올리지 않음")
    c = it = None
    for i in shortlist(items, ko):
        it = items[i]; print("후보:", it["src"], it["title"][:80]); ai_news.enrich_long(it)
        if len(it["text"]) < 400: print("  본문이 짧아 건너뜀"); continue
        try: c = explainer.write("law", ko, RULES[ko], it["src"], it["title"] + "\n" + it["text"])
        except Exception as e: print("  정리 실패:", str(e)[:100]); c = None; continue
        if not explainer.complete(c): print("  ok=false 또는 내용 부족"); c = None; continue
        c = explainer.verify(c, ko, RULES[ko], it["src"], it["title"] + "\n" + it["text"])
        if re.search(POL[region], json.dumps({k: v for k, v in c.items() if k != "q"}, ensure_ascii=False), re.I): print("  정치 단어 → 건너뜀"); c = None; continue
        break
    if not c: raise SystemExit("쓸 만한 바뀌는 법 소식 없음 → 이번 주는 올리지 않음")
    src = it["src"]; src = SRC.get(src.lower(), src)
    c.update(src=src, link=it["link"], title_src=it["title"], q=explainer.clean_q("law", c.get("q")))
    print(json.dumps(c, ensure_ascii=False, indent=1)); print("  원문:", it["link"])
    cards = explainer.render("law", region, c, day)
    explainer.save_reel("law", region, c, cards, day)
    print("캡션:\n" + explainer.caption("law", c, ko))
    if a.dry_run: print("(시안) 게시 안 함:", cards); return
    explainer.publish("law", region, c, cards, day, {"title": it["title"], "link": it["link"]})


if __name__ == "__main__":
    main()
