"""형 12/26: 형의 스레드 글을 레드덴바 목소리 릴스로 (한 번만). data/story-kr.json → reel_out/story-kr.mp4
  python story.py            # 영상 만들기
"""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)


def main():
    import reel, reel_data
    d = json.load(open(os.path.join(ROOT, "data/story-kr.json"), encoding="utf-8"))
    day = dt.datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    d["day"] = day; os.makedirs("reel_out", exist_ok=True)
    reel_data.save("story", "kr", d)
    stem = "reel_out/story-kr"
    if not reel.cute("story", "kr", stem) or not os.path.exists(stem + ".mp4"):
        sys.exit("영상 못 만듦")
    print("만듦:", stem + ".mp4")


if __name__ == "__main__":
    main()
