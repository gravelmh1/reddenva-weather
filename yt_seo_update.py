"""이미 올린 유튜브 쇼츠의 제목·설명·태그를 검색 잘 되게 다듬는다 (형 12/28 "그거 할까요?" → "예.").
영상은 그대로(다시 올리지 않음), 글자 정보만. state/links-{region}.json 에 기록된 영상만.

  python yt_seo_update.py --region kr [--dry]
"""
import argparse, json, os, re
import requests
import yt_meta, yt_post, yt_topic

API = yt_meta.API


def subject(kind, region, title):
    t = title.split(" #")[0].strip()
    tables = {"dish": [yt_topic.DISH], "dessert": [yt_topic.DESSERT], "city": [yt_topic.CITY_KR, yt_topic.CITY_US], "facts": [yt_topic.FACT], "mood": [yt_topic.MOOD]}
    for tb in tables.get(kind, []):
        for v in tb.values():
            try: (thk, tik, the, tie) = v
            except Exception: continue
            for th, ti in ((thk, tik), (the, tie)):
                if ti and t.startswith(ti.split(" |")[0].strip()): return th[1]
    if kind in ("baby", "puppy"):
        m = re.search(r"아기 ([가-힣]+)", t)
        if m: return m.group(1)
        en = re.sub(r"[^A-Za-z ]", " ", t)
        en = re.split(r"\b(?:Too Cute|Instant Mood|Pure Cuteness|Cuteness Overload|Mood Boost|Is|Are|Will|Can|Just|Says)\b", en)[0]
        en = re.sub(r"^\s*Baby\s+", "", en).strip()
        if 0 < len(en.split()) <= 3: return en
    return ""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True); ap.add_argument("--dry", action="store_true"); a = ap.parse_args()
    R = a.region
    links = json.load(open(f"state/links-{R}.json", encoding="utf-8"))
    tok = yt_post.access_token(R)
    if not tok: raise SystemExit("YouTube 토큰 없음")
    H = {"Authorization": f"Bearer {tok}"}
    done = skip = 0
    for key, v in links.items():
        vid = v.get("youtube")
        if not vid: continue
        vid = re.sub(r".*(?:shorts/|v=)", "", vid).split("?")[0].split("&")[0]
        slot = re.sub(r"-\d{4}-\d{2}-\d{2}$", "", key)
        kind = "pick" if slot.startswith("pick") else slot
        r = requests.get(f"{API}/videos", params={"part": "snippet", "id": vid}, headers=H, timeout=30)
        if not r.ok or not r.json().get("items"): print("못 읽음", key, vid, r.status_code); skip += 1; continue
        sn = r.json()["items"][0]["snippet"]
        title, desc, tags = sn.get("title", ""), sn.get("description", ""), sn.get("tags") or []
        kws, line, suffix = yt_meta.seo_extras(kind, R, subject(kind, R, title))
        if not kws: skip += 1; continue
        nt = title
        sj = yt_meta._clean_subj(subject(kind, R, title), R)
        if suffix and suffix.lower() not in title.lower() and " #" in title:
            base, tg = title.rsplit(" #", 1)
            add = f" | {suffix}" if R == "us" else (f" {suffix}" if sj and base.rstrip(" 🎄🍪").endswith(sj) else f" | {sj} {suffix}")
            if len(base + add + " #" + tg) <= 100: nt = base + add + " #" + tg
        nd = desc
        if "🔎" not in desc:
            parts = desc.split("\n\n", 2)
            nd = "\n\n".join(parts[:2] + ["🔎 " + line] + parts[2:]) if len(parts) >= 2 else desc + "\n\n🔎 " + line
        nt_tags, total = [], 0
        for t in kws + tags:
            if t and t.lower() not in {x.lower() for x in nt_tags} and total + len(t) + 3 < 480: nt_tags.append(t); total += len(t) + 3
        if nt == title and nd == desc and nt_tags == tags: skip += 1; continue
        print(key, "|", title, "→", nt, "| tags+", [k for k in kws if k not in tags])
        if a.dry: continue
        body = {"id": vid, "snippet": {"title": nt[:100], "description": nd[:4900], "tags": nt_tags, "categoryId": sn.get("categoryId", "22")}}
        for k in ("defaultLanguage", "defaultAudioLanguage"):
            if sn.get(k): body["snippet"][k] = sn[k]
        u = requests.put(f"{API}/videos", params={"part": "snippet"}, headers={**H, "Content-Type": "application/json"}, json=body, timeout=30)
        if u.ok: done += 1
        else: print("  고침 실패", u.status_code, u.text[:200])
    print(f"{R}: 고침 {done}, 그대로 {skip}")


if __name__ == "__main__":
    main()
