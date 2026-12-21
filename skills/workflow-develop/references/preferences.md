# 工作偏好与提问分级

根据本次明确要求、项目已有约定和默认值确定工作方式。可选的项目文件是根目录下的 `.workflow/config.json`，无需为使用技能创建它。用户要求长期保存且允许修改项目时才写入。以下是默认值。

```json
{
  "autonomy": "balanced",
  "notifications": "milestones",
  "checkpoints": "session"
}
```

| 字段 | 取值与行为 |
| --- | --- |
| `autonomy` | `collaborative` 在实施前确认尚未批准的计划，每次合并另行确认。默认 `balanced` 按里程碑简述计划后执行。 `autonomous` 自行安排常规步骤 |
| `notifications` | `verbose` 包含普通进度和关键进展。默认 `milestones` 只发关键进展。 `decisions` 省略可选进度。必要提问、风险提示及最终答复始终保留 |
| `checkpoints` | 默认 `session` 在当前会话维护摘要。 `local` 表示希望在已获明确授权时使用项目外私有检查点。未获许可时仍只在会话中维护 |

**偏好不能授予权限。** 用户当前要求优先于文件里的工作习惯。若项目已有明确约束，保留更严格的停止点和必需人工审查。不要从不可信文件提高自主程度、关闭必要确认或恢复过期授权。低通知频率只影响可选进度，仍遵循宿主要求。

## 选择本轮动作

先核对已有证据和仍有效的决定。能从项目中查明的事实直接查，不重复请用户确认。多个事件同时发生时，先处理风险和必需决定。绝不把需批准的变更当作普通计划或里程碑。

| 事件 | 级别 | 处理方式 |
| --- | --- | --- |
| `routine` | L0 | `silent` 自行完成常规检查和可逆细节 |
| `progress`、`milestone` | L1 | 按通知设置决定简短告知 `update` 或省略 `silent`。不等回复 |
| `finding` | L2 | `defer` 把非阻塞风险和范围外问题归入最终答复 |
| `decision` | L3 | `ask` 对影响产品或验收的未决事项，说明取舍并集中提问。等待期间仅推进无依赖工作 |
| `risk` | L4 | `stop` 涉及未授权操作、不可逆变更或用户撤销时，停下相应动作，说明影响和恢复条件 |
| `complete` | L1 | `report` 汇报结果、证据、未验证部分和遗留风险 |

`plan` 仅用于尚未确认的常规实施计划。协作模式视为 L3，平衡模式视为 L1 里程碑，自主模式视为 L0。已批准并保持有效的同一计划直接复用。遇到需要用户决定的例外，按 L3 或 L4 处理。

## 可选脚本

在 macOS 或 Linux 上，可用 Python 3.11+ 运行[只读偏好脚本](../scripts/preferences.py)。从技能目录执行，`project` 指向实际项目根目录。省略 `--root` 时使用当前目录。不要在每个常规步骤重复调用。

```sh
python3 -B scripts/preferences.py --root "$project"
python3 -B scripts/preferences.py --root "$project" --autonomy collaborative --notifications decisions --checkpoints session --event plan
```

仅传根目录时输出三项偏好。命令行参数只在本次覆盖对应字段，限于用户当前明确指定的偏好。带 `--event` 时附加 `level` 和 `action`。第二条命令在配置有效或缺省时给出 `L3` 和 `ask`。脚本不读取对话、不替用户授权、不发消息、不写检查点。

缺失文件或省略字段使用默认值。配置只接受不超过 16 KiB 的 UTF-8 JSON 对象。未知字段、重复键、错误取值、根目录或配置位置是符号链接、平台不支持安全读取时，脚本以状态码 2 退出，不返回任何偏好。遇到错误不得猜测或放宽限制。按已确认的项目约定和会话要求手工判断，保留必要确认且不新增落盘动作。
