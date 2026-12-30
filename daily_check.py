"""매일 게시 점검 (형 12/14: "하루 잘 돌아갔는지 보고하기로 했잖아").

오늘(현지) 올라가야 할 시리즈 목록 ↔ 실제로 올라간 것(state/links-{region}.json 기록 + 인스타·Threads 계정 최근 게시물)을 비교한다.
- 누락 → 그 시리즈 워크플로를 다시 깨움(2시간 간격으로 최대 3번. 같은 글 중복은 게시 단계가 막음). 밤에 빠진 것은 다음 날 어제분 점검에서 한 번 더. 다시 깨운 기록은 state/check/{region}-{날짜}.json
- 인스타에 그림(/p/)으로 올라간 릴스 → 보고만 (API로 지울 수 없어서 형이 앱에서 지운 뒤 재게시)
- 성과(좋아요 등)는 보지 않음 (형이 원치 않음)

  python daily_check.py                 # 두 지역 오늘분 점검 + 누락 재게시 (daily-check.yml)
  python daily_check.py --no-redo       # 점검만
  python daily_check.py --report        # 형 아침 경제 페이지용 요약 → out/me/check.json (morning-me.yml)
"""
import argparse, datetime as dt, json, os, re, subprocess
from zoneinfo import ZoneInfo
import requests

TZ = {"kr": ZoneInfo("Asia/Seoul"), "us": ZoneInfo("America/Los_Angeles")}
WEEKLY = ["books", None, "skin", "deriv", "trip", "netflix", "netflix"]  # 월~일 13시 요일 시리즈 (Threads 기록 이름). 12/20 토요일 동물 상식 뺌, 12/25 화요일 법·세금 뺌 → None(화요일 13시는 오늘의 도시, 따로 점검), 12/25 토요일 = 넷플릭스 영화 편
NAME = {"weather": "날씨", "morning": "모닝 브리프", "close": "마감 브리프", "wrap": "주간 정리", "ahead": "다음 주 일정", "baby": "아기 동물",
        "weekly": "13시 요일 시리즈", "dessert": "디저트", "dish": "오늘의 요리", "city": "오늘의 도시", "ai": "AI 지식", "mood": "주말 감성", "yesno": "YES or NO",
        "books": "책", "news": "좋은 뉴스", "dart": "동전 던지기", "law": "바뀌는 법과 세금", "skin": "피부 상식", "deriv": "파생 브리핑", "trip": "주말 여행", "facts": "동물 상식", "netflix": "넷플릭스"}
PF = {"instagram": "인스타", "threads": "Threads", "youtube": "유튜브"}
GRACE = 50          # 예정 시각 + 50분 지나도 없으면 누락
REDO_UNTIL = 23     # 현지 23시까지는 그냥 재게시, 그 뒤와 다음 날은 back_hours(그 날짜인 것처럼)로
# 21시 AI 지식처럼 밤에 빠진 것은 그날 점검이 못 잡아서 다음 날 어제분도 점검·재게시 (12/23, 미국 12/22 AI 누락).
# 브리프는 뺌: 그날 시세로 만들어야 해서 하루 지나 다시 만들면 숫자가 틀림. 아기 동물은 아침이라 당일에 잡힘.
LATE_WF = {"ai-daily.yml", "dessert-daily.yml", "city-daily.yml", "dish-daily.yml", "threads-redo.yml"}
MAX_REDO, REDO_GAP = 3, 2   # 같은 누락은 최대 3번, 2시간 넘게 지나야 다시 (12/29: 보관함이 꽉 찬 동안 한 번 해 보고 포기해서, 고친 뒤에도 4건이 안 올라감)
START = {"ai-kr": "2026-12-18", "ai-us": "2026-12-17", "city": "2026-12-07", "dessert-kr": "2026-12-07", "dessert-us": "2026-12-06", "dish-us": "2026-12-14", "dish-kr": "2026-12-15"}  # 시작일 전엔 기대하지 않음


def holidays(region):
    try:
        import brief
        return brief.KRX_HOL if region == "kr" else brief.NYSE_HOL
    except Exception as e:
        print("휴장일 목록 못 읽음:", e); return set()


def expected(region, day):
    """[(이름, 기록 라벨, 예정 시각 'HH:MM', 플랫폼들, 다시 깨우기)] — 다시 깨우기 = (워크플로, 입력)"""
    wd = day.weekday(); D = day.isoformat(); hol = day in holidays(region)
    post = f"post-{region}.yml"
    P = lambda slot: (post, {"slot": slot, "ig": "true", "dry_run": "false"})
    own = lambda wf: (wf, {"region": region, "dry_run": "false"})
    A = ("instagram", "threads", "youtube")
    brief_t = "07:00" if region == "kr" else "06:30"
    close_t = "16:00" if region == "kr" else "13:15"
    L = []  # 형 12/20: 아침 날씨 게시 없앰 → 점검·재게시 대상에서도 뺌
    if wd == 5: L.append(("wrap", "wrap", brief_t, A, P("wrap")))
    elif wd == 6: L.append(("ahead", "ahead", brief_t, A, P("ahead")))
    elif not hol: L.append(("morning", "morning", brief_t, A, P("morning")))
    L.append(("baby", "baby", "10:00", A, own("baby-daily.yml")))
    k = WEEKLY[wd]
    if k:
        L.append(("weekly", "weekly", "13:00", ("youtube",) if k == "netflix" else ("instagram", "youtube") if k != "deriv" else ("instagram",), P("weekly")))  # 형 12/30: 넷플릭스는 인스타 안 올림
        L.append((k, k, "13:00", ("threads",), P("weekly")))
    if D >= START[f"dessert-{region}"]: L.append(("dessert", "dessert", "14:00", A, own("dessert-daily.yml")))
    # 12/25 형 "마감 브리프 없애" → 마감 브리프 점검 안 함
    # 12/20 형: 주말 풍경(mood) 없앰 → 점검·재게시 안 함
    if D >= START[f"dish-{region}"]: L.append(("dish", "dish", "17:00", A, own("dish-daily.yml")))
    if wd == 1 and D >= START["city"]: L.append(("city", "city", "13:00", A, own("city-daily.yml")))  # 12/25 화요일 13시만
    if D >= START[f"ai-{region}"]: L.append(("ai", "ai", "21:00", A, own("ai-daily.yml")))  # 형 12/17 오늘의 AI 지식
    # 12/21 형: YES OR NO 없앰 → 점검·재게시 안 함
    return L


def tags(s): return set(re.findall(r"#\w+", s or ""))


def account_posts(region, day):
    """인스타·Threads 계정에서 그날(현지) 올라간 게시물 [(플랫폼, permalink, 캡션)]. 토큰 없거나 실패하면 None."""
    out = {}
    import publish
    t = os.environ.get(f"IG_TOKEN_{region.upper()}", "").strip()
    if t:
        try:
            from ig_post import IG_IDS
            r = requests.get(f"{publish.ig_base(t)}/{IG_IDS[region]}/media", params={"fields": "timestamp,permalink,caption,media_product_type", "limit": 60},
                             headers={"Authorization": f"Bearer {t}"}, timeout=40); r.raise_for_status()
            out["instagram"] = [m for m in r.json().get("data", [])]
        except Exception as e: print("인스타 목록 실패", region, e)
    t = os.environ.get(f"THREADS_TOKEN_{region.upper()}", "").strip()
    if t:
        try:
            r = requests.get(f"{publish.TH}/me/threads", params={"fields": "timestamp,permalink,text", "limit": 60},
                             headers={"Authorization": f"Bearer {t}"}, timeout=40); r.raise_for_status()
            out["threads"] = [{**m, "caption": m.get("text")} for m in r.json().get("data", [])]
        except Exception as e: print("Threads 목록 실패", region, e)
    for pf, arr in out.items():
        for m in arr:
            m["day"] = dt.datetime.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).astimezone(TZ[region]).date().isoformat()
    return out


def check(region, now, redo=True):
    day = now.date(); D = day.isoformat()
    links = json.load(open(f"state/links-{region}.json", encoding="utf-8")) if os.path.exists(f"state/links-{region}.json") else {}
    sp = f"state/check/{region}-{D}.json"
    st = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {"date": D, "redo": {}}
    acct = account_posts(region, day)
    # 기록(links)에 없는데 계정엔 있는 게시물(손으로 다시 올린 것 등)을 해시태그로 시리즈 맞추기: 최근 기록된 같은 시리즈 게시물과 해시태그 절반 이상 겹치면 그 시리즈
    known, label_day = {}, {}
    for lab, v in links.items():
        for pf, u in v.items(): known[u] = lab.rsplit("-", 3)[0]; label_day[u] = lab[-10:]
    sig = {}
    for pf, arr in acct.items():
        for m in arr:
            s = known.get(m.get("permalink"))
            if s and m["day"] != D: sig.setdefault((pf, s), []).append(tags(m.get("caption")))
    found, stray, strays = {}, {}, []
    for pf, arr in acct.items():
        for m in arr:
            if m["day"] != D or label_day.get(m.get("permalink"), D) != D: continue  # 오늘 다시 올린 어제분은 오늘 게시로 세지 않음
            s = known.get(m.get("permalink"))
            if not s:
                tg = tags(m.get("caption")); best = (0, None)
                for (p2, s2), lst in sig.items():
                    if p2 != pf or not tg: continue
                    sc = max(len(tg & t) / max(1, len(tg | t)) for t in lst)
                    if sc > best[0]: best = (sc, s2)
                s = best[1] if best[0] >= 0.5 else None
                if not s: stray.setdefault(pf, []).append(m.get("permalink")); strays.append((pf, m)); continue
            found.setdefault((pf, s), []).append(m)
    items = []
    for s, lab, t, pfs, act in expected(region, day):
        due = dt.datetime.combine(day, dt.time(*map(int, t.split(":"))), TZ[region])
        if now < due + dt.timedelta(minutes=GRACE): continue
        for pf in pfs:
            u = links.get(f"{lab}-{D}", {}).get(pf)
            seen = found.get((pf, lab))
            if pf in acct and u and not seen and u not in {m.get("permalink") for m in acct[pf]}:
                st_ = "gone"  # 기록은 있는데 계정에 없음 (지워짐)
            elif u or seen: st_ = "ok"
            else: st_ = "missing"
            pic = pf == "instagram" and st_ == "ok" and ("/p/" in (u or "") or any(m.get("media_product_type") == "FEED" for m in (seen or [])))
            items.append({"s": s, "pf": pf, "st": "pic" if pic else st_, "act": act, "lab": lab, "due": due})
    # 재게시: 같은 워크플로 한 번만, 그 워크플로가 지금 돌고 있으면 기다림, 인스타 누락인데 계정에 모르는 게시물이 있으면(중복 위험) 인스타는 안 건드림
    real = dt.datetime.now(TZ[region]); late = day < real.date() or real.hour >= REDO_UNTIL
    acts = {}
    for it in items:
        if it["st"] != "missing": continue
        if it["pf"] in ("instagram", "threads") and any(maybe_ours(m, it, sig) for p2, m in strays if p2 == it["pf"]):
            it["note"] = "계정에 확인 안 된 게시물이 있어 재게시 보류"; continue
        wf, inp = it["act"]
        base = "weekly" if it["s"] in WEEKLY else it["s"]  # 요일 시리즈 Threads 기록은 books 등, 인스타는 weekly
        ig_miss = any(x["s"] == base and x["pf"] == "instagram" and x["st"] == "missing" for x in items)
        if it["pf"] == "threads" and not ig_miss:
            # 인스타는 됐는데 Threads만 빠짐 → Threads만 다시
            k = "" if it["s"] == "weather" else ("mood-" if it["s"] == "mood" else f"{it['s']}-")
            wf, inp = ("mood-weekend.yml", {"region": region, "dry_run": "false", "threads_only": "true"}) if it["s"] == "mood" else ("threads-redo.yml", {"region": region, "kind": k})
        elif it["pf"] == "youtube" and not ig_miss:
            # 유튜브만 빠짐 → 이미 만든 같은 영상을 쇼츠로만 (12/27, 미국 12/26 요리 쇼츠 누락)
            kind = WEEKLY[day.weekday()] if it["s"] == "weekly" else it["s"]
            if made(kind, region, D):
                if running(wf): it["note"] = "게시 실행 중 (기다리는 중)"; continue
                wf, inp = "yt-backfill.yml", {"region": region, "items": f"{kind}:{it['lab']}", "date": D}
            elif not wf.startswith("post-"):
                it["note"] = "유튜브만 빠졌는데 그날 영상을 못 찾음 (인스타·Threads는 정상)"; continue
        elif it["pf"] == "instagram" and not wf.startswith("post-") and sum(x["s"] == it["s"] and x["st"] == "missing" for x in items) == 1 and made(it["s"], region, D):
            # 영상은 이미 만들어져 쇼츠·Threads에 나갔는데 인스타만 빠짐 → 새로 만들지 않고 같은 영상을 릴스로
            if running(wf): it["note"] = "게시 실행 중 (기다리는 중)"; continue
            wf, inp = "ig-redo-reel.yml", {"region": region, "kind": it["s"], "latest": f"out/{it['s']}-{region}-latest.json", "slot": it["s"]}
        elif it["pf"] == "instagram" and late and wf.startswith("post-") and (it["s"] == "weekly" or day == real.date()):
            # 13시 요일 시리즈·브리프: 밤이나 다음 날엔 만들어 둔 그날 영상을 그대로 릴스로 (지난 브리프는 다음 날엔 안 올림)
            kind = WEEKLY[day.weekday()] if it["s"] == "weekly" else it["s"]
            if kind and made(kind, region, D):
                if running(wf): it["note"] = "게시 실행 중 (기다리는 중)"; continue
                wf, inp = "ig-redo-reel.yml", {"region": region, "kind": kind, "latest": f"out/{kind}-{region}-latest.json", "slot": it["lab"]}
        acts.setdefault((wf, json.dumps(inp, sort_keys=True)), []).append(it)
    for (wf, inp), its in acts.items():
        key = f"{wf}:{inp}" + (":late" if late else "")
        old = st["redo"].get(key) or {}
        if old and not again(old, real):
            for it in its: it["note"] = "재게시 해봤지만 아직 없음"
            continue
        if not redo: continue
        if late and not late_ok(region, real, day, wf, json.loads(inp), its): continue
        if wf != "yt-backfill.yml" and running(wf):   # 쇼츠 올리기는 시리즈마다 따로 돌아도 됨
            for it in its: it["note"] = "게시 실행 중 (기다리는 중)"
            continue
        ok = dispatch(wf, {**json.loads(inp), **({"back_hours": str(back_hours(real, day))} if late and wf not in ("ig-redo-reel.yml", "yt-backfill.yml") else {})})
        st["redo"][key] = {"at": ("다음 날 " if day < real.date() else "") + real.strftime("%H:%M"), "ts": real.isoformat(timespec="minutes"), "n": old.get("n", 1) + 1 if old else 1, "ok": ok, "what": sorted({f"{NAME.get(i['s'], i['s'])} {PF[i['pf']]}" for i in its})}
        for it in its: it["note"] = "재게시 실행함" if ok else "재게시 실행 실패"
    # 형이 직접 올린 게시물(12/17 산타 영상 등)은 점검·재게시 판단에서 뺌 — 보고에도 '중복 확인'이 아니라 '형 게시물'로만
    manual = {}
    for pf, m in strays:
        if not any(maybe_ours(m, it, sig) for it in items if it["pf"] == pf and it["st"] == "missing"): manual.setdefault(pf, []).append(m.get("permalink"))
    stray = {pf: [u for u in lst if u not in manual.get(pf, [])] for pf, lst in stray.items()}
    stray = {pf: lst for pf, lst in stray.items() if lst}
    st.update(checked=now.strftime("%H:%M"), items=[{k: v for k, v in it.items() if k not in ("act", "lab", "due")} for it in items], stray=stray, manual=manual)
    os.makedirs("state/check", exist_ok=True)
    json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [i for i in items if i["st"] != "ok"]
    print(region, D, now.strftime("%H:%M"), f"점검 {len(items)}개, 문제 {len(bad)}개", *[f"\n  {i['s']} {i['pf']} {i['st']} {i.get('note', '')}" for i in bad], "\n  모르는 게시물:" if stray else "", stray or "")
    return st


def again(old, real):
    """지난번 재게시로도 안 올라간 것을 지금 또 해 볼 차례인가"""
    if not old.get("ts") or old.get("n", 1) >= MAX_REDO: return False
    return real - dt.datetime.fromisoformat(old["ts"]) >= dt.timedelta(hours=REDO_GAP)


def made(s, region, D):
    """그날 영상이 Release에 있고, 캡션 파일도 그날 것인가"""
    try:
        if json.load(open(f"out/{s}-{region}-latest.json", encoding="utf-8")).get("date") != D: return False
        return requests.head(f"https://github.com/gravelmh1/reddenva-weather/releases/download/reels/{s}-{region}-{D}.mp4", allow_redirects=True, timeout=30).ok
    except Exception: return False


def back_hours(real, day):
    """몇 시간 전인 것처럼 돌리면 그 날짜 밤 21~22시대가 되나"""
    return 2 if day == real.date() else real.hour + 2


def late_ok(region, real, day, wf, inp, its):
    """지난 시각의 것을 그 날짜인 것처럼 다시 올려도 되나.
    오늘분 예정 시각이 가까우면 안 함: '오늘 올렸음' 기록은 날짜 하나뿐이라, 오늘분을 올린 뒤 어제분을 올리면 기록이 어제로 돌아가 오늘분이 두 번 올라감."""
    if wf in ("ig-redo-reel.yml", "yt-backfill.yml"): return (real.date() - day).days <= 1   # 만들어 둔 영상 그대로라 시각과 상관없음
    if wf not in LATE_WF and not (wf.startswith("post-") and inp.get("slot") == "weekly"): return False
    if day == real.date(): return True
    if (real.date() - day).days > 1: return False
    names = {("weekly" if i["s"] in WEEKLY else i["s"]) for i in its}
    due = [dt.datetime.combine(real.date(), dt.time(*map(int, t.split(":"))), TZ[region]) for s, _, t, _, _ in expected(region, real.date()) if s in names]
    return all(real < d - dt.timedelta(minutes=90) for d in due)


def maybe_ours(m, it, sig):
    """기록 없는 계정 게시물 m이 빠진 시리즈 it를 우리가 올리고 기록만 못 한 것일 수 있나? (그렇다면 재게시 = 중복이라 보류)
    형 12/17: "중간에 내가 직접 올릴 수도 있지, 그때마다 정지되면 어떡해" → 형이 직접 올린 게시물 때문에 자동 재게시를 멈추지 않는다.
    - 그 시리즈 예전 게시물과 해시태그가 1/4 이상 겹치면 → 우리 것일 수 있음 (보류)
    - 그 시리즈 예전 기록이 없으면 → 예정 시각 10분 전 ~ 1시간 뒤(게시 실행 시간)에 올라온 것만 의심
    - 그 밖은 형 게시물 → 무시"""
    tg = tags(m.get("caption")); lst = sig.get((it["pf"], it["lab"]))
    if lst:
        return bool(tg) and max(len(tg & t) / max(1, len(tg | t)) for t in lst) >= 0.25
    ts = dt.datetime.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    return it["due"] - dt.timedelta(minutes=10) <= ts <= it["due"] + dt.timedelta(hours=1)


def running(wf):
    try:
        r = subprocess.run(["gh", "api", f"repos/{os.environ.get('GITHUB_REPOSITORY', 'gravelmh1/reddenva-weather')}/actions/workflows/{wf}/runs?per_page=5",
                            "--jq", "[.workflow_runs[]|select(.status!=\"completed\")]|length"], capture_output=True, text=True, timeout=60)
        return r.stdout.strip() not in ("", "0")
    except Exception: return False


def dispatch(wf, inp):
    cmd = ["gh", "api", "-X", "POST", f"repos/{os.environ.get('GITHUB_REPOSITORY', 'gravelmh1/reddenva-weather')}/actions/workflows/{wf}/dispatches", "-f", "ref=main"]
    for k, v in inp.items(): cmd += ["-f", f"inputs[{k}]={v}"] if v not in ("true", "false") else ["-F", f"inputs[{k}]={v}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    print("깨움:", wf, inp, "→", "OK" if r.returncode == 0 else r.stderr[:200])
    return r.returncode == 0


def summary(region, day):
    """형에게 보일 한 지역 하루 요약 [줄...] — 문제 없으면 빈 목록"""
    sp = f"state/check/{region}-{day}.json"
    if not os.path.exists(sp): return None
    st = json.load(open(sp, encoding="utf-8")); out = []
    fixed = {}
    for r in st.get("redo", {}).values():
        for w in r["what"]: fixed[w] = r["at"]
    for it in st.get("items", []):
        w = f"{NAME.get(it['s'], it['s'])} {PF[it['pf']]}"
        if it["st"] == "ok":
            if w in fixed: out.append(f"{w}: 빠져서 {fixed[w]}에 다시 올림 ✅")
        elif it["st"] == "pic": out.append(f"{w}: 릴스 대신 그림으로 올라감 (앱에서 지워 주시면 릴스로 다시 올려요)")
        elif it["st"] == "gone": out.append(f"{w}: 게시물이 계정에서 안 보임")
        else: out.append(f"{w}: 누락" + (f" — {it['note']}" if it.get("note") else ""))
    for pf, lst in (st.get("stray") or {}).items():
        out.append(f"{PF[pf]}에 점검표에 없는 게시물 {len(lst)}개 (중복 여부 확인 필요)")
    return out


def report():
    """형 아침 경제 페이지(LA 04:35)용: 미국 = 어제(LA), 한국 = 오늘(KST, 19시 도시까지 끝난 하루)."""
    now = dt.datetime.now(dt.timezone.utc)
    rows = []
    for region, flag in (("us", "🇺🇸"), ("kr", "🇰🇷")):
        loc = now.astimezone(TZ[region]); day = loc.date() if loc.hour >= 21 else loc.date() - dt.timedelta(days=1)
        check(region, dt.datetime.combine(day, dt.time(23, 59), TZ[region]) if day < loc.date() else loc, redo=False) if os.environ.get("CHECK_FIRST") else None
        s = summary(region, day.isoformat())
        rows.append({"flag": flag, "day": f"{day.month}/{day.day}({'월화수목금토일'[day.weekday()]})", "lines": s if s is not None else ["점검 기록 없음"]})
    ok = all(not r["lines"] for r in rows)
    d = {"ok": ok, "rows": rows, "line": "어제 게시 모두 정상 ✅ (" + " · ".join(f"{r['flag']} {r['day']}" for r in rows) + ")" if ok else ""}
    os.makedirs("out/me", exist_ok=True); json.dump(d, open("out/me/check.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(json.dumps(d, ensure_ascii=False, indent=1)); return d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-redo", action="store_true"); ap.add_argument("--report", action="store_true")
    ap.add_argument("--region", choices=["kr", "us"]); ap.add_argument("--day", help="지난 날 점검 (YYYY-MM-DD, 재게시 안 함)")
    a = ap.parse_args()
    if a.report: report(); return
    for r in ([a.region] if a.region else ["kr", "us"]):
        if a.day: check(r, dt.datetime.combine(dt.date.fromisoformat(a.day), dt.time(23, 59), TZ[r]), redo=False)
        else:
            now = dt.datetime.now(TZ[r]); check(r, now, redo=not a.no_redo)
            check(r, dt.datetime.combine(now.date() - dt.timedelta(days=1), dt.time(23, 59), TZ[r]), redo=not a.no_redo)  # 어제분: 마지막 점검 뒤에 올라갈 밤 게시물까지


if __name__ == "__main__":
    main()
