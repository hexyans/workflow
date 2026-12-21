# Workflow

[![检查技能包](https://github.com/hexyans/workflow/actions/workflows/checks.yml/badge.svg)](https://github.com/hexyans/workflow/actions/workflows/checks.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**把需求说清一次，让开发代理按验收标准推进。** Workflow 提供 10 个可组合的 [Agent Skills](https://agentskills.io/specification)，覆盖需求讨论、技术设计、小步实现、验证、交付和跨会话接手。

日常只需记住一个入口。比如在已有项目里输入下面这段话。

```text
$workflow-develop 给书签列表增加标题搜索。输入时过滤，清空恢复原顺序。
只改本地。保留原有排序，不修改公共组件。
```

代理先核对现有搜索约定。若大小写会影响验收且项目没有约定，它会先问你。需求明确后，代理自行定位实现、补测试、检查实际结果，并报告还有哪些场景没验证。只改本地时，它不会推送代码或创建远端任务。

## 安装

选择一种方式即可。无需修改全局 AGENTS.md，也不依赖其他技能包。

### Codex 插件

支持插件的 Codex CLI 可以直接从这个仓库安装整套技能。以下命令会修改当前用户的 Codex 配置。

```sh
codex plugin marketplace add hexyans/workflow
codex plugin add workflow@hexyans-workflow
```

在新会话里输入 `$` 搜索 `workflow-develop`，按客户端提示选择技能。若列表未刷新，重启客户端。参见 [Codex 插件文档](https://developers.openai.com/plugins/build/plugins)。

### 只在一个项目使用

在目标项目根目录执行。以下例子只复制需求澄清技能，目标已存在时停止。安装其他技能时替换 skill 的值，或把整个 [skills](skills) 目录下的各个技能文件夹分别复制到目标项目的 `.agents/skills/`。保留每个技能内的模板、参考文件和辅助脚本。

```sh
(
  set -eu
  skill=workflow-specify
  src=$(mktemp -d)
  git clone --depth 1 https://github.com/hexyans/workflow.git "$src/workflow"
  test -f "$src/workflow/skills/$skill/SKILL.md"
  mkdir -p .agents/skills
  mkdir ".agents/skills/$skill"
  cp -R "$src/workflow/skills/$skill/." ".agents/skills/$skill/"
)
```

其他兼容 Agent Skills 的客户端可按各自的发现目录导入。调用语法、自动选择、子代理和工具权限取决于宿主。[安装、更新和移除](docs/installation.md)

## 选择起点

| 你想做的事 | 技能 | 到哪里停 |
| --- | --- | --- |
| 让代理负责整项任务 | [workflow-develop](skills/workflow-develop/SKILL.md) | 用户指定的交付边界，默认本地验证 |
| 先聊清楚，暂不写代码 | [workflow-specify](skills/workflow-specify/SKILL.md) | 每条需求都可客观验收 |
| 选择技术方案 | [workflow-design](skills/workflow-design/SKILL.md) | 模块、接口、数据和风险说明 |
| 拆成能逐步检查的小任务 | [workflow-plan](skills/workflow-plan/SKILL.md) | 计划、依赖和验证方法 |
| 按已定计划修改 | [workflow-implement](skills/workflow-implement/SKILL.md) | 本地差异与回归结果 |
| 搞清楚为什么出错 | [workflow-diagnose](skills/workflow-diagnose/SKILL.md) | 默认只读，列出证据和未决假设 |
| 检查是否真的做到了 | [workflow-verify](skills/workflow-verify/SKILL.md) | 逐项验收和审查结论 |
| 跟进 PR、MR 或合并 | [workflow-deliver](skills/workflow-deliver/SKILL.md) | 获授权的远端阶段 |
| 为项目补齐规则与文档 | [workflow-setup](skills/workflow-setup/SKILL.md) | 保留现有资料，按需补缺 |
| 换会话、暂停、接手 | [workflow-handoff](skills/workflow-handoff/SKILL.md) | 进度快照或恢复到原有停止点 |

## 0.2.0 的变化

- “先定位再修复”和“只看原因”走不同路径。已批准的修改在原范围内跨阶段复用，需求变化时只重新确认受影响的部分。
- [范围检查](skills/workflow-implement/SKILL.md)可以在改动前后比对文件、Git 暂存区和 HEAD 树，发现范围外变化。它不区分作者，也不会回滚文件。
- [交付预检](skills/workflow-deliver/references/checks.md)核对当前操作、授权、预约合并、队列和审查证据。例如用户只要求修到就绪，而推送会触发预约合并时，应先停下。
- [决策评测](evals/README.md)覆盖 24 个模拟情境。CI 检查已记录的决策是否仍对应当前技能，并在临时环境安装插件。

两项辅助检查可选用 Python 标准库运行。没有 Python 仍可按技能中的步骤核对。详见[使用与限制](docs/workflow.md)。

## 三条值得先知道的规则

1. **可以只做一个阶段。** 说“先不要写代码”，就停在讨论或指定文档。小修改无需先写完整规格。连续两轮修复无进展，先停止试改并收集证据。
2. **自主程度与权限分开。** 默认平衡模式、仅本地、不自动合并、不安装。可以为熟悉的项目启用按条件合并。修改公共组件或扩大约定范围前先确认。权限和持久化写入逻辑的变更默认须用户亲自审查。
3. **完成要有证据。** 逐项区分通过、失败和未验证。合并还需要独立审查、当前版本的必需检查和平台要求的批准。无法核实时停下说明阻塞。

这些规则由加载技能的代理执行。技能自身不会常驻后台、拦截 Git 命令或修改仓库保护。需要强制执行的约束应同时配置在 CI 和托管平台。

[配置和协作方式](docs/workflow.md) · [完整示例](examples/bookmarks.md) · [行为测试与贡献](tests/README.md) · [MIT 许可证](LICENSE)
