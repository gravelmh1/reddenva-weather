import io,os,sys,time,requests
sys.path.insert(0,'.')
import pin_card as p
from PIL import Image,ImageDraw,ImageOps
key=os.environ["PIXABAY_API_KEY"].strip();S=requests.Session()
hs=p.search(S,key,["lasagna","lasagne","lasagna plate"],40)+p.search(S,key,["lasagna","lasagne"],40,"horizontal")
hs=[h for h in hs if {"lasagna","lasagne"}&set(p.words(h["tags"]))][:24]
im=Image.new("RGB",(1800,1640),"white");d=ImageDraw.Draw(im)
for i,h in enumerate(hs):
    print(h["id"],h["imageWidth"],h["imageHeight"],h["tags"])
    x,y=i%6*300,i//6*410;t=None
    for a in range(3):
        try: t=ImageOps.fit(Image.open(io.BytesIO(S.get(h["webformatURL"],timeout=30).content)).convert("RGB"),(295,380));break
        except Exception as e: print("retry",h["id"]);time.sleep(2)
    if not t: continue
    im.paste(t,(x,y));d.text((x+4,y+384),str(h["id"]),fill="black",font_size=22)
im.save("cand.jpg")

d=p.js("data","dishes.json")
for k in ("lasagna","alfredo"):
    h=p.photo(S,key,"dish",k,d[k]);print("AUTO",k,h and (h["id"],h["tags"]))
