"""드럼·펑크·재즈 연주 영상 후보 찾기 (형 12/6 "오늘의 그루브" 시안용). 게시 안 함.
Pixabay·Pexels에서 세로/가로 연주 영상을 모아, 원본 소리(오디오 트랙·음량)가 있는지 재고, 장면 3컷 미리보기를 만든다.
  python tools/groove_probe.py OUT_DIR
"""
import json, os, subprocess, sys, requests
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "groove"
os.makedirs(f"{OUT}/sheets", exist_ok=True); os.makedirs("/tmp/gp", exist_ok=True)
PX = os.environ.get("PIXABAY_API_KEY", "").strip(); PE = os.environ.get("PEXELS_API_KEY", "").strip()
Q = ["drummer", "drums", "drum kit", "drumming", "jazz drums", "jazz band", "funk", "saxophone", "bass guitar", "jazz"]
BAN = {"logo", "text", "concert crowd", "silhouette"}


def pixabay(q):
    if not PX: return []
    hs = requests.get("https://pixabay.com/api/videos/", params={"key": PX, "q": q, "per_page": 80, "safesearch": "true"}, timeout=30).json().get("hits", [])
    out = []
    for h in hs:
        v = h["videos"].get("medium") or h["videos"].get("small")
        if not v or not v.get("url") or h["duration"] < 7: continue
        out.append(dict(src="pixabay", id=h["id"], q=q, dur=h["duration"], w=v["width"], h=v["height"], url=v["url"], tags=h["tags"], page=h["pageURL"], user=h.get("user")))
    return out


def pexels(q):
    if not PE: return []
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": PE}, params={"query": q, "per_page": 60}, timeout=30)
    if not r.ok: print("pexels", q, r.status_code); return []
    out = []
    for v in r.json().get("videos", []):
        fs = sorted([f for f in v["video_files"] if f.get("width") and f.get("link") and min(f["width"], f["height"]) <= 1080], key=lambda f: -min(f["width"], f["height"]))
        if not fs or v["duration"] < 7: continue
        f = fs[0]
        out.append(dict(src="pexels", id=v["id"], q=q, dur=v["duration"], w=f["width"], h=f["height"], url=f["link"], tags=v.get("url", ""), page=v["url"], user=(v.get("user") or {}).get("name")))
    return out


def probe(c):
    p = f"/tmp/gp/{c['src']}-{c['id']}.mp4"
    if not os.path.exists(p):
        r = requests.get(c["url"], timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        if not r.ok: return None
        open(p, "wb").write(r.content)
    a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip()
    c["audio"] = bool(a); c["lufs"] = None
    if a:
        e = subprocess.run(["ffmpeg", "-hide_banner", "-i", p, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        for ln in e.splitlines():
            if "mean_volume" in ln: c["lufs"] = float(ln.split(":")[1].replace("dB", "").strip())
            if "max_volume" in ln: c["peak"] = float(ln.split(":")[1].replace("dB", "").strip())
    fr = []
    for k in (0.2, 0.5, 0.8):
        j = f"/tmp/gp/f-{c['id']}-{k}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(c["dur"] * k), "-i", p, "-frames:v", "1", "-vf", "scale=-2:240", j])
        if os.path.exists(j): fr.append(Image.open(j).convert("RGB"))
    c["frames"] = fr; c["path"] = p
    return c


def main():
    seen, cands = set(), []
    for q in Q:
        for c in pixabay(q) + pexels(q):
            k = (c["src"], c["id"])
            if k in seen or set(str(c["tags"]).lower().split(", ")) & BAN: continue
            seen.add(k); cands.append(c)
    print("후보", len(cands))
    # 드럼 우선, 질문 순서대로 최대 90개
    skip = set(int(x) for x in os.environ.get("SKIP", "").split(",") if x)
    cands = [c for c in cands if c["id"] not in skip][:150]
    good = []
    for c in cands:
        try:
            r = probe(c)
            if r and r["audio"] and (r.get("lufs") or -99) > -50: good.append(r)  # 진짜 소리 있는 것만
        except Exception as e: print("skip", c["id"], e)
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20) if os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") else ImageFont.load_default()
    rows = []
    for i, c in enumerate(good):
        W = sum(x.width for x in c["frames"]) + 10 * len(c["frames"])
        row = Image.new("RGB", (max(W, 900), 290), (20, 20, 24)); x = 0
        for fr in c["frames"]: row.paste(fr, (x, 44)); x += fr.width + 10
        lab = f"#{i} {c['src']} {c['id']} {c['dur']}s {c['w']}x{c['h']} q={c['q']} audio={'Y %.0fdB' % c['lufs'] if c['audio'] and c['lufs'] is not None else 'N'}"
        ImageDraw.Draw(row).text((6, 8), lab, fill=(255, 220, 120) if c["audio"] else (200, 200, 200), font=f); rows.append(row)
    for s in range(0, len(rows), 10):
        part = rows[s:s + 10]; W = max(r.width for r in part)
        sheet = Image.new("RGB", (W, 290 * len(part)), (0, 0, 0))
        for j, r in enumerate(part): sheet.paste(r, (0, 290 * j))
        sheet.save(f"{OUT}/sheets/sheet-{s // 10:02d}.jpg", quality=80)
    meta = [{k: v for k, v in c.items() if k not in ("frames", "path")} for c in good]
    json.dump(meta, open(f"{OUT}/candidates.json", "w"), indent=1, ensure_ascii=False)
    print("오디오 있는 후보:", sum(1 for c in good if c["audio"]), "/", len(good))


if __name__ == "__main__":
    main()
