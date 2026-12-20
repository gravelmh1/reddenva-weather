"""YES OR NO? 카드(1080x1350) + 차트(릴스와 같이 씀). 월 = 질문 + 지금 값 + 기준선 차트 + YES/NO, 금 = 정답 도장."""
import datetime as dt, os
from PIL import Image, ImageDraw
from datetile import cream_header
from render import font, fit
from news_render import W, H, M, CREAM, NAVY, OR, GR, LINE, POSES

WHITE = (255, 255, 255); YES = (30, 150, 95); NO = (214, 66, 52); SKY = (70, 140, 230)


def _wrap(d, text, f, maxw):
    out, cur = [], ""
    for w in text.split():
        tr = (cur + " " + w).strip()
        if d.textlength(tr, font=f) > maxw and cur: out.append(cur); cur = w
        else: cur = tr
    return out + [cur]


def _dash(d, x0, x1, y, col, w=4, on=18, off=12):
    x = x0
    while x < x1: d.line([(x, y), (min(x + on, x1), y)], fill=col, width=w); x += on + off


def chart(c, w, h, prog=1.0, scale=1.0, dark=False):
    """선 차트 + 기준선(점선, 라벨) + 이번 주 구간 강조. 비(rain)는 요일 막대."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); s = scale
    ink = WHITE if dark else NAVY; soft = (200, 205, 220) if dark else GR
    ko = c.get("region") == "kr"; mm = c.get("unit") == "mm"; wet = 0.1 if mm else 0.01
    if c.get("rain"):
        bars = c.get("bars") or []; n = max(1, len(bars)); bw = (w - 40) / 7
        ans = c["mode"] == "answer"; mx = max([b for _, b in bars] + [5 if mm else 0.2]) if ans else 100
        for i, (ds, v) in enumerate(bars):
            x = 20 + i * bw; day = dt.date.fromisoformat(ds); k = min(1.0, max(0.0, prog * 7 - i))
            bh = (h - 130 * s) * (v / mx) * k; col = SKY if (v >= wet if ans else v >= 50) else (190, 200, 215)
            d.rounded_rectangle([x + 10, h - 60 * s - max(bh, 6), x + bw - 10, h - 60 * s], int(14 * s), fill=col)
            d.text((x + bw / 2, h - 30 * s), ("월화수목금토일"[day.weekday()] if ko else day.strftime("%a").upper()), font=font("Bold", int(28 * s)), fill=soft, anchor="mm")
            if k >= 1:
                lab = ((f"{v:.1f}" if mm else f'{v:.2f}"') if v >= wet else "0") if ans else f"{v}%"
                d.text((x + bw / 2, h - 60 * s - max(bh, 6) - 26 * s), lab, font=font("Black", int(28 * s)), fill=ink, anchor="mm")
        return im
    sp = c.get("spark") or []; vals = [v for _, v in sp]
    if len(vals) < 2: return im
    T = c["T"]; lo, hi = min(vals + [T]), max(vals + [T]); pad = (hi - lo) * .12 or 1; lo -= pad; hi += pad
    X = lambda i: 16 + i / (len(vals) - 1) * (w - 200 * s); Y = lambda v: 20 + (1 - (v - lo) / (hi - lo)) * (h - 40)
    mon = c.get("date"); wk0 = next((i for i, (ds, _) in enumerate(sp) if ds >= mon), None)
    if c["mode"] == "answer" and wk0 is not None:  # 이번 주 구간 옅게 칠하기
        d.rounded_rectangle([X(wk0) - 8, 8, X(len(vals) - 1) + 14, h - 8], 16, fill=(255, 200, 150, 90) if not dark else (255, 255, 255, 40))
    ty = Y(T); _dash(d, 10, w - 190 * s, ty, OR + (255,), int(5 * s))
    tl = f"{c['T_txt']}" if not c.get("record") else (f"최고 {c['T_txt']}" if ko else f"Record {c['T_txt']}")
    tf = font("Black", int(32 * s)); tw = d.textlength(tl, font=tf) + 28 * s
    d.rounded_rectangle([w - tw - 6, ty - 26 * s, w - 6, ty + 26 * s], int(26 * s), fill=OR); d.text((w - 6 - tw / 2, ty), tl, font=tf, fill=WHITE, anchor="mm")
    n = max(2, int(len(vals) * prog)); pts = [(X(i), Y(v)) for i, v in enumerate(vals)][:n]
    lc = ink if c["mode"] == "ask" else (YES if c.get("yes") else NO)
    d.line(pts, fill=lc + (255,), width=int(7 * s), joint="curve")
    x, y = pts[-1]; r = 14 * s
    d.ellipse([x - r, y - r, x + r, y + r], fill=WHITE); d.ellipse([x - r * .6, y - r * .6, x + r * .6, y + r * .6], fill=lc)
    return im


def card(c: dict, out: str):
    ask = c["mode"] == "ask"; ko = c.get("region") == "kr"; mm = c.get("unit") == "mm"
    im = Image.new("RGB", (W, H), CREAM); d = ImageDraw.Draw(im)
    day = dt.date.fromisoformat(c["day"])
    cream_header(im, d, {"handle": c["handle"], "top": "YES OR NO? · x", "date": c["day"]}, W, M, NAVY, OR, dated=True)
    badge = ("이번 주 질문" if ask else "금요일 정답") if ko else ("THIS WEEK'S QUESTION" if ask else "FRIDAY ANSWER")
    bf = font("Black", 30); bw = int(d.textlength(badge, font=bf)) + 64
    d.rounded_rectangle([M, 166, M + bw, 224], radius=29, fill=OR if ask else NAVY); d.text((M + bw / 2, 195), badge, font=bf, fill=WHITE, anchor="mm")
    qf = font("Black", 60); lines = _wrap(d, c["text"], qf, W - 2 * M)
    if len(lines) > 3: qf = font("Black", 50); lines = _wrap(d, c["text"], qf, W - 2 * M)
    y = 252
    for ln in lines[:4]: d.text((M, y), ln, font=qf, fill=NAVY); y += int(qf.size * 1.22)

    # 지금 값 줄
    y += 18
    nwet = len(c.get("wet") or []); tot = f"{c.get('v1', 0):.1f}mm" if mm else f"{c.get('v1', 0):.2f}\""
    if c.get("rain"):
        if ko: info = f"이번 주 비·눈 올 확률: 최고 {c['v0']}%" if ask else (f"{nwet}일 왔어요 · 총 {tot}" if c.get("yes") else "월~금, 한 방울도 없었어요")
        else: info = (f"Chance of rain this week: up to {c['v0']}%" if ask else
                      (f"Rain on {nwet} day{'s' if nwet > 1 else ''} · {tot} total" if c.get("yes") else "Not a drop, Monday to Friday"))
    elif ask:
        info = (f"지금: {c['v0_txt']}" if ko else f"Now: {c['v0_txt']}") + ("" if not c.get("record") else (f"  ·  최고치 {c['T_txt']}" if ko else f"  ·  record: {c['T_txt']}"))
    else:
        info = f"시작 {c['v0_txt']}  →  금요일 {c['v1_txt']}" if ko else f"Start {c['v0_txt']}  →  Friday {c['v1_txt']}"
    d.text((M, y), info, font=fit(d, info, "Bold", 40, W - 2 * M, 26), fill=GR); y += 70

    # 차트 칸
    ch_h = 1010 - y if ask else 900 - y
    d.rounded_rectangle([M, y, W - M, y + ch_h], radius=34, fill=WHITE)
    g = chart(c, W - 2 * M - 40, ch_h - 40); im.paste(g, (M + 20, y + 20), g)

    if ask:  # YES / NO 버튼
        by = 1050; bw2 = (W - 2 * M - 30 - 190) // 2
        for i, (t, col) in enumerate((("YES", YES), ("NO", NO))):
            x = M + i * (bw2 + 30)
            d.rounded_rectangle([x, by + 10, x + bw2, by + 150], radius=40, fill=tuple(int(v * .75) for v in col))
            d.rounded_rectangle([x, by, x + bw2, by + 140], radius=40, fill=col)
            d.text((x + bw2 / 2, by + 70), t, font=font("Black", 76), fill=WHITE, anchor="mm")
        s = "정답은 금요일에." if ko else "Answer on Friday."; d.text((M, 1218), s, font=font("Bold", 36), fill=NAVY)
    else:  # 도장 + 한마디
        yes = c["yes"]; col = YES if yes else NO; t = "YES" if yes else "NO"
        sf = font("Black", 150); sw = d.textlength(t, font=sf) + 110; sx, sy = M, 930
        d.rounded_rectangle([sx, sy, sx + sw, sy + 210], radius=36, outline=col, width=14)
        d.text((sx + sw / 2, sy + 105), t, font=sf, fill=col, anchor="mm")
        line = c["yes_line"] if yes else c["no_line"]
        d.text((M, 1180), line, font=fit(d, line, "Bold", 44, W - 2 * M - 230, 26), fill=NAVY)
    p = Image.open(os.path.join(POSES, ("a04" if ask else ("a12" if c.get("yes") else "a11")) + ".png")).convert("RGBA"); p = p.crop(p.getbbox())
    k = 200 / p.height; p = p.resize((int(p.width * k), 200), Image.LANCZOS); im.paste(p, (W - M - p.width + 20, 1060 if ask else 990), p)
    d.line([(M, H - 84), (W - M, H - 84)], fill=LINE, width=2)
    foot = f"자료: {c['src']} · 레드덴바는 예측 안 해요. 답은 데이터가." if ko else f"Data: {c['src']} · No picks, no predictions. The data answers."
    d.text((M, H - 62), foot, font=fit(d, foot, "Medium", 22, W - 2 * M, 15), fill=GR)
    im.save(out, quality=92)
