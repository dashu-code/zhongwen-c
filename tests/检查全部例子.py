# -*- coding: utf-8 -*-
"""检查 examples/、教学/例子/ 和 我的中文C/ 下的全部 .zhc：翻译 + gcc 语法检查。"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import zhc  # noqa: E402


def check(path: pathlib.Path) -> tuple[bool, str]:
    try:
        code = zhc.translate(path.read_text(encoding="utf-8"))
    except zhc.中文C错误 as error:
        return False, f"翻译失败（第 {error.line} 行）：{error.message}"

    with tempfile.NamedTemporaryFile(
        "w", suffix=".c", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(code)
        temp_path = handle.name

    try:
        result = subprocess.run(
            ["gcc", "-std=c11", "-Wall", "-fsyntax-only", temp_path],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    finally:
        os.unlink(temp_path)

    return result.returncode == 0, result.stderr


def main() -> int:
    folders = {
        "examples": ROOT / "examples",
        "教学/例子": ROOT / "教学" / "例子",
        "我的中文C": ROOT / "我的中文C",
    }
    total = passed = 0

    for name, folder in folders.items():
        print(f"\n[{name}]")
        for path in sorted(folder.glob("*.zhc")):
            ok, message = check(path)
            total += 1
            passed += ok
            print(("通过  " if ok else "失败  ") + path.name)
            if not ok:
                print(message)

    print(f"\n{passed}/{total} 通过")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
