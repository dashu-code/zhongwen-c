# -*- coding: utf-8 -*-
"""把教学材料里的头文件名补全成“输入输出文件”这种完整写法。

一次性脚本，保留下来是为了让这次改名有据可查。
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

PAIRS = []
for _base in ("输入输出", "标准库", "字符串", "数学", "时间", "布尔", "标准整数"):
    for _close in (">", "》", "＞"):
        PAIRS.append((_base + _close, _base + "文件" + _close))


def main() -> int:
    targets = []
    targets += sorted((ROOT / "教学").glob("*.md"))
    targets += sorted((ROOT / "教学" / "例子").glob("*.zhc"))
    targets += sorted((ROOT / "examples").glob("*.zhc"))
    targets.append(ROOT / "README.md")

    changed = 0
    for path in targets:
        text = path.read_text(encoding="utf-8")
        new = text
        for old, replacement in PAIRS:
            new = new.replace(old, replacement)
        if new == text:
            continue
        path.write_text(new, encoding="utf-8")
        changed += 1
        print(f"改写 {path.relative_to(ROOT)}")

    print(f"\n共改写 {changed} 个文件")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
