"""'하나를 자세히' 설명하는 주간 시리즈 공통 부분 (형 12/20):
  화요일 = 바뀌는 법과 세금 하나 (law.py)   /   수요일 = 피부 좋아지는 상식 하나 (skin.py)

오늘의 AI 지식(ai_news.py)과 같은 틀: 표지 → 무엇 + 핵심 3 → 쉽게 말하면(비유) → 알아둘 점 → 한 장 정리,
레드덴바가 진행하는 릴스(cute_scenes.explainer). 카드 4장은 ai_card.py를 라벨만 바꿔 그대로 쓴다.

형 12/20: 화면·캡션에 날짜와 요일을 넣지 않는다 (릴스·쇼츠는 아무 때나 뜨니까. 요일은 우리 기록용).
13시 요일 시리즈 자리(post-kr/us.yml)에서 만들고, 게시는 다른 요일 시리즈처럼 post_slot → reel → ig/threads/yt.
"""
import json, os, subprocess, time
import requests

LABELS = {
    "law": {"ko": dict(series="바뀌는 법과 세금", title=("바뀌는", "법과 세금"), what="무엇이 바뀌나요?", points="핵심 3가지", know="쉽게 말하면",
                       know_short="쉽게 말하면", note="나한테 해당될까?", src="출처", save="저장해 두고 필요할 때 보기",
                       hello="안녕하세요, 레드덴바예요! 바뀌는 법, 쉽게 풀어 드릴게요!", bye="일반 정보예요. 내 상황은 전문가에게 꼭 물어봐요!"),
            "en": dict(series="NEW RULES", title=("NEW", "RULES"), what="WHAT'S CHANGING", points="KEY POINTS", know="IN PLAIN WORDS",
                       know_short="IN PLAIN WORDS", note="DOES IT APPLY TO ME?", src="Source", save="Save it for later",
                       hello="Hi, it's Red Denva! One new rule, explained simply!", bye="General info only. Ask a pro about your own situation!"),
            "sticker": ("a14", "a12", "a08", "a19", "a16"), "fallback_q": ["paperwork", "office desk", "calculator"]},
    "skin": {"ko": dict(series="피부 좋아지는 상식", title=("피부", "좋아지는 상식"), what="이렇게 해 보세요", points="포인트 3가지", know="왜 그럴까?",
                        know_short="왜 그럴까?", note="알아둘 점", src="참고", save="저장해 두고 오늘 밤 해 보기",
                        hello="안녕하세요, 레드덴바예요! 오늘은 피부 좋아지는 상식!", bye="오늘부터 하나만 해 봐요. 피부야 고마워!"),
             "en": dict(series="SKIN SMARTS", title=("SKIN", "SMARTS"), what="THE TIP", points="KEY POINTS", know="WHY IT WORKS",
                        know_short="WHY IT WORKS", note="GOOD TO KNOW", src="Based on", save="Save it for tonight",
                        hello="Hi, it's Red Denva! One easy skin tip, coming up!", bye="Try just one thing tonight. Your skin says thanks!"),
             "sticker": ("a11", "a12", "a19", "a08", "a16"), "fallback_q": ["water drops", "towel", "morning routine"]},
}


# 12/20 시안: 영상·표지 사진에 레드판다·불상·마사지·병원 장면이 걸림 → 검색어와 태그에서 뺌
BAN = {"panda", "pandas", "animal", "animals", "wildlife", "zoo", "bamboo", "raccoon", "statue", "buddha", "sculpture", "temple", "massage", "spa",
       "hospital", "doctor", "patient", "nurse", "surgery", "medical", "injection", "needle", "clinic", "pill", "pills", "medicine", "sick", "blood",
       "bikini", "swimsuit", "lingerie", "underwear", "shell", "logo"}
SAFE_Q = {"skin": [["washing face", "water splash"], ["bathroom sink", "face towel"], ["water drops", "water"], ["hand cream", "lotion"]],
          "law": [["paperwork", "documents"], ["calculator", "office desk"], ["family home", "coffee"], ["laptop", "notebook writing"]]}


def clean_q(kind, q):
    """Gemini 검색어에서 금지 단어 뺀 뒤, 시리즈 안전 검색어를 뒤에 붙임 (피부는 안전 검색어 먼저)."""
    out = []
    for i in range(4):
        g = [x for x in ((q or [])[i] if i < len(q or []) and isinstance((q or [])[i], list) else []) if isinstance(x, str) and not set(x.lower().split()) & BAN]
        s = SAFE_Q[kind][i]
        out.append(s + [x for x in g if x not in s] if kind == "skin" else g + [x for x in s if x not in g])
    return out


def labels(kind, ko):
    L = dict(LABELS[kind]["ko" if ko else "en"]); L["sticker"] = LABELS[kind]["sticker"]; L["fallback_q"] = LABELS[kind]["fallback_q"]; return L


def caption(kind, c, ko):
    """날짜·요일 없이 (형 12/20)."""
    L = labels(kind, ko)
    tags = {("law", True): "#바뀌는법 #세금상식 #생활정보 #알아두면좋은 #레드덴바",
            ("law", False): "#newlaw #taxtips #moneytips #goodtoknow #reddenva",
            ("skin", True): "#피부상식 #피부관리 #스킨케어팁 #뷰티상식 #레드덴바",
            ("skin", False): "#skincaretips #skincare #skintips #glowingskin #reddenva"}[(kind, ko)]
    emo = "📜" if kind == "law" else "🧴"
    return f"{L['series']}: {c['hook']} {emo}\n{c['know']}\n\n{c['note']}\n\n{tags}"


def render(kind, region, c, day):
    """카드 4장 → out/{kind}-{region}-{day}-N.jpg (경로 목록)."""
    import ai_card
    ko = region == "kr"; c = dict(c, _labels=labels(kind, ko))
    os.makedirs("out", exist_ok=True)
    return ai_card.render_all(c, region, f"out/{kind}-{region}-{day}", day)


def save_reel(kind, region, c, cards, day):
    import reel_data
    d = dict(c, _kind=kind, _labels=labels(kind, region == "kr"), day=day.isoformat(),
             cards=[os.path.abspath(cards[-1])], slides=[os.path.abspath(x) for x in cards])
    reel_data.save(kind, region, d)


def publish(kind, region, c, cards, day, used_rec):
    """카드를 저장소에 올리고 out/{kind}-{region}-latest.json 기록 (post_slot·Threads가 읽음). 인스타는 릴스(reel.py), 실패하면 캐러셀 3장."""
    from books import git_push
    ko = region == "kr"; ds = day.isoformat()
    sf = f"state/{kind}_{region}.json"
    st = json.load(open(sf, encoding="utf-8")) if os.path.exists(sf) else []
    st = [x for x in st if x.get("date") != ds] + [dict(used_rec, date=ds)]
    os.makedirs("state", exist_ok=True); json.dump(st[-80:], open(sf, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(c, open(f"out/{kind}-{region}-{ds}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    git_push(["out", "state"], f"{kind} {region} {ds} cards")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    base = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/"
    urls = [base + p for p in cards]
    for _ in range(12):
        if requests.head(urls[0], timeout=15).ok: break
        time.sleep(5)
    meta = {"date": ds, "image_url": urls[0], "image_url2": urls[1], "image_url3": urls[2], "caption": caption(kind, c, ko), "title": c["hook"]}
    json.dump(meta, open(f"out/{kind}-{region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    git_push(["out"], f"{kind} {region} {ds} latest.json"); print("저장 완료:", urls[0])


def done_before(kind, region, ds):
    p = f"out/{kind}-{region}-latest.json"
    return os.path.exists(p) and json.load(open(p, encoding="utf-8")).get("date") == ds


def used(kind, region):
    p = f"state/{kind}_{region}.json"
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


SPEC = {
    "ko": """{
 "ok": 자료에 이 내용이 분명히 있으면 true, 아니면 false,
 "topic": "주제 키워드 10자 이내",
 "hook": "표지 큰 질문 한 줄 18자 이내, 물음표로 끝냄. 스크롤하던 사람이 멈추게: 궁금증, 의외의 사실, 흔한 생각 뒤집기. 보는 사람 고민이나 흔한 생각을 건드리게, 날짜·요일 넣지 말 것 (예: 세안 후 바로 토너 바르죠?)",
 "hook2": "표지 작은 줄 20자 이내",
 "what": "WHAT 칸: 2문장 65자 이내, ~어요 체, 자료에 있는 사실만",
 "points": ["핵심 3개, 각 16자 이내 짧은 명사형, what 반복 금지"],
 "know": "KNOW 칸: 2문장 75자 이내, ~어요 체, 중학생도 아는 일상 비유로",
 "note": "NOTE 칸: 1~2문장 60자 이내, ~어요 체",
 "end": "레드덴바 한마디 20자 이내, 이 내용과 관련된 긍정적이고 귀여운 말장난 (광고·비꼼 금지)",
 "cap_what": "릴스용 큰 글씨: WHAT 핵심 키워드 12자 이내, 문장 말고 짧은 말 (예: 세수 직후 1분)",
 "cap_know": "릴스용 큰 글씨: KNOW 핵심 12자 이내 (비유 한마디, 예: 젖은 스펀지처럼)",
 "cap_note": "릴스용 큰 글씨: NOTE 핵심 12자 이내",
 "say_hook": "첫 장면 대사 1문장 40자 이내, 레드덴바 말투(살짝 졸린 듯 다정하게)",
 "say_what": "WHAT 장면 대사 1~2문장 60자 이내",
 "say_points": "핵심 장면 대사 1문장 40자 이내, 가장 흥미로운 것 하나",
 "say_know": "KNOW 장면 대사 1~2문장 60자 이내, 비유로 쉽게",
 "say_note": "NOTE 장면 대사 1문장 45자 이내",
 "q": [["장면 4개(주제·WHAT·KNOW·NOTE)마다 어울리는 실제 스톡 영상 영어 검색어 2~3개, 각 1~2단어, 사람·물건·장소 (예: water drops, towel, calculator). 동물(레드판다 포함)·조각상·병원·의사·마사지 금지"]]
}
말하는 문장(say_*)의 영어 단어·숫자는 한글 발음으로 쓰세요 (예: 에스피에프 30, 아이알에스). 화면 글은 원래 표기 그대로.""",
    "en": """{
 "ok": true if the SOURCE clearly supports this, else false,
 "topic": "topic keyword max 20 chars",
 "hook": "cover question max 24 chars that makes a scroller stop (curiosity gap, surprising fact from the story, or a common belief turned around), ends with ?, pokes a worry or a common belief, no dates or weekdays",
 "hook2": "cover small line max 36 chars",
 "what": "WHAT box: 2 sentences max 110 chars, only facts in the SOURCE",
 "points": ["3 key points, each max 28 chars (hard limit), do not repeat what"],
 "know": "KNOW box: 2 sentences max 125 chars, with an easy everyday analogy a 13-year-old gets",
 "note": "NOTE box: max 100 chars (hard limit)",
 "end": "Red Denva's sign-off, max 36 chars, a positive cute pun about this (no ads, never sarcastic)",
 "cap_what": "big Reels caption for WHAT: key words max 22 chars, not a sentence (e.g. Moisturize within 1 min)",
 "cap_know": "big Reels caption for KNOW: max 22 chars, the analogy in a few words (e.g. Like a wet sponge)",
 "cap_note": "big Reels caption for NOTE: max 22 chars",
 "say_hook": "spoken first line, max 70 chars, in Red Denva's voice (sleepy, warm, a little funny)",
 "say_what": "spoken line for WHAT, max 110 chars",
 "say_points": "spoken line for the key points, max 70 chars, the most interesting one",
 "say_know": "spoken line for KNOW, max 110 chars, with the analogy",
 "say_note": "spoken line for NOTE, max 80 chars",
 "q": [["for each of the 4 scenes (topic, WHAT, KNOW, NOTE) 2-3 real stock-footage search terms, 1-2 words each, people/objects/places (e.g. water drops, towel, calculator). Never animals (no red panda), statues, hospitals, doctors or massage"]]
}""",
}


def write(kind, ko, rules, source_name, source_text):
    """자료(source_text)에 있는 사실만으로 카드 내용. rules = 시리즈별 WHAT/KNOW/NOTE 뜻과 금지 사항."""
    import news
    L = labels(kind, ko)
    spec = SPEC["ko" if ko else "en"].replace("WHAT", L["what"]).replace("KNOW", L["know"]).replace("NOTE", L["note"])
    p = f"""{'한국어로 쓰세요. ' if ko else ''}You write one weekly explainer card for {'a Korean' if ko else 'a US'} Instagram/YouTube channel hosted by Red Denva, a cute, sleepy, optimistic red panda.
Make it fun and easy to watch: plain everyday words a 60-year-old and a teenager both understand, no jargon, short sentences, warm and a little playful.
Use ONLY facts stated in the SOURCE below; never invent numbers, dates, amounts, conditions or names. Never show today's date or weekday (an effective date that is part of the rule itself is fine).
No ads, no product or brand names, no praise of any company, no politics or opinions about politicians/parties, no fear-mongering.
The analogy must clearly explain THIS topic in everyday terms (e.g. a deduction is like a coupon that lowers the bill; moisturizer is like a lid that keeps water in). Never use red panda, bamboo or animal analogies.
{'외래어 대신 쉬운 우리말을 쓰세요 (예: 타올 → 수건, 스킨케어 → 피부 관리).' if ko else ''}
{rules}
If the SOURCE does not clearly support a useful card, set ok=false.
Return ONLY JSON exactly in this shape:
{spec}

SOURCE ({source_name}):
{source_text[:6000]}"""
    return news.gem(p, 0.4)


def verify(c, ko, rules, source_name, source_text):
    """2차 사실 검사 (ai_news.verify와 같은 방식): 자료와 글자 하나하나 대조해서 틀린 것만 고친다."""
    import news
    p = f"""You are a strict fact-checker{' and Korean copy editor' if ko else ''}. Below is a JSON card and the SOURCE it must be based on.
Check EVERY field against the SOURCE. Fix anything not exactly supported: numbers, amounts, dates, who it applies to, conditions, exceptions.
Rules for this series: {rules}
Remove any date or weekday that is not part of the rule itself. Remove any brand/product name or promotional wording. "Red Denva"/"레드덴바" is the channel host, not a brand: keep it.
{'Fix Korean typos or awkward grammar, keep ~어요 체.' if ko else ''}
Change ONLY what is wrong; leave everything else word for word. Keep every field within its original length (never longer).
Analogies in the explanation are explanations, not facts: KEEP them. 'end' is a cute pun sign-off: keep it a pun.
Return ONLY the corrected JSON with exactly the same keys, plus "fixes": [short list of what you changed].

CARD: {json.dumps({k: v for k, v in c.items() if k != 'q'}, ensure_ascii=False)}

SOURCE ({source_name}):
{source_text[:6000]}"""
    try:
        v = news.gem(p, 0.1); print("  사실 검사 고침:", v.pop("fixes", []))
        for k in c:
            if k in v and k not in ("q", "end") and type(v[k]) == type(c[k]) and len(json.dumps(v[k], ensure_ascii=False)) <= len(json.dumps(c[k], ensure_ascii=False)) * 1.3 + 10:
                c[k] = v[k]
    except Exception as e: print("  사실 검사 실패(그대로):", str(e)[:80])
    return c


def complete(c):
    need = ("hook", "what", "points", "know", "note", "end", "say_hook", "say_what", "say_points", "say_know", "say_note")
    return bool(c.get("ok")) and all(c.get(k) for k in need) and len(c.get("points") or []) >= 3
