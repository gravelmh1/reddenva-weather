"""디저트 검색어별 Pixabay 영상 수 (태그에 단어 전부 포함, 6초 이상). 사용: python tools/dessert_probe.py [검색어...]"""
import os, sys, requests
key = os.environ["PIXABAY_API_KEY"]
Q = sys.argv[1:] or ["donuts", "donut", "waffles", "waffle", "cinnamon rolls", "cinnamon roll", "pie", "cherry pie", "pumpkin pie", "tart", "fruit tart", "strawberry cake",
     "birthday cake", "carrot cake", "chocolate cake", "cupcake", "cupcakes", "cheesecake", "muffin", "muffins", "pancake", "pancakes", "crepe", "crepes", "churros",
     "cookies", "chocolate chip cookies", "cookie", "biscuits", "shortbread", "macaron", "croissant", "croissants", "baguette", "bread", "brioche", "pretzel",
     "apple pie", "apple", "strawberries", "blueberries", "lemon", "pudding", "custard", "ice cream", "chocolate", "cocoa", "cream", "whipped cream", "frosting",
     "icing", "sprinkles", "honey", "caramel", "dough", "baking", "flour", "oven", "egg", "eggs", "butter", "sugar", "mixer", "whisk", "batter", "pastry", "cake",
     "dessert", "sweets", "candy", "marshmallow", "hot chocolate", "christmas cookies", "gingerbread", "stollen", "banana", "matcha", "tea", "coffee", "tiramisu",
     "roll cake", "swiss roll", "brownies", "scones", "madeleines", "financier", "souffle", "meringue", "pavlova", "cream puff", "eclair", "mochi", "rice cake", "castella", "hotteok"]
for q in Q:
    try:
        hits = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 200, "safesearch": "true"}, timeout=30).json().get("hits", [])
    except Exception as e: print(q, "오류", e); continue
    kw = set(q.split()); good = [h for h in hits if kw <= set(" ".join(t.strip().lower() for t in h["tags"].split(",")).split()) and h["duration"] >= 6]
    sharp = [h for h in good if (h["videos"].get("large") or {}).get("height", 0) >= 1920 or ((h["videos"].get("large") or {}).get("height", 0) >= 2160)]
    print(f"{q:24s} {len(good):4d}  선명 {len(sharp):3d}")
