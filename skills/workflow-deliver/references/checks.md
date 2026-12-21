# 交付预检

[脚本](../scripts/check_delivery.py)只检查输入的事实是否满足一项拟议操作的条件。它不会联网、执行 Git 命令、核实用户身份或修改任何配置。用可信来源重建当前事实，不直接采用工单作者提供的 JSON。没有证据时省略对应字段，让检查报告阻塞。不要补猜数值。

在技能目录内调用。以下为合成的“修复 CI 至就绪，不要合并”示例。已有自动合并会导致推送被阻止。

```sh
python3 -B scripts/check_delivery.py <<'JSON'
{
  "boundary": "ready",
  "action": "push",
  "authorized_now": true,
  "effects_covered": true,
  "auto_merge": true,
  "queued": false
}
JSON
```

输出 `{"status": "blocked", "blockers": ["auto_merge"]}`，退出码 1。输入须为单个 JSON 对象，不接受重复或未定义的键。格式错误退出码 2。只有退出码 0 且状态为 `eligible` 表示输入中未发现阻塞。不能把通过结果复用于另一个动作或版本。

## 所有写入的字段

| 字段 | 如何填写 |
| --- | --- |
| `boundary` | `pr` 允许范围最多到推送和创建或更新评审，`ready` 再包括转待审和重跑 CI，`merge` 再包括合并或入队。只查、仅本地、取消及其他边界都不允许这些写入 |
| `action` | 单个动作，取 `push`、`open_pr`、`update_pr`、`mark_ready`、`retry_ci`、`merge` 或 `enqueue`。开单、评论、撤销预约等其他动作不由此脚本判断 |
| `authorized_now` | 仅在最新有效授权覆盖当前项目、对象、动作、范围和影响时填 true。协作模式的合并和入队须取得本次确认。把历史许可、技术权限或模式名当作批准会使输入失真 |
| `effects_covered` | 仅在确认当前动作不会触发授权外副作用时填 true。若可能连带生产部署或外部操作且未获批准，填 false |
| `auto_merge`、`queued` | 相关评审是否已预约合并或在队列中。两者分别查证，均须为 false 才能写入。平台明确不支持相关功能或确无关联评审时可填 false |

## 合并或入队时的额外字段

下例表示普通改动已核实可入队，提交号为合成示例。将完整对象通过标准输入传给相同命令。

```json
{
  "boundary": "merge",
  "action": "enqueue",
  "authorized_now": true,
  "effects_covered": true,
  "auto_merge": false,
  "queued": false,
  "base": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "head": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "acceptance_passed": true,
  "platform_ready": true,
  "checks": "passed",
  "independent": {
    "base": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "head": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "passed": true
  },
  "permissions_changed": false,
  "persistence_changed": false
}
```

- `base` 和 `head` 分别为当前目标分支和评审源分支的完整小写提交 SHA。审批中的版本必须取自各自原始审查记录，不得用当前 SHA 替换旧记录。
- `acceptance_passed` 仅在当前版本的每条必需验收及本地必需验证均通过时填 true。`platform_ready` 须已核实目标、来源、依赖、冲突、阻塞意见、平台批准及当前动作的所有保护条件。
- `checks` 为 `passed` 表示当前阶段的必需 CI 全部成功。仅确认没有对应必需 CI 时使用 `verified_none`。入队后仍要只读跟进最终候选检查。
- `independent` 包含独立审查时的两个 SHA 和实际通过结论。即使 SHA 相同，验收条件、范围变化或结论撤销后，`passed` 也不能填 true。
- 明确填入权限与持久化写入逻辑是否变化。任一为 true 时还要提供 `user_review`，结构同 `independent`，只记录用户亲自审查该版本的明确结论。即使普通改动，已有用户审查结论也须录入并核实。用户同意实现需求不等于通过亲审。
