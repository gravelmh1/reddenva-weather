"""rebase 중 충돌 난 기록 파일(state/*)을 내용 기준으로 합친다. git_sync.sh가 부름.

여러 실행이 같은 기록 파일을 동시에 고치면 git은 줄 단위로 충돌로 본다 (12/21: 게시는 됐는데 기록이 안 올라가 '누락'으로 보임 → Threads 중복 게시).
- JSON: 열쇠(키)별로 합침. 한쪽만 바꾼 값은 그쪽, 둘 다 바꾼 값은 지금 올리려는 쪽. 목록은 둘 다 살림
- 날짜 한 줄(.txt): 늦은 날짜
- 여러 줄(.txt): 둘 다 살림

  python tools/merge_state.py state/links-us.json   # 합쳤으면 0, 못 합치면 1 (파일은 그대로)
"""
import json, re, subprocess, sys

GONE = object()


def stage(n, path):
    """충돌 파일의 한쪽 내용. 1 = 공통 조상, 2 = main에 있는 것, 3 = 지금 올리려는 것. 없으면 None"""
    r = subprocess.run(["git", "show", f":{n}:{path}"], capture_output=True)
    return r.stdout.decode("utf-8") if r.returncode == 0 else None


def merge(base, main, mine):
    if mine == base or mine == main: return main
    if main == base: return mine
    if isinstance(main, dict) and isinstance(mine, dict):
        b = base if isinstance(base, dict) else {}
        out = {}
        for k in [*main, *(k for k in mine if k not in main)]:
            v = merge(b.get(k, GONE), main.get(k, GONE), mine.get(k, GONE))
            if v is not GONE: out[k] = v
        return out
    if isinstance(main, list) and isinstance(mine, list):
        b = base if isinstance(base, list) else []
        return [x for x in main if x in mine or x not in b] + [x for x in mine if x not in main and x not in b]
    return main if mine is GONE else mine


def merge_text(path, base, main, mine):
    if path.endswith(".json"):
        d = merge(json.loads(base) if base else GONE, json.loads(main), json.loads(mine))
        return json.dumps(d, ensure_ascii=False, indent=1)
    if all(re.fullmatch(r"\d{4}-\d\d-\d\d", t.strip()) for t in (main, mine)):
        return max(main.strip(), mine.strip()) + "\n"
    return "\n".join(merge((base or "").splitlines(), main.splitlines(), mine.splitlines())) + "\n"


def main(path):
    base, theirs, mine = (stage(n, path) for n in (1, 2, 3))
    if theirs is None or mine is None: return 1   # 한쪽이 지운 파일은 판단하지 않음
    try: out = merge_text(path, base, theirs, mine)
    except ValueError as e:
        print("합치기 실패:", path, e); return 1
    with open(path, "w", encoding="utf-8") as f: f.write(out)
    print("기록 합침:", path); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
