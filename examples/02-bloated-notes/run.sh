#!/usr/bin/env bash
# 一份贴了对话原文、漏了“试过但放弃的做法”、还写了密钥的交接：check 应该给出 FAIL。
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/../.." && pwd)"
REPO="$(bash "$HERE/../setup_demo_repo.sh")"
cd "$REPO"
mkdir -p .handoff && cp "$HERE/NOTES.md" .handoff/CHECKPOINT.md
echo "$ python3 scripts/handoff_checkpoint.py stamp .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" stamp .handoff/CHECKPOINT.md
echo
echo "$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" check .handoff/CHECKPOINT.md
echo "退出码：$?"
rm -rf "$REPO"
