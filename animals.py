"""아기 동물 카드: 아기 동물(강아지 여러 견종 + 다른 동물) 사진·영상 한 개 + 시큰둥한 두 줄.

- --daily: 매일 아침 10시 "오늘의 아기 동물" 영상 릴스 (baby-daily-*.yml이 부름). 지역별로 날마다 다른 동물, state/baby_{region}.json.
- (예전 수요일판 "이번 주 아기 동물"은 지금 어느 워크플로에서도 안 불림. 수요일 13시는 동전 던지기)

- 매주 동물을 바꿔 가며(해마다 섞은 순서, ISO 주차 기준) 사진 후보를 받는다. PEXELS_API_KEY가 있으면 Pexels, 없으면 위키미디어 공용(무료·키 불필요).
- Gemini가 후보 사진을 직접 보고 "진짜 아기 강아지 사진인지, 귀여운지"를 확인해 한 장을 고르고 문구(한국어·영어)를 쓴다.
- 한국판이 먼저 고른 사진·문구를 state/puppy_pick.json 에 남기고, 미국판은 같은 주면 그대로 쓴다.
"""
import argparse, base64, datetime as dt, io, json, os, re, time
from zoneinfo import ZoneInfo
import requests
from PIL import Image
import animals_render, weather
from books import git_push, models

UA = {"User-Agent": "RedDenvaBot/1.0 (https://github.com/gravelmh1/reddenva-weather)"}
# (검색어, 영어 이름, 한국어 이름). 강아지 여러 견종 + 다른 아기 동물. 레서판다는 넣지 않음(형 요청).
SUBJECTS = [("golden retriever puppy", "Golden retriever puppy", "아기 골든 리트리버"), ("kitten", "Kitten", "아기 고양이"), ("shiba inu puppy", "Shiba inu puppy", "아기 시바견"),
            ("duckling", "Duckling", "아기 오리"), ("welsh corgi puppy", "Corgi puppy", "아기 웰시 코기"), ("lamb", "Lamb", "아기 양"), ("samoyed puppy", "Samoyed puppy", "아기 사모예드"),
            ("baby rabbit", "Baby bunny", "아기 토끼"), ("beagle puppy", "Beagle puppy", "아기 비글"), ("sea otter pup", "Sea otter pup", "아기 해달"), ("labrador retriever puppy", "Labrador puppy", "아기 래브라도"),
            ("piglet", "Piglet", "아기 돼지"), ("pomeranian puppy", "Pomeranian puppy", "아기 포메라니안"), ("baby elephant calf", "Baby elephant", "아기 코끼리"), ("siberian husky puppy", "Husky puppy", "아기 허스키"),
            ("fox kit cub", "Fox kit", "아기 여우"), ("dachshund puppy", "Dachshund puppy", "아기 닥스훈트"), ("seal pup", "Seal pup", "아기 물범"), ("french bulldog puppy", "French bulldog puppy", "아기 프렌치 불도그"),
            ("foal", "Foal", "아기 말"), ("poodle puppy", "Poodle puppy", "아기 푸들"), ("baby hedgehog hoglet", "Baby hedgehog", "아기 고슴도치"), ("border collie puppy", "Border collie puppy", "아기 보더 콜리"),
            ("penguin chick", "Penguin chick", "아기 펭귄"), ("maltese puppy", "Maltese puppy", "아기 몰티즈"), ("baby goat kid", "Baby goat", "아기 염소"), ("bernese mountain dog puppy", "Bernese puppy", "아기 버니즈"),
            ("fawn deer", "Fawn", "아기 사슴"), ("pug puppy", "Pug puppy", "아기 퍼그"), ("giant panda cub", "Panda cub", "아기 판다"), ("jindo dog puppy", "Jindo puppy", "아기 진돗개"),
            ("koala joey", "Koala joey", "아기 코알라"), ("bichon frise puppy", "Bichon puppy", "아기 비숑"), ("calf highland cattle", "Highland calf", "아기 소"), ("cocker spaniel puppy", "Cocker spaniel puppy", "아기 코커 스패니얼"),
            ("chick baby chicken", "Chick", "병아리"), ("australian shepherd puppy", "Aussie puppy", "아기 오스트레일리안 셰퍼드"), ("alpaca cria", "Baby alpaca", "아기 알파카"), ("akita puppy", "Akita puppy", "아기 아키타"),
            ("polar bear cub", "Polar bear cub", "아기 북극곰"), ("schnauzer puppy", "Schnauzer puppy", "아기 슈나우저"), ("baby capybara", "Baby capybara", "아기 카피바라"), ("chihuahua puppy", "Chihuahua puppy", "아기 치와와"),
            ("lion cub", "Lion cub", "아기 사자"), ("shih tzu puppy", "Shih tzu puppy", "아기 시추"), ("baby hamster", "Baby hamster", "아기 햄스터"), ("great pyrenees puppy", "Great Pyrenees puppy", "아기 그레이트 피레니즈"),
            ("gosling", "Gosling", "아기 거위"), ("yorkshire terrier puppy", "Yorkie puppy", "아기 요크셔 테리어"), ("baby sloth", "Baby sloth", "아기 나무늘보"), ("german shepherd puppy", "German shepherd puppy", "아기 저먼 셰퍼드"),
            ("tiger cub", "Tiger cub", "아기 호랑이"),
            # 형 12/29 "동물들도!!!!": 새 동물 더 (영상이 없으면 이 동물은 건너뛰고 다음으로)
            ("baby giraffe", "Baby giraffe", "아기 기린"), ("zebra foal", "Zebra foal", "아기 얼룩말"), ("baby monkey", "Baby monkey", "아기 원숭이"),
            ("kangaroo joey", "Kangaroo joey", "아기 캥거루"), ("baby squirrel", "Baby squirrel", "아기 다람쥐"), ("cygnet swan", "Cygnet", "아기 백조"),
            ("owlet owl", "Owlet", "아기 부엉이"), ("baby turtle", "Baby turtle", "아기 거북"), ("baby gorilla", "Baby gorilla", "아기 고릴라"),
            ("baby orangutan", "Baby orangutan", "아기 오랑우탄"), ("baby bear cub", "Bear cub", "아기 곰"), ("baby raccoon", "Baby raccoon", "아기 너구리")]


# 같은 종류로 묶기: 견종은 전부 "강아지"(Pixabay에선 어차피 "아기 강아지"로 나감), 고양이·소·닭 등도 한 묶음.
# 12/15 형: "강아지가 여러 번 중복" → 최근 기록을 검색어가 아니라 이 묶음으로 남겨, 같은 동물이 며칠 안에 다시 안 나오게.
GROUP = {"kitten": "cat", "calf highland cattle": "cow", "calf": "cow", "chick baby chicken": "chick", "chick": "chick",
         "baby rabbit": "rabbit", "bunny": "rabbit", "baby goat kid": "goat", "baby goat": "goat", "penguin chick": "penguin"}
RECENT_STRICT, RECENT_LOOSE = 28, 7  # 형 12/29 "동물들도": 최근 28번 안에 나온 묶음은 먼저 피하고(약 한 달), 영상이 정 없으면 최근 7번만 피함


def group(q):
    q = (q or "").lower().strip()
    if q.endswith("puppy") or q == "puppy": return "dog"
    return GROUP.get(q, q)


def name_group(ko):
    """게시된 이름(name_ko)으로도 묶음을 남긴다(예: 펭귄 검색인데 실제로는 아기 오리 영상)."""
    ko = (ko or "").strip()
    if ko in ("아기 강아지",) or any(ko == k for q, _, k in SUBJECTS if group(q) == "dog"): return "dog"
    for q, _, k in SUBJECTS + SAFE_VIDEO:
        if k == ko: return group(q)
    return "ko:" + ko if ko else ""


def order(year):
    """해마다 순서를 섞는다(연도가 씨앗이라 한국판·미국판이 같은 주에 같은 동물을 고름)."""
    import random
    idx = list(range(len(SUBJECTS))); random.Random(year * 7919).shuffle(idx); return idx


def commons(q):
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=25, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{q} filetype:bitmap", "gsrlimit": 20,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1400})
    out = []
    for p in sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]; em = ii.get("extmetadata", {}); lic = em.get("LicenseShortName", {}).get("value", "")
        if ii.get("mime") != "image/jpeg" or ii.get("width", 0) < 1200 or ii.get("height", 0) < 900: continue
        if not re.match(r"(CC0|CC BY|Public domain)", lic, re.I): continue
        artist = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", em.get("Artist", {}).get("value", ""))).strip(); artist = re.split(r"\s+\.\s+|Photo uploaded|\(talk\)| from ", artist)[0].strip()[:32] or "Wikimedia Commons"
        out.append({"id": "wm:" + p["title"], "url": ii["thumburl"], "artist": artist, "license": "퍼블릭 도메인" if re.match(r"(CC0|Public)", lic, re.I) else lic, "src": "Wikimedia Commons"})
    return out


def pexels(q, key):
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key}, params={"query": q, "per_page": 15}, timeout=25)
    if not r.ok: print("Pexels 응답", r.status_code); return []
    return [{"id": f"px:{p['id']}", "url": p["src"]["large2x"], "artist": p.get("photographer", "")[:40], "license": "", "src": "Pexels"} for p in r.json().get("photos", [])]


def pixabay_videos(q, key):
    """Pixabay 무료 영상(Pixabay 라이선스: 상업적 사용 가능, 출처 표기 의무 없음). 6~40초, 짧은 변 1080 이상 파일만.
    세로 영상 필터가 없어서 가로 영상이 대부분 → 릴스에선 가운데를 잘라 씀(focus_x)."""
    out = []
    for page in (1, 2):
        r = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 50, "page": page, "safesearch": "true", "video_type": "film"}, timeout=25)
        if not r.ok: print("Pixabay 영상 응답", r.status_code); break
        hits = r.json().get("hits", [])
        for v in hits:
            if not (6 <= v.get("duration", 0) <= 40): continue
            fs = [f for f in (v.get("videos") or {}).values() if f.get("url") and min(f.get("width") or 0, f.get("height") or 0) >= 1080]
            if not fs: continue
            f = min(fs, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0))  # 1080p급 중 가장 작은 파일
            th = next((x.get("thumbnail") for x in (v.get("videos") or {}).values() if x.get("thumbnail")), "")
            if not th: continue
            out.append({"id": f"pbv:{v['id']}", "url": th, "frames": [], "video": f["url"], "vw": f["width"], "vh": f["height"], "dur": v["duration"],
                        "portrait": f["height"] > f["width"], "likes": v.get("likes", 0), "cap": v.get("tags", ""), "artist": (v.get("user") or "")[:40], "license": "", "src": "Pixabay"})
        if len(out) >= 12 or len(hits) < 50: break
    out.sort(key=lambda c: (c["dur"] < 12, not c["portrait"], -c["likes"]))  # 12초 이상 먼저, 세로, 그다음 인기순
    return out


def pexels_videos(q, key):
    """Pexels 무료 영상(상업적 사용 가능, 출처 표기 의무 없음). 세로 영상 우선, 6~40초, 1080p 이상 파일이 있는 것만."""
    out = []
    for ori in ("portrait", None):
        params = {"query": q, "per_page": 20, "size": "medium"}
        if ori: params["orientation"] = ori
        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key}, params=params, timeout=25)
        if not r.ok: print("Pexels 영상 응답", r.status_code); break
        for v in r.json().get("videos", []):
            if not (6 <= v.get("duration", 0) <= 40): continue
            fs = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and min(f.get("width") or 0, f.get("height") or 0) >= 1080]
            if not fs: continue
            f = min(fs, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0))  # 1080p급 중 가장 작은 파일
            pics = [p["picture"] for p in v.get("video_pictures", [])]
            out.append({"id": f"pxv:{v['id']}", "url": v["image"], "frames": [pics[len(pics) // 3], pics[2 * len(pics) // 3]] if len(pics) >= 3 else [],
                        "video": f["link"], "vw": f.get("width"), "vh": f.get("height"), "dur": v["duration"], "portrait": f["height"] > f["width"],
                        "artist": (v.get("user") or {}).get("name", "")[:40], "license": "", "src": "Pexels"})
        if len(out) >= 6: break
    out.sort(key=lambda c: not c["portrait"])  # 세로 영상 먼저
    return out


def commons_videos(q):
    """위키미디어 공용 영상(CC0·CC BY·퍼블릭 도메인만). Pexels 키가 없을 때 쓰는 무료 대안. 출처·라이선스 표기.
    공용엔 영상이 적어서 견종 이름으로 안 나오면 'puppy'처럼 넓혀서 다시 찾는다."""
    out = _commons_videos(q)
    if len(out) < 3 and len(q.split()) > 1:
        out += [dict(c, broad=q.split()[-1]) for c in _commons_videos(q.split()[-1]) if c["id"] not in {o["id"] for o in out}]
    return out


def _commons_videos(q):
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=25, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{q} filetype:video", "gsrlimit": 25,
        "prop": "videoinfo", "viprop": "url|size|mime|extmetadata|derivatives", "viurlwidth": 1280})
    out = []
    for p in sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        vi = (p.get("videoinfo") or [{}])[0]; em = vi.get("extmetadata", {}); lic = em.get("LicenseShortName", {}).get("value", "")
        dur = float(vi.get("duration") or 0); w, h = vi.get("width", 0), vi.get("height", 0)
        if not (6 <= dur <= 180) or min(w, h) < 720 or not vi.get("thumburl"): continue
        if not re.match(r"(CC0|CC BY|Public domain)", lic, re.I) or re.search(r"\bND\b", lic): continue
        ders = [d for d in vi.get("derivatives", []) if "1080" in d.get("transcodekey", "") or "720" in d.get("transcodekey", "")]
        src = (sorted(ders, key=lambda d: ("1080" not in d["transcodekey"], "webm" not in d["transcodekey"]))[0]["src"] if ders else vi["url"])
        artist = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", em.get("Artist", {}).get("value", ""))).strip()[:32] or "Wikimedia Commons"
        th = vi["thumburl"]; name = th.rsplit("/", 1)[-1]
        frames = [th[: -len(name)] + name.replace("px--", f"px-seek%3D{int(dur * k)}-", 1) for k in (.35, .65)] if "px--" in name else []
        out.append({"id": "wmv:" + p["title"], "url": th, "frames": frames, "video": src, "vw": w, "vh": h, "dur": min(dur, 40), "portrait": h > w,
                    "artist": artist, "license": "퍼블릭 도메인" if re.match(r"(CC0|Public)", lic, re.I) else lic, "src": "Wikimedia Commons"})
    out.sort(key=lambda c: not c["portrait"])
    return out


def judge(cands, en, ko):
    """Gemini가 후보 사진(영상이면 영상의 장면 몇 컷)을 보고 고른다. 쓸 만한 게 없으면 None."""
    key = os.environ["GEMINI_API_KEY"].strip(); parts = []
    for i, c in enumerate(cands):
        im = c["im"].copy(); im.thumbnail((640, 640)); b = io.BytesIO(); im.save(b, "JPEG", quality=80)
        parts += [{"text": f"[photo {i}] caption: {c.get('cap', c['id'])[:90]}"}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}]
        for k, fr in enumerate(c.get("fim", [])):  # 영상 후보: 같은 영상의 다른 장면(움직이는 동안에도 괜찮은지 보라고)
            fr = fr.copy(); fr.thumbnail((480, 480)); b = io.BytesIO(); fr.save(b, "JPEG", quality=75)
            parts += [{"text": f"[photo {i}, later moment {k + 1} of the same video]"}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}]
    vid = any(c.get("video") for c in cands)
    prompt = (f"""Each candidate is a short VIDEO clip, shown as a few still moments; judge the whole clip (all moments must qualify) and write the text about what the baby does in the clip. For video, also reject clips where the baby is asleep, eyes closed, or the face is hidden or turned away for most of the clip, or where nothing happens; prefer clips with a clear, open-eyed face and some small cute movement.\n""" if vid else "") + f"""You are picking ONE photo for a weekly Instagram card "Baby animal of the week" (this week: {en} / {ko}).
Look at each photo. Be a strict photo editor. A photo qualifies ONLY if ALL are true: it is a real photograph of a real BABY animal of that kind that visibly looks very young
(round face, small soft body; NOT an adolescent or adult animal, NOT a statue/toy/drawing; for dogs and cats reject if the caption says 6 months or older);
the baby animal is the clear main subject (an adult parent next to it is fine if the baby is clearly the star), sharp, well lit, with a pleasant background, and is the kind of photo that makes people say "aww" at first glance
(soft expression; reject bared teeth, awkward poses, harsh flash, messy or dirty settings); no people's faces, no watermark or big text, nothing sad (no injury, cage, shelter misery); reject newborns whose eyes are still closed or that look hairless/raw, reject photos where the animal is held in or covered by human hands, and reject anything showing hunting, feeding on prey, or blood.
Rate the best qualifying photo's cuteness 1-10 as "score" honestly (10 = calendar-cover quality). If none qualifies or the best is below 8, return {{"best": -1, "why": "..."}}.
Then write the card text about what THIS baby animal is visibly doing in the photo. Tone: POSITIVE, cute and funny — warm, witty, affectionate humor (the channel concept is "positive, cute, fun"). Dry understatement is fine, but every line must make the baby look adorable or admirable; never negative, mocking, dismissive, sad or sarcastic (no "waste of time", "pointless", "lazy", "failed", "no results", "boring", "no thoughts", "dumb"). Not childish, no emoji, no exclamation marks.
Return ONLY JSON:
{{"best": index, "score": 1..10, "why": "short reason",
 "focus_x": 0..1, "focus_y": 0..1,   // where the baby animal's face is in the photo (fraction of width/height)
 "name_ko": "{ko}" (keep as is unless the photo is clearly a different kind; for a dog or cat breed, if it does not clearly look like that breed use "아기 강아지"/"아기 고양이" and "Puppy"/"Kitten"; max 14 chars), "name_en": "{en}" (max 26 chars),
 "lines_ko": ["첫 줄 (max 17 chars, 명사형/~중. ~음. 식의 건조한 말투. 한국 사람이 읽어 자연스럽고 뜻이 바로 통하는 문장. 쉬운 일상어만 쓰고, 그 동물에 맞지 않는 낱말(예: 코알라에게 '등딱지')은 쓰지 말 것)", "둘째 줄 (max 17 chars)"],
 "lines_en": ["line 1 (max 32 chars)", "line 2 (max 32 chars)"],
 "aside_ko": "이 영상을 본 마스코트 레드덴바의 한마디. 표정은 시큰둥해도 뜻은 꼭 긍정적·귀엽게(감탄·부러움·응원·반함). 부정·비꼼·무시 금지(시간 낭비, 쓸데없음, 멍청 등 X). 사진·문구와 뜻이 이어져야 함 (max 8 chars, 예: 졌다 / 부럽다 / 나도 할래 / 인정 / 심쿵)", "aside_en": "same idea, positive only, max 14 chars (e.g. I lost / Jealous / Me too / Respect / Adorable)"}}
Example of tone — lines_ko: ["코에 눈 묻은 채로 당당함.", "오늘의 패션 완성."], aside_ko: "인정"; lines_en: ["Paws up, waiting for a treat.", "Saying no is not an option."], aside_en: "I lost"."""
    last = None
    for m in (models(key)[:4] * 2):
        try:  # 12/15: Gemini 응답 지연(Read timed out) 하나로 영상 전체를 포기하고 사진으로 나간 일 → 다음 모델로 넘어감
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}] + parts}], "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"}}, timeout=90)
        except requests.RequestException as e: last = f"{m} {type(e).__name__}"; print("  Gemini 연결 실패 → 다음 모델:", last); time.sleep(5); continue
        if not r.ok: last = f"{m} {r.status_code}"; continue
        try:
            j = json.loads(re.sub(r"^```json|```$", "", r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip())
            if int(j.get("best", -1)) < 0 or int(j.get("score", 0)) < 8: print("  쓸 만한 사진 없음:", j.get("score"), j.get("why", "")); return None
            assert 0 <= int(j["best"]) < len(cands)
            assert len(j["lines_ko"]) == 2 and len(j["lines_en"]) == 2 and all(0 < len(x) <= 20 for x in j["lines_ko"]) and all(0 < len(x) <= 36 for x in j["lines_en"])
            assert 0 < len(j["name_ko"]) <= 16 and 0 < len(j["name_en"]) <= 30 and len(j["aside_ko"]) <= 10 and len(j["aside_en"]) <= 16
            assert not re.search(r"[!！]", "".join(j["lines_ko"] + j["lines_en"]))
            return j
        except Exception as e: last = f"{m} {type(e).__name__} {e}"
    raise RuntimeError(f"Gemini 실패: {last}")


# 영상 예비 목록: 무료 영상이 많은 동물(Pixabay에서 늘 쓸 만한 게 나옴). 차례 동물(견종·해달 등)에서 영상을 못 찾으면 여기서 고른다.
# 12/4: 퍼그·해달·몰티즈·물범·골든리트리버가 연달아 탈락해 사진 카드로 나간 일이 있어서 추가.
SAFE_VIDEO = [("puppy", "Puppy", "아기 강아지"), ("kitten", "Kitten", "아기 고양이"), ("duckling", "Duckling", "아기 오리"), ("lamb", "Lamb", "아기 양"),
              ("baby goat", "Baby goat", "아기 염소"), ("chick", "Chick", "병아리"), ("piglet", "Piglet", "아기 돼지"), ("bunny", "Baby bunny", "아기 토끼"),
              ("foal", "Foal", "아기 말"), ("calf", "Calf", "아기 소")]


def choose(year, week_no, used, video=False, avoid=(), loose=None):
    """이번 주 차례의 동물부터 순서대로 후보를 받아 고른다. video=True면 영상 후보(Pixabay 우선),
    차례 동물에서 못 찾으면 SAFE_VIDEO(영상 많은 동물)에서 날마다 다른 순서로 더 찾는다 → 사진으로 떨어지는 일이 없게.
    avoid = 최근 14일 동물 묶음(먼저 피함), loose = 최근 5번 묶음(영상이 정 없을 때도 이것만은 피함)."""
    key = os.environ.get("PEXELS_API_KEY", "").strip(); pkey = os.environ.get("PIXABAY_API_KEY", "").strip(); t0 = time.time(); idx = order(year)
    avoid = set(avoid); loose = avoid if loose is None else set(loose)
    rot = [SUBJECTS[idx[(week_no + k) % len(idx)]] for k in range(len(idx))]
    safe = [SAFE_VIDEO[(week_no + k) % len(SAFE_VIDEO)] for k in range(len(SAFE_VIDEO))] if video else []
    seen = set(); subs = []
    for lst, is_safe, bad in ((rot, False, avoid), (safe, True, avoid), (safe, True, loose)):  # 같은 묶음은 하루에 한 번만 시도
        for s_ in lst:
            g = group(s_[0])
            if g in bad or (g, is_safe) in seen: continue
            seen.add((g, is_safe)); subs.append((s_, is_safe))
    for (q, en, ko), safe in subs:
        if not safe and time.time() - t0 > 80: continue  # 차례 동물은 80초까지만, 그다음은 예비 목록
        if time.time() - t0 > 300: break
        if video:  # 영상: Pixabay → (키 있으면) Pexels → 위키미디어 공용
            src = (pixabay_videos(q, pkey) if pkey else []) or (pexels_videos(q, key) if key else []) or commons_videos(q)
        else: src = pexels(q, key) if key else commons(q)
        cands = [c for c in src if c["id"] not in used][:8 if video else 10]; got = []
        for c in cands:
            try:
                get = lambda u: Image.open(io.BytesIO(requests.get(u, headers=UA, timeout=25).content)).convert("RGB")
                c["im"] = get(c["url"]); c["fim"] = [get(u) for u in c.get("frames", [])]; got.append(c)
            except Exception as e: print("  사진 받기 실패", str(e)[:60])
        print(f"{en}: 후보 {len(got)}장")
        if got:
            try: j = judge(got, en, ko)
            except Exception as e: print(f"  {en} 심사 실패 → 다음 동물:", str(e)[:120]); continue
            if j:
                c = got[int(j["best"])]
                if c.get("broad") == "puppy" and j["name_ko"] == ko: j.update(name_ko="아기 강아지", name_en="Puppy")  # 넓혀 찾은 영상은 견종을 모름
                c["q"] = q; return c, j
    raise RuntimeError("쓸 만한 아기 동물 사진을 못 찾음 → 이번 주는 올리지 않음")


def fetch_video(pick, week):
    """고른 영상을 받아 둔다(저장소엔 안 올림: reel_in/은 .gitignore). 한 장면을 카드 사진으로 쓴다."""
    os.makedirs("reel_in", exist_ok=True); path = os.path.abspath(f"reel_in/puppy-video-{week}.mp4")  # week = 주차 또는 지역-날짜
    if not os.path.exists(path):
        r = requests.get(pick["video"], headers=UA, timeout=120); r.raise_for_status(); open(path, "wb").write(r.content)
    return path


def video_frame(path, at, out):
    import shutil, subprocess
    ff = shutil.which("ffmpeg")
    if not ff: import imageio_ffmpeg; ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(at), "-i", path, "-frames:v", "1", "-q:v", "2", out], check=True)


def build(region, pick, day, photo, daily=False):
    ko = region == "kr"; d = dt.date.fromisoformat(day); L = "ko" if ko else "en"
    credit = " · ".join(x for x in (pick["artist"], pick["license"], pick["src"]) if x)
    if daily:
        c = dict(top=("오늘의 아기 동물" if ko else "TODAY'S BABY ANIMAL"),  # 형 12/20: 날짜·요일 넣지 않기
                 handle=f"@reddenva.{region}", photo=photo, focus=(pick["focus_x"], pick["focus_y"]), star="오늘의 주인공" if ko else "Today's star",
                 badge="오늘의 아기 동물" if ko else "Today's baby animal", name=pick[f"name_{L}"], lines=pick[f"lines_{L}"], aside=pick[f"aside_{L}"],
                 foot=[("사진: " if ko else "Photo: ") + credit, "레드덴바 · 매일 아침 10시, 귀여운 것만 봅니다" if ko else "Red Denva · Every day at 10 AM, cute things only"])
        tag = re.sub(r'[^0-9A-Za-z가-힣]' if ko else r'[^0-9A-Za-z]', '', c['name'])
        cap = (f"🐾 오늘의 아기 동물: {c['name']}\n\n#{tag} #아기동물 #귀여운동물 #오늘의아기동물 #귀여운것만 #레드덴바" if ko else
               f"🐾 Today's baby animal: {c['name']}\n\n#{tag} #babyanimals #cuteanimals #dailycute #cute #reddenva")
        return c, cap
    c = dict(top=(f"WEDNESDAY BABY · {d:%Y.%m.%d} ({'월화수목금토일'[d.weekday()]})" if ko else f"WEDNESDAY BABY · {d:%b %d, %Y} ({d:%a})".upper()),
             handle=f"@reddenva.{region}", photo=photo, focus=(pick["focus_x"], pick["focus_y"]),
             badge="이번 주 아기 동물" if ko else "Baby animal of the week", name=pick[f"name_{L}"], lines=pick[f"lines_{L}"], aside=pick[f"aside_{L}"],
             foot=[("사진: " if ko else "Photo: ") + credit, "레드덴바 · 매주 수요일, 귀여운 것만 봅니다" if ko else "Red Denva · Every Wednesday, cute things only"])
    cap = (f"🐾 이번 주 아기 동물: {c['name']}\n\n#{re.sub(r'[^0-9A-Za-z가-힣]', '', c['name'])} #아기동물 #귀여운동물 #수요일 #귀여운것만 #레드덴바" if ko else
           f"🐾 Baby animal of the week: {c['name']}\n\n#{re.sub(r'[^0-9A-Za-z]', '', c['name'])} #babyanimals #cuteanimals #wednesday #cute #reddenva")
    return c, cap


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"])
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--video", action="store_true", help="사진 대신 아기 동물 영상(Pixabay, 예비 Pexels(릴스용). 못 찾으면 사진으로")
    ap.add_argument("--daily", action="store_true", help="매일 10시 '오늘의 아기 동물' (영상 우선, 지역별로 날마다 다른 동물)")
    ap.add_argument("--day", help="시험용: 이 날짜인 척 (예: 2026-12-02, --force와 함께)")
    a = ap.parse_args(); region = a.region
    tz = ZoneInfo(weather.REGIONS[region]["tz"]); today = dt.date.fromisoformat(a.day) if a.day else dt.datetime.now(tz).date(); day = today.isoformat()
    os.makedirs("out", exist_ok=True); os.makedirs("state", exist_ok=True)
    kind = "baby" if a.daily else "puppy"
    if a.daily: a.video = True
    if not a.force and not a.daily and today.weekday() != 2:
        print("수요일이 아님 → 건너뜀"); return
    lp = f"out/{kind}-{region}-latest.json"
    if not a.force and os.path.exists(lp) and json.load(open(lp, encoding="utf-8")).get("date") == day:
        print("오늘 이미 만들었음. 건너뜀"); return
    iso = today.isocalendar(); week = f"{iso[0]}-W{iso[1]:02d}"; pf = "state/puppy_pick.json"; photo = f"out/puppy-photo-{week}.jpg"
    turn = iso[1]  # 동물 순서표에서 몇 번째 차례인지
    if a.daily:  # 날마다, 지역마다 다른 동물. 사진은 저장소에 안 올림(reel_in/)
        week = f"{region}-{day}"; pf = f"state/baby_{region}.json"; os.makedirs("reel_in", exist_ok=True); photo = f"reel_in/baby-photo-{week}.jpg"
        turn = today.timetuple().tm_yday + (0 if region == "kr" else 26)
    hist = json.load(open(pf, encoding="utf-8")) if os.path.exists(pf) else {"used": [], "pick": {}}
    other = set()
    if a.daily:  # 한국판·미국판이 같은 영상을 쓰지 않게 상대 지역에서 쓴 것도 뺀다
        of = f"state/baby_{'us' if region == 'kr' else 'kr'}.json"
        if os.path.exists(of): other = set(json.load(open(of, encoding="utf-8")).get("used", []))
    pick = hist.get("pick", {})
    if pick.get("week") == week and os.path.exists(photo) and bool(pick.get("video")) == a.video:
        print("이번 주 사진 재사용:", pick["id"])
    else:
        c = j = None
        rg = [g for g in hist.get("recent_groups", []) if g] or [group(q) for q in hist.get("recent", [])]  # 예전 기록은 검색어로 묶음 추정
        strict, loose = set(rg[-RECENT_STRICT:]), set(rg[-RECENT_LOOSE:])
        print("최근 동물 묶음(피함):", rg[-RECENT_STRICT:])
        if a.video:
            if not (os.environ.get("PIXABAY_API_KEY", "").strip() or os.environ.get("PEXELS_API_KEY", "").strip()): print("PIXABAY·PEXELS 키 없음 → 위키미디어 공용 영상에서 찾음")
            for tri in range(2):  # 영상이 기본. 한 번 실패하면 잠깐 쉬고 다시 (사진은 정말 마지막 수단)
                try: c, j = choose(iso[0], turn, set(hist.get("used", [])) | other, video=True, avoid=strict, loose=loose); break
                except Exception as e: print(f"영상 못 찾음({tri + 1}/2):", e); time.sleep(60 if tri == 0 else 0)
            if not c: print("영상 끝내 못 찾음 → 사진으로")
        if not c: c, j = choose(iso[0], turn, set(hist.get("used", [])) | other, avoid=strict, loose=loose)
        c["im"].save(photo, quality=92)
        pick = {"week": week, "id": c["id"], "artist": c["artist"], "license": c["license"], "src": c["src"], **{k: j[k] for k in ("focus_x", "focus_y", "name_ko", "name_en", "lines_ko", "lines_en", "aside_ko", "aside_en")}}
        if c.get("video"): pick.update(video=c["video"], vw=c["vw"], vh=c["vh"], dur=c["dur"])
        if a.daily and c.get("src") == "Pixabay" and re.search(r"(puppy|kitten)$", pick["name_en"], re.I) and pick["name_en"].lower() not in ("puppy", "kitten"):
            # Pixabay는 태그 검색이라 견종이 자주 틀림 → 견종 이름 대신 그냥 강아지·고양이
            cat = "kitten" in pick["name_en"].lower(); pick.update(name_ko="아기 고양이" if cat else "아기 강아지", name_en="Kitten" if cat else "Puppy")
        new_g = [group(c.get("q", ""))]; ng = name_group(pick.get("name_ko"))
        if ng and ng not in new_g: new_g.append(ng)  # 검색과 실제 동물이 다르면 둘 다 피함
        hist = {"used": (hist.get("used", []) + [c["id"]])[-300:], "recent": (hist.get("recent", []) + [c.get("q", "")])[-5:],
                "recent_groups": (rg + new_g)[-60:], "pick": pick}
        print("선택:", c["id"], "|", j.get("score"), j.get("why", "")); print(json.dumps(pick, ensure_ascii=False))
    vpath = None
    if pick.get("video"):
        try:
            vpath = fetch_video(pick, week)
            if not os.path.exists(photo.replace(".jpg", "-v.jpg")):  # 카드 사진 = 영상의 한 장면(1080p 원본에서)
                video_frame(vpath, round(min(pick.get("dur", 10), 12) * .4, 2), photo.replace(".jpg", "-v.jpg"))
            photo = photo.replace(".jpg", "-v.jpg")
        except Exception as e: print("영상 받기 실패 → 사진 카드만:", e); vpath = None
    card, cap = build(region, pick, day, photo, daily=a.daily)
    if vpath: card["foot"][0] = ("영상: " if region == "kr" else "Video: ") + card["foot"][0].split(": ", 1)[1]
    img_rel = f"out/{kind}-{region}-{day}.jpg"; animals_render.card(card, img_rel)
    import reel_data
    reel_data.save(kind, region, {"c": {k: v for k, v in card.items() if k != "photo"}, "cards": [os.path.abspath(img_rel)], "video": vpath,
                                     "vdur": pick.get("dur"), "day": day, "vid_id": pick.get("id")}, photos={"photo": photo})
    json.dump(hist, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if a.dry_run: print("(dry-run) 카드 저장:", img_rel); print(cap); return
    git_push(["out", "state"], f"{kind} {region} {day} card")
    import subprocess
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/{img_rel}"
    for _ in range(12):
        if requests.head(url, timeout=15).ok: break
        time.sleep(5)
    with open(lp, "w", encoding="utf-8") as fh:
        json.dump({"date": day, "image_url": url, "caption": cap, "title": "baby animal of the day" if a.daily else "puppy of the week"}, fh, ensure_ascii=False)
    git_push(["out"], f"{kind} {region} {day} latest.json"); print("저장 완료:", url)


if __name__ == "__main__":
    main()
