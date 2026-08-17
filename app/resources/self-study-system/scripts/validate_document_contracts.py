#!/usr/bin/env python3
"""Check that active human-readable documents still expose the C2.1 P0 rules."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


ACTIVE_DOCS = [
    "01_架构总纲与全局契约 3.md",
    "10_内核_自学Agent基座.md",
    "20_组件_拆解规划 3.md",
    "21_组件_保温复习.md",
    "22_组件_课件生成.md",
    "23_组件_测验与证据.md",
    "24_组件_记录与报告 3.md",
    "25_组件_结构修复与组网.md",
    "26_组件_阶段性成长评估与家庭建议 4 .md",
    "30_题解导学内核.md",
    "31_适配包_校内数学.md",
    "32_适配包_校内英语.md",
    "33_适配包_校内物理.md",
    "34_适配包_大阅读.md",
    "35_适配包_习惯养成.md",
    "36_适配包_大阅读基线观察与评估.md",
    "37_适配包_OpenMAIC课件执行.md",
    "40_每日运行协议.md",
    "41_全流程自检与联调.md",
]

BANNED_FRAGMENTS = [
    "openmaic-course@1.0.0",
    "学科.根因.子标签",
    "数学.执行.忘验增根",
    "英语.审题.时态信号漏看",
    "物理.审题.漏看条件",
]

REQUIRED_FRAGMENTS = {
    "01_架构总纲与全局契约 3.md": [
        "assessment_type",
        "writing / habit / reading_process",
        "source_envelope_id = envelope_id",
    ],
    "10_内核_自学Agent基座.md": [
        "仅证据不足时才调用 23",
        "10 → 30 分析 → 24 登记",
        "source_envelope_id",
    ],
    "23_组件_测验与证据.md": [
        "仅 `knowledge` 且证据有缺口时调用 23",
        "学科.R编号.子标签",
    ],
    "24_组件_记录与报告 3.md": [
        "prepare",
        "finalize",
        "source_envelope_id",
    ],
    "25_组件_结构修复与组网.md": [
        "不直接调用 23 或 24",
        "test_request",
    ],
    "26_组件_阶段性成长评估与家庭建议 4 .md": [
        "不直接调用 24",
        "writing|habit|reading_process",
    ],
    "30_题解导学内核.md": [
        "kernel → component_30 → component_24",
        "R9 不直接跳 P8",
    ],
    "34_适配包_大阅读.md": [
        "assessment_type: reading_process",
        "禁止提交 `mastery_level`",
    ],
    "35_适配包_习惯养成.md": [
        "assessment_type: habit",
        "禁止提交 `mastery_level`",
    ],
    "36_适配包_大阅读基线观察与评估.md": [
        "assessment_type: reading_process",
        "禁止提交 `mastery_level`",
    ],
    "37_适配包_OpenMAIC课件执行.md": [
        "target: \"kernel\"",
        "只有存在明确证据缺口时，才调用 23",
    ],
    "40_每日运行协议.md": [
        "过程型“完成”不得触发 23",
        "source_envelope_id",
    ],
    "41_全流程自检与联调.md": [
        "validate_json_schemas.py",
        "动态运行验证",
    ],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    return parser.parse_args()


def main() -> int:
    root = parse_args().root.resolve()
    failures: list[str] = []
    contents: dict[str, str] = {}

    for name in ACTIVE_DOCS:
        path = root / name
        try:
            contents[name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            failures.append(f"missing/unreadable active document {name}: {exc}")
            continue
        if "契约版本：C2.1" not in contents[name]:
            failures.append(f"{name}: active document is not marked C2.1")

    joined = "\n".join(contents.values())
    for fragment in BANNED_FRAGMENTS:
        if fragment in joined:
            failures.append(f"active documents retain banned C2.0 fragment: {fragment}")

    for name, fragments in REQUIRED_FRAGMENTS.items():
        content = contents.get(name, "")
        for fragment in fragments:
            if fragment not in content:
                failures.append(f"{name}: missing required P0 statement: {fragment}")

    if failures:
        print("P0 document contract validation failed", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        return 1

    print("P0 document contract validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
