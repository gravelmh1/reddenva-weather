"""유튜브 쇼츠 제목·설명·태그·카테고리·재생목록 (형 12/7: 쇼츠 구독자 늘리기).

검색에 걸리게:
- 제목 = 날짜가 필요한 시리즈(브리프·YES OR NO·동전)만 시리즈 이름+날짜 | 핵심 한 줄. 나머지는 주제 제목(yt_topic, 형 12/12).
- 설명 = 핵심 한 줄 + 시리즈 소개(검색어 포함) + 블로그·인스타·Threads 링크 + 재생목록 링크 + 해시태그.
- 영업 멘트("구독해주세요" 등)는 넣지 않음(형 규칙).
- 시리즈마다 재생목록을 자동으로 만들고 새 쇼츠를 넣음 → 채널 홈 선반·연속 재생.
"""
import datetime as dt, json, os, re
import requests

API = "https://www.googleapis.com/youtube/v3"

# kind → 지역별 (시리즈 이름, 날짜 붙임?, 소개 한 줄, 대표 해시태그, 추가 태그, 카테고리)
# 카테고리: 15 동물, 19 여행, 22 일상, 24 엔터, 25 뉴스, 26 노하우, 27 교육
SERIES = {
    "baby": {"kr": ("오늘의 아기 동물", False, "매일 아침 10시, 세상에서 제일 귀여운 아기 동물 한 마리를 골라 보여드려요.", "아기동물", ["아기동물", "귀여운동물", "동물영상", "힐링영상", "cute baby animals"], "15"),
             "us": ("Today's Baby Animal", False, "One adorable baby animal every morning at 10 AM — pure cute, no filler.", "babyanimals", ["baby animals", "cute animals", "animal videos", "cute", "wholesome"], "15")},
    "puppy": {"kr": ("오늘의 아기 동물", False, "매일 귀여운 아기 동물 한 마리.", "아기동물", ["아기동물", "강아지", "귀여운동물"], "15"),
              "us": ("Today's Baby Animal", False, "One adorable baby animal every day.", "babyanimals", ["puppy", "baby animals", "cute animals"], "15")},
    "mood": {"kr": ("주말 감성", False, "주말 오후, 계절에 맞는 눈·캠핑·바다 풍경으로 잠깐 쉬어 가요.", "주말감성", ["주말감성", "힐링", "감성영상", "풍경", "asmr 풍경"], "19"),
             "us": ("Weekend Mood", False, "A calm seasonal scene for your weekend — snow, campfires, ocean views.", "weekendmood", ["weekend mood", "cozy", "relaxing", "nature", "aesthetic"], "19")},
    "dessert": {"kr": ("오늘의 디저트", False, "매일 오후 2시, 집에서 따라 만드는 디저트 한 가지. 레시피는 영상 끝에 있어요.", "오늘의디저트", ["디저트", "홈베이킹", "베이킹", "디저트레시피", "간식만들기"], "26"),
                "us": ("Today's Dessert", False, "One easy dessert every afternoon at 2 PM — full recipe at the end.", "dessert", ["dessert", "home baking", "baking", "dessert recipe", "easy recipe"], "26")},
    "dish": {"kr": ("오늘의 요리", False, "매일 오후 5시, 오늘 저녁 메뉴 고민 끝! 집에서 따라 만드는 요리 한 가지. 레시피는 영상 끝에 있어요.", "오늘의요리", ["요리", "집밥", "레시피", "저녁메뉴", "간단요리"], "26"),
             "us": ("What's for Dinner?", False, "One easy dinner idea every day at 5 PM — full recipe at the end.", "dinnerideas", ["dinner ideas", "easy recipe", "home cooking", "what's for dinner", "quick dinner"], "26")},
    "pick": {"kr": ("덴바 픽템", False, "매일 오후 4시 주방·리빙, 7시 아이디어 가전. 물건 하나를 골라 특징과 뭐가 다른지 보여드려요. 제품 정보는 블로그 덴바 픽템에 있어요.", "덴바픽템", ["살림템", "주방템", "리빙템", "생활용품", "살림팁"], "26"),
             "us": ("Denva Picks", False, "One handy home item a day.", "denvapicks", ["home finds", "kitchen gadgets", "home organization"], "26")},
    "ai": {"kr": ("오늘의 AI 지식", False, "매일 밤 9시, 오늘 나온 AI 소식 하나와 그 원리를 쉽게 정리해요.", "AI뉴스", ["AI", "인공지능", "AI뉴스", "AI지식", "IT상식"], "28"),
           "us": ("Today in AI", False, "Every night at 9 PM: one AI story from today, and how it works, in plain words.", "AInews", ["AI", "AI news", "artificial intelligence", "tech explained", "AI tools"], "28")},
    "city": {"kr": ("오늘의 도시", False, "평일 저녁 7시, 세계 도시 한 곳을 진짜 풍경으로 짧게 여행해요.", "세계여행", ["세계여행", "여행", "여행지추천", "도시여행", "랜선여행"], "19"),
             "us": ("Today's City", False, "Every weekday at 7 PM, a quick real-footage trip to one American city.", "travel", ["travel", "USA travel", "city guide", "travel shorts", "things to do"], "19")},
    "trip": {"kr": ("주말 나들이", False, "이번 주말 서울에서 가볼 만한 곳 한 군데.", "서울나들이", ["서울나들이", "서울가볼만한곳", "주말나들이", "데이트코스"], "19"),
             "us": ("Weekend Trip", False, "One great weekend spot near Los Angeles.", "LAweekend", ["LA weekend", "things to do in LA", "day trip", "California travel"], "19")},
    "netflix": {"kr": ("넷플릭스 주간 1위", False, "넷플릭스 공식 순위로 보는 지난주 한국 1위 작품.", "넷플릭스", ["넷플릭스", "넷플릭스추천", "드라마추천", "넷플릭스순위", "주말뭐보지"], "24"),
                "us": ("Netflix #1 This Week", False, "Last week's #1 on Netflix US, from the official Top 10.", "Netflix", ["Netflix", "what to watch", "Netflix Top 10", "Netflix series"], "24")},
    "books": {"kr": ("이번 주 책", False, "지난주 베스트셀러 한 권, 1분 만에 아는 척하기.", "책추천", ["책추천", "베스트셀러", "소설추천", "책리뷰", "북튜브"], "27"),
              "us": ("Book of the Week", False, "Last week's bestseller in under a minute.", "booktok", ["book recommendations", "bestseller", "NYT bestseller", "booktube", "booktok"], "27")},
    "facts": {"kr": ("신기한 동물 사실", False, "사람이 확인한 진짜 동물 상식 한 가지.", "동물상식", ["동물상식", "신기한사실", "동물", "잡학상식"], "15"),
              "us": ("Wild Animal Fact", False, "One verified, surprising animal fact.", "animalfacts", ["animal facts", "fun facts", "did you know", "animals"], "15")},
    "news": {"kr": ("이번 주 좋은 뉴스", False, "이번 주 좋은 소식 세 가지만 골랐어요.", "좋은뉴스", ["좋은뉴스", "훈훈한소식", "긍정뉴스"], "25"),
             "us": ("Good News This Week", False, "Three genuinely good stories from this week.", "goodnews", ["good news", "positive news", "uplifting"], "25")},
    "morning": {"kr": ("모닝 브리프", True, "간밤 미국 증시·반도체·환율을 1분 안에. 레드덴바가 아침마다 정리해요.", "미국증시", ["미국증시", "나스닥", "반도체", "주식", "경제뉴스", "증시브리핑"], "25"),
                "us": ("Morning Brief", True, "Pre-market futures, chips and the day's numbers in under a minute.", "stockmarket", ["stock market", "premarket", "stock market today", "Nasdaq", "investing"], "25")},
    "close": {"kr": ("마감 브리프", True, "오늘 코스피·코스닥 마감과 외국인 수급, 내일 서울 날씨까지.", "코스피", ["코스피", "코스닥", "주식", "증시마감", "외국인", "경제뉴스"], "25"),
              "us": ("Closing Brief", True, "How the U.S. market closed today, in under a minute.", "stockmarket", ["stock market today", "stock market close", "S&P 500", "Nasdaq", "investing"], "25")},
    "wrap": {"kr": ("이번 주 주요 지표", True, "한 주 증시·반도체·DRAM·GPU 지표를 차트로 정리.", "주간정리", ["주간증시", "코스피", "나스닥", "반도체", "DRAM"], "25"),
             "us": ("Week in Charts", True, "The week's key market numbers — DRAM, GPU rent and more — in charts.", "weeklyrecap", ["weekly market recap", "stock market", "DRAM", "GPU"], "25")},
    "ahead": {"kr": ("다음 주 경제 일정", True, "다음 주 꼭 볼 경제 지표·실적 발표 일정.", "경제일정", ["경제일정", "경제지표", "실적발표", "미국증시"], "25"),
              "us": ("Week Ahead", True, "Next week's key economic data and earnings dates.", "weekahead", ["week ahead", "economic calendar", "earnings", "stock market"], "25")},
    "yesno": {"kr": ("YES OR NO?", True, "이번 주 질문, 금요일에 공공 데이터로 정답 공개.", "예스오어노", ["YES OR NO", "경제퀴즈"], "27"),
              "us": ("YES OR NO?", True, "One market question each week — answered Friday with public data.", "yesorno", ["yes or no", "prediction", "market quiz", "economy"], "27")},
    "law": {"kr": ("바뀌는 법과 세금", False, "생활에 닿는 바뀌는 법과 세금 하나를 쉽게 풀어 드려요. 일반 정보예요.", "바뀌는법", ["바뀌는법", "세금상식", "생활정보", "세법", "알아두면좋은정보"], "27"),
            "us": ("New Rules, Explained", False, "One new law or tax rule that affects everyday life, explained in plain words. General info only.", "newlaw", ["new law", "tax tips", "IRS", "money tips", "explained"], "27")},
    "skin": {"kr": ("피부 좋아지는 상식", False, "피부 관리 상식 하나를 쉽게. 광고 없는 기본 팁이에요.", "피부상식", ["피부상식", "피부관리", "스킨케어", "뷰티팁", "보습"], "26"),
             "us": ("Skin Smarts", False, "One simple, ad-free skin care tip at a time.", "skincaretips", ["skincare tips", "skin care", "skincare routine", "dermatologist tips", "glowing skin"], "26")},
    "dart": {"kr": ("레드덴바의 동전 던지기", True, "코스피는 오를까 내릴까? 동전에게 맡겨 봤어요.", "동전던지기", ["동전던지기", "코스피"], "24"),
             "us": ("Red Denva's Coin Flip", True, "Up or down? We let a coin decide.", "coinflip", ["coin flip", "Nasdaq"], "24")},
}

LINKS = {
    "kr": [("📊 마켓 브리프", "https://red-denva-market-brief-kr.vercel.app/"),
           ("📸 Instagram", "https://www.instagram.com/reddenva.kr/"),
           ("🧵 Threads", "https://www.threads.com/@reddenva.kr")],
    "us": [("📊 Market Brief", "https://red-denva-market-brief.vercel.app/"),
           ("📸 Instagram", "https://www.instagram.com/reddenva.us/"),
           ("🧵 Threads", "https://www.threads.com/@reddenva.us")],
}
BRAND_TAG = {"kr": "레드덴바", "us": "reddenva"}
CUE = {"kr": "🔗 블로그·인스타·스레드 링크는 채널 프로필에 있어요", "us": "🔗 Blog, Instagram and Threads links are in our profile"}
EN_MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
_EMOJI = re.compile(r"^[\W_]+", re.UNICODE)


def _hook(caption: str) -> str:
    first = next((l.strip() for l in caption.splitlines() if l.strip() and not l.strip().startswith("#")), "")
    first = re.sub(r"https?://\S+|[<>]", "", first)
    first = re.sub(r"\s*#(?=[^\s\d])\S+", "", first).strip()   # 해시태그만 빼고 "#1"은 둠
    return _EMOJI.sub("", first).strip() if not re.match(r"^[\w가-힣]", first) else first


def _date_label(region: str, day: str) -> str:
    d = dt.date.fromisoformat(day)
    return f"{d.month}월 {d.day}일" if region == "kr" else f"{EN_MON[d.month - 1]} {d.day}"


def build(kind: str, region: str, caption: str, day: str, playlist_id: str = "", ident: str = None) -> dict:
    """제목·설명·태그·카테고리. kind가 표에 없으면 옛 방식(캡션 첫 줄).
    형 12/12: 날짜가 필요 없는 시리즈는 주제 제목(yt_topic) — "플라밍고가 분홍색인 이유 #동물상식"."""
    s = SERIES.get(kind, {}).get(region)
    hook = _hook(caption) or "Red Denva"
    cap_tags = [t.lstrip("#") for t in re.findall(r"#[^\s#]+", caption)]
    if not s:
        name, dated, about, main_tag, extra, cat = "Red Denva", False, "", BRAND_TAG[region], [], "22"
    else:
        name, dated, about, main_tag, extra, cat = s
    head = name + (f" {_date_label(region, day)}" if dated else "")
    # 캡션이 이미 시리즈 이름으로 시작하면(예: "오늘의 아기 동물: 아기 고양이") 그대로
    low = hook.lower().replace("’", "'")
    own = low.startswith(name.lower()) or (kind == "dessert" and low.startswith(("today's dessert", "오늘의 디저트"))) or (kind == "dish" and low.startswith(("what's for dinner", "오늘의 요리")))
    tag_line = f" #{main_tag}"
    room = 100 - len(tag_line) - (0 if own else len(head) + 3)
    if len(hook) > room:
        hook_t = hook[:room - 1].rstrip(" ,·:(") + "…"
    else:
        hook_t = hook
    title = (hook_t if own else f"{head} | {hook_t}") + tag_line
    import yt_topic
    if ident is None: ident = yt_topic.ident_from_post(kind, {"caption": caption})
    tp = yt_topic.topic(kind, region, ident, day) if s else None
    kws, kw_line, suffix = seo_extras(kind, region, (tp or {}).get("thumb", ("", ""))[1] if tp else "")
    if tp:
        t = tp["title"]
        if suffix and suffix.lower() not in t.lower() and len(t) + len(suffix) + 14 <= 100 - len(tag_line):
            sj = _clean_subj(tp["thumb"][1], region)
            if region == "us": t = f"{t} | {suffix}"
            else: t = f"{t} {suffix}" if sj and t.rstrip(" 🎄🍪").endswith(sj) else f"{t} | {sj} {suffix}".replace("|  ", "| ")
        t = t if len(t) <= 100 - len(tag_line) else t[:100 - len(tag_line) - 1].rstrip(" ,·:|(") + "…"
        title = t + tag_line
    hashtags = []
    for t in [main_tag, "Shorts", BRAND_TAG[region]] + cap_tags:
        if t.lower() not in {h.lower() for h in hashtags}:
            hashtags.append(t)
    lines = ([tp["title"], ""] if tp else []) + [hook]
    if kw_line:
        lines += ["", "🔎 " + kw_line]
    if about:
        lines += ["", about]
    # 형 12/23: 쇼츠 설명란 링크는 눌리지 않음 → 링크 줄 대신 "프로필에 링크" 한 줄 (링크는 채널 프로필·링크 페이지에)
    lines += ["", CUE[region]]
    lines += ["", " ".join("#" + h.replace(" ", "") for h in hashtags[:8])]
    desc = re.sub(r"[<>]", "", "\n".join(lines))[:4900]
    tags, total = [], 0
    for t in kws + cap_tags + extra + [name, "Red Denva", "레드덴바" if region == "kr" else "RedDenva", "Shorts"]:
        t = t.replace("<", "").replace(">", "").strip()
        if t and t.lower() not in {x.lower() for x in tags} and total + len(t) + 3 < 480:
            tags.append(t); total += len(t) + 3
    return {"title": title, "description": desc, "tags": tags, "categoryId": cat, "series": name, "topic": tp}


# ---------- 검색어 (형 12/28 "유튜브에서 더 잘 검색되게") ----------
# 사람들이 실제로 검색하는 말: "버터 쿠키 레시피", "baby koala", "오사카 여행". 주인공(subject)은 yt_topic 섬네일 큰 줄.
KW = {
    "dessert": {"kr": ("{s} 레시피", "{s} 만들기", "홈베이킹"), "us": ("{s} recipe", "how to make {s}", "easy baking")},
    "dish": {"kr": ("{s} 레시피", "{s} 만드는 법", "집밥"), "us": ("{s} recipe", "how to make {s}", "easy dinner")},
    "baby": {"kr": ("아기 {s}", "귀여운 {s}", "귀여운 동물"), "us": ("baby {s}", "cute {s}", "cute baby animals")},
    "puppy": {"kr": ("아기 {s}", "귀여운 {s}"), "us": ("baby {s}", "cute {s}")},
    "facts": {"kr": ("{s} 상식", "{s} 신기한 사실"), "us": ("{s} facts", "fun facts about {s}")},
    "city": {"kr": ("{s} 여행", "{s} 가볼만한곳", "{s} 여행 브이로그"), "us": ("{s} travel", "things to do in {s}", "{s} travel guide")},
    "trip": {"kr": ("{s}", "서울 가볼만한곳", "주말 나들이"), "us": ("{s}", "things to do in LA", "LA weekend")},
    "netflix": {"kr": ("{s}", "{s} 줄거리", "넷플릭스 추천"), "us": ("{s}", "{s} review", "what to watch on Netflix")},
    "books": {"kr": ("{s}", "{s} 줄거리", "책 추천"), "us": ("{s}", "{s} summary", "book recommendations")},
    "mood": {"kr": ("{s}", "힐링 영상"), "us": ("{s}", "relaxing video")},
}
SUFFIX = {"dessert": {"kr": "레시피", "us": "Recipe"}, "dish": {"kr": "레시피", "us": "Recipe"}}


SUBJ_FIX = {"butter baste": "steak", "버터 끼얹기": "스테이크"}  # 섬네일 큰 줄이 요리 이름이 아닌 것


def _clean_subj(subj, region):
    subj = re.sub(r"[^\w\s가-힣'&-]", "", subj or "").strip()
    if region == "us":
        subj = re.sub(r"^BABY\s+", "", subj, flags=re.I)
        subj = subj.lower()
    else:
        subj = re.sub(r"^아기\s*", "", subj)
    return SUBJ_FIX.get(subj, subj)


def seo_extras(kind, region, subj):
    """(검색 태그들, 설명 한 줄, 제목 꼬리말) — 주인공 이름이 있으면 그걸로 검색어를 만든다."""
    subj = _clean_subj(subj, region)
    kws = [k.format(s=subj).strip() for k in KW.get(kind, {}).get(region, ()) if subj or "{s}" not in k]
    kws = [k for k in dict.fromkeys(kws) if k]
    line = " · ".join(kws)
    return kws, line, SUFFIX.get(kind, {}).get(region, "")


# ---------- 재생목록 ----------

def _pl_path(region: str) -> str:
    return f"state/yt_playlists-{region}.json"


def playlist_for(token: str, region: str, kind: str, create: bool = True) -> str:
    """시리즈 재생목록 ID (없으면 만듦). 실패하면 ""."""
    s = SERIES.get(kind, {}).get(region)
    if not s:
        return ""
    name = s[0]
    p = _pl_path(region)
    m = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    if m.get(name):
        return m[name]
    h = {"Authorization": f"Bearer {token}"}
    try:   # 채널에 이미 같은 이름이 있으면 그걸 씀
        j = requests.get(f"{API}/playlists", params={"part": "snippet", "mine": "true", "maxResults": 50}, headers=h, timeout=30).json()
        pid = next((it["id"] for it in j.get("items", []) if it["snippet"]["title"] == name), "")
        if not pid and create:
            body = {"snippet": {"title": name, "description": s[2], "defaultLanguage": "ko" if region == "kr" else "en"},
                    "status": {"privacyStatus": "public"}}
            r = requests.post(f"{API}/playlists", params={"part": "snippet,status"}, headers={**h, "Content-Type": "application/json"},
                              data=json.dumps(body), timeout=30)
            r.raise_for_status(); pid = r.json()["id"]
            print("YouTube 재생목록 만듦:", name, pid)
    except Exception as e:
        print("::warning::재생목록 찾기/만들기 실패(무시):", e, getattr(getattr(e, "response", None), "text", "")[:300]); return ""
    if pid:
        m[name] = pid
        os.makedirs("state", exist_ok=True); json.dump(m, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return pid


def add_to_playlist(token: str, pid: str, vid: str) -> None:
    if not (pid and vid):
        return
    try:
        r = requests.post(f"{API}/playlistItems", params={"part": "snippet"},
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                          data=json.dumps({"snippet": {"playlistId": pid, "position": 0,
                                                       "resourceId": {"kind": "youtube#video", "videoId": vid}}}), timeout=30)
        r.raise_for_status(); print("재생목록에 넣음:", pid, vid)
    except Exception as e:
        print("::warning::재생목록 넣기 실패(무시):", e, getattr(getattr(e, "response", None), "text", "")[:300])


def remember(region: str, vid: str, kind: str, day: str) -> None:
    """올린 쇼츠의 시리즈 기록 (나중에 제목 일괄 고칠 때 씀)."""
    p = f"state/yt_videos-{region}.json"
    m = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    m[vid] = {"kind": kind, "date": day}
    os.makedirs("state", exist_ok=True); json.dump(m, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
