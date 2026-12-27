# <img src="site/workflow.png" width="36" height="36" align="absmiddle" alt=""> Workflow

[官网](https://workflow.hexyans.com/) · [English](README.en.md) · [安装与升级](docs/installation.md) · [跨会话实测](examples/resume.md)

[![检查技能包](https://github.com/hexyans/workflow/actions/workflows/checks.yml/badge.svg)](https://github.com/hexyans/workflow/actions/workflows/checks.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**把需求说清一次，让开发代理按验收标准推进。** Workflow 提供 10 个可组合的 [Agent Skills](https://agentskills.io/specification)，覆盖需求讨论、技术设计、小步实现、验证、交付和跨会话接手。

## 哪些问题会问你

从 1.2.0 起，代理会先查已有约定，自行处理技术细节。产品行为或验收标准不明确时，即使只改一行也会主动问你。无需另开一种模式。

> 你说「给订单加导出」。项目已定导出字段和格式，但没有规定导出范围。
>
> 代理问「筛选出 80 条订单，当前页显示 20 条。导出文件应包含这 20 条，还是全部 80 条？」

你答过的内容会沿用。同一轮能决定的问题一起问，后续选择取决于前一个答案时才分轮聊。要求明确就直接按授权做，测试工具、数据结构等由代理选择。[查看分级规则和更多例子](docs/workflow.md)

## 直接描述故障

启用插件并打开项目后，可以直接说「清空搜索后，书签的顺序全乱了」。客户端自动选中技能后，代理会自行复现、确认原因。预期明确时，在允许的本地范围做最小修复，再按原步骤和正常场景复测。如果恢复原序和按时间排序都有可能，查不到约定时会带着复现结果问你。

只想了解原因就问「为什么清空后顺序乱了？」或说「只复现，先不改」。两种说法都不会启动修改。推送、合并仍需单独授权。

自动选择取决于客户端。未触发时可用下面的显式入口，或把[项目约定](skills/workflow-setup/assets/AGENTS.md)中的澄清和故障处理规则合入项目已有指令。

```text
$workflow-develop 给书签列表增加标题搜索。输入时过滤，清空恢复原顺序。
只改本地。保留原有排序，不修改公共组件。
```

代理先核对现有搜索约定。若大小写会影响验收且项目没有约定，它会先问你。需求明确后，代理自行定位实现、补测试、检查实际结果，并报告还有哪些场景没验证。只改本地时，它不会推送代码或创建远端任务。

希望尽量少被打断时，可以加一句“常规步骤自行处理，只在需要我决定、有风险和最终交付时联系我”。这次偏好只影响本轮沟通。更多长期选项见[项目设置](docs/workflow.md)。

## 安装

选择一种方式即可。无需修改全局 AGENTS.md，也不依赖其他技能包。

### Codex 插件

支持插件的 Codex CLI 可以直接从这个仓库安装整套技能。以下命令会修改当前用户的 Codex 配置。

```sh
codex plugin marketplace add hexyans/workflow
codex plugin add workflow@hexyans-workflow
```

在新会话里输入 `$` 搜索 `workflow-develop`，按客户端提示选择技能。若列表未刷新，重启客户端。参见 [Codex 插件文档](https://developers.openai.com/plugins/build/plugins)。

### Claude Code 插件

在支持此命令的 Claude Code 会话中安装，然后用 `/workflow:workflow-develop` 开始。首次安装会添加用户级插件市场。

```text
/plugin install workflow --marketplace hexyans/workflow
```

### 只在一个项目使用

在目标项目根目录执行。以下例子只复制需求澄清技能，目标已存在时停止。安装其他技能时替换 skill 的值，或把整个 [skills](skills) 目录下的各个技能文件夹分别复制到目标项目的 `.agents/skills/`。保留每个技能内的模板、参考文件和辅助脚本。

```sh
(
  set -eu
  skill=workflow-specify
  src=$(mktemp -d)
  git clone --depth 1 https://github.com/hexyans/workflow.git "$src/workflow"
  test -f "$src/workflow/skills/$skill/SKILL.md"
  test ! -L .agents
  test ! -L .agents/skills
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

## 1.0.1 修复

- [交付预检](skills/workflow-deliver/references/checks.md)要求推送目标与获准的任务分支一致，拦截直推默认分支、评审目标和受保护分支。缺少目标信息时暂停。普通改动的旧通过记录不会单独触发再次亲审，明确拒绝、敏感变更和项目亲审要求仍然有效。
- [任务恢复](skills/workflow-handoff/references/checkpoints.md)在 macOS 上按实际目录拼写识别项目。个别记录内容损坏时仍能列出正常任务，并明确标注清单不完整。升级时请核对[脚本接口变化](docs/installation.md)。

## 1.0 系列功能

- [减少打扰](skills/workflow-develop/references/preferences.md)。按任务选择自主程度和通知频率。只对失效的决定或证据重新确认。[注意力评估](skills/workflow-develop/references/attention.md)能区分必要介入、重复提问、重复调查和漏停。
- [换会话继续](skills/workflow-handoff/references/checkpoints.md)。默认只在会话内维护摘要。经授权可在项目外保存私有明文检查点。接手时核对现场和写入归属，旧记录不会恢复授权。
- [多任务协作](skills/workflow-plan/references/parallel.md)。先检查依赖、路径、共享资源与名额，再建议可并行的任务。失联执行者的写入范围保持占用，直到确认停写。
- [交付核验](skills/workflow-deliver/references/remote.md)。从 GitHub PR 或 GitLab MR 读取最少事实。队列、批准或版本未知时先补证据，再决定能否交付。
- [验证与分发](tests/README.md)。同一套技能支持两种插件格式和单独复制。提供 80 个[决策场景](evals/README.md)，以及从定位到回归的[双会话练习](examples/resume.md)。

无需常驻服务或专用 CLI。可选脚本使用 Python 3.11+ 标准库，路径和私有状态检查面向 macOS、Linux。没有脚本时按技能说明核对，在对话中交接。具体覆盖范围见[兼容性和升级说明](docs/installation.md)。

## 三条值得先知道的规则

1. **可以只做一个阶段。** 说“先不要写代码”，就停在讨论或指定文档。小修改无需先写完整规格。连续两轮修复无进展，先停止试改并收集证据。
2. **自主程度与权限分开。** 默认平衡模式、仅本地、不自动合并、不安装。可以为熟悉的项目启用按条件合并。修改公共组件或扩大约定范围前先确认。权限和持久化写入逻辑的变更默认须用户亲自审查。
3. **完成要有证据。** 逐项区分通过、失败和未验证。合并还需要独立审查、当前版本的必需检查和平台要求的批准。无法核实时停下说明阻塞。

这些规则由加载技能的代理执行。技能自身不会常驻后台、拦截 Git 命令或修改仓库保护。需要强制执行的约束应同时配置在 CI 和托管平台。

[配置和协作方式](docs/workflow.md) · [完整示例](examples/bookmarks.md) · [行为测试与贡献](tests/README.md) · [MIT 许可证](LICENSE)
