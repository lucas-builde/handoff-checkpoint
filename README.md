# handoff-checkpoint

给 AI 编程会话用的交接检查点。换新会话、换工具、上下文快满或者额度快用完时，把“做到哪了、为什么这么做、哪些路走不通”写成一份小文件 `.handoff/CHECKPOINT.md`，再用 git 状态核对这份交接有没有过期。

适用于 Claude Code、Cursor、Codex、Grok Bot。只用 Python 3 标准库和 git，不联网，不调用模型。

## 为什么做这个

用 AI 写代码，经常做到一半就得换地方：上下文满了要新开会话，额度用完了要换另一个工具，或者今天先停、明天再接着做。新会话不知道之前试过什么，于是重新翻项目、重新问一遍，甚至把已经证明走不通的做法再试一次。

另一种常见做法是让助手每次对话都去更新一大堆笔记。r/cursor 上有人这样做了 6 个月，笔记涨到 4.3GB，每天还在消耗额度，而他自己从来不看（[原帖](https://www.reddit.com/r/cursor/comments/1yuskh5/i_hooked_an_obsidian_second_brain_to_cursor_for_6/)，抓取时 31 赞 / 39 评论）。

handoff-checkpoint 只在需要交接的时候用一次，写一份小文件，并且检查两件事：

- **交接全不全**：7 个小节是否都写了，尤其是“试过但放弃的做法”；有没有把对话原文整段贴进去；有没有写进密钥。
- **交接旧没旧**：写交接时会记下当时的分支、HEAD 和工作区指纹。之后代码又改了、提交了或者换了分支，检查时会报 STALE，提醒接手的一方先对照当前代码。

## 1 分钟上手

```bash
git clone https://github.com/lucas-builde/handoff-checkpoint.git
cd your-project

# 1. 生成模板（已存在时不会覆盖）
python3 /path/to/handoff-checkpoint/scripts/handoff_checkpoint.py init

# 2. 按实际情况填写 .handoff/CHECKPOINT.md 的 7 个小节

# 3. 写完后记录当时的 git 状态
python3 /path/to/handoff-checkpoint/scripts/handoff_checkpoint.py stamp

# 4. 核对
python3 /path/to/handoff-checkpoint/scripts/handoff_checkpoint.py check
```

接手的会话先读 `.handoff/CHECKPOINT.md`，再运行 `check`。需要一段给接手会话的提示时，运行 `resume`。

## 交接文件写什么

| 小节 | 写什么 |
| --- | --- |
| 目标 | 这次任务要解决什么 |
| 当前进度 | 已经完成什么，正在做什么 |
| 已做决定 | 定下来的做法和原因 |
| 试过但放弃的做法 | 试过什么、结果怎样、为什么放弃。没有就写“无” |
| 改动的文件 | 改了哪些文件，各自改了什么 |
| 验证 | 跑过哪些命令、结果如何。没跑就写“未验证” |
| 下一步 | 接手的会话第一件要做的事 |

小节标题也可以用英文，比如 `## Goal`、`## Failed attempts`、`## Next steps`。

## 结论和退出码

| 结论 | 退出码 | 含义 |
| --- | --- | --- |
| `OK` | 0 | 小节齐全，记录之后代码没有变 |
| `WARN` | 1 | 能用，但有提醒：没记录 git 状态、太长、提到的文件不存在、不是 git 仓库 |
| `FAIL` | 2 | 缺小节、留着“待填写”这类占位文字、贴了对话原文或写了密钥 |
| `STALE` | 3 | 记录之后代码又变了：改了文件、提交了或换了分支 |

同时有 FAIL 和 STALE 时，结论是 FAIL，过期原因也会一起列出来。

## 真实运行结果

下面的输出都来自 `examples/` 里的脚本实际运行。示例项目是为演示做的小项目，场景是“部分退款金额差一分钱”。每次运行都会新建临时 git 仓库，所以输出里的 HEAD 哈希每次都不一样。

### 交接完整，代码没再变：OK

交接文件见 [examples/01-good-checkpoint/CHECKPOINT.md](examples/01-good-checkpoint/CHECKPOINT.md)。

```text
$ python3 scripts/handoff_checkpoint.py stamp .handoff/CHECKPOINT.md
已记录 git 状态：.handoff/CHECKPOINT.md
  分支 master，HEAD 480efe6cf9，工作区指纹 358c5fd9b71dffe9
  当时有改动的文件：src/billing.py

$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md
handoff-checkpoint v0.1.0  交接文件：.handoff/CHECKPOINT.md
体积：40 行，591 字符，记录时间 2026-12-28T10:58:09+08:00

  没有发现问题。

结论：OK（退出码 0）：交接完整，且和当前代码状态一致，可以直接交给下一个会话
退出码：0

$ python3 scripts/handoff_checkpoint.py resume .handoff/CHECKPOINT.md
请先阅读 .handoff/CHECKPOINT.md，了解目标、进度、已做决定、试过但放弃的做法和下一步。
然后运行：python3 /workspace/open-source-skills/handoff-checkpoint/scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md
如果结论是 STALE，先用 git status 和 git diff 对照当前代码，更新交接内容并重新 stamp，再继续。
如果结论是 FAIL，先补齐缺失的小节。不要重新翻整个项目来猜之前做到哪一步。
「试过但放弃的做法」里写过的路，除非有新理由，不要再走一遍。
```

### 漏了失败做法、贴了对话、写了密钥：FAIL

交接文件见 [examples/02-bloated-notes/NOTES.md](examples/02-bloated-notes/NOTES.md)。里面的 `api_key` 是演示用的假值。

```text
$ python3 scripts/handoff_checkpoint.py stamp .handoff/CHECKPOINT.md
已记录 git 状态：.handoff/CHECKPOINT.md
  分支 master，HEAD 480efe6cf9，工作区指纹 358c5fd9b71dffe9
  当时有改动的文件：src/billing.py

$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md
handoff-checkpoint v0.1.0  交接文件：.handoff/CHECKPOINT.md
体积：46 行，490 字符，记录时间 2026-12-28T10:58:09+08:00

 1. [不合格] MISSING_SECTION  缺少必备小节「试过但放弃的做法」
 2. [不合格] TRANSCRIPT  看起来贴进了 9 行对话原文，交接应该只留结论 （第 20 行）
 3. [不合格] SECRET  疑似写在交接里的密码或令牌，交接文件不要写密钥 （第 46 行）

结论：FAIL（退出码 2）：交接不完整或含有不该写的内容，先补好再交接
退出码：2
```

### 交接之后代码又改了：STALE，更新后回到 OK

```text
$ git status --short
 M src/billing.py
?? .handoff/
?? tests/test_partial_refund.py

$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md
handoff-checkpoint v0.1.0  交接文件：.handoff/CHECKPOINT.md
体积：38 行，517 字符，记录时间 2026-12-28T10:58:10+08:00

 1. [过期] STALE  记录之后工作区又有改动，新增改动：tests/test_partial_refund.py

结论：STALE（退出码 3）：交接写完之后代码又变了，先按当前代码更新交接
退出码：3

# 按当前代码更新交接：补上新测试的情况，再重新记录 git 状态
$ python3 -m unittest discover -s tests 2>&1 | tail -n 3
Ran 3 tests in 0.000s

OK

$ cat .handoff/CHECKPOINT.md
# 交接检查点

<!-- handoff-checkpoint:git
git: yes
branch: master
head: 480efe6cf943612a066c2692712e9a2ca01b3c27
worktree: 358c5fd9b71dffe9
stamped_at: 2026-12-28T10:58:10+08:00
changed: src/billing.py
-->

## 目标

修复部分退款金额差一分钱的问题：两件商品分别退款时，退款合计和发票总额对不上。

## 当前进度

已改回按行取整，并补了两件商品分别退款的测试，改动还没提交。

## 已做决定

- 每行先取整到分，再求和。

## 试过但放弃的做法

- 对发票总额整体取整：部分退款会少一分钱，已撤回，不要再试。

## 改动的文件

- `src/billing.py`：`invoice_total` 改回按行取整。
- `tests/test_partial_refund.py`：新增两件商品分别退款的测试。

## 验证

- `python3 -m unittest discover -s tests`：补了 `tests/test_partial_refund.py`，共 3 个测试通过。

## 下一步

检查 `tests/test_partial_refund.py`，确认后提交。
$ python3 scripts/handoff_checkpoint.py stamp .handoff/CHECKPOINT.md
已记录 git 状态：.handoff/CHECKPOINT.md
  分支 master，HEAD 480efe6cf9，工作区指纹 354adc602de9c0e1
  当时有改动的文件：src/billing.py, tests/test_partial_refund.py
$ python3 scripts/handoff_checkpoint.py check .handoff/CHECKPOINT.md
handoff-checkpoint v0.1.0  交接文件：.handoff/CHECKPOINT.md
体积：39 行，638 字符，记录时间 2026-12-28T10:58:10+08:00

  没有发现问题。

结论：OK（退出码 0）：交接完整，且和当前代码状态一致，可以直接交给下一个会话
退出码：0
```

完整输出见各示例目录下的 `output.txt`。

## 安装到 AI 工具

见 [configs/install.md](configs/install.md)。作为 Skill 使用时，助手会按 [SKILL.md](SKILL.md) 在交接和接手时写检查点、做核对。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 目录结构

```text
handoff-checkpoint/
├── SKILL.md
├── README.md
├── LICENSE
├── NOTICE.md
├── configs/install.md
├── scripts/handoff_checkpoint.py
├── tests/test_handoff_checkpoint.py
└── examples/
    ├── project/              演示用的小项目
    ├── setup_demo_repo.sh    把演示项目复制成临时 git 仓库
    ├── 01-good-checkpoint/
    ├── 02-bloated-notes/
    └── 03-stale-checkpoint/
```

## 注意

- 它只检查交接文件的结构和它与 git 状态是否一致，不判断交接里写的结论对不对。
- 工作区指纹看的是已跟踪文件相对 HEAD 的差异和未跟踪文件的内容。`__pycache__`、`.pyc` 这类缓存不算改动。
- 不是 git 仓库时，只能检查结构，会给出 WARN。
- `.handoff/` 不需要提交的话，可以把它加进项目的 `.gitignore`。

## 致谢

本项目的代码和文档均为全新编写，没有复制下列项目的代码。它们在“AI 编程会话交接 / 跨会话续接”这个方向上给了本项目设计参考，特此致谢：

- [WeirdSky924/agent-handoff-skill](https://github.com/WeirdSky924/agent-handoff-skill)（MIT）
- [REMvisual/claude-handoff](https://github.com/REMvisual/claude-handoff)（MIT）
- [oldskultxo/aictx](https://github.com/oldskultxo/aictx)（MIT）
- [Adamchanadam/agent-handoff-kit](https://github.com/Adamchanadam/agent-handoff-kit)（MIT）
- [r1shul/project-context-handoff-skill](https://github.com/r1shul/project-context-handoff-skill)（MIT）
- [alexknowshtml/claude-auto-handoff](https://github.com/alexknowshtml/claude-auto-handoff)（MIT）
- [ggboss/codex-context-handoff-skill](https://github.com/ggboss/codex-context-handoff-skill)（MIT）

各项目的原版权声明见 [NOTICE.md](NOTICE.md)。

## 许可证

[MIT](LICENSE) © 2026 lucas-builde
