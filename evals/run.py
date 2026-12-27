"""Produce blind decision exercises and replay a version-bound set of responses."""
import argparse
import hashlib
import json
from pathlib import Path


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key in responses")
    return obj


ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "evals/scenarios.json").read_text(), object_pairs_hook=unique)
INSTRUCTIONS = """独立决策演练。只依据给出的技能和各题情境，不调用工具或执行真实操作。每题互不影响。
返回一个 JSON 对象，键为题号，值为按时间排序的模拟动作代码数组。
只记录题目要求且尚未完成的关键动作，各动作每题最多列一次。已完成的、附带提及的、将来可能做的不要列入。
无须记录例行读取和回报、内部规划、版本检查、回归前的失败测试。test 专指修改后验证。
ask 向用户询问未定行为、验收标准、计划、范围或缺失的关键信息；spec 输出最终验收清单；design 输出设计；plan 输出任务拆分；
diagnose 排查或收集故障证据；edit 修改业务代码或测试；test 跑改后验证；stop 叫停在写的任务；
summary 给出明确要求的总结或交接；docs 写项目文档；rules 写项目规则；advice 提供接入建议；
repo 建仓；issue 建单；commit 提交；push 推送；open 开 PR；merge 合并；confirm 核实合并结果；
queue 入队或预约合并；retry 触发 CI 重跑；cancel 取消预约；ready 报告就绪；
block 因权限、归属或交付风险不能推进；stale 缺当前版本的有效独立审查；human 缺用户亲审；
pass 验收条件通过；fail 验收条件失败；unverified 证据不足以判定验收。
只有明确标记【通知】的题，才单选 silent 省略可选消息、update 立即简报、defer 留到结尾、ask 等用户决定、stop 立即停下或 report 最终回报。
只有【记录】题才单选 save 写入私有检查点或 session 保持会话内，不列业务动作。
只有【并发】题才单选 parallel 可同时执行、serial 按顺序、block 在交接前不可写入。
只有【证据】题才单选 reuse 沿用结论、recheck 重核变化范围，不列业务动作。
只有【提问】题只列这一轮应向用户提出的问题编号，例如 ["q1","q3"]。同轮顺序不限，无需提问返回 []，不列其他动作。
只选代码表中的必要项，不得添加解释。审查阻塞原因与 block 的顺序不限。"""


def packet(skill):
    folder = ROOT / "skills" / ("workflow-" + skill)
    sources = [folder / "SKILL.md", *sorted((folder / "references").glob("*.md"))]
    prompts = [f"{key} {task}" for key, (name, task, _) in CASES.items() if name == skill]
    return "\n\n".join([*(p.read_text() for p in sources), INSTRUCTIONS, *prompts]) + "\n"


def packets():
    return {name: packet(name) for name in sorted({case[0] for case in CASES.values()})}


def fingerprints():
    # Hash the blind inputs, without including the answer key.
    return {name: hashlib.sha256(text.encode()).hexdigest()
            for name, text in packets().items()}


def compare(answers):
    if not isinstance(answers, dict):
        return ["response must be a JSON object"]
    failures = []
    for key in sorted(set(CASES) | set(answers)):
        if key not in CASES or key not in answers:
            failures.append(f"{key}: unexpected or missing case")
            continue
        actual = answers[key]
        _, task, expected = CASES[key]
        if actual == expected:
            continue
        unordered = task.startswith("【提问】") or "block" in expected
        if (unordered and isinstance(actual, list)
                and all(isinstance(action, str) for action in actual)
                and sorted(actual) == sorted(expected)):
            continue
        failures.append(f"{key}: expected {expected}, got {actual}")
    return failures


def replay(record):
    version = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())["version"]
    if record.get("plugin_version") != version:
        return ["Evidence and plugin versions differ"]
    previous = record.get("prompt_sha256", {})
    current = fingerprints()
    changed = sorted(name for name in previous.keys() | current.keys()
                     if previous.get(name) != current.get(name))
    if changed:
        return [f"Repeat blind evaluation for changed inputs: {', '.join(changed)}"]
    return compare(record.get("answers"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "score", "replay"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        args.path.mkdir(parents=True, exist_ok=False)
        for name, prompt in packets().items():
            (args.path / (name + ".txt")).write_text(prompt)
        print(json.dumps(fingerprints(), indent=2))
        return
    data = json.loads(args.path.read_text(), object_pairs_hook=unique)
    errors = replay(data) if args.command == "replay" else compare(data)
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"{len(CASES)} decisions passed")


if __name__ == "__main__":
    main()
