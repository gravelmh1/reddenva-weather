"""요리 장면 후보 고르기용: 검색어별 Pixabay 영상 섬네일을 번호와 함께 한 장으로 (sheets/<검색어>.jpg). dishes.json에 pb:번호로 고정할 영상을 눈으로 고를 때.
사용: python tools/dish_sheet.py "pork belly" steak ..."""
import io, os, sys, time, requests
from PIL import Image, ImageDraw, ImageFont
key = os.environ["PIXABAY_API_KEY"]; os.makedirs("sheets", exist_ok=True)
BAN = {"ai", "generated", "anime", "cartoon", "animation", "aquarium", "woman", "man", "girl", "boy", "dress", "model", "fashion", "portrait", "package", "packaging"}
try: font = ImageFont.truetype("fonts/Pretendard-Bold.otf", 22)
except Exception: font = ImageFont.load_default()
for q in sys.argv[1:]:
    time.sleep(0.7)
    hits = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 60, "safesearch": "true"}, timeout=30).json().get("hits", [])
    kw = set(q.split()); good = []
    for h in hits:
        w = set(" ".join(t.strip().lower() for t in h["tags"].split(",")).split())
        big = h["videos"].get("large") or {}
        if kw <= w and not (w & BAN) and h["duration"] >= 8 and big.get("height", 0) >= 1080: good.append(h)
    good = good[:30]
    if not good: print(q, "없음"); continue
    cols = 6; tw, th = 320, 180; rows = (len(good) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 30)), "white"); d = ImageDraw.Draw(sheet)
    for i, h in enumerate(good):
        v = h["videos"]; u = (v.get("medium") or {}).get("thumbnail") or (v.get("large") or {}).get("thumbnail")
        x, y = (i % cols) * tw, (i // cols) * (th + 30)
        try:
            im = Image.open(io.BytesIO(requests.get(u, timeout=30).content)).convert("RGB"); im.thumbnail((tw, th)); sheet.paste(im, (x, y))
        except Exception as e: print("  섬네일 실패", h["id"], e)
        vert = "V" if (v.get("large") or {}).get("height", 0) > (v.get("large") or {}).get("width", 0) else ""
        d.text((x + 4, y + th + 2), f"{h['id']} {h['duration']}s {vert}", fill="black", font=font)
    sheet.save(f"sheets/{q.replace(' ', '_')}.jpg", quality=80); print(q, len(good))
