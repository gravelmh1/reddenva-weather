"""형 12/27 "2번 샘플 보여줘": 덴바 픽템 인스타 넘겨 보는 카드 (1080x1350, 5장).
1 제품 사진+이름 · 2~4 좋은 점 하나씩(그림+밑줄) · 5 보통은/이건 + 프로필 링크 안내. 쿠팡 대표 사진 한 장만, 가격 없음.
  python pick_carousel.py gadget eggcooker out_dir
"""
import io, json, os, sys
import requests
from PIL import Image, ImageDraw, ImageFont
import shorts_cute as sc

W, H = 1080, 1350; CREAM = (255, 248, 236); NAVY = (28, 38, 66); OR = (238, 106, 40); SOFT = (110, 118, 138)
SK = {"kitchen": "주방", "living": "리빙", "gadget": "아이디어 가전"}
DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."


def F(s): return ImageFont.truetype("fonts/GowunDodum.ttf", s)


def wrap(dr, text, size, maxw):
    f = F(size); out, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=f) > maxw and cur: out.append(cur); cur = w
        else: cur = t
    out.append(cur); return out


def make(slot, key, out):
    d = json.load(open("data/picks-kr.json", encoding="utf-8")); p = next(x for x in d[slot] if x["key"] == key)
    ph = Image.open(io.BytesIO(requests.get(p["img"], timeout=30).content)).convert("RGBA")
    pose = Image.open("assets/poses/a05.png").convert("RGBA")

    def base():
        im = Image.new("RGB", (W, H), CREAM); dr = ImageDraw.Draw(im); lab = f"덴바 픽템 · {SK[slot]}"
        tw = dr.textlength(lab, font=F(34)); dr.rounded_rectangle([60, 60, 60 + tw + 60, 124], radius=32, fill=OR); dr.text((90, 72), lab, font=F(34), fill=(255, 255, 255))
        dr.text((W - 60, H - 60), "@reddenva.kr", font=F(30), fill=SOFT, anchor="rs"); return im, dr

    def under(dr, x, y, text, size, anchor="la"):
        f = F(size); dr.text((x, y), text, font=f, fill=NAVY, anchor=anchor); b = dr.textbbox((x, y), text, font=f, anchor=anchor)
        dr.rectangle([b[0], b[3] + 8, b[2], b[3] + 22], fill=OR)

    def card(img, s, r=40):
        box = Image.new("RGBA", (s, s), (255, 255, 255, 255)); pp = img.copy(); pp.thumbnail((int(s * .92), int(s * .92)))
        box.alpha_composite(pp, ((s - pp.width) // 2, (s - pp.height) // 2)); m = Image.new("L", (s, s), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, s, s], radius=r, fill=255); return box, m

    ims = []
    im, dr = base(); under(dr, W // 2, 190, p["name"], 104, "ma"); dr.text((W // 2, 350), p["why"], font=F(44), fill=SOFT, anchor="ma")
    b, m = card(ph, 740); im.paste(b, ((W - 740) // 2, 450), m)
    ps = pose.copy(); ps.thumbnail((250, 250)); im.paste(ps, (W - 290, H - 360), ps); dr.text((80, H - 100), "넘겨 보세요 →", font=F(44), fill=OR); ims.append(im)
    for i, (cap, line, icon, *_) in enumerate(p["feats"], 1):
        im, dr = base(); b, m = card(ph, 170, 24); im.paste(b, (W - 230, 40), m)
        dr.text((80, 190), str(i), font=F(150), fill=OR); under(dr, 80, 390, cap, 92)
        ic = sc.fx_icon(icon, 0.9, S=470); im.paste(ic, ((W - 470) // 2, 590), ic); y = 1110
        for ln in wrap(dr, line, 52, W - 160): dr.text((W // 2, y), ln, font=F(52), fill=NAVY, anchor="ma"); y += 70
        ims.append(im)
    if len(p.get("vs") or []) >= 2:
        im, dr = base(); under(dr, W // 2, 190, "뭐가 다를까?", 96, "ma")
        for j, (lab, txt, fill, bd) in enumerate([("보통은", p["vs"][0], (238, 234, 230), None), ("이건", p["vs"][1], (255, 241, 201), OR)]):
            y0 = 400 + j * 360; dr.rounded_rectangle([80, y0, W - 80, y0 + 310], radius=36, fill=fill, outline=bd, width=8 if bd else 0)
            dr.text((130, y0 + 40), lab, font=F(44), fill=OR if bd else SOFT); yy = y0 + 120
            for ln in wrap(dr, txt, 56, W - 260): dr.text((130, yy), ln, font=F(56), fill=NAVY if bd else SOFT); yy += 74
        dr.rounded_rectangle([80, 1130, W - 80, 1230], radius=50, fill=NAVY); dr.text((W // 2, 1180), "제품 정보는 프로필 링크 → 덴바 픽템", font=F(44), fill=(255, 255, 255), anchor="mm"); ims.append(im)
    os.makedirs(out, exist_ok=True); paths = []
    for n, im in enumerate(ims, 1): f = os.path.join(out, f"{key}-{n}.jpg"); im.save(f, quality=85); paths.append(f)
    cap = (f"오늘의 덴바 픽템 · {SK[slot]}: {p['name']} 🛒\n넘겨서 좋은 점 {len(p['feats'])}가지 보세요.\n\n제품 정보는 프로필 링크 → 덴바 픽템\n\n#덴바픽템 #{SK[slot].replace(' ', '')} #살림템\n\n{DISCLOSURE}")
    open(os.path.join(out, f"{key}-caption.txt"), "w", encoding="utf-8").write(cap)
    return paths, cap


if __name__ == "__main__":
    print(make(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "out/carousel"))
