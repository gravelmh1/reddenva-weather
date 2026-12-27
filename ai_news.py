"""매일 "오늘의 AI 지식"(한국) / "TODAY IN AI"(미국) — 형 12/17 아이디어: 매일 AI 소식 하나로 바이럴·저장.
개념 설명이 아니라 '오늘 나온 실제 AI 소식 하나 + 그래서 내 생활에 뭐가 바뀌는지 + 오늘 써먹기'.
무료 RSS(구글 뉴스·IT 매체)에서 지난 36시간 기사를 모아 Gemini가 '보통 사람에게 쓸모 있는' 소식 하나를 고르고,
원문 본문에 있는 사실만으로 정리한다. 정치·주가·투자·소송·해고·공포 기사는 뺀다 (형 원칙: 정치 X, 리딩질 X, 긍정 톤).

결과: 캐러셀 4장(ai_card.py) + 레드덴바 진행 릴스(shorts_cute, kind "ai"). 매일 21시(현지) ai-daily.yml이 게시 (형 12/17 OK).
  python ai_news.py --region kr [--dry-run] [--json 내용.json]
"""
import argparse, datetime as dt, json, os, re, sys, time
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import news  # gnews·fetch_feed·enrich·gem 재사용


FEEDS = {
    # 12/20 형: "삼성전자 옷(세탁기) 같은 제품 소개 말고 AI 소식" → 'AI 붙은 가전·기기' 대신 AI 모델·서비스·연구 소식을 찾는 검색어
    "kr": [news.gnews("생성형 AI OR AI 모델 OR AI 에이전트 OR 인공지능 연구 OR 오픈AI OR 딥마인드", True).replace("when%3A7d", "when%3A1d"),
           news.gnews("챗GPT OR 제미나이 OR 클로드 OR 갤럭시 AI OR 애플 인텔리전스 OR 네이버 AI OR 카카오 AI", True).replace("when%3A7d", "when%3A1d"),
           "https://rss.etnews.com/Section901.xml"],  # zdnet RSS 주소 404 (12/17) → 뺌
    "us": ["https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "https://techcrunch.com/category/artificial-intelligence/feed/",
           news.gnews("OpenAI OR Google DeepMind OR AI model OR AI chatbot OR AI research OR AI agent", False).replace("when%3A7d", "when%3A1d")],
}
AI_WORD = {"kr": r"AI|인공지능|챗GPT|챗봇|제미나이|클로드|코파일럿|LLM|생성형|에이전트|오픈AI",
           "us": r"\bAI\b|artificial intelligence|ChatGPT|chatbot|Gemini|Claude|Copilot|LLM|OpenAI|Anthropic|agent"}
BAD = {"kr": r"주가|주식|증시|코스피|코스닥|투자|상장|시총|실적|매출|영업이익|펀드|코인|비트코인|밸류|투자유치|인수|M&A|소송|고소|판결|재판|해고|감원|구조조정|대통령|국회|정당|선거|장관|정부|규제|법안|트럼프|이재명|전쟁|군사|사망|자살|범죄|해킹|딥페이크|성착취|음란|도박|채용 공고|세미나|컨퍼런스 개최|MOU|협약|수상",
       "us": r"stock|shares|investor|invest|funding|raises|valuation|IPO|earnings|revenue|acquire|acquisition|lawsuit|sues|sued|court|judge|layoff|lays off|fired|Trump|Biden|Congress|Senate|election|government|regulation|bill\b|policy|war\b|military|Pentagon|dies|death|suicide|crime|hack|deepfake|porn|gambling|crypto|bitcoin|podcast|newsletter|deal\b|deals\b|sale\b|discount|Black Friday"}
# 12/20 형: "AI" 붙은 가전·기기·자동차 제품 소개는 빼기 — 후보 기사(제목·요약)에만 적용 (완성 카드에 'TV' 같은 말이 나와도 버리지 않게)
PRODUCT = {"kr": r"세탁기|건조기|세탁건조기|냉장고|에어컨|청소기|공기청정기|식기세척기|오븐|가전|비스포크|오브제|TV|노트북|태블릿|이어폰|자동차|차량|전기차|신차|CES|IFA|전시회|신제품|사전 판매|예약 판매",
           "us": r"washer|dryer|laundry|fridge|refrigerator|vacuum|dishwasher|appliance|\bTV\b|television|laptop|earbuds|headphones|\bcar\b|cars\b|vehicle|\bEV\b|Cadillac|Tesla|CES\b|preorder|pre-order"}


def used(region):
    p = os.path.join(ROOT, "state", f"ai_{region}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def gather(region, since):
    seen, items = {re.sub(r"\W+", "", (x.get("title") or "").lower())[:40] for x in used(region)[-30:]}, []   # 지난 소식 다시 X
    for u in FEEDS[region]:
        for it in news.fetch_feed(u, since):
            k = re.sub(r"\W+", "", it["title"].lower())[:40]
            if not k or k in seen: continue
            txt = it["title"] + " " + it["text"][:300]
            if not re.search(AI_WORD[region], txt, re.I if region == "us" else 0): continue
            if re.search(BAD[region], txt, re.I) or re.search(PRODUCT[region], txt, re.I): continue
            seen.add(k); items.append(it)
    print(f"후보 {len(items)}건"); return items


def shortlist(items, ko):
    lst = "\n".join(f"[{i}] ({it['src']}) {it['title']}" + (f" — {it['text'][:200]}" if it["text"] else "") for i, it in enumerate(items))
    p = f"""You pick the AI news story of the day for a {'Korean' if ko else 'US'} Instagram channel for ORDINARY people (not engineers, not investors).
Rank the 6 best candidates. Never pick news about Anthropic or Claude (this channel's own tools; it would look like an ad). BEST = real AI NEWS: a new AI model, AI assistant/chatbot ability, AI service or app update from an AI maker, or an AI research/science breakthrough with a real use (medicine, weather, translation, learning),
that ordinary people can understand AND that comes with an interesting "how does that work?" idea worth learning (so the card can teach one piece of knowledge, neutrally).
REJECT (most important): product launches of physical goods that merely carry an "AI" label: home appliances (washer, dryer, fridge, vacuum, air conditioner), TVs, phones, laptops, earbuds, cars and car features, gadgets shown at trade shows (CES etc.). The channel owner said: no product introductions like a Samsung washing machine, only AI news.
Also REJECT: stock/investment/funding/earnings/valuation, politics/government/regulation, lawsuits, layoffs, scary or negative AI stories, research papers without a product,
enterprise-only B2B deals, events/conferences/MOUs, opinion columns, rumors, vague trend pieces, listicles, ads.
Return ONLY JSON: {{"ids":[6 numbers, best first]}}

{lst[:24000]}"""
    try: ids = news.gem(p, 0.2)["ids"]
    except Exception as e: print("1차 선별 실패:", str(e)[:80]); ids = list(range(min(6, len(items))))
    return [i for i in dict.fromkeys(int(x) for x in ids) if 0 <= i < len(items)][:6]


SPEC_KO = """{
 "ok": 원문에 이 소식이 분명히 있으면 true, 아니면 false,
 "topic": "주제 키워드 10자 이내, 회사·제품 이름 말고 기술·개념 (예: 실시간 통역 AI, 음성 대화 AI)",
 "hook": "표지 큰 질문 한 줄 18자 이내, 물음표로 끝냄. 스크롤하던 사람이 멈추게: 궁금증, 의외의 사실, 흔한 생각 뒤집기. 보는 사람 고민이나 흔한 생각을 건드리는 질문, 회사·제품 이름 넣지 말 것 (예: AI한테 비밀 말해도 될까요?, AI는 왜 말을 지어낼까요?)",
 "hook2": "표지 작은 줄 20자 이내, 오늘 소식을 중립적으로 한 줄",
 "what": "오늘의 소식: 2문장 65자 이내, ~어요 체, 기자처럼 중립적으로 사실만. '공개했어요' 정도는 OK, 감탄·홍보 표현 금지",
 "points": ["알아두면 좋은 사실 3개, 각 16자 이내, 짧은 명사형. 원문 사실. 모델 번호·벤치마크·순위 금지, what 반복 금지"],
 "know": "어떻게 되는 걸까?: 이 기술이 작동하는 원리나 배경 지식을 중학생도 알게 일상 비유(예: 무전기 vs 전화)로 꼭 설명, 2문장 75자 이내, ~어요 체. 원문 설명이 바탕, 일반 상식 수준을 넘는 새 사실은 지어내지 말 것",
 "note": "알아둘 점: 생활에 주는 영향과 아직의 한계·조건(베타, 지역, 대상 등)을 균형 있게 1~2문장 60자 이내, ~어요 체. '써 보세요' 같은 권유 금지",
 "end": "레드덴바 한마디 20자 이내, 이 지식과 관련된 긍정적이고 귀여운 말장난 (제품 칭찬·광고 금지, 부정·비꼼 금지)",
 "cap_what": "릴스용 큰 글씨: WHAT 핵심 키워드 12자 이내, 문장 말고 짧은 말 (예: 세수 직후 1분)",
 "cap_know": "릴스용 큰 글씨: KNOW 핵심 12자 이내 (비유 한마디, 예: 젖은 스펀지처럼)",
 "cap_note": "릴스용 큰 글씨: NOTE 핵심 12자 이내",
 "say_hook": "첫 장면에서 말할 1문장 40자 이내 (예: 오늘의 AI 지식! AI는 어떻게 말을 끊지 않고 들을까요?)",
 "say_what": "소식 장면에서 말할 1~2문장 60자 이내, 중립적으로",
 "say_points": "알아두기 장면에서 말할 1문장 40자 이내, 가장 흥미로운 사실 하나",
 "say_know": "원리 장면에서 말할 1~2문장 60자 이내, 비유로 쉽게",
 "say_note": "알아둘 점 장면에서 말할 1문장 45자 이내",
 "q": [["장면 4개(주제·소식·원리·알아둘 점)마다 어울리는 실제 스톡 영상 영어 검색어 2~3개, 각 1~2단어, 사람·물건·장소 위주 (예: smartphone, typing laptop, conversation). 로봇·홀로그램·추상 그래픽 금지"]]
}
말하는 문장(say_*)은 영어 이름을 한글 발음으로 쓰세요 (예: 챗지피티, 제미나이, 오픈에이아이). 화면 글은 원래 표기 그대로."""
SPEC_EN = """{
 "ok": true if the article clearly supports this story, else false,
 "topic": "topic keyword max 20 chars: the technology or idea, NOT a company/product name (e.g. Live translation AI)",
 "hook": "cover question max 34 chars that makes a scroller stop (curiosity gap, surprising fact from the story, or a common belief turned around), ends with ?, pokes a worry or a common belief, no company or product name (e.g. Your AI chats aren't private?, Why does AI make things up?)",
 "hook2": "cover small line max 36 chars: today's news in neutral words",
 "what": "Today's news: 2 sentences max 110 chars, neutral like a reporter, facts only, no hype or praise",
 "points": ["3 good-to-know facts, each max 28 chars (hard limit), facts from the article, no model numbers/benchmarks, do not repeat what"],
 "know": "How does it work?: the idea or background behind this technology, explained with an easy everyday analogy a 13-year-old gets, 2 sentences max 125 chars. Based on the article; no new facts beyond common knowledge",
 "note": "Good to know: balanced effect on daily life plus the single most important limit/condition (beta, region, who gets it), max 100 chars (hard limit). No 'try it' calls to action",
 "end": "Red Denva's sign-off, max 36 chars, a positive cute pun about this idea (no product praise, never negative or sarcastic)",
 "cap_what": "big Reels caption for WHAT: key words max 22 chars, not a sentence (e.g. Moisturize within 1 min)",
 "cap_know": "big Reels caption for KNOW: max 22 chars, the analogy in a few words (e.g. Like a wet sponge)",
 "cap_note": "big Reels caption for NOTE: max 22 chars",
 "say_hook": "line spoken on the first scene, max 70 chars (e.g. Today in AI: how does AI listen while it talks?)",
 "say_what": "spoken line for today's news, max 110 chars, neutral",
 "say_points": "spoken line for the facts scene, max 70 chars, the most interesting fact",
 "say_know": "spoken line for 'how it works', max 110 chars, with the analogy",
 "say_note": "spoken line for 'good to know', max 80 chars",
 "q": [["for each of the 4 scenes (topic, news, how it works, good to know) 2-3 real stock-footage search terms, 1-2 words each, people/objects/places. No robots, holograms or abstract graphics"]]
}"""


def write(it, ko):
    p = f"""{'한국어로 쓰세요. ' if ko else ''}You write today's AI KNOWLEDGE card (neutral and educational, NOT an advertisement) for {'a Korean' if ko else 'a US'} channel run by Red Denva, a cute, sleepy, optimistic red panda.
Tone: professional and accurate, but light and friendly. Write so that a 60-year-old who never used AI understands every word: plain everyday words, no jargon (no model version numbers except the product name, no benchmarks, no terms like multimodal/duplex/LLM/agentic). ONLY facts stated in the ARTICLE below; never invent features, dates, prices or availability.
Do not promote or praise any company or product; mention names only as neutral facts in 'what'. No investment talk, no stock names as advice, no politics, no hype words like 'revolution', no fear. If the article does not clearly describe a concrete new AI thing, set ok=false. Also set ok=false if the story is mainly a product launch of a physical device that carries an AI label (home appliance, TV, phone, laptop, car, gadget): this channel wants AI news, not product introductions.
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
If the article says beta/preview/gradual rollout, the card must say so. 'note' must state real limits/conditions from the article. Remove any promotional, praising or 'try it' wording anywhere; keep the tone neutral and educational. 'know' must not add specific facts that are not in the article or common knowledge.
{'Also fix any Korean typo or awkward grammar (e.g. 됐대다 → 됐대요), keep ~어요 체.' if ko else ''}
Change ONLY what is factually wrong or a typo; leave everything else word for word. Keep every field within its original length (never longer).
Analogies in 'know' (e.g. 'like a walkie-talkie vs a phone call') are explanations, not facts: KEEP them. 'end' is a cute pun sign-off: keep it a pun, never replace it with a summary.
Return ONLY the corrected JSON with exactly the same keys, plus "fixes": [short list of what you changed].

CARD: {json.dumps({k: v for k, v in c.items() if k != 'q'}, ensure_ascii=False)}

ARTICLE ({it['src']}): {it['title']}
{it['text'][:5000]}"""
    try:
        v = news.gem(p, 0.1); print("  사실 검사 고침:", v.pop("fixes", []))
        for k in c:
            if k in v and k not in ("q", "end") and type(v[k]) == type(c[k]) and len(json.dumps(v[k], ensure_ascii=False)) <= len(json.dumps(c[k], ensure_ascii=False)) * 1.3 + 10:
                c[k] = v[k]  # 너무 길어진 고침은 버림 (12/17 시안: 검사가 글을 늘리고 비유를 지움)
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
        if not c.get("ok") or not c.get("hook") or len(c.get("points") or []) < 3 or not c.get("know"): print("  ok=false"); continue
        c = verify(c, it, ko)
        if re.search(BAD[region], json.dumps(c, ensure_ascii=False), re.I if not ko else 0): print("  금지어 → 건너뜀"); continue
        c.update(src=SRC.get(it["src"].lower(), it["src"]), link=it["link"], title=it["title"], day=day.isoformat())
        return c
    raise SystemExit("쓸 만한 AI 소식 없음")


SRC = {"techcrunch": "TechCrunch", "theverge": "The Verge", "the verge": "The Verge", "zdnet": "ZDNet", "etnews": "전자신문"}


def caption(c, ko):
    if ko: return f"오늘의 AI 지식: {c['hook']} 🤖\n{c['know']}\n\n#오늘의AI #AI뉴스 #인공지능 #AI활용 #레드덴바"
    return f"Today in AI: {c['hook']} 🤖\n{c['know']}\n\n#AInews #artificialintelligence #AItools #techtips #reddenva"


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
    # 형 12/17 "그래 진행해": 매일 21시(현지) 자동 게시. 인스타 = 릴스(실패 시 캐러셀), Threads = 캐러셀 3장, 쇼츠 = 같은 영상
    vu, cu, u1, u2, u3 = reel.upload([stem + ".mp4", stem + ".jpg"] + cards[:3])
    meta = {"date": day.isoformat(), "image_url": u1, "image_url2": u2, "image_url3": u3, "caption": caption(c, ko), "title": c["hook"], "link": c.get("link")}
    json.dump(meta, open(f"out/ai-{a.region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": meta["date"], "image_url": u1, "video_url": vu, "cover_url": cu}, open(f"reel_out/{a.region}-video.json", "w", encoding="utf-8"))
    st = [x for x in used(a.region) if x.get("date") != meta["date"]] + [{"date": meta["date"], "link": c.get("link"), "title": c.get("title")}]
    os.makedirs("state", exist_ok=True); json.dump(st[-60:], open(f"state/ai_{a.region}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("오늘의 AI 지식 준비 완료:", vu)


if __name__ == "__main__":
    main()
