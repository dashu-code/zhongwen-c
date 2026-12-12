# -*- coding: utf-8 -*-
"""中文 C 的 Windows 命令行菜单：双击 启动.bat 会调用这个文件。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ZHC = ROOT / "zhc.py"
EXAMPLES = ROOT / "教学" / "例子"

ACTIONS: dict[str, tuple[str, list[str] | None]] = {
    "1": ("运行第 1 课（你好）", [str(EXAMPLES / "第01课-你好.zhc"), "--运行"]),
    "2": (
        "运行第 4 课（及格判断，自动输入 59）",
        [str(EXAMPLES / "第04课-及格.zhc"), "--运行", "--输入", "59\n"],
    ),
    "3": ("运行第 7 课（1 加到 100）", [str(EXAMPLES / "第07课-求和.zhc"), "--运行"]),
    "4": (
        "运行第 10 课（成绩统计，自动输入 3 个成绩）",
        [str(EXAMPLES / "第10课-成绩统计.zhc"), "--运行", "--输入", "3\n90\n80\n70\n"],
    ),
    "5": ("检查全部教学例子", None),
    "6": ("打开课程大纲", None),
    "0": ("退出", None),
}


def show_menu() -> None:
    print("\n" + "=" * 44)
    print("              中文 C   启动菜单")
    print("=" * 44)
    for key, (label, _) in ACTIONS.items():
        print(f"  {key}  {label}")
    print("=" * 44)


def open_outline() -> None:
    outline = ROOT / "教学" / "大纲.md"
    if hasattr(os, "startfile"):
        os.startfile(str(outline))
    else:
        print(f"大纲在这里：{outline}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

    while True:
        show_menu()
        try:
            choice = input("\n请输入编号：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if choice == "0":
            return 0
        if choice not in ACTIONS:
            print("没有这个编号，请重新输入。")
            continue

        sys.stdout.flush()

        if choice == "5":
            subprocess.call(
                [sys.executable, str(ROOT / "教学" / "检查例子.py")], cwd=ROOT
            )
        elif choice == "6":
            open_outline()
        else:
            args = ACTIONS[choice][1]
            if args:
                subprocess.call([sys.executable, str(ZHC), *args], cwd=ROOT)

        try:
            input("\n按回车回到菜单...")
        except (EOFError, KeyboardInterrupt):
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
