"""Muse(메타 AI)가 인스타에 올린 시장 카툰을 Threads에 그대로 복사하고, 복사 확인 후 인스타 글은 지운다(형 12/6: Threads만). (형: Muse는 Threads 권한이 없어 매번 허용을 눌러야 해서)

- 인스타 최근 게시물을 읽고, 아래 조건을 모두 만족하는 것만 복사:
  사진(IMAGE·CAROUSEL) · SINCE 이후 게시 · 캡션 첫 줄이 Muse 카툰 제목(한국증시마감 · / US CLOSING BRIEF · 등) ·
  우리 자동화가 올린 글이 아님(state/links-*.json 에 없는 링크) · 아직 복사 안 함
- 복사한 인스타 ID는 state/muse_{region}_threads.json 에 남겨서 두 번 올리지 않는다.
  python muse_threads.py --region kr [--dry-run]
"""
import argparse, datetime as dt, json, os, re, time
import requests
import publish
from ig_post import IG_IDS

# Muse 카툰 캡션 첫 줄: 한국증시마감 · / 한국증시주말브리프 · / 새벽 미국시황마감 · / US CLOSING BRIEF · / US WEEKEND BRIEF · 등
MUSE = re.compile(r"^\s*(한국증시|새벽 미국시황|미국시황|US [A-Z ]*BRIEF)[^\n·]{0,20}·")
SINCE = dt.datetime.fromisoformat(os.environ.get("MUSE_SINCE", "2026-11-27T07:00:00+00:00"))
# 형 12/6: 인스타 격자가 지저분해서 Muse 카툰은 Threads에만. Threads 복사가 확인된 뒤 인스타 글을 지운다 (이 시각 이후 글만)
DELETE_SINCE = dt.datetime.fromisoformat(os.environ.get("MUSE_DELETE_SINCE", "2026-12-06T01:00:00+00:00"))


def ig_delete(base, tok, it, rec, dry):
    """Threads에 올라간 게 확인된 Muse 카툰만 인스타에서 삭제 (IG Media Deleting API, Facebook 로그인 토큰)."""
    if os.environ.get("MUSE_IG_DELETE", "0") != "1":  # 형 12/6: 토큰 권한 추가 안 함 → 인스타 삭제 끔 (켜려면 MUSE_IG_DELETE=1)
        return
    t = dt.datetime.fromisoformat(it["timestamp"].replace("+0000", "+00:00"))
    if t < DELETE_SINCE or rec.get("ig_deleted") or not rec.get("threads"):
        return
    if dry:
        print("(dry-run) 인스타에서 지울 것:", it.get("permalink")); return
    r = requests.delete(f"{base}/{it['id']}", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    ok = r.ok and (r.json().get("success", True) if r.content else True)
    print("인스타 삭제", "완료" if ok else f"실패 {r.status_code} {r.text[:200]}", it.get("permalink"))
    if not ok:
        rec["ig_delete_error"] = f"{r.status_code} {r.text[:300]}"
    if ok:
        rec.pop("ig_delete_error", None); rec["ig_deleted"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--region", required=True, choices=["kr", "us"]); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(); R = a.region.upper()
    ig_tok = os.environ.get(f"IG_TOKEN_{R}", "").strip(); th_tok = os.environ.get(f"THREADS_TOKEN_{R}", "").strip()
    if not ig_tok or not th_tok: print("토큰 없음 → 건너뜀"); return
    base = publish.ig_base(ig_tok)
    uid = IG_IDS[a.region] if ig_tok.startswith("EAA") else "me"
    r = requests.get(f"{base}/{uid}/media", params={"fields": "id,caption,media_type,media_url,permalink,timestamp,children{media_type,media_url}", "limit": 15},
                     headers={"Authorization": f"Bearer {ig_tok}"}, timeout=30)
    r.raise_for_status(); items = r.json().get("data", [])
    lp = f"state/links-{a.region}.json"
    ours = {v.get("instagram") for v in (json.load(open(lp, encoding="utf-8")).values() if os.path.exists(lp) else []) if isinstance(v, dict)}
    sp = f"state/muse_{a.region}_threads.json"
    done = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    todo = []
    for it in items:
        t = dt.datetime.fromisoformat(it["timestamp"].replace("+0000", "+00:00"))
        why = ("동영상" if it["media_type"] not in ("IMAGE", "CAROUSEL_ALBUM") else "예전 글" if t < SINCE else "우리 자동화 글" if it.get("permalink") in ours else "Muse 카툰 아님" if not MUSE.match(it.get("caption") or "")
               else "이미 복사함" if it["id"] in done else None)
        print(f"{it['timestamp']} {it['media_type']:<14} {it.get('permalink')} → {why or '복사 대상'} | {(it.get('caption') or '')[:40]!r}")
        if not why: todo.append(it)
        elif why == "이미 복사함": ig_delete(base, ig_tok, it, done[it["id"]], a.dry_run)  # 지난번 삭제 실패분 재시도
    os.makedirs("state", exist_ok=True); json.dump(done, open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not todo: print("복사할 Muse 글 없음"); return
    me = requests.get(f"{publish.TH}/me", params={"fields": "id,username"}, headers={"Authorization": f"Bearer {th_tok}"}, timeout=30); me.raise_for_status()
    os.environ[f"THREADS_USER_ID_{R}"] = me.json()["id"]
    # 형이 Muse 승인 카드를 눌러서 이미 Threads에 올라간 글이면 건너뛴다 (캡션 첫 줄 비교)
    th = requests.get(f"{publish.TH}/me/threads", params={"fields": "id,text,timestamp", "limit": 25}, headers={"Authorization": f"Bearer {th_tok}"}, timeout=30)
    heads = {(x.get("text") or "").strip().splitlines()[0].strip() for x in (th.json().get("data", []) if th.ok else []) if (x.get("text") or "").strip()}
    for it in sorted(todo, key=lambda x: x["timestamp"]):  # 오래된 것부터
        cap = (it.get("caption") or "").strip()
        if it["media_type"] == "CAROUSEL_ALBUM":
            urls = [c["media_url"] for c in it.get("children", {}).get("data", []) if c.get("media_type") == "IMAGE"][:10]
        else:
            urls = [it["media_url"]]
        if cap.splitlines() and cap.splitlines()[0].strip() in heads:
            print("Threads에 이미 있음(Muse가 올림) → 건너뜀:", it["permalink"]); done[it["id"]] = {"ig": it["permalink"], "threads": "already"}
            ig_delete(base, ig_tok, it, done[it["id"]], a.dry_run)
            os.makedirs("state", exist_ok=True); json.dump(done, open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); continue
        if a.dry_run: print("(dry-run) Threads에 올릴 것:", it["permalink"], len(urls), "장"); continue
        pid = publish.threads(a.region, urls[0], cap) if len(urls) == 1 else publish.threads_carousel(a.region, urls, cap)
        print("Threads 게시 완료:", it["permalink"], "→", pid)
        done[it["id"]] = {"ig": it["permalink"], "threads": pid, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        if pid: ig_delete(base, ig_tok, it, done[it["id"]], a.dry_run)
        os.makedirs("state", exist_ok=True); json.dump(dict(list(done.items())[-100:]), open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        time.sleep(5)


if __name__ == "__main__":
    main()
