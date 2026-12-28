# 기록 저장 + 저장소에 올리기 (여러 워크플로가 같은 시각에 돌 때 충돌 대비).
# 사용: bash tools/git_sync.sh REGION ["커밋 메시지" 경로...]
#   메시지·경로를 주면 먼저 git add + commit, 그다음 최신 main을 받아 rebase 후 push.
# out/feed-*.json(블로그 목록)은 다른 시리즈도 같은 시각에 다시 만들어서 자주 충돌함
#   → 충돌 나면 main 쪽 파일을 받고 feed.py로 다시 만든다 (12/8·9 미국 디저트: 게시는 됐는데 이 충돌로 기록이 안 올라감).
# state/ 기록 파일이 충돌하면 tools/merge_state.py가 양쪽 내용을 합친다 (12/21: claim.py가 먼저 올린 기록과 충돌 → 게시됐는데 '누락'으로 보임).
# 저장 안 한 변경(autostash)을 되돌려 놓다 충돌하면 git은 성공(0)으로 끝나고 충돌 표시(<<<<<<<)를 파일에 남긴다
#   → 바로 풀고, 충돌 표시가 있는 파일은 절대 커밋하지 않는다 (12/28: links-kr.json이 깨진 채 올라가 한국 링크 기록·점검이 멈춤).
# 그 밖의 파일이 충돌하면 rebase를 취소하고 경고만 남김. 실패해도 게시 단계를 막지 않도록 항상 0으로 끝남.
{   # 묶어 두면 끝까지 읽고 실행함 — 실행 중에 pull이 이 파일을 바꿔도 안전
R=$1; shift
ROOT=$(git rev-parse --show-toplevel)
in_rebase() { [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; }
# rebase 밖에서 남은 충돌(autostash) 풀기: state/는 양쪽을 합치고, 그 밖의 파일은 main 쪽을 남김
fix_stash() {
  in_rebase && return 0
  U=$(git diff --name-only --diff-filter=U)
  [ -z "$U" ] && return 0
  for f in $U; do
    case "$f" in state/*) if python "$ROOT/tools/merge_state.py" "$f"; then git add -- "$f"; continue; fi ;; esac
    echo "::warning::저장 안 한 변경이 충돌함 → main 쪽을 남김: $f"
    git checkout HEAD -- "$f" 2>/dev/null || git rm -q --cached -- "$f"
  done
  git stash drop -q || true   # 충돌한 autostash는 위에서 처리했음
}
fix_stash
if [ $# -ge 2 ]; then
  MSG=$1; shift
  git add "$@"
  for f in $(git diff --cached --name-only --diff-filter=AM | grep -E '\.(json|txt)$'); do
    if git show ":$f" | grep -qE '^(<<<<<<< |>>>>>>> )'; then
      echo "::warning::충돌 표시가 남은 파일은 저장하지 않음: $f"; git checkout HEAD -- "$f" 2>/dev/null || git rm -q --cached -- "$f"
    fi
  done
  git diff --cached --quiet || git commit -q -m "$MSG" || true
fi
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
  fix_stash
  if ! in_rebase && git push -q; then exit 0; fi
  sleep 7
done
echo "::warning::기록을 저장소에 올리지 못함"
exit 0
}
