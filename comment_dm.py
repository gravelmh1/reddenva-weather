"""덴바 픽템 인스타 댓글 → DM 링크 (형 12/26 "둘 다 해").

인스타 캡션 링크는 안 눌려서, 픽템 릴스에 '링크'라고 댓글을 단 사람에게 그 제품 쿠팡 링크를 DM(비공개 답장)으로 보낸다.
- 픽템 게시물 찾기: 계정 최근 게시물 중 캡션이 "덴바 픽템 ·" 으로 시작하는 것 (7일 안 — 인스타 비공개 답장은 댓글 7일 안만 됨)
- 제품 찾기: 캡션 첫 줄의 제품 이름 → data/picks-kr.json 의 url
- 한 댓글에 한 번만: state/pick_dm_kr.json 에 보낸 댓글 번호를 남김
- 링크는 쿠팡 사이트 목록에 등록된 인스타 채널(@reddenva.kr)에만 (12/26 형 저장 확인)

  python comment_dm.py            # 새 댓글에 DM
  python comment_dm.py --probe    # 권한만 확인 (아무것도 안 보냄)
"""
import argparse, datetime as dt, json, os, re, sys
import requests
import publish

IG_ID = "17841415970047103"   # @reddenva.kr
WORDS = ("링크", "구매", "어디서", "정보", "link")
STATE = "state/pick_dm_kr.json"
DISCLOSURE = "이 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."


def tok():
    t = os.environ.get("IG_TOKEN_KR", "").strip()
    if not t: sys.exit("IG_TOKEN_KR 없음")
    return t


def get(path, token, **params):
    r = requests.get(f"{publish.ig_base(token)}/{path}", params=params, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if not r.ok: raise RuntimeError(f"GET {path} {r.status_code} {r.text[:300]}")
    return r.json()


def products():
    d = json.load(open("data/picks-kr.json", encoding="utf-8"))
    return {p["name"]: p for s in ("kitchen", "living", "gadget") for p in d[s] if p.get("url")}


def pick_media(token, days=7):
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    out = []
    for m in get(f"{IG_ID}/media", token, fields="id,caption,timestamp", limit=40).get("data", []):
        ts = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
        if ts < since: break
        cap = m.get("caption") or ""
        hit = re.match(r"덴바 픽템 · (주방|리빙|아이디어 가전): (.+?) 🛒", cap)
        if hit: out.append((m["id"], hit.group(2).strip()))
    return out


_PAGE = {}


def _page(token):
    """시스템 사용자(EAA) 토큰: 인스타 계정과 이어진 페이지와 그 페이지 토큰 (비공개 답장은 페이지 주소로 보내는 경우가 있음)."""
    if "id" not in _PAGE:
        r = requests.get(f"{publish.FB}/me/accounts", params={"fields": "id,access_token,instagram_business_account"},
                         headers={"Authorization": f"Bearer {token}"}, timeout=30)
        for pg in (r.json().get("data") or []) if r.ok else []:
            if (pg.get("instagram_business_account") or {}).get("id") == IG_ID: _PAGE.update(id=pg["id"], tok=pg.get("access_token") or token)
        _PAGE.setdefault("id", None)
    return _PAGE


def send(token, comment_id, text):
    body = {"recipient": {"comment_id": comment_id}, "message": {"text": text}}
    r = requests.post(f"{publish.ig_base(token)}/{IG_ID}/messages", json=body, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if not r.ok and token.startswith("EAA"):
        print("인스타 주소로 실패:", r.status_code, r.text[:160])
        if _page(token).get("id"):
            r = requests.post(f"{publish.FB}/{_PAGE['id']}/messages", json=body, headers={"Authorization": f"Bearer {_PAGE['tok']}"}, timeout=30)
            print("페이지 주소로:", r.status_code, r.text[:160])
        if not r.ok:
            r = requests.post(f"{publish.FB}/me/messages", json=body, headers={"Authorization": f"Bearer {token}"}, timeout=30)
            print("me 주소로:", r.status_code, r.text[:160])
    return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--probe", action="store_true"); a = ap.parse_args()
    token = tok(); P = products()
    print("토큰 종류:", "시스템 사용자(EAA)" if token.startswith("EAA") else "인스타 로그인(IGAA)")
    media = pick_media(token)
    print("픽템 게시물:", len(media), [n for _, n in media])
    if a.probe:
        for mid, name in media[:1]:
            c = get(f"{mid}/comments", token, fields="id,text,username,timestamp", limit=5)
            print("댓글 읽기 OK:", len(c.get("data", [])))
        r = requests.get(f"{publish.ig_base(token)}/{IG_ID}/conversations", params={"platform": "instagram", "limit": 1},
                         headers={"Authorization": f"Bearer {token}"}, timeout=30)
        print("DM 권한(대화 목록 읽기):", r.status_code, r.text[:120])
        H = {"Authorization": f"Bearer {token}"}
        print("me:", requests.get(f"{publish.FB}/me", params={"fields": "id,name"}, headers=H, timeout=30).text[:200])
        a_ = requests.get(f"{publish.FB}/me/accounts", params={"fields": "id,name,instagram_business_account"}, headers=H, timeout=30)
        print("me/accounts:", a_.status_code, a_.text[:300])
        dbg = requests.get(f"{publish.FB}/debug_token", params={"input_token": token, "access_token": token}, timeout=30)
        try: print("권한:", ",".join(dbg.json()["data"].get("scopes", [])), "종류:", dbg.json()["data"].get("type"))
        except Exception: print("debug_token:", dbg.status_code, dbg.text[:150])
        for mid, name in media[:1]:
            print("댓글 수:", get(mid, token, fields="comments_count").get("comments_count"))
            for c in get(f"{mid}/comments", token, fields="id,text,username,timestamp,hidden,replies{id,text,username,timestamp}", limit=20).get("data", []):
                print("댓글:", c.get("username"), (c.get("text") or "")[:20], c.get("timestamp"), "숨김" if c.get("hidden") else "")
                for rr in ((c.get("replies") or {}).get("data") or []): print("  답글:", rr.get("username"), (rr.get("text") or "")[:20], rr.get("timestamp"))
        return
    done = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else []
    sent = 0
    for mid, name in media:
        p = P.get(name)
        if not p: print("제품 못 찾음:", name); continue
        cs = get(f"{mid}/comments", token, fields="id,text,username,timestamp", limit=50).get("data", [])
        for c in cs:
            if c["id"] in done or c.get("username") == "reddenva.kr": continue
            if not any(w in (c.get("text") or "").lower() for w in WORDS): continue
            text = f"안녕하세요, 레드덴바예요 🧡\n{p['full']}\n{p['url']}\n\n{DISCLOSURE}"
            r = send(token, c["id"], text)
            if r.ok:
                sent += 1; done.append(c["id"]); print("DM 보냄:", name, c["id"])
            else:
                print("::warning::DM 실패:", r.status_code, r.text[:300])
                if r.status_code in (400, 403) and "permission" in r.text.lower(): break
    os.makedirs("state", exist_ok=True)
    json.dump(done[-500:], open(STATE, "w", encoding="utf-8"), ensure_ascii=False)
    print("이번에 보낸 DM:", sent)


if __name__ == "__main__":
    main()
