"""형 개인용 '아침 경제' 페이지 (Red Denva 채널 아님, 게시 안 함).

매일 아침(LA 05:00 전후) 한 장짜리 웹페이지를 만든다:
  한 줄 결론 → 코스피 장중 차트 → 숫자판 12개 → D램·GPU → 오늘의 이야기 5개 → 우리 동네(날씨·행사·사장님 정보) → 일정
숫자는 brief.py 함수 그대로(Yahoo·네이버·DRAMeXchange·SemiAnalysis·Open-Meteo), 글은 Gemini가 구글 뉴스 제목만 보고 씀.
결과: out/me/morning-YYYY-MM-DD.html, out/me/morning-latest.html, out/me/latest.json
블로그 저장소(red-denva-market-brief)의 import 워크플로가 이걸 가져가 숨은 주소에 올린다.

  python morning_me.py [--dry-run] [--asof 2026-12-07T05:00]
"""
import argparse, datetime as dt, json, os, re, sys, time
import brief as B
from brief import KST, LA, ET_, safe, gnews, gem, yahoo, naver, chips, sky, get

ROOT = os.path.dirname(os.path.abspath(__file__))
WD = "월화수목금토일"
SGV = dict(lat=34.0961, lon=-118.1058)  # San Gabriel


def lab(d): return f"{d.month}월 {d.day}일 ({WD[d.weekday()]})"


def sgv_wx(day):
    key = os.environ.get("OPEN_METEO_API_KEY", "").strip()
    hosts = (["https://customer-api.open-meteo.com"] if key else []) + ["https://api.open-meteo.com"]
    p = {**SGV, "timezone": "America/Los_Angeles", "start_date": day.isoformat(), "end_date": day.isoformat(), "temperature_unit": "fahrenheit",
         "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"}
    for h in hosts:
        try:
            j = get(f"{h}/v1/forecast", params={**p, **({"apikey": key} if "customer" in h else {})}).json()["daily"]
            code = int(j["weather_code"][0] or 0)
            return {"hi": round(j["temperature_2m_max"][0]), "lo": round(j["temperature_2m_min"][0]), "rain": int(j["precipitation_probability_max"][0] or 0), "sky": sky(code, True)[0]}
        except Exception as e: print("날씨 실패", h, e)
    w = safe(B.today_wx, "us", day)  # LA 시내 예보라도 (재시도 포함)
    return {"hi": w["hi"], "lo": w["lo"], "rain": w["rain"], "sky": sky({"sun": 0, "part": 1, "cloud": 3, "fog": 45, "rain": 61, "snow": 71, "storm": 95}.get(w["icon"], 3), True)[0]} if w else None


def ohlc3m(sym, now):
    """숫자판 미니 차트용 최근 3개월 일봉 [[날짜, 시, 고, 저, 종], ...]. 한국 지수는 네이버, 나머지는 Yahoo."""
    if sym in ("KOSPI", "KOSDAQ"):
        rows = [[f"{a[0][:4]}-{a[0][4:6]}-{a[0][6:8]}", *map(float, a[1:5])] for a in B.fchart(sym, n=70)]
    else:
        j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{B.urllib.parse.quote(sym)}", params={"range": "3mo", "interval": "1d"}).json()["chart"]["result"][0]
        tz = B.ZoneInfo(j["meta"]["exchangeTimezoneName"]); qd = j["indicators"]["quote"][0]
        rows = [[dt.datetime.fromtimestamp(t, tz).date().isoformat(), o, h, l, c] for t, o, h, l, c in zip(j.get("timestamp", []), qd["open"], qd["high"], qd["low"], qd["close"])]
    cut = (now.date() - dt.timedelta(days=92)).isoformat()
    out = []
    for d, o, h, l, c in rows:
        if None in (o, h, l, c) or d < cut or not (o > 0 and h > 0 and l > 0 and c > 0): continue
        if out and out[-1][0] == d: out.pop()
        out.append([d, *(round(v, 4) for v in (o, max(h, o, c), min(l, o, c), c))])
    return out


def board(now):
    def y(s, n, **k):
        q = safe(yahoo, s, now, n, **k)
        # 주말·휴장엔 '지금 vs 전일' 24시간 차트가 비고 0.00%만 남음 → 마지막 장 하루 흐름으로
        if k.get("session") is False and (not q or len(q.get("spark") or []) < 5):
            q = safe(yahoo, s, now, n, **{**k, "session": True}) or q
        return q
    kospi = safe(naver, "KOSPI", now, "코스피"); kosdaq = safe(naver, "KOSDAQ", now, "코스닥")
    rows = [(kospi, 2, "KOSPI"), (kosdaq, 2, "KOSDAQ"), (y("^IXIC", "나스닥"), 0, "^IXIC"), (y("^GSPC", "S&P 500"), 0, "^GSPC"), (y("^DJI", "다우", dp=0), 0, "^DJI"), (y("^SOX", "필라 반도체"), 0, "^SOX"),
            (y("KRW=X", "원/달러", unit="원", session=False), 1, "KRW=X"), (y("^TNX", "미 10년물", unit="%", dp=3, kind="bp"), 2, "^TNX"), (y("CL=F", "WTI", unit="$", session=False), 2, "CL=F"),
            (y("GC=F", "금", unit="$", dp=1, session=False), 0, "GC=F"), (y("BTC-USD", "비트코인", unit="$", dp=0, session=False), 0, "BTC-USD"), (y("^VIX", "VIX", kind="pt"), 2, "^VIX")]
    out, raw = [], {}
    for q, dp, sym in rows:
        if not q: continue
        raw[q["name"]] = q
        v = f"{q['last']:,.{dp}f}"
        if q["unit"] == "$": v = "$" + v
        elif q["unit"] == "%": v = v + "%"
        it = {"name": q["name"], "text": v, "pct": q["pct"], "spark": q.get("spark") or [], "prev": q.get("prev"),
              "ohlc": safe(ohlc3m, sym, now) or []}
        if q["kind"] == "bp": it.update(em=f"{q.get('bp', 0):+.0f}bp", sign=q.get("bp", 0))
        out.append(it)
    return out, raw, kospi


def calendar(now):
    """오늘~이틀 뒤 미국 주요 경제지표 (LA 시간) + 평일 뉴욕 개장·마감."""
    import weekend as W
    la = now.astimezone(LA); out = []
    for k in range(0, 4):
        d = la.date() + dt.timedelta(days=k)
        if d.weekday() >= 5: continue
        ev = safe(W.econ_events, d, True) or []
        for e in sorted([e for e in ev if e["kind"] != "kr" and e["rank"] >= 7], key=lambda e: (e["at"] or dt.datetime.combine(d, dt.time(23), ET_))):
            t = e["at"].astimezone(LA) if e["at"] else None
            day = "오늘" if k == 0 else f"{d.month}/{d.day} ({WD[d.weekday()]})"
            out.append({"when": f"{day} {t:%H:%M}" if t else day, "what": e["ko"], "note": ""})
        if k == 0 and d not in B.NYSE_HOL:
            out.append({"when": "오늘 06:30", "what": "뉴욕 개장", "note": ""})
            out.append({"when": "오늘 13:00" if d not in B.NYSE_HALF else "오늘 10:00", "what": "뉴욕 마감" + (" (조기 폐장)" if d in B.NYSE_HALF else ""), "note": ""})
    seen, res = set(), []
    for e in sorted(out, key=lambda e: e["when"].replace("오늘", "0")):
        if (e["when"], e["what"]) in seen: continue
        seen.add((e["when"], e["what"])); res.append(e)
    return res[:6]


QUERIES = [  # (이름, 검색어, 한국어?, 며칠 전부터)
    ("kr", "코스피 OR 코스닥 OR 증시 OR 한국은행 OR 삼성전자 OR SK하이닉스 OR 금융위 OR 공매도 OR 밸류업", True, 1),
    ("kr2", "반도체 OR HBM OR 수출 OR 정부 경제정책 OR 기업 실적 OR 환율", True, 1),
    ("us_ko", "뉴욕증시 OR 연준 OR 엔비디아 OR 국제유가 OR 미국 국채 OR 오픈AI OR 트럼프 관세", True, 1),
    ("us", "stocks OR \"Wall Street\" OR Fed OR earnings OR Nvidia OR OpenAI OR tariffs OR \"jobs report\"", False, 1),
    ("local", "\"San Gabriel\" OR Alhambra OR Arcadia OR Pasadena OR \"Temple City\" OR Rosemead OR \"San Marino\" OR \"Monterey Park\"", False, 3),
    ("la", "\"Los Angeles\" (county OR mayor OR Metro OR storm OR fire OR freeway OR LAPD OR housing)", False, 2),
    ("events", "(Pasadena OR Alhambra OR Arcadia OR \"San Gabriel Valley\" OR \"San Marino\" OR \"Monterey Park\") (festival OR \"tree lighting\" OR parade OR \"night market\" OR holiday event OR concert)", False, 10),
    ("biz", "California (\"small business\" OR \"minimum wage\" OR restaurants OR employers OR \"sales tax\" OR EDD OR \"new law\")", False, 7),
]


def headlines(now):
    la = now.astimezone(LA); items = []
    for name, q, ko, days in QUERIES:
        try:
            got = [it for it in gnews(q, ko, la.date() - dt.timedelta(days=days), la.date()) if now - dt.timedelta(days=days + 0.5) <= it["pub"] <= now]
        except Exception as e:
            print("뉴스 실패", name, e); got = []
        print("뉴스", name, len(got))
        for it in got[:25]:
            items.append({**it, "grp": name})
        time.sleep(1)
    return items


def write(now, nums, chipd, wx, items):
    lst = "\n".join(f"[{i}] ({it['grp']}) {it['title']} — {it['src']}, {it['pub'].astimezone(LA):%m/%d %H:%M} LA" for i, it in enumerate(items))
    p = f"""당신은 한국 증권사에서 15년 일한 뒤 LA 샌개브리얼에서 작은 가게를 하는 한국인 사장님 한 명을 위해 매일 아침 개인 경제 브리핑을 쓰는 편집자입니다.
오늘은 {lab(now.astimezone(LA).date())} (LA 아침). 한국어로, 짧고 차분하게 씁니다.

시세 숫자 (이 숫자만 숫자로 쓰세요. 뉴스 제목에 있는 숫자는 써도 됩니다):
{json.dumps(nums, ensure_ascii=False)}
반도체 현물: {json.dumps(chipd, ensure_ascii=False)}
샌개브리얼 오늘 날씨: {json.dumps(wx, ensure_ascii=False)}

뉴스 제목 목록 (괄호 안은 묶음: kr=한국 증시, us_ko/us=미국·세계, local=샌개브리얼 밸리 동네, la=LA, events=동네 행사, biz=캘리포니아 소상공인):
{lst}

규칙:
- 제목 목록과 시세 숫자에 있는 사실만 씁니다. 숫자·이름·날짜를 지어내지 마세요. 모르면 빼세요.
- 종목 추천, 매수·매도 의견, "투자 권유 아님" 같은 문구 금지. 과장·공포 표현 금지, 차분하게.
- 강조 표시를 꼭 씁니다: 오른 숫자 [[up:+3.9%]], 내린 숫자 [[dn:-5.0%]], 중립 숫자 [[b:42.8조]], 핵심 구절 노란 형광펜 [[hl:핵심 구절]].
- 형광펜 [[hl:..]] 은 각 이야기의 key 에만 1개. bullets 에는 hl 쓰지 말고 숫자 강조만.
- bullets 는 한 줄 안팎(35자 이내)으로 짧게, 0~2개.
- 뉴스는 "무슨 일이 있었나"만: 정책·발표·실적·계약·규제·지표 발표 같은 사건. "코스피 5% 하락", "나스닥 하락" 같은 지수 등락 요약·수급 요약·사이드카는 숫자판에 이미 있으니 절대 쓰지 마세요. 숫자판 숫자를 되풀이하지 마세요. "뉴욕 증시 안정세", "증시 반등 시도"처럼 제목이 시장 전체 분위기인 것도 지수 요약이니 빼고 다른 사건으로 채우세요.
- 별 내용 없는 뉴스(전망 칼럼, 광고, 단순 시황, 연예·사건사고)는 빼고, 같은 사건은 하나로 합치세요.
- icon 은 이 중 하나: 💾 반도체 · 🤖 AI · 🏦 금리·중앙은행 · 💵 환율·달러 · 🛢️ 유가·원자재 · 📊 지표·고용·물가 · 🏛️ 정부·정책 · ⚖️ 규제·소송 · 🧾 실적 · 🚗 자동차 · 🔋 2차전지 · 💊 바이오 · 🪙 코인 · 🌏 무역·관세 · 🏢 기업 일반
- 숫자 뒤 [날짜]가 그 숫자의 장 날짜입니다. 한국 장이 미국 장보다 먼저 끝났으면 미국 장 때문에 한국이 빠졌다고 쓰지 마세요 (시간 순서 지키기).
- 변동 0.00% 인 숫자(주말·휴장)는 '보합'이라고만 쓰거나 빼세요. +0.00% 같은 표기 금지.
- 회사 이름은 한국 언론 표기: OpenAI=오픈AI, Nvidia=엔비디아.

JSON 으로 답하세요:
{{"head": "오늘 시장 한 줄 결론 (35자 이내, 숫자 하나 [[up:]] 또는 [[dn:]] 로 강조)",
 "lede": "두 문장 요약 (90자 이내, [[hl:]] 1개, 오늘 볼 지표 언급)",
 "hero_title": "코스피 장중 흐름을 한 줄로 (25자 이내)",
 "chips_title": "D램 현물과 GPU 임대료 흐름 한 줄 (25자 이내)",
 "chips_note": "반도체 현물 흐름을 해석하는 한두 문장 (70자 이내, [[hl:]] 1개)",
 "us_news": [{{"icon": "아이콘 이모지 1개", "title": "무슨 일인지 (22자 이내, 회사·기관 이름이 주어)", "key": "왜 중요한지 한 줄 (40자 이내, [[hl:]] 1개)", "bullets": ["보충 한 줄", "보충 한 줄"], "i": [관련 제목 번호]}}],   (새벽 미국 장 주요 뉴스 5개, 중요한 순: us/us_ko 묶음에서)
 "kr_news": [{{"icon": "...", "title": "...", "key": "...", "bullets": ["...", "..."], "i": [...]}}],   (한국 증시 주요 뉴스 5개, 중요한 순: kr/kr2 묶음에서)
 "local_news": [{{"text": "LA·동네 소식 한 줄 (40자 이내)", "i": 번호}}],   (local/la 묶음에서 생활에 영향 있는 것 0~2개, 사건사고·범죄 자극적인 것 제외)
 "events_title": "행사 카드 제목 (20자 이내)",
 "events": [{{"text": "[[b:요일 시간]] 장소·행사 (40자 이내)", "i": 번호}}],   (events/local 묶음에서 오늘~다음 주말 사이 가족 행사 0~5개, 날짜를 모르면 빼기)
 "biz_title": "사장님이 알아둘 것 제목 (25자 이내)",
 "biz": [{{"text": "한 줄 (40자 이내)", "i": 번호}}]}}   (biz 묶음에서 캘리포니아 소상공인·식당·고용주에게 실제 영향 있는 1가지 주제로 1~3줄. 없으면 빈 배열)"""
    return gem(p, 0.3)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--asof"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.fromisoformat(a.asof).replace(tzinfo=LA) if a.asof else dt.datetime.now(LA)
    day = now.date(); os.makedirs("out/me", exist_ok=True)
    lp = "out/me/latest.json"
    if not a.force and os.path.exists(lp) and json.load(open(lp)).get("date") == day.isoformat(): print("오늘 이미 만들었음"); return
    bd, raw, kospi = board(now)
    ch = chips(now, True) or {}
    dram = (ch.get("dram") or [None])[0]
    gpus = [g for g in (ch.get("gpu") or []) if g["name"] in ("H100", "B200")]
    wx = sgv_wx(day)
    nums = {k: (f"{q['last']:,} ({q['pct']:+.2f}%)" if q["kind"] != "bp" else f"{q['last']}% ({q.get('bp', 0):+.0f}bp)") + f" [{q['date']}]" for k, q in raw.items()}
    chipd = {**({"DDR5 16Gb 현물": f"${dram['last']} 하루 {dram['pct']:+.2f}% 1주 {dram.get('w1')}% 1달 {dram.get('m1')}%"} if dram else {}),
             **{f"{g['name']} 임대료": f"${g['last']}/시간 1주 {g.get('w1')}% 1달 {g.get('m1')}%" for g in gpus}}
    items = headlines(now)
    w = {}
    for k in range(3):
        try: w = write(now, nums, chipd, wx, items); break
        except Exception as e: print("Gemini 실패", e); time.sleep(20 * (k + 1))
    url = lambda i: (items[int(i[0] if isinstance(i, list) else i)]["url"] if items and str(i[0] if isinstance(i, list) and i else i).isdigit() and int(i[0] if isinstance(i, list) else i) < len(items) else "") if i not in (None, []) else ""
    # 시장 전체 분위기·지수 등락 기사는 숫자판과 중복 → 코드로 한 번 더 거름 (5개 받아 4개 사용)
    recap = re.compile(r"(증시|지수|코스피|코스닥|나스닥|다우|S&P|뉴욕증시|월가).{0,8}(안정|반등|하락|상승|급락|급등|마감|혼조|회복|약세|강세)")
    nw = lambda arr: [{"icon": t.get("icon", "📰")[:4], "title": t.get("title", ""), "key": t.get("key", ""), "bullets": (t.get("bullets") or [])[:2], "url": url(t.get("i"))}
                      for t in (arr or []) if t.get("title") and not recap.search(t.get("title", ""))][:4]
    us_news, kr_news = nw(w.get("us_news")), nw(w.get("kr_news"))
    topics = us_news + kr_news
    lx = lambda arr: [{"text": x.get("text", ""), "url": url(x.get("i"))} for x in (arr or []) if x.get("text")]
    kd = dt.date.fromisoformat(kospi["date"]) if kospi else None
    hk = None
    if kospi and len(kospi.get("spark") or []) > 5:
        hk = {**{k: kospi[k] for k in ("last", "prev", "pct", "spark")}, "title": w.get("hero_title") or "코스피 장중 흐름",
              "cap": f"{kd.month}/{kd.day} ({WD[kd.weekday()]}) 한국 장 · 전일 종가 {kospi['prev']:,.0f} 기준", "l": "09:00", "r": "15:30"}
    us_d = raw.get("나스닥", {}).get("date")
    D = {"date_label": lab(day), "head": w.get("head") or f"코스피 {kospi['pct']:+.2f}% · 나스닥 {raw.get('나스닥', {}).get('pct', 0):+.2f}%" if kospi else "오늘의 시장",
         "lede": w.get("lede", ""), "hero": hk,
         "board_cap": f"한국 = {kd.month}/{kd.day} 마감 · 미국 = {us_d[5:].replace('-', '/') if us_d else ''} 마감 · 환율·유가·금·코인 = 지금 · 차트 = 최근 3개월 일봉 (빨강 오른 날·파랑 내린 날)" if kd else "",
         "board": bd,
         "chips": ({"title": w.get("chips_title") or "반도체 현물가", "note": w.get("chips_note", ""), "dram": dram, "gpu": gpus, "src": (ch.get("small") or "").replace("DRAMeXchange · ", "")} if dram or gpus else None),
         "us_news": us_news, "kr_news": kr_news, "wx": wx,
         "local": {"news": lx(w.get("local_news"))[:2], "events_title": w.get("events_title"), "events": lx(w.get("events"))[:5], "biz_title": w.get("biz_title"), "biz": lx(w.get("biz"))[:3]},
         "cal": safe(calendar, now) or [], "made": f"{now:%-m/%-d %H:%M} LA",
         "check": json.load(open("out/me/check.json", encoding="utf-8")) if os.path.exists("out/me/check.json") else None}  # daily_check.py --report (어제 게시 점검)
    for k in ("dram",):
        if D["chips"] and D["chips"].get(k): D["chips"][k] = {x: D["chips"][k].get(x) for x in ("last", "pct", "w1", "m1", "spark")}
    if D["chips"]: D["chips"]["gpu"] = [{x: g.get(x) for x in ("name", "last", "pct", "w1", "m1", "spark")} for g in gpus]
    tpl = open(os.path.join(ROOT, "me", "morning.html"), encoding="utf-8").read()
    data = json.dumps(D, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("/*DATA*/null", data)
    out = f"out/me/morning-{day.isoformat()}.html"
    for f in (out, "out/me/morning-latest.html"): open(f, "w", encoding="utf-8").write(html)
    print("페이지:", out, "미국", len(us_news), "한국", len(kr_news), "행사", len(D["local"]["events"]))
    if a.dry_run: return
    json.dump({"date": day.isoformat(), "made": now.isoformat()}, open(lp, "w"))
    from books import git_push
    git_push(["out/me"], f"morning me {day}")


if __name__ == "__main__":
    main()
