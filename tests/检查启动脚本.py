# -*- coding: utf-8 -*-
"""冒烟测试两个 .bat：只验证菜单能显示、能选中并退出，不验证交互体验。

用法：python tests/检查启动脚本.py
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run_bat(name: str, args: list[str], stdin_text: str) -> tuple[int, str]:
    command = ["cmd", "/d", "/c", str(pathlib.Path("tools/windows") / name), *args]
    result = subprocess.run(
        command,
        cwd=ROOT,
        input=stdin_text.encode("utf-8"),
        capture_output=True,
        timeout=30,
    )
    output = result.stdout.decode("utf-8", errors="replace")
    return result.returncode, output


def main() -> int:
    failures = 0

    code, output = run_bat("启动.bat", [], "0\r\n")
    if code == 0 and "启动菜单" in output:
        print("通过  启动.bat 显示菜单并退出")
    else:
        failures += 1
        print(f"失败  启动.bat（退出码 {code}）")
        print(output[-500:])

    code, output = run_bat("启动.bat", [], "1\r\n0\r\n")
    if "你好，世界" in output:
        print("通过  启动.bat 选项 1 运行第 1 课")
    else:
        failures += 1
        print("失败  启动.bat 选项 1")
        print(output[-500:])

    code, output = run_bat(
        "运行.bat", ["教学\\例子\\第01课-你好.zhc"], "\r\n"
    )
    if "你好，世界" in output:
        print("通过  运行.bat 拖拽运行")
    else:
        failures += 1
        print("失败  运行.bat")
        print(output[-500:])

    print(f"\n{3 - failures}/3 项通过")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
