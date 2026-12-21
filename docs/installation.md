# 安装、更新和移除

技能包包含指令、参考资料、模板和可选的 Python 检查脚本。安装技能无需启动服务、提供模型凭据或修改全局 AGENTS.md。使用脚本时请保留各技能的 `scripts/` 目录，并先核对运行环境与脚本来源。联网创建 Issue、PR 或 MR 时仍需用户已有的托管平台权限。离线项目可以使用需求、设计、实现与验收能力。

## 选择安装范围

- 希望在不同仓库复用整套技能，采用 [Codex 插件安装](../README.md)。插件标识为 `workflow@hexyans-workflow`。
- 团队只想在特定仓库使用部分能力，按 [Codex 技能发现规则](https://developers.openai.com/codex/skills/) 将完整技能目录放到项目的 `.agents/skills/`。若该目录受版本控制，提交前先确认是否需要团队共享。
- 其他客户端按其 Agent Skills 目录规则导入。每个 [技能目录](../skills) 都带独立的 `SKILL.md`。可选的 `agents/openai.yaml` 只提供展示信息。

避免在同一作用域同时安装插件版和同名副本。项目内已有其他技能时，只添加需要的目录，不覆盖原有文件。插件和单项技能都不会主动替项目生成配置文件。

不确定本机 CLI 是否支持插件时，先执行 `codex plugin marketplace add --help` 和 `codex plugin add --help`。不支持这些命令的客户端仍可按下节复制技能目录。项目的 [CI](../.github/workflows/checks.yml) 使用固定版本的[官方 Codex CLI](https://github.com/openai/codex) 和隔离的临时用户目录，按上述公开标识安装当前代码的本地副本。该检查不需要在个人账号启用插件。

## 在项目内试用整套

先将仓库克隆到独立目录，核对来源和要使用的提交。以下命令适用于 macOS 或 Linux。在目标项目根目录执行，将示例路径改为本机的源码目录。复制前先核对全部名称，遇到冲突就停止。

```sh
(
  set -eu
  source_dir=/path/to/workflow/skills
  target=.agents/skills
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

## 维护

- 插件市场可用 `codex plugin marketplace upgrade hexyans-workflow` 刷新目录。按客户端提示检查已安装版本。若需要固定来源，在首次添加市场时用 `--ref` 指定已核实的 Git 引用。
- 要撤销用户级安装，先执行 `codex plugin remove workflow@hexyans-workflow`，不再需要该市场时再执行 `codex plugin marketplace remove hexyans-workflow`。
- 手动复制的版本不会自动跟随上游。更新时先比较本地修改，保留自定义规则。移除时只处理本次复制且确认无其他修改的目录。
- 插件或技能的移除不会删除项目文档、任务或历史提交。若要撤销曾由接入技能写入的规则，单独检查项目差异。
