"""레드덴바 수익판 (형 12/28 "레드덴바도 비슷한 거를 하나 만들어 놓은 게 어때?").

하루 한 번: 유튜브·인스타·스레드(한국·미국) 숫자와 블로그 방문자(Vercel 토큰이 있으면), 수동 값(쿠팡·월마트)을 모아
K-Beauty 수익판이 공개해 둔 공개키로 잠근 뒤 이 저장소의 `dash` 브랜치에 rd.enc.json 하나로 올린다.
페이지(kbeautytopshelf.com/desk-r7k2m9x4/rd/)는 형의 수익판 비밀번호로 K뷰티 데이터를 연 다음, 그 안의 개인키로 이걸 연다.
공개 저장소라 로그에는 어느 쪽이 연결됐는지만 남기고 숫자는 찍지 않는다.
"""
import base64, datetime as dt, json, os, sys
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ig_post import IG_IDS
import publish, yt_post

PUB_URL = "https://raw.githubusercontent.com/gravelmh1/kbeauty-runner/dash/rd-pub.pem"
OUT = os.path.join("out", "rd-dash")
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date()
S = requests.Session()
BLOGS = {"kr": ("레드덴바 데일리 (한국 블로그)", "red-denva-market-brief-kr"), "us": ("Red Denva Daily (미국 블로그)", "red-denva-market-brief")}


def say(*a):
    print(*a, flush=True)


def youtube(r):
    out = {"name": f"유튜브 {'한국' if r == 'kr' else '미국'}", "kind": "youtube", "status": "not_connected"}
    try:
        at = yt_post.access_token(r)
        if not at: return out
        H = {"Authorization": f"Bearer {at}"}; api = "https://www.googleapis.com/youtube/v3"
        ch = S.get(f"{api}/channels", params={"part": "snippet,statistics,contentDetails", "mine": "true"}, headers=H, timeout=30).json()["items"][0]
        st = ch["statistics"]
        out.update(handle=ch["snippet"].get("customUrl", ""), subs=int(st.get("subscriberCount", 0)), views=int(st.get("viewCount", 0)),
                   videos=int(st.get("videoCount", 0)))
        up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        j = S.get(f"{api}/playlistItems", params={"part": "contentDetails", "playlistId": up, "maxResults": 50}, headers=H, timeout=30).json()
        ids = [i["contentDetails"]["videoId"] for i in j.get("items", [])]
        top, d30 = [], (TODAY - dt.timedelta(days=30)).isoformat()
        if ids:
            v = S.get(f"{api}/videos", params={"part": "snippet,statistics", "id": ",".join(ids)}, headers=H, timeout=30).json().get("items", [])
            for x in v:
                top.append({"title": x["snippet"]["title"][:70], "day": x["snippet"]["publishedAt"][:10], "views": int(x["statistics"].get("viewCount", 0))})
        out["recent_views"] = sum(t["views"] for t in top if t["day"] >= d30)
        out["top"] = sorted(top, key=lambda t: -t["views"])[:5]
        out["status"] = "ok"; say(f"youtube {r}: ok")
    except Exception as e:   # noqa: BLE001
        out.update(status="error", error=type(e).__name__); say(f"youtube {r}:", type(e).__name__)
    return out


def instagram(r):
    out = {"name": f"인스타 {'한국' if r == 'kr' else '미국'}", "kind": "instagram", "status": "not_connected"}
    tok = os.environ.get(f"IG_TOKEN_{r.upper()}", "").strip()
    if not tok: return out
    try:
        B, H = publish.ig_base(tok), {"Authorization": f"Bearer {tok}"}
        me = S.get(f"{B}/{IG_IDS[r]}", params={"fields": "username,followers_count,media_count"}, headers=H, timeout=30).json()
        if "error" in me: raise RuntimeError("token")
        out.update(handle="@" + me.get("username", ""), followers=me.get("followers_count"), posts=me.get("media_count"))
        since, until = int((dt.datetime.now() - dt.timedelta(days=28)).timestamp()), int(dt.datetime.now().timestamp())
        x = S.get(f"{B}/{IG_IDS[r]}/insights", headers=H, timeout=30,
                  params={"metric": "views,reach,profile_views", "period": "day", "metric_type": "total_value", "since": since, "until": until}).json()
        for d in x.get("data", []):
            out[d["name"] + "_28d"] = (d.get("total_value") or {}).get("value")
        out["status"] = "ok"; say(f"instagram {r}: ok", "(insights)" if x.get("data") else "(no insights)")
    except Exception as e:   # noqa: BLE001
        out.update(status="error", error=str(e)[:30] if isinstance(e, RuntimeError) else type(e).__name__); say(f"instagram {r}:", out["error"])
    return out


def threads(r):
    out = {"name": f"스레드 {'한국' if r == 'kr' else '미국'}", "kind": "threads", "status": "not_connected"}
    tok = os.environ.get(f"THREADS_TOKEN_{r.upper()}", "").strip()
    if not tok: return out
    try:
        TH = publish.TH
        me = S.get(f"{TH}/me", params={"fields": "id,username", "access_token": tok}, timeout=30).json()
        if "id" not in me: raise RuntimeError("token")
        out["handle"] = "@" + me.get("username", "")
        since, until = int((dt.datetime.now() - dt.timedelta(days=28)).timestamp()), int(dt.datetime.now().timestamp())
        x = S.get(f"{TH}/{me['id']}/threads_insights", timeout=30,
                  params={"metric": "views,followers_count,likes,replies", "since": since, "until": until, "access_token": tok}).json()
        for d in x.get("data", []):
            v = (d.get("total_value") or {}).get("value")
            if v is None and d.get("values"): v = sum((y.get("value") or 0) for y in d["values"])
            out[d["name"]] = v
        out["status"] = "ok"; say(f"threads {r}: ok", "(insights)" if x.get("data") else "(no insights)")
    except Exception as e:   # noqa: BLE001
        out.update(status="error", error=str(e)[:30] if isinstance(e, RuntimeError) else type(e).__name__); say(f"threads {r}:", out["error"])
    return out


def blog(r):
    name, project = BLOGS[r]
    out = {"name": name, "kind": "blog", "status": "not_connected", "need": "Vercel 읽기 토큰(VERCEL_TOKEN)을 넣으면 자동으로 들어와요"}
    tok = os.environ.get("VERCEL_TOKEN", "").strip()
    if not tok: say(f"blog {r}: no token"); return out
    try:
        team = os.environ.get("VERCEL_TEAM_ID", "team_kRxsnSSQoEzdzc2H0u9bVLl8")
        H = {"Authorization": f"Bearer {tok}"}
        # Vercel free plan keeps only the last 31 days
        since = (TODAY - dt.timedelta(days=29)).isoformat() + "T08:00:00Z"
        until = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        api = "https://api.vercel.com/v1/query/web-analytics/visits/aggregate"
        j = S.get(api, headers=H, timeout=30, params={"projectId": project, "teamId": team, "by": "day", "since": since, "until": until, "limit": 100})
        if j.status_code != 200:
            say(f"blog {r} detail:", j.text[:200].replace(tok, "***")); raise RuntimeError(f"{j.status_code}")
        days = {}
        for x in j.json().get("data") or []:
            k = (x.get("timestamp") or "")[:10]
            if k: days[k] = {"visitors": x.get("visitors") or 0, "views": x.get("pageviews") or 0}
        ref = S.get(api, headers=H, timeout=30, params={"projectId": project, "teamId": team, "by": "referrerHostname",
                    "since": (TODAY - dt.timedelta(days=27)).isoformat() + "T08:00:00Z", "until": until, "limit": 8})
        out["referrers"] = [{"host": x.get("referrerHostname") or "직접 방문", "visitors": x.get("visitors") or 0}
                            for x in (ref.json().get("data") or [])] if ref.status_code == 200 else []
        out.update(status="ok", days=days); say(f"blog {r}: ok")
    except Exception as e:   # noqa: BLE001
        out.update(status="error", error=str(e)[:30] if isinstance(e, RuntimeError) else type(e).__name__); say(f"blog {r}:", out["error"])
    return out


def manual():
    try: return json.load(open(os.path.join("data", "rd-dash-manual.json"), encoding="utf-8"))
    except (OSError, ValueError): return {}


def lock(obj, pem):
    from cryptography.hazmat.primitives import serialization, hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    pub = serialization.load_pem_public_key(pem.encode())
    k, iv = os.urandom(32), os.urandom(12)
    ct = AESGCM(k).encrypt(iv, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), None)
    wk = pub.encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "alg": "RSA-OAEP-256+A256GCM", "wk": b(wk), "iv": b(iv), "ct": b(ct)}


def main():
    os.makedirs(OUT, exist_ok=True)
    pem = S.get(PUB_URL, timeout=30)
    if pem.status_code != 200 or "PUBLIC KEY" not in pem.text:
        say("public key not published yet; nothing written"); sys.exit(1)
    m = manual()
    data = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "today": TODAY.isoformat(),
            "blogs": {"kr": blog("kr"), "us": blog("us")},
            "social": {"yt_kr": youtube("kr"), "yt_us": youtube("us"), "ig_kr": instagram("kr"), "ig_us": instagram("us"),
                       "th_kr": threads("kr"), "th_us": threads("us")},
            "shops": m.get("shops", {}), "notes": m.get("notes", [])}
    # keep a small daily history of follower counts (previous file is public but locked; we can't open it, so the
    # history lives in a plain state file with counts only, which are public numbers anyway)
    hist_f = os.path.join("state", "rd-dash-history.json")
    try: hist = json.load(open(hist_f, encoding="utf-8"))
    except (OSError, ValueError): hist = {}
    snap = {}
    for k, v in data["social"].items():
        n = v.get("subs") if v["kind"] == "youtube" else v.get("followers") if v["kind"] == "instagram" else v.get("followers_count")
        if isinstance(n, int): snap[k] = n
    if snap: hist[TODAY.isoformat()] = snap
    hist = dict(sorted(hist.items())[-120:]); os.makedirs("state", exist_ok=True)
    json.dump(hist, open(hist_f, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    data["history"] = hist
    json.dump(lock(data, pem.text), open(os.path.join(OUT, "rd.enc.json"), "w"))
    say("red denva board data written (locked)")


if __name__ == "__main__":
    main()
