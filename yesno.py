"""주간 시리즈 "YES OR NO?" 한·미 (형 12/6: Kalshi식 예/아니오 질문. 예측시장 데이터는 약관상 안 씀).

- 월요일 아침(날씨 다음): 이번 주 질문 하나 ("Will gold end the week above $4,300?" / "이번 주 코스피, 4,000 넘어서 끝날까?")
  + 지금 값 + 3개월 차트(주황 기준선). 금요일 장 마감 뒤(마감 자리): 같은 질문의 정답 (YES / NO) + 이번 주 움직임.
- 종목은 절대 안 나옴 (리딩질 금지). 레드덴바는 예측 안 함. 데이터가 답한다. 주제는 매주 돌아가며.
- 자료: Yahoo Finance·네이버 증권(지수·환율·원자재, 동전 던지기와 같은 곳), Open-Meteo(LA·서울 비). 전부 무료.
  FRED는 GitHub 러너에서 자주 응답이 없어서(금요일 정답을 놓칠 수 있음) 안 씀.
- 기록 state/yesno_{region}.json. 카드 out/yesno-{region}-YYYY-MM-DD.jpg, 릴스 shorts_cute(kind "yesno").
- 게시: yesno.yml (post-kr/us가 월 날씨·금 마감 자리에서 깨움) → Instagram 릴스·Threads 카드·YouTube 쇼츠.

  python yesno.py --region us [--day 2026-11-30] [--mode ask|answer] [--topic gold] [--dry-run] [--force]
"""
import argparse, datetime as dt, json, math, os, re, subprocess, sys, time
from zoneinfo import ZoneInfo
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
OFF = {"kr"}  # 형 12/7: 한국판(코스피 질문) "별로" → 한국판 끔. 미국판만 계속
TZ = {"us": ZoneInfo("America/Los_Angeles"), "kr": ZoneInfo("Asia/Seoul")}
CITY = {"us": (34.05, -118.24, "America/Los_Angeles", "inch"), "kr": (37.57, 126.98, "Asia/Seoul", "mm")}


def get(url, **kw):
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=40, **kw); r.raise_for_status(); return r
        except Exception:
            if i == 3: raise
            time.sleep(3 + 4 * i)


def yahoo(sym, mul=1.0):
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"range": "1y", "interval": "1d"}).json()["chart"]["result"][0]
    tz = ZoneInfo(j["meta"].get("exchangeTimezoneName", "America/New_York"))
    out = {dt.datetime.fromtimestamp(t, tz).date(): v * mul for t, v in zip(j.get("timestamp", []), j["indicators"]["quote"][0]["close"]) if v}
    now = j["meta"].get("regularMarketPrice")
    if now and out: out[max(out)] = float(now) * mul
    return out


def naver(sym):
    t = get("https://fchart.stock.naver.com/sise.nhn", params={"symbol": sym, "timeframe": "day", "count": 260, "requestType": 0}).content.decode("euc-kr", "replace")
    out = {dt.datetime.strptime(a.split("|")[0], "%Y%m%d").date(): float(a.split("|")[4]) for a in re.findall(r'data="([^"]+)"', t)}
    if not out: raise RuntimeError(f"네이버 시세 없음 {sym}")
    return out


def rain(region):
    """이번 주 하루 강수: 지난 날은 실제, 남은 날은 예보 + 비 올 확률. {날짜: (양, 확률)}"""
    lat, lon, tz, unit = CITY[region]
    j = get("https://api.open-meteo.com/v1/forecast", params={"latitude": lat, "longitude": lon, "daily": "precipitation_sum,precipitation_probability_max",
            "precipitation_unit": unit, "timezone": tz, "past_days": 14, "forecast_days": 8}).json()["daily"]
    return {dt.date.fromisoformat(d): (s or 0.0, p or 0) for d, s, p in zip(j["time"], j["precipitation_sum"], j["precipitation_probability_max"])}


def T_(id, name, fetch, step, unit, dp, q, ask, say, src="Yahoo Finance", **kw):
    return dict(id=id, name=name, fetch=fetch, step=step, unit=unit, dp=dp, q=q, ask=ask, say=say, src=src, **kw)


# 주제: 매주 돌아가며 하나. step = 기준선 간격. ask/say의 {dir}·{T}·{Ts} 채움
TOPICS = {
    "us": [
        T_("gold", "Gold", lambda: yahoo("GC=F"), 50, "$", 0, ["gold bars", "gold"], "Will gold end the week {dir} {T}?", "Will gold end the week {dir} {Ts} an ounce?"),
        T_("oil", "Oil (WTI)", lambda: yahoo("CL=F"), 2, "$", 2, ["oil rig", "oil refinery"], "Will oil end the week {dir} {T} a barrel?", "Will oil end the week {dir} {Ts} a barrel?"),
        T_("spx", "S&P 500", lambda: yahoo("^GSPC"), 50, "", 0, ["new york skyline", "wall street"], "Will the S&P 500 end the week {dir} {T}?", "Will the S and P 500 end the week {dir} {Ts}?",
           rec_ask="Will the S&P 500 close at a new record high this week?", rec_say="Will the S and P 500 close at a new record high this week?"),
        T_("rain", "LA rain", None, 0, "in", 2, ["los angeles", "rain street"], "Will it rain in Los Angeles this week?", "Will it rain in Los Angeles this week?", src="Open-Meteo", rain=True,
           yes="Umbrellas out, LA!", no="Sunny LA, as usual."),
        T_("tenyear", "10-year Treasury yield", lambda: yahoo("^TNX"), 0.05, "%", 2, ["washington dc", "capitol"], "Will the 10-year Treasury yield end the week {dir} {T}?",
           "Will the 10-year Treasury yield end the week {dir} {Ts}?"),
        T_("yen", "Dollar vs. yen", lambda: yahoo("JPY=X"), 1, "¥", 2, ["tokyo street", "tokyo"], "Will one dollar buy {dir} {T} at the end of the week?",
           "Will one dollar buy {dir} {Ts} at the end of the week?", dirs=("more than", "less than")),
        T_("dow", "Dow Jones", lambda: yahoo("^DJI"), 250, "", 0, ["new york street", "manhattan"], "Will the Dow end the week {dir} {T}?", "Will the Dow end the week {dir} {Ts}?",
           rec_ask="Will the Dow close at a new record high this week?", rec_say="Will the Dow close at a new record high this week?"),
        T_("btc", "Bitcoin", lambda: yahoo("BTC-USD"), 2500, "$", 0, ["digital technology", "computer code"], "Will Bitcoin end the week {dir} {T}?", "Will Bitcoin end the week {dir} {Ts}?"),
    ],
    "kr": [
        T_("kospi", "코스피", lambda: naver("KOSPI"), 50, "", 2, ["seoul city", "seoul"], "이번 주 코스피, {T} {dir} 끝날까?", "이번 주 코스피, {Ts} {dir} 끝날까요?", src="네이버 증권",
           rec_ask="이번 주 코스피, 사상 최고치 찍을까?", rec_say="이번 주 코스피, 사상 최고치 찍을까요?"),
        T_("usdkrw", "원·달러 환율", lambda: yahoo("KRW=X"), 10, "원", 1, ["money exchange", "currency"], "이번 주 원·달러 환율, {T} {dir} 끝날까?", "이번 주 원 달러 환율, {Ts} {dir} 끝날까요?"),
        T_("rain", "서울 비", None, 0, "mm", 1, ["seoul rain", "rain street"], "이번 주 서울에 {wet} 올까?", "이번 주 서울에 {wet} 올까요?", src="Open-Meteo", rain=True,
           yes="우산 챙긴 분들 승리!", no="맑은 한 주였어요!"),
        T_("gold", "국제 금값", lambda: yahoo("GC=F"), 50, "$", 0, ["gold bars", "gold"], "이번 주 국제 금값, {T} {dir} 끝날까?", "이번 주 국제 금값, 온스당 {Ts} {dir} 끝날까요?"),
        T_("kosdaq", "코스닥", lambda: naver("KOSDAQ"), 10, "", 2, ["seoul night", "city night"], "이번 주 코스닥, {T} {dir} 끝날까?", "이번 주 코스닥, {Ts} {dir} 끝날까요?", src="네이버 증권"),
        T_("jpykrw", "엔화(100엔)", lambda: yahoo("JPYKRW=X", 100), 10, "원", 1, ["tokyo street", "tokyo"], "이번 주 100엔, {T} {dir} 끝날까?", "이번 주 백 엔, {Ts} {dir} 끝날까요?"),
        T_("oil", "국제유가(WTI)", lambda: yahoo("CL=F"), 2, "$", 2, ["oil rig", "oil refinery"], "이번 주 국제유가, {T} {dir} 끝날까?", "이번 주 국제유가, 배럴당 {Ts} {dir} 끝날까요?"),
        T_("nasdaq", "나스닥", lambda: yahoo("^IXIC"), 200, "", 0, ["new york skyline", "wall street"], "이번 주 나스닥, {T} {dir} 끝날까?", "이번 주 나스닥, {Ts} {dir} 끝날까요?",
           rec_ask="이번 주 나스닥, 사상 최고치 찍을까?", rec_say="이번 주 나스닥, 사상 최고치 찍을까요?"),
    ],
}
TOPIC = {r: {t["id"]: t for t in ts} for r, ts in TOPICS.items()}
LINES = {"us": ("Nice one, YES team!", "Point for the NO team!"), "kr": ("YES 팀, 축하해요!", "NO 팀, 축하해요!")}  # 위·아래 상관없이 맞는 긍정 한마디
REC_LINES = {"us": ("New record! Confetti time.", "No record this week. Maybe next one."), "kr": ("신기록! 축하 폭죽!", "신기록은 다음 기회에!")}


def lines(region, t, q):
    """주제 말장난은 비·신기록일 때만 (위/아래 질문에선 YES가 하락일 수도 있어서)."""
    if t.get("rain"): return t["yes"], t["no"]
    if q.get("record"): return REC_LINES[region]
    return LINES[region]


def fmt(t, v, dp=None):
    dp = t["dp"] if dp is None else dp
    if abs(v - round(v)) < 1e-9 and t["unit"] not in ("%", "in", "mm"): dp = 0
    s = f"{v:,.{dp}f}"
    return {"$": f"${s}", "¥": f"¥{s}", "%": f"{s}%", "in": f'{s}"', "원": f"{s}원", "mm": f"{s}mm"}.get(t["unit"], s)


def say_num(t, v, ko=False):
    """목소리용. 영어: $4,300 → '4,300 dollars'. 한국어: 숫자는 shorts_cute.ko_speak가 읽으니 단위만."""
    v = round(v, t["dp"])
    s = f"{int(round(v)):,}" if abs(v - round(v)) < 1e-9 else f"{v:,.2f}".rstrip("0").rstrip(".")
    if ko: return {"$": f"{s} 달러", "원": f"{s} 원", "%": f"{s} 퍼센트"}.get(t["unit"], s)
    return {"$": f"{s} dollars", "¥": f"{s} yen", "%": f"{s} percent"}.get(t["unit"], s)


def series(region, t, day):
    if t.get("rain"): return rain(region)
    return {d: v for d, v in t["fetch"]().items() if d <= day}


def nice(v, step, up):
    k = math.floor(v / step + 1e-9) + 1 if up else math.ceil(v / step - 1e-9) - 1
    return round(k * step, 6)


def make_question(region, t, day):
    ko = region == "kr"; s = series(region, t, day); ds = sorted(s)
    if t.get("rain"):
        wk = [d for d in ds if day <= d < day + dt.timedelta(days=7)]
        wet = ("비나 눈이" if day.month in (12, 1, 2, 3) else "비가") if ko else ""
        return dict(topic=t["id"], date=day.isoformat(), dir="", T=0.1 if ko else 0.01, v0=max((s[d][1] for d in wk), default=0),
                    text=t["ask"].format(wet=wet), speak=t["say"].format(wet=wet), src=t["src"], bars=[[d.isoformat(), s[d][1]] for d in wk])
    v0 = s[ds[-1]]; past = [d for d in ds if d >= day - dt.timedelta(days=92)]
    hi = max(s[d] for d in ds if d >= day - dt.timedelta(days=365)) if t.get("rec_ask") else None
    rec = bool(hi) and v0 >= hi * 0.98  # 신기록 질문은 기록에 2% 안쪽일 때만 (멀면 뻔한 NO)
    if rec:
        T, up, ask, speak = hi, True, t["rec_ask"], t["rec_say"]
    else:
        ref = s[[d for d in ds if d <= day - dt.timedelta(days=28)][-1]]; up = v0 >= ref  # 최근 4주 흐름 쪽으로 한 칸
        T = nice(v0, t["step"], up)
        dirw = (("넘어서" if up else "밑에서") if ko else t.get("dirs", ("above", "below"))[0 if up else 1])
        ask = t["ask"].format(dir=dirw, T=fmt(t, T)); speak = t["say"].format(dir=dirw, Ts=say_num(t, T, ko))
    return dict(topic=t["id"], record=rec, date=day.isoformat(), dir="up" if up else "down", T=T, v0=v0, v0_date=ds[-1].isoformat(), text=ask, speak=speak,
                src=t["src"], spark=[[d.isoformat(), s[d]] for d in past])


def answer(region, qq, day):
    t = TOPIC[region][qq["topic"]]; mon = dt.date.fromisoformat(qq["date"]); s = series(region, t, day)
    if t.get("rain"):
        wk = [d for d in sorted(s) if mon <= d <= day]
        wet = [d for d in wk if s[d][0] >= qq["T"]]
        return dict(yes=bool(wet), v1=round(sum(s[d][0] for d in wk), 2), wet=[d.isoformat() for d in wet], a_date=day.isoformat(), bars=[[d.isoformat(), s[d][0]] for d in wk])
    ds = sorted(s); v1 = s[ds[-1]]
    if ds[-1] < mon: raise RuntimeError("이번 주 값이 아직 없음")
    if qq.get("record"): yes = max(s[d] for d in ds if mon <= d <= day) > qq["T"]
    else: yes = v1 > qq["T"] if qq["dir"] == "up" else v1 < qq["T"]
    return dict(yes=yes, v1=v1, a_date=ds[-1].isoformat(), spark=[[d.isoformat(), s[d]] for d in ds if d >= mon - dt.timedelta(days=92)])


def monday_of(day): return day - dt.timedelta(days=day.weekday())


def card_data(region, cur, mode, day):
    t = TOPIC[region][cur["topic"]]; rn = bool(t.get("rain")); yl, nl = lines(region, t, cur)
    return dict(cur, region=region, mode=mode, day=day, name=t["name"], unit=t["unit"], dp=t["dp"], handle=f"@reddenva.{region}", yes_line=yl, no_line=nl,
                rain=rn, record=bool(cur.get("record")), T_txt="" if rn else fmt(t, cur["T"]), v0_txt=f"{cur['v0']}%" if rn else fmt(t, cur["v0"]),
                v1_txt=(fmt(t, cur["v1"]) if "v1" in cur and not rn else ""), q=t["q"])


def caption(region, cur, mode):
    t = TOPIC[region][cur["topic"]]; ko = region == "kr"
    tagk = re.sub(r"[\s·()]|100", "", t["name"])
    if mode == "ask":
        return (f"❓ {cur['text']}\nYES일까 NO일까? 정답은 금요일에.\n\n#예스오어노 #레드덴바 #{tagk} #경제 #재테크" if ko else
                f"❓ {cur['text']}\nYES or NO? Answer on Friday.\n\n#yesorno #reddenva #{t['id']} #economy #money")
    l = lines(region, t, cur)[0 if cur["yes"] else 1]
    return (f"{'✅ YES' if cur['yes'] else '❌ NO'} · {cur['text']}\n{l}\n\n#예스오어노 #레드덴바 #{tagk} #경제 #재테크" if ko else
            f"{'✅ YES' if cur['yes'] else '❌ NO'} · {cur['text']}\n{l}\n\n#yesorno #reddenva #{t['id']} #economy #money")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", default="us", choices=["us", "kr"]); ap.add_argument("--day"); ap.add_argument("--mode", choices=["ask", "answer"])
    ap.add_argument("--topic"); ap.add_argument("--state"); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-reel", action="store_true")
    a = ap.parse_args(); R = a.region
    if R in OFF and not a.force: print(f"{R} YES OR NO는 꺼져 있음 → 건너뜀"); return
    SF = f"state/yesno_{R}.json"; stf = a.state or SF
    today = dt.date.fromisoformat(a.day) if a.day else dt.datetime.now(TZ[R]).date(); day = today.isoformat()
    mode = a.mode or {0: "ask", 4: "answer"}.get(today.weekday())
    if not mode: print("월·금이 아님 → 건너뜀"); return
    os.makedirs("out", exist_ok=True); os.makedirs("state", exist_ok=True)
    lp = f"out/yesno-{R}-latest.json"
    if not a.force and not a.dry_run and os.path.exists(lp) and json.load(open(lp, encoding="utf-8")).get("date") == day: print("오늘 이미 만들었음"); return
    st = json.load(open(stf, encoding="utf-8")) if os.path.exists(stf) else {"weeks": []}
    mon = monday_of(today).isoformat(); ids = [t["id"] for t in TOPICS[R]]
    cur = next((w for w in st["weeks"] if w["date"] == mon), None)
    if mode == "ask":
        if not cur or a.force:
            tid = a.topic or ids[len([w for w in st["weeks"] if w["date"] != mon]) % len(ids)]
            for _ in ids:  # 자료가 안 오면 다음 주제
                try: cur = make_question(R, TOPIC[R][tid], today); break
                except Exception as e: print("질문 실패:", tid, e); tid = ids[(ids.index(tid) + 1) % len(ids)]
            else: raise SystemExit("질문을 못 만듦")
            st["weeks"] = [w for w in st["weeks"] if w["date"] != mon] + [cur]
    else:
        if not cur: raise SystemExit("이번 주 월요일 질문이 없음 → 금요일 정답 건너뜀")
        for i in range(3):
            try: cur.update(answer(R, cur, today)); break
            except Exception as e:
                print("정답 자료 실패:", e)
                if i == 2: raise
                time.sleep(60)
    print(json.dumps(cur, ensure_ascii=False)[:500])

    import yesno_render, reel_data
    img = f"out/yesno-{R}-{day}.jpg"; c = card_data(R, cur, mode, day); yesno_render.card(c, img)
    cap = caption(R, cur, mode)
    reel_data.save("yesno", R, {"c": c, "cards": [os.path.abspath(img)], "day": day})
    if a.state: json.dump(st, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=1)  # 시험용 기록
    if a.dry_run: print("(dry-run)", img); print(cap); return
    json.dump(st, open(SF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from books import git_push
    git_push(["out", "state"], f"yesno {R} {day} {mode}")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/{img}"
    for _ in range(12):
        if requests.head(url, timeout=15).ok: break
        time.sleep(5)
    json.dump({"date": day, "image_url": url, "caption": cap, "title": "yes or no"}, open(lp, "w", encoding="utf-8"), ensure_ascii=False)
    git_push(["out"], f"yesno {R} {day} latest.json"); print("카드 저장:", url)
    if a.no_reel: return
    import reel  # 릴스: 레드덴바 진행 영상. 실패하면 카드 이미지로 올라감(ig_post)
    os.makedirs("reel_out", exist_ok=True); stem = f"reel_out/yesno-{R}-{day}"
    if reel.cute("yesno", R, stem) and os.path.exists(stem + ".mp4"):
        vu, cu = reel.upload([stem + ".mp4", stem + ".jpg"])
        json.dump({"date": day, "image_url": url, "video_url": vu, "cover_url": cu}, open(f"reel_out/{R}-video.json", "w", encoding="utf-8"))
        print("릴스 준비 완료:", vu)
    else:
        print("::warning::YES OR NO 릴스 실패 → 카드 이미지로 게시")


if __name__ == "__main__":
    main()
