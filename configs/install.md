# 安装

先把本仓库放到本地：

```
git clone https://github.com/lucas-builde/handoff-checkpoint.git
```

只需要 Python 3 和 git，不需要安装其他依赖。

## Claude Code

```
mkdir -p ~/.claude/skills
cp -R handoff-checkpoint ~/.claude/skills/handoff-checkpoint
```

只在某个项目里用的话，放到项目的 `.claude/skills/handoff-checkpoint`。

## Cursor

```
mkdir -p .cursor/skills
cp -R handoff-checkpoint .cursor/skills/handoff-checkpoint
```

如果 Cursor 没有识别到这个 skill，可以在项目规则里加一句：“暂停、换会话或换工具之前，用 handoff-checkpoint 写交接检查点；接手任务时先读 `.handoff/CHECKPOINT.md` 并运行 check。”

## Codex

```
mkdir -p ~/.codex/skills
cp -R handoff-checkpoint ~/.codex/skills/handoff-checkpoint
```

可以在 `AGENTS.md` 里加一句：“交接或接手任务时，按 handoff-checkpoint 的说明处理 `.handoff/CHECKPOINT.md`。”

## Grok Bot

把 `handoff-checkpoint` 文件夹作为 skill 导入或保存到技能库，需要交接时直接引用即可。

## 直接用命令行

```
python3 handoff-checkpoint/scripts/handoff_checkpoint.py init
python3 handoff-checkpoint/scripts/handoff_checkpoint.py stamp
python3 handoff-checkpoint/scripts/handoff_checkpoint.py check
```

## 验证

```
bash handoff-checkpoint/examples/01-good-checkpoint/run.sh    # OK，退出码 0
bash handoff-checkpoint/examples/02-bloated-notes/run.sh      # FAIL，退出码 2
bash handoff-checkpoint/examples/03-stale-checkpoint/run.sh   # 先 STALE，退出码 3，更新后 OK
python3 -m unittest discover -s handoff-checkpoint/tests -v   # 全部通过
```
