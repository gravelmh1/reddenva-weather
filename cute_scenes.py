"""귀여운 영상 릴스의 시리즈별 대본·장면 (shorts_cute.py가 그린다).

규칙(형): 숫자·출처는 정확하게, 말투는 귀엽고 장난스럽게, 뜻은 늘 긍정(내린 날도 "쉬어 갔어요").
종목 추천·고르기 금지(리딩질 X) — 카드에 있는 숫자만 읽는다. "투자 권유 아님" 문구 X.
말(say)은 말풍선에 그대로 나오고, 한국어는 shorts_cute.ko_speak가 숫자·영문을 읽기 좋게 바꿔 Supertonic에 넘긴다.
"""
import datetime as dt
import os
import re

KINDS = {"morning", "close", "wrap", "ahead", "deriv"}
KO_WD = "월화수목금토일"
EN_SECTOR = {"Tech": "tech", "Health": "health care", "Comm.": "communication stocks", "Discret.": "shopping stocks", "Staples": "consumer staples",
             "Financials": "banks", "Industrials": "industrials", "Energy": "energy", "Materials": "materials", "Utilities": "utilities", "Real estate": "real estate"}
SECTOR_SHOW = {"Comm.": "Communication", "Discret.": "Discretionary", "Health": "Health care"}
PUN = {"Health": "health care stayed healthy", "Energy": "energy had energy to spare", "Real estate": "real estate held its ground",
       "Staples": "consumer staples kept it steady", "Tech": "tech kept its cool", "Utilities": "utilities kept the lights on",
       "Financials": "banks were in a good mood", "Materials": "materials were rock solid", "Industrials": "industrials got to work",
       "Comm.": "communication stocks had lots to say", "Discret.": "shoppers' favorites stepped up"}
SECTOR_Q = {"Health": ["hospital", "doctor", "laboratory"], "Tech": ["computer", "technology"], "Energy": ["oil refinery", "wind turbine"],
            "Real estate": ["house", "suburb"], "Staples": ["supermarket", "grocery"], "Financials": ["bank", "money"], "Utilities": ["power lines", "electricity"],
            "Materials": ["mining", "steel"], "Industrials": ["factory", "construction"], "Comm.": ["smartphone", "phone"], "Discret.": ["shopping mall", "shopping"]}
WX_Q = {"sun": ["blue sky", "sunny sky"], "part": ["clouds", "blue sky"], "cloud": ["clouds", "cloudy sky"], "rain": ["rain window", "rain street"],
        "storm": ["thunderstorm", "rain"], "fog": ["fog", "mist"], "snow": ["snow", "snowfall"]}


def p1(p): return f"{abs(p):.1f}"


def day_of(d): return dt.date.fromisoformat(d.get("day") or d.get("hero", {}).get("date") or dt.date.today().isoformat())


def sec(d, typ):
    return next((s for s in d.get("sections", []) if s.get("type") == typ), None)


def items(d, typ):
    s = sec(d, typ); return (s or {}).get("items") or []


def find(lst, *names):
    for n in names:
        for q in lst:
            if q.get("name") == n: return q
    return None


def josa(word, a, b):
    """받침 있으면 a(은/이), 없으면 b(는/가)."""
    from shorts_cute import ko_speak
    w = ko_speak(word).strip()
    ch = w[-1] if w else "가"
    if "가" <= ch <= "힣": return word + (a if (ord(ch) - 0xAC00) % 28 else b)
    return word + b


def ko_verb(p, up="올랐어요", dn="내렸어요", flat="거의 그대로예요"):
    return flat if abs(p) < 0.05 else (up if p > 0 else dn)


def ko_wear(w):
    if w["rain"] >= 50 or w["icon"] in ("rain", "storm"): return "우산 꼭 챙기세요!"
    if w["icon"] == "snow": return "눈사람 만들 준비!"
    if w["hi"] <= 5: return "패딩 꼭 챙기세요!"
    if w["hi"] <= 15: return "겉옷 하나 챙기세요!"
    if w["hi"] >= 28: return "선크림 필수예요!"
    return "산책하기 딱 좋아요!"


def en_wear(w):
    if w["rain"] >= 50 or w["icon"] in ("rain", "storm"): return "Grab an umbrella!"
    if w["hi"] >= 85: return "Sunscreen time!"
    if w["hi"] <= 68: return "Hoodie weather!"
    return "T-shirt weather!"


def wx_scene(w, ko, when_ko, when_en):
    if not w: return None
    if ko:
        hi = f"영하 {abs(w['hi'])}도" if w["hi"] < 0 else f"{w['hi']}도"
        return dict(type="wx", data=w, pose=w.get("pose", "w03"), q=WX_Q.get(w["icon"], ["clouds"]), label=f"{when_ko} {w['city']}",
                    lo=f"최저 {w['lo']}°", rain=f"비 {w['rain']}%", say=f"{when_ko} {w['city']}은 {w['sky']}, 최고 {hi}예요. {ko_wear(w)}")
    return dict(type="wx", data=w, pose=w.get("pose", "w03"), q=WX_Q.get(w["icon"], ["clouds"]) + ["los angeles"], label=f"{when_en.upper()} IN LA",
                lo=f"low {w['lo']}°", rain=f"rain {w['rain']}%", say=f"{when_en} in L.A., {w['sky'].lower()}, high of {w['hi']}. {en_wear(w)}")


def news_scene(d, ko):
    ns = [n for n in (d.get("news") or []) if n.get("head")][:2]
    if not ns: return None
    if ko: return dict(type="news", data=ns, pose="a08", q=["city street people", "newspaper"], label="오늘의 뉴스", say=f"오늘의 뉴스! {ns[0]['head'].rstrip('.')}.")
    line = (ns[0].get("line") or ns[0]["head"]).rstrip(".")
    return dict(type="news", data=ns, pose="a08", q=["new york street", "city street people"], label="IN THE NEWS", say=f"In the news: {line}.")


def chips_scene(d, ko):
    """반도체 현물가(D램) 차트 + GPU 임대료 차트 — 형: 원래 카드처럼 꼭 차트로."""
    ch = d.get("chips") or sec(d, "chips")
    if not ch or not (ch.get("dram") or ch.get("gpu")): return []
    dram = (ch.get("dram") or [None])[0]; gpu = (ch.get("gpu") or [])[:3]
    h100 = next((g for g in gpu if g["name"] == "H100"), gpu[0] if gpu else None)
    w1 = dram.get("w1") if dram and dram.get("w1") is not None else (dram or {}).get("pct", 0)
    out = []
    if ko:
        if dram: out.append(dict(type="dram", data=dram, pose="a03", q=["microchip", "circuit board"], label="DDR5 16Gb D램 현물가", week="1주 변동",
                                 span="최근 흐름 · DRAMeXchange", say=f"D램 현물가는 {'1주일 새' if dram.get('w1') is not None else '최근'} {p1(w1)}% {ko_verb(w1)}. 지금 {dram['last']:.2f}달러예요."))
        if gpu: out.append(dict(type="gpu", data=gpu, pose="a14", q=["server room", "data center"], label="GPU 임대료 (시작=100)", per_hour="${:.2f}/시간",
                                span="최근 흐름 · " + (ch.get("small") or "SemiAnalysis GPU Index").replace("DRAMeXchange · ", ""),
                                say=f"GPU 빌리는 값은 H100 한 시간에 {h100['last']:.2f}달러, {p1(h100['pct'])}% {ko_verb(h100['pct'])}." if h100 else "GPU 임대료 흐름이에요."))
        return out
    verb = "ticked up" if w1 > 0.05 else "slipped" if w1 < -0.05 else "held steady"
    if dram: out.append(dict(type="dram", data=dram, pose="a03", q=["microchip", "circuit board"], label="DDR5 16Gb SPOT", week="1-week change",
                             span="Recent trend · DRAMeXchange", say=f"Memory chip prices {verb} {p1(w1)} percent {'this week' if dram.get('w1') is not None else 'lately'}, now {dram['last']:.2f} dollars."))
    if gpu: out.append(dict(type="gpu", data=gpu, pose="a14", q=["server room", "data center"], label="GPU RENT (START = 100)", per_hour="${:.2f}/hr",
                            span="Recent trend · " + (ch.get("small") or "SemiAnalysis GPU Index").replace("DRAMeXchange · ", ""),
                            say=f"Renting an H100 costs {h100['last']:.2f} dollars an hour." if h100 else "Here's GPU rent."))
    return out


# ------------------------------------------------------------------ 미국
def us_close(d):
    day = day_of(d); wd = day.strftime("%A"); ndx = d["hero"]; ch = items(d, "charts"); dow, sox = find(ch, "Dow"), find(ch, "Semis (SOX)")
    sectors = sorted(d.get("sectors", []), key=lambda x: -x["pct"])
    meta = dict(ko=False, day=day, kind="close", series="CLOSING BRIEF", handle="@reddenva.us", title=("CLOSING", "BRIEF"),
                sub="U.S. MARKET  ·  " + day.strftime("%a, %b ").upper() + str(day.day), key=("NASDAQ", ndx["pct"]), pose=d.get("pose", "a05"), follow="Follow @reddenva.us")
    S = [dict(type="title", say=f"Hi, it's Red Denva! Here's your {wd} close.", pose="a05", q=["manhattan skyline", "new york skyline"], min=2.6)]
    p = ndx["pct"]
    s, pose = ((f"The Nasdaq climbed {p1(p)} percent today. Love to see it!", "a04") if p >= 1 else (f"The Nasdaq rose {p1(p)} percent today. Slow and steady!", "a12") if p > .05
               else ("The Nasdaq barely moved today. A very chill day.", "a05") if p > -.05 else (f"The Nasdaq eased {p1(p)} percent today. Just a little stretch.", "a02") if p > -1
               else (f"The Nasdaq slipped {p1(p)} percent today. Deep breaths, everyone.", "a15"))
    S.append(dict(type="big", data=ndx, label="NASDAQ", say=s, pose=pose, q=["manhattan night", "new york night"] if p < 0 else ["new york sunrise", "manhattan skyline"]))
    if dow and sox:
        p = sox["pct"]
        s, pose = ((f"Chip stocks dropped {p1(p)} percent. Even chips need a nap sometimes.", "a22") if p <= -3 else (f"Chip stocks dipped {p1(p)} percent. Quick coffee break.", "a05") if p < -.05
                   else (f"Chip stocks jumped {p1(p)} percent. Somebody's on fire!", "a04") if p >= 3 else (f"Chip stocks rose {p1(p)} percent. Nice and easy.", "a12"))
        S.append(dict(type="pair", data=[("DOW", dow), ("CHIP STOCKS", sox)], say=s, pose=pose, q=["microchip", "circuit board"]))
    if sectors:
        b = sectors[0]; pick = sectors[:3] + [x for x in sectors[-2:] if x not in sectors[:3]]
        s = (f"But {PUN.get(b['name'], EN_SECTOR.get(b['name'], b['name']) + ' stepped up')}, up {p1(b['pct'])} percent!" if b["pct"] > 0
             else f"The steadiest spot was {EN_SECTOR.get(b['name'], b['name'])}, only {p1(b['pct'])} percent lower.")
        S.append(dict(type="rows", label="SECTORS TODAY", data=[(SECTOR_SHOW.get(x["name"], x["name"]), f"{x['pct']:+.2f}%", x["pct"]) for x in pick],
                      say=s[0].upper() + s[1:], pose="a16", q=SECTOR_Q.get(b["name"], []) + ["skyscrapers"]))
    S += [*topic_scenes(d, False), wx_scene(d.get("wx"), False, "내일", "Tomorrow"),
          dict(type="outro", say="That's a wrap! Have a relaxing evening.", min=4.5)]
    return meta, S


def us_morning(d):
    day = day_of(d); wd = day.strftime("%A"); mini = items(d, "mini")
    es, nq = find(mini, "S&P 500 futures"), find(mini, "Nasdaq 100 futures")
    meta = dict(ko=False, day=day, kind="morning", series="MORNING BRIEF", handle="@reddenva.us", title=("MORNING", "BRIEF"),
                sub="U.S. FUTURES  ·  " + day.strftime("%a, %b ").upper() + str(day.day), key=("S&P FUT", es["pct"]) if es else None,
                pose=d.get("pose", "a05"), follow="Follow @reddenva.us")
    S = [dict(type="title", say=f"Good morning, it's Red Denva! Here's your {wd} morning brief.", pose="a05", q=["new york sunrise", "manhattan skyline"], min=3.0),
         *chips_scene(d, False)]
    if es and nq:
        a = (es["pct"] + nq["pct"]) / 2
        s, pose = ((f"Futures are up! S&P {p1(es['pct'])} percent, Nasdaq {p1(nq['pct'])} percent. Coffee tastes better already.", "a16") if a > .05
                   else (f"Futures are a little sleepy. S&P down {p1(es['pct'])} percent, Nasdaq down {p1(nq['pct'])} percent. More coffee!", "a05") if a < -.05
                   else ("Futures are flat. A calm start to the day.", "a05"))
        S.append(dict(type="pair", data=[("S&P 500 FUT", es), ("NASDAQ 100 FUT", nq)], say=s, pose=pose, q=["coffee morning city", "new york sunrise"]))
    rows = items(d, "rows")
    if rows:
        best = max(rows, key=lambda q: q["pct"])
        s = (f"Among chip stocks yesterday, {best['name']} led the pack, up {p1(best['pct'])} percent." if best["pct"] > 0
             else "Chip stocks took a breather yesterday. Even chips need rest!")
        S.append(dict(type="rows", label="CHIP STOCKS", data=[(q["name"], f"{q['pct']:+.2f}%", q["pct"]) for q in rows[:5]], say=s, pose="a14", q=["circuit board", "technology"]))
    S += [news_scene(d, False), wx_scene(d.get("wx"), False, "오늘", "Today"),
          dict(type="outro", say="Have a great day!", min=4.5)]
    return meta, S


# ------------------------------------------------------------------ 한국
def kr_close(d):
    day = day_of(d); ch = items(d, "charts"); f = d.get("facts", {})
    kospi = d.get("hero") or find(ch, "코스피"); sam, hy = find(ch, "삼성전자"), find(ch, "SK하이닉스")
    meta = dict(ko=True, day=day, kind="close", series="마감 브리프", handle="@reddenva.kr", title=("마감", "브리프"),
                sub=f"한국 증시  {day.month}월 {day.day}일 {KO_WD[day.weekday()]}요일", key=("코스피", kospi["pct"]), pose=d.get("pose", "a05"), follow="팔로우 @reddenva.kr")
    S = [dict(type="title", say=f"안녕하세요, 레드덴바예요! {KO_WD[day.weekday()]}요일 마감 브리프 시작할게요!", pose="a05", q=["seoul skyline", "seoul city"], min=3.0)]
    p = kospi["pct"]
    s, pose = ((f"코스피가 {p1(p)}% 올랐어요. 오늘 기분 최고!", "a04") if p >= 1 else (f"코스피가 {p1(p)}% 올랐어요. 차곡차곡 좋아요!", "a12") if p > .05
               else ("코스피는 거의 그대로예요. 평화로운 하루!", "a05") if p > -.05 else (f"코스피는 {p1(p)}% 쉬어 갔어요. 숨 한번 크게 쉬고요!", "a02") if p > -1
               else (f"코스피가 {p1(p)}% 내렸어요. 괜찮아요, 따뜻한 차 한잔!", "a15"))
    kq = find(ch, "코스닥")
    if kq:  # 형 12/5: 코스피·코스닥 한 장, 그래프 4:3
        a1, _, a2 = s.partition(". "); s = f"{a1}. 코스닥은 {p1(kq['pct'])}% {ko_verb(kq['pct'])}." + (f" {a2}" if a2 else "")
        S.append(dict(type="duo", data=[("코스피", kospi), ("코스닥", kq)], say=s, pose=pose, q=["seoul night", "seoul city"] if p < 0 else ["seoul skyline", "seoul city"]))
    else:
        S.append(dict(type="big", data=kospi, label="코스피", say=s, pose=pose, q=["seoul skyline", "seoul city"]))
    if sam and hy:
        a = (sam["pct"] + hy["pct"]) / 2
        tail = " 반도체 형님들 오늘 날았어요!" if a >= 3 else " 든든하네요!" if a > 0 else " 반도체도 가끔 낮잠이 필요해요." if a <= -3 else " 잠깐 쉬어 가요."
        s = f"삼성전자는 {p1(sam['pct'])}% {ko_verb(sam['pct'], '오르고', '내리고', '그대로고')}, 하이닉스는 {p1(hy['pct'])}% {ko_verb(hy['pct'])}.{tail}"
        S.append(dict(type="pair", data=[("삼성전자", sam), ("SK하이닉스", hy)], say=s, pose="a04" if a >= 3 else "a12" if a > 0 else "a22" if a <= -3 else "a05",
                      q=["microchip", "circuit board"]))
    # 수급·환율·국채 지표 한 장 (형 12/5): 외국인 선물·현물, 프로그램 차익/비차익, 원/달러, 국고채 10년
    fl = d.get("flows") or {}; prg = d.get("prog") or next((r[1] for r in (sec(d, "flows") or {}).get("rows", []) if r and r[0] == "프로그램 매매"), None) or {}
    num = lambda v: isinstance(v, (int, float))
    fut = (fl.get("fut") or {}).get("frn", f.get("K200 선물 외국인(억원)")); spot = (fl.get("spot") or {}).get("frn"); arb, non = prg.get("arb"), prg.get("non")
    ow = lambda v: (f"{v:+,.0f}억", v)
    sup = [(n, *ow(v)) for n, v in (("외국인 선물", fut), ("외국인 현물", spot), ("프로그램 차익", arb), ("프로그램 비차익", non)) if num(v)]
    if not (num(arb) or num(non)) and num(f.get("프로그램 순매수(억원)")): sup.append(("프로그램 전체", *ow(f["프로그램 순매수(억원)"])))
    ind = d.get("ind") or [x for x in ((sec(d, "charts") or {}).get("stack") or []) if x.get("name") == "국고채 10년"]
    fx, ktb = find(ind, "원/달러"), find(ind, "국고채 10년")
    mac = []
    if fx: mac.append(("원/달러", f"{fx['last']:,.1f}원 ({fx['chg']:+.1f})", fx["chg"]))
    if ktb: mac.append(("국고채 10년", f"{ktb['last']:.3f}% ({ktb.get('bp', 0):+.1f}bp)", ktb.get("bp", 0)))
    groups = [g for g in (("수급 (순매수)", sup), ("환율·금리", mac)) if g[1]]
    if groups:
        sb = lambda v: f"{abs(v):,.0f}억 {'순매수' if v > 0 else '순매도' if v < 0 else '보합'}"
        parts = []
        if num(fut) or num(spot): parts.append("외국인은 " + ", ".join(x for x in ((f"선물 {sb(fut)}" if num(fut) else ""), (f"현물 {sb(spot)}" if num(spot) else "")) if x) + ".")
        if num(arb) or num(non): parts.append("프로그램은 " + ", ".join(x for x in ((f"차익 {sb(arb)}" if num(arb) else ""), (f"비차익 {sb(non)}" if num(non) else "")) if x) + ".")
        if fx: parts.append(f"환율은 {fx['last']:,.0f}원.")
        if ktb: parts.append(f"국고채 10년은 {ktb['last']:.2f}%.")
        S.append(dict(type="board", data=groups, say=" ".join(parts), pose="a03", q=["skyscrapers", "office building"]))
    # 주요 뉴스 두 장 (형 12/5: 비중 있게)
    import re
    ns = [x for x in (d.get("news") or []) if x.get("head") and not re.search(r"사이드카|서킷브레이커", x["head"] + x.get("line", ""))][:4]
    for k in range(0, len(ns), 2):
        two = [dict(x, label=f"주요 뉴스 {k + j + 1}") for j, x in enumerate(ns[k:k + 2])]
        say = " ".join(x["head"].rstrip(".") + "." for x in two)
        S.append(dict(type="topics", data=two, say=say, min=6.5, pose="a08", q=["newspaper", "city street people"] if k == 0 else ["office building", "seoul city"]))
    S += [wx_scene(d.get("wx"), True, "내일", "Tomorrow"),
          dict(type="outro", say="오늘도 수고 많았어요! 편안한 저녁 보내세요.", min=4.5)]
    return meta, S


def kr_morning(d):
    day = day_of(d); mini = items(d, "mini")
    ngt, koru = find(mini, "코스피200 야간선물"), find(mini, "KORU 한국 3배")
    spx, ndq = find(mini, "S&P 500"), find(mini, "나스닥")
    key = ("야간선물", ngt["pct"]) if ngt else ("나스닥", ndq["pct"]) if ndq else None
    meta = dict(ko=True, day=day, kind="morning", series="모닝 브리프", handle="@reddenva.kr", title=("모닝", "브리프"),
                sub=f"간밤 미국  {day.month}월 {day.day}일 {KO_WD[day.weekday()]}요일", key=key, pose=d.get("pose", "a05"), follow="팔로우 @reddenva.kr")
    S = [dict(type="title", say="좋은 아침이에요, 레드덴바예요! 간밤 소식 알려드릴게요!", pose="a05", q=["seoul sunrise", "seoul skyline"], min=3.0),
         *chips_scene(d, True)]
    if ngt:
        p = ngt["pct"]
        s = (f"코스피200 야간선물은 {p1(p)}% 올랐어요. 오늘 출발 기대돼요!" if p > .05 else f"야간선물은 {p1(p)}% 내렸어요. 오늘은 천천히 가요!" if p < -.05
             else "야간선물은 거의 그대로예요. 차분한 출발!")
        S.append(dict(type="big", data=ngt, label="코스피200 야간선물", extra=f"KORU {koru['pct']:+.2f}%" if koru else None, say=s,
                      pose="a04" if p >= 1 else "a12" if p > 0 else "a02", q=["seoul sunrise", "seoul city"]))
    if spx and ndq:
        s = f"뉴욕은 S&P 500이 {p1(spx['pct'])}% {ko_verb(spx['pct'], '오르고', '내리고', '그대로고')}, 나스닥은 {p1(ndq['pct'])}% {ko_verb(ndq['pct'])}."
        S.append(dict(type="pair", data=[("S&P 500", spx), ("나스닥", ndq)], say=s, pose="a16" if ndq["pct"] > 0 else "a05", q=["manhattan skyline", "new york night"]))
    rows = items(d, "rows")
    if rows:
        best = max(rows, key=lambda q: q["pct"])
        s = f"반도체 중엔 {josa(best['name'], '이', '가')} {p1(best['pct'])}% 올라서 제일 신났어요!" if best["pct"] > 0 else "반도체는 다 같이 쉬어 갔어요. 낮잠 타임!"
        S.append(dict(type="rows", label="반도체 종목", data=[(q["name"], f"{q['pct']:+.2f}%", q["pct"]) for q in rows[:5]], say=s, pose="a14", q=["circuit board", "technology"]))
    S += [news_scene(d, True), wx_scene(d.get("wx"), True, "오늘", "Today"),
          dict(type="outro", say="오늘 하루도 즐겁게 보내세요!", min=4.5)]
    return meta, S


# ------------------------------------------------------------------ 주말 (토: 이번 주 정리 / 일: 다음 주 일정)
def _say_q(q, ko):
    """지표 한 줄: 금리는 bp, 나머지는 %."""
    nm = q["name"]
    if q.get("kind") == "bp" and q.get("bp") is not None:
        b = q["bp"]
        if ko: return f"{josa(nm, '은', '는')} {abs(b):.0f}bp {ko_verb(b, '올랐고', '내렸고', '그대로였고')}"
        return f"the {nm} yield {'rose' if b > 0 else 'fell' if b < 0 else 'held'} {abs(b):.0f} basis points"
    p = q["pct"]
    if ko: return f"{josa(nm, '은', '는')} {p1(p)}% {ko_verb(p, '올랐고', '내렸고', '그대로였고')}"
    return f"{nm} {'gained' if p > .05 else 'slipped' if p < -.05 else 'held'} {p1(p)} percent"


def pair_scenes(pool, pairs, ko, q_bg):
    """지표 두 개씩 차트로 (형: 지표는 다 차트 넣어 흐름 알게)."""
    out = []
    for k, (a, b) in enumerate(pairs):
        qa, qb = find(pool, a), find(pool, b); qs = [x for x in (qa, qb) if x and x.get("spark")]
        if not qs: continue
        if len(qs) == 1: qs = qs * 1
        txt = ", ".join(_say_q(x, ko) for x in qs)
        txt = (txt[:-1] + "어요." if txt.endswith("고") else txt + ".") if ko else txt[0].upper() + txt[1:] + "."
        if len(qs) == 1:
            out.append(dict(type="big", data=qs[0], label=qs[0]["name"], say=txt, pose="a03", q=q_bg[k % len(q_bg)]))
        else:
            out.append(dict(type="pair", data=[(x["name"], x) for x in qs], say=txt, pose=("a03", "a14", "a12", "a05")[k % 4], q=q_bg[k % len(q_bg)]))
    return out


def topic_scenes(d, ko, n=3):
    """핵심 뉴스: 꼭지마다 제목 + 내용 (형: 사이드카 같은 건 빼고 핵심 3개 이상)."""
    import re
    ns = [x for x in (d.get("news") or []) if x.get("head") and not re.search(r"사이드카|서킷브레이커|sidecar|circuit breaker", x["head"] + x.get("line", ""), re.I)][:n]
    out = []
    for k, x in enumerate(ns):
        body = x.get("desc") or x.get("line") or ""
        lab = (f"핵심 뉴스 {k + 1}/{len(ns)}" if ko else f"TOP STORY {k + 1}/{len(ns)}")
        say = (x["head"].rstrip(".") + ". " + body) if ko else (x["head"].rstrip(".") + ". " + body)
        out.append(dict(type="topic", label=lab, head=x["head"], body=body, src=x.get("src"), say=say.strip(), pose="a08",
                        q=(["newspaper", "city street people"] if ko else ["new york street", "newspaper"])))
    return out


def wrap(d, ko):
    """주간 정리 (형 12/5): 성적표 X → '이번 주 주요 지표', 반도체 현물가·GPU는 차트, 지표도 다 차트, 끝은 즐거운 주말."""
    day = day_of(d); pool = items(d, "mini") + items(d, "rows")
    meta = dict(ko=ko, day=day, kind="wrap", series="주간 정리" if ko else "WEEKLY RECAP", handle="@reddenva.kr" if ko else "@reddenva.us",
                title=("주간", "정리") if ko else ("WEEKLY", "RECAP"), sub=(d.get("sub") or "").replace("·", " "), key=None, pose=d.get("pose", "a05"),
                follow="@reddenva.kr" if ko else "@reddenva.us")
    hero = find(pool, "코스피") if ko else find(pool, "Nasdaq", "나스닥")
    if hero: meta["key"] = (hero["name"].upper() if not ko else hero["name"], hero["pct"])
    if ko:
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 이번 주 주요 지표 정리해 볼게요.", pose="a05", q=["seoul skyline", "seoul city"], min=2.6)]
        S += chips_scene(d, True)
        if hero:
            S.append(dict(type="big", data=hero, label="코스피 이번 주", say=_say_q(hero, True)[:-1] + "어요.", pose="a04" if hero["pct"] >= 2 else "a12" if hero["pct"] > 0 else "a05",
                          q=["seoul night", "seoul skyline"]))
        S += pair_scenes(pool, [("코스닥", "나스닥"), ("삼성전자", "SK하이닉스"), ("美 국채 10년", "원/달러"), ("WTI 유가", "금")], True,
                         [["seoul city"], ["microchip"], ["bank building", "office building"], ["oil refinery", "gold"]])
        S += topic_scenes(d, True)
        S += [wx_scene(d.get("wx"), True, "오늘", "Today"), dict(type="outro", say="이번 주도 수고 많았어요. 즐거운 주말 되세요!", min=4.0)]
        return meta, S
    S = [dict(type="title", say="Hi, it's Red Denva! Here are this week's key numbers.", pose="a05", q=["manhattan skyline", "new york skyline"], min=2.6)]
    S += chips_scene(d, False)
    if hero:
        S.append(dict(type="big", data=hero, label="NASDAQ · WEEK", say=_say_q(hero, False)[0].upper() + _say_q(hero, False)[1:] + " this week.",
                      pose="a04" if hero["pct"] >= 2 else "a12" if hero["pct"] > 0 else "a05", q=["manhattan night", "new york night"]))
    S += pair_scenes(pool, [("S&P 500", "Dow"), ("Chips (SOX)", "10-yr Treasury"), ("WTI crude", "Gold")], False,
                     [["manhattan skyline"], ["microchip"], ["oil refinery", "gold"]])
    S += topic_scenes(d, False)
    S += [wx_scene(d.get("wx"), False, "오늘", "Today"), dict(type="outro", say="Have a great weekend!", min=4.0)]
    return meta, S


def ahead(d, ko):
    day = day_of(d); wk = sec(d, "week") or {}; days = wk.get("days") or []
    evs = []
    for dd in days:
        dte = dt.date.fromisoformat(dd["date"])
        for e in dd.get("ev") or []:
            when = (f"{KO_WD[dte.weekday()]} {e['t']}" if ko else f"{dte.strftime('%a')} {e['t']}")
            evs.append((e.get("r", 0), dte, when, e["n"]))
    top = sorted(evs, key=lambda x: (-x[0], x[1]))[:4]; top.sort(key=lambda x: (x[1], x[2]))
    star = max(evs, key=lambda x: x[0]) if evs else None
    meta = dict(ko=ko, day=day, kind="ahead", series="다음 주 일정" if ko else "WEEK AHEAD", handle="@reddenva.kr" if ko else "@reddenva.us",
                title=("다음 주", "일정") if ko else ("WEEK", "AHEAD"), sub=(d.get("sub") or "").replace("·", " "), key=None, pose=d.get("pose", "a05"),
                follow="@reddenva.kr" if ko else "@reddenva.us")
    if ko:
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 다음 주 달력 미리 볼까요?", pose="a05", q=["coffee desk", "seoul skyline"], min=2.6)]
        if top:
            S.append(dict(type="agenda", label="꼭 볼 일정", data=[(w, n) for _, _, w, n in top],
                          say=f"다음 주 제일 큰 일정은 {KO_WD[star[1].weekday()]}요일 {josa(star[3], '이에요', '예요')}!", pose="a08", q=["laptop desk", "office building"]))
        S.append(dict(type="outro", say="즐거운 주말 되세요!", min=4.5))
        return meta, S
    S = [dict(type="title", say="Hi, it's Red Denva! Let's peek at next week's calendar.", pose="a05", q=["coffee desk", "manhattan skyline"], min=2.6)]
    if top:
        S.append(dict(type="agenda", label="DON'T MISS", data=[(w, n) for _, _, w, n in top],
                      say=f"The big one: {star[3]} on {star[1].strftime('%A')}. Mark your calendar!", pose="a08", q=["laptop desk", "office building"]))
    S.append(dict(type="outro", say="Have a great weekend!", min=4.5))
    return meta, S


# ------------------------------------------------------------------ 취미 시리즈 (형 12/5: 동물·넷플릭스·책 등 취미 가득, 귀엽고 유머러스)
def _day(d, *keys):
    for k in keys:
        v = d.get(k) if not isinstance(d.get("c"), dict) or k not in d["c"] else d["c"][k]
        if v:
            try: return dt.date.fromisoformat(str(v)[:10])
            except ValueError: pass
    return dt.date.today()


SEE = {"pick", "ai", "dessert", "dish", "city", "baby", "puppy", "facts", "doc", "trip", "babymix", "mood", "netflix", "books", "news"}  # 영상이 주인공 → 레드덴바·글 작게 (형 12/5, 12/6 취미 전부)

# 형 12/6: 쇼츠니까 취미 시리즈도 실제 영상을 최대한. 장면 내용에 맞는 무료 스톡 영상(Pixabay) 검색어를 Gemini가 고르고, 실패하면 기본 검색어.
Q_BAN = {"gun", "guns", "knife", "weapon", "blood", "murder", "crime", "police", "corpse", "dead", "death", "horror", "scary", "creepy", "zombie", "skull",
         "money", "coin", "coins", "cash", "bitcoin", "logo", "text", "map", "news", "newspaper", "screen", "phone", "war", "fire", "funeral", "sad", "crying", "hospital"}


def _clean_q(qs):
    out = []
    for q in qs or []:
        q = re.sub(r"[^a-z ]", " ", str(q).lower()).split()
        if 1 <= len(q) <= 2 and not set(q) & Q_BAN and " ".join(q) not in out: out.append(" ".join(q))
    return out


def ai_q(texts, fallback):
    """texts[i] = 장면 내용 설명(영어/한국어). → 장면마다 [검색어...] (Gemini 결과 + 기본). 키 없거나 실패하면 기본만."""
    import json, os, requests
    res = [[] for _ in texts]
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        prompt = ("You pick free stock video clips (Pixabay) as backgrounds for a cute, warm vertical short video. For each numbered scene, give 3 search queries "
                  "in English: the first ONE common word, the others 1-2 common words, words that appear as Pixabay video tags. Concrete and visual "
                  "(places, objects, nature, weather, actions, animals). Each scene should look different from the others. "
                  "Never: person names, brands, titles, logos, text, screens, maps, money, weapons, police, blood, crime, scary, sad, hospital. "
                  "For a crime or thriller story use calm atmosphere only (night city, rain street, neon lights, fog). Keep everything positive and cozy.\n\n"
                  + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts)) + '\n\nReturn ONLY JSON: {"q": [["q1","q2","q3"], ...]} with exactly ' + str(len(texts)) + " lists.")
        try:
            from books import models
            for m in models(key)[:3]:
                try:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key}, timeout=40,
                                      json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}})
                    if not r.ok: continue
                    j = json.loads(re.sub(r"^```json|```$", "", r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip())
                    if len(j.get("q") or []) == len(texts): res = [_clean_q(x) for x in j["q"]]; break
                except Exception as e: print("  영상 검색어 Gemini:", m, type(e).__name__)
        except Exception as e: print("  영상 검색어 건너뜀:", type(e).__name__, e)
    out = [r + [f for f in fb if f not in r] for r, fb in zip(res, fallback)]
    print("  영상 검색어:", out); return out


def _m(ko, kind, day, series, title, sub, pose="a05", key=None, mood="light"):
    return dict(ko=ko, day=day, kind=kind, series=series, handle="@reddenva.kr" if ko else "@reddenva.us", title=title, sub=sub, key=key,
                pose=pose, follow="@reddenva.kr" if ko else "@reddenva.us", mood=mood, see=kind in SEE, clean=kind in ("babymix", "mood"))


def _end(s, ko):
    s = (s or "").strip(); return s if not s or s[-1] in ".!?~" else s + ("." if not ko else "")


def animal(d, ko, kind):
    """아기 동물(매일 10시)·동물 상식(토): 실제 영상/사진이 주인공, 레드덴바는 옆에서 반응."""
    c = d["c"]; day = _day(d, "day", "date"); fx = (c.get("focus") or [.5, .45])
    name, (l1, l2) = c["name"], (list(c.get("lines") or []) + ["", ""])[:2]; aside = (c.get("aside") or "").strip()
    fact = kind == "facts"
    bg = dict(clip=d["video"], cont=True, fx=fx[0]) if d.get("video") and str(d["video"]).endswith(".mp4") else dict(photo=d.get("photo"), fx=fx[0], fy=fx[1])
    if ko:
        meta = _m(True, kind, day, "동물 상식" if fact else "오늘의 아기 동물", ("신기한", "동물 상식") if fact else ("오늘의", "아기 동물"), name,
                  pose="a11", mood="cute")
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! " + ("오늘은 동물 상식 시간!" if fact else "오늘의 아기 동물 왔어요!"), min=2.4, **bg),
             dict(type="spot", badge=c.get("badge") or "오늘의 주인공", name=name, line=l1, pose="a00",
                  say=(f"오늘의 동물은 {josa(name, '이에요', '예요')}! " if fact else f"오늘의 주인공은 {josa(name, '이에요', '예요')}! ") + _end(l1, True), **bg)]
        if l2: S.append(dict(type="bare", say=_end(l2, True), pose="a19" if fact else "a12", **bg))
        if aside: S.append(dict(type="bare", say=f"레드덴바 한마디: {aside}!" if fact else f"{aside}! 오늘 귀여움 충전 완료!", pose="a11", **bg))
        S.append(dict(type="outro", say="오늘도 하나 알고 가요!" if fact else "오늘 하루도 귀엽게 보내세요!", min=3.4, **bg))
        return meta, S
    meta = _m(False, kind, day, "ANIMAL FACT" if fact else "BABY ANIMAL", ("ANIMAL", "FACT") if fact else ("BABY", "ANIMAL"), name.upper(), pose="a11", mood="cute")
    S = [dict(type="title", say="Hi, it's Red Denva! " + ("Fun animal fact time!" if fact else "Your baby animal is here!"), min=2.4, **bg),
         dict(type="spot", badge=c.get("badge") or "Today's star", name=name, line=l1, pose="a00",
              say=(f"Meet the {name.lower()}! " if fact else f"Today's star: a baby {name.lower()}! " if not name.lower().startswith(("baby", "puppy", "kitten", "piglet", "duckling", "cub")) else f"Today's star: a {name.lower()}! ") + _end(l1, False), **bg)]
    if l2: S.append(dict(type="bare", say=_end(l2, False), pose="a19" if fact else "a12", **bg))
    if aside: S.append(dict(type="bare", say=f"Red Denva says: {_end(aside, False).rstrip('.')}!" if fact else f"{aside.rstrip('.!')}! Cuteness fully charged.", pose="a11", **bg))
    S.append(dict(type="outro", say="Now you know!" if fact else "Have a cute day!", min=3.4, **bg))
    return meta, S


def netflix(d, ko):
    c = d["c"]; day = _day(d, "date"); t = c["title"]; rest = [r for r in (c.get("rest") or []) if r and r[1]][:4]
    q = ["popcorn", "living room tv", "cinema"]
    rows = [((f"{r}위" if ko else f"#{r}"), f"{tt} {s}".strip()) for r, tt, s in rest]
    fm = c.get("mode") == "film"  # 형 12/25: 토요일 = 영화 편
    if c.get("film"): rows.append((c.get("film_label") or ("영화 1위" if ko else "#1 film"), c["film"]))
    if ko:
        meta = _m(True, "netflix", day, "넷플릭스", ("이번 주", "뭐 볼까?"), "지난주 한국 넷플릭스 순위", pose="a17")
        line = c.get("line") or ""
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 이번 주 뭐 볼지 골라 왔어요!", q=q, min=2.4),
             dict(type="spot", badge=c.get("weeks") or "1위", badge_bg=(229, 9, 20), name=t, line=" · ".join(x for x in (c.get("season"), c.get("genre")) if x) or None,
                  say=f"지난주 한국 넷플릭스 {'영화' if fm else '시리즈'} 1위는 {josa(t, '이에요', '예요')}! " + _end(line, True), pose="a17", q=["popcorn", "movie night"])]
        if rows: S.append(dict(type="agenda", label=c.get("list_title") or "2~5위", data=rows, pose="a23", q=["living room tv", "couch"],
                               say=(f"{'시리즈' if fm else '영화'} 1위는 {josa(c['film'], '이에요', '예요')}. " if c.get("film") else "") + "간식 준비됐나요?"))
        S.append(dict(type="outro", say="즐거운 영화 보세요!" if fm else "즐거운 정주행 되세요!", min=3.6))
        return meta, _with_poster(d, True, S)
    meta = _m(False, "netflix", day, "NETFLIX", ("WHAT TO", "WATCH"), "LAST WEEK'S NETFLIX US TOP 10", pose="a17")
    line = c.get("line") or ""; line = "" if line.startswith("The most-watched") else line
    S = [dict(type="title", say="Hi, it's Red Denva! Let's pick tonight's show.", q=q, min=2.4),
         dict(type="spot", badge=c.get("weeks") or "#1", badge_bg=(229, 9, 20), name=t, line=" · ".join(x for x in (c.get("season"), c.get("genre")) if x) or None,
              say=f"Last week's number one {'movie' if fm else 'series'}: {t}! " + _end(line, False), pose="a17", q=["popcorn", "movie night"])]
    if rows: S.append(dict(type="agenda", label=c.get("list_title") or "#2-5", data=rows, pose="a23", q=["living room tv", "couch"],
                           say=(f"Top {'series' if fm else 'movie'}: {c['film']}. " if c.get("film") else "") + "Snacks ready?"))
    S.append(dict(type="outro", say="Happy binge-watching!", min=3.6))
    return meta, _with_poster(d, False, S)


def _with_poster(d, ko, S):
    """형 12/6: 넷플릭스도 진짜 — TMDB 실제 포스터를 크게, 스틸컷을 배경으로 (천천히 확대). 없으면 분위기 영상 그대로."""
    import os
    ok = lambda k: d.get(k) and os.path.exists(d[k])
    st = [d[k] for k in ("b0", "b1", "b2") if ok(k)]
    for i, sc in enumerate(S):
        if sc["type"] == "spot" and ok("poster"):
            S[i] = dict(sc, type="bookcover", cover=d["poster"], credit="이미지: TMDB" if ko else "Images: TMDB", min=3.6)
        if st and sc["type"] in ("title", "spot", "agenda", "outro"):
            S[i] = dict(S[i], photo=st[i % len(st)], fx=.5, fy=.5); S[i].pop("q", None)
    if st and ok("poster"):  # 스틸컷 한 장 더: 포스터 다음에 장면 크게 보기
        k = next(i for i, x in enumerate(S) if x["type"] == "bookcover")
        S.insert(k + 1, dict(type="bare", say=("이런 장면이 나와요." if ko else "Here's a look."), pose="a17", photo=st[1 % len(st)], fx=.5, fy=.5, min=3.0))
    return S


def _sent(text, n, ko):
    import re
    ss = [x.strip() for x in re.split(r"(?<=[.!?다요])\s+", text or "") if x.strip()]
    out = ""
    for x in ss:
        if len(out) + len(x) > n and out: break
        out = (out + " " + x).strip()
    return out


def books(d, ko):
    c = d["c"]; day = _day(d, "date"); t, au = c["title"], c.get("author") or ""; tg = (c.get("tag") or "").strip()
    quote = " ".join(c.get("quote") or []).strip().strip("“”\"")
    q = ["library", "bookshelf", "reading book"]
    if ko:
        meta = _m(True, "books", day, "이번 주 책", ("이번 주", "책"), c.get("badge") or "", pose="a19")
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 이번 주 책 한 권, 3분 만에 아는 척하기!", q=q, min=2.4),
             dict(type="spot", badge=c.get("badge") or "이번 주 책", name=t, line=f"{au}  ·  {tg}" if au else tg, pose="a19",
                  say=f"이번 주 책은 {au}의 {t}! " + _end(tg, True), q=["bookstore", "library"])]
        plot = _sent(c.get("plot"), 95, True)
        if plot: S.append(dict(type="text", label=c.get("l1") or "줄거리", body=plot, pose="a19", q=["reading book", "coffee book"],
                               say=_end((c.get("keys") or [""])[0], True) or "줄거리는 이래요."))
        if quote: S.append(dict(type="text", label=c.get("head") or "이렇게 말하면 읽은 척 가능", label_bg=(255, 120, 60), body=f"“{quote}”", pose="a16",
                                q=["coffee shop", "cafe"], say=f"모임에서 이렇게 말하면 읽은 척 성공! {quote}"))
        S.append(dict(type="outro", say="마음에 들면 진짜로 읽어 봐요!", min=3.4))
        return meta, _with_cover(d, True, S)
    meta = _m(False, "books", day, "BOOK OF THE WEEK", ("BOOK OF", "THE WEEK"), (c.get("badge") or "").upper(), pose="a19")
    S = [dict(type="title", say="Hi, it's Red Denva! One book, three minutes, instant book club.", q=q, min=2.4),
         dict(type="spot", badge=c.get("badge") or "Book of the week", name=t, line=f"by {au}" + (f"  ·  {tg}" if tg else ""), pose="a19",
              say=f"This week: {t}, by {au}. " + _end(tg, False), q=["bookstore", "library"])]
    plot = _sent(c.get("plot"), 170, False)
    if plot: S.append(dict(type="text", label=c.get("l1") or "THE STORY", body=plot, pose="a19", q=["reading book", "coffee book"],
                           say=_end((c.get("keys") or [""])[0], False) or "Here's the story."))
    if quote: S.append(dict(type="text", label=c.get("head") or "Say this to sound like you read it", label_bg=(255, 120, 60), body=f"“{quote}”", pose="a16",
                            q=["coffee shop", "cafe"], say=f"Say this at book club: {quote}"))
    S.append(dict(type="outro", say="Like it? Read the real thing!", min=3.4))
    return meta, _with_cover(d, False, S)


def _with_cover(d, ko, S):
    """형 12/6 '진짜 자료': 실제 표지(알라딘·NYT 제공 출판사 표지)를 크게 + 순위·몇 주째. 표지 없으면 그대로."""
    cv = d.get("cover")
    import os
    if not cv or not os.path.exists(cv): return S
    c = d["c"]; k = next((i for i, x in enumerate(S) if x["type"] == "spot"), None)
    if k is None: return S
    wk = d.get("weeks")
    if ko: badge = c.get("badge") or "이번 주 책"
    else: badge = (c.get("badge") or "Book of the week") + (f" · {wk} weeks on list" if wk and wk > 1 else "")
    S[k] = dict(S[k], type="bookcover", cover=cv, badge=badge, credit="표지: 알라딘" if ko else "Cover: NYT Books API", min=3.6)
    return S


def _wx_word(code, ko):
    c = int(code or 0)
    k = "sun" if c <= 1 else "part" if c == 2 else "cloud" if c == 3 else "fog" if c in (45, 48) else "snow" if 71 <= c <= 77 or c in (85, 86) else "storm" if c >= 95 else "rain"
    return k, {"sun": ("맑음", "Sunny"), "part": ("구름 조금", "Partly cloudy"), "cloud": ("흐림", "Cloudy"), "fog": ("안개", "Foggy"),
               "snow": ("눈", "Snow"), "storm": ("천둥번개", "Storms"), "rain": ("비", "Rain")}[k][0 if ko else 1]


def trip(d, ko):
    sp, j = d["spot"], d.get("j") or {}; day = _day(d, "sat"); fx = d.get("fx") or [[.5, .5]] * 3
    ph = [d.get(k) for k in ("p0", "p1", "p2")]; ph = [p for p in ph if p] or [None]
    P = lambda i: dict(photo=ph[i % len(ph)], fx=fx[i % len(fx)][0], fy=fx[i % len(fx)][1])
    w = d.get("w") or []
    import os
    V = dict(clip=d["v0"], cont=False, ss=2.0, fx=.5, credit=d.get("v0_credit") or "Wikimedia Commons") if d.get("v0") and os.path.exists(d["v0"]) else None
    if ko:
        wl = "   ".join(f"{a} {_wx_word(z['code'], True)[1]} {z['hi']}도" + (f" 비 {z['rain']}%" if z.get("rain", 0) >= 40 else "") for a, z in zip("토일", w))
        rows = [(a, b) for a, b in (("가는 법", sp.get("how")), ("주말 날씨", wl), ("시간", sp.get("hours")), ("요금", sp.get("fee"))) if b][:3]
        meta = _m(True, "trip", day, "주말 나들이", ("이번 주말", "나들이"), sp["name"], pose="a16")
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 이번 주말 어디 갈지 찾아 왔어요!", min=2.4, **P(0)),
             dict(type="spot", badge=sp.get("area") or "이번 주말", name=sp["name"], line=j.get("why"), pose="a16",
                  say=f"이번 주말엔 {sp['name']} 어때요? " + _end(j.get("why"), True), **P(0))]
        if rows: S.append(dict(type="agenda", label="이렇게 가요", data=rows, pose="a02", say=_end(j.get("tip"), True) or "가는 길 정리했어요!", **P(1)))
        if V: S.append(dict(type="bare", say="실제 모습은 이래요.", pose="a16", min=5.0, **V))  # 형 12/6: 실제 장소 영상
        if j.get("aside"): S.append(dict(type="bare", say=f"레드덴바 한마디: {_end(j['aside'], True)}", pose="a11", **P(2)))
        S.append(dict(type="outro", say="즐거운 주말 되세요!", min=3.4, **P(2)))
        return meta, S
    wl = "   ".join(f"{a} {_wx_word(z['code'], False)[1]} {z['hi']}°" + (f" rain {z['rain']}%" if z.get("rain", 0) >= 40 else "") for a, z in zip(("Sat", "Sun"), w))
    rows = [(a, b) for a, b in (("Getting there", sp.get("how")), ("Weekend", wl), ("Hours", sp.get("hours")), ("Entry", sp.get("fee"))) if b][:3]
    meta = _m(False, "trip", day, "WEEKEND TRIP", ("WEEKEND", "TRIP"), sp["name"].upper(), pose="a16")
    S = [dict(type="title", say="Hi, it's Red Denva! I found your weekend plan.", min=2.4, **P(0)),
         dict(type="spot", badge=sp.get("area") or "This weekend", name=sp["name"], line=j.get("why"), pose="a16",
              say=f"How about {sp['name']} this weekend? " + _end(j.get("why"), False), **P(0))]
    if rows: S.append(dict(type="agenda", label="PLAN THE TRIP", data=rows, pose="a02", say=_end(j.get("tip"), False) or "Here's the plan!", **P(1)))
    if V: S.append(dict(type="bare", say="Here's what it really looks like.", pose="a16", min=5.0, **V))
    if j.get("aside"): S.append(dict(type="bare", say=f"Red Denva says: {_end(j['aside'], False)}", pose="a11", **P(2)))
    S.append(dict(type="outro", say="Have a fun weekend!", min=3.4, **P(2)))
    return meta, S


def news(d, ko):
    c = d["c"]; day = _day(d, "date"); its = [i for i in (c.get("items") or []) if i.get("head")][:3]
    qs = [["sunrise", "flowers"], ["volunteers", "community"], ["family", "park"]]
    if ko:
        meta = _m(True, "news", day, "좋은 뉴스", ("이번 주", "좋은 뉴스"), "마음 따뜻해지는 소식 3개", pose="a12")
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 이번 주 따뜻한 소식 3개 모아 왔어요!", q=qs[0], min=2.4)]
        for k, it in enumerate(its):
            S.append(dict(type="text", label=f"{k + 1}. {it.get('hero') or ''}".strip(), body=it.get("desc") or it["head"], by=it.get("src"),
                          say=_end(it["head"], True), pose=("a12", "a11", "a04")[k], q=qs[k % 3]))
        S.append(dict(type="outro", say="이번 주도 세상은 따뜻했어요. 따뜻한 주말 되세요!", min=3.6))
        return meta, _news_real(d, S)
    meta = _m(False, "news", day, "GOOD NEWS", ("GOOD", "NEWS"), "3 STORIES TO WARM YOUR WEEK", pose="a12")
    S = [dict(type="title", say="Hi, it's Red Denva! Three good news stories, coming up!", q=qs[0], min=2.4)]
    for k, it in enumerate(its):
        S.append(dict(type="text", label=f"{k + 1}. {it.get('hero') or ''}".strip(), body=it.get("desc") or it["head"], by=it.get("src"),
                      say=_end(it["head"], False), pose=("a12", "a11", "a04")[k], q=qs[k % 3]))
    S.append(dict(type="outro", say="The world was kind this week. Have a warm weekend!", min=3.6))
    return meta, _news_real(d, S)


def _news_real(d, S):
    """형 12/6: 좋은 뉴스도 진짜 — 소식이 일어난 실제 장소 사진(위키미디어 공용)을 배경으로, 작게 출처. 없으면 분위기 영상."""
    import os
    k = 0
    for sc in S:
        if sc["type"] != "text": continue
        p = d.get(f"n{k}"); cr = d.get("credits") or {}; v = cr.get(f"n{k}v_path")
        if v and os.path.exists(v): sc.update(clip=v, cont=False, ss=2.0, fx=.5, credit=cr.get(f"n{k}v") or "Wikimedia Commons"); sc.pop("q", None)  # 실제 장소 영상 먼저
        elif p and os.path.exists(p): sc.update(photo=p, fx=.5, fy=.5, credit=(cr.get(f"n{k}") or "Wikimedia Commons")); sc.pop("q", None)
        k += 1
    return S


def _last(last, rec, idx, ko, q):
    """형 12/9: 맨 앞에 '지난주 동전이 뭐에 걸었고 지수는 실제로 어땠는지' — 베팅 → 실제 등락(숫자·그래프) → 적중/빗나감 도장."""
    up = last.get("call") == "up"; hit = bool(last.get("hit")); r = float(last.get("result") or 0)
    pct = f"{abs(r) * 100:.1f}%"
    if ko:
        say = (f"지난주 동전은 {'오른다' if up else '내린다'}였어요. {idx}는 {pct} {'올랐어요' if r > 0 else '내렸어요'}. "
               + ("딱 맞혔어요!" if hit else "아쉽게 빗나갔어요!"))
    else:
        say = (f"Last week, the coin said {'up' if up else 'down'}. The {idx} {'rose' if r > 0 else 'fell'} {pct}. "
               + ("Nailed it!" if hit else "So close, a miss!"))
    return dict(type="lastweek", up=up, hit=hit, entry=last.get("entry"), exit=last.get("exit"), pct=r * 100, path=last.get("path"),
                idx=idx, rec=rec, say=say, pose="a12" if hit else "a08", q=q, stamp_word=("딱" if ko else "Nailed") if hit else ("빗나갔어요" if ko else "miss"), min=5.0)


def _flip(up, word, say, q):
    """형 12/9: 동전이 실제로 빙글빙글 도는 장면 (shorts_cute.Painter.flip). 던질 때 '핑', 떨어질 때 '쨍'."""
    toss = .55; land = toss + 1.5
    return dict(type="flip", up=up, word=word, say=say, pose="a04", q=q, toss=toss, min=4.4,
                sfx=[(toss, "toss"), (land, "land"), (land + .34, "tink")])


def dart(d, ko):
    c = d["c"]; day = _day(d, "day"); nw, last, rec = c.get("new") or {}, c.get("last"), c.get("rec") or {}
    up = nw.get("call") == "up"; idx = c.get("index_name") or ("코스피" if ko else "Nasdaq"); q = ["dice", "lucky"]
    if ko:
        meta = _m(True, "dart", day, "동전 던지기", ("레드덴바의", "동전 던지기"), f"{c.get('week') or ''}주차  {idx} 오를까 내릴까", pose="a04" if up else "a15")
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 수요일엔 동전 던지기!", q=q, min=2.4)]
        if last: S.append(_last(last, rec, idx, True, q))
        S.append(_flip(up, "오른다!" if up else "내린다!", "동전, 던집니다!", q))
        S.append(dict(type="spot", badge=f"이번 주 {idx}", name="오른다!" if up else "내린다!", line=f"{nw.get('entry', 0):,.2f}에서 출발" if nw.get("entry") else None,
                      say=f"이번 주 {idx}는 {'오른다' if up else '내린다'}! 결과는 다음 주 수요일에!", pose="a04" if up else "a16", q=q))
        S.append(dict(type="outro", say="동전 말은 재미로만 들어요!", min=3.2))
        return meta, S
    meta = _m(False, "dart", day, "COIN FLIP", ("COIN", "FLIP"), f"WEEK {c.get('week') or ''}  ·  {idx.upper()} UP OR DOWN?", pose="a04" if up else "a15")
    S = [dict(type="title", say="Hi, it's Red Denva! Wednesday means coin flip!", q=q, min=2.4)]
    if last: S.append(_last(last, rec, idx, False, q))
    S.append(_flip(up, "UP!" if up else "DOWN!", "Here goes the coin!", q))
    S.append(dict(type="spot", badge=f"THIS WEEK  ·  {idx.upper()}", name="UP!" if up else "DOWN!", line=f"Starting at {nw.get('entry', 0):,.2f}" if nw.get("entry") else None,
                  say=f"The coin says the {idx} goes {'up' if up else 'down'}! Results next Wednesday.", pose="a04" if up else "a16", q=q))
    S.append(dict(type="outro", say="Just for fun, never advice from a coin!", min=3.2))
    return meta, S


def weather(d, ko):
    today = dt.date.today(); day = dt.date(today.year, int(d.get("month") or today.month), int(d.get("day") or today.day))
    wk = d.get("week") or []; td = next((w for w in wk if w.get("today")), {"code": 2, "hi": d.get("hi"), "lo": d.get("lo"), "rain": 0})
    icon, sky = _wx_word(td["code"], ko); w = dict(hi=d.get("hi", td["hi"]), lo=d.get("lo", td["lo"]), rain=td.get("rain", 0), icon=icon, sky=sky, city=d.get("city"), pose=d.get("pose") or "w03")
    nxt = [x for x in wk if not x.get("faded") and not x.get("today")][:4]
    head = (d.get("headline") or "").strip(); alert = d.get("alert")
    if ko:
        meta = _m(True, "weather", day, f"{d.get('city', '서울')} 날씨", ("오늘", f"{d.get('city', '서울')} 날씨"), f"{day.month}월 {day.day}일 {d.get('wd', '')}", pose=w["pose"])
        hi = f"영하 {abs(w['hi'])}도" if w["hi"] < 0 else f"{w['hi']}도"
        S = [dict(type="title", say=f"안녕하세요, 레드덴바예요! 오늘 {d.get('city', '서울')} 날씨!", q=WX_Q.get(icon, ["clouds"]), min=2.4),
             dict(type="wx", data=w, pose=w["pose"], q=WX_Q.get(icon, ["clouds"]), label=f"오늘 {d.get('city', '서울')}", lo=f"최저 {w['lo']}°", rain=f"비 {w['rain']}%",
                  say=f"오늘은 {sky}, 최고 {hi}예요. " + (_end(head, True) if head else ko_wear(w)))]
        if alert: S.append(dict(type="text", label=alert[0], label_bg=(235, 64, 52), body=alert[1] if len(alert) > 1 else alert[0], pose=w["pose"], q=WX_Q.get(icon, ["clouds"]),
                                say=f"{alert[0]}! " + _end((alert[1] if len(alert) > 1 else "").replace(" · ", ", "), True)))
        if nxt: S.append(dict(type="week", data=wk, pose="a05", q=["city sky", "clouds"], say=f"내일은 {_wx_word(nxt[0]['code'], True)[1]}, 최고 {nxt[0]['hi']}도예요. " + ko_wear(dict(w, hi=nxt[0]["hi"], rain=nxt[0].get("rain", 0), icon=_wx_word(nxt[0]["code"], True)[0]))))
        S.append(dict(type="outro", say="오늘도 좋은 하루 보내세요!", min=3.2))
        return meta, S
    meta = _m(False, "weather", day, "LA WEATHER", ("TODAY", "LA WEATHER"), f"{d.get('wd', '')}, {d.get('mon_en', '')} {d.get('day', '')}".upper(), pose=w["pose"])
    S = [dict(type="title", say="Hi, it's Red Denva! Here's today in L.A.", q=WX_Q.get(icon, ["clouds"]) + ["los angeles"], min=2.4),
         dict(type="wx", data=w, pose=w["pose"], q=WX_Q.get(icon, ["clouds"]) + ["los angeles"], label="TODAY IN LA", lo=f"low {w['lo']}°", rain=f"rain {w['rain']}%",
              say=f"{sky}, high of {w['hi']}. " + (_end(head, False) if head else en_wear(w)))]
    rows = [r for r in (d.get("rows") or []) if r and r[1]][:2]
    if alert: S.append(dict(type="text", label=alert[0], label_bg=(235, 64, 52), body=alert[1] if len(alert) > 1 else alert[0], pose=w["pose"], q=["clouds"], say=f"{alert[0]}! Stay safe."))
    if nxt: S.append(dict(type="week", data=wk, pose="a05", q=["palm trees", "los angeles"], say=(_end(rows[-1][1], False) if rows else en_wear(w))))
    S.append(dict(type="outro", say="Have a great day!", min=3.2))
    return meta, S


def animal_doc(d, ko):
    """30초 동물 다큐 (형 12/5: 10시 아기 동물 자리, 쇼츠용으로 빠르게). d = data/animal_docs.json의 동물 하나 + day."""
    day = _day(d, "day"); nm = d["ko"] if ko else d["en"]
    meta = _m(ko, "doc", day, "30초 동물 다큐" if ko else "30-SEC ANIMAL DOC", ("30초 다큐", nm) if ko else ("30-SEC DOC", nm.upper()),
              ("숫자로 보는 " + nm) if ko else f"{nm.upper()} BY THE NUMBERS", pose="a11", mood="cute")
    S = [dict(type="title", say=(f"안녕하세요, 레드덴바예요! 오늘은 30초 {nm} 다큐!" if ko else f"Hi, it's Red Denva! Thirty-second {nm.lower()} documentary, go!"),
              q=d["q"], min=2.2)]
    for k, f in enumerate(d["facts"]):
        S.append(dict(type="spot", badge=(f"사실 {k + 1}" if ko else f"FACT {k + 1}"), name=f["big_ko"] if ko else f["big_en"], line=None,
                      say=f["ko"] if ko else f["en"], pose=("a00", "a12", "a11", "a19")[k % 4], q=f["q"], min=3.0))
    S.append(dict(type="bare", say=d["react_ko"] if ko else d["react_en"], pose="a11", q=d["q"], min=2.6))
    S.append(dict(type="outro", say="오늘도 귀엽게 보내세요!" if ko else "Have a cute day!", q=d["q"], min=2.6))
    return meta, S


# Pixabay에 영상이 넉넉한 아기 동물만 (tools/pixabay_probe.py로 12/5 확인, 15개 이상)
BABY_POOL = [("아기 강아지", "Puppy", ["puppy", "puppies"]), ("아기 고양이", "Kitten", ["kitten", "kittens"]), ("아기 오리", "Duckling", ["ducklings", "duckling"]),
             ("아기 염소", "Baby goat", ["goat kid", "kid goat"]), ("아기 돼지", "Piglet", ["piglet", "piglets"]),
             ("아기 토끼", "Bunny", ["bunny", "baby rabbit"]), ("아기 병아리", "Chick", ["chicks", "chick"]), ("아기 말", "Foal", ["foal"]),
             ("아기 소", "Calf", ["calf", "calves"]), ("아기 사슴", "Fawn", ["fawn"]), ("아기 백조", "Cygnet", ["cygnet"]),
             ("아기 코끼리", "Baby elephant", ["baby elephant"]), ("아기 곰", "Bear cub", ["bear cub"]), ("아기 리트리버", "Golden retriever puppy", ["golden retriever puppy", "puppy"])]


# 끝에 레드덴바 한마디 (형 12/5: 그냥 끝나면 썰렁) — 긍정·귀엽게, 경제 말장난 살짝
BABY_END = {
    "Puppy": ("오늘 귀여움 지수, 상한가예요.", "Cuteness index: limit up."),
    "Kitten": ("이 정도면 귀여움 배당 받은 거예요.", "That was a cuteness dividend."),
    "Duckling": ("줄 서는 실력은 우리보다 낫네요.", "Better at lining up than us."),
    "Baby goat": ("점프력은 성장주예요.", "Pure growth stock energy."),
    "Piglet": ("저금통 말고 진짜 돼지 등장.", "Not a piggy bank. A real piggy."),
    "Bunny": ("오늘 하루도 깡총, 상승 마감 가요.", "Hop on, close higher."),
    "Chick": ("작아도 존재감은 대형주예요.", "Small cap, big presence."),
    "Foal": ("다리 길이는 이미 장기 투자감.", "Those legs are a long-term hold."),
    "Calf": ("음매 한 번에 마음이 녹았어요.", "One moo and I melted."),
    "Fawn": ("오늘 마음의 변동성, 0이에요.", "Volatility today: zero."),
    "Cygnet": ("지금은 회색, 나중엔 백조. 장기 보유각.", "Gray now, swan later. Long hold."),
    "Baby elephant": ("귀여움도 덩치만큼 커요.", "Cuteness, at full scale."),
    "Bear cub": ("이런 곰이면 매일 와도 좋아요.", "The only bear I'm happy to see."),
    "Golden retriever puppy": ("미소가 복리로 불어나요.", "Smiles, compounding daily."),
}
MOOD_END = {"winter": ("따뜻한 차 한 잔 하고 가요.", "Grab something warm."), "spring": ("창문 열고 봄바람 한 모금.", "Open a window. Spring's here."),
            "summer": ("시원한 거 하나 드세요.", "Stay cool out there."), "fall": ("산책하기 딱 좋은 날이에요.", "Perfect day for a walk.")}


def baby_reel(d, ko):
    """형 12/7: 제목은 늘 "오늘의 아기 동물"(US "BABY ANIMAL"), 동물 이름은 아래 작은 글씨.
    오늘의 아기 동물 (형 12/5): 그날 동물 하나(예: 아기 수달)를 여러 컷으로 설명·목소리 없이 쭉, 음악만."""
    import random
    day = _day(d, "day")
    pick = next((p for p in BABY_POOL if d.get("animal") in (p[0], p[1])), None) or random.Random(day.toordinal() * (2 if ko else 3)).choice(BABY_POOL)
    kn, en, q = pick
    meta = _m(ko, "babymix", day, "오늘의 아기 동물" if ko else "BABY ANIMAL", ("오늘의", "아기 동물") if ko else ("BABY", "ANIMAL"),
              kn if ko else en.upper(), pose="a11", mood="cute"); meta.update(nopop=True, need_footage=True, allow={"forest", "village"})
    line = BABY_END.get(en, ("오늘도 귀여움 충전 완료!", "Cuteness recharged!"))[0 if ko else 1]
    if HOOK_FIRST:  # 12/12 시안: 첫 0초부터 제일 귀여운 장면 (제목 카드는 표지 이미지로만), 끝은 첫 장면으로 이어지는 루프
        meta.update(cover_title=True, color=True, ban={"sad", "lonely", "homeless", "stray", "abandoned", "monochrome", "old", "sick", "cage", "shelter"})
        S = [dict(type="hook", say="", q=q, min=2.8)] + [dict(type="bare", say="", q=q, min=3.0) for _ in range(4)]
        S += [dict(type="bare", say=line, q=q, pose="a16", end=True, share=True, min=3.4)]
        return meta, S
    S = [dict(type="title", say="", q=q, min=2.0)] + [dict(type="bare", say="", q=q, min=3.2) for _ in range(7)]
    S += [dict(type="bare", say=line, q=q, pose="a16", end=True, min=3.0), dict(type="outro", say="", q=q, min=1.6)]
    return meta, S


HOOK_FIRST = os.environ.get("BABY_HOOK", "1") == "1"  # 12/12 형 OK 전엔 시안 브랜치에서만


MOOD_Q = {"winter": [["snowfall forest", "snow forest"], ["snowing night", "snow night"], ["snow cabin", "cabin snow"], ["snowy mountains", "snow mountains"],
                      ["snowflakes", "snowing"], ["snowy village", "snow village"], ["winter lake", "frozen lake"], ["campfire snow", "campfire"],
                      ["christmas lights snow", "christmas snow"], ["snowy trees", "snow trees"]],  # 형: 비 말고 눈 많이
          "spring": [["cherry blossom", "blossom"], ["flower field", "flowers"], ["spring rain", "rain"], ["green meadow", "meadow"], ["butterfly", "flowers"], ["picnic", "park"]],
          "summer": [["ocean waves", "beach"], ["summer night", "fireflies"], ["camping lake", "lake"], ["rain forest", "rain"], ["sunset beach", "sunset"], ["stars night sky", "night sky"]],
          "fall": [["autumn leaves", "autumn"], ["autumn forest", "fall"], ["campfire", "bonfire"], ["rain window", "rain"], ["foggy morning", "fog"], ["coffee", "cozy"]]}


def mood_reel(d, ko):
    """주말 감성 영상 (형 12/5, 주말 마감 자리): 계절 장면 4~5초씩, 말·글자 없이 잔잔한 음악."""
    import random
    day = _day(d, "day"); m = day.month
    season = "winter" if m in (12, 1, 2) else "spring" if m in (3, 4, 5) else "summer" if m in (6, 7, 8) else "fall"
    rnd = random.Random(day.toordinal() * (5 if ko else 7)); qs = MOOD_Q[season][:]; rnd.shuffle(qs); qs = qs[:5]
    sub = {"winter": ("눈 내리는 주말", "SNOWY WEEKEND"), "spring": ("꽃 피는 주말", "SPRING THINGS"), "summer": ("여름밤", "SUMMER NIGHTS"),
           "fall": ("가을 산책", "AUTUMN WALK")}[season]
    meta = _m(ko, "mood", day, "주말 감성" if ko else "WEEKEND MOOD", ("주말", "감성") if ko else ("WEEKEND", "MOOD"), sub[0 if ko else 1],
              pose="a18", mood="calm"); meta.update(nopop=True, need_footage=True, allow={"forest", "village"})
    S = [dict(type="title", say="", q=qs[0], min=2.4)] + [dict(type="bare", say="", q=q, min=8.0) for q in qs]  # 형: 4초는 짧음 → 8초
    S += [dict(type="bare", say=MOOD_END[season][0 if ko else 1] + (" 즐거운 주말 되세요." if ko else " Have a lovely weekend."), q=qs[-1], pose="a18", end=True, min=3.5),
          dict(type="outro", say="", q=qs[0], min=1.6)]
    return meta, S


def _pool_pick(name):
    n = (name or "").strip().lower()
    if not n: return None
    return next((p for p in BABY_POOL if n in (p[0].lower(), p[1].lower())), None) or \
        next((p for p in BABY_POOL if p[1].lower() in n or p[0].replace("아기 ", "") in n), None)


def daily_baby(d, ko):
    """매일 10시 (형 12/5 OK): 그날 고른 동물을 여러 컷으로 쭉 + 끝에 레드덴바 한마디. 목록에 없는 동물이면 기존 한 컷 영상."""
    p = _pool_pick((d.get("c") or {}).get("name"))
    if not p: return animal(d, ko, "baby")
    meta, S = baby_reel(dict(d, animal=p[0]), ko)
    v = d.get("video")
    if v and str(v).endswith(".mp4"):  # 그날 고른 영상(사진 카드와 같은 영상)을 첫 컷으로
        fx = ((d.get("c") or {}).get("focus") or [.5, .5])[0]
        if S[0]["type"] == "hook":  # 시안: 첫 장면 = 그날 영상의 가운데쯤(동물이 움직이는 구간), 끝 장면 = 바로 그 앞 구간 → 다시 재생될 때 끊김 없이 이어짐
            import shorts_video as _sv
            try: n = _sv.duration(v)
            except Exception: n = 0
            h0 = round(min(max(0.0, n - S[0]["min"] - 0.3), max(S[-1]["min"], n * 0.35)), 2) if n else 0.0
            S[0] = dict(S[0], clip=v, cont=False, fx=fx, ss=h0)
            m = re.match(r"pbv:(\d+)$", str(d.get("vid_id") or ""))
            if m: meta["used"] = [int(m.group(1))]  # 첫 장면 영상이 뒤 컷에 또 나오지 않게
            if h0 >= S[-1]["min"]: S[-1] = dict(S[-1], clip=v, cont=False, fx=fx, ss=round(h0 - S[-1]["min"], 2), loop_to=h0)
        else:
            S[1] = dict(S[1], clip=v, cont=False, fx=fx, min=4.0)
    return meta, S


def dessert(d, ko, kind="dessert"):
    """오늘의 디저트 (형 12/6, 사모님 요청): 레드덴바가 디저트 하나 추천 + 실제 베이킹 영상 위에 재료·4단계. 끝 = 레시피 카드 화면 가득.
    d = data/desserts.json의 디저트 하나 + day. 목소리는 천천히 (형: 요즘 시안 말이 빠름)."""
    day = _day(d, "day"); L = "ko" if ko else "en"; nm = d[L]
    dish = kind == "dish"
    meta = _m(ko, kind, day, ("오늘의 요리" if ko else "WHAT'S FOR DINNER?") if dish else ("오늘의 디저트" if ko else "TODAY'S DESSERT"),
              (("오늘의", "요리") if ko else ("WHAT'S FOR", "DINNER?")) if dish else (("오늘의", "디저트") if ko else ("TODAY'S", "DESSERT")),
              nm if ko else nm.upper(), pose="a11", mood="calm")
    meta.update(nopop=True, allow={"village", "forest"}, ban={"pizza", "sauce", "tomato", "tomatoes", "cheese", "meat", "sausage", "dj", "music", "audio", "sound", "concrete", "cement", "paint", "clay", "pottery", "smoking", "beer", "wine", "alcohol", "juice", "smoothie", "soup", "blender", "orange", "drink", "cocktail", "iphone", "laptop", "computer", "macbook", "phone", "smartphone", "tablet", "easter", "fireplace", "fire", "flame", "flames", "candle", "candles", "mountain", "mountains", "landscape", "waterfall", "river", "sea", "ocean", "lake", "bird", "birds", "swan", "sky", "cloud", "clouds", "snow", "nature", "farm", "chicken", "hen", "wedding", "bride", "groom", "ice", "wok", "noodles", "noodle", "vegetables", "vegetable", "onion", "onions", "salad", "rice", "fish", "steak", "burger", "fries"},
                need={"baking", "bake", "baked", "bakery", "food", "dessert", "kitchen", "cooking", "cook", "pastry", "sweet", "sweets", "cake", "cookies", "cookie", "bread", "dough", "breakfast", "recipe", "homemade", "delicious", "chocolate", "pancakes", "pancake", "cheesecake", "cupcake", "muffins", "pie", "biscuits", "gingerbread", "fruit", "strawberries", "blueberries"})
    S = [dict(type="title", say="", q=d["q_hero"], min=1.0),
         dict(type="spot", badge="오늘의 추천" if ko else "Today's pick", name=nm, line=d["info_" + L], pose="a05", q=d["q_hero"], min=4.0,
              say=(f"오늘의 {'요리' if dish else '디저트'}는 {josa(nm, '이에요', '예요')}! " if ko else (f"What's for dinner? {nm}! " if dish else f"Today's dessert: {nm.lower()}! ")) + d["why_" + L]),
         dict(type="text", label="재료" if ko else "INGREDIENTS", body=", ".join(d["ing_" + L]), pose="a19", q=d["q_ing"], say=d["ing_say_" + L], min=4.0)]
    poses = ["a12", "a11", "a00", "a12"]
    for k, st in enumerate(d["steps"]):
        sc = dict(type="text", label=st["lab_" + L], body=st[L], pose=poses[k % 4], q=st["q"], say=st["say_" + L], min=3.6, label_bg=ORANGE_T)
        if not ko and st.get("speak_en"): sc["speak"] = st["speak_en"]
        S.append(sc)
    S += [dict(type="bare", say=d["end_" + L], q=d["q_hero"], pose="a16", end=True, min=3.0),
          dict(type="outro", say="", q=d["q_hero"], min=4.0)]
    return meta, S


ORANGE_T = (238, 106, 40)


DISH_NEED = {"food", "cooking", "cook", "cooked", "kitchen", "recipe", "meal", "dish", "dinner", "lunch", "cuisine", "chef", "homemade", "delicious", "tasty",
             "pasta", "spaghetti", "steak", "beef", "meat", "pork", "chicken", "pizza", "burger", "hamburger", "cheeseburger", "salmon", "shrimp", "seafood",
             "curry", "rice", "noodle", "noodles", "ramen", "kimchi", "stew", "soup", "grill", "grilling", "grilled", "barbecue", "bbq", "frying", "fried", "fry",
             "skillet", "wok", "garlic", "onion", "egg", "eggs", "butter", "cheese", "dough", "tofu", "sauce", "oven", "pepperoni", "mozzarella", "fillet", "broth"}
DISH_BAN = {"ai", "generated", "anime", "lofi", "cartoon", "animation", "illustration", "aquarium", "tank", "underwater", "diving", "fishing", "fisherman", "boat", "ship",
            "sea", "ocean", "river", "lake", "beach", "farm", "hen", "rooster", "chick", "chicks", "poultry", "cow", "cows", "cattle", "pig", "pigs", "piglet", "sheep",
            "goat", "bird", "birds", "flamingo", "pet", "dog", "cat", "slaughter", "butcher", "carcass", "halloween", "pumpkin", "easter", "candle", "candles",
            "smoking", "cigarette", "beer", "wine", "alcohol", "cocktail", "whiskey", "martial", "kickboxing", "boxing", "muay", "forest", "fog", "mist", "mountain",
            "landscape", "sky", "drone", "aerial", "dubai", "skyline", "street", "vendor", "crowd", "festival", "father", "feeding", "baby", "child", "kid", "mukbang",
            "fireplace", "bonfire", "campfire", "wildfire", "axe", "log", "wood", "firewood", "garden", "harvest", "harvesting", "field", "plant", "tree", "flower",
            "lotus", "lily", "cake", "dessert", "cookie", "cookies", "candy", "ice", "iphone", "phone", "laptop", "computer", "tablet", "dj", "music",
            "woman", "girl", "dress", "model", "fashion", "portrait", "blender", "smoothie", "package", "packaging", "packaged", "supermarket", "grocery", "shop", "store"}


def dish(d, ko):
    """오늘의 요리 (형 12/14, 디저트 반응이 좋아서): 디저트와 같은 틀. 한국판 = 한국인이 좋아하는 음식, 미국판 = 미국인이 좋아하는 음식.
    실제 요리 영상(Pixabay) 위에 재료·4단계, 끝 = 레시피 카드 화면 가득. d = data/dishes.json의 요리 하나 + day."""
    meta, S = dessert(d, ko, kind="dish")
    meta.update(ban=DISH_BAN, need=DISH_NEED)
    return meta, S




AI_NEED = {"technology", "tech", "computer", "laptop", "smartphone", "phone", "mobile", "tablet", "office", "working", "work", "business", "typing", "keyboard", "app",
           "internet", "digital", "online", "screen", "headphones", "earphones", "travel", "airport", "people", "student", "study", "home", "car", "driving", "shopping",
           "doctor", "school", "communication", "conversation", "meeting", "coffee", "data", "server", "code", "coding", "programming", "camera", "glasses", "speaker", "device", "gadget", "watch"}
AI_BAN = {"robot", "robots", "android", "cyborg", "hacker", "hacking", "virus", "crime", "bitcoin", "crypto", "cryptocurrency", "stock", "trading", "chart", "money",
          "war", "military", "gun", "horror", "skull", "game", "gaming", "casino", "halloween", "woman", "girl", "model", "fashion", "sexy", "bikini", "beer", "wine",
          "beach", "sand", "feet", "barefoot", "sunset", "sunrise", "autumn", "leaves", "rain", "nature", "landscape", "sea", "ocean", "futuristic", "hologram"}


def ai(d, ko):
    """오늘의 AI 지식 / TODAY IN AI (형 12/17, 광고 X 중립적 지식): 주제 → 오늘의 소식 → 알아두기 3 → 어떻게 되는 걸까(원리) → 알아둘 점 → 레드덴바 한마디 → 한 장 정리.
    d = ai_news.py가 원문 사실로 정리한 내용 + day. 배경 = 장면에 맞는 실제 스톡 영상(사람·폰·노트북 등, 로봇·홀로그램 X)."""
    day = _day(d, "day"); q = [list(x) if isinstance(x, list) else [x] for x in (d.get("q") or [])] + [[]] * 4
    fb = [["smartphone"], ["typing laptop", "laptop"], ["conversation", "coffee laptop"], ["smartphone hand", "phone"]]
    q = [(q[i] or []) + fb[i] for i in range(4)]
    nums = ("①", "②", "③") if ko else ("1.", "2.", "3.")
    pts = "\n".join(f"{n} {p}" for n, p in zip(nums, d["points"][:3]))
    if ko:
        meta = _m(True, "ai", day, "오늘의 AI 지식", ("오늘의", "AI 지식"), d["hook"], pose="a03", mood="light")
        L = ("오늘의 소식", "알아두기", "어떻게 되는 걸까?", "알아둘 점")
    else:
        meta = _m(False, "ai", day, "TODAY IN AI", ("TODAY", "IN AI"), d["hook"].upper(), pose="a03", mood="light")
        L = ("TODAY'S NEWS", "KEY FACTS", "HOW DOES IT WORK?", "GOOD TO KNOW")
    S = [dict(type="title", say="", q=q[0], min=1.0),
         dict(type="spot", badge=d.get("topic") or ("오늘의 AI 지식" if ko else "TODAY IN AI"), name=d["hook"], line=d.get("hook2") or "", pose="a03", q=q[0], say=d["say_hook"], min=3.4),
         dict(type="text", label=L[0], body=d["what"], cap=d.get("cap_what"), by=d.get("src"), pose="a14", q=q[1], say=d["say_what"], min=4.0),
         dict(type="text", label=L[1], body=pts, pose="a12", q=q[1], say=d["say_points"], min=4.0),
         dict(type="text", label=L[2], body=d["know"], cap=d.get("cap_know"), pose="a08", q=q[2], say=d["say_know"], min=4.0, label_bg=ORANGE_T),
         dict(type="text", label=L[3], body=d["note"], cap=d.get("cap_note"), pose="a19", q=q[3], say=d["say_note"], min=4.0),
         dict(type="bare", say=_end(d["end"], ko), q=q[3], pose="a16", end=True, min=2.6),
         dict(type="outro", say="", q=q[0], min=4.5)]
    meta.update(allow={"phone", "screen", "laptop", "computer", "smartphone", "tablet"}, ban=AI_BAN, need=AI_NEED)
    return meta, S


def explainer(d, ko, kind):
    """형 12/20: 화요일 '바뀌는 법과 세금' / 수요일 '피부 좋아지는 상식' — 오늘의 AI 지식과 같은 순서, 날짜·요일 없이.
    표지 → 주제 → 무엇 → 핵심 3 → 쉽게(비유) → 알아둘 점 → 레드덴바 한마디 → 한 장 정리. d = law.py/skin.py가 만든 내용 + _labels."""
    L = d.get("_labels") or {}; day = _day(d, "day")
    q = [list(x) if isinstance(x, list) else [x] for x in (d.get("q") or [])] + [[]] * 4
    fb0 = L.get("fallback_q") or ["coffee", "window light"]
    fb = [[fb0[0]], [fb0[1 % len(fb0)]], [fb0[2 % len(fb0)]], [fb0[0]]]
    q = [(q[i] or []) + fb[i] for i in range(4)]
    st = list(L.get("sticker") or ("a11", "a12", "a19", "a08", "a16"))
    nums = ("①", "②", "③") if ko else ("1.", "2.", "3.")
    pts = "\n".join(f"{n} {p}" for n, p in zip(nums, d["points"][:3]))
    t1, t2 = L.get("title") or (("오늘의", "상식") if ko else ("DAILY", "TIP"))
    meta = _m(ko, kind, day, L.get("series") or kind, (t1, t2), d["hook"] if ko else d["hook"].upper(), pose=st[0], mood="light")
    S = [dict(type="title", say=L.get("hello", ""), q=q[0], min=2.2),
         dict(type="spot", badge=d.get("topic") or L.get("series"), name=d["hook"], line=d.get("hook2") or "", pose=st[0], q=q[0], say=d["say_hook"], min=3.4),
         dict(type="text", label=L.get("what"), body=d["what"], cap=d.get("cap_what"), pose=st[1], q=q[1], say=d["say_what"], min=4.0),
         dict(type="text", label=L.get("points"), body=pts, pose="a12", q=q[1], say=d["say_points"], min=4.0),
         dict(type="text", label=L.get("know"), body=d["know"], cap=d.get("cap_know"), pose=st[2], q=q[2], say=d["say_know"], min=4.0, label_bg=ORANGE_T),
         dict(type="text", label=L.get("note"), body=d["note"], cap=d.get("cap_note"), by=f"{L.get('src', '')}: {d.get('src', '')}".strip(": "), pose=st[3], q=q[3], say=d["say_note"], min=4.0),
         dict(type="bare", say=_end(d["end"], ko) + " " + L.get("bye", ""), q=q[3], pose="a16", end=True, min=3.0),
         dict(type="outro", say="", q=q[0], min=4.5)]
    import explainer as _ex; meta.update(ban=_ex.BAN)  # 레드판다·불상·병원 장면 X (12/20 시안)
    return meta, S


CITY_WORDS = {"tokyo", "kyoto", "osaka", "paris", "london", "rome", "venice", "barcelona", "prague", "lisbon", "dubai", "singapore", "bangkok", "sydney",
              "istanbul", "amsterdam", "budapest", "taipei", "seoul", "busan", "shanghai", "beijing", "toronto", "vancouver", "chicago", "seattle", "miami",
              "boston", "denver", "portland", "austin", "nashville", "vegas", "honolulu", "hawaii", "york", "francisco", "diego", "angeles", "washington", "hong", "kong"}


def _other_cities(d):
    """다른 도시 이름이 태그에 있는 영상은 빼기 (교토 편에 도쿄 아사쿠사 영상이 나오던 문제). 이 도시 검색어에 든 단어는 허용."""
    mine = {w for q in d["q_hero"] + [x for s in d["spots"] for x in s["q"]] + d["q_know"] + d["q_end"] for w in q.replace("px:", "").split() if not q.startswith("pb:")}
    return CITY_WORDS - mine


def city(d, ko):
    """오늘의 도시 (형 12/6): 한국판 = 세계 도시, 미국판 = 미국 도시. 실제 도시 영상(Pixabay·Pexels) 위에
    명소 3곳 + 알고 가요. 레드덴바·글은 작게(영상이 주인공). 끝 = 도시 카드 화면 가득. d = data/cities.json 도시 하나 + day."""
    day = _day(d, "day"); L = "ko" if ko else "en"; nm = d["name_" + L]
    meta = _m(ko, "city", day, "오늘의 도시" if ko else "CITY OF THE DAY", ("오늘의", "도시") if ko else ("CITY OF", "THE DAY"),
              nm if ko else nm.upper(), pose="a16", mood="calm")
    meta.update(nopop=True, pexels=True, allow={"palace", "village", "forest", "world"},
                ban={"ai", "generated", "horror", "military", "army", "helicopter", "police", "protest", "accident", "fire", "smoke", "crash", "burnout",
                     "graveyard", "cemetery", "covid", "mask", "homeless", "war", "flag", "money", "banknote", "dice", "casino", "real", "estate",
                     "container", "containers", "cargo", "freight", "shipping"} | set(d.get("ban") or ()) | _other_cities(d))
    S = [dict(type="title", say="", q=d["q_hero"], min=1.0),
         dict(type="spot", badge=d["where_" + L], name=nm, line=d["line_" + L], pose="a16", q=d["q_hero"], min=4.2,
              say=(f"오늘의 도시는 {josa(nm, '이에요', '예요')}! " if ko else f"Today's city: {nm}! ") + d["say_" + L])]
    poses = ["a12", "a00", "a11"]
    city_q = lambda q: q + [x for x in d["q_hero"] if x not in q]  # 명소 영상이 없으면 그 도시 영상으로 (다른 도시·엉뚱한 영상 X)
    for k, sp in enumerate(d["spots"]):
        S.append(dict(type="text", label=f"{k + 1}  {sp['name_' + L]}", body=sp[L], pose=poses[k % 3], q=city_q(sp["q"]), say=sp["say_" + L], min=4.6, label_bg=ORANGE_T))
    S.append(dict(type="agenda", label="알고 가요" if ko else "GOOD TO KNOW", data=[tuple(r) for r in d["know_" + L]], pose="a02", q=city_q(d["q_know"]),
                  say=d["know_say_" + L], min=4.6))
    S += [dict(type="bare", say=d["end_" + L], q=city_q(d["q_end"]), pose="a16", end=True, min=3.4),
          dict(type="outro", say="", q=d["q_hero"], min=4.0)]
    return meta, S


def yesno(d, ko=False):
    """YES OR NO? 한·미. 월 = 질문, 금 = 정답. 데이터가 답한다 (레드덴바는 예측 안 함)."""
    c = d["c"]; day = _day(d, "day"); ask = c["mode"] == "ask"; q = c.get("q") or ["question"]; R = "kr" if ko else "us"
    import yesno as Y
    t = Y.TOPIC[R][c["topic"]]; yes = c.get("yes"); nwet = len(c.get("wet") or []); mm = t["unit"] == "mm"
    sub = (("이번 주 질문  ·  " if ask else "금요일 정답  ·  ") + t["name"]) if ko else (("THIS WEEK  ·  " if ask else "FRIDAY ANSWER  ·  ") + t["name"].upper())
    meta = _m(ko, "yesno", day, "YES OR NO?", ("YES", "OR NO?"), sub, pose="a04" if ask else ("a12" if yes else "a11"))
    yn = ("예스" if yes else "노") if ko else ("YES" if yes else "NO")
    if c.get("rain"):
        big = f"{c['v0']}%" if ask else ((f"{c['v1']:.1f}mm" if mm else f'{c["v1"]:.2f}"') if yes else ("0mm" if mm else '0.00"'))
        if ko:
            say_now = f"예보로는 확률이 최고 {c['v0']}%예요. 흠!"
            say_ans = f"{nwet}일 동안 왔어요. 정답은 예스!" if yes else "한 방울도 안 왔어요. 정답은 노!"
            lab_now, lab_ans = "비·눈 확률  ·  월~일", "강수량  ·  월~금"
        else:
            say_now = f"The forecast says up to {c['v0']} percent. Hmm!"
            say_ans = (f"Rain on {nwet} day{'s' if nwet > 1 else ''}. That's a YES!" if yes else "Not a single drop. That's a NO!")
            lab_now, lab_ans = "RAIN CHANCE  ·  MON-SUN", "RAIN  ·  MON-FRI"
    else:
        big = c["v0_txt"] if ask else c["v1_txt"]; v0, T = Y.say_num(t, c["v0"], ko), Y.say_num(t, c["T"], ko)
        v1 = Y.say_num(t, c["v1"], ko) if "v1" in c else ""
        if ko:
            say_now = f"최고치는 {T}. 지금은 {v0}예요." if c.get("record") else f"지금은 {v0}. 주황 선이 {T}예요."
            say_ans = f"금요일 {v1}. 정답은 {yn}!"
            lab_now, lab_ans = f"{t['name']}  ·  3개월", f"{t['name']}  ·  이번 주"
        else:
            say_now = f"The record is {T}. Right now, {v0}." if c.get("record") else f"Right now it's {v0}. The orange line is {T}."
            say_ans = f"On Friday: {v1}. That's a {yn}!"
            lab_now = f"{t['name'].upper()}  ·  3 MONTHS"; lab_ans = f"{t['name'].upper()}  ·  THIS WEEK"
    end = Y.lines(R, t, c)[0 if yes else 1]
    S = [dict(type="title", q=q, min=1.0)]
    if ask:
        S.append(dict(type="ask", label="이번 주 질문" if ko else "THIS WEEK'S QUESTION", body=c["text"], say=("이번 주 질문! " if ko else "This week's question: ") + c["speak"], pose="a05", q=q))
        S.append(dict(type="graph", label=lab_now, big=big, data=c, say=say_now, pose="a08", q=q, min=3.2))
        S.append(dict(type="vote", label="정답은 금요일에" if ko else "ANSWER ON FRIDAY", say="예스일까요, 노일까요? 금요일에 데이터가 답해요!" if ko else "Yes or no? The data answers on Friday!",
                      pose="a04", q=q, min=3.0))
        S.append(dict(type="outro", say="즐거운 월요일 보내세요!" if ko else "Happy Monday!", min=3.0))
    else:
        S.append(dict(type="ask", label="월요일 질문" if ko else "MONDAY'S QUESTION", label_bg=NAVY_T, body=c["text"], say=("월요일 질문! " if ko else "Monday's question: ") + c["speak"], pose="a05", q=q))
        S.append(dict(type="reveal", label=lab_ans, big=big, data=c, say=say_ans, pose="a12" if yes else "a11", q=q, min=3.6, stamp_at=2.2))
        S.append(dict(type="outro", say=end + (" 즐거운 주말 되세요!" if ko else " Have a great weekend!"), end=True, min=3.4))
    return meta, S


def _eok(v):
    """억원 → 말하기 좋은 금액 (1조 넘으면 조)."""
    a = abs(v); return f"{a / 10000:.1f}조 원" if a >= 10000 else f"{a:,.0f}억 원"


def deriv_kr(d):
    """목요일 파생 브리핑 (12/10: 마지막까지 옛 릴스였던 시리즈 → 레드덴바 진행). 숫자는 카드와 같은 것만."""
    day = day_of(d); fut, spot = d.get("fut"), d.get("spot"); xm, nm = d.get("xm", ""), d.get("nm", "")
    meta = dict(ko=True, day=day, kind="deriv", series="목요일 파생 브리핑", handle="@reddenva.kr", title=("목요일", "파생 브리핑"),
                sub=f"{d['asof']} 마감 기준  코스피200 선물", key=("K200 선물", fut["pct"]) if fut else None, pose="a03", follow="@reddenva.kr", mood="light")
    S = [dict(type="title", say="", pose="a05", q=["seoul skyline", "seoul city"], min=1.0)]
    if fut and spot:
        p = fut["pct"]
        tail = " 오늘 기분 최고!" if p >= 1 else " 차곡차곡 좋아요!" if p > .05 else " 평화로운 하루!" if p > -.05 else " 숨 한번 크게 쉬고요!" if p > -1 else " 괜찮아요, 따뜻한 차 한잔!"
        say = f"코스피200 선물은 {fut['last']:.2f}, {p1(p)}% {ko_verb(p)}. 현물은 {p1(spot['pct'])}% {ko_verb(spot['pct'])}.{tail}"
        S.append(dict(type="duo", data=[("K200 선물", fut), ("K200 현물", spot)], say=say,
                      pose="a04" if p >= 1 else "a12" if p > 0 else "a05" if p > -1 else "a15", q=["seoul night", "seoul city"]))
    cum = d.get("cum") or {}
    if cum and all(cum.get(k) for k in ("frn", "ins", "ind")):
        who = {"frn": "외국인", "ins": "기관", "ind": "개인"}; c = {k: cum[k][-1] for k in who}
        buy, sell = max(c, key=c.get), min(c, key=c.get)
        say = f"{xm} 만기 이후 선물은 {josa(who[buy], '이', '가')} {_eok(c[buy])} 순매수, {josa(who[sell], '은', '는')} {_eok(c[sell])} 순매도했어요."
        S.append(dict(type="flows", label=f"{xm} 만기 이후 누적 순매수 · 억원",
                      data=[(who[k], cum[k], col, f"{cum[k][-1]:+,.0f}억") for k, col in (("frn", (240, 160, 75)), ("ins", (63, 199, 176)), ("ind", (169, 139, 255)))],
                      say=say, pose="a08", q=["skyscrapers", "office building"]))
    rows, parts = [], []
    b = d.get("basis")
    if b: rows.append(("베이시스", f"{b[0]:+.2f} ({'콘탱고' if b[0] > 0 else '백워데이션' if b[0] < 0 else '보합'})", None)); parts.append(f"베이시스는 {b[0]:+.2f}.")
    v = d.get("vix")
    if v: rows.append(("VIX", f"{v[0]:.2f} ({v[0] - v[1]:+.2f})", v[0] - v[1])); parts.append(f"VIX는 {v[0]:.1f}.")
    k = d.get("ktb")
    if k: rows.append(("국고채 10년", f"{k[0]:.3f}% ({(k[0] - k[1]) * 100:+.1f}bp)", (k[0] - k[1]) * 100)); parts.append(f"국고채 10년은 {k[0]:.2f}%.")
    groups = [("이번 주 숫자", rows)] if rows else []
    bd = d.get("bd")
    if isinstance(bd, int):
        groups.append((f"{nm} 만기", [("동시만기" if nm in ("3월", "6월", "9월", "12월") else "만기", "오늘!" if bd == 0 else f"D-{bd} 거래일", None)]))
        parts.append(f"오늘은 {nm} 만기 날이에요!" if bd == 0 else f"{nm} 만기까지 {bd}거래일 남았어요.")
    cr = d.get("credit")
    if cr:  # 형 12/3: 거래소 → 기사 → 둘 다 없으면 이 칸만 보류
        groups.append((f"신용잔고 · {cr[0]}", [("코스피", f"{cr[1]:.2f}조", None), ("코스닥", f"{cr[2]:.2f}조", None)]))
    if groups: S.append(dict(type="board", data=groups, say=" ".join(parts), pose="a03", q=["city night", "skyscrapers"]))
    cards = d.get("cards") or []
    if len(cards) > 1: S.append(dict(type="outro", card=cards[0], say="", min=3.5))
    S.append(dict(type="outro", card=cards[-1] if cards else None, say="오늘도 차분하게, 좋은 하루 보내세요!", min=4.5))
    return meta, S


def deriv_us(d):
    day = day_of(d); fut, spot = d.get("fut"), d.get("spot"); xm, nm = d.get("xm", ""), d.get("nm", "")
    meta = dict(ko=False, day=day, kind="deriv", series="THURSDAY DERIVATIVES", handle="@reddenva.us", title=("THURSDAY", "DERIVATIVES"),
                sub=f"As of {d['asof']}  E-mini S&P 500", key=("ES FUTURES", fut["pct"]) if fut else None, pose="a03", follow="@reddenva.us", mood="light")
    S = [dict(type="title", say="", pose="a05", q=["manhattan skyline", "new york skyline"], min=1.0)]
    if fut and spot:
        p = fut["pct"]; v = "rose" if p > .05 else "slipped" if p < -.05 else "held flat"
        tail = " Great mood today!" if p >= 1 else " Nice and steady." if p > .05 else " A calm day." if p > -.05 else " Deep breath, all good." if p > -1 else " Time for a warm cup of tea."
        S.append(dict(type="duo", data=[("ES FUTURES", fut), ("S&P 500", spot)], say=f"S&P 500 futures {v} {p1(p)} percent to {fut['last']:,.0f}.{tail}",
                      pose="a04" if p >= 1 else "a12" if p > 0 else "a05" if p > -1 else "a15", q=["manhattan night", "wall street"]))
    net = d.get("net") or {}
    if net and all(len(net.get(k) or []) > 1 for k in ("lev", "am", "dl")):
        nm_ = {"lev": "Hedge funds", "am": "Asset managers", "dl": "Dealers"}; ch = {k: [x - net[k][0] for x in net[k]] for k in nm_}
        buy, sell = max(ch, key=lambda k: ch[k][-1]), min(ch, key=lambda k: ch[k][-1])
        say = f"Since the {xm} expiry, {nm_[buy].lower()} added {abs(ch[buy][-1]):,} contracts and {nm_[sell].lower()} cut {abs(ch[sell][-1]):,}."
        S.append(dict(type="flows", label=f"Since the {xm} expiry · net contracts",
                      data=[(nm_[k], ch[k], col, f"{ch[k][-1]:+,}") for k, col in (("lev", (63, 199, 176)), ("am", (240, 160, 75)), ("dl", (169, 139, 255)))],
                      say=say, pose="a08", q=["skyscrapers", "office building"]))
    rows, parts = [], []
    b = d.get("basis")
    if b: rows.append(("Basis", f"{b[0]:+.2f} ({'contango' if b[0] > 0 else 'backwardation' if b[0] < 0 else 'flat'})", None))
    v = d.get("vix")
    if v: rows.append(("VIX", f"{v[0]:.2f} ({v[0] - v[1]:+.2f})", v[0] - v[1])); parts.append(f"VIX is at {v[0]:.1f}.")
    t = d.get("ten")
    if t: rows.append(("US 10Y", f"{t[0]:.2f}% ({(t[0] - t[1]) * 100:+.0f}bp)", (t[0] - t[1]) * 100)); parts.append(f"The ten-year yield is {t[0]:.2f} percent.")
    groups = [("This week's numbers", rows)] if rows else []
    m = d.get("margin")
    if m: groups.append((f"Margin debt · {m[2]}", [("FINRA debit balances", f"${m[0]:.2f}T ({m[1]:+.1f}%)", m[1])]))
    bd = d.get("bd")
    if isinstance(bd, int):
        groups.append((f"{nm} expiry", [("Quad witching", "Today!" if bd == 0 else f"D-{bd} trading days", None)]))
        parts.append(f"And today is {nm} expiry day!" if bd == 0 else f"{nm} expiry is {bd} trading day{'s' if bd > 1 else ''} away.")
    if groups: S.append(dict(type="board", data=groups, say=" ".join(parts), pose="a03", q=["city night", "skyscrapers"]))
    cards = d.get("cards") or []
    if len(cards) > 1: S.append(dict(type="outro", card=cards[0], say="", min=3.5))
    S.append(dict(type="outro", card=cards[-1] if cards else None, say="Have a calm, happy day!", min=4.0))
    return meta, S


PICK_NEED = {"kitchen": {"kitchen", "cooking", "cook", "food", "chef", "recipe", "meal", "dinner", "breakfast", "homemade", "vegetables", "vegetable", "onion", "garlic",
                         "pan", "pot", "egg", "eggs", "potato", "potatoes", "baking", "bake", "muffins", "cupcake", "spices", "oil", "fryer", "container", "table", "kitchenware"},
             "living": {"home", "house", "room", "living", "interior", "cleaning", "clean", "laundry", "bathroom", "bedroom", "sofa", "couch", "cozy", "apartment", "towel",
                        "towels", "closet", "wardrobe", "clothes", "organize", "storage", "window", "light", "lamp", "blanket", "bed", "dust", "vacuum", "floor", "mop", "desk", "hallway"}}
PICK_NEED["gadget"] = PICK_NEED["kitchen"] | PICK_NEED["living"] | {"coffee", "sandwich", "waffle", "grill", "dinner", "party", "celebration", "bedroom", "family"}   # 형 12/26 아이디어 가전
PICK_BAN = {"woman", "girl", "model", "fashion", "sexy", "bikini", "beer", "wine", "alcohol", "smoking", "cigarette", "money", "coin", "cash", "halloween", "horror",
            "fire", "flame", "candle", "candles", "fireplace", "blood", "knife", "meat", "butcher", "phone", "iphone", "laptop", "computer", "screen", "logo", "text"}


def pick(d, ko):
    """덴바 픽템 (형 12/25, 16시 주방·19시 리빙). 형 12/26 "덴바팁은 중요하지않지 저 제품이 뭐가 특징이고 뭐가 달라서 좋은지를 알려줘야지":
    대표 사진 → 특징 3개(사진 위 + 큰 한마디 주황 밑줄) → 보통은 vs 이건 → 프로필 안내. 특징은 상세페이지 사실을 우리 말로, 사진은 쿠팡 대표 1장.
    링크·가격은 영상에 없음. d = data/picks-kr.json 제품 하나 + slot, day, photo."""
    day = _day(d, "day"); slot = d["slot"]; sk = {"kitchen": "주방", "living": "리빙", "gadget": "아이디어 가전"}[slot]
    meta = _m(True, "pick", day, f"덴바 픽템 · {sk}", ("덴바 픽템", sk), d["name"], pose="a05", mood="light")
    meta.update(nopop=True, need=PICK_NEED[slot], ban=PICK_BAN, no_cue=True, cover_photo=d["photo"])   # 형 12/27: 첫 화면 = 제품 사진 + 질문   # 끝말은 아래 outro가 프로필 안내를 직접 함
    q = d.get("q") or (["kitchen", "cooking"] if slot == "kitchen" else ["cozy home", "living room"])
    S = [dict(type="title", say="", q=q, min=2.0),
         dict(type="bookcover", cover=d["photo"], badge=d["name"], credit="이미지: 쿠팡", q=q, pose="a05", min=3.6,
              say=f"오늘의 덴바 픽템은 {josa(d['name'], '이에요', '예요')}! {d['why']}{josa(d['why'], '이에요', '예요')}.")]
    poses = ["a19", "a12", "a08"]
    for k, f in enumerate(d["feats"][:3]):   # f = [큰 한마디, 설명, 그림, 쓰는 장면 검색어] (형 12/26 "1·2 넣어")
        cap, line = f[0], f[1]; icon = f[2] if len(f) > 2 else "check"; sq = [f[3]] if len(f) > 3 and f[3] else []
        S.append(dict(type="feat", label=f"특징 {k + 1}", cap=cap, line=line, pimg=d["photo"], icon=icon, q=sq + q[(k + 1) % len(q):] + q[:(k + 1) % len(q)],
                      pose=poses[k], min=3.2, say=_end(line, False)))
    base, this = d["vs"]
    S.append(dict(type="vs", label="뭐가 달라서 좋을까", base_lab="보통은", base=base, this_lab="이건", this=this, pimg=d["photo"], q=q, pose="a05", min=4.4,
                  say=f"{_end(base, False)} {_end(this, False)}"))
    S.append(dict(type="outro", say="제품 정보는 프로필 링크, 덴바 픽템에 있어요.", q=q, min=4.0))
    return meta, S


def story(d, ko):
    """형 12/26: 형이 스레드에 쓴 글을 레드덴바 목소리 릴스로 (data/story-kr.json, 한 번만). 장면마다 큰 한마디 + 무료 실제 영상."""
    day = _day(d, "day"); meta = _m(ko, "story", day, d.get("title") or "레드덴바 이야기", tuple(d.get("sub") or ("레드덴바", "이야기")), d.get("title") or "", pose="a05", mood="light")
    meta.update(nopop=True)
    sc = d["scenes"]; q0 = sc[0]["q"]
    S = [dict(type="title", say="", q=q0, min=2.0)]
    for x in sc:
        S.append(dict(type="text", label=x["label"], label_bg=ORANGE_T, cap=x["cap"], body=x["say"], q=x["q"], pose=x.get("pose", "a05"), min=3.4, say=x["say"]))
    S.append(dict(type="outro", say=d.get("outro") or ("고마워요. 앞으로도 재밌는 하루 같이 해요." if ko else "Thanks for watching. Let's have a fun day together."), q=sc[-1]["q"], min=3.6))
    return meta, S


NAVY_T = (28, 38, 66)


HOBBY = {"baby": daily_baby, "puppy": lambda d, ko: animal(d, ko, "puppy"), "facts": lambda d, ko: animal(d, ko, "facts"),
         "doc": animal_doc, "babymix": baby_reel, "mood": mood_reel, "netflix": netflix, "books": books, "trip": trip, "news": news, "dart": dart, "weather": weather, "yesno": yesno, "dessert": dessert, "dish": dish, "city": city, "ai": ai, "pick": pick, "story": story,
         "law": lambda d, ko: explainer(d, ko, "law"), "skin": lambda d, ko: explainer(d, ko, "skin")}
KINDS |= set(HOBBY)


BUILD = {("us", "wrap"): lambda d: wrap(d, False), ("kr", "wrap"): lambda d: wrap(d, True), ("us", "ahead"): lambda d: ahead(d, False), ("kr", "ahead"): lambda d: ahead(d, True),
("us", "close"): us_close, ("us", "morning"): us_morning, ("kr", "close"): kr_close, ("kr", "morning"): kr_morning, ("kr", "deriv"): deriv_kr, ("us", "deriv"): deriv_us}


def _scene_texts(kind, d, ko, S):
    """장면마다 '어떤 영상이 어울리는지' 설명 (Gemini에 넘김). None = 그대로 둠."""
    c = d.get("c") or {}; T = []
    for k, sc in enumerate(S):
        ty = sc["type"]; t = None
        if kind == "netflix":
            mood = f"{c.get('genre') or ''} {'film' if c.get('mode') == 'film' else 'TV series'}: {c.get('line') or c.get('title') or ''}"
            t = {"title": "cozy movie night at home", "spot": f"The setting and atmosphere of this {mood}", "bookcover": f"The setting and atmosphere of this {mood}",
                 "agenda": "relaxing on the couch watching TV at night, snacks", "outro": f"A different shot of the world of this {mood}"}.get(ty)
        elif kind == "books":
            st = f"{c.get('tag') or ''}. {(c.get('plot') or '')[:260]}"
            t = {"title": "books, library, cozy reading", "spot": f"The setting of this novel: {st}", "bookcover": f"The setting of this novel: {st}",
                 "outro": "reading a book by a window, cozy"}.get(ty)
            if ty == "text": t = f"Another place or object from this story: {st}" if k <= 2 else "friends chatting happily at a cafe"
        elif kind == "news":
            its = [i for i in (c.get("items") or []) if i.get("head")]
            if ty == "text":
                n = sum(1 for x in S[:k] if x["type"] == "text"); it = its[n] if n < len(its) else {}
                t = f"Good news story: {it.get('head', '')}. {it.get('desc', '')}"
            else: t = {"title": "warm sunrise, kindness", "outro": "happy community, people smiling together"}.get(ty)
        elif kind == "trip" and ty == "agenda":
            t = f"Getting to {(d.get('spot') or {}).get('name', '')} ({'Seoul, Korea' if ko else 'Los Angeles, California'}): {(d.get('spot') or {}).get('how') or 'a short trip'}"
        T.append(t)
    return T


def footage(kind, d, ko, S):
    """형 12/6: 넷플릭스·책·좋은 뉴스·여행 — 장면마다 내용에 맞는 실제 영상 (Gemini 검색어 → Pixabay). 포스터·예고편 X(저작권)."""
    if kind not in ("netflix", "books", "news", "trip"): return
    T = _scene_texts(kind, d, ko, S); idx = [i for i, t in enumerate(T) if t and (kind == "trip" or not (S[i].get("photo") or S[i].get("clip")))]
    if not idx: return
    if kind == "trip":  # 가는 길 장면은 사진 대신 영상 (실제 장소 사진은 그대로)
        fb = {i: (["subway", "seoul street", "train"] if ko else ["road trip", "highway", "driving"]) for i in idx}
        for i in idx: S[i].pop("photo", None)
    else: fb = {i: S[i].get("q") or [] for i in idx}
    qs = ai_q([T[i] for i in idx], [fb[i] for i in idx])
    for i, q in zip(idx, qs):
        if not S[i].get("photo") and not S[i].get("clip") and q: S[i]["q"] = q


AI_HOOK_KINDS = {"netflix", "books", "trip", "city", "dish", "dessert", "baby", "babymix", "puppy", "doc", "facts", "mood"}


def ai_hook(kind, ko, meta, S):
    """형 12/27 '질문이 사람들 끌어모으는 질문이 아닌데': 영상 내용으로 Gemini가 스크롤 멈추게 하는 질문 한 줄. 실패하면 None(아래 기본 문구)."""
    import json, requests
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key: return None
    bits = [str(meta.get("sub") or "")]
    for sc in S or []:
        for k in ("name", "line", "body", "say", "title"):
            v = sc.get(k) if isinstance(sc, dict) else None
            if isinstance(v, str) and v.strip(): bits.append(v.strip())
    text = " / ".join(dict.fromkeys(bits))[:1800]
    if ko:
        prompt = ("세로 짧은 영상의 첫 화면(표지)에 크게 들어갈 질문 한 줄을 써 줘. 목표는 스크롤하던 사람이 멈추는 것.\n"
                  "방법: 궁금증 남기기, 영상 속 의외의 구체적 사실, 흔한 생각 뒤집기 중 하나. 영상 내용에 있는 사실만 쓰고 지어내지 마.\n"
                  "8~18자, 자연스러운 말투, 물음표로 끝. 날짜·요일·가격·'꿀템' 금지, 낚시성 거짓말 금지.\n"
                  "좋은 예: 치즈케이크를 일부러 태운다고?, 이 사슴 손바닥만 하다고?, 김치찌개에 설탕 넣어요?\n"
                  "나쁜 예(밋밋함): 저녁 메뉴 고민돼요?, 이거 알고 있었어요?\n\n"
                  f"시리즈: {meta.get('series')}\n영상 내용: {text}\n\n" + 'JSON만: {"hook": "..."}')
    else:
        prompt = ("Write the big cover question for a vertical short video. Goal: make a scrolling viewer stop.\n"
                  "Use one of: a curiosity gap, a surprising specific fact from the video, or a common belief turned around. Use ONLY facts in the video text, never invent.\n"
                  "Natural spoken American English, 3-5 words, max 24 characters, ends with '?'. No dates, weekdays, prices, clickbait lies.\n"
                  "Good: Burnt on purpose?, A deer this small?, Sugar in chili?\n"
                  "Bad (flat): What's for dinner?, Did you know this?\n\n"
                  f"Series: {meta.get('series')}\nVideo text: {text}\n\n" + 'Return ONLY JSON: {"hook": "..."}')
    try:
        from books import models
        for m in models(key)[:3]:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key}, timeout=40,
                                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}})
                if not r.ok: continue
                h = json.loads(re.sub(r"^```json|```$", "", r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip()).get("hook", "").strip()
                lo, hi = (6, 20) if ko else (8, 26)  # 형 12/28 표지 글씨 예전 크기 → 영어는 짧게
                if h.endswith("?") and lo <= len(h) <= hi and "꿀템" not in h and not re.search(r"\d+\s*(원|달러)|\$\d", h):
                    print("  첫 화면 질문(Gemini):", h); return h
                print("  첫 화면 질문 버림:", h)
            except Exception as e: print("  첫 화면 질문 Gemini:", m, type(e).__name__)
    except Exception as e: print("  첫 화면 질문 건너뜀:", type(e).__name__, e)
    return None


def hook_for(kind, d, ko, meta, S=None):
    """형 12/27 '이렇게 바꿔': 첫 화면 가운데 큰 줄 = 보는 사람이 멈추게 하는 질문 한 줄. 시리즈 제목은 위에 작게.
    날짜·요일·가격·'꿀템' 없음. None이면 예전 표지 그대로. 생활 시리즈는 영상 내용으로 Gemini가 쓰고, 안 되면 아래 기본 문구."""
    def g(k, en): return k if ko else en
    if kind == "pick": return d.get("hook") or f"{d['name']}, 써 봤어요?"
    if kind in ("ai", "law", "skin"): return d.get("hook")
    if kind == "story": return d.get("hook")
    if kind in AI_HOOK_KINDS:
        h = ai_hook(kind, ko, meta, S)
        if h: return h
    sub = meta.get("sub") or ""
    return {"netflix": g("다들 이거 보는 이유가 뭘까요?", "Why is everyone watching this?"),
            "books": g("요즘 다들 이 책 읽는 이유?", "Why is everyone reading this?"),
            "trip": g("이번 주말, 여기 어때요?", "Where to go this weekend?"),
            "city": g(f"{sub}, 가 본 적 있어요?", f"Ever been to {sub.title()}?"),
            "dish": g(f"{sub}, 생각보다 쉽다고?", f"{sub.title()}: easier than you think?"),
            "dessert": g(f"{sub}, 집에서 된다고?", f"{sub.title()} at home? Really?"),
            "baby": g("이 귀여움, 견딜 수 있어요?", "Can you handle this cuteness?"),
            "babymix": g("이 귀여움, 견딜 수 있어요?", "Can you handle this cuteness?"),
            "puppy": g("이 귀여움, 견딜 수 있어요?", "Can you handle this cuteness?"),
            "doc": g("이 동물, 본 적 있어요?", "Ever seen this animal?"),
            "facts": g("이거 알면 상식왕?", "Bet you didn't know this?"),
            "mood": g("잠깐 쉬어 갈래요?", "Need a calm minute?"),
            "morning": g("오늘 시장, 한눈에 볼까요?", "Today's market at a glance?"),
            "deriv": g("이번 주 선물옵션, 뭐가 달라졌을까요?", "What moved in futures this week?")}.get(kind)


def build(kind, region, d):
    if kind in HOBBY:
        meta, S = HOBBY[kind](d, region == "kr")
        try: footage(kind, d, region == "kr", S)
        except Exception as e: print("영상 검색어 실패(기본 검색어로):", type(e).__name__, e)
    else:
        meta, S = BUILD[(region, kind)](d)
    try:
        h = hook_for(kind, d, region == "kr", meta, S)
        if h: meta["hook"] = h.strip() if region == "kr" else h.strip().upper()
    except Exception as e: print("첫 화면 질문 건너뜀:", type(e).__name__, e)
    return meta, S
