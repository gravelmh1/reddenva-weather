"""위키미디어 공용(Wikimedia Commons) 자유 이용 영상 — 실제 장소 영상 (형 12/6 '유튜브는 진짜를'). CC·퍼블릭 도메인만, NC/ND 제외, 출처 표기."""
import re
import requests

H = {"User-Agent": "reddenva-reels/1.0 (https://github.com/gravelmh1/reddenva-weather)"}
BAD = re.compile(r"shoot|gun|police|crime|candidate|election|voices of|protest|riot|fire|accident|crash|funeral|war|military|attack|storm damage|flood|map|animation|diagram|timelapse of a map|logo|slideshow|interview|speech|lecture|press conference|trailer|news|broadcast|tv|\bmusic\b|concert"
                 # 형 12/15: 정치 영상 절대 금지 (좋은 뉴스에 'U S President Visits South Korea' 영상이 걸림)
                 r"|president|prime minister|\bministers?\b|senator|congress|parliament|governor|\bmayor\b|ambassador|diplomat|delegation|summit meeting|\bg7\b|\bg20\b|state visit|\bvisits\b|official visit|white house|blue house|\bcabinet\b|secretary|government|politic|campaign|\brally\b|inaugurat|republican|democrat|\btrump\b|\bbiden\b|\bobama\b|kamala|\bclinton\b|lee jae|yoon suk|moon jae|park geun|대통령|국회|장관|총리|정당|선거|트럼프|이재명|윤석열", re.I)


def _clean(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


STOP = {"the", "and", "of", "in", "at", "on", "for", "usa", "united", "states"}


def _words(term):
    return [w.lower() for w in re.findall(r"[A-Za-z가-힣]+", term) if len(w) > 2 and w.lower() not in STOP]


def video(terms, out, min_sec=6, max_sec=600, min_words=1):
    """terms(검색어 여러 개) 중 처음 맞는 영상을 out(.webm)에 저장 → '작가 · 라이선스' (없으면 None).
    엉뚱한 영상 방지: 검색어의 낱말이 전부 파일 제목에 있어야 함 (12/6 시험에서 다른 동네·사건 영상이 걸림)."""
    for term in [t for t in (terms if isinstance(terms, (list, tuple)) else [terms]) if t]:
        ws = _words(term)
        if len(ws) < min_words: continue
        try:
            j = requests.get("https://commons.wikimedia.org/w/api.php", headers=H, timeout=20, params={
                "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 15, "gsrsearch": f"{term} filetype:video",
                "prop": "videoinfo", "viprop": "url|size|mime|extmetadata|derivatives"}).json()
        except Exception as e: print("  공용 영상 검색 실패:", term, type(e).__name__); continue
        pages = sorted((j.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        for p in pages:
            vi = (p.get("videoinfo") or [{}])[0]; md = vi.get("extmetadata") or {}
            lic = _clean((md.get("LicenseShortName") or {}).get("value"))
            dur = float(vi.get("duration") or 0)
            tl = p.get("title", "").lower()
            if not all(w in tl for w in ws) or BAD.search(p.get("title", "")) or not (min_sec <= dur <= max_sec) or vi.get("height", 0) < 480: continue
            if not re.search(r"CC|Public domain|PD", lic, re.I) or re.search(r"NC|ND", lic): continue
            ders = sorted([d for d in vi.get("derivatives") or [] if "webm" in d.get("type", "") and 480 <= int(d.get("height") or 0) <= 1080],
                          key=lambda d: int(d.get("height") or 0), reverse=True)
            src = ders[0]["src"] if ders else (vi.get("url") if vi.get("height", 0) <= 1440 else None)
            if not src: continue
            try:
                with requests.get(src, headers=H, stream=True, timeout=120) as r:
                    r.raise_for_status(); n = 0
                    with open(out, "wb") as fh:
                        for ch in r.iter_content(1 << 20):
                            fh.write(ch); n += len(ch)
                            if n > 150 << 20: raise RuntimeError("너무 큼")
                art = _clean((md.get("Artist") or {}).get("value"))[:40]
                print(f"  공용 영상: '{term}' {p.get('title')} {vi.get('width')}x{vi.get('height')} {dur:.0f}s {lic}")
                return f"{art} · {lic}".strip(" ·")
            except Exception as e: print("  공용 영상 받기 실패:", type(e).__name__, e)
    return None
