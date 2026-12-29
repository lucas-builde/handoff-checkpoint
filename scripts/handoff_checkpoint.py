#!/usr/bin/env python3
"""handoff-checkpoint：给 AI 编程会话写一份小而完整的交接检查点，并核对它是否还能用。

只用 Python 3 标准库和 git，不联网，不调用模型。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

VERSION = "0.1.1"
DEFAULT_FILE = ".handoff/CHECKPOINT.md"
MARK_START = "<!-- handoff-checkpoint:git"
MARK_END = "-->"

# 必备小节：标题 -> 可接受的写法（中英文）
SECTIONS = [
    ("目标", ["目标", "goal"]),
    ("当前进度", ["当前进度", "进度", "progress", "current status", "status"]),
    ("已做决定", ["已做决定", "决定", "decisions", "decisions made"]),
    ("试过但放弃的做法", ["试过但放弃的做法", "失败的尝试", "试过的做法", "failed attempts", "what we tried", "blockers & failed attempts"]),
    ("改动的文件", ["改动的文件", "涉及的文件", "changed files", "files"]),
    ("验证", ["验证", "验证结果", "verification", "tests"]),
    ("下一步", ["下一步", "next steps", "next step", "next best step"]),
]

PLACEHOLDER_RE = re.compile(r"(待填写|待补充|待定|\bTODO\b|\bTBD\b|\{\{[^}]*\}\}|<填写[^>]*>)", re.I)
SPEAKER_RE = re.compile(r"^\s*(?:\*\*)?(user|assistant|human|claude|codex|用户|助手|我)\s*(?:\*\*)?\s*[:：]", re.I)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")

SECRET_PATTERNS = [
    ("OpenAI / Anthropic 风格密钥", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}")),
    ("GitHub 令牌", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("AWS Access Key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Slack 令牌", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")),
    ("私钥", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("写在交接里的密码或令牌", re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|secret|password|passwd|密码|口令)\b\s*[:=：]\s*['\"]?([^\s'\"`]{6,})")),
]
PLACEHOLDER_SECRET_VALUES = re.compile(r"(?i)^(?:\*+|x+|your[_-].*|<.*>|\$\{.*\}|\{\{.*\}\}|example.*|changeme|none|null|待填写)$")

PATH_RE = re.compile(r"`([^\`\s]+/[^\`\s]*|[^\`\s]+\.[A-Za-z0-9]{1,8})`")


def run_git(repo: Path, *args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    return p.returncode, p.stdout


def in_git_repo(repo: Path) -> bool:
    code, out = run_git(repo, "rev-parse", "--is-inside-work-tree")
    return code == 0 and out.strip() == "true"


def git_root(repo: Path) -> Path:
    code, out = run_git(repo, "rev-parse", "--show-toplevel")
    return Path(out.strip()).resolve() if code == 0 and out.strip() else repo.resolve()


def rel_to_root(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return ""


def is_noise(path: str) -> bool:
    """运行测试、编辑器留下的缓存文件，不算代码改动。"""
    parts = path.split("/")
    return (
        "__pycache__" in parts
        or path.endswith((".pyc", ".pyo", ".DS_Store"))
        or ".pytest_cache" in parts
        or ".mypy_cache" in parts
    )


def fingerprint(repo: Path, exclude: str) -> dict:
    """记录当前 git 状态：分支、HEAD、工作区指纹。exclude 是交接文件自身的相对路径。"""
    if not in_git_repo(repo):
        return {"git": "no"}
    root = git_root(repo)
    _, branch = run_git(root, "rev-parse", "--abbrev-ref", "HEAD")
    code, head = run_git(root, "rev-parse", "HEAD")
    head = head.strip() if code == 0 else "NO_HEAD"
    h = hashlib.sha256()
    excludes = [
        ":(exclude).handoff/**",
        ":(exclude)**/__pycache__/**",
        ":(exclude)**/*.pyc",
        ":(exclude)**/*.pyo",
        ":(exclude)**/.pytest_cache/**",
        ":(exclude)**/.mypy_cache/**",
        ":(exclude)**/.DS_Store",
    ]
    if exclude and not exclude.startswith(".handoff/"):
        excludes.append(f":(exclude){exclude}")
    if head == "NO_HEAD":
        code, diff = run_git(root, "diff", "--binary", "--cached", "--", ".", *excludes)
        h.update(diff.encode("utf-8", "replace"))
        code, diff = run_git(root, "diff", "--binary", "--", ".", *excludes)
        h.update(diff.encode("utf-8", "replace"))
    else:
        code, diff = run_git(root, "diff", "--binary", "HEAD", "--", ".", *excludes)
        h.update(diff.encode("utf-8", "replace"))
    code, others = run_git(root, "ls-files", "--others", "--exclude-standard", "-z")
    untracked = sorted(p for p in others.split("\0") if p)
    changed = []
    code, porcelain = run_git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    for entry in porcelain.split("\0"):
        if len(entry) > 3:
            changed.append(entry[3:])
    for p in untracked:
        if p == exclude or p.startswith(".handoff/") or is_noise(p):
            continue
        fp = root / p
        h.update(p.encode())
        try:
            if fp.is_file():
                h.update(fp.read_bytes())
        except OSError:
            pass
    files = sorted({c for c in changed if c != exclude and not c.startswith(".handoff/") and not is_noise(c)})
    return {
        "git": "yes",
        "branch": branch.strip(),
        "head": head,
        "worktree": h.hexdigest()[:16],
        "changed": files,
    }


def render_mark(fp: dict, stamped_at: str) -> str:
    lines = [MARK_START]
    for k in ("git", "branch", "head", "worktree"):
        if k in fp:
            lines.append(f"{k}: {fp[k]}")
    lines.append("stamped_at: " + stamped_at)
    if fp.get("git") == "yes":
        lines.append("changed: " + (", ".join(fp["changed"]) if fp["changed"] else "(无)"))
    lines.append(MARK_END)
    return "\n".join(lines)


def parse_mark(text: str) -> dict | None:
    i = text.find(MARK_START)
    if i < 0:
        return None
    j = text.find(MARK_END, i)
    if j < 0:
        return None
    data = {}
    for line in text[i + len(MARK_START):j].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            data[k.strip()] = v.strip()
    return data


def split_sections(text: str) -> list[tuple[str, str, int]]:
    """返回 (标题, 正文, 标题所在行号)。跳过 git 标记注释。"""
    text = re.sub(re.escape(MARK_START) + r".*?" + re.escape(MARK_END), "", text, flags=re.S)
    out = []
    cur = None
    buf: list[str] = []
    in_code = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else HEADING_RE.match(line)
        if m and len(m.group(1)) >= 2:
            if cur is not None:
                out.append((cur[0], "\n".join(buf).strip(), cur[1]))
            cur = (m.group(2).strip(), n)
            buf = []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out.append((cur[0], "\n".join(buf).strip(), cur[1]))
    return out


def norm_heading(h: str) -> str:
    h = re.sub(r"^[\d.、\s]+", "", h)
    return h.strip().lower()


def find_section(sections, aliases):
    for title, body, line in sections:
        if norm_heading(title) in aliases:
            return title, body, line
    return None


TEMPLATE = """# 交接检查点

{mark}

## 目标

待填写：这次任务要解决什么。

## 当前进度

待填写：已经完成了什么，正在做什么。

## 已做决定

待填写：定下来的做法，以及为什么这样定。没有就写“无”。

## 试过但放弃的做法

待填写：试过什么、结果怎样、为什么放弃。没有就写“无”。

## 改动的文件

待填写：改了哪些文件，各自改了什么。

## 验证

待填写：跑过哪些命令，结果如何。没跑就写“未验证”。

## 下一步

待填写：接手的会话第一件要做的事。
"""


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def cmd_init(args) -> int:
    repo = Path(args.repo)
    target = Path(args.file) if args.file else repo / DEFAULT_FILE
    if target.exists() and not args.force:
        print(f"已存在：{target}。要覆盖请加 --force。")
        return 2
    target.parent.mkdir(parents=True, exist_ok=True)
    root = git_root(repo) if in_git_repo(repo) else repo.resolve()
    fp = fingerprint(repo, rel_to_root(root, target))
    target.write_text(TEMPLATE.format(mark=render_mark(fp, now_iso())), encoding="utf-8")
    print(f"已生成模板：{target}")
    print("模板里的“待填写”需要按实际情况补上，补完后运行 stamp 记录当时的 git 状态，再用 check 核对。")
    if fp.get("git") == "no":
        print("注意：这里不是 git 仓库，之后 check 无法判断交接是否过期。")
    return 0


def cmd_stamp(args) -> int:
    repo = Path(args.repo)
    target = Path(args.file) if args.file else repo / DEFAULT_FILE
    if not target.is_file():
        print(f"找不到交接文件：{target}")
        return 2
    text = target.read_text(encoding="utf-8")
    root = git_root(repo) if in_git_repo(repo) else repo.resolve()
    fp = fingerprint(repo, rel_to_root(root, target))
    mark = render_mark(fp, now_iso())
    i = text.find(MARK_START)
    if i >= 0 and text.find(MARK_END, i) >= 0:
        j = text.find(MARK_END, i) + len(MARK_END)
        text = text[:i] + mark + text[j:]
    else:
        lines = text.splitlines()
        if lines and lines[0].startswith("# "):
            text = lines[0] + "\n\n" + mark + "\n" + "\n".join(lines[1:]) + ("\n" if text.endswith("\n") else "")
        else:
            text = mark + "\n\n" + text
    target.write_text(text, encoding="utf-8")
    print(f"已记录 git 状态：{target}")
    if fp.get("git") == "yes":
        print(f"  分支 {fp['branch']}，HEAD {fp['head'][:10]}，工作区指纹 {fp['worktree']}")
        print("  当时有改动的文件：" + (", ".join(fp["changed"]) if fp["changed"] else "(无)"))
    else:
        print("  这里不是 git 仓库，只记录了时间。")
    return 0


def check(repo: Path, target: Path, max_lines: int, max_chars: int) -> dict:
    findings: list[dict] = []

    def add(level, code, msg, line=None):
        findings.append({"level": level, "code": code, "message": msg, "line": line})

    if not target.is_file():
        add("FAIL", "NO_FILE", f"找不到交接文件：{target}")
        return {"result": "FAIL", "findings": findings, "stats": {}}
    text = target.read_text(encoding="utf-8")
    lines = text.splitlines()
    stats = {"lines": len(lines), "chars": len(text)}

    sections = split_sections(text)
    for name, aliases in SECTIONS:
        hit = find_section(sections, [a.lower() for a in aliases])
        if hit is None:
            add("FAIL", "MISSING_SECTION", f"缺少必备小节「{name}」")
            continue
        title, body, line = hit
        if not body:
            add("FAIL", "EMPTY_SECTION", f"小节「{name}」是空的", line)
        elif PLACEHOLDER_RE.search(body):
            add("FAIL", "PLACEHOLDER", f"小节「{name}」还留着模板占位文字", line)

    # 对话原文
    speakers = [n for n, l in enumerate(lines, 1) if SPEAKER_RE.match(l)]
    if len(speakers) >= 6:
        add("FAIL", "TRANSCRIPT", f"看起来贴进了 {len(speakers)} 行对话原文，交接应该只留结论", speakers[0])
    elif len(speakers) >= 3:
        add("WARN", "TRANSCRIPT", f"有 {len(speakers)} 行像对话原文，建议改写成结论", speakers[0])

    # 体积
    if len(lines) > max_lines or len(text) > max_chars:
        add("WARN", "TOO_LONG", f"交接有 {len(lines)} 行、{len(text)} 字符，超过上限 {max_lines} 行 / {max_chars} 字符，建议压缩")
    long_lines = [n for n, l in enumerate(lines, 1) if len(l) > 400]
    if long_lines:
        add("WARN", "LONG_LINE", f"有 {len(long_lines)} 行超过 400 字符，可能贴了日志或大段输出", long_lines[0])

    # 密钥
    for n, l in enumerate(lines, 1):
        for label, pat in SECRET_PATTERNS:
            m = pat.search(l)
            if not m:
                continue
            if m.groups() and m.group(1) and PLACEHOLDER_SECRET_VALUES.match(m.group(1).rstrip(".,;:!?，。；：！？、）)")):
                continue
            add("FAIL", "SECRET", f"疑似{label}，交接文件不要写密钥", n)
            break

    # 提到的文件是否还在
    root = git_root(repo) if in_git_repo(repo) else repo.resolve()
    files_sec = find_section(sections, [a.lower() for a in SECTIONS[4][1]])
    if files_sec:
        missing = []
        for p in PATH_RE.findall(files_sec[1]):
            p2 = p.split(":")[0].strip()
            if p2.startswith(("http://", "https://")) or any(ch in p2 for ch in "*<>{}$ "):
                continue
            if not (root / p2).exists() and not (repo / p2).exists():
                missing.append(p2)
        if missing:
            add("WARN", "MISSING_FILE", "「改动的文件」里提到的路径现在不存在：" + "、".join(sorted(set(missing))[:8]), files_sec[2])

    # git 状态
    mark = parse_mark(text)
    stale_reasons = []
    if mark is None:
        add("WARN", "NO_STAMP", "没有 git 状态记录，无法判断交接是否过期。写完后运行 stamp。")
    elif mark.get("git") == "no" or not in_git_repo(repo):
        add("WARN", "NO_GIT", "不是 git 仓库，无法判断交接是否过期。")
    else:
        fp = fingerprint(repo, rel_to_root(root, target))
        if mark.get("branch") and fp.get("branch") != mark.get("branch"):
            stale_reasons.append(f"分支从 {mark.get('branch')} 变成了 {fp.get('branch')}")
        if mark.get("head") and fp.get("head") != mark.get("head"):
            stale_reasons.append(f"HEAD 从 {mark.get('head', '')[:10]} 变成了 {fp.get('head', '')[:10]}")
        if mark.get("worktree") and fp.get("worktree") != mark.get("worktree"):
            before = set() if mark.get("changed") in (None, "(无)") else {x.strip() for x in mark["changed"].split(",")}
            after = set(fp["changed"])
            new = sorted(after - before)
            gone = sorted(before - after)
            detail = "记录之后工作区又有改动"
            if new:
                detail += "，新增改动：" + "、".join(new[:8])
            if gone:
                detail += "，不再有改动：" + "、".join(gone[:8])
            if not new and not gone:
                same = sorted(after & before)
                detail += "，这些文件的内容又变了：" + "、".join(same[:8]) if same else ""
            stale_reasons.append(detail)
        stats["stamped_at"] = mark.get("stamped_at", "")
        stats["changed_now"] = fp["changed"]

    levels = {f["level"] for f in findings}
    if "FAIL" in levels:
        result = "FAIL"
    elif stale_reasons:
        result = "STALE"
    elif "WARN" in levels:
        result = "WARN"
    else:
        result = "OK"
    return {"result": result, "findings": findings, "stale_reasons": stale_reasons, "stats": stats}


EXIT = {"OK": 0, "WARN": 1, "FAIL": 2, "STALE": 3}
LABEL = {
    "OK": "OK（退出码 0）：交接完整，且和当前代码状态一致，可以直接交给下一个会话",
    "WARN": "WARN（退出码 1）：交接能用，但有需要看一眼的问题",
    "FAIL": "FAIL（退出码 2）：交接不完整或含有不该写的内容，先补好再交接",
    "STALE": "STALE（退出码 3）：交接写完之后代码又变了，先按当前代码更新交接",
}
LEVEL_CN = {"FAIL": "不合格", "WARN": "提醒"}


def cmd_check(args) -> int:
    repo = Path(args.repo)
    target = Path(args.file) if args.file else repo / DEFAULT_FILE
    res = check(repo, target, args.max_lines, args.max_chars)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return EXIT[res["result"]]
    st = res["stats"]
    print(f"handoff-checkpoint v{VERSION}  交接文件：{target}")
    if st:
        print(f"体积：{st['lines']} 行，{st['chars']} 字符" + (f"，记录时间 {st['stamped_at']}" if st.get("stamped_at") else ""))
    print()
    idx = 0
    for f in res["findings"]:
        idx += 1
        loc = f" （第 {f['line']} 行）" if f.get("line") else ""
        print(f" {idx}. [{LEVEL_CN[f['level']]}] {f['code']}  {f['message']}{loc}")
    for r in res.get("stale_reasons", []):
        idx += 1
        print(f" {idx}. [过期] STALE  {r}")
    if idx == 0:
        print("  没有发现问题。")
    print()
    print("结论：" + LABEL[res["result"]])
    return EXIT[res["result"]]


def cmd_resume(args) -> int:
    repo = Path(args.repo)
    target = Path(args.file) if args.file else repo / DEFAULT_FILE
    try:
        shown = target.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        shown = str(target)
    script = Path(__file__).resolve()
    print(f"请先阅读 {shown}，了解目标、进度、已做决定、试过但放弃的做法和下一步。")
    print(f"然后运行：python3 {script} check {shown}")
    print("如果结论是 STALE，先用 git status 和 git diff 对照当前代码，更新交接内容并重新 stamp，再继续。")
    print("如果结论是 FAIL，先补齐缺失的小节。不要重新翻整个项目来猜之前做到哪一步。")
    print("「试过但放弃的做法」里写过的路，除非有新理由，不要再走一遍。")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="handoff_checkpoint.py", description="AI 编程会话的交接检查点：生成、记录 git 状态、核对、生成接手提示。")
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("file", nargs="?", help=f"交接文件路径，默认 <repo>/{DEFAULT_FILE}")
        sp.add_argument("--repo", default=".", help="项目目录，默认当前目录")

    sp = sub.add_parser("init", help="生成交接模板，并记录当前 git 状态")
    common(sp)
    sp.add_argument("--force", action="store_true", help="覆盖已有文件")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("stamp", help="把当前 git 状态写进交接文件")
    common(sp)
    sp.set_defaults(func=cmd_stamp)

    sp = sub.add_parser("check", help="核对交接是否完整、是否过期")
    common(sp)
    sp.add_argument("--json", action="store_true", help="输出 JSON")
    sp.add_argument("--max-lines", type=int, default=120, help="行数上限，默认 120")
    sp.add_argument("--max-chars", type=int, default=8000, help="字符数上限，默认 8000")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("resume", help="打印给接手会话的一段提示")
    common(sp)
    sp.set_defaults(func=cmd_resume)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
