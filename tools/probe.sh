pip install -q requests
python - <<'PY'
import os, requests
key=os.environ["PIXABAY_API_KEY"]
for q in ["data center","server room","semiconductor","microchip","circuit board","construction site crane","stock market","city night aerial","wafer","cocktail party"]:
    hits=requests.get("https://pixabay.com/api/videos/",params={"key":key,"q":q,"per_page":20,"safesearch":"true","order":"popular"},timeout=30).json().get("hits",[])
    for h in hits[:8]:
        v=h["videos"].get("large") or h["videos"]["medium"]
        if not v.get("url"): v=h["videos"]["medium"]
        print(f"CLIP|{q}|{h['id']}|{h['duration']}|{v['width']}x{v['height']}|{h['tags']}|{v['url']}")
PY
