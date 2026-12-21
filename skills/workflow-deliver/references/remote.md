# 远端操作与冲突处理

先核对本机工具版本、帮助和项目约定。以下是查询示例，替换示例参数后使用。没有 CLI 时使用已授权的平台连接器或 API。不要为完成查询修改平台设置。

## 核对来源和版本

```sh
git status -sb
git worktree list
git remote get-url --all origin
git remote get-url --push --all origin
```

检查真实远端，以上仅以 origin 为例。若 URL 含凭据，禁止复述或写进日志。按项目允许的方式获取最新引用。用平台的目标分支最新提交作审查基准，另用共同祖先查看任务引入的差异。核对实际推送目标、完整 SHA、评审编号和所需批准。跨仓库来源先检查信任边界，不让不可信代码使用密钥。

| 平台 | 查询评审 | 查看检查 |
| --- | --- | --- |
| GitHub | `gh pr view NUMBER -R OWNER/REPO --json url,baseRefName,baseRefOid,headRefName,headRefOid,isCrossRepository,isDraft,mergeStateStatus,reviewDecision,autoMergeRequest` | `gh pr checks NUMBER -R OWNER/REPO --watch` |
| GitLab | `glab mr view IID -R GROUP/PROJECT --output json` | 核对 MR 对应的 pipeline、目标分支、批准规则和未解决讨论。不要拿同名分支的其他 pipeline 代替 |

这些命令用于定位评审，不能只凭单个字段或命令成功就判断允许写入。分别核实预约合并和队列条目（包括合并列车），确认分支推送不会触发其他评审或自动化。字段缺失时用已授权的只读平台接口补查。不能确认时暂停相应写入。

使用 GitLab 时注意项目内 IID、嵌套组与实际主机。合并时先查当前版本帮助。GitHub 可用 `--match-head-commit` 锁定源 SHA，GitLab 可用支持的 `--sha`。二者都不锁定目标分支。核实命令是否会自动预约合并，不能满足停止点时改用安全的平台操作。

## 分派与意外中断

- 优先使用项目提供的原子认领机制。没有时由单一协调者串行分派，用唯一任务分支和记录核对当前写入者。普通标签、评论和“很久没人更新”都不构成锁。多人认领且无法确定归属时停止写入。
- 不覆盖未知提交，不删除分支重试。原会话停止写入后，核实交接记录、远端 SHA 和未保存内容再接手。
- 请求超时先按任务、分支和实际版本回读状态。写入是否生效不明时禁止重复执行。已确定可重试的瞬时故障，按平台限流退避，默认最多重试两次。排队或 CI 运行中优先等待事件，不反复触发构建。
- 若主线连续两次前进导致验证失效，优先采用项目已有合并队列，或协调顺序等待稳定窗口。不要反复制造同步提交。队列临时编号变化只更新候选检查，实际基准、源码或冲突解决变化则重新核实审查。
- 普通合并、压缩合并和变基合并分别核对平台返回的落地提交及实际差异。后两种不能单靠原分支提交是否为主线祖先判断。
