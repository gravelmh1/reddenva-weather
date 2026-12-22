# 기록 저장 + 저장소에 올리기 (여러 워크플로가 같은 시각에 돌 때 충돌 대비).
# 사용: bash tools/git_sync.sh REGION ["커밋 메시지" 경로...]
#   메시지·경로를 주면 먼저 git add + commit, 그다음 최신 main을 받아 rebase 후 push.
# out/feed-*.json(블로그 목록)은 다른 시리즈도 같은 시각에 다시 만들어서 자주 충돌함
#   → 충돌 나면 main 쪽 파일을 받고 feed.py로 다시 만든다 (12/8·9 미국 디저트: 게시는 됐는데 이 충돌로 기록이 안 올라감).
# state/ 기록 파일이 충돌하면 tools/merge_state.py가 양쪽 내용을 합친다 (12/21: claim.py가 먼저 올린 기록과 충돌 → 게시됐는데 '누락'으로 보임).
# 그 밖의 파일이 충돌하면 rebase를 취소하고 경고만 남김. 실패해도 게시 단계를 막지 않도록 항상 0으로 끝남.
{   # 묶어 두면 끝까지 읽고 실행함 — 실행 중에 pull이 이 파일을 바꿔도 안전
R=$1; shift
if [ $# -ge 2 ]; then
  MSG=$1; shift
  git add "$@"
  git diff --cached --quiet || git commit -q -m "$MSG" || true
fi
ROOT=$(git rev-parse --show-toplevel)
in_rebase() { [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; }
for i in 1 2 3 4 5; do
  if ! git pull --rebase --autostash -q; then
    n=0
    while in_rebase && [ $n -lt 10 ]; do
      n=$((n+1))
      U=$(git diff --name-only --diff-filter=U)
      for f in $U; do
        case "$f" in state/*) python "$ROOT/tools/merge_state.py" "$f" && git add "$f" || true ;; esac
      done
      U=$(git diff --name-only --diff-filter=U)
      BAD=$(printf '%s\n' "$U" | grep -v -E '^out/feed-[a-z]+\.json$' | grep -v '^$' || true)
      if [ -n "$BAD" ]; then
        echo "::warning::기록 충돌(자동으로 못 품): $BAD"; git rebase --abort; break
      fi
      for f in $U; do
        r=${f#out/feed-}; r=${r%.json}
        git checkout --ours -- "$f" && python feed.py "$r" || true
        git add "$f"
      done
      GIT_EDITOR=true git rebase --continue >/dev/null 2>&1 || true
    done
    in_rebase && git rebase --abort
  fi
  if ! in_rebase && git push -q; then exit 0; fi
  sleep 7
done
echo "::warning::기록을 저장소에 올리지 못함"
exit 0
}
