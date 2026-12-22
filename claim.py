"""형 12/21 (KR "오늘의 AI 지식" went up twice): two runs that wake at the same minute both read "not posted yet" and both post.
Before posting, a run claims the day in the shared repo: it pushes state/<file> = today straight onto origin/main. git accepts
only one of two such pushes, so only one run posts; the other sees the claim and skips. If the post then fails, the claim is
taken back so a later run can still post.

    from claim import claim, release
    if not claim(sf, day): print("another run is posting this"); return
    try: post() except: release(sf, day); raise
"""
import os, subprocess


def _git(*a, inp=None, env=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True, text=True, env={**os.environ, **(env or {})})


def _swap(sf, want, expect_not, msg):
    """Point origin/main's sf at `want` unless it already equals `expect_not`. True = changed by us, False = someone else has it."""
    who = {"GIT_AUTHOR_NAME": "github-actions", "GIT_AUTHOR_EMAIL": "actions@users.noreply.github.com",
           "GIT_COMMITTER_NAME": "github-actions", "GIT_COMMITTER_EMAIL": "actions@users.noreply.github.com"}
    idx = os.path.abspath(".git/claim-index")
    for _ in range(6):
        if _git("fetch", "-q", "origin", "main").returncode: return None
        base = _git("rev-parse", "FETCH_HEAD").stdout.strip()
        cur = _git("show", f"FETCH_HEAD:{sf}").stdout.strip()
        if expect_not is not None and cur == expect_not: return False
        blob = _git("hash-object", "-w", "--stdin", inp=want + "\n" if want else "").stdout.strip()
        e = {"GIT_INDEX_FILE": idx}
        _git("read-tree", base, env=e)
        if want: _git("update-index", "--add", "--cacheinfo", f"100644,{blob},{sf}", env=e)
        else: _git("update-index", "--force-remove", sf, env=e)
        tree = _git("write-tree", env=e).stdout.strip()
        c = _git("commit-tree", tree, "-p", base, "-m", msg, env=who).stdout.strip()
        if c and _git("push", "-q", "origin", f"{c}:refs/heads/main").returncode == 0: return True
    return None


def claim(sf, day):
    """True: this run may post. False: another run already posted or is posting today."""
    if os.environ.get("NO_CLAIM"): return True
    r = _swap(sf, day, day, f"claim {sf} {day}")
    if r is None:
        print("::warning::couldn't reach the repo to claim; checking the local record only")
        return True
    if r: open(sf, "w").write(day + "\n")   # same bytes as the claim on main, or the later record commit conflicts with it
    return r


def release(sf, day, prev=""):
    """Take a claim back after a failed post (only if it is still ours: the file still says today)."""
    if os.environ.get("NO_CLAIM"): return
    _swap(sf, prev, None, f"release {sf} {day}")
    if prev: open(sf, "w").write(prev + "\n")
    elif os.path.exists(sf): os.remove(sf)
