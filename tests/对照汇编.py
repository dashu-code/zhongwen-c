# -*- coding: utf-8 -*-
"""证明：中文源码翻译出来的 C，和手写英文版编出同一份汇编。

做法：两边都用 gcc -S 生成汇编，去掉 .file / .loc 这类记录文件名的行，
再逐行比较。如果完全相同，说明语义没有任何差别。

用法：python tests/对照汇编.py
"""
from __future__ import annotations

import difflib
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import zhc  # noqa: E402

CHINESE = ROOT / "教学" / "例子" / "第07课-求和.zhc"
ENGLISH = ROOT / "tests" / "对照" / "第07课-英文版.c"


def to_assembly(source: str, name: str, workdir: pathlib.Path) -> str:
    source_path = workdir / f"{name}.c"
    source_path.write_text(source, encoding="utf-8")
    asm_path = workdir / f"{name}.s"
    subprocess.run(
        [
            "gcc", "-S", "-O2", "-fno-ident",
            "-fno-asynchronous-unwind-tables",
            "-finput-charset=UTF-8", "-fexec-charset=UTF-8",
            str(source_path), "-o", str(asm_path),
        ],
        check=True,
    )
    lines = asm_path.read_text(encoding="utf-8").splitlines()
    return "\n".join(
        line for line in lines
        if not line.strip().startswith((".file", ".loc"))
    )


def main() -> int:
    chinese_c = zhc.translate(CHINESE.read_text(encoding="utf-8"))
    english_c = ENGLISH.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="zhc-asm-") as folder:
        workdir = pathlib.Path(folder)
        chinese_asm = to_assembly(chinese_c, "chinese", workdir)
        english_asm = to_assembly(english_c, "english", workdir)

    if chinese_asm == english_asm:
        print("通过：中文版和英文版生成完全相同的汇编")
        print(f"      共 {len(chinese_asm.splitlines())} 行，逐字节一致")
        return 0

    print("不一致，差异如下：")
    diff = difflib.unified_diff(
        english_asm.splitlines(),
        chinese_asm.splitlines(),
        fromfile="英文版",
        tofile="中文版",
        lineterm="",
    )
    print("\n".join(diff))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
