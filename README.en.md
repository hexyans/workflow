# <img src="site/workflow.png" width="36" height="36" align="absmiddle" alt=""> Workflow

[Website](https://workflow.hexyans.com/) · [中文](README.md) · [MIT](LICENSE) · [Tests](tests/README.md)

Workflow 1.2.0 provides ten composable [Agent Skills](https://agentskills.io/specification) for software development. Give the agent one outcome, the behavior to preserve and a stopping point. It tracks acceptance criteria across implementation, testing, review and handoff.

## When will it ask you?

The agent checks existing decisions and handles implementation details on its own. If user-visible behavior or the pass criteria are still unclear, it asks before committing to an outcome, even for a one-line change. For example, “Export the orders” might prompt “The filter matches 80 orders and 20 are on this page. Should the file contain 20 or 80?”

Independent questions come together. When answers affect later choices, the agent asks in stages. Once the outcome is clear, it proceeds within the agreed scope. This applies in every autonomy mode.

## Report a bug in plain language

With the plugin enabled, try “Clearing the search scrambles the bookmark order.” When the host selects the skill, it reproduces the issue, confirms the cause, makes a minimal local fix within scope and retests the original and control cases. Inconclusive evidence calls for investigation. “Why does this happen?” or “Reproduce only” stays read-only. Publishing still requires permission.

Automatic selection depends on your client. If it misses the report, use the explicit entry below or adapt the [project instructions](skills/workflow-setup/assets/AGENTS.md).

## Try one task

```text
$workflow-develop Add live title search to the bookmark list. Restore the original
order when the query is cleared. Keep spaces literal. Work locally, leave shared
components alone and report what you actually tested. Ask only for decisions.
```

The agent first checks existing search conventions. If case sensitivity changes the expected results and the project has no rule, it asks you. Once the criteria are clear, it can add a regression test, make a scoped change and verify the result. A local request ends with the working tree available for review.

## Choose one installation

**Codex CLI** with plugin support, at user scope

```sh
codex plugin marketplace add hexyans/workflow
codex plugin add workflow@hexyans-workflow
```

Start a fresh session and select `$workflow-develop`. For **Claude Code**, run this command in a supported session and invoke `/workflow:workflow-develop`.

```text
/plugin install workflow --marketplace hexyans/workflow
```

**One project or one skill**. Copy the complete directory, including references, templates and scripts. From the target project, point `source` to a reviewed checkout. This example stops if the destination exists.

```sh
(
  set -eu
  source=/path/to/workflow/skills/workflow-specify
  test -f "$source/SKILL.md"
  test ! -L .agents
  test ! -L .agents/skills
  mkdir -p .agents/skills
  mkdir .agents/skills/workflow-specify
  cp -R "$source/." .agents/skills/workflow-specify/
)
```

Hosts vary in discovery rules, invocation syntax, delegation and tool access. Both plugin manifests use the same skill directories. Skill descriptions include English triggers. The full instructions and most reference material are in Chinese. Request answers in your own language. No service or global rules file is required.

## Start at the right stage

| Skill | Result |
| --- | --- |
| [workflow-develop](skills/workflow-develop/SKILL.md) | Coordinate a task to the requested stopping point |
| [workflow-specify](skills/workflow-specify/SKILL.md) | Resolve only ambiguities that change acceptance, then list observable criteria |
| [workflow-design](skills/workflow-design/SKILL.md) | Propose component boundaries, data ownership, contracts and trade-offs |
| [workflow-plan](skills/workflow-plan/SKILL.md) | Identify changes, reuse, dependencies, shared resources and verification for each step |
| [workflow-implement](skills/workflow-implement/SKILL.md) | Add regression tests, implement locally and check the scope |
| [workflow-diagnose](skills/workflow-diagnose/SKILL.md) | Establish a reproducer and evidence, stop speculative edits after two unsuccessful attempts |
| [workflow-verify](skills/workflow-verify/SKILL.md) | Record passed, failed and unverified criteria and review findings |
| [workflow-deliver](skills/workflow-deliver/SKILL.md) | Advance an authorized GitHub PR or GitLab MR up to the agreed boundary |
| [workflow-setup](skills/workflow-setup/SKILL.md) | Reuse existing rules, overview, architecture and progress documents |
| [workflow-handoff](skills/workflow-handoff/SKILL.md) | Preserve decisions, verify ownership and resume from the last reliable checkpoint |

## Reduce interruptions

A request such as “only interrupt for decisions or risk” works for one task. For persistent preferences, use the optional project file `.workflow/config.json`. Here are the defaults.

```json
{
  "autonomy": "balanced",
  "notifications": "milestones",
  "checkpoints": "session"
}
```

- Choose `collaborative` to approve unconfirmed plans and each merge. Use `autonomous` to delegate routine choices. Scope changes and shared components still require approval.
- Choose `decisions` to suppress optional progress, or `verbose` for more updates. Risk alerts and the final result remain available. Host requirements still apply.
- Choose `local` **and explicitly authorize storage** to let a running agent save sanitized plaintext summaries outside the project. The default store is `~/.local/state/workflow`. Completed records remain on disk. Never include secrets or private transcripts. New sessions verify the current worktree, ownership and authorization before writing.

The default is local work only. To enable automatic merging for a trusted project, explicitly authorize the target, operations and stopping point. Require acceptance, checks, platform approvals and independent review of the current base and head. Permission changes and persistent application writes require your personal review by default. Installation, release and production deployment require separate authorization. Enforce mandatory controls in your CI and repository settings.

## Verify or upgrade

Optional helpers use Python 3.11+ and the standard library. Filesystem helpers target macOS and Linux. Without them, use the procedural checks and an in-session summary. The [two-session exercise](examples/resume.md) includes a reproducible Python fixture, independent tests and an English prompt pair. Run `python3 -B evals/run.py replay evals/observed.json` to check 80 recorded decisions offline. Replay cannot measure live model behavior.

In 1.0.1 the [delivery preflight](skills/workflow-deliver/references/checks.md) requires a verified `push_target` for pushes. A previous optional approval no longer forces another personal review. Explicit rejections and mandatory approvals still apply. On macOS the checkpoint tool uses the directory’s actual spelling. A partial task list now returns exit code 3 with `incomplete: true`. Never assume the visible task is the only candidate. Older records saved with a different path spelling may need manual recovery.

When upgrading from 0.2.0, keep your rules and existing project files. No migration or new preference file is required. Update the entire plugin or compare and replace complete skill directories from a reviewed commit. Avoid duplicate installations. For rollback, restore the previous reviewed copy and disable optional local storage. See [installation and compatibility](docs/installation.md) for tested versions and boundaries.
