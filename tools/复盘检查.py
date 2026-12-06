# -*- coding: utf-8 -*-
"""复盘检查：跑一组容易出问题的输入，和预期结果对照。

用法：python tools/复盘检查.py
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import zhc  # noqa: E402


def run(label: str, source: str, expected: str | None) -> bool:
    try:
        actual = zhc.translate(source)
    except zhc.中文C错误 as error:
        if expected is None:
            print(f"通过  {label}（按预期报错）")
            return True
        print(f"失败  {label}")
        print(f"      预期：{expected!r}")
        print(f"      实际：报错 第{error.line}行 {error.message}")
        return False

    if expected is None:
        print(f"失败  {label}（预期报错，实际通过）")
        print(f"      实际：{actual!r}")
        return False

    if actual == expected:
        print(f"通过  {label}")
        return True

    print(f"失败  {label}")
    print(f"      预期：{expected!r}")
    print(f"      实际：{actual!r}")
    return False


CASES = [
    # 头文件：三种开括号、三种后缀
    ("头文件：全角书名号+句号后缀", "＃包含《输入输出。文件》\n", "#include<stdio.h>\n"),
    ("头文件：全角尖括号+句号后缀", "＃包含 ＜输入输出。文件＞\n", "#include <stdio.h>\n"),
    ("头文件：全角尖括号+完整词", "＃包含 ＜输入输出文件＞\n", "#include <stdio.h>\n"),
    ("头文件：无空格+句号后缀", "＃包含＜输入输出。文件＞\n", "#include<stdio.h>\n"),
    ("头文件：ASCII尖括号+句号后缀", "＃包含 <输入输出。文件>\n", "#include <stdio.h>\n"),
    ("头文件：中文引号+句号后缀", "＃包含 “输入输出。文件”\n", '#include "stdio.h"\n'),
    ("头文件：数学+句号后缀", "＃包含 ＜数学。文件＞\n", "#include <math.h>\n"),
    ("头文件：简写", "＃包含《输入输出》\n", "#include<stdio.h>\n"),
    # 变量名以关键字开头：这些应该都能当普通名字
    ("变量名：循环次数", "整数 循环次数 = 0;\n", "int 循环次数 = 0;\n"),
    ("变量名：返回值", "整数 返回值 = 5;\n", "int 返回值 = 5;\n"),
    ("变量名：输出结果", "整数 输出结果 = 1;\n", "int 输出结果 = 1;\n"),
    ("变量名：整数类型", "整数 整数类型 = 1;\n", "int 整数类型 = 1;\n"),
    # 真正粘在一起的关键字，应该报错
    ("粘连：整数a", "整数a = 1;\n", None),
    # 字符串和注释里的 #包含 不能当指令
    ("字符串里的#包含", '输出("#包含 <输入输出>");\n', 'printf("#包含 <输入输出>");\n'),
    ("注释里的#包含", "/* #包含 <输入输出> */\n", "/* #包含 <输入输出> */\n"),
    # 引号和括号
    ("引号嵌套", "输出（“他说“你好””）；\n", 'printf("他说“你好”");\n'),
    ("方头括号数组", "整数 分数【3】；\n", "int 分数[3];\n"),
]


def main() -> int:
    passed = 0
    for label, source, expected in CASES:
        if run(label, source, expected):
            passed += 1
    print(f"\n{passed}/{len(CASES)} 通过")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
