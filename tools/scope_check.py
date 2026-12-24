"""형 12/23 감사 댓글: 지금 토큰으로 댓글을 달 수 있는지 읽기만 해서 확인 (아무것도 안 올림)."""
import os, sys, requests
sys.path.insert(0, os.getcwd())
import yt_post, publish
for R in ("kr", "us"):
    try:
        tok = yt_post.access_token(R)
        j = requests.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": tok}, timeout=20).json()
        sc = j.get("scope", "")
        print(f"YT {R}: scopes={sc} → 댓글 {'가능' if 'force-ssl' in sc else '불가 (youtube.force-ssl 없음)'}")
    except Exception as e: print(f"YT {R}: 확인 실패 {e}")
    t = os.environ.get(f"IG_TOKEN_{R.upper()}", "")
    if not t: print(f"IG {R}: 토큰 없음"); continue
    kind = "FB(EAA)" if t.startswith("EAA") else "IG login"
    if t.startswith("EAA"):
        j = requests.get(f"{publish.FB}/me/permissions", headers={"Authorization": f"Bearer {t}"}, timeout=20).json()
        perms = [p["permission"] for p in j.get("data", []) if p.get("status") == "granted"]
        print(f"IG {R} [{kind}]: {perms} → 댓글 {'가능' if 'instagram_manage_comments' in perms else '불가'}")
    else:
        print(f"IG {R} [{kind}]: 권한 목록을 읽는 API가 없음 → 첫 릴스 댓글로 확인")
