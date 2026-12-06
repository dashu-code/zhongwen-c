# -*- coding: utf-8 -*-
"""检查教学例子：逐个翻译，再用 gcc 做语法检查。

用法：python 教学/检查例子.py
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import zhc  # noqa: E402


def main() -> int:
    examples = sorted((pathlib.Path(__file__).resolve().parent / "例子").glob("*.zhc"))
    if not examples:
        print("没找到例子文件")
        return 1

    passed = 0
    for path in examples:
        try:
            code = zhc.translate(path.read_text(encoding="utf-8"))
        except zhc.中文C错误 as error:
            print(f"翻译失败  {path.name}  第 {error.line} 行：{error.message}")
            continue

        with tempfile.NamedTemporaryFile(
            "w", suffix=".c", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(code)
            temp_path = handle.name

        try:
            result = subprocess.run(
                ["gcc", "-std=c11", "-Wall", "-fsyntax-only", temp_path],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        finally:
            os.unlink(temp_path)

        if result.returncode == 0:
            print(f"通过      {path.name}")
            passed += 1
        else:
            print(f"失败      {path.name}")
            print(result.stderr)

    print(f"\n{passed}/{len(examples)} 个例子通过")
    return 0 if passed == len(examples) else 1


if __name__ == "__main__":
    raise SystemExit(main())
