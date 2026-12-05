"""귀여운 영상 릴스의 시리즈별 대본·장면 (shorts_cute.py가 그린다).

규칙(형): 숫자·출처는 정확하게, 말투는 귀엽고 장난스럽게, 뜻은 늘 긍정(내린 날도 "쉬어 갔어요").
종목 추천·고르기 금지(리딩질 X) — 카드에 있는 숫자만 읽는다. "투자 권유 아님" 문구 X.
말(say)은 말풍선에 그대로 나오고, 한국어는 shorts_cute.ko_speak가 숫자·영문을 읽기 좋게 바꿔 Supertonic에 넘긴다.
"""
import datetime as dt

KINDS = {"morning", "close", "wrap", "ahead"}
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
    ch = d.get("chips") or sec(d, "chips")
    if not ch or not (ch.get("dram") or ch.get("gpu")): return None
    dram = (ch.get("dram") or [None])[0]; gpu = (ch.get("gpu") or [])[:3]
    h100 = next((g for g in gpu if g["name"] == "H100"), gpu[0] if gpu else None)
    w1 = dram.get("w1") if dram and dram.get("w1") is not None else (dram or {}).get("pct", 0)
    if ko:
        s1 = f"D램 현물가는 1주일 새 {p1(w1)}% {ko_verb(w1)}." if dram else ""
        s2 = f" GPU 빌리는 값은 H100 한 시간에 ${h100['last']:.2f}예요." if h100 else ""
        return dict(type="chips", data=(dram, gpu), pose="a03", q=["microchip", "circuit board"], label="반도체 현물가", dram_label="DDR5 16Gb D램 현물",
                    week="1주 변동", per_hour="${:.2f}/시간", say=(s1 + s2).strip())
    verb = "ticked up" if w1 > 0.05 else "slipped" if w1 < -0.05 else "held steady"
    s1 = f"Memory chip prices {verb} {p1(w1)} percent this week." if dram else ""
    s2 = f" Renting an H100 GPU costs {h100['last']:.2f} dollars an hour." if h100 else ""
    return dict(type="chips", data=(dram, gpu), pose="a03", q=["microchip", "circuit board"], label="CHIP PRICES", dram_label="DDR5 16Gb spot",
                week="1-week change", per_hour="${:.2f}/hr", say=(s1 + s2).strip())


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
    S += [news_scene(d, False), wx_scene(d.get("wx"), False, "내일", "Tomorrow"),
          dict(type="outro", say="That's a wrap! Follow for more, and see you at the next bell!", min=4.5)]
    return meta, S


def us_morning(d):
    day = day_of(d); wd = day.strftime("%A"); mini = items(d, "mini")
    es, nq = find(mini, "S&P 500 futures"), find(mini, "Nasdaq 100 futures")
    meta = dict(ko=False, day=day, kind="morning", series="MORNING BRIEF", handle="@reddenva.us", title=("MORNING", "BRIEF"),
                sub="U.S. FUTURES  ·  " + day.strftime("%a, %b ").upper() + str(day.day), key=("S&P FUT", es["pct"]) if es else None,
                pose=d.get("pose", "a05"), follow="Follow @reddenva.us")
    S = [dict(type="title", say=f"Good morning, it's Red Denva! Here's your {wd} morning brief.", pose="a05", q=["new york sunrise", "manhattan skyline"], min=3.0),
         chips_scene(d, False)]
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
          dict(type="outro", say="Have a great day! Follow, and I'll see you at the close.", min=4.5)]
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
    S.append(dict(type="big", data=kospi, label="코스피", extra=f"코스닥 {kq['pct']:+.2f}%" if kq else None, say=s, pose=pose,
                  q=["seoul night", "seoul city"] if p < 0 else ["seoul skyline", "seoul city"]))
    if sam and hy:
        a = (sam["pct"] + hy["pct"]) / 2
        tail = " 반도체 형님들 오늘 날았어요!" if a >= 3 else " 든든하네요!" if a > 0 else " 반도체도 가끔 낮잠이 필요해요." if a <= -3 else " 잠깐 쉬어 가요."
        s = f"삼성전자는 {p1(sam['pct'])}% {ko_verb(sam['pct'], '오르고', '내리고', '그대로고')}, 하이닉스는 {p1(hy['pct'])}% {ko_verb(hy['pct'])}.{tail}"
        S.append(dict(type="pair", data=[("삼성전자", sam), ("SK하이닉스", hy)], say=s, pose="a04" if a >= 3 else "a12" if a > 0 else "a22" if a <= -3 else "a05",
                      q=["microchip", "circuit board"]))
    fut, prog, basis = f.get("K200 선물 외국인(억원)"), f.get("프로그램 순매수(억원)"), f.get("K200 베이시스")
    rows = [(n, f"{v:+,.0f}억", v) for n, v in (("선물 외국인", fut), ("프로그램 순매수", prog)) if isinstance(v, (int, float))]
    if rows:
        if isinstance(fut, (int, float)):
            s = f"선물 외국인은 {abs(fut):,.0f}억 {'순매수! 든든해요.' if fut > 0 else '순매도. 잠깐 숨 고르기예요.' if fut < 0 else '거의 그대로예요.'}"
        else: s = f"프로그램은 {abs(prog):,.0f}억 {'순매수예요!' if prog > 0 else '순매도예요.'}"
        if isinstance(basis, (int, float)): rows.append(("K200 베이시스", f"{basis:+.2f}", basis))
        S.append(dict(type="rows", label="오늘의 수급", data=rows, say=s, pose="a03", q=["skyscrapers", "office building"]))
    S += [news_scene(d, True), wx_scene(d.get("wx"), True, "내일", "Tomorrow"),
          dict(type="outro", say="오늘도 수고했어요! 팔로우하고 내일 또 만나요!", min=4.5)]
    return meta, S


def kr_morning(d):
    day = day_of(d); mini = items(d, "mini")
    ngt, koru = find(mini, "코스피200 야간선물"), find(mini, "KORU 한국 3배")
    spx, ndq = find(mini, "S&P 500"), find(mini, "나스닥")
    key = ("야간선물", ngt["pct"]) if ngt else ("나스닥", ndq["pct"]) if ndq else None
    meta = dict(ko=True, day=day, kind="morning", series="모닝 브리프", handle="@reddenva.kr", title=("모닝", "브리프"),
                sub=f"간밤 미국  {day.month}월 {day.day}일 {KO_WD[day.weekday()]}요일", key=key, pose=d.get("pose", "a05"), follow="팔로우 @reddenva.kr")
    S = [dict(type="title", say="좋은 아침이에요, 레드덴바예요! 간밤 소식 알려드릴게요!", pose="a05", q=["seoul sunrise", "seoul skyline"], min=3.0),
         chips_scene(d, True)]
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
          dict(type="outro", say="오늘 하루도 화이팅! 팔로우하고 마감 때 또 만나요!", min=4.5)]
    return meta, S


# ------------------------------------------------------------------ 주말 (토: 이번 주 정리 / 일: 다음 주 일정)
def wrap(d, ko):
    day = day_of(d); mini = items(d, "mini"); rows = items(d, "rows")
    hero = find(mini, "코스피") if ko else find(mini, "S&P 500")
    meta = dict(ko=ko, day=day, kind="wrap", series="주간 정리" if ko else "WEEKLY RECAP", handle="@reddenva.kr" if ko else "@reddenva.us",
                title=("주간", "정리") if ko else ("WEEKLY", "RECAP"), sub=(d.get("sub") or "").replace("·", " "),
                key=((hero["name"] if ko else "S&P 500"), hero["pct"]) if hero else None, pose=d.get("pose", "a05"),
                follow="팔로우 @reddenva.kr" if ko else "Follow @reddenva.us")
    if ko:
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 이번 주 성적표 나왔어요!", pose="a05", q=["seoul skyline", "seoul city"], min=2.6)]
        if hero:
            p = hero["pct"]
            s = (f"이번 주 코스피는 {p1(p)}% 올랐어요. 한 주 동안 수고 많았어요!" if p > .05 else f"이번 주 코스피는 {p1(p)}% 쉬어 갔어요. 다음 주엔 힘내요!" if p < -.05
                 else "이번 주 코스피는 제자리였어요. 평화로운 한 주!")
            S.append(dict(type="big", data=hero, label="코스피 이번 주", say=s, pose="a04" if p >= 2 else "a12" if p > 0 else "a05", q=["seoul night", "seoul skyline"]))
        others = [q for q in mini if q is not hero][:5]
        if others:
            best = max(others, key=lambda q: q["pct"])
            S.append(dict(type="rows", label="이번 주 성적표", data=[(q["name"], f"{q['pct']:+.2f}%", q["pct"]) for q in others],
                          say=f"이번 주 1등은 {josa(best['name'], '이에요', '예요')}! {p1(best['pct'])}% {ko_verb(best['pct'])}." if best["pct"] > 0 else "이번 주는 다 같이 쉬어 갔어요.",
                          pose="a16", q=["skyscrapers", "city skyline"]))
        S.append(chips_scene(d, True))
        if rows:
            S.append(dict(type="rows", label="미국·원자재", data=[(q["name"], f"{q['pct']:+.2f}%", q["pct"]) for q in rows[:5]],
                          say=f"미국은 나스닥이 {p1(find(rows, '나스닥')['pct'])}% {ko_verb(find(rows, '나스닥')['pct'])}." if find(rows, "나스닥") else "미국 성적도 볼까요?",
                          pose="a14", q=["manhattan skyline", "new york night"]))
        S += [news_scene(d, True), wx_scene(d.get("wx"), True, "오늘", "Today"),
              dict(type="outro", say="주말 푹 쉬세요! 내일은 다음 주 일정으로 만나요!", min=4.5)]
        return meta, S
    S = [dict(type="title", say="Hi, it's Red Denva! Your weekly report card is here!", pose="a05", q=["manhattan skyline", "new york skyline"], min=2.6)]
    if hero:
        p = hero["pct"]
        s = (f"The S&P 500 gained {p1(p)} percent this week. Great job, everyone!" if p > .05 else f"The S&P 500 eased {p1(p)} percent this week. Fresh start next week!" if p < -.05
             else "The S&P 500 finished the week flat. Nice and calm.")
        S.append(dict(type="big", data=hero, label="S&P 500 · WEEK", say=s, pose="a04" if p >= 2 else "a12" if p > 0 else "a05", q=["manhattan night", "new york night"]))
    others = [q for q in mini if q is not hero][:5]
    if others:
        best = max(others, key=lambda q: q["pct"])
        S.append(dict(type="rows", label="THIS WEEK", data=[(q["name"], f"{q['pct']:+.2f}%", q["pct"]) for q in others],
                      say=f"Star of the week: {best['name']}, up {p1(best['pct'])} percent!" if best["pct"] > 0 else "Everything took a breather this week.",
                      pose="a16", q=["skyscrapers", "city skyline"]))
    S.append(chips_scene(d, False))
    if rows:
        best = max(rows, key=lambda q: q["pct"])
        S.append(dict(type="rows", label="CHIP STOCKS · WEEK", data=[(q["name"], f"{q['pct']:+.2f}%", q["pct"]) for q in rows[:5]],
                      say=f"Among chip stocks, {best['name']} led the week, up {p1(best['pct'])} percent." if best["pct"] > 0 else "Chip stocks rested this week.",
                      pose="a14", q=["circuit board", "technology"]))
    S += [news_scene(d, False), wx_scene(d.get("wx"), False, "오늘", "Today"),
          dict(type="outro", say="Enjoy your weekend! Tomorrow, I'll show you the week ahead.", min=4.5)]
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
                follow="팔로우 @reddenva.kr" if ko else "Follow @reddenva.us")
    if ko:
        S = [dict(type="title", say="안녕하세요, 레드덴바예요! 다음 주 달력 미리 볼까요?", pose="a05", q=["coffee desk", "seoul skyline"], min=2.6)]
        if top:
            S.append(dict(type="agenda", label="꼭 볼 일정", data=[(w, n) for _, _, w, n in top],
                          say=f"다음 주 제일 큰 일정은 {KO_WD[star[1].weekday()]}요일 {josa(star[3], '이에요', '예요')}!", pose="a08", q=["laptop desk", "office building"]))
        S.append(dict(type="outro", say="다음 주도 같이 힘내요! 팔로우하고 월요일에 만나요!", min=4.5))
        return meta, S
    S = [dict(type="title", say="Hi, it's Red Denva! Let's peek at next week's calendar.", pose="a05", q=["coffee desk", "manhattan skyline"], min=2.6)]
    if top:
        S.append(dict(type="agenda", label="DON'T MISS", data=[(w, n) for _, _, w, n in top],
                      say=f"The big one: {star[3]} on {star[1].strftime('%A')}. Mark your calendar!", pose="a08", q=["laptop desk", "office building"]))
    S.append(dict(type="outro", say="Have a great week! Follow, and see you Monday.", min=4.5))
    return meta, S


BUILD = {("us", "wrap"): lambda d: wrap(d, False), ("kr", "wrap"): lambda d: wrap(d, True), ("us", "ahead"): lambda d: ahead(d, False), ("kr", "ahead"): lambda d: ahead(d, True),
("us", "close"): us_close, ("us", "morning"): us_morning, ("kr", "close"): kr_close, ("kr", "morning"): kr_morning}


def build(kind, region, d):
    return BUILD[(region, kind)](d)
