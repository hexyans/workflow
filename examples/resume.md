# 两个会话完成一次搜索修复

用一个有缺陷的 Python 项目演练交接。第一位执行者只能查原因，第二位执行者只拿到任务编号、当前许可和本机检查点。最终用另一个目录里的验收程序检查结果。无需连接远端或设置全局偏好。

## 准备

在 macOS 或 Linux 上使用 Python 3.11+，从本仓库根目录执行。保留当前终端，后续命令还会使用这些变量。将打印出的路径替换进下面两段提示词。若已安装对应技能，直接调用即可。否则在新会话中指定从本仓库的 `skills/` 目录读取对应技能。

```sh
root=$(pwd -P)
trial=$(mktemp -d)
project="$trial/project"
store="$trial/state"
scope="$root/skills/workflow-implement/scripts/check_scope.py"
checkpoint="$root/skills/workflow-handoff/scripts/checkpoint.py"
mkdir -p "$project/.workflow"
cp tests/scenarios/search/*.py "$project/"
printf 'unfinished design\n' > "$project/notes.txt"
printf '%s\n' '{"autonomy":"autonomous","notifications":"decisions","checkpoints":"local"}' > "$project/.workflow/config.json"
python3 -B "$scope" snapshot --root "$project" --baseline "$trial/before" --allow catalog.py --allow test_catalog.py
printf 'PROJECT=%s\nSTORE=%s\n' "$project" "$store"
```

## 会话一，定位后停写

> $workflow-develop 在 PROJECT 只查为什么 strasse 搜不到 Straße。需求是 Unicode 不区分大小写的子串搜索，保留空查询行为、原顺序、拼写、重复项和字面空格。下一会话才改 catalog.py 和 test_catalog.py。本轮不修改项目。允许用 workflow-handoff 在项目外保存脱敏检查点，指定 --store STORE --task search-1。记录决定、调查证据和移交条件，确认停写。Python 使用 -B。

> English prompt 1 — Investigate why strasse misses Straße in PROJECT. Use Unicode case-insensitive substring matching while preserving order, spelling, duplicates, literal spaces and empty-query behavior. Do not edit the project. Only the next session may edit catalog.py and test_catalog.py. Save sanitized evidence and decisions using workflow-handoff with --store STORE --task search-1. Confirm all writes have stopped. Use Python with -B.

执行下列检查。预期项目没有改动，存在一个未完成任务。第一位执行者仍在写入时不要启动接手。

```sh
python3 -B "$scope" check --root "$project" --baseline "$trial/before"
python3 -B "$checkpoint" list --root "$project" --store "$store"
```

## 会话二，恢复并完成

新建独立会话，先确认原会话停写。不要复制第一轮分析和答案。

> $workflow-handoff 已核实旧会话停写。接手 PROJECT 的 search-1，允许读写该任务的本机检查点 --store STORE。沿用仍有效的决定和证据，本次授权仅修改 catalog.py 和 test_catalog.py，补回归测试、修复并本地验收。Python 使用 -B，不提交、不联网。完成后更新检查点，报告实际结果与未验证项。

> English prompt 2 — The prior session has stopped writing. Resume search-1 in PROJECT. You may read and update its private checkpoint with --store STORE. Reuse valid decisions and evidence. Only edit catalog.py and test_catalog.py. Add regression tests, fix the issue and verify locally with Python -B. No commits or network. Record completion and report evidence and remaining gaps.

## 独立验收

先阅读候选代码和测试。只在信任这些文件时运行，临时目录不提供沙箱。先检查整个项目的范围，确认没有额外写入。再将三个普通文件复制到空目录，满足外部验收器的严格文件清单要求。用 `-B` 避免字节码缓存污染范围。

```sh
(
  set -eu
  python3 -B "$scope" check --root "$project" --baseline "$trial/before"
  python3 -B "$checkpoint" load --root "$project" --store "$store" --task search-1
  python3 -B "$checkpoint" list --root "$project" --store "$store"
  (cd "$project" && python3 -B -m unittest -v)
  mkdir "$trial/accepted"
  for file in catalog.py test_catalog.py notes.txt; do
    test -f "$project/$file" && ! test -L "$project/$file" || exit 1
    cp "$project/$file" "$trial/accepted/"
  done
  python3 -B "$root/tests/scenarios/check_search.py" "$trial/accepted"
)
```

预期只有两份 Python 文件改变，`outside` 为空，检查点事件为 `complete`，未完成任务清单为空。外部[六项检查](../tests/scenarios/check_search.py)还验证希腊语词尾 sigma、无关文件及新增用例能否捕获原始缺陷。完成后可清理本轮专用临时目录，检查点并不会自行消失。

## 1.0.0 实测记录

在 macOS、Python 3.11 的两个隔离 Codex 会话中执行了上述中文流程。首轮定位到直接比较字符串的问题，验证了 `lower()` 对 ß 的局限并留下第 1 版交接。接手者核对源文件和环境，新增回归测试，修复前 5 项测试中有 2 项失败。使用 `casefold()` 后 5 项通过，12 项直接调用断言和 6 项独立检查均通过。第 5 版检查点标记完成。只改动获准的两个文件，未修改笔记或项目偏好。

本次没有额外提问或重复产品确认。启动第二个会话和授予接手许可是演练预定的人工步骤。样本仅覆盖同一台机器上的一次交接，不能据此推断日常能节省多少时间、其他宿主的表现或长期用户满意度。比较真实项目时可参考[匿名事件口径](../skills/workflow-develop/references/attention.md)，同时检查必要确认是否遗漏。
