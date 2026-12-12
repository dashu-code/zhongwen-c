# -*- coding: utf-8 -*-
"""一条命令跑完项目自带测试。

用法：python tools/跑测试.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


SUITES = [
    ("单元测试", [PYTHON, "tests/test_zhc.py"], None),
    ("复盘用例", [PYTHON, "tools/复盘检查.py"], None),
    ("压力程序", [PYTHON, "tools/压力测试.py"], None),
    ("教学与示例", [PYTHON, "tests/检查全部例子.py"], None),
    ("课堂讲义输入输出", [PYTHON, "tests/检查课堂自检.py"], None),
    ("启动脚本", [PYTHON, "tests/检查启动脚本.py"], "windows"),
    ("汇编对照", [PYTHON, "tests/对照汇编.py"], None),
    ("补全数据", ["node", "vscode-zhc/test-data.js"], None),
    ("补全与悬停", ["node", "vscode-zhc/test-completion.js"], None),
    ("桌面界面与会话", [PYTHON, "tools/测试界面.py"], None),
    ("后台运行", ["node", "vscode-zhc/test-runner.js"], None),
    ("一键配置交互", ["node", "tests/setup-command.js"], None),
    ("解释器缓存", ["node", "tools/测试解释器缓存.js"], None),
    ("全角输入", ["node", "tools/测试全角输入.js"], None),
    ("多根工作区", ["node", "tools/测试多根工作区.js"], None),
    ("语法 tokenize", ["node", "vscode-zhc/test-grammar.js"], None),
]


def main() -> int:
    passed = failed = skipped = 0
    started_all = time.perf_counter()

    for name, command, marker in SUITES:
        if marker == "windows" and os.name != "nt":
            print(f"跳过  {name}（只在 Windows 上跑）")
            skipped += 1
            continue

        env = os.environ.copy()
        started = time.perf_counter()
        try:
            result = subprocess.run(
                command,
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
                env=env,
            )
        except subprocess.TimeoutExpired:
            print(f"失败  {name}（超过 300 秒）")
            failed += 1
            continue

        elapsed = time.perf_counter() - started
        if result.returncode == 0:
            print(f"通过  {name}  {elapsed:.1f}s")
            passed += 1
        else:
            print(f"失败  {name}  {elapsed:.1f}s")
            tail = (result.stdout + "\n" + result.stderr).strip().splitlines()[-15:]
            for line in tail:
                print("      " + line)
            failed += 1

    total = time.perf_counter() - started_all
    print(f"\n通过 {passed}，跳过 {skipped}，失败 {failed}，共 {total:.1f}s")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
