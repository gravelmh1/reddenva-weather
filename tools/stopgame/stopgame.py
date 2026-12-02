"""스탑 게임 릴스 "침팬지 매매법" (2026-12-01 형 아이디어, 12/2 v6 확정).
고민 중인 종목을 떠올리고, 매수·매도·관망이 적힌 기둥이 돌 때 화면을 꾹 눌러 멈추면 그게 침팬지 결론.
종목 이름은 절대 안 나옴(리딩질 금지). 매수·매도·관망 노출 시간은 같게(121:121:118 프레임).

  python tools/stopgame/stopgame.py --region kr --out reel_out           # 영상+표지만
  python tools/stopgame/stopgame.py --region kr --out reel_out --post    # 릴스 업로드 + Instagram 게시
"""
import argparse, base64, datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
W, H, FPS = 1080, 1920, 30
KO_DAY, EN_DAY = "월화수목금토일", ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]

KR = dict(kick="스탑 게임", title="<b>침팬지</b><br>매매법", handle="@reddenva.kr", sub="밸류가 운을 이길 수 있을까?",
          howT="고민 중인<br>종목을…", readyS="꾹 누를 준비", stop="✋ 지금 꾹 눌러 멈추기!",
          buy="매수", buyE="BUY", buyC="#e0482a", sell="매도", sellE="SELL", sellC="#2f6fe0",
          hold="관망 🍌", holdW="관망", holdE="HOLD", holdC="#239a5e",
          endT="Boys,<br>Be <b style=\"color:#ffc86b\">Positive</b>",
          caption="고민 중인 그 종목, 꾹 눌러 멈춰보세요 🐒\n\n#침팬지매매법 #스탑게임 #레드덴바 #주식 #리딩질금지")
US = dict(kick="STOP GAME", title="<b>Chimp</b><br>Trading", handle="@reddenva.us", sub="Can value beat luck?",
          howT="That stock<br>you're stuck on…", howS=118, readyS="get ready to hold", stop="✋ Press & hold NOW!",
          buy="BUY", buyE="CHIMP SAYS", buyC="#13a454", sell="SELL", sellE="CHIMP SAYS", sellC="#e0482a",
          hold="HOLD 🍌", holdW="HOLD", holdE="CHIMP SAYS", holdC="#2f6fe0",
          endT="Boys,<br>Be <b style=\"color:#ffc86b\">Positive</b>",
          caption="That stock you're stuck on? Press & hold and let the chimp decide 🐒\n\n#chimptrading #stopgame #reddenva #stocks")


def today(region):
    return dt.datetime.now(ZoneInfo("Asia/Seoul" if region == "kr" else "America/Los_Angeles")).date()


def data(region, day):
    d = dict(KR if region == "kr" else US)
    d["band"] = f"{day.month}월 {KO_DAY[day.weekday()]}" if region == "kr" else f"{day:%b} · {EN_DAY[day.weekday()]}".upper()
    d["day"] = str(day.day); d["off"] = 16  # 16도에서 시작해야 세 면이 같은 시간 보임
    d["poses"] = {n: "data:image/png;base64," + base64.b64encode(open(os.path.join(ROOT, "assets/poses", f"{n}.png"), "rb").read()).decode()
                  for n in ("a04", "a12", "a16")}
    d["chimp"] = open(os.path.join(HERE, "chimp.svg"), encoding="utf-8").read()
    return d


def render(d, out, cover):
    from playwright.sync_api import sync_playwright
    from reels.render import ffmpeg_bin
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None)
        pg = b.new_page(viewport={"width": W, "height": H})
        pg.add_init_script(f"window.DATA={json.dumps(d, ensure_ascii=False)};")
        pg.goto(f"file://{HERE}/stop.html"); pg.wait_for_function("window.READY===true", timeout=60000)
        total = pg.evaluate("window.TOTAL")
        pg.evaluate("render(0)"); pg.screenshot(path=cover, type="jpeg", quality=92)
        ff = subprocess.Popen([ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                               "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
        for i in range(int(total * FPS)):
            pg.evaluate(f"render({i / FPS})"); ff.stdin.write(pg.screenshot(type="jpeg", quality=93))
        b.close()
    ff.stdin.close()
    if ff.wait() != 0: raise RuntimeError("ffmpeg 실패")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"])
    ap.add_argument("--out", default="reel_out"); ap.add_argument("--post", action="store_true")
    a = ap.parse_args()
    day = today(a.region); sf = os.path.join(ROOT, "state", f"{a.region}_ig_stopgame.txt")
    if a.post and os.path.exists(sf) and open(sf).read().strip() == day.isoformat():
        print("오늘 이미 올림 → 건너뜀"); return
    os.makedirs(a.out, exist_ok=True)
    base = os.path.join(a.out, f"stopgame-{a.region}-{day.isoformat()}")
    d = data(a.region, day); render(d, base + ".mp4", base + ".jpg"); print("영상:", base + ".mp4")
    if not a.post: return
    import publish, reel
    from ig_post import IG_IDS  # 시스템 사용자 토큰(EAA…)은 계정 번호를 직접 지정
    os.environ.setdefault(f"IG_USER_ID_{a.region.upper()}", IG_IDS[a.region])
    video, cover = reel.upload([base + ".mp4", base + ".jpg"])
    pid = publish.instagram_reel(a.region, video, cover, d["caption"])
    print("Instagram 릴스 게시:", pid)
    os.makedirs(os.path.dirname(sf), exist_ok=True); open(sf, "w").write(day.isoformat())


if __name__ == "__main__":
    main()
