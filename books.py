"""매주 지난주 베스트셀러 1권을 골라 '줄거리·핵심·결론' 카드로 만든다.
순위: 한국=알라딘 한국소설 주간 / 미국=NYT 하드커버 소설. 줄거리: 웹에서 모은 글만 근거로 Gemini가 요약(검색 기능은 안 씀).
사용: python books.py --region kr|us [--dry-run] [--force]"""
import argparse, datetime as dt, json, os, re, subprocess, sys, time, urllib.parse
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
import books_render, weather

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8"}
BAD = ("youtube.com", "instagram.com", "facebook.com", "tiktok.com", "pinterest.", "amazon.", "coupang.")


def sh(*a, check=True): return subprocess.run(a, check=check, capture_output=True, text=True)


def git_push(paths, msg):
    sh("git", "config", "user.name", "weather-bot"); sh("git", "config", "user.email", "weather-bot@users.noreply.github.com")
    sh("git", "add", *paths)
    if sh("git", "diff", "--cached", "--quiet", check=False).returncode == 0: return
    sh("git", "commit", "-m", msg)
    for _ in range(4):
        sh("git", "pull", "--rebase", "--autostash", check=False)
        if sh("git", "push", check=False).returncode == 0: return
        time.sleep(5)
    raise RuntimeError("git push 실패")


# ---------- 1. 순위 ----------
def aladin_list():
    r = requests.get("https://www.aladin.co.kr/shop/common/wbest.aspx?BestType=Bestseller&BranchType=1&CID=50993", headers=UA, timeout=30)
    r.raise_for_status(); soup = BeautifulSoup(r.text, "html.parser")
    m = re.search(r"(\d{4})년\s*(\d{1,2})월\s*(\d)주", soup.get_text(" "))
    period = f"{int(m.group(2))}월 {m.group(3)}주" if m else ""
    out = []
    for box in soup.select("div.ss_book_box"):
        a = box.select_one("a.bo3")
        if not a: continue
        title = re.sub(r"\s*[-(\[].*$", "", a.get_text(strip=True)) if len(a.get_text(strip=True)) > 40 else a.get_text(strip=True)
        author = ""
        for li in box.find_all("li"):
            t = li.get_text(" ", strip=True)
            if "(지은이)" in t:
                author = t.split("(지은이)")[0].strip(); break
        link = a.get("href") or ""
        img = _al_img(box)  # 형 12/6: 진짜 자료 — 실제 표지 (출처: 알라딘)
        out.append(dict(title=title, author=author, desc="", period=period, link=link, cover=re.sub(r"/cover(sum|\d+)?/", "/cover500/", img) if img else None, cover_alt=img))
        if len(out) >= 8: break
    if not out: raise RuntimeError("알라딘 페이지에서 책 목록을 못 읽음 (구조 변경 가능성)")
    return out


def nyt_list():
    key = os.environ.get("NYT_API_KEY", "").strip()
    r = requests.get("https://api.nytimes.com/svc/books/v3/lists/current/hardcover-fiction.json", params={"api-key": key}, timeout=30)
    r.raise_for_status(); res = r.json()["results"]; out = []
    for b in res["books"][:8]:
        out.append(dict(title=b["title"].title().replace("'S", "'s"), author=re.sub(r"^by\s+", "", b["author"], flags=re.I),
                        desc=b.get("description", ""), period=res.get("published_date", ""), cover=b.get("book_image"),
                        weeks=b.get("weeks_on_list"), last=b.get("rank_last_week")))
    return out


def _al_img(box):
    for i in box.select("img"):
        for k in ("src", "data-original", "data-src"):
            u = i.get(k) or ""
            if "aladin.co.kr/product" in u and "/cover" in u: return ("https:" + u) if u.startswith("//") else u.replace("http://", "https://")
    return None


def find_cover(book, region):
    """순위표에 표지가 없을 때(고전 등): 한국 = 알라딘 검색 첫 결과, 미국 = Open Library 표지(무료 공개)."""
    try:
        if region == "kr":
            r = requests.get("https://www.aladin.co.kr/search/wsearchresult.aspx", params={"SearchTarget": "Book", "SearchWord": f"{book['title']} {book.get('author', '')}".strip()}, headers=UA, timeout=20)
            box = BeautifulSoup(r.text, "html.parser").select_one("div.ss_book_box")
            img = (_al_img(box) if box else None) or next(iter(re.findall(r"(?:https?:)?//image\.aladin\.co\.kr/product/[^\"' >]*?/cover\w*/[^\"' >]+?\.(?:jpg|png)", r.text)), None)
            if img and img.startswith("//"): img = "https:" + img
            return [re.sub(r"/cover(sum|\d+)?/", "/cover500/", img), img] if img else []
        j = requests.get("https://openlibrary.org/search.json", params={"title": book["title"], "author": book.get("author", ""), "limit": 3, "fields": "cover_i"}, headers=UA, timeout=20).json()
        ci = next((d["cover_i"] for d in j.get("docs") or [] if d.get("cover_i")), None)
        return [f"https://covers.openlibrary.org/b/id/{ci}-L.jpg"] if ci else []
    except Exception as e: print("표지 검색 실패:", type(e).__name__, e); return []


def cover_photo(book, region=None):
    """실제 표지(알라딘·NYT가 주는 출판사 표지) → 릴스용. 없거나 실패하면 빈 dict (릴스는 표지 없이)."""
    from io import BytesIO
    from PIL import Image
    for u in [book.get("cover"), book.get("cover_alt")] + (find_cover(book, region) if region else []):
        if not u: continue
        try:
            r = requests.get(u, headers=UA, timeout=20); r.raise_for_status()
            im = Image.open(BytesIO(r.content)).convert("RGB")
            if im.width >= 150 and im.height >= 200: print("표지:", u, im.size); return {"cover": im}
        except Exception as e: print("표지 실패:", u, type(e).__name__)
    return {}


# ---------- 2. 줄거리 자료 (공식 API만 사용: 위키백과, Google Books, 네이버 검색 API) ----------
def wiki_text(title, author, lang):
    out = []
    for lg in (("ko", "en") if lang == "ko" else ("en",)):
        try:
            h = {"User-Agent": "reddenva-books/1.0 (https://github.com/gravelmh1/reddenva-weather)"}
            r = requests.get(f"https://{lg}.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": f"{title} {author}", "srlimit": 3, "format": "json"}, headers=h, timeout=20)
            for hit in r.json()["query"]["search"]:
                if re.sub(r"\W+", "", title.lower()) not in re.sub(r"\W+", "", re.sub(r"\(.*?\)", "", hit["title"]).lower()): continue
                e = requests.get(f"https://{lg}.wikipedia.org/w/api.php", params={"action": "query", "prop": "extracts", "explaintext": 1, "titles": hit["title"], "format": "json"}, headers=h, timeout=20).json()
                txt = next(iter(e["query"]["pages"].values())).get("extract", "")
                if len(txt) > 300: out.append(f"[위키백과 {lg}: {hit['title']}]\n{txt[:7000]}"); break
        except Exception as ex: print("위키 실패", lg, type(ex).__name__)
    return out


def google_books(title, author):
    try:
        r = requests.get("https://www.googleapis.com/books/v1/volumes", params={"q": f"intitle:{title} inauthor:{author}", "maxResults": 3}, timeout=20)
        if not r.ok: print("Google Books 응답", r.status_code)
        ds = [i["volumeInfo"].get("description", "") for i in r.json().get("items", [])]
        ds = [d for d in ds if len(d) > 150]
        return [f"[Google Books 소개]\n{d}" for d in ds[:2]]
    except Exception as ex: print("Google Books 실패", type(ex).__name__); return []


def naver_snippets(title, author):
    cid, sec = os.environ.get("NAVER_CLIENT_ID", "").strip(), os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    if not cid: return []
    hdr = {"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec}; lines = []
    for kind in ("blog", "webkr", "news", "kin"):
        try:
            r = requests.get(f"https://openapi.naver.com/v1/search/{kind}.json", params={"query": f"{title} {author} 줄거리", "display": 20, "sort": "sim"}, headers=hdr, timeout=20)
            for it in r.json().get("items", []):
                t = re.sub(r"<[^>]+>|&[a-z]+;", "", it.get("description", ""))
                if title.split()[0] in t or title.split()[0] in re.sub(r"<[^>]+>", "", it.get("title", "")): lines.append(t)
        except Exception as ex: print("네이버 실패", kind, type(ex).__name__)
    return [f"[네이버 검색 요약문 모음]\n" + "\n".join(lines[:60])] if lines else []


def aladin_intro(link):
    """형 12/6 '한국도 베스트셀러': 새 소설은 위키에 없음 → 알라딘 상품 페이지의 책소개·출판사 리뷰를 자료로 (결말 없는 공식 소개)."""
    if not link: return []
    try:
        r = requests.get(link, headers=UA, timeout=25); r.raise_for_status(); soup = BeautifulSoup(r.text, "html.parser")
        out = []
        og = soup.select_one('meta[property="og:description"]')
        if og and len(og.get("content", "")) > 40: out.append(og["content"].strip())
        for box in soup.select("div.Ere_prod_mconts_box"):
            hd = box.get_text(" ", strip=True)[:20]
            if re.search(r"책소개|출판사|줄거리|리뷰", hd):
                t = (box.select_one("div.Ere_prod_mconts_R") or box).get_text(" ", strip=True)
                if len(t) > 80: out.append(t[:3000])
        isbn = (re.search(r"ISBN\s*:?\s*(\d{13})", soup.get_text(" ")) or re.search(r"(97[89]\d{10})", r.text) or [None, None])[1]
        item = (re.search(r"ItemId=(\d+)", link) or [None, None])[1]
        for name in ("Introduce", "PublisherDesc"):
            if not isbn: break
            try:
                g = requests.get("https://www.aladin.co.kr/shop/product/getContents.aspx", params={"ISBN": isbn, "name": name, "type": 0, "date": 0, "ItemId": item or ""},
                                 headers=dict(UA, Referer=link), timeout=20)
                t = BeautifulSoup(g.text, "html.parser").get_text(" ", strip=True)
                if len(t) > 80: out.append(t[:3000])
            except Exception: pass
        out = list(dict.fromkeys(out))
        print("알라딘 소개:", [len(x) for x in out])
        return [f"[알라딘 책소개]\n{x}" for x in out]
    except Exception as e: print("알라딘 소개 실패:", type(e).__name__, e); return []


def gather(book, lang):
    chunks = wiki_text(book["title"], book["author"], lang) + google_books(book["title"], book["author"]) + (aladin_intro(book.get("link")) if lang == "ko" else [])
    print("자료:", [c.split("]")[0] + "]" for c in chunks])
    return "\n\n".join(chunks), []


# ---------- 3. 요약(Gemini, 검색 기능 없이 일반 요약만) ----------
def models(key):
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"pageSize": 200}, headers={"x-goog-api-key": key}, timeout=30)
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    names = [n for n in names if "flash" in n and not any(x in n for x in ("image", "tts", "live", "audio", "robotics", "computer", "native", "thinking", "8b"))]
    return sorted([n for n in names if "lite" in n], reverse=True) + sorted([n for n in names if "lite" not in n], reverse=True)


def summarize(book, material, lang):
    key = os.environ["GEMINI_API_KEY"].strip()
    if lang == "ko":
        spec = ('{"plot": 줄거리 한국어 4~5문장, 최대 170자, 설정과 전개 중심(결말 금지), "keys": [가장 중요한 핵심 1개만, 30자 이내 짧은 문장],'
                ' "quote": [읽은 척 멘트 두 줄, 각 줄 16자 이내, 큰따옴표 없이, 다 읽은 사람이 하는 말투의 완결된 한 문장(예: "결국 ~한 이야기죠", "~가 핵심이에요")을 둘로 나눔, 명사구로 끝내지 말 것], "tag": 12자 이내 한 줄 요약}')
        rule = "한국어로 쓰세요. 결말·반전은 쓰지 마세요."
    else:
        spec = ('{"plot": 4-5 sentences, max 330 characters, premise and setup only (no ending), "keys": [only the single most important key point, max 55 chars],'
                ' "quote": [a casual one-sentence line someone could say to sound like they read it, split into 2 lines, each max 32 chars, no quote marks], "tag": max 24 chars tagline}')
        rule = "Write in English. No ending or twist spoilers."
    prompt = f"""You summarize books for a social card. Use ONLY the facts in SOURCE TEXT (and METADATA). Never invent plot, names or events.
If the sources are thin, write less and stay general. {rule}
QUOTE STYLE: the quote is what someone who FINISHED the book would say in conversation: a confident statement of the book's point or a sharp take/interpretation (e.g. what it is really about, what the author is saying). NEVER a question, a teaser, or anything that makes people want to read it (no 'what will happen', no 'worth reading'). Do not reveal the ending.
PLOT STYLE: first introduce the main characters by who they are (job/role/relationship) so a reader who never heard of the book understands, then what happens. Never use a term (like 'fiancée' or a name) without making clear who it is. Avoid vague filler like 'a complicated love story'; state the concrete conflict instead.
Return ONLY JSON: {spec}

METADATA: title={book['title']}; author={book['author']}; publisher blurb={book.get('desc','')}

SOURCE TEXT:
{material[:24000]}"""
    last = None
    for m in models(key)[:5]:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key},
                          json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}}, timeout=120)
        if r.ok:
            try:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                j = json.loads(re.sub(r"^```json|```$", "", txt.strip()).strip())
                if j.get("plot") and len(j.get("keys", [])) >= 1 and len(j.get("quote", [])) >= 2:
                    print("요약 모델:", m); return j
            except Exception as e: last = f"{m} 파싱 실패 {e}"
        else: last = f"{m} {r.status_code} {r.text[:150]}"
        print("모델 건너뜀:", last)
    raise RuntimeError(f"Gemini 요약 실패: {last}")


# ---------- 4. 카드/캡션 ----------
def build(region, book, j, urls, period):
    ko = region == "kr"; cl = book.get("classic")
    if cl:
        c, cap = build(region, {**book, "classic": False, "rank": 1}, j, urls, period)
        c["badge"] = "이번 주 아는 척 고전" if ko else "This week's classic"
        c["src"] = "위키백과(CC BY-SA)" if ko else "Wikipedia (CC BY-SA)"
        c["top"] = "WEEKLY BOOK · 고전" if ko else "WEEKLY BOOK · CLASSIC"
        c["foot1"] = c["foot1"].replace("순위: 알라딘 한국소설 주간", "고전 코너").replace("Rank: NYT Hardcover Fiction", "Classics corner")
        cap = re.sub(r"지난주 한국소설 베스트 1위", "이번 주 아는 척 고전", cap); cap = re.sub(r"Last week's #1 on the NYT Hardcover Fiction list", "This week's classic", cap)
        return c, cap
    if ko:
        c = dict(top=f"WEEKLY BOOK · {period}차", handle="@reddenva.kr", badge="지난주 한국소설 베스트 1위" if book["rank"] == 1 else f"지난주 한국소설 베스트 {book['rank']}위",
                 src=f"알라딘 {period}", title=book["title"], author=book["author"], tag=j.get("tag", ""),
                 l1="줄거리", plot=j["plot"], l2="핵심", keys=j["keys"], head="이렇게 말하면 읽은 척 가능", headsub="(결론)",
                 quote=[f"“{j['quote'][0].strip('“”\"')}", f"{j['quote'][1].strip('“”\"')}”"],
                 foot1="순위: 알라딘 한국소설 주간 / 줄거리: 웹 자료 기반 AI 요약(결말 제외, 오류 가능)", foot2="마음에 들면 책도 읽어보세요")
        cap = (f"📚 지난주 한국소설 베스트 {book['rank']}위 《{book['title']}》 {book['author']}\n\n"
               f"#{re.sub(r'[^0-9A-Za-z가-힣]', '', book['title'])} #{re.sub(r'[^0-9A-Za-z가-힣]', '', book['author'])} #베스트셀러 #책추천 #소설추천 #아는척가이드 #레드덴바")
    else:
        d = dt.date.fromisoformat(book["period"]) if re.match(r"\d{4}-\d\d-\d\d", book.get("period", "")) else dt.date.today()
        c = dict(top=f"WEEKLY BOOK · NYT {d.strftime('%b %d (%a)').upper()}", handle="@reddenva.us", badge=f"Last week's #{book['rank']} fiction",
                 src="NYT Hardcover Fiction", title=book["title"], author=book["author"], tag=j.get("tag", ""),
                 l1="THE STORY", plot=j["plot"], l2="KEY POINTS", keys=j["keys"], head="Say this to sound like you read it", headsub="",
                 quote=[f"“{j['quote'][0].strip('“”\"')}", f"{j['quote'][1].strip('“”\"')}”"],
                 foot1="Rank: NYT Hardcover Fiction / Summary: AI from public sources, no ending, may contain errors", foot2="If you like it, read the book")
        cap = (f"📚 Last week's #{book['rank']} on the NYT Hardcover Fiction list: {book['title']} by {book['author']}\n\n"
               f"#{re.sub(r'[^0-9A-Za-z]', '', book['title'])} #{re.sub(r'[^0-9A-Za-z]', '', book['author'])} #bookstagram #bestseller #booktok #reddenva")
    return c, cap


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"])
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(); region = a.region; lang = "ko" if region == "kr" else "en"
    tz = ZoneInfo(weather.REGIONS[region]["tz"]); day = dt.datetime.now(tz).date().isoformat()
    os.makedirs("out", exist_ok=True); os.makedirs("state", exist_ok=True)
    if not a.force and dt.date.fromisoformat(day).weekday() != 0:
        print("월요일이 아님 → 건너뜀"); return
    sf = f"state/books_{region}.txt"; posted = open(sf, encoding="utf-8").read().splitlines() if os.path.exists(sf) else []
    if posted and posted[-1].split("|")[0] == day and not a.force:
        print("오늘 이미 만들었음. 건너뜀"); return
    lst = aladin_list() if region == "kr" else nyt_list()
    for i, b in enumerate(lst): b["rank"] = i + 1
    print("목록:", *[f"{b['rank']}. {b['title']} / {b['author']}" for b in lst], sep="\n  ")
    done = {l.split("|")[1] for l in posted if "|" in l}
    pick = None
    seq = lambda b: bool(re.search(r"(\s|-)(\d{1,2})(권)?$|\b(vol\.?|book)\s*\d+$|\d+권", b["title"], re.I)) and not re.search(r"(\s|-)1(권)?$", b["title"])
    lst = [b for b in lst if not seq(b)] + [b for b in lst if seq(b)]  # 시리즈 9·10권 같은 건 뒤로 (처음 보는 사람도 이해되는 책 먼저)
    for cand in lst:
        if cand["title"] in done: continue
        print("후보:", cand["rank"], cand["title"])
        material, urls = gather(cand, lang)
        if len(material) >= 300: pick = cand; break
        print("  자료 부족 → 다음 순위로")
    if not pick:
        print("베스트셀러에 검증 자료 없음 → 고전 코너")
        for ln in open(f"classics_{region}.txt", encoding="utf-8").read().splitlines():
            t, au = ln.split("|")
            if t in done: continue
            cand = {"title": t, "author": au, "rank": 0, "classic": True, "period": ""}
            print("고전 후보:", t); material, urls = gather(cand, lang)
            if len(material) >= 300: pick = cand; break
        if not pick: raise RuntimeError("고전에서도 자료를 못 찾음 → 이번 주는 올리지 않음")
    print("선택:", pick["rank"], pick["title"])
    j = summarize(pick, material, lang)
    print(json.dumps(j, ensure_ascii=False, indent=1))
    c, cap = build(region, pick, j, urls, pick.get("period", ""))
    img_rel = f"out/books-{region}-{day}.jpg"; books_render.card(c, img_rel)
    import reel_data; reel_data.save("books", region, {"c": c, "rank": pick.get("rank"), "classic": bool(pick.get("classic")), "weeks": pick.get("weeks"),
                                                       "cards": [os.path.abspath(img_rel)]}, photos=cover_photo(pick, region))
    if a.dry_run: print("(dry-run) 카드 저장:", img_rel); print(cap); return
    with open(sf, "a", encoding="utf-8") as fh: fh.write(f"{day}|{pick['title']}\n")
    git_push(["out", "state"], f"books {region} {day} card")
    repo, br = os.environ["GITHUB_REPOSITORY"], os.environ.get("GITHUB_REF_NAME", "main")
    url = f"https://raw.githubusercontent.com/{repo}/{br}/{img_rel}"
    for _ in range(12):
        if requests.head(url, timeout=15).ok: break
        time.sleep(5)
    with open(f"out/books-{region}-latest.json", "w", encoding="utf-8") as fh:
        json.dump({"date": day, "image_url": url, "caption": cap, "title": pick["title"]}, fh, ensure_ascii=False)
    git_push(["out"], f"books {region} {day} latest.json"); print("저장 완료:", url)


if __name__ == "__main__":
    main()
