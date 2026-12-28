#!/usr/bin/env bash
# 交接写好之后，代码又被改过：check 应该给出 STALE。更新交接并重新 stamp 后回到 OK。
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/../.." && pwd)"
REPO="$(bash "$HERE/../setup_demo_repo.sh")"
cd "$REPO"
mkdir -p .handoff && cp "$HERE/CHECKPOINT.md" .handoff/CHECKPOINT.md
python3 "$SKILL/scripts/handoff_checkpoint.py" stamp .handoff/CHECKPOINT.md > /dev/null
# 交接之后，又补了一个测试文件
cat > tests/test_partial_refund.py <<'PY'
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.billing import Item, invoice_total, refund


class TestPartialRefund(unittest.TestCase):
    def test_two_items_refunded_separately(self):
        a, b = Item(0.335), Item(1.115)
        self.assertEqual(refund([a, b], [a]) + refund([a, b], [b]), invoice_total([a, b]))
PY
echo "$ git status --short"
git status --short
echo
echo "$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" check .handoff/CHECKPOINT.md
echo "退出码：$?"
echo
echo "# 按当前代码更新交接：补上新测试的情况，再重新记录 git 状态"
sed -i 's/^- `python3 -m unittest discover -s tests`：现有 2 个测试通过。/- `python3 -m unittest discover -s tests`：补了 `tests\/test_partial_refund.py`，共 3 个测试通过。/' .handoff/CHECKPOINT.md
sed -i 's/^- `src\/billing.py`：`invoice_total` 改回按行取整。$/&\n- `tests\/test_partial_refund.py`：新增两件商品分别退款的测试。/' .handoff/CHECKPOINT.md
sed -i 's/^补一个“两件商品分别退款”的测试。$/检查 `tests\/test_partial_refund.py`，确认后提交。/' .handoff/CHECKPOINT.md
sed -i 's/^已定位原因：之前把发票总额整体取整，导致部分退款少一分。已改回按行取整，改动还没提交。$/已改回按行取整，并补了两件商品分别退款的测试，改动还没提交。/' .handoff/CHECKPOINT.md
echo "$ python3 -m unittest discover -s tests 2>&1 | tail -n 3"
python3 -m unittest discover -s tests 2>&1 | tail -n 3
echo
echo "$ cat .handoff/CHECKPOINT.md"
cat .handoff/CHECKPOINT.md
echo "$ python3 scripts/handoff_checkpoint.py stamp .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" stamp .handoff/CHECKPOINT.md
echo "$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md"
python3 "$SKILL/scripts/handoff_checkpoint.py" check .handoff/CHECKPOINT.md
echo "退出码：$?"
rm -rf "$REPO"
