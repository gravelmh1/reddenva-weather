"""새 요리·디저트·도시를 목록에 채워 넣는다 (형 12/29 "요리 디저트를 니가 계속 찾아오는게아니야?" / "모든 컨텐츠!").
무료 Gemini가 아직 목록에 없는 것을 몇 개 제안 → 형식 검사 → Pixabay에 그 음식·도시 영상이 실제로 있는지 확인 → 통과한 것만 data/*.json에 추가.
고르는 쪽(dish.py·dessert.py·city.py)은 90일 안에 나온 것은 다시 안 고르고, 한 번도 안 나온 것을 먼저 고른다.
목록에 '아직 안 나온 것'이 넉넉하면(want개 이상) Gemini를 부르지 않는다 (무료 한도 아끼기).

  python tools/fresh_refill.py dish kr   |  dish us  |  dessert  |  city kr  |  city us   [--want 14] [--n 6] [--dry-run]
"""
import argparse, datetime as dt, json, os, re, sys, time
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
FILES = {"dish": "data/dishes.json", "dessert": "data/desserts.json", "city": "data/cities.json"}
BAN = {"ai", "generated", "anime", "cartoon", "animation", "woman", "man", "girl", "boy", "model", "fashion", "portrait", "text", "logo", "3d", "render"}


def load(kind):
    return json.load(open(os.path.join(ROOT, FILES[kind]), encoding="utf-8"))


def pool(kind, region, d):
    if kind == "city": return d[region]
    items = {k: v for k, v in d.items() if not k.startswith("_")}
    if kind == "dish": items = {k: v for k, v in items.items() if region in v.get("regions", ["kr", "us"])}
    return items


def used_keys(kind, region, days=90):
    cut = (dt.date.today() - dt.timedelta(days=days)).isoformat(); out = set()
    for r in ([region] if kind == "city" else ["kr", "us"]):
        p = os.path.join(ROOT, "state", f"{kind}_{r}.json")
        if os.path.exists(p): out |= {x["key"] for x in json.load(open(p, encoding="utf-8")) if x.get("date", "") >= cut}
    return out


def pix_count(q, key):
    """태그에 검색어 단어가 다 들어 있고 1080 이상·8초 이상인 영상 수."""
    if q.startswith(("pb:", "px:")): return 1
    try:
        hits = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 60, "safesearch": "true"}, timeout=30).json().get("hits", [])
    except Exception: return 0
    kw = set(q.lower().split()); n = 0
    for h in hits:
        w = set(" ".join(t.strip().lower() for t in h["tags"].split(",")).split())
        big = h["videos"].get("large") or h["videos"].get("medium") or {}
        if kw <= w and not (w & BAN) and h.get("duration", 0) >= 8 and big.get("height", 0) >= 1080: n += 1
    time.sleep(0.4)
    return n


def spec(kind, region):
    if kind == "dish":
        who = "Korean home cooks (dishes Koreans love, any cuisine)" if region == "kr" else "American home cooks (dishes Americans love, any cuisine)"
        return who, 'ko, en, regions (["kr"] or ["us"] or ["kr","us"]), info_ko, info_en, why_ko, why_en, ing_ko, ing_en, ing_say_ko, ing_say_en, steps (exactly 4: lab_ko like "1  볶기", ko, say_ko, lab_en like "1  FRY", en, say_en, q), tip_ko, tip_en, end_ko, end_en, q_hero, q_ing'
    if kind == "dessert":
        return "home bakers in Korea and the US", 'ko, en, season (months list, [] = all year), info_ko, info_en, why_ko, why_en, ing_ko, ing_en, ing_say_ko, ing_say_en, steps (exactly 4, same fields as the example), tip_ko, tip_en, end_ko, end_en, q_hero, q_ing'
    if region == "kr":
        return "Korean travelers (world cities)", 'name_ko, where_ko (country), season (best months), line_ko, say_ko, q_hero, spots (exactly 3: name_ko, ko, say_ko, q), q_know, know_ko (exactly 3 [label, text] pairs), know_say_ko, q_end, end_ko, ban'
    return "American travelers (US cities only)", 'name_en, where_en (region like "WEST COAST"), season, line_en, say_en, q_hero, spots (exactly 3: name_en, en, say_en, q), q_know, know_en (exactly 3 [label, text] pairs), know_say_en, q_end, end_en, ban'


def models(key):
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"pageSize": 200}, headers={"x-goog-api-key": key}, timeout=30)
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    names = [n for n in names if "flash" in n and not any(x in n for x in ("image", "tts", "live", "audio", "robotics", "computer", "native", "thinking", "8b"))]
    return sorted([n for n in names if "lite" not in n], reverse=True) + sorted([n for n in names if "lite" in n], reverse=True)   # 레시피는 lite보다 큰 모델 먼저


def ask(kind, region, ex_key, ex, have, n):
    key = os.environ["GEMINI_API_KEY"].strip()
    who, fields = spec(kind, region)
    prompt = f"""You write content for "Red Denva", a cute red panda mascot channel, for {who}.
Suggest {n} NEW {kind}s ({"savory meals only, no desserts or sweets" if kind == "dish" else "sweets and baked goods only" if kind == "dessert" else "cities"}) that are NOT in this list (or any variation of them): {', '.join(sorted(have))}.
Pick popular, recognizable ones that have plenty of real stock video footage (common words a stock video site would tag). The first q_hero word must be the plain common name (like "chili", "cheesecake", "philadelphia").
Return ONLY a JSON object: {{"<lowercase_ascii_key>": {{...}}, ...}} where each value has EXACTLY the same fields and style as this example ({ex_key}):
{json.dumps(ex, ensure_ascii=False)}
Fields: {fields}.
Rules:
- Write every sentence yourself in the same short, warm style and the same lengths as the example. Korean must sound natural and casual-polite (해요체). No prices, dates or weekdays.
- Recipes: use common basic amounts; steps must really work. Never copy text from any website.
- Cities: only facts you are sure of (famous landmarks, well-known food). If unsure of a number (flight time, height, year), write a fact without numbers instead.
- q, q_hero, q_ing, q_know, q_end: 2-4 short English stock-video search words each, most specific first, ending with a general one (e.g. "chili", "chili beans", "cooking"). Never use "pb:" or "px:".
- end_ko/end_en: a light one-liner, may use a small money/investing pun like the example.
"""
    last = None
    for m in (models(key)[:6] * 2):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}}, timeout=240)
        except requests.RequestException as e: last = f"{m} {type(e).__name__}"; time.sleep(10); continue
        if not r.ok: last = f"{m} {r.status_code}"; time.sleep(15 if r.status_code in (429, 503) else 3); continue
        try:
            j = json.loads(re.sub(r"^```json|```$", "", r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip())
            if isinstance(j, dict) and j: return j
        except Exception as e: last = f"{m} {type(e).__name__} {e}"
    raise RuntimeError(f"Gemini 실패: {last}")


def same_shape(ex, v, path=""):
    """예시와 같은 필드·형태인지 (리스트 길이는 단계·명소 수만 맞춤)."""
    if isinstance(ex, dict):
        if not isinstance(v, dict): return f"{path} dict 아님"
        miss = [k for k in ex if k not in v and k not in ("speak_en", "ban", "season")]
        if miss: return f"{path} 빠짐 {miss}"
        for k in ex:
            if k in v and k not in ("season", "ban", "regions"):
                e = same_shape(ex[k], v[k], f"{path}.{k}")
                if e: return e
        return None
    if isinstance(ex, list):
        if not isinstance(v, list) or not v: return f"{path} 빈 목록"
        if path.endswith(("steps", "spots", "know_ko", "know_en")) and len(v) != len(ex): return f"{path} 개수 {len(v)}≠{len(ex)}"
        if ex and isinstance(ex[0], (dict, list)):
            for i, x in enumerate(v):
                e = same_shape(ex[0], x, f"{path}[{i}]")
                if e: return e
        return None
    if isinstance(ex, str):
        if not isinstance(v, str) or not v.strip(): return f"{path} 글 없음"
        if len(v) > max(60, len(ex) * 2.2): return f"{path} 너무 김"
    return None


def fix_q(kind, v, key):
    """장면 검색어마다 영상이 하나라도 있는 말이 남게. 주인공(q_hero)은 그 음식·도시 영상이 3개 이상이어야 통과."""
    gen = {"dish": ["cooking", "kitchen"], "dessert": ["baking", "dessert"], "city": ["city", "travel"]}[kind]
    hero = [q for q in v.get("q_hero", []) if isinstance(q, str) and q.strip() and not q.startswith(("pb:", "px:"))]
    cnt = {q: pix_count(q, key) for q in hero[:4]}
    if max(cnt.values(), default=0) < 2: return f"주인공 영상 부족 ({cnt})"
    v["q_hero"] = sorted(hero[:4], key=lambda q: -min(cnt.get(q, 0), 2))   # 2개 이상이면 이름 그대로인 검색어(앞쪽) 유지   # 영상 있는 검색어를 앞으로
    def clean(qs): return [q for q in qs if isinstance(q, str) and q.strip() and not q.startswith(("pb:", "px:"))][:4]
    for sc in v.get("steps", []) + v.get("spots", []):
        qs = clean(sc.get("q", []))
        sc["q"] = [q for q in qs if pix_count(q, key) > 0][:3] + gen
    for k in ("q_ing", "q_know", "q_end"):
        if k in v: v[k] = clean(v[k]) + gen
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=list(FILES)); ap.add_argument("region", nargs="?", default="kr")
    ap.add_argument("--want", type=int, default=14); ap.add_argument("--n", type=int, default=4); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    d = load(a.kind); P = pool(a.kind, a.region, d); recent = used_keys(a.kind, a.region)
    fresh = [k for k in P if k not in recent]
    print(f"{a.kind} {a.region}: 목록 {len(P)}, 90일 안에 나옴 {len(recent & set(P))}, 아직 안 나온 것 {len(fresh)}")
    if len(fresh) >= a.want: print("넉넉함 → 이번엔 안 채움"); return
    pkey = os.environ["PIXABAY_API_KEY"].strip()
    allkeys = set(P) | (set(d.get("kr", {})) | set(d.get("us", {})) if a.kind == "city" else {k for k in d if not k.startswith("_")})
    names = {(v.get("ko") or v.get("name_ko") or v.get("en") or v.get("name_en") or k) for k, v in (P.items())} | allkeys
    if a.kind in ("dish", "dessert"):   # 요리에 디저트가, 디저트에 요리가 섞이지 않게 (12/29 브라우니·팬케이크가 요리로 들어옴)
        o = load("dessert" if a.kind == "dish" else "dish"); ok = {k for k in o if not k.startswith("_")}
        names |= ok | {o[k].get("ko", "") for k in ok} | {o[k].get("en", "") for k in ok}; allkeys |= ok | {k + "s" for k in ok} | {k.rstrip("s") for k in ok}
    ex_key = next(iter(P)); ex = P[ex_key]
    added = []
    for _ in range(3):   # 한 번에 조금씩(무료 모델이 긴 답에서 자주 시간 초과), 모자라면 다시
        if len(fresh) + len(added) >= a.want: break
        try: got = ask(a.kind, a.region, ex_key, ex, names | set(added), a.n)
        except Exception as e: print("  Gemini 실패:", e); break
        added += take(a, d, got, ex, allkeys, pkey)
    if added and not a.dry_run:
        json.dump(d, open(os.path.join(ROOT, FILES[a.kind]), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{a.kind} {a.region}: {len(added)}개 추가 {added}")


def take(a, d, got, ex, allkeys, pkey):
    added = []
    for k, v in got.items():
        k = re.sub(r"[^a-z0-9]", "", k.lower())[:20]
        if not k or k in allkeys: print("  건너뜀(이미 있음):", k); continue
        if a.kind == "dish": v["regions"] = [a.region] if a.region not in (v.get("regions") or []) else v["regions"]
        if a.kind == "dessert": v.setdefault("season", [])
        if a.kind == "city": v.setdefault("ban", ["highway", "freeway", "traffic", "cars"])
        e = same_shape(ex, v) or fix_q(a.kind, v, pkey)
        if e: print("  탈락:", k, e); continue
        v["auto"] = dt.date.today().isoformat()   # 자동으로 채운 것 (형 12/29)
        (d[a.region] if a.kind == "city" else d)[k] = v; allkeys.add(k); added.append(k)
        print("  추가:", k, v.get("ko") or v.get("name_ko") or v.get("name_en"))
    return added


if __name__ == "__main__":
    main()
