"""형 12/26: 형이 승인한 글을 스레드에 글만으로 이어서 올림 (한 번만). data/threads-story-{region}.json
  python threads_text.py us
"""
import json, os, sys, time
import requests
TH = "https://graph.threads.net/v1.0"


def post(uid, token, text, reply_to=None):
    d = {"media_type": "TEXT", "text": text, **({"reply_to_id": reply_to} if reply_to else {})}
    h = {"Authorization": f"Bearer {token}"}
    c = requests.post(f"{TH}/{uid}/threads", data=d, headers=h, timeout=60); c.raise_for_status()
    time.sleep(5)
    p = requests.post(f"{TH}/{uid}/threads_publish", data={"creation_id": c.json()["id"]}, headers=h, timeout=60); p.raise_for_status()
    return p.json()["id"]


def thank_only(rg):
    """이미 올린 이야기 글에 감사 댓글만 (한 번)."""
    import publish
    token = os.environ[f"THREADS_TOKEN_{rg.upper()}"].strip(); h = {"Authorization": f"Bearer {token}"}
    me = requests.get(f"{TH}/me", params={"fields": "id"}, headers=h, timeout=30).json(); os.environ[f"THREADS_USER_ID_{rg.upper()}"] = me["id"]
    head = json.load(open(f"data/threads-story-{rg}.json", encoding="utf-8"))["parts"][0][:40]
    got = requests.get(f"{TH}/me/threads", params={"fields": "id,text", "limit": 10}, headers=h, timeout=30).json().get("data", [])
    pid = next((x["id"] for x in got if (x.get("text") or "").startswith(head)), None)
    if not pid: sys.exit("이야기 글을 못 찾음")
    tf = f"state/threads_story_{rg}_thank.txt"
    if os.path.exists(tf): sys.exit("감사 댓글 이미 달았음")
    if publish.th_thank(rg, pid): os.makedirs("state", exist_ok=True); open(tf, "w").write(pid + "\n")


def main():
    rg = sys.argv[1]
    if "--thank" in sys.argv: return thank_only(rg)
    sf = f"state/threads_story_{rg}.txt"
    if os.path.exists(sf): sys.exit("이미 올림: " + open(sf).read())
    token = os.environ[f"THREADS_TOKEN_{rg.upper()}"].strip(); h = {"Authorization": f"Bearer {token}"}
    me = requests.get(f"{TH}/me", params={"fields": "id,username"}, headers=h, timeout=30); me.raise_for_status(); me = me.json()
    parts = json.load(open(f"data/threads-story-{rg}.json", encoding="utf-8"))["parts"]
    assert all(len(p) <= 500 for p in parts)
    first = prev = None
    for p in parts:
        prev = post(me["id"], token, p, prev); first = first or prev; time.sleep(3)
    link = requests.get(f"{TH}/{first}", params={"fields": "permalink"}, headers=h, timeout=30).json().get("permalink", first)
    print(f"스레드 게시 완료 @{me.get('username')}: {link}")
    os.makedirs("state", exist_ok=True); open(sf, "w").write(link + "\n")


if __name__ == "__main__":
    main()
