# -*- coding: utf-8 -*-
"""从 zhc.py 的词表生成 VS Code 补全数据，保证扩展和翻译器同步。"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import zhc  # noqa: E402

TYPE_NAMES = set(zhc.TYPE_KEYWORDS)
CONTROL_NAMES = {
    "如果", "否则如果", "否则", "只要", "当", "先做", "做", "循环", "对于",
    "返回", "跳出", "继续", "选择", "情况", "默认", "跳转", "主函数",
}
CONSTANT_NAMES = {"空指针", "真", "假"}

COMPAT_CANON = {
    "打印": "输出",
    "读入": "输入",
    "打印行": "输出行",
    "对于": "循环",
    "当": "只要",
    "做": "先做",
    "类型定义": "类型别名",
    "常量": "只读",
}

DOCS = {
    "整数": "整数 = int，只能装整数。",
    "字符": "字符 = char，装一个字符。",
    "单精度": "单精度 = float，用来装小数。",
    "双精度": "双精度 = double，更精确的小数。",
    "空": "空 = void，表示没有值。",
    "布尔": "布尔 = bool，只能装真或假；需要布尔头文件。",
    "真": "真 = true，布尔值。",
    "假": "假 = false，布尔值。",
    "结构体": "结构体 = struct，把几个变量打包在一起。",
    "类型别名": "类型别名 = typedef，给类型起一个新名字。",
    "只读": "只读 = const，值初始化后不能再改。",
    "如果": "如果 = if，条件成立时执行。",
    "否则如果": "否则如果 = else if，接着上一条判断。",
    "否则": "否则 = else。",
    "只要": "只要 = while，条件成立就重复。",
    "先做": "先做 = do，先执行一次再判断。",
    "循环": "循环 = for，计数循环。",
    "返回": "返回 = return。",
    "跳出": "跳出 = break，提前结束循环。",
    "继续": "继续 = continue，跳过这一轮。",
    "选择": "选择 = switch。",
    "情况": "情况 = case。",
    "默认": "默认 = default。",
    "主函数": "主函数 = main，程序入口。",
    "输出": "输出 = printf，把内容写到屏幕。",
    "输出行": "输出行 = puts，输出一行。",
    "输入": "输入 = scanf，从键盘读数据；变量前要加 &。",
    "申请内存": "申请内存 = malloc。",
    "释放内存": "释放内存 = free。",
    "空指针": "空指针 = NULL。",
    "求大小": "求大小 = sizeof。",
    "开方": "开方 = sqrt，需要数学头文件。",
    "乘方": "乘方 = pow，需要数学头文件。",
    "时间": "时间 = time；也可以当时间头文件名。",
    "字符串长度": "字符串长度 = strlen。",
    "复制字符串": "复制字符串 = strcpy。",
    "比较字符串": "比较字符串 = strcmp。",
    "连接字符串": "连接字符串 = strcat。",
    "随机数": "随机数 = rand。",
    "设置随机种子": "设置随机种子 = srand。",
}


def kind_of(label: str) -> str:
    if label in TYPE_NAMES:
        return "type"
    if label in CONTROL_NAMES:
        return "control"
    if label in CONSTANT_NAMES:
        return "constant"
    return "function"


def doc_of(label: str, c_name: str) -> str:
    if label in DOCS:
        return DOCS[label]
    if label in COMPAT_CANON:
        return f"兼容名；教材用「{COMPAT_CANON[label]}」= {c_name}。"
    canonical = zhc.ALIASES.get(label)
    if canonical:
        return f"同义名「{canonical}」= {c_name}。"
    return f"对应 C 的 `{c_name}`。"


def main() -> int:
    items = []
    for label, c_name in zhc.KEYWORDS.items():
        items.append(
            {
                "label": label,
                "c": c_name,
                "kind": kind_of(label),
                "doc": doc_of(label, c_name),
            }
        )

    order = {"type": 0, "control": 1, "function": 2, "constant": 3}
    items.sort(key=lambda item: (order.get(item["kind"], 9), item["label"]))

    target = ROOT / "vscode-zhc" / "data.json"
    target.write_text(
        json.dumps({"items": items}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"已生成 {target}，共 {len(items)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
