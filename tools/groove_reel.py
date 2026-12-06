"""오늘의 그루브 / TODAY'S GROOVE 시안 (형 12/6): 실제 드럼 연주 영상 + 그 영상의 원래 소리. 게시 안 함.

- 영상·소리: Pixabay/Pexels 무료 영상(상업 이용 OK) 그대로. 유명 노래 X → 저작권 걱정 없음. 소리 없는 영상은 쓰지 않음(입 모양·손이 안 맞으면 가짜 티).
- 첫 1초 = 공통 섬네일 틀(날짜 아이콘 + 큰 제목). 그 뒤는 영상이 주인공, 레드덴바(형 스티커 a20 헤드폰)는 오른쪽 아래 작게 박자에 맞춰 까딱.
- 끝 2초 = 선글라스 스티커(a16) + 짧은 한마디.

  PICK="pexels:123,pixabay:456" python tools/groove_reel.py OUT_DIR   (PICK 없으면 candidates 중 소리 있는 첫 영상)
  python tools/groove_reel.py OUT_DIR --local clip.mp4               (로컬 시험)
"""
import datetime as dt, json, os, subprocess, sys, tempfile
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from shorts_cute import date_tile, JUA, LG, F, card, sticker, CREAM, NAVY, ORANGE, SOFT, W, H, FPS

TXT = {"kr": dict(t1="오늘의", t2="그루브", sub="드럼 한 잔 하실래요?", chip="오늘의 그루브", end="오늘도 그루브 충전 완료!", h="@reddenva.kr"),
       "us": dict(t1="TODAY'S", t2="GROOVE", sub="A little drum break for you", chip="TODAY'S GROOVE", end="Groove recharged!", h="@reddenva.us")}


def sh(*a): subprocess.run(a, check=True, capture_output=True)


def fetch(src, vid, out):
    if src == "pixabay":
        h = requests.get("https://pixabay.com/api/videos/", params={"key": os.environ["PIXABAY_API_KEY"], "id": vid}, timeout=30).json()["hits"][0]
        v = h["videos"].get("large") if h["videos"].get("large", {}).get("url") else h["videos"]["medium"]; url = v["url"]
    else:
        j = requests.get(f"https://api.pexels.com/videos/videos/{vid}", headers={"Authorization": os.environ["PEXELS_API_KEY"]}, timeout=30).json()
        fs = sorted([f for f in j["video_files"] if f.get("width") and min(f["width"], f["height"]) <= 1080], key=lambda f: -min(f["width"], f["height"]))
        url = fs[0]["link"]
    open(out, "wb").write(requests.get(url, timeout=180, headers={"User-Agent": "Mozilla/5.0"}).content)
    return out


def probe(p):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", p], capture_output=True, text=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video"); a = any(s["codec_type"] == "audio" for s in j["streams"])
    return v["width"], v["height"], float(j["format"]["duration"]), a


def beat(p, ss, dur):
    """원래 소리에서 박자(BPM)와 첫 박 위치. 레드덴바 까딱을 실제 드럼에 맞춘다."""
    sr = 11025
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(dur), "-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    if len(x) < sr * 3: return 100.0, 0.0
    hop = 256; n = len(x) // hop
    e = np.sqrt(np.add.reduceat(x[:n * hop] ** 2, np.arange(0, n * hop, hop)) / hop)
    on = np.maximum(0, np.diff(np.log1p(e * 1000), prepend=0)); on -= on.mean()
    fps = sr / hop; ac = np.correlate(on, on, "full")[len(on) - 1:]
    lags = np.arange(len(ac)) / fps; bpms = 60 / np.maximum(lags, 1e-6)
    m = (bpms >= 70) & (bpms <= 150)
    bpm = float(bpms[m][np.argmax(ac[m])]); per = 60 / bpm
    ph = np.linspace(0, per, 40, endpoint=False)
    sc = [on[np.clip(((np.arange(0, dur, per) + q) * fps).astype(int), 0, len(on) - 1)].sum() for q in ph]
    return bpm, float(ph[int(np.argmax(sc))])


def loudest(p, dur, secs):
    """가장 신나는(소리가 큰) 구간의 시작 — 영상이 길면 하이라이트만."""
    if dur - secs < 3: return max(0.0, min(1.0, dur - secs - 0.1))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32); r = np.array([np.sqrt(np.mean(x[i * 8000:(i + 1) * 8000] ** 2) + 1e-9) for i in range(int(len(x) / 8000))])
    n = int(secs); best = max(range(1, max(2, len(r) - n - 1)), key=lambda i: r[i:i + n].mean())
    return float(best)


SUB = {"29641": ("베이스 한 잔 하실래요?", "A little bass break for you"), "36866": ("재즈 한 잔 하실래요?", "A little jazz break for you")}


def title_png(day, ko, out, sub=None):
    """공통 섬네일 틀: 크림 카드 + 날짜 아이콘 + 큰 제목 2줄 + 한 줄 + 헤드폰 스티커. 배경은 영상 첫 장면(살짝 어둡게)."""
    t = TXT["kr" if ko else "us"]
    im = Image.new("RGBA", (W, H), (10, 12, 20, 110))
    C = card(860, 760); d = ImageDraw.Draw(C)
    dtile = date_tile(day, 190, ko); C.alpha_composite(dtile, (40, 34))
    f1 = JUA(118) if ko else LG(120); f2 = JUA(190) if ko else LG(200)
    d.text((430, 330), t["t1"], font=f1, fill=NAVY, anchor="mm")
    d.text((430, 480), t["t2"], font=f2, fill=ORANGE, anchor="mm")
    d.text((430, 640), sub or t["sub"], font=(JUA(50) if ko else F("ExtraBold", 44)), fill=SOFT, anchor="mm")
    im.alpha_composite(C, ((W - C.width) // 2, 520))
    s = sticker("a20", 300); im.alpha_composite(s, (W - s.width - 70, 520 + C.height - 170))
    im.save(out)


def chip_png(ko, out):
    t = TXT["kr" if ko else "us"]; f = JUA(40) if ko else F("Black", 34)
    d0 = ImageDraw.Draw(Image.new("L", (1, 1))); l, tp, r, b = d0.textbbox((0, 0), t["chip"], font=f)
    im = Image.new("RGBA", (int(r - l) + 110, 78), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, im.width - 1, 77], 39, fill=(255, 248, 236, 225))
    d.ellipse([22, 25, 50, 53], fill=ORANGE)  # 녹음 중 같은 주황 점
    d.text((64, 39), t["chip"], font=f, fill=NAVY, anchor="lm"); im.save(out)


def end_png(ko, out):
    t = TXT["kr" if ko else "us"]; f = JUA(54) if ko else F("Black", 50)
    d0 = ImageDraw.Draw(Image.new("L", (1, 1))); l, tp, r, b = d0.textbbox((0, 0), t["end"], font=f)
    bw = int(r - l) + 90; im = Image.new("RGBA", (W, 520), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x0 = W - 60 - bw; d.rounded_rectangle([x0, 40, W - 60, 160], 46, fill=CREAM)
    d.polygon([(W - 230, 158), (W - 190, 158), (W - 200, 200)], fill=CREAM)
    d.text((x0 + bw / 2, 100), t["end"], font=f, fill=NAVY, anchor="mm")
    s = sticker("a16", 270); im.alpha_composite(s, (W - s.width - 40, 200))
    d.text((60, 470), t["h"], font=F("ExtraBold", 36), fill=(255, 255, 255, 230), anchor="lm")
    im.save(out)


def make(clip, region, out_mp4, day=None, ss=None, secs=20.0, sub=None):
    ko = region == "kr"; day = day or dt.date.today()
    w, h, dur, has_a = probe(clip)
    if not has_a: raise SystemExit("소리 없는 영상 → 쓰지 않음")
    secs = min(secs, dur - 0.2)
    if ss is None: ss = loudest(clip, dur, secs)
    bpm, ph = beat(clip, ss, secs); per = 60 / bpm
    print(f"  {clip}: {w}x{h} {dur:.1f}s → {ss:.1f}+{secs:.1f}s, 박자 {bpm:.0f}BPM")
    tmp = tempfile.mkdtemp()
    title_png(day, ko, f"{tmp}/title.png", sub); chip_png(ko, f"{tmp}/chip.png"); end_png(ko, f"{tmp}/end.png")
    nod = sticker("a20", 230); nod.save(f"{tmp}/nod.png")
    TT, E0 = 1.0, secs - 2.4   # 제목 1초, 끝인사 2.4초
    # 가로 영상은 가운데를 세로로 잘라 꽉 채움(살짝 확대). 색은 아주 조금만 또렷하게.
    fill = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    if w > h:  # 가로 영상: 세로로 자르면 화질이 깨짐 → 흐린 배경 위에 원본을 크게(좌우만 살짝 잘라) 가운데
        bh = 800; bw = int(w * bh / h) // 2 * 2
        main = (f"split[a][b];[a]{fill},gblur=sigma=40,eq=brightness=-0.12[bg];[b]scale={bw}:{bh},crop={min(bw, W)}:{bh}[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2-60")
    else: main = fill
    sy = H - nod.height - 150
    bob = f"{sy}+14*pow(abs(sin(PI*(t-{ph:.3f})/{per:.4f})),1.6)"  # 박마다 고개 까딱(아래로 쿵)
    fc = (f"[0:v]trim=start={ss}:duration={secs},setpts=PTS-STARTPTS,fps={FPS},{main},eq=contrast=1.04:saturation=1.08,"
          f"vignette=PI/6[v0];"
          f"[0:v]trim=start={ss}:duration={TT},setpts=PTS-STARTPTS,fps={FPS},{fill},gblur=sigma=18[bl];"
          f"[1:v]format=rgba,fade=t=out:st={TT - 0.18}:d=0.18:alpha=1[ti];"
          f"[bl][ti]overlay=0:0,format=yuva420p,fade=t=out:st={TT - 0.18}:d=0.18:alpha=1[tc];"
          f"[2:v]format=rgba,fade=t=in:st={TT}:d=0.3:alpha=1,fade=t=out:st={E0 - 0.3}:d=0.3:alpha=1[ch];"
          f"[3:v]format=rgba,fade=t=in:st={TT}:d=0.3:alpha=1,fade=t=out:st={E0}:d=0.2:alpha=1[nd];"
          f"[4:v]format=rgba,fade=t=in:st={E0}:d=0.25:alpha=1[en];"
          f"[v0][ch]overlay=48:96:enable='between(t,{TT},{E0})'[v1];"
          f"[v1][nd]overlay=W-w-40:'{bob}':enable='between(t,{TT},{E0 + 0.2})'[v2];"
          f"[v2][en]overlay=0:H-h-60:enable='gte(t,{E0})'[v3];"
          f"[v3][tc]overlay=0:0:enable='lt(t,{TT})',format=yuv420p[vout];"
          f"[0:a]atrim=start={ss}:duration={secs},asetpts=PTS-STARTPTS,highpass=f=30,loudnorm=I=-14:TP=-1.5:LRA=11,"
          f"afade=t=in:d=0.25,afade=t=out:st={secs - 1.3}:d=1.3,aresample=48000[aout]")
    loop = ["-loop", "1", "-t", str(secs)]
    sh("ffmpeg", "-y", "-v", "error", "-i", clip, *loop, "-i", f"{tmp}/title.png", *loop, "-i", f"{tmp}/chip.png", *loop, "-i", f"{tmp}/nod.png",
       *loop, "-i", f"{tmp}/end.png", "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-t", str(secs),
       "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
       "-movflags", "+faststart", out_mp4)
    sh("ffmpeg", "-y", "-v", "error", "-ss", "0.5", "-i", out_mp4, "-frames:v", "1", "-q:v", "2", out_mp4.replace(".mp4", "-cover.jpg"))
    return bpm


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "groove"; os.makedirs(out, exist_ok=True)
    day = dt.date(2026, 12, 6)
    if "--local" in sys.argv:
        clip = sys.argv[sys.argv.index("--local") + 1]
        for r in ("kr", "us"): make(clip, r, f"{out}/groove-{r}.mp4", day)
        return
    picks = [p.split(":") for p in os.environ.get("PICK", "").split(",") if ":" in p]
    os.makedirs("/tmp/gr", exist_ok=True); info = []
    for i, (src, vid) in enumerate(picks):
        clip = fetch(src, vid, f"/tmp/gr/{src}-{vid}.mp4")
        for r in ("kr", "us"):
            name = f"{out}/groove{i + 1}-{r}.mp4"
            try:
                bpm = make(clip, r, name, day, sub=SUB.get(vid, (None, None))[0 if r == "kr" else 1]); info.append(dict(file=name, src=src, id=vid, bpm=round(bpm)))
            except Exception as e: print("실패", src, vid, r, e)
    json.dump(info, open(f"{out}/made.json", "w"), indent=1)


if __name__ == "__main__":
    main()
