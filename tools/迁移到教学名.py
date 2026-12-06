# -*- coding: utf-8 -*-
"""把教学材料里的习惯名替换成教学名。

一次性脚本，保留下来是为了让"哪一对词被换过"有据可查。
不处理 README / 关键字表 / 设计.md——那三份需要保留新旧两套名字。
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def migrate(text: str) -> str:
    text = text.replace("打印行", "输出行")
    text = text.replace("打印", "输出")
    text = text.replace("读入", "输入")
    text = text.replace("对于", "循环")
    text = text.replace("`当`", "`只要`")
    text = re.sub(r"当(\s*)\(", r"只要\1(", text)
    return text


def main() -> int:
    targets = []
    targets += sorted((ROOT / "教学").glob("*.md"))
    targets += sorted((ROOT / "教学" / "例子").glob("*.zhc"))
    targets += sorted((ROOT / "examples").glob("*.zhc"))

    changed = 0
    for path in targets:
        old = path.read_text(encoding="utf-8")
        new = migrate(old)
        if new == old:
            continue
        path.write_text(new, encoding="utf-8")
        changed += 1
        print(f"改写 {path.relative_to(ROOT)}")

    print(f"\n共改写 {changed} 个文件")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
