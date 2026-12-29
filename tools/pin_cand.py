"""핀터레스트 세로 핀에 쓸 Pixabay 사진 후보를 메뉴·도시마다 8장씩 한 장(번호 포함)으로 모은다. 사람이 보고 data/pin_photos.json에 번호를 적는다.
  PIXABAY_API_KEY=... python tools/pin_cand.py"""
import io, json, os, sys, concurrent.futures as cf, requests
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pin_card
key = os.environ["PIXABAY_API_KEY"].strip(); os.makedirs("pins/cand", exist_ok=True); S = requests.Session(); info = {}

# 1차에서 맞는 사진이 없던 것만, 가로 사진까지 넓혀서
MORE = {"madeleine": ["madeleines", "madeleine cake", "madeleine pastry"], "smashburger": ["cheeseburger", "double burger", "burger cheese"], "kimchifriedrice": ["kimchi fried rice", "kimchi rice", "bokkeumbap"],
        "carbonara": ["carbonara", "spaghetti carbonara"], "gambas": ["garlic shrimp", "gambas", "shrimp pan"], "bulgogi": ["bulgogi", "korean beef"], "japchae": ["japchae", "glass noodles"],
        "macandcheese": ["macaroni cheese", "mac and cheese", "macaroni"], "chili": ["chili con carne", "chili bowl beans"], "grilledcheese": ["grilled cheese", "cheese sandwich", "cheese toast"], "guacamole": ["guacamole", "avocado dip"],
        "tomatosoup": ["tomato soup"], "pulledpork": ["pulled pork", "pulled pork burger"], "atlanta": ["atlanta skyline", "atlanta georgia"], "nashville": ["nashville skyline", "nashville broadway"], "strawberrycake": ["strawberry cake", "strawberry shortcake"]}


def row(t):
    kind, k, d = t; hits = pin_card.search(S, key, MORE[k], 8, "all"); th = []
    for h in hits:
        try: th.append((h["id"], Image.open(io.BytesIO(S.get(h["webformatURL"], timeout=30).content)).convert("RGB")))
        except Exception as e: print(k, e)
    return kind, k, hits, th

with cf.ThreadPoolExecutor(4) as ex: rows = list(ex.map(row, [t for t in pin_card.targets() if t[1] in MORE]))
for n in range(0, len(rows), 6):
    part = rows[n:n + 6]; sh = Image.new("RGB", (8 * 200 + 10, len(part) * 280), "white"); dr = ImageDraw.Draw(sh)
    for y, (kind, k, hits, th) in enumerate(part):
        dr.text((4, y * 280 + 2), f"{kind} {k}", fill="red"); info[f"{kind}/{k}"] = {h["id"]: [h["tags"], h["imageWidth"], h["imageHeight"]] for h in hits}
        for x, (i, im) in enumerate(th):
            im.thumbnail((192, 235)); sh.paste(im, (x * 200 + 4, y * 280 + 18)); dr.text((x * 200 + 4, y * 280 + 258), str(i), fill="black")
    sh.save(f"pins/cand/more-{n // 6:02d}.jpg", quality=80)
json.dump(info, open("pins/cand/more.json", "w"), indent=0); print(len(rows))
