# 安装、更新和移除

技能包包含指令、参考资料、模板和可选的 Python 检查脚本。安装技能无需启动服务、提供模型凭据或修改全局 AGENTS.md。使用脚本时请保留各技能的 `scripts/` 目录，并先核对运行环境与脚本来源。联网创建 Issue、PR 或 MR 时仍需用户已有的托管平台权限。离线项目可以使用需求、设计、实现与验收能力。

## 选择安装范围

- 希望在不同仓库复用整套技能，采用 [Codex 插件安装](../README.md)。插件标识为 `workflow@hexyans-workflow`。
- Claude Code 用户可在支持插件的会话中使用 [README 中的一步安装命令](../README.md)，或在终端执行 `claude plugin install workflow --marketplace hexyans/workflow`。使用同一插件标识。参见 [Claude Code 插件说明](https://code.claude.com/docs/en/plugins/manifest-reference)。
- 团队只想在特定仓库使用部分能力，按 [Codex 技能发现规则](https://developers.openai.com/codex/skills/) 将完整技能目录放到项目的 `.agents/skills/`。若该目录受版本控制，提交前先确认是否需要团队共享。
- 其他客户端按其 Agent Skills 目录规则导入。每个 [技能目录](../skills) 都带独立的 `SKILL.md`。可选的 `agents/openai.yaml` 提供展示信息，部分入口还声明允许隐式调用。

避免在同一作用域同时安装插件版和同名副本。项目内已有其他技能时，只添加需要的目录，不覆盖原有文件。插件和单项技能都不会主动替项目生成配置文件。

不确定本机 CLI 是否支持插件时，先执行 `codex plugin marketplace add --help` 和 `codex plugin add --help`。不支持这些命令的客户端仍可按下节复制技能目录。项目的 [CI](../.github/workflows/checks.yml) 使用固定版本的[官方 Codex CLI](https://github.com/openai/codex) 和隔离的临时用户目录，按上述公开标识安装当前代码的本地副本。该检查不需要在个人账号启用插件。

## 在项目内试用整套

先将仓库克隆到独立目录，核对来源和要使用的提交。以下命令适用于 macOS 或 Linux。在目标项目根目录执行，将示例路径改为本机的源码目录。复制前先核对全部名称，遇到冲突就停止。

```sh
(
  set -eu
  source_dir=/path/to/workflow/skills
  target=.agents/skills
  test ! -L .agents
  test ! -L "$target"
  for src in "$source_dir"/workflow-*; do
    test -f "$src/SKILL.md"
    dest="$target/${src##*/}"
    if test -e "$dest" || test -L "$dest"; then
      echo "Already exists: $dest" >&2
      exit 1
    fi
  done
  mkdir -p "$target"
  for src in "$source_dir"/workflow-*; do
    dest="$target/${src##*/}"
    mkdir "$dest"
    cp -R "$src/." "$dest/"
  done
)
```

新会话中试问 `$workflow-specify 只讨论需求。给已有列表加搜索，先列出还需要决定的行为。` 预期只得到问题和已经明确的内容。若没有出现技能，先核对文件路径、宿主支持和同名安装。

## 检查自然语言入口

在 1.2.0 的新会话里试试「先讨论需求，导出规则还没定，筛选后能跨页。不要写代码」。如果没有已有约定，应主动问清导出范围。答复「导出全部筛选结果」后不应再问同一个问题。安装只影响客户端可发现的技能，实际选择取决于客户端和当前上下文。

再用一个预期明确、可安全复现的本地故障试用，例如「空列表点导出就崩了」。检查是否先记录失败，再做最小修复，最后复测。另开会话问「为什么空列表导出会崩？」应只调查。更新前先确认客户端实际加载的插件版本，刷新市场目录本身不代表已经切换版本。

开发、澄清和诊断入口均允许隐式调用。若客户端未选中，可将[项目约定](../skills/workflow-setup/assets/AGENTS.md)中的澄清和故障规则合入项目指令（Codex 用 AGENTS.md，Claude Code 用 CLAUDE.md），保留已有规则。无需常驻进程，安装不会改写这些文件。

## 1.0.0 兼容性记录

| 环境 | 已经验证 | 尚未覆盖 |
| --- | --- | --- |
| Codex CLI 0.179.0 | 临时 HOME 加载市场、安装插件，核对版本及全部技能文件 | 不同桌面客户端的自动选技 |
| Claude Code 2.1.353 | 本地市场与清单校验、隔离安装、启用状态、十个目录逐文件对比 | 登录后的模型调用、组织插件策略 |
| skills 1.11.0 | 指定 Cursor 与 GitHub Copilot 为复制目标，检查项目内 `.agents/skills/` 的完整性 | 两个宿主实际发现、调用或委派技能 |
| GitHub 和 GitLab | 只读抽查[真实 PR](https://github.com/cli/cli/pull/15389) 与[真实 MR](https://gitlab.com/gitlab-org/cli/-/merge_requests/4811) 的字段解析。前者用 gh，后者用连接器返回的 MR 字段 | glab 命令、远端写入、合并列车和审批操作未在示例仓库执行 |

平台样本均已合并。GitLab 响应仍含历史预约标记，快照因此只在评审开放时解释该字段，且不从差异基准推断当前目标提交。未知项仍须补查。[复测命令](../tests/README.md)使用本地副本或合成快照，不需要访问第三方账号。

## 从 1.0.0 升级到 1.0.1

项目偏好和检查点格式保持不变。普通使用只需更新完整技能目录。若有脚本直接调用辅助工具，请同步处理两处接口变化。

- [交付预检](../skills/workflow-deliver/references/checks.md)在 `push` 时新增必填的 `push_target` 对象。若项目要求所有修改都亲审，合并或入队前传入 `user_review_required: true`。原有权限和持久化变更的亲审条件仍有效。
- [检查点清单](../skills/workflow-handoff/references/checkpoints.md)返回 3 时，读取标准输出中的可用任务并提示清单不完整。不要据此新建任务或自动认领。macOS 上使用真实目录拼写保存的旧记录可直接使用。曾用其他大小写拼写保存的旧记录可能无法自动找回，应先用旧版和原拼写只读核对，再按用户许可交接，保留原始文件。

## 从 0.2.0 升级与回退

1. 1.0.0 合并了此前规划的偏好、恢复和并行协作改进。插件标识、十个技能名、默认平衡模式和仅本地交付边界保持不变。没有必需的数据迁移。既有项目无需初始化或生成新文件。
2. 升级前记下来源提交并备份定制规则。更新整套插件或完整的单个技能目录，保留技能内的脚本依赖。新会话先用只读任务确认选择的是正确版本，再复查项目规则、自动合并权限与本机安装设置。
3. 1.x 的[配置约定](../skills/workflow-develop/references/preferences.md)仅包含三个可选字段。不要加入令牌、授权、安装命令或其他未知键。若有同名异构文件，保留原文件，按会话约定工作。检查点使用独立的格式版本 1，不应手工修改版本号来绕过冲突。
4. 回退时停止旧会话的写入，先导出必要的脱敏摘要，再用原先的完整副本替换本次安装。旧版本不会读取新偏好或自动接手检查点，须在对话中重新说明停止点。插件卸载不删除项目改动或本机任务摘要。

## 维护

- Codex 插件市场可用 `codex plugin marketplace upgrade hexyans-workflow` 刷新目录。按客户端提示检查已安装版本。若需要固定来源，在首次添加市场时用 `--ref` 指定已核实的 Git 引用。
- 要撤销用户级安装，先执行 `codex plugin remove workflow@hexyans-workflow`，不再需要该市场时再执行 `codex plugin marketplace remove hexyans-workflow`。
- Claude Code 可用 `claude plugin list` 核对版本，`claude plugin update workflow@hexyans-workflow` 更新，`claude plugin uninstall workflow@hexyans-workflow` 移除。不同安装范围先核对本机命令帮助。
- 手动复制的版本不会自动跟随上游。更新时先比较本地修改，保留自定义规则。移除时只处理本次复制且确认无其他修改的目录。
- 插件或技能的移除不会删除项目文档、任务或历史提交。若要撤销曾由接入技能写入的规则，单独检查项目差异。
