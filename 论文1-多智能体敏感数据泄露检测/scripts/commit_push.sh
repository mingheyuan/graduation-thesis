#!/bin/bash
# 只提交并推送本课题文件夹的改动：scripts/commit_push.sh "论文1: <做了什么>"
set -u
MSG="$1"
DIR="论文1-多智能体敏感数据泄露检测"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
try() { for i in 1 2 3 4 5 6; do "$@" && return 0; sleep 5; done; return 1; }
try git add "$DIR" || exit 1
if git diff --cached --quiet -- "$DIR"; then echo "nothing to commit"; exit 0; fi
try git commit -q -m "$MSG

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>" -- "$DIR" || exit 1
for i in 1 2 3 4 5 6; do
  if git pull -q --rebase origin main 2>/dev/null; then :; else
    git fetch -q origin main
    if ! git merge-base --is-ancestor origin/main HEAD; then
      echo "remote diverged and working tree is dirty; retrying"; sleep 5; continue
    fi
  fi
  if git push -q origin main; then echo "pushed: $(git log --oneline -1)"; exit 0; fi
  sleep 5
done
echo "PUSH FAILED"; exit 1
