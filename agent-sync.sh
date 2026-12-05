#!/bin/sh
# 知命V2 · Agent 开工/收工同步助手
# 用法:
#   sh agent-sync.sh start   # 开工前：同步最新 main 并 rebase 当前 feature 分支
#   sh agent-sync.sh status  # 查看三处工作区状态
BASE=$(cd "$(dirname "$0")/.." && pwd)
MAIN="$BASE/repo"
A="$BASE/repo-agent-a"
B="$BASE/repo-agent-b"

case "$1" in
  start)
    BR=$(git -C "$(pwd)" rev-parse --abbrev-ref HEAD 2>/dev/null)
    case "$BR" in
      main)
        echo "[agent-sync] 你在 main 上。feature 分支请先 cd 到 repo-agent-a 或 repo-agent-b。" >&2
        exit 1;;
    esac
    echo "[agent-sync] 同步 origin/main → rebase $BR ..."
    git -C "$(pwd)" fetch origin main && git -C "$(pwd)" rebase origin/main
    ;;
  status)
    for d in "$MAIN" "$A" "$B"; do
      [ -d "$d" ] || continue
      echo "=== $d ==="
      printf '分支: '; git -C "$d" rev-parse --abbrev-ref HEAD
      git -C "$d" status --short
    done
    ;;
  *)
    echo "用法: sh agent-sync.sh {start|status}" >&2
    exit 1;;
esac
