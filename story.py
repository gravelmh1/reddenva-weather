"""형 12/26: 형의 스레드 글을 레드덴바 목소리 릴스로 (한 번만). data/story-kr.json → reel_out/story-kr.mp4
  python story.py            # 영상 만들기
  python story.py --post     # 형이 본 샘플(samples 브랜치 story/) 그대로 올릴 준비 → ig_post/yt_post --slot story
"""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)


TZ = {"kr": "Asia/Seoul", "us": "America/Los_Angeles"}


def main(region="kr"):
    import reel, reel_data
    d = json.load(open(os.path.join(ROOT, f"data/story-{region}.json"), encoding="utf-8"))
    day = dt.datetime.now(ZoneInfo(TZ[region])).date().isoformat()
    d["day"] = day; os.makedirs("reel_out", exist_ok=True)
    reel_data.save("story", region, d)
    stem = f"reel_out/story-{region}"
    if not reel.cute("story", region, stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("영상 못 만듦")
    print("만듦:", stem + ".mp4")


def prep_post(region="kr"):
    """형 12/26 "올려": 형이 확인한 샘플 영상 그대로 (다시 만들지 않음)."""
    import requests, reel
    day = dt.datetime.now(ZoneInfo(TZ[region])).date().isoformat(); os.makedirs("reel_out", exist_ok=True); os.makedirs("out", exist_ok=True)
    raw = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/samples/story"
    paths = []
    for ext in ("mp4", "jpg"):
        p = f"reel_out/story-{region}-{day}.{ext}"
        r = requests.get(f"{raw}/story-{region}.{ext}", timeout=120); r.raise_for_status(); open(p, "wb").write(r.content); paths.append(p)
    vu, cu = reel.upload(paths)
    d = json.load(open(os.path.join(ROOT, f"data/story-{region}.json"), encoding="utf-8"))
    meta = {"date": day, "image_url": cu, "caption": d["caption"], "title": d["title"]}
    json.dump(meta, open(f"out/story-{region}-latest.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"date": day, "image_url": cu, "video_url": vu, "cover_url": cu}, open(f"reel_out/{region}-video.json", "w", encoding="utf-8"))
    print("올릴 준비:", vu)


if __name__ == "__main__":
    rg = "us" if "us" in sys.argv[1:] else "kr"
    prep_post(rg) if "--post" in sys.argv else main(rg)
