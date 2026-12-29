"""핀터레스트 세로 핀에 쓸 Pixabay 사진 후보를 메뉴·도시마다 8장씩 한 장(번호 포함)으로 모은다. 사람이 보고 data/pin_photos.json에 번호를 적는다.
  PIXABAY_API_KEY=... python tools/pin_cand.py"""
import io, json, os, sys, concurrent.futures as cf, requests
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pin_card
key = os.environ["PIXABAY_API_KEY"].strip(); os.makedirs("pins/cand", exist_ok=True); S = requests.Session(); info = {}

def row(t):
    kind, k, d = t; hits = pin_card.search(S, key, pin_card.queries(kind, k, d), 8); th = []
    for h in hits:
        try: th.append((h["id"], Image.open(io.BytesIO(S.get(h["webformatURL"], timeout=30).content)).convert("RGB")))
        except Exception as e: print(k, e)
    return kind, k, hits, th

with cf.ThreadPoolExecutor(4) as ex: rows = list(ex.map(row, pin_card.targets()))
for n in range(0, len(rows), 6):
    part = rows[n:n + 6]; sh = Image.new("RGB", (8 * 200 + 10, len(part) * 280), "white"); dr = ImageDraw.Draw(sh)
    for y, (kind, k, hits, th) in enumerate(part):
        dr.text((4, y * 280 + 2), f"{kind} {k}", fill="red"); info[f"{kind}/{k}"] = {h["id"]: [h["tags"], h["imageWidth"], h["imageHeight"]] for h in hits}
        for x, (i, im) in enumerate(th):
            im.thumbnail((192, 235)); sh.paste(im, (x * 200 + 4, y * 280 + 18)); dr.text((x * 200 + 4, y * 280 + 258), str(i), fill="black")
    sh.save(f"pins/cand/sheet-{n // 6:02d}.jpg", quality=80)
json.dump(info, open("pins/cand/info.json", "w"), indent=0); print(len(rows))
