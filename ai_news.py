"""매일 "오늘의 AI 지식"(한국) / "TODAY IN AI"(미국) — 형 12/17 아이디어: 매일 AI 소식 하나로 바이럴·저장.
개념 설명이 아니라 '오늘 나온 실제 AI 소식 하나 + 그래서 내 생활에 뭐가 바뀌는지 + 오늘 써먹기'.
무료 RSS(구글 뉴스·IT 매체)에서 지난 36시간 기사를 모아 Gemini가 '보통 사람에게 쓸모 있는' 소식 하나를 고르고,
원문 본문에 있는 사실만으로 정리한다. 정치·주가·투자·소송·해고·공포 기사는 뺀다 (형 원칙: 정치 X, 리딩질 X, 긍정 톤).

결과: 캐러셀 4장(ai_card.py) + 레드덴바 진행 릴스(shorts_cute, kind "ai"). 지금은 시안(--dry-run)만 — 자동 게시는 형 OK 후 연결.
  python ai_news.py --region kr --dry-run
"""
import argparse, datetime as dt, json, os, re, sys, time
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import news  # gnews·fetch_feed·enrich·gem 재사용


FEEDS = {
    "kr": [news.gnews("AI 출시 OR AI 기능 OR AI 서비스 OR 인공지능 공개", True).replace("when%3A7d", "when%3A1d"),
           news.gnews("챗GPT OR 제미나이 OR 클로드 OR 갤럭시 AI OR 애플 인텔리전스 OR 네이버 AI OR 카카오 AI", True).replace("when%3A7d", "when%3A1d"),
           "https://zdnet.co.kr/rss/newsall.xml", "https://rss.etnews.com/Section901.xml"],
    "us": ["https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "https://techcrunch.com/category/artificial-intelligence/feed/",
           news.gnews("AI new feature OR launches AI OR AI app OR AI update", False).replace("when%3A7d", "when%3A1d")],
}
AI_WORD = {"kr": r"AI|인공지능|챗GPT|챗봇|제미나이|클로드|코파일럿|LLM|생성형|에이전트|오픈AI",
           "us": r"\bAI\b|artificial intelligence|ChatGPT|chatbot|Gemini|Claude|Copilot|LLM|OpenAI|Anthropic|agent"}
BAD = {"kr": r"주가|주식|증시|코스피|코스닥|투자|상장|시총|실적|매출|영업이익|펀드|코인|비트코인|밸류|투자유치|인수|M&A|소송|고소|판결|재판|해고|감원|구조조정|대통령|국회|정당|선거|장관|정부|규제|법안|트럼프|이재명|전쟁|군사|사망|자살|범죄|해킹|딥페이크|성착취|음란|도박|채용 공고|세미나|컨퍼런스 개최|MOU|협약|수상",
       "us": r"stock|shares|investor|invest|funding|raises|valuation|IPO|earnings|revenue|acquire|acquisition|lawsuit|sues|sued|court|judge|layoff|lays off|fired|Trump|Biden|Congress|Senate|election|government|regulation|bill\b|policy|war\b|military|Pentagon|dies|death|suicide|crime|hack|deepfake|porn|gambling|crypto|bitcoin|podcast|newsletter|deal\b|deals\b|sale\b|discount|Black Friday"}


def gather(region, since):
    seen, items = set(), []
    for u in FEEDS[region]:
        for it in news.fetch_feed(u, since):
            k = re.sub(r"\W+", "", it["title"].lower())[:40]
            if not k or k in seen: continue
            txt = it["title"] + " " + it["text"][:300]
            if not re.search(AI_WORD[region], txt, re.I if region == "us" else 0): continue
            if re.search(BAD[region], txt, re.I): continue
            seen.add(k); items.append(it)
    print(f"후보 {len(items)}건"); return items


def shortlist(items, ko):
    lst = "\n".join(f"[{i}] ({it['src']}) {it['title']}" + (f" — {it['text'][:200]}" if it["text"] else "") for i, it in enumerate(items))
    p = f"""You pick the AI news story of the day for a {'Korean' if ko else 'US'} Instagram channel for ORDINARY people (not engineers, not investors).
Rank the 6 best candidates. BEST = a concrete, new AI product/feature/tool or a real use of AI that changes something in everyday life
(phone, search, shopping, translation, health, school, work apps, cars, home), something a normal person can try or will notice soon, and that makes people say "oh, useful!" or "wow".
REJECT: stock/investment/funding/earnings/valuation, politics/government/regulation, lawsuits, layoffs, scary or negative AI stories, research papers without a product,
enterprise-only B2B deals, events/conferences/MOUs, opinion columns, rumors, vague trend pieces, listicles, ads.
Return ONLY JSON: {{"ids":[6 numbers, best first]}}

{lst[:24000]}"""
    try: ids = news.gem(p, 0.2)["ids"]
    except Exception as e: print("1차 선별 실패:", str(e)[:80]); ids = list(range(min(6, len(items))))
    return [i for i in dict.fromkeys(int(x) for x in ids) if 0 <= i < len(items)][:6]


SPEC_KO = """{
 "ok": 원문에 이 소식이 분명히 있으면 true, 아니면 false,
 "brand": "회사·서비스 이름 10자 이내 (예: 구글 제미나이)",
 "hook": "표지 큰 제목 14자 이내. 궁금하게, 하지만 사실만 (예: 구글 번역이 통역사로)",
 "hook2": "표지 작은 줄 20자 이내 (무엇이 새로 됐는지)",
 "what": "무슨 일? 2문장 65자 이내, ~어요 체. 누가·무엇을·언제부터를 원문 사실로",
 "points": ["핵심 사실 3개, 각 16자 이내, 보통 사람이 궁금한 것(언제부터·어디서·얼마·누가 쓸 수 있나·무엇이 되나) 우선, 짧은 명사형. 모델 번호·벤치마크·순위 지수 같은 전문 용어 금지, hook·what을 반복하지 말 것"],
 "life": "그래서 내 생활은? 1~2문장 55자 이내, ~어요 체. 보통 사람에게 무엇이 편해지는지 구체적으로 (과장 X)",
 "try": "오늘 써먹기: 지금 바로 해볼 수 있는 것 한 가지 또는 언제·어디서 쓸 수 있는지, 1문장 45자 이내, ~어요 체. 원문에 없는 기능·날짜는 쓰지 말 것",
 "end": "레드덴바 한마디 20자 이내, 이 소식과 직접 관련된 긍정적이고 귀여운 말장난 (부정·비꼼 금지)",
 "say_hook": "첫 장면에서 말할 1문장 40자 이내 (예: 오늘의 AI 소식! 구글 번역이 실시간 통역사가 됐어요!)",
 "say_what": "무슨 일 장면에서 말할 1~2문장 60자 이내",
 "say_points": "핵심 장면에서 말할 1문장 40자 이내, 핵심 중 가장 흥미로운 사실 하나를 말하기 ('핵심 세 가지예요' 같은 빈말 금지)",
 "say_life": "내 생활 장면에서 말할 1~2문장 55자 이내",
 "say_try": "써먹기 장면에서 말할 1문장 45자 이내",
 "q": [["장면 4개(소식·무슨 일·내 생활·써먹기)마다 어울리는 실제 스톡 영상 영어 검색어 2~3개, 각 1~2단어, 사람·물건·장소 위주 (예: smartphone, typing laptop, translator travel). 로봇·홀로그램·추상 그래픽 금지"]]
}
말하는 문장(say_*)은 영어 이름을 한글 발음으로 쓰세요 (예: 챗지피티, 제미나이, 오픈에이아이). 화면 글(hook·what 등)은 원래 표기 그대로."""
SPEC_EN = """{
 "ok": true if the article clearly supports this story, else false,
 "brand": "company/product name, max 18 chars",
 "hook": "cover headline max 26 chars, curiosity but strictly factual (e.g. Google Translate Talks Back)",
 "hook2": "cover small line max 36 chars: what is new",
 "what": "What happened? 2 sentences max 110 chars: who, what, from when — only facts in the article",
 "points": ["3 key facts, each max 28 chars, what an ordinary person wants to know (when, where, how much, who can use it, what it does). No model numbers, benchmarks or jargon; do not repeat hook/what"],
 "life": "What changes for you? 1-2 sentences max 95 chars, concrete everyday benefit, no hype",
 "try": "Try it today: one thing you can do now, or when/where it is available, max 80 chars. Nothing that is not in the article",
 "end": "Red Denva's sign-off, max 36 chars, a positive cute pun about THIS story (never negative or sarcastic, no name signature)",
 "say_hook": "line spoken on the first scene, max 70 chars (e.g. Today in AI: Google Translate just became your interpreter!)",
 "say_what": "spoken line for 'what happened', max 110 chars",
 "say_points": "spoken line for the key facts scene, max 70 chars, says the most interesting fact (no filler like 'here are three facts')",
 "say_life": "spoken line for 'what changes for you', max 100 chars",
 "say_try": "spoken line for 'try it today', max 80 chars",
 "q": [["for each of the 4 scenes (story, what, your life, try it) 2-3 real stock-footage search terms, 1-2 words each, people/objects/places (e.g. smartphone, typing laptop, travel translator). No robots, holograms or abstract graphics"]]
}"""


def write(it, ko):
    p = f"""{'한국어로 쓰세요. ' if ko else ''}You write today's AI news card for {'a Korean' if ko else 'a US'} channel run by Red Denva, a cute, sleepy, optimistic red panda.
Tone: professional and accurate, but light and friendly. Write so that a 60-year-old who never used AI understands every word: plain everyday words, no jargon (no model version numbers except the product name, no benchmarks, no terms like multimodal/duplex/LLM/agentic). ONLY facts stated in the ARTICLE below; never invent features, dates, prices or availability.
No investment talk, no stock names as advice, no politics, no hype words like 'revolution', no fear. If the article does not clearly describe a concrete new AI thing, set ok=false.
Return ONLY JSON exactly in this shape:
{SPEC_KO if ko else SPEC_EN}

ARTICLE ({it['src']}): {it['title']}
{it['text'][:5000]}"""
    return news.gem(p, 0.3)


def verify(c, it, ko):
    """2차 검사 (12/17 시안에서 'beta'를 'Available now'로, 다른 모델의 앱 적용을 섞어 씀) — 글자 하나하나 원문과 대조해 고친다."""
    p = f"""You are a strict fact-checker{' and Korean copy editor' if ko else ''}. Below is a JSON card and the ARTICLE it must be based on.
Check EVERY field against the ARTICLE. Fix anything not exactly supported: availability (beta, preview, waitlist, gradual rollout, which country, which app, which plan),
which product/model a claim belongs to (do not mix two products), dates, numbers, and anything the article does not say. Keep the same length limits and the same plain friendly style.
If the article says beta/preview/gradual rollout, the card must say so. 'try' must only suggest something the article says is available to people now; otherwise say when/where it is coming.
{'Also fix any Korean typo or awkward grammar (e.g. 됐대다 → 됐대요), keep ~어요 체.' if ko else ''}
Return ONLY the corrected JSON with exactly the same keys, plus "fixes": [short list of what you changed].

CARD: {json.dumps({k: v for k, v in c.items() if k != 'q'}, ensure_ascii=False)}

ARTICLE ({it['src']}): {it['title']}
{it['text'][:5000]}"""
    try:
        v = news.gem(p, 0.1); print("  사실 검사 고침:", v.pop("fixes", []))
        for k in c:
            if k in v and k != "q" and type(v[k]) == type(c[k]): c[k] = v[k]
    except Exception as e: print("  사실 검사 실패(그대로):", str(e)[:80])
    return c


def enrich_long(it):
    """news.enrich는 본문 1,200자까지만 → AI 소식은 사실 확인용으로 더 길게 (본문 3,500자)."""
    news.enrich(it)
    try:
        import requests
        from bs4 import BeautifulSoup
        r = requests.get(it["link"], headers=news.UA, timeout=12); r.raise_for_status()
        r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding
        s = BeautifulSoup(r.text, "html.parser")
        for t in s(["script", "style", "nav", "header", "footer", "aside", "form"]): t.decompose()
        body = " ".join(x.get_text(" ", strip=True) for x in s.find_all("p") if len(x.get_text(strip=True)) > 30)
        if len(body) > len(it["text"]): it["text"] = body[:5000]
    except Exception as e: print("  긴 본문 실패:", str(e)[:60])


def choose(region, day):
    ko = region == "kr"; since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=36)
    items = gather(region, since)
    if not items: raise SystemExit("AI 소식 후보 없음")
    for i in shortlist(items, ko):
        it = items[i]; print("후보:", it["src"], it["title"][:70]); enrich_long(it)
        if len(it["text"]) < 500: print("  본문이 짧아 건너뜀"); continue
        try: c = write(it, ko)
        except Exception as e: print("  정리 실패:", str(e)[:80]); continue
        if not c.get("ok") or not c.get("hook") or len(c.get("points") or []) < 3: print("  ok=false"); continue
        c = verify(c, it, ko)
        if re.search(BAD[region], json.dumps(c, ensure_ascii=False), re.I if not ko else 0): print("  금지어 → 건너뜀"); continue
        c.update(src=SRC.get(it["src"].lower(), it["src"]), link=it["link"], title=it["title"], day=day.isoformat())
        return c
    raise SystemExit("쓸 만한 AI 소식 없음")


SRC = {"techcrunch": "TechCrunch", "theverge": "The Verge", "the verge": "The Verge", "zdnet": "ZDNet", "etnews": "전자신문"}


def caption(c, ko):
    if ko: return f"오늘의 AI 지식: {c['hook']} 🤖\n{c['life']}\n\n#오늘의AI #AI뉴스 #인공지능 #AI활용 #레드덴바"
    return f"Today in AI: {c['hook']} 🤖\n{c['life']}\n\n#AInews #artificialintelligence #AItools #techtips #reddenva"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", help="이미 만든 내용(JSON)으로 렌더만")
    a = ap.parse_args(); ko = a.region == "kr"
    import ai_card, reel, reel_data
    day = dt.datetime.now(ZoneInfo("Asia/Seoul" if ko else "America/Los_Angeles")).date()
    c = json.load(open(a.json, encoding="utf-8")) if a.json else choose(a.region, day)
    print(json.dumps(c, ensure_ascii=False, indent=1))
    os.makedirs("out", exist_ok=True); os.makedirs("reel_out", exist_ok=True)
    json.dump(c, open(f"out/ai-{a.region}-{day}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cards = ai_card.render_all(c, a.region, f"out/ai-{a.region}-{day}", day)
    d = dict(c, day=day.isoformat(), cards=[os.path.abspath(cards[-1])], slides=[os.path.abspath(x) for x in cards])
    reel_data.save("ai", a.region, d)
    stem = f"reel_out/ai-{a.region}-{day}"
    if not reel.cute("ai", a.region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("AI 소식 영상을 못 만듦")
    print("캡션:\n" + caption(c, ko))
    if a.dry_run: print("(시안) 게시 안 함:", stem + ".mp4"); return
    sys.exit("자동 게시는 형 확인 후 연결")


if __name__ == "__main__":
    main()
