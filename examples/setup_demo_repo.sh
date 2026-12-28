#!/usr/bin/env bash
# 把演示项目复制到一个临时目录并初始化 git，打印临时目录路径。
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
cp -R "$HERE/project/." "$TMP/"
cd "$TMP"
git init -q
git config user.email demo@example.com
git config user.name demo
git add .
git commit -qm "初始版本"
# 模拟上一个会话留下的未提交改动
sed -i 's/    # 按行取整后再求和/    # 按行取整后再求和（修复部分退款差一分）/' src/billing.py
echo "$TMP"
