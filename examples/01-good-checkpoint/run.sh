#!/usr/bin/env bash
# 一份写完整、且和当前代码一致的交接：check 应该给出 OK。
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/../.." && pwd)"
REPO="$(bash "$HERE/../setup_demo_repo.sh")"
cd "$REPO"
mkdir -p .handoff && cp "$HERE/CHECKPOINT.md" .handoff/CHECKPOINT.md
echo "$ python3 scripts/handoff_checkpoint.py stamp .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" stamp .handoff/CHECKPOINT.md
echo
echo "$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" check .handoff/CHECKPOINT.md
echo "退出码：$?"
echo
echo "$ python3 scripts/handoff_checkpoint.py resume .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" resume .handoff/CHECKPOINT.md
rm -rf "$REPO"
