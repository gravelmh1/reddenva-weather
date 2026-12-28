"""모닝 브리프 · 마감 브리프 (한국판 @reddenva.kr / 미국판 @reddenva.us). ChatGPT 시황 브리핑을 대신할 무료 자동 버전.

- 숫자는 전부 공개 시세에서: 미국·해외 = Yahoo Finance 차트, 한국 = 네이버 증권(지수·종목·투자자별 매매·선물·국고채).
- 레드덴바 한마디와 뉴스 3줄은 Gemini 무료 API (실패하면 규칙 문장, 뉴스는 빼고 게시).
- 카드는 reels/brief_card.html 을 브라우저로 찍어서 만든다 (릴스와 같은 엔진). 릴스용 숫자는 reel_in/ 에 남긴다.

  python brief.py --region kr --kind morning [--dry-run] [--force] [--asof 2026-11-26T06:05] [--mock]
결과: out/{kind}-{region}-YYYY-MM-DD.jpg, out/{kind}-{region}-latest.json
"""
import argparse, datetime as dt, json, os, re, subprocess, sys, time, urllib.parse
from pathlib import Path
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
KST, ET_, LA = ZoneInfo("Asia/Seoul"), ZoneInfo("America/New_York"), ZoneInfo("America/Los_Angeles")
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
WD = "월화수목금토일"; EN_WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
KRX_HOL = {dt.date(*d) for d in [(2026, 12, 25), (2026, 12, 31), (2027, 1, 1), (2027, 2, 8), (2027, 2, 9), (2027, 3, 1), (2027, 5, 5), (2027, 5, 13),
                                 (2027, 6, 3), (2027, 8, 16), (2027, 9, 14), (2027, 9, 15), (2027, 9, 16), (2027, 10, 4), (2027, 10, 11), (2027, 12, 31)]}
NYSE_HOL = {dt.date(*d) for d in [(2026, 11, 26), (2026, 12, 25), (2027, 1, 1), (2027, 1, 18), (2027, 2, 15), (2027, 3, 26), (2027, 5, 31),
                                  (2027, 6, 18), (2027, 7, 5), (2027, 9, 6), (2027, 11, 25), (2027, 12, 24)]}
NYSE_HALF = {dt.date(2026, 11, 27), dt.date(2026, 12, 24), dt.date(2027, 11, 26)}  # 오후 1시(ET) 조기 폐장
HOL_NAME = {dt.date(2026, 11, 26): ("추수감사절", "Thanksgiving"), dt.date(2026, 11, 27): ("추수감사절 다음 날", "Day after Thanksgiving"), dt.date(2026, 12, 24): ("크리스마스 이브", "Christmas Eve"), dt.date(2027, 11, 26): ("추수감사절 다음 날", "Day after Thanksgiving"), dt.date(2026, 12, 25): ("크리스마스", "Christmas"), dt.date(2027, 1, 1): ("새해", "New Year's Day")}


def get(url, **kw):
    hd = {**H, **kw.pop("headers", {})}
    for i in range(3):
        try:
            r = requests.get(url, headers=hd, timeout=25, **kw); r.raise_for_status(); return r
        except Exception:
            if i == 2: raise
            time.sleep(2 + i * 2)


def lab(d, ko=True): return f"{d.month}/{d.day} ({WD[d.weekday()]})" if ko else f"{EN_WD[d.weekday()]}, {d:%b} {d.day}"


# ------------------------------------------------------------------ 시세: Yahoo (미국·해외·선물·원자재·코인)
def yahoo(sym, now, name, unit="", dp=2, kind="pct", session=True):
    """session=True: 마지막으로 '끝난' 정규장 종가와 그날 5분 차트. False(선물·환율·코인): now 시점 값 vs 전일 정산/종가, 최근 24시간 차트."""
    q = urllib.parse.quote(sym)
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}", params={"range": "3mo", "interval": "1d"}).json()["chart"]["result"][0]
    meta = j["meta"]; tz = ZoneInfo(meta["exchangeTimezoneName"]); nl = now.astimezone(tz)
    end = meta.get("currentTradingPeriod", {}).get("regular", {}).get("end")
    close_t = dt.datetime.fromtimestamp(end, tz).time() if end else dt.time(16, 0)
    daily = [(dt.datetime.fromtimestamp(t, tz).date(), c) for t, c in zip(j.get("timestamp", []), j["indicators"]["quote"][0]["close"]) if c is not None]
    done = lambda d: d < nl.date() or (d == nl.date() and nl.time() >= (dt.datetime.combine(d, close_t) + dt.timedelta(minutes=5)).time())
    daily = [x for x in daily if done(x[0])]
    j5 = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}", params={"range": "5d", "interval": "5m", "includePrePost": "false" if session else "true"}).json()["chart"]["result"][0]
    pts = [(dt.datetime.fromtimestamp(t, tz), c) for t, c in zip(j5.get("timestamp", []), j5["indicators"]["quote"][0]["close"]) if c is not None]
    pts = [p for p in pts if p[0] <= nl and daily and abs(p[1] / daily[-1][1] - 1) < .3]
    if session:
        d, last = daily[-1]; prev = daily[-2][1]
        spark = [c for t, c in pts if t.date() == d] or [c for _, c in daily[-20:]]
    else:
        last = pts[-1][1] if pts else daily[-1][1]
        prev = next((c for d, c in reversed(daily) if d < nl.date()), daily[-1][1]) if daily else last
        if daily and daily[-1][0] == nl.date() and len(daily) > 1: prev = daily[-2][1]
        cut = nl - dt.timedelta(hours=20); spark = [c for t, c in pts if t >= cut]
        d = nl.date()
    q = mk(name, last, prev, d, spark, unit, dp, kind)
    q["hist"] = [[k.isoformat(), round(c, 4)] for k, c in daily[-66:]]  # 블로그 상세 차트용 (3개월 일봉)
    return q


def mk(name, last, prev, d, spark, unit="", dp=2, kind="pct"):
    chg = last - prev
    q = {"name": name, "last": round(last, dp), "prev": round(prev, dp), "chg": round(chg, 4), "pct": round(chg / prev * 100, 2) if prev else 0.0,
         "date": d.isoformat(), "unit": unit, "dp": dp, "kind": kind, "spark": thin(spark)}
    if kind == "bp": q["bp"] = round(chg * 100, 1)
    return q


def thin(v, n=60):
    v = [round(x, 4) for x in v if x is not None]
    if len(v) <= n: return v
    step = (len(v) - 1) / (n - 1); return [v[round(i * step)] for i in range(n)]


# ------------------------------------------------------------------ 시세: 네이버 (한국)
def fchart(sym, tf="day", n=40):
    t = get("https://fchart.stock.naver.com/sise.nhn", params={"symbol": sym, "timeframe": tf, "count": n, "requestType": 0}).content.decode("euc-kr", "replace")
    return [a.split("|") for a in re.findall(r'data="([^"]+)"', t)]


def naver(sym, now, name, unit="", dp=2):
    """마지막으로 끝난 한국 정규장(15:30) 종가 + 그날 분봉."""
    nl = now.astimezone(KST)
    daily = [(dt.date(int(a[0][:4]), int(a[0][4:6]), int(a[0][6:8])), float(a[4])) for a in fchart(sym, n=70)]
    daily = [x for x in daily if x[0] < nl.date() or (x[0] == nl.date() and nl.time() >= dt.time(15, 45))]
    d, last = daily[-1]; prev = daily[-2][1]
    spark = []
    if True:  # 하루 차트는 Yahoo 5분봉 (값·등락률은 네이버 그대로)
        try:
            ys = {"KOSPI": "^KS11", "KOSDAQ": "^KQ11"}.get(sym, f"{sym}.KS")
            j5 = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ys)}", params={"range": "5d", "interval": "5m"}).json()["chart"]["result"][0]
            ysp = [c for t, c in zip(j5.get("timestamp", []), j5["indicators"]["quote"][0]["close"]) if c is not None and dt.datetime.fromtimestamp(t, KST).date() == d]
            print("분봉", sym, "Yahoo", len(ysp))
            ysp = [c for c in ysp if abs(c / last - 1) < .15]  # 엉뚱한 값 걸러내기
            if len(ysp) >= 10: spark = ysp + [last]
        except Exception as e: print("Yahoo 분봉 실패", sym, e)
    q = mk(name, last, prev, d, spark or [c for _, c in daily[-20:]], unit, dp)
    q["hist"] = [[k.isoformat(), c] for k, c in daily[-66:]]
    return q


def naver_flows(day):
    """코스피 현물 투자자별 순매수(억원)와 코스피200 선물 투자자별 순매수(억원)."""
    out = {}
    for key, path in (("spot", "KOSPI"), ("fut", "FUT")):
        try:
            j = get(f"https://m.stock.naver.com/api/index/{path}/trend", params={"bizdate": day.strftime("%Y%m%d")}).json()
            print("수급", path, {k: j.get(k) for k in ("bizdate", "foreignValue", "institutionalValue", "personalValue")})
            if j.get("bizdate") == day.strftime("%Y%m%d"):
                N = lambda s: int(str(s).replace(",", "").replace("+", ""))
                out[key] = {"frn": N(j["foreignValue"]), "ins": N(j["institutionalValue"]), "ind": N(j["personalValue"])}
        except Exception as e: print("수급 실패", path, e)
    return out


def naver_ktb(now):
    j = get("https://m.stock.naver.com/front-api/marketIndex/prices", params={"category": "bond", "reutersCode": "KR10YT=RR", "page": 1, "pageSize": 30}).json()
    rows = sorted((dt.date.fromisoformat(r["localTradedAt"][:10]), float(r["closePrice"])) for r in j["result"])
    rows = [r for r in rows if r[0] <= now.astimezone(KST).date()]
    return mk("국고채 10년", rows[-1][1], rows[-2][1], rows[-1][0], [r[1] for r in rows[-20:]], "%", 3, "bp")


def naver_bond_hist(code, now, since):
    """네이버 채권 금리 일별: since까지 거슬러 쪽 넘기며 모음 (형 12/15: 3년 스케일)."""
    rows = {}
    for pg in range(1, 31):  # 한 쪽 최대 30개 (100은 400 오류)
        r = get("https://m.stock.naver.com/front-api/marketIndex/prices", params={"category": "bond", "reutersCode": code, "page": pg, "pageSize": 30}).json().get("result") or []
        for x in r: rows[dt.date.fromisoformat(x["localTradedAt"][:10])] = float(x["closePrice"])
        if not r or min(rows) <= since: break
    print("국고채", code, len(rows), min(rows) if rows else None)
    return sorted((d, v) for d, v in rows.items() if since <= d <= now.astimezone(KST).date())


YC_DAYS = 365 * 3  # 형 12/15: 국채 칸은 3년 스케일


def yield_pair(name, h2, h10, labels, src):
    """2년물·10년물 3년 추이 (한 그래프에 두 선) + 장단기 스프레드. 형 12/15: 최근 두 금리가 거의 만나서 중요."""
    d2, d10 = dict(h2), dict(h10)
    days = sorted(set(d2) & set(d10))
    if len(days) < 20: raise ValueError(f"금리 이력 부족 {len(days)}")
    days = [d for d in days if d >= days[-1] - dt.timedelta(days=YC_DAYS)]
    ser = lambda dd, lab: {"name": lab, "last": round(dd[days[-1]], 3), "prev": round(dd[days[-2]], 3), "bp": round((dd[days[-1]] - dd[days[-2]]) * 100, 1),
                           "hist": [round(dd[d], 3) for d in days]}
    s2, s10 = ser(d2, labels[0]), ser(d10, labels[1])
    sp = lambda i: round((d10[days[i]] - d2[days[i]]) * 100, 1)
    return {"name": name, "date": days[-1].isoformat(), "since": days[0].isoformat(), "dates": [d.isoformat() for d in days], "s2": s2, "s10": s10,
            "spread": sp(-1), "spread_prev": sp(-2), "spread0": sp(0), "src": src}


def kr_yields(now):
    since = now.astimezone(KST).date() - dt.timedelta(days=YC_DAYS + 7)
    return yield_pair("국고채 2년·10년", naver_bond_hist("KR2YT=RR", now, since), naver_bond_hist("KR10YT=RR", now, since), ("2년", "10년"), "네이버 증권")


def us_yields(now, day):
    """미 국채 2년·10년: 3년 이력 = 미 재무부 일별 금리(CSV, 실패 시 FRED DGS2·DGS10), 오늘 마감값 = CNBC 시세(US2Y·US10Y)."""
    h2, h10 = {}, {}
    try:
        for yr in range((day - dt.timedelta(days=YC_DAYS + 7)).year, day.year + 1):
            t = get(f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{yr}/all",
                    params={"type": "daily_treasury_yield_curve", "field_tdr_date_value": yr, "page": "", "_format": "csv"}).text
            rows = [ln.split(",") for ln in t.strip().splitlines()]; hd = [c.strip('"') for c in rows[0]]; i2, i10 = hd.index("2 Yr"), hd.index("10 Yr")
            for a in rows[1:]:
                try: d = dt.datetime.strptime(a[0].strip('"'), "%m/%d/%Y").date(); h2[d] = float(a[i2]); h10[d] = float(a[i10])
                except (ValueError, IndexError): pass
        print("재무부 금리", len(h2), max(h2) if h2 else None)
    except Exception as e: print("재무부 금리 실패 → FRED", e)
    if len(h2) < 20:
        t = get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": "DGS2,DGS10", "cosd": (day - dt.timedelta(days=YC_DAYS + 7)).isoformat()}).text
        for ln in t.strip().splitlines()[1:]:
            a = ln.split(",")
            try: d = dt.date.fromisoformat(a[0]); h2[d] = float(a[1]); h10[d] = float(a[2])
            except (ValueError, IndexError): pass
    h2 = {d: v for d, v in h2.items() if d <= day}; h10 = {d: v for d, v in h10.items() if d <= day}
    try:
        j = get("https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol",
                params={"symbols": "US2Y|US10Y", "requestMethod": "itv", "noform": "1", "partnerId": "2", "fund": "1", "exthrs": "1", "output": "json", "events": "1"}).json()
        qs = {q["symbol"]: q for q in j["FormattedQuoteResult"]["FormattedQuote"]}
        num = lambda q: float(re.sub(r"[^0-9.\-]", "", q["last"]))
        print("CNBC 금리", {k: (v.get("last"), v.get("last_time")) for k, v in qs.items()})
        lt = dt.date.fromisoformat(qs["US10Y"]["last_time"][:10])
        if lt == day: h2[day], h10[day] = num(qs["US2Y"]), num(qs["US10Y"])
    except Exception as e: print("CNBC 금리 실패 (재무부 값만 씀)", e)
    return yield_pair("U.S. Treasury", sorted(h2.items()), sorted(h10.items()), ("2-yr", "10-yr"), "U.S. Treasury, CNBC")


def k200_dual(day):
    """형 12/15: 코스피200 선물 칸에 코스피200(현물)도 같이. 08:45~15:45 5분 칸에 맞춘 두 줄 (없는 칸은 None)."""
    k = day.strftime("%Y%m%d"); out = {}
    for key, url in (("fut", "https://api.stock.naver.com/chart/domestic/futures/FUT/minute"), ("spot", "https://api.stock.naver.com/chart/domestic/index/KPI200/minute")):
        try:
            j = get(url, headers={"Referer": "https://m.stock.naver.com/"}).json()
            pts = {}
            for r in j:
                t = str(r.get("localDateTime", ""))
                if t.startswith(k) and r.get("currentPrice"):
                    m = int(t[8:10]) * 60 + int(t[10:12]); pts[(m - 525) // 5] = float(r["currentPrice"])  # 08:45 = 0번 칸
            print("K200 분봉", key, len(j), "→", len(pts)); out[key] = pts
        except Exception as e: print("K200 분봉 실패", key, e)
    if len(out.get("spot") or {}) < 20 or len(out.get("fut") or {}) < 20: return None
    return {key: [round(out[key][i], 2) if i in out[key] else None for i in range(85)] for key in ("fut", "spot")}


def naver_fut_intraday(day, last):
    """코스피200 선물 그날 분봉 (네이버 차트 API, 08:45~15:45)."""
    j = get("https://api.stock.naver.com/chart/domestic/futures/FUT/minute", headers={"Referer": "https://m.stock.naver.com/"}).json()
    k = day.strftime("%Y%m%d")
    pts = [float(r["currentPrice"]) for r in j if str(r.get("localDateTime", "")).startswith(k) and r.get("currentPrice")]
    pts = [v for v in pts if abs(v / last - 1) < .06]
    print("선물 분봉", len(j), "→ 그날", len(pts))
    return thin(pts) + [last] if len(pts) >= 20 else []


def naver_program(day):
    """코스피 프로그램 매매 순매수(억원): 차익 · 비차익 · 전체. 네이버 지수 통합 정보 (당일만)."""
    p = get("https://m.stock.naver.com/api/index/KOSPI/integration").json().get("programTrendInfo") or {}
    print("프로그램", p)
    if p.get("bizdate") != day.strftime("%Y%m%d"): return None
    N = lambda x: int(str(x).replace(",", "").replace("+", ""))
    return {"arb": N(p["indexDifferenceReal"]), "non": N(p["indexBiDifferenceReal"]), "tot": N(p["indexTotalReal"])}


def k200_basis(day):
    fut = {a[0][:8]: float(a[4]) for a in fchart("FUT", n=10)}; spot = {a[0][:8]: float(a[4]) for a in fchart("KPI200", n=10)}
    k = day.strftime("%Y%m%d")
    if k in fut and k in spot: return {"fut": fut[k], "spot": spot[k], "basis": round(fut[k] - spot[k], 2)}


# ------------------------------------------------------------------ 반도체 현물가 (이 채널의 메인): D램 현물 · GPU 임대료
DX_ITEMS = [("DDR5 16Gb (2Gx8) 4800/5600", "DDR5 16Gb"), ("DDR4 16Gb (2Gx8) 3200", "DDR4 16Gb"), ("DDR4 8Gb (1Gx8) 3200", "DDR4 8Gb"), ("MLC 64Gb 8GBx8", "NAND 64Gb")]


def back(series, d, days):
    t = d - dt.timedelta(days=days); old = [v for k, v in series if k <= t]
    return old[-1] if old else None


def chg_n(series, d, days):
    o = back(series, d, days); last = series[-1][1]
    return round((last / o - 1) * 100, 2) if o else None


def dramx():
    """DRAMeXchange 첫 화면 표: 품목 → (세션 평균가, 세션 변동 %), 업데이트 시각."""
    h = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", get("https://www.dramexchange.com/").text))
    h = re.sub(r"(\| ?)+", "|", h)
    out = {}
    for label, name in DX_ITEMS:
        m = re.search(re.escape(label) + r" ?\|([\d.]+)\|([\d.]+)\|([\d.]+)\|([\d.]+)\|([\d.]+)\|(-?[\d.]+) ?%", h)
        if m: out[name] = (float(m.group(5)), float(m.group(6)))
    up = re.search(r"DRAM Spot Price\|Last Update: ?([A-Za-z]{3})\.(\d+) (\d{4}) (\d\d):(\d\d)", h)
    when = dt.datetime.strptime(f"{up.group(1)} {up.group(2)} {up.group(3)} {up.group(4)}:{up.group(5)}", "%b %d %Y %H:%M").replace(tzinfo=ZoneInfo("Asia/Taipei")) if up else None
    print("DRAMeXchange", when, out)
    return out, when


DRAM_LOG = Path(__file__).parent / "out" / "dram-ddr5-hist.json"  # 12/12: qpx.kr 이력 페이지 폐쇄(410) → 매일 DRAMeXchange 값을 직접 쌓음


def dram_hist():
    """DDR5 16Gb 일별 이력 [(date, 평균가)] — 우리 저장소에 쌓은 기록."""
    j = json.loads(DRAM_LOG.read_text())
    return sorted((dt.date.fromisoformat(a), float(v)) for a, v in j["hist"])


def dram_log(d, last):
    """오늘 값을 이력에 추가/갱신 (같은 날은 덮어씀, 1년치만 유지)."""
    try:
        j = json.loads(DRAM_LOG.read_text()) if DRAM_LOG.exists() else {"name": "DDR5 16Gb (2Gx8) 4800/5600", "hist": []}
        h = {a: v for a, v in j["hist"]}; h[d.isoformat()] = round(last, 4)
        cut = (d - dt.timedelta(days=400)).isoformat()
        j["hist"] = sorted([a, v] for a, v in h.items() if a >= cut)
        DRAM_LOG.write_text(json.dumps(j, ensure_ascii=False, indent=0))
    except Exception as e: print("D램 이력 저장 실패", e)


def drams(now):
    """메인 = DDR5 16Gb (지금 게시된 세션 평균 + 3개월 차트), 나머지 품목은 값과 세션 변동."""
    try: tab, when = dramx()
    except Exception as e: print("DRAMeXchange 실패", e); tab, when = {}, None
    ser = safe(dram_hist) or []
    out = []
    if "DDR5 16Gb" in tab:
        last, pc = tab["DDR5 16Gb"]; d = (when or now).astimezone(KST).date()
        hist = [x for x in ser if x[0] < d] + [(d, last)]
        dram_log(d, last)
    elif ser:
        hist = ser; d, last = ser[-1]; pc = None
    else: hist = []
    if hist:
        prev = last / (1 + pc / 100) if pc is not None else hist[-2][1]
        win = [v for k, v in hist if k > d - dt.timedelta(days=92)]
        q = mk("DDR5 16Gb", last, prev, d, win, "$", 3)
        q.update(w1=chg_n(hist, d, 7), m1=chg_n(hist, d, 30), since=(d - dt.timedelta(days=91)).isoformat(), full="DDR5 16Gb (2Gx8) 4800/5600")
        out.append(q)
    for name in ("DDR4 16Gb", "DDR4 8Gb", "NAND 64Gb"):
        if name in tab:
            v, pc = tab[name]; out.append(mk(name, v, v / (1 + pc / 100), (when or now).date(), [], "$", 3))
    return out


def gpu(now):
    # 12/28 07:03 KST 서버가 잠깐 502 → GPU 칸이 통째로 빠짐(형 "gpu가 왜빠졌어?"). 몇 분 더 기다리며 다시 시도.
    for i, wait in enumerate((0, 20)):  # 대체 자료(Compute Screener)가 있어서 짧게
        time.sleep(wait)
        try: j = get("https://gpu-index.semianalysis.com/api/public-data").json(); break
        except Exception as e:
            print("  GPU 지수 다시 시도:", type(e).__name__, e)
            if i == 1: raise
    rows = [(parsedate_to_datetime(r["date"]).date(), r) for r in j["index"]]
    rows = [x for x in rows if x[0] <= now.astimezone(dt.timezone.utc).date()]
    out = []
    for key, name in (("h100", "H100"), ("b200", "B200"), ("a100", "A100")):
        ser = [(k, r[key]) for k, r in rows if r.get(key)]
        if len(ser) < 3: continue
        d = ser[-1][0]; win = [v for k, v in ser if k > d - dt.timedelta(days=92)]
        q = mk(name, ser[-1][1], ser[-2][1], d, win, "$", 2)
        q.update(w1=chg_n(ser, d, 7), m1=chg_n(ser, d, 30), since=(d - dt.timedelta(days=91)).isoformat(), per="/hr")
        out.append(q)
    return out


def gpu_cs(now, j=None):
    """대체 자료: Compute Screener 일일 GPU 임대가 지수 (CC BY 4.0, 출처 표시 필요). SemiAnalysis가 안 될 때만 (형 12/28 '다른 사이트엔 없어?').
    값 기준이 SemiAnalysis와 달라서 등락·그래프는 이 자료 안에서만 계산."""
    j = j or get("https://computescreener.com/data/series.json").json()
    today = now.astimezone(dt.timezone.utc).date(); out = []
    for key, name in (("H100", "H100"), ("B200", "B200"), ("A100", "A100")):
        ser = sorted((dt.date.fromisoformat(e["d"]), float(e["v"])) for e in (j.get(key) or []) if e.get("v") is not None and e.get("d"))
        ser = [x for x in ser if x[0] <= today]
        if len(ser) < 3: continue
        d = ser[-1][0]; win = [v for k, v in ser if k > d - dt.timedelta(days=92)]
        q = mk(name, ser[-1][1], ser[-2][1], d, win, "$", 2)
        q.update(w1=chg_n(ser, d, 7), m1=chg_n(ser, d, 30), since=(d - dt.timedelta(days=91)).isoformat(), per="/hr")
        out.append(q)
    return out


def last_gpu():
    """12/27~28 SemiAnalysis GPU 지수 서버가 계속 502 → GPU 칸이 통째로 빠짐(형 '또 안나갔어').
    그럴 땐 저장소에 남은 지난 카드(out/*.json)에서 가장 최근 GPU 값을 찾아 그 날짜 기준으로 보여 준다."""
    import glob, json
    def find(o):
        if isinstance(o, dict):
            if o.get("type") == "chips" and o.get("gpu"): return o["gpu"]
            o = list(o.values())
        if isinstance(o, list):
            for v in o:
                r = find(v)
                if r: return r
    fs = [f for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "*.json")) if re.search(r"\d{4}-\d{2}-\d{2}", f)]
    best, bf = [], ""
    for f in fs:  # 파일 날짜가 아니라 GPU 값 자체의 날짜가 가장 최근인 것 (12/26 카드끼리도 12/25·12/26 값이 섞여 있음)
        try: g = find(json.load(open(f, encoding="utf-8")))
        except Exception: continue
        if g and (g[0].get("date") or "") > (best[0].get("date") or "" if best else ""): best, bf = g, f
    if best: print("  GPU: 지난 카드 값 사용", os.path.basename(bf), best[0].get("date"))
    return best


def chips(now, ko, kind="morning"):
    if kind != "morning": return None  # 반도체 현물가·GPU는 모닝 브리프에만
    dr = (safe(drams, now) or [])[:1]  # D램은 DDR5 하나만
    gp = safe(gpu, now) or []
    old = False; src = "SemiAnalysis GPU Index"
    if not gp:
        gp = safe(gpu_cs, now) or []
        if gp: src = "Compute Screener (CC BY 4.0)"
    if not gp: gp = last_gpu(); old = bool(gp)
    if not dr and not gp: return None
    if old:
        d = gp[0].get("date") or ""
        if d: m, dd = int(d[5:7]), int(d[8:10]); src += f" · {m}/{dd} 기준" if ko else f" · as of {m}/{dd}"
    return {"type": "chips", "title": "반도체 현물가" if ko else "Chip spot prices", "small": ("DRAMeXchange · " if dr else "") + src,
            "dram": dr, "gpu": gp}


# ------------------------------------------------------------------ 오늘 날씨 (모닝 브리프 머리에): Open-Meteo, 무료
def sky(code, ko):
    if code >= 95: return ("천둥번개" if ko else "Storms"), "storm"
    if code in (71, 73, 75, 77, 85, 86): return ("눈" if ko else "Snow"), "snow"
    if code >= 51: return ("비" if ko else "Rain"), "rain"
    if code in (45, 48): return ("안개" if ko else "Fog"), "fog"
    if code == 0: return ("맑음" if ko else "Sunny"), "sun"
    if code in (1, 2): return ("구름 조금" if ko else "Some clouds"), "part"
    return ("흐림" if ko else "Cloudy"), "cloud"


def today_wx(region, day, when="today"):
    import weather
    r = weather.REGIONS[region]; ko = region == "kr"
    key = os.environ.get("OPEN_METEO_API_KEY", "").strip()
    params = {"latitude": r["lat"], "longitude": r["lon"], "timezone": r["tz"],
              "start_date": day.isoformat(), "end_date": day.isoformat(), "temperature_unit": "celsius" if ko else "fahrenheit",
              "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"}
    # 날씨는 카드 필수 칸: 유료 키 주소 → 무료 주소 순서로, 429(요청 많음)면 조금씩 더 기다렸다 다시 (12/4 미국 마감에 날씨 칸이 빠졌음)
    hosts = (["https://customer-api.open-meteo.com"] if key else []) + ["https://api.open-meteo.com"]
    j, last = None, None
    for wait in (0, 10, 30, 60):
        time.sleep(wait)
        for h in hosts:
            try:
                j = get(f"{h}/v1/forecast", params={**params, **({"apikey": key} if "customer" in h else {})}).json()["daily"]; break
            except Exception as e: last = e
        if j: break
    if j is None: raise last
    code = int(j["weather_code"][0] or 0); txt, ic = sky(code, ko)
    hi, lo, rain = j["temperature_2m_max"][0], j["temperature_2m_min"][0], int(j["precipitation_probability_max"][0] or 0)
    if rain >= 60 and ic in ("sun", "part", "cloud", "fog"): txt, ic = ("비 소식" if ko else "Rain likely"), "rain"
    hc, lc = (hi, lo) if ko else ((hi - 32) / 1.8, (lo - 32) / 1.8)
    pose = ("w08" if code >= 95 else "w10" if code in (71, 73, 75, 77, 85, 86) else "w06" if rain >= 60 else "w05" if rain >= 40 else "w18" if code in (45, 48)
            else "w16" if hc >= 33 else "w13" if lc <= -5 else "w14" if lc <= 2 else "w15" if hc >= 28 and code <= 1 else {0: "w00", 1: "w01", 2: "w02", 3: "w04"}.get(code, "w03"))
    return {"city": r["city"] if ko else "LA", "sky": txt, "icon": ic, "hi": round(j["temperature_2m_max"][0]), "lo": round(j["temperature_2m_min"][0]),
            "rain": rain, "unit": r["unit"], "pose": pose,
            "when": ({"today": "오늘", "tomorrow": "내일"} if ko else {"today": "Today", "tomorrow": "Tomorrow"})[when]}


# ------------------------------------------------------------------ 뉴스 3줄 · 레드덴바 한마디 (Gemini, 실패하면 빼거나 규칙 문장)
def _gnews_raw(q, ko):
    url = (f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=ko&gl=KR&ceid=KR:ko" if ko
           else f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en")
    items = []
    try: root = ET.fromstring(get(url).content)
    except Exception as e: print("구글 뉴스 실패", type(e).__name__); return items
    for it in root.iter("item"):
        t = it.findtext("title") or ""; src = it.findtext("source") or ""
        try: pub = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception: continue
        items.append({"title": re.sub(r"\s+-\s+[^-]+$", "", t).strip(), "src": src, "pub": pub, "url": it.findtext("link") or ""})
    return items


def gnews(q, ko, d0, d1):
    # 12/9 KR 모닝: after:/before: 검색이 0건으로 와서 뉴스 칸이 통째로 빠짐 → 0~2건이면 when:Nd로 한 번 더, 그래도 적으면 짧은 검색어로
    days = max(1, (d1 - d0).days + 1)
    items = _gnews_raw(f"{q} after:{d0.isoformat()} before:{(d1 + dt.timedelta(days=1)).isoformat()}", ko)
    print("구글 뉴스 1차", len(items))
    if len(items) < 8:
        time.sleep(2); more = _gnews_raw(f"{q} when:{days + 1}d", ko); print("구글 뉴스 2차", len(more)); items += more
    if len(items) < 8:
        short = " OR ".join(q.split(" OR ")[:3])
        time.sleep(2); more = _gnews_raw(f"{short} when:{days + 1}d", ko); print("구글 뉴스 3차", len(more)); items += more
    seen, out = set(), []
    for it in items:
        k = it["title"][:40]
        if k in seen: continue
        seen.add(k); out.append(it)
    return out


def gem(prompt, temp=0.4):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key: raise RuntimeError("GEMINI_API_KEY 없음")
    from books import models  # 다른 시리즈와 같은 모델 고르기 (빠른 flash-lite 먼저)
    ms = models(key)
    last = None
    for m in (ms[:3] * 2):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key}, timeout=35,
                              json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": temp, "responseMimeType": "application/json"}})
        except requests.RequestException as e: last = f"{m} {type(e).__name__}"; continue
        if not r.ok: last = f"{m} {r.status_code}"; continue
        try: return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e: last = f"{m} {e}"
    raise RuntimeError(f"Gemini 실패: {last}")


NEWS_Q = {("kr", "morning"): "뉴욕증시 OR 미국증시 OR 연준 OR 파월 OR 미국 국채 OR 엔비디아 OR 국제유가 OR 트럼프", ("kr", "close"): "코스피 OR 증시 OR 한국은행 OR 환율 OR 반도체",
          ("us", "morning"): "stocks OR futures OR Fed OR earnings OR economy",
          ("kr", "wrap"): "코스피 OR 뉴욕증시 OR 연준 OR 한국은행 OR 반도체 OR 환율", ("us", "wrap"): "Wall Street week OR stocks OR Fed OR earnings OR Treasury yields", ("us", "close"): "stocks OR Wall Street OR Fed OR earnings OR Treasury yields"}


def news3(region, kind, now, facts):
    ko = region == "kr"; nl = now.astimezone(KST if ko else ET_)
    hrs = 7 * 24 if kind == "wrap" else 30
    items = [it for it in gnews(NEWS_Q[(region, kind)], ko, nl.date() - dt.timedelta(days=7 if kind == "wrap" else 1), nl.date()) if now - dt.timedelta(hours=hrs) <= it["pub"] <= now]
    items = items[:60]
    print("뉴스 후보", len(items))
    if len(items) < 3: return []
    lst = "\n".join(f"[{i}] {it['title']} ({it['src']}, {it['pub'].astimezone(KST if ko else ET_):%m/%d %H:%M})" for i, it in enumerate(items))
    p = f"""You write the news section of a {'Korean' if ko else 'US'} {'weekly recap (the biggest market stories of the past week)' if kind == 'wrap' else 'morning' if kind == 'morning' else 'market close'} market brief for investors.
Market numbers for context (already shown elsewhere, do not repeat them as news): {json.dumps(facts, ensure_ascii=False)}
From the headlines below pick the 4 most important, distinct TOPICS that explain what moved markets or matters for investors (central bank, macro data, policy, trade, industry/semiconductor news, big company news).
Several headlines about the same topic count as ONE topic: list all their indexes in "i".
SKIP market-mechanics notices and index recaps (sidecar, circuit breaker, "index fell X%", "foreigners sold", trading halts), opinion, ads, stock tips, crypto hype, celebrity, duplicates.
For each topic write:
"head" = short headline (max {'18 Korean characters' if ko else '42 characters'}),
"line" = one short plain sentence with the key point (max {'20 Korean characters' if ko else '40 characters'}; it sits next to the headline on one line, so do not repeat the headline),
"desc" = 1-2 sentences (max {'60 Korean characters' if ko else '130 characters'}) explaining what happened and why it matters, combining facts from that topic's headlines.
Use ONLY facts stated in the headlines you picked. Never invent numbers, names or details. Write in {'Korean (뉴스 문체, ~했다/~한다)' if ko else 'plain English'}.
Return JSON: {{"items":[{{"i":[index,...],"head":"...","line":"...","desc":"..."}}]}}
Headlines:
{lst}"""
    out = []
    bad = re.compile(r"사이드카|서킷브레이커|sidecar|circuit breaker", re.I)
    for x in gem(p, 0.2).get("items", [])[:4]:
        ii = x["i"] if isinstance(x["i"], list) else [x["i"]]; it = items[int(ii[0])]
        if bad.search(x.get("head", "") + x.get("line", "")): continue
        out.append({"head": x["head"].strip(), "line": x["line"].strip(), "desc": (x.get("desc") or "").strip(), "src": it["src"], "url": it.get("url", "")})
    return out


def quip(region, kind, facts, mood):
    ko = region == "kr"
    try:
        p = f"""You are Red Denva, a sleepy, deadpan red panda who posts a daily {'Korean' if ko else 'US'} stock market brief.
Write ONE short comment about {"this week's numbers" if kind == "wrap" else "next week's schedule (pick the one event that matters most)" if kind == "ahead" else "today's numbers"} below: dry, witty, specific to the numbers (mention one concrete thing), never cheesy, no emojis, no hashtags, no investment advice, no predictions.
Write numbers exactly as digits with the % sign (e.g. "-8.75%", "$3.50"), never spelled out in words.
Sound like a real person who trades, not an AI: plain words, no forced metaphors, no exclamation marks.
Clean, polished language only: no slang, no profanity or near-profanity (e.g. never 졸라/존나/개-), nothing a brand account would regret.
{'Korean, casual polite (~요), max 30 characters.' if ko else 'English, max 55 characters.'}
Mood: {mood}. Numbers: {json.dumps(facts, ensure_ascii=False)}
Return JSON {{"text":"..."}}"""
        t = gem(p, 0.8)["text"].strip().strip('"“”')
        if re.search(r"졸라|존나|졸나|ㅈㄴ|씨발|시발|개빡|damn|hell|shit|fuck", t, re.I): raise ValueError(f"말투 걸러냄: {t}")
        if re.search(r"퍼센트|프로|percent", t, re.I): raise ValueError(f"숫자를 글자로 씀: {t}")
        if 4 <= len(t) <= (36 if ko else 66): return t
    except Exception as e: print("한마디 Gemini 실패 → 규칙 문장", e)
    return RULE[region][mood]


RULE = {"kr": {"surge": "다들 신났어요. 저는 그냥 누워서 볼게요.", "up": "무난하게 올랐어요. 커피는 제가 안 사요.", "flat": "거의 제자리예요. 시장도 졸린가 봐요.",
               "down": "살짝 빠졌어요. 이불 밖은 위험해요.", "plunge": "많이 빠졌어요. 오늘은 앱을 안 여는 것도 방법이에요.", "holiday": "미국은 쉬었어요. 저도 쉬고 싶어요."},
        "us": {"surge": "Everyone's thrilled. I'll be lying down.", "up": "A decent day up. I'm still not buying coffee.", "flat": "Basically flat. Even the market looks sleepy.",
               "down": "A bit lower. Staying under the blanket.", "plunge": "Rough one. Maybe don't open the app today.", "holiday": "Markets took the day off. Respect."}}


def mood_of(p):
    return "surge" if p >= 1.5 else "up" if p >= 0.4 else "flat" if p > -0.4 else "down" if p > -1.5 else "plunge"


POSE = {"surge": "a04", "up": "a16", "flat": "a05", "down": "a15", "plunge": "a10", "holiday": "a22"}


# ------------------------------------------------------------------ 브리프별 내용
def safe(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: print("  건너뜀:", a[1] if len(a) > 1 else a, type(e).__name__, e); return None


def k200_night(now):
    """코스피200 야간선물 (KRX 야간장 18:00~06:00). 트레이딩뷰 KRX:K2I1! — 값은 야간장 종가, 등락은 정규장 종가 대비 (20분 지연)."""
    r = requests.post("https://scanner.tradingview.com/futures/scan", timeout=20, headers={**H, "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"},
                      json={"symbols": {"tickers": ["KRX:K2I1!"]}, "columns": ["close", "change_abs", "open"]})
    r.raise_for_status(); d = r.json()["data"][0]["d"]; last, chg, op = d
    print("야간선물", d)
    if last is None or chg is None or op is None: return None  # 야간장 없음(휴장)
    et = now.astimezone(KST) - dt.timedelta(hours=7)  # 07시 기준 → 전날 밤 세션
    q = mk("코스피200 야간선물", last, last - chg, et.date(), [], "", 2); q["hl"] = True
    return q


def kr_morning(now):
    us = lambda s, n, **k: safe(yahoo, s, now, n, **k)
    idx = [x for x in (us("^GSPC", "S&P 500"), us("^IXIC", "나스닥"), us("^SOX", "필라델피아 반도체")) if x]
    chips = [x for x in (us("NVDA", "엔비디아", unit="$"), us("MU", "마이크론", unit="$"), safe(naver, "005930", now, "삼성전자", "원", 0), safe(naver, "000660", now, "SK하이닉스", "원", 0),
                         us("TSM", "TSMC", unit="$"), us("AVGO", "브로드컴", unit="$")) if x]
    night = safe(k200_night, now)  # 형: 한국 모닝에선 야간선물이 중요
    koru = us("KORU", "KORU 한국 3배", unit="$")
    pre = [q for q in (night, koru) if q]
    for q in pre: q["hl"] = True
    macro = [x for x in (us("EWY", "한국 ETF(EWY)", unit="$"), us("KRW=X", "원/달러", unit="원", session=False),
                         us("^TNX", "美 국채 10년", unit="%", dp=3, kind="bp"), us("^VIX", "VIX", kind="pt"),
                         us("CL=F", "WTI 유가", unit="$", session=False), us("GC=F", "금", unit="$", dp=1, session=False)) if x]
    usd = dt.date.fromisoformat(idx[0]["date"])
    et = now.astimezone(ET_)  # 한국 07시 = 뉴욕 전날 17시 → 방금 끝난 미국 장은 뉴욕 날짜 그대로
    exp = (et if et.hour >= 16 else et - dt.timedelta(days=1)).date()
    nightly = exp
    while exp.weekday() >= 5: exp -= dt.timedelta(days=1)
    when = "간밤" if exp == nightly else f"{WD[exp.weekday()]}요일"  # 주말 지나면 '간밤'이 아니라 '금요일'
    hol = exp in NYSE_HOL and usd < exp
    half = exp in NYSE_HALF and usd == exp
    lead = max(idx, key=lambda q: abs(q["pct"]))
    facts = {q["name"]: f"{q['pct']:+.2f}%" for q in pre + idx + chips[:4]}
    mood = "holiday" if hol else mood_of(idx[1]["pct"] if len(idx) > 1 else idx[0]["pct"])
    d = {"region": "kr", "kind": "morning", "title": "모닝 브리프", "kicker": "MORNING BRIEF",
         "sub": (f"미국 {HOL_NAME.get(exp, ('휴장',))[0]} 휴장 · {lab(usd)} 종가 기준" if hol else f"{lab(usd)} 미국 장 마감 기준"),
         "mood": mood, "pose": POSE[mood], "facts": facts,
         "sections": [{"type": "mini", "title": "간밤 시장" if pre else "간밤 미국 증시", "small": "주황 = 오늘 한국 장 미리보기" if pre else "",
                       "items": pre + [q for q in idx if q["name"] != "필라델피아 반도체"] + [q for q in macro if q["name"] in ("美 국채 10년", "VIX", "WTI 유가", "금")], "cols": 4 if pre else 3, "spark": True},
                      {"type": "rows", "title": "반도체 종목", "items": chips, "card": False}],
         "hook": {"kicker": "간밤 미국", "lines": [f"{q['name'].replace('필라델피아 ', '').replace('코스피200 ', '')} {pct_rich(q['pct'])}" for q in ([night] if night else []) + idx[1:3]][:2] if not hol else ["미국 증시", "[[acc:휴장]]"]},
         "foot": "자료: Yahoo Finance, 네이버 증권"}
    # 형: 휴장이면 휴장이라고 크게 (헷갈리니까)
    if hol:
        d["closed"] = {"big": f"{when} 미국 증시 휴장", "small": f"{HOL_NAME.get(exp, ('휴장',))[0]} · 아래 숫자는 {lab(usd)} 종가"}
        d["sections"][0]["title"] = f"미국 증시 · {lab(usd)} 종가 (간밤 휴장)"; d["facts"]["간밤 미국 증시"] = f"휴장 ({HOL_NAME.get(exp, ('휴일',))[0]}) — 숫자는 {lab(usd)} 종가"
    elif half:
        d["closed"] = {"big": f"{when} 미국 증시 조기 폐장", "small": f"{HOL_NAME.get(exp, ('',))[0]} · 오후 1시(뉴욕) 마감"}
        d["facts"]["간밤 미국 증시"] = "조기 폐장 (오후 1시 마감, 거래 한산)"
    return d


def kr_close(now):
    kospi = naver("KOSPI", now, "코스피"); day = dt.date.fromisoformat(kospi["date"])
    kosdaq = safe(naver, "KOSDAQ", now, "코스닥")
    sam = safe(naver, "005930", now, "삼성전자", "원", 0); hyn = safe(naver, "000660", now, "SK하이닉스", "원", 0)
    fl = naver_flows(day); bs = safe(k200_basis, day); prg = safe(naver_program, day); ktb = safe(naver_ktb, now)
    yc = safe(kr_yields, now)  # 형 12/15: 국고채 2년·10년 3년 한 그래프 (하이닉스 칸 자리)
    usdkrw = safe(yahoo, "KRW=X", now, "원/달러", unit="원", session=False)  # 릴스 지표 한 장용 (카드엔 안 씀)
    fut = None
    try:
        fd = [(a[0][:8], float(a[4])) for a in fchart("FUT", n=5)]; fd = [x for x in fd if x[0] <= day.strftime("%Y%m%d")]
        fut = mk("코스피200 선물", fd[-1][1], fd[-2][1], day, safe(naver_fut_intraday, day, fd[-1][1]) or [], "", 2)
    except Exception as e: print("선물 실패", e)
    dual = safe(k200_dual, day) if fut and bs else None
    if dual:  # 선물 칸 = 선물·현물 두 줄 + 베이시스
        fut.update(dual=dual, basis=bs)
    side = []
    if ktb: side.append(ktb)
    if bs: side.append({"name": "K200 베이시스", "last": bs["basis"], "dp": 2, "unit": "pt", "kind": "text", "text": f"선물 {bs['fut']:.2f} · 현물 {bs['spot']:.2f}", "sign": True})
    mood = mood_of(kospi["pct"])
    facts = {"코스피": f"{kospi['last']:,.2f} ({kospi['pct']:+.2f}%)", **({"코스닥": f"{kosdaq['pct']:+.2f}%"} if kosdaq else {}),
             **{q["name"]: f"{q['pct']:+.2f}%" for q in (sam, hyn) if q},
             **({"K200 선물 외국인(억원)": fl["fut"]["frn"]} if fl.get("fut") else {}), **({"K200 베이시스": bs["basis"]} if bs else {}),
             **({"프로그램 순매수(억원)": prg["tot"]} if prg else {})}
    secs = [{"type": "charts", "title": "장중 흐름", "small": "지수 · 반도체 대장주", "items": [q for q in (kospi, kosdaq, fut, sam, hyn) if q], "stack": side, "hero": kospi}]
    if yc:  # 카드에선 하이닉스·국고채 10년·베이시스 칸 → 금리 그래프 (하이닉스는 릴스에 그대로, 베이시스는 수급 제목 옆)
        secs[0].update(wide=yc, card_n=len([q for q in (kospi, kosdaq, fut, sam) if q]), small="지수 · 삼성전자 · 국고채 금리")
        facts["국고채 2년·10년"] = f"{yc['s2']['last']:.3f}% · {yc['s10']['last']:.3f}% (차이 {yc['spread']:+.1f}bp, 3년 전 {yc['spread0']:+.1f}bp)"
    rows = []
    if fl.get("fut"): rows.append(["코스피200 선물", fl["fut"]])
    if prg: rows.append(["프로그램 매매", prg])
    if rows: secs.append({"type": "flows", "title": "수급", "small": "순매수 · 억원", "rows": rows,
                          **({"pill": {"n": "K200 베이시스", "v": f"{bs['basis']:+.2f}", "s": f"선물 {bs['fut']:.2f} · 현물 {bs['spot']:.2f}"}} if yc and bs and not dual else {})})
    if fl.get("fut"):
        f = fl["fut"]; b = "frn"  # 형: 선물은 외국인만 중요 → 항상 외국인
        hl = [f"코스피 {pct_rich(kospi['pct'])}", f"선물 외인 [[{'up' if f[b] > 0 else 'dn'}:{f[b]:+,}억]]"]
    else: hl = [f"코스피 {pct_rich(kospi['pct'])}"]
    return {"region": "kr", "kind": "close", "title": "마감 브리프", "kicker": "CLOSING BRIEF", "sub": f"{lab(day)} 한국 장 마감 15:30 기준",
            "mood": mood, "pose": POSE[mood], "facts": facts, "sections": secs, "hero": kospi, "flows": fl, "prog": prg, "ind": [q for q in (usdkrw, ktb) if q],
            "hook": {"kicker": f"{lab(day)} 마감", "lines": hl}, "foot": "자료: 네이버 증권, Yahoo Finance", "yc": yc}


def us_morning(now):
    y = lambda s, n, **k: safe(yahoo, s, now, n, **k)
    fut = [x for x in (y("ES=F", "S&P 500 futures", session=False), y("NQ=F", "Nasdaq 100 futures", session=False), y("YM=F", "Dow futures", session=False, dp=0)) if x]
    idx = [x for x in (y("^GSPC", "S&P 500"), y("^IXIC", "Nasdaq"), y("^DJI", "Dow", dp=0), y("^SOX", "Chips (SOX)")) if x]
    world = [x for x in (y("^N225", "Japan Nikkei", dp=0), y("^HSI", "Hang Seng", dp=0),
                         y("^STOXX50E", "Euro Stoxx 50"), y("^GDAXI", "Germany DAX", dp=0), y("^FTSE", "UK FTSE 100", dp=0)) if x]
    macro = [x for x in (y("^TNX", "10-yr Treasury", unit="%", dp=3, kind="bp"), y("^VIX", "VIX", kind="pt"), y("CL=F", "WTI crude", unit="$", session=False),
                         y("GC=F", "Gold", unit="$", dp=1, session=False), y("BTC-USD", "Bitcoin", unit="$", dp=0, session=False), y("DX-Y.NYB", "Dollar index", session=False)) if x]
    chipst = [x for x in (y("NVDA", "Nvidia", unit="$"), y("MU", "Micron", unit="$"), y("AVGO", "Broadcom", unit="$"), y("TSM", "TSMC", unit="$")) if x]
    nl = now.astimezone(ET_); usd = dt.date.fromisoformat(idx[0]["date"])
    lead = fut[0] if fut else idx[0]
    mood = mood_of(lead["pct"] * 2)  # 선물은 변동이 작아서 2배로 본다
    facts = {q["name"]: f"{q['pct']:+.2f}%" for q in fut + idx[:2]}  # 형: 미국판엔 코스피 같은 해외 지수 빼기 (미국인은 모름)
    return {"region": "us", "kind": "morning", "title": "Morning Brief", "kicker": "MORNING BRIEF",
            "sub": f"Futures {nl:%-I:%M} a.m. ET · closes {usd:%-m/%-d}", "mood": mood, "pose": "a05" if mood == "flat" else POSE[mood], "facts": facts,
            "sections": [{"type": "mini", "title": "Futures right now", "items": fut[:2] + [q for q in macro if q["name"] in ("10-yr Treasury", "WTI crude", "VIX", "Gold")], "cols": 3, "spark": True},
                         {"type": "rows", "title": f"Chip stocks · {lab(usd, False)} close", "items": chipst, "card": False}],
            "hook": {"kicker": "Before the bell", "lines": [f"{q['name'].replace(' futures', '')} {pct_rich(q['pct'], us=True)}" for q in fut[:2]], "sub": "Futures vs. yesterday's settle"},
            "foot": "Source: Yahoo Finance",
            **({"closed": {"big": "Half day today", "small": f"{HOL_NAME.get(nl.date(), ('',))[1]} · stocks close at 1 p.m. ET"}} if nl.date() in NYSE_HALF else {})}


SECTORS = [("XLK", "Tech"), ("XLC", "Comm."), ("XLY", "Discret."), ("XLF", "Financials"), ("XLV", "Health"), ("XLI", "Industrials"),
           ("XLP", "Staples"), ("XLE", "Energy"), ("XLB", "Materials"), ("XLU", "Utilities"), ("XLRE", "Real estate")]
MAG7 = [("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "Nvidia"), ("AMZN", "Amazon"), ("GOOGL", "Alphabet"), ("META", "Meta"), ("TSLA", "Tesla")]


def us_close(now):
    y = lambda s, n, **k: safe(yahoo, s, now, n, **k)
    ndx = yahoo("^IXIC", now, "Nasdaq"); day = dt.date.fromisoformat(ndx["date"])  # 형 12/3: 마감 대표 지수 = 나스닥 (S&P 500 X)
    idx = [x for x in (y("^DJI", "Dow", dp=0), y("^SOX", "Semis (SOX)"), y("^RUT", "Russell 2000")) if x]
    sec = [x for x in (y(s, n, unit="$") for s, n in SECTORS) if x]
    mag = sorted([x for x in (y(s, n, unit="$") for s, n in MAG7) if x], key=lambda q: -q["pct"])
    macro = [x for x in (y("^TNX", "10-yr Treasury", unit="%", dp=3, kind="bp"), y("^VIX", "VIX", kind="pt"), y("CL=F", "WTI crude", unit="$", session=False),
                         y("GC=F", "Gold", unit="$", dp=1, session=False), y("BTC-USD", "Bitcoin", unit="$", dp=0, session=False), y("DX-Y.NYB", "Dollar index", session=False)) if x]
    yc = safe(us_yields, now, day)  # 형 12/15: 미 국채 2년·10년 3년 한 그래프
    mood = mood_of(ndx["pct"])
    facts = {"Nasdaq": f"{ndx['last']:,.2f} ({ndx['pct']:+.2f}%)", **{q["name"]: f"{q['pct']:+.2f}%" for q in idx[:2]},
             "best sector": f"{max(sec, key=lambda q: q['pct'])['name']} {max(q['pct'] for q in sec):+.2f}%" if sec else "",
             "worst sector": f"{min(sec, key=lambda q: q['pct'])['name']} {min(q['pct'] for q in sec):+.2f}%" if sec else ""}
    best = max(sec, key=lambda q: q["pct"]) if sec else None
    if yc: facts["2-yr / 10-yr Treasury"] = f"{yc['s2']['last']:.2f}% / {yc['s10']['last']:.2f}% (10y-2y {yc['spread']:+.0f}bp, 3 years ago {yc['spread0']:+.0f}bp)"
    half = day in NYSE_HALF
    if half: facts["session"] = "half day, closed at 1 p.m. ET (light volume)"
    return {"region": "us", "kind": "close", "title": "Closing Brief", "kicker": "CLOSING BRIEF", "sub": f"{lab(day, False)} · U.S. close, {'1' if half else '4'} p.m. ET",
            **({"closed": {"big": "Half day · closed at 1 p.m.", "small": f"{HOL_NAME.get(day, ('',))[1]} · light trading"}} if half else {}),
            "mood": mood, "pose": POSE[mood], "facts": facts, "hero": ndx,
            "sections": [{"type": "charts", "title": "Indexes today", "items": [ndx] + [q for q in idx if q["name"] in ("Dow", "Semis (SOX)")], "hero": ndx},
                         {"type": "heat", "title": "Sectors" + (" · Treasury yields" if yc else ""), "small": "SPDR sector ETFs", "items": sorted(sec, key=lambda q: -q["pct"]),
                          **({"side": yc} if yc else {})}], "sectors": sec, "mag": mag, "yc": yc,  # 국채 칸은 섹터 옆 (4:3)
            "hook": {"kicker": f"{lab(day, False)} close", "lines": [f"Nasdaq {pct_rich(ndx['pct'], us=True)}"] + ([f"{best['name']} led {pct_rich(best['pct'], us=True)}"] if best else [])},
            "foot": "Source: Yahoo Finance" + (", U.S. Treasury, CNBC" if yc else "")}


def pct_rich(p, us=False):
    return f"[[{'up' if p > 0 else 'dn' if p < 0 else 'acc'}:{p:+.2f}%]]"


BUILD = {("kr", "morning"): kr_morning, ("kr", "close"): kr_close, ("us", "morning"): us_morning, ("us", "close"): us_close}


# ------------------------------------------------------------------ 카드 (HTML → 1080x1350 JPEG)
def render_card(d, out):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None)
        pg = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        pg.add_init_script(f"window.DATA = {json.dumps(d, ensure_ascii=False)};")
        pg.goto(f"file://{ROOT}/reels/brief_card.html")
        pg.wait_for_function("window.READY === true", timeout=60000)
        # 블로그에서 누를 칸 위치 (% 단위): 이름과 자리
        d["hot"] = pg.evaluate("""[...document.querySelectorAll('.chip,.mini .p,.big .p,.ct,.cs .p,.hero .main,.side .p,.row,.fr,.nw,.heat .cell')].map(e => {
          const r = e.getBoundingClientRect(), n = e.querySelector('.n,.lab,.h'), sec = e.closest('section');
          return {t: (n ? n.childNodes[0].textContent : '').trim(), s: sec ? sec.dataset.t : '', x: +(r.left / 10.8).toFixed(2), y: +(r.top / 13.5).toFixed(2), w: +(r.width / 10.8).toFixed(2), h: +(r.height / 13.5).toFixed(2)};
        }).filter(o => o.y + o.h <= 100 && o.h > 0)""")
        h = pg.evaluate("document.querySelector('#card').scrollHeight")
        if h > 1350: print(f"⚠ 카드 내용이 넘침: {h}px")
        pg.screenshot(path=out, type="jpeg", quality=93, clip={"x": 0, "y": 0, "width": 1080, "height": 1350})
        b.close()


def caption(d):
    ko = d["region"] == "kr"; tag = {"kr": {"morning": "#모닝브리프 #미국증시 #반도체 #나스닥 #레드덴바", "close": "#마감브리프 #코스피 #증시 #외국인 #레드덴바",
                                             "wrap": "#주간정리 #코스피 #나스닥 #반도체 #레드덴바", "ahead": "#다음주일정 #경제지표 #실적발표 #증시 #레드덴바"},
                                      "us": {"morning": "#stockmarket #futures #premarket #investing #reddenva", "close": "#stockmarket #Nasdaq #investing #reddenva",
                                             "wrap": "#weeklyrecap #stockmarket #SP500 #Nasdaq #reddenva", "ahead": "#weekahead #economy #earnings #stockmarket #reddenva"}}
    # 형: 캡션은 짧게 — 핵심 한 줄 + 해시태그 (정보는 그림에 다 있음, "투자 권유 아님"도 뺌)
    return f"🐾 {d['comment']}\n\n{tag[d['region']][d['kind']]}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--kind", required=True, choices=["morning", "close", "wrap", "ahead"])
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true"); ap.add_argument("--asof", help="이 시각 기준으로 만들기 (현지 시각, 시안용)")
    ap.add_argument("--from-json", help="저장해둔 데이터로 카드만 다시 그리기"); ap.add_argument("--out")
    a = ap.parse_args()
    tz = KST if a.region == "kr" else LA
    now = dt.datetime.fromisoformat(a.asof).replace(tzinfo=tz) if a.asof else dt.datetime.now(tz)
    day = now.date(); os.makedirs("out", exist_ok=True)
    lp = f"out/{a.kind}-{a.region}-latest.json"
    weekend = a.kind in ("wrap", "ahead")  # 토요일 주간 정리 · 일요일 다음 주 일정
    if not a.force and not a.from_json:
        hol, mkt = (KRX_HOL, "KRX") if a.region == "kr" else (NYSE_HOL, "NYSE")
        if weekend:
            if day.weekday() != (5 if a.kind == "wrap" else 6): print("주말 브리프는 토(정리)·일(일정)만 → 건너뜀"); return
        elif day.weekday() >= 5 or day in hol: print(f"{mkt} 휴장일 → 건너뜀"); return
        if os.path.exists(lp) and json.load(open(lp, encoding="utf-8")).get("date") == day.isoformat(): print("오늘 이미 만들었음"); return
    if a.from_json:
        d = json.load(open(a.from_json, encoding="utf-8"))
    else:
        import weekend as wk
        t = time.time(); d = {**BUILD, **wk.BUILD}[(a.region, a.kind)](now); print(f"시세 {time.time() - t:.0f}초")
        ch = chips(now, a.region == "kr", "morning" if a.kind == "wrap" else a.kind)
        if ch and a.kind == "wrap":  # 주간 정리: 1주 변동을 앞에
            for q in ch["dram"] + ch["gpu"]:
                if q.get("w1") is not None: q["pct"] = q["w1"]
            ch["week"] = True
        if ch:
            d["sections"].insert(0, ch); d["chips"] = ch
            for q in ch["dram"][:1] + ch["gpu"][:1]: d["facts"][q["name"] + (" GPU 시간당 임대료" if q in ch["gpu"] else " D램 현물")] = f"${q['last']} ({q['pct']:+.2f}%, 1주 {q['w1']:+.2f}%)" if q.get("w1") is not None else f"${q['last']} ({q['pct']:+.2f}%)"
            print("반도체", [(q["name"], q["last"], q["pct"], q["date"]) for q in ch["dram"] + ch["gpu"]])
        wd = day + dt.timedelta(days=1) if a.kind == "close" else day  # 마감 브리프는 내일 날씨
        d["wx"] = None if a.kind == "ahead" else safe(today_wx, a.region, wd, "tomorrow" if a.kind == "close" else "today"); print("날씨", d["wx"])
        if d["wx"]: w = d["wx"]; d["facts"][f"{w['when']} {w['city']} 날씨" if a.region == "kr" else f"{w['city']} weather {w['when'].lower()}"] = f"{w['sky']} {w['hi']}°/{w['lo']}° 강수 {w['rain']}%"
        d["comment"] = quip(a.region, a.kind, d["facts"], d["mood"])
        d["news"] = []
        for k in range(0 if a.kind == "ahead" else 3):  # 구글 뉴스가 가끔 503 → 30초·60초 쉬고 다시
            try: d["news"] = news3(a.region, a.kind, now, d["facts"]); break
            except Exception as e:
                print("뉴스 실패:", type(e).__name__, e)
                if k < 2: time.sleep(30 * (k + 1))
        NT = {"morning": ("간밤 미국 주요 뉴스", "Top headlines"), "close": ("오늘 장중 핵심 뉴스", "Top headlines"), "wrap": ("이번 주 핵심 뉴스", "This week's big stories")}
        if d["news"]: d["sections"].append({"type": "news", "title": NT[a.kind][0 if a.region == "kr" else 1], "items": d["news"][:3]})  # 카드는 3줄, 릴스는 전부
        d.update(day=day.isoformat(), handle=f"@reddenva.{a.region}", made=now.isoformat())
    out = a.out or f"out/{a.kind}-{a.region}-{day.isoformat()}.jpg"
    render_card(d, os.path.abspath(out)); print("카드:", out)
    out2 = None  # 뉴스 둘째 장은 안 씀 (형: 같은 카드에 한 줄씩, 자세한 건 블로그)
    cap = caption(d); print(cap)
    import reel_data
    reel_data.save(a.kind, a.region, dict(d, cards=[os.path.abspath(out)] + ([os.path.abspath(out2)] if out2 else [])))
    json.dump(d, open(out.replace(".jpg", ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if a.dry_run or a.from_json: print("(dry-run) 게시용 정보 안 씀"); return
    from books import git_push
    git_push(["out"], f"{a.kind} {a.region} {day} card")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/{out}"
    url2 = url.replace(".jpg", "-2.jpg") if out2 else ""
    for _ in range(12):
        if requests.head(url, timeout=15).ok and (not url2 or requests.head(url2, timeout=15).ok): break
        time.sleep(5)
    json.dump({"date": day.isoformat(), "image_url": url, "image_url2": url2, "caption": cap, "title": d["title"]}, open(lp, "w", encoding="utf-8"), ensure_ascii=False)
    git_push(["out"], f"{a.kind} {a.region} {day} latest.json"); print("저장 완료:", url)


if __name__ == "__main__":
    main()
