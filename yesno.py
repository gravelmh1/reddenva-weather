"""미국판 주간 시리즈 "YES OR NO?" (형 12/6: Kalshi식 예/아니오 질문, 예측시장 데이터는 안 씀).

- 월요일: 이번 주 생활경제 질문 하나 ("Will gold end the week above $4,300?") + 지금 값 + 3개월 차트(기준선).
- 금요일: 같은 질문의 정답 (YES / NO) + 이번 주 움직임.
- 종목은 절대 안 나옴 (리딩질 금지). 레드덴바는 맞히기·예측 안 함. 데이터가 답한다.
- 자료: FRED(공공), Yahoo Finance(지수·원자재, 동전 던지기와 같은 곳), Open-Meteo(LA 비). 전부 무료.
- 기록: state/yesno_us.json. 카드 out/yesno-us-YYYY-MM-DD.jpg, 릴스는 shorts_cute(kind "yesno").

  python yesno.py [--day 2026-11-30] [--mode ask|answer] [--dry-run] [--force]
"""
import argparse, datetime as dt, json, math, os, subprocess, time
from zoneinfo import ZoneInfo
import requests

TZ = ZoneInfo("America/Los_Angeles")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
SF = "state/yesno_us.json"


def get(url, **kw):
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=40, **kw); r.raise_for_status(); return r
        except Exception:
            if i == 3: raise
            time.sleep(3 + 4 * i)


def yahoo(sym, rng="1y"):
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"range": rng, "interval": "1d"}).json()["chart"]["result"][0]
    tz = ZoneInfo(j["meta"].get("exchangeTimezoneName", "America/New_York"))
    out = {dt.datetime.fromtimestamp(t, tz).date(): v for t, v in zip(j.get("timestamp", []), j["indicators"]["quote"][0]["close"]) if v}
    now = j["meta"].get("regularMarketPrice")
    if now and out: out[max(out)] = float(now)
    return out


def fred(sid):
    t = get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": sid, "cosd": (dt.date.today() - dt.timedelta(days=400)).isoformat()}).text
    out = {}
    for ln in t.splitlines()[1:]:
        a, _, b = ln.partition(",")
        try: out[dt.date.fromisoformat(a)] = float(b)
        except ValueError: pass
    return out


def la_rain(day):
    """LA 이번 주(월~일) 하루 강수(인치): 지난 날은 실제, 남은 날은 예보 + 비 올 확률."""
    j = get("https://api.open-meteo.com/v1/forecast", params={"latitude": 34.05, "longitude": -118.24, "daily": "precipitation_sum,precipitation_probability_max",
            "precipitation_unit": "inch", "timezone": "America/Los_Angeles", "past_days": 14, "forecast_days": 8}).json()["daily"]
    return {dt.date.fromisoformat(d): (s or 0.0, p or 0) for d, s, p in zip(j["time"], j["precipitation_sum"], j["precipitation_probability_max"])}


# 주제: 매주 돌아가며 하나. step = 기준선 간격, fmt = 값 표시, q = 배경 영상 검색어
TOPICS = [
    dict(id="gold", name="Gold", src="Yahoo Finance", sym="GC=F", step=50, unit="$", dp=0, per=" an ounce", q=["gold bars", "gold"],
         ask="Will gold end the week {dir} {T}?", say="Will gold end the week {dir} {Ts} an ounce?",
         yes="Gold had a golden week.", no="Gold is taking a little breather."),
    dict(id="mortgage", name="30-year mortgage rate", src="Freddie Mac via FRED", fred="MORTGAGE30US", step=0.1, unit="%", dp=2, q=["house keys", "suburb houses"],
         ask="Will Thursday's 30-year mortgage rate come in {dir} {T}?", say="Will the 30-year mortgage rate come in {dir} {Ts} this Thursday?",
         yes="Good week for house hunters.", no="Rates are sitting tight this week."),
    dict(id="oil", name="Oil (WTI)", src="Yahoo Finance", sym="CL=F", step=2, unit="$", dp=2, per=" a barrel", q=["oil rig", "oil refinery"],
         ask="Will oil end the week {dir} {T} a barrel?", say="Will oil end the week {dir} {Ts} a barrel?",
         yes="Oil made its move.", no="Oil stayed put. Very relaxing."),
    dict(id="spx", name="S&P 500", src="Yahoo Finance", sym="^GSPC", record=True, step=50, unit="", dp=0, q=["new york skyline", "wall street"],
         ask="Will the S&P 500 close at a new record high this week?", say="Will the S and P 500 close at a new record high this week?",
         ask2="Will the S&P 500 end the week {dir} {T}?", say2="Will the S and P 500 end the week {dir} {Ts}?",
         yes="New record! Confetti time.", no="No record this week. Maybe next one."),
    dict(id="rain", name="LA rain", src="Open-Meteo", rain=True, unit="in", dp=2, q=["los angeles", "rain street"],
         ask="Will it rain in Los Angeles this week?", say="Will it rain in Los Angeles this week?",
         yes="Umbrellas out, LA!", no="Sunny LA, as usual."),
    dict(id="tenyear", name="10-year Treasury yield", src="Yahoo Finance", sym="^TNX", step=0.05, unit="%", dp=2, q=["washington dc", "capitol"],
         ask="Will the 10-year Treasury yield end the week {dir} {T}?", say="Will the 10-year Treasury yield end the week {dir} {Ts}?",
         yes="Bonds made a move this week.", no="Bonds kept calm this week."),
    dict(id="claims", name="Weekly jobless claims", src="U.S. Labor Dept. via FRED", fred="ICSA", step=10000, unit="", dp=0, q=["office workers", "city people"],
         ask="Will Thursday's jobless claims come in {dir} {T}?", say="Will Thursday's jobless claims come in {dir} {Ts}?",
         yes="Called it, data!", no="Data says not this time."),
    dict(id="yen", name="Dollar vs. yen", src="Yahoo Finance", sym="JPY=X", step=1, unit="¥", dp=2, q=["tokyo street", "tokyo"],
         ask="Will one dollar buy {dir} {T} at the end of the week?", say="Will one dollar buy {dir} {Ts} at the end of the week?",
         yes="Big week for the dollar.", no="The yen held its ground."),
]
TOPIC = {t["id"]: t for t in TOPICS}


def fmt(t, v, dp=None):
    dp = t["dp"] if dp is None else dp
    s = f"{v:,.{dp}f}"
    return {"$": f"${s}", "¥": f"¥{s}", "%": f"{s}%", "in": f'{s}"'}.get(t["unit"], s)


def say_num(t, v):
    """목소리용: $4,300 → '4,300 dollars', 6.10% → '6.1 percent'."""
    v = round(v, t["dp"])
    s = f"{int(round(v)):,}" if abs(v - round(v)) < 1e-9 else f"{v:,.2f}".rstrip("0").rstrip(".")
    return {"$": f"{s} dollars", "¥": f"{s} yen", "%": f"{s} percent"}.get(t["unit"], s)


def series(t, day):
    """{날짜: 값} (그날까지) — 3개월 차트와 지금 값."""
    if t.get("rain"): return la_rain(day)
    s = fred(t["fred"]) if t.get("fred") else yahoo(t["sym"])
    return {d: v for d, v in s.items() if d <= day}


def nice(v, step, up):
    k = math.floor(v / step + 1e-9) + 1 if up else math.ceil(v / step - 1e-9) - 1
    return round(k * step, 6)


def make_question(t, day):
    s = series(t, day); ds = sorted(s)
    if t.get("rain"):
        wk = [d for d in ds if day <= d < day + dt.timedelta(days=7)]
        prob = max((s[d][1] for d in wk), default=0)
        return dict(topic=t["id"], date=day.isoformat(), dir="", T=0.01, v0=prob, text=t["ask"], speak=t["say"], src=t["src"],
                    bars=[[d.isoformat(), s[d][1]] for d in wk])
    v0 = s[ds[-1]]; past = [d for d in ds if d >= day - dt.timedelta(days=92)]
    hi = max(s[d] for d in ds if d >= day - dt.timedelta(days=365)) if t.get("record") else None
    rec = bool(hi) and v0 >= hi * 0.98  # 신기록 질문은 기록에 2% 안쪽일 때만 (멀면 뻔한 NO)
    if rec:
        T = hi; up = True; ask, speak = t["ask"], t["say"]
    else:
        if t.get("record"): t = dict(t, ask=t["ask2"], say=t["say2"])
        ref = s[[d for d in ds if d <= day - dt.timedelta(days=28)][-1]]; up = v0 >= ref  # 최근 4주 흐름 쪽으로 한 칸
        T = nice(v0, t["step"], up)
        if t["id"] == "yen": dirw = "more than" if up else "less than"
        else: dirw = ("above" if up else "below")
        ask = t["ask"].format(dir=dirw, T=fmt(t, T, 0 if t["unit"] in ("$", "") and T == round(T) else None))
        speak = t["say"].format(dir=dirw, Ts=say_num(t, T))
    return dict(topic=t["id"], record=rec, date=day.isoformat(), dir="up" if up else "down", T=T, v0=v0, v0_date=ds[-1].isoformat(), text=ask, speak=speak, src=t["src"],
                spark=[[d.isoformat(), s[d]] for d in past])


def answer(qq, day):
    t = TOPIC[qq["topic"]]; mon = dt.date.fromisoformat(qq["date"]); s = series(t, day)
    if t.get("rain"):
        wk = [d for d in sorted(s) if mon <= d <= day]
        tot = sum(s[d][0] for d in wk); wet = [d for d in wk if s[d][0] >= 0.01]
        return dict(yes=bool(wet), v1=round(tot, 2), wet=[d.isoformat() for d in wet], a_date=day.isoformat(),
                    bars=[[d.isoformat(), s[d][0]] for d in wk])
    ds = sorted(s); v1 = s[ds[-1]]
    if t.get("fred"):  # 주간 발표(목요일): 월요일 이후 나온 첫 값
        new = [d for d in ds if d > mon]
        if not new: raise RuntimeError("이번 주 발표가 아직 없음")
        v1 = s[new[-1]]
    if qq.get("record"):
        wk = [s[d] for d in ds if mon <= d <= day]; yes = max(wk) > qq["T"]
    else:
        yes = v1 > qq["T"] if qq["dir"] == "up" else v1 < qq["T"]
    return dict(yes=yes, v1=v1, a_date=ds[-1].isoformat(), week=[[d.isoformat(), s[d]] for d in ds if d >= mon - dt.timedelta(days=3)],
                spark=[[d.isoformat(), s[d]] for d in ds if d >= mon - dt.timedelta(days=92)])


def monday_of(day): return day - dt.timedelta(days=day.weekday())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--day"); ap.add_argument("--mode", choices=["ask", "answer"])
    ap.add_argument("--topic"); ap.add_argument("--state", default=SF); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.day) if a.day else dt.datetime.now(TZ).date(); day = today.isoformat()
    mode = a.mode or {0: "ask", 4: "answer"}.get(today.weekday())
    if not mode: print("월·금이 아님 → 건너뜀"); return
    os.makedirs("out", exist_ok=True); os.makedirs("state", exist_ok=True)
    lp = "out/yesno-us-latest.json"
    if not a.force and not a.dry_run and os.path.exists(lp) and json.load(open(lp, encoding="utf-8")).get("date") == day: print("오늘 이미 만들었음"); return
    st = json.load(open(a.state, encoding="utf-8")) if os.path.exists(a.state) else {"weeks": []}
    mon = monday_of(today).isoformat()
    cur = next((w for w in st["weeks"] if w["date"] == mon), None)
    if mode == "ask":
        if not cur or a.force:
            n = len(st["weeks"]); tid = a.topic or TOPICS[n % len(TOPICS)]["id"]
            for k in range(len(TOPICS)):  # 자료가 안 오면 다음 주제
                try: cur = make_question(TOPIC[tid], today); break
                except Exception as e: print("질문 실패:", tid, e); tid = TOPICS[(TOPICS.index(TOPIC[tid]) + 1) % len(TOPICS)]["id"]
            st["weeks"] = [w for w in st["weeks"] if w["date"] != mon] + [cur]
    else:
        if not cur: raise SystemExit("이번 주 월요일 질문이 없음 → 금요일 정답 건너뜀")
        cur.update(answer(cur, today))
    t = TOPIC[cur["topic"]]
    print(json.dumps(cur, ensure_ascii=False)[:600])

    import yesno_render
    img = f"out/yesno-us-{day}.jpg"; c = dict(cur, mode=mode, day=day, name=t["name"], unit=t["unit"], dp=t["dp"], handle="@reddenva.us",
                                                  yes_line=t["yes"], no_line=t["no"], rain=bool(t.get("rain")), record=bool(cur.get("record")),
                                                  T_txt=fmt(t, cur["T"]) if not t.get("rain") else "", v0_txt=fmt(t, cur["v0"]) if not t.get("rain") else f"{cur['v0']}%",
                                                  v1_txt=(fmt(t, cur["v1"]) if "v1" in cur else ""), q=t["q"])
    yesno_render.card(c, img)
    if mode == "ask":
        cap = f"❓ {cur['text']}\nYES or NO? Answer on Friday.\n\n#yesorno #reddenva #{t['id']} #economy #money"
    else:
        cap = f"{'✅ YES' if cur['yes'] else '❌ NO'} — {cur['text']}\n{(t['yes'] if cur['yes'] else t['no'])}\n\n#yesorno #reddenva #{t['id']} #economy #money"
    import reel_data
    reel_data.save("yesno", "us", {"c": c, "cards": [os.path.abspath(img)], "day": day})
    if a.state != SF: json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=1)  # 시험용 기록
    if a.dry_run: print("(dry-run)", img); print(cap); return
    json.dump(st, open(SF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from books import git_push
    git_push(["out", "state"], f"yesno us {day} {mode}")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/{img}"
    for _ in range(12):
        if requests.head(url, timeout=15).ok: break
        time.sleep(5)
    json.dump({"date": day, "image_url": url, "caption": cap, "title": "yes or no"}, open(lp, "w", encoding="utf-8"), ensure_ascii=False)
    git_push(["out"], f"yesno us {day} latest.json"); print("저장 완료:", url)


if __name__ == "__main__":
    main()
