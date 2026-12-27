#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中文 C（zhc）1.2.2 —— 词法翻译器

把用中文关键字写的 C 代码翻译成标准 C。设计原则是"加一种拼写，不替换"：
中英可以混写，翻译结果直接交给 gcc / clang。

用法：
    python zhc.py 程序.zhc              # 打印标准 C
    python zhc.py 程序.zhc -o 程序.c    # 写到文件
    python zhc.py 程序.zhc --运行       # 翻译 + 编译 + 运行
    python zhc.py 程序.zhc --竞赛       # 检查能不能带到竞赛环境
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

VERSION = "1.2.2"
CACHE_VERSION = "4"
CACHE_LIMIT = 200
COMPILE_FLAGS = [
    "-pipe", "-std=c11", "-Wall", "-Wextra",
    "-fdiagnostics-color=never",
    "-finput-charset=UTF-8", "-fexec-charset=UTF-8",
]
_user_cache = (os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_CACHE_HOME"))
CACHE_DIR = os.path.join(_user_cache or os.path.expanduser("~/.cache"), "zhc", "compiled")

# ---------------------------------------------------------------------------
# 词表
# ---------------------------------------------------------------------------

KEYWORDS: dict[str, str] = {
    # 基本类型
    "整数": "int",
    "字符": "char",
    "单精度": "float",
    "双精度": "double",
    "空": "void",
    "布尔": "bool",
    "真": "true",
    "假": "false",
    "短整数": "short",
    "长整数": "long",
    "有符号": "signed",
    "无符号": "unsigned",
    "无符号整数": "unsigned int",
    "无符号字符": "unsigned char",
    "无符号短整数": "unsigned short",
    "无符号长整数": "unsigned long",
    # 声明与复合类型
    "结构体": "struct",
    "联合体": "union",
    "枚举": "enum",
    "类型定义": "typedef",
    "类型别名": "typedef",
    "常量": "const",
    "只读": "const",
    "静态": "static",
    "外部": "extern",
    "寄存器": "register",
    "易变": "volatile",
    "求大小": "sizeof",
    "自动": "auto",
    # 控制流
    "如果": "if",
    "否则如果": "else if",
    "否则": "else",
    "当": "while",
    "只要": "while",
    "做": "do",
    "先做": "do",
    "对于": "for",
    "循环": "for",
    "返回": "return",
    "跳出": "break",
    "继续": "continue",
    "选择": "switch",
    "情况": "case",
    "默认": "default",
    "跳转": "goto",
    # 程序入口
    "主函数": "main",
}

# 中文库函数名是词法别名，普通变量声明不应悄悄变成英文库函数名。
LIBRARY_FUNCTIONS = {
    "输出": "printf",
    "输出行": "puts",
    "输入": "scanf",
    "打印": "printf",
    "读入": "scanf",
    "打印行": "puts",
    "申请内存": "malloc",
    "申请清零内存": "calloc",
    "调整内存": "realloc",
    "释放内存": "free",
    "字符串长度": "strlen",
    "复制字符串": "strcpy",
    "比较字符串": "strcmp",
    "连接字符串": "strcat",
    "开方": "sqrt",
    "乘方": "pow",
    "随机数": "rand",
    "设置随机种子": "srand",
    "时间": "time",
    "打开文件": "fopen",
    "关闭文件": "fclose",
}

KEYWORDS.update(LIBRARY_FUNCTIONS)
KEYWORDS["空指针"] = "NULL"
_SCALAR_TYPES = set("int char float double void bool _Bool long short signed unsigned".split())
_QUALIFIERS = {"const", "volatile", "restrict"}
# 同一关键字的不同中文写法
ALIASES: dict[str, str] = {
    "小数": "单精度",
    "双精度小数": "双精度",
    "结构": "结构体",
    "联合": "联合体",
    "求字节数": "求大小",
}
for _alias, _canonical in ALIASES.items():
    KEYWORDS[_alias] = KEYWORDS[_canonical]

HEADERS: dict[str, str] = {
    "输入输出": "stdio.h",
    "标准库": "stdlib.h",
    "字符串": "string.h",
    "数学": "math.h",
    "时间": "time.h",
    "布尔": "stdbool.h",
    "标准整数": "stdint.h",
}
# 头文件名允许写全：输入输出文件 / 输入输出。文件 / 输入输出。头文件
for _base, _target in list(HEADERS.items()):
    for _suffix in ("文件", "头文件", "。文件", "。头文件"):
        HEADERS.setdefault(_base + _suffix, _target)

DIRECTIVES: dict[str, str] = {
    "包含": "include",
    "定义": "define",
    "取消定义": "undef",
    "如果": "if",
    "如果定义": "ifdef",
    "如果未定义": "ifndef",
    "结束如果": "endif",
    "否则": "else",
    "否则如果": "elif",
    "编译指示": "pragma",
    "错误": "error",
    "行": "line",
}

ENGLISH_DIRECTIVES = {
    "include", "define", "undef", "if", "ifdef", "ifndef", "endif",
    "else", "elif", "pragma", "error", "line",
}

# 全角兼容：代码区里的全角符号自动换成英文，引号和注释里的内容原样保留
FULLWIDTH_MAP: dict[str, str] = {
    chr(code): chr(code - 0xFEE0) for code in range(0xFF01, 0xFF5F)
}
FULLWIDTH_MAP.update({
    "。": ";", "、": ",", "“": '"', "”": '"', "‘": "'", "’": "'",
    "【": "[", "】": "]", "《": "<", "》": ">", "〈": "<", "〉": ">",
    "〔": "[", "〕": "]", "·": ".", "　": " ",
})

# 头文件的四种开括号，都能包住带“。”的名字
HEADER_OPENERS = {"<": ">", "《": "》", "＜": "＞", "〈": "〉"}

# 只有类型关键字粘连时才提示；循环次数、返回值这类正常变量名不该被拦
TYPE_KEYWORDS = {
    "整数", "字符", "单精度", "双精度", "空", "布尔", "短整数", "长整数",
    "有符号", "无符号", "无符号整数", "无符号字符", "无符号短整数",
    "无符号长整数", "结构体", "联合体", "枚举", "类型定义", "类型别名",
    "常量", "静态", "外部", "寄存器", "易变", "自动",
    "小数", "结构", "联合",
}
# 引号按家族收口：开引号决定闭引号，避免 "他说“你好”" 被中间的 ” 提前截断
QUOTE_PAIRS: dict[str, tuple[str, str, tuple[str, str] | None]] = {
    '"': ('"', '"', None),
    "“": ("”", '"', ("“", "”")),
    "＂": ("＂", '"', None),
    "「": ("」", '"', ("「", "」")),
    "『": ("』", '"', ("『", "』")),
    "'": ("'", "'", None),
    "‘": ("’", "'", None),
    "＇": ("＇", "'", None),
}

# 最长优先：用于提示"关键字和名字粘在一起"
_PREFIXES = sorted(KEYWORDS, key=len, reverse=True)


class 中文C错误(Exception):
    """带行列位置的翻译错误。"""

    def __init__(self, message: str, source: str = "", position: int = 0):
        self.message = message
        self.line, self.column = _locate(source, position)
        super().__init__(message)


def _locate(source: str, position: int) -> tuple[int, int]:
    line = source.count("\n", 0, position) + 1
    previous_newline = source.rfind("\n", 0, position)
    return line, position - previous_newline


def read_source(path: str) -> str:
    """读源码：优先 UTF-8（含 BOM），失败再试 GBK——机房里的记事本常存成 ANSI。"""
    with open(path, "rb") as handle:
        raw = handle.read()
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def decode_output(data: bytes) -> str:
    """程序输出优先按 UTF-8 解，失败再按 GBK——Windows 控制台常是 GBK。"""
    for encoding in ("utf-8", "gbk"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def normalize_newlines(text: str) -> str:
    """把 Windows 程序输出的 CRLF 归一成 LF，避免打印时再转义一次。"""
    return text.replace("\r\n", "\n")


def _is_ident_start(ch: str) -> bool:
    return ch == "_" or ch.isalpha()


def _is_ident_char(ch: str) -> bool:
    return ch == "_" or ch.isalnum()


def _keyword_prefix(word: str) -> str | None:
    for keyword in _PREFIXES:
        if len(word) > len(keyword) and word.startswith(keyword):
            return keyword
    return None


def _scan_quoted(source: str, start: int, quote: str) -> int:
    """返回字面量结束后的位置；字符串和字符原样保留，不翻译。"""
    i = start + 1
    limit = len(source)
    while i < limit:
        ch = source[i]
        if ch == "\\":
            i += 2
            continue
        if ch == quote:
            return i + 1
        if ch == "\n":
            break
        i += 1
    what = "字符串" if quote == '"' else "字符"
    raise 中文C错误(f"{what}没有结束，检查一下引号是否成对", source, start)


def _scan_string(
    source: str,
    start: int,
    closer: str,
    nested: tuple[str, str] | None = None,
) -> tuple[int, str]:
    """按引号家族收口；nested 用于同族嵌套引号。"""
    depth = 0
    i = start + 1
    limit = len(source)
    while i < limit:
        ch = source[i]
        if ch == "\\":
            i += 2
            continue
        if nested is not None and ch == nested[0]:
            depth += 1
            i += 1
            continue
        if ch == closer:
            if depth == 0:
                return i + 1, source[start + 1:i]
            depth -= 1
            i += 1
            continue
        if ch == "\n":
            break
        i += 1
    raise 中文C错误("引号没有结束，检查一下是否成对", source, start)


# 普通文字（例如 １００％ 或 C：＼temp）不能因为全角符号而改变含义。
# 保留教材里的全角格式写法，不猜测路径、百分比后面的普通文字。
_FORMAT_SPEC = re.compile(r"％％|％(?=(?:%|[-+0#*]*\d*(?:\.\d+)?(?:hh?|ll?|[jztL])?[diuoxXfFeEgGaAcsp]))")
_ESCAPE_SPEC = re.compile(r"＼(?=[nrt](?![A-Za-z0-9_]))")


def _fix_format_symbols(text: str) -> str:
    return _ESCAPE_SPEC.sub(lambda _: "\\", _FORMAT_SPEC.sub(lambda m: "%" * len(m[0]), text))


_INCLUDE_START = re.compile(r"[#＃][ \t\f\v\r\u3000]*(?:包含|include)\b")


def normalize_fullwidth(source: str) -> str:
    """代码区里的全角符号换成英文；字符串、注释和头文件名里的内容原样保留。"""
    out: list[str] = []
    i, limit = 0, len(source)
    line_start = True
    in_include = False
    in_header = False
    header_close = ""

    while i < limit:
        ch = source[i]

        if ch == "\n":
            out.append(ch)
            i += 1
            line_start = True
            in_include = False
            in_header = False
            continue

        if in_header:
            if ch == header_close:
                out.append(">")
                in_header = False
                in_include = False
            else:
                out.append(ch)
            i += 1
            continue

        if ch in "#＃" and line_start:
            line_start = False
            if _INCLUDE_START.match(source, i):
                in_include = True
            out.append("#")
            i += 1
            continue

        if in_include and ch in HEADER_OPENERS:
            out.append("<")
            header_close = HEADER_OPENERS[ch]
            in_header = True
            i += 1
            continue

        if source.startswith("//", i):
            end = source.find("\n", i)
            end = limit if end < 0 else end
            out.append(source[i:end])
            i = end
            continue

        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                raise 中文C错误("注释没有结束，少了一个 */", source, i)
            end += 2
            out.append(source[i:end])
            i = end
            continue

        if source.startswith("／／", i):
            end = source.find("\n", i)
            end = limit if end < 0 else end
            out.append("//" + source[i + 2:end])
            i = end
            continue

        if source.startswith("／＊", i):
            end = source.find("＊／", i + 2)
            if end < 0:
                raise 中文C错误("注释没有结束，少了一个 ＊／", source, i)
            out.append("/*" + source[i + 2:end] + "*/")
            i = end + 2
            continue

        if ch not in " \t\r\f\v\u3000":
            line_start = False

        if ch in QUOTE_PAIRS:
            closer, delimiter, nested = QUOTE_PAIRS[ch]
            end, content = _scan_string(source, i, closer, nested)
            out.append(delimiter + _fix_format_symbols(content) + delimiter)
            i = end
            continue

        mapped = FULLWIDTH_MAP.get(ch)
        if mapped is not None:
            out.append(mapped)
            i += 1
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def _translate_directive(source: str, start: int) -> tuple[str, int]:
    """翻译 '#' 后面的指令名（#包含 → #include），并处理头文件名。"""
    limit = len(source)
    i = start + 1
    while i < limit and source[i] in " \t\f\v\r":
        i += 1

    name_start = i
    while i < limit and _is_ident_char(source[i]):
        i += 1
    name = source[name_start:i]
    if not name:
        return source[start:i], i

    english = DIRECTIVES.get(name)
    if english is None and name in ENGLISH_DIRECTIVES:
        english = name
    if english is None:
        available = "、".join("#" + key for key in DIRECTIVES)
        raise 中文C错误(
            f"不认识的预处理指令「#{name}」。可用的有：{available}",
            source,
            start,
        )

    text = "#" + source[start + 1:name_start] + english

    if english == "include":
        j = i
        while j < limit and source[j] in " \t\f\v\r":
            j += 1
        if j < limit and source[j] in '<"':
            closing = ">" if source[j] == "<" else '"'
            end = source.find(closing, j + 1)
            if end < 0:
                raise 中文C错误("头文件名没有结束，少了一个 > 或 \\\"", source, j)
            header = source[j + 1:end]
            header = HEADERS.get(header, header)
            text += source[i:j] + source[j] + header + closing
            i = end + 1

    return text, i


def _declarator_ends_here(source: str, pos: int) -> bool:
    # 仅检查清晰的简单声明；逐个跳过注释，不跨过后续代码去寻找标点。
    while pos < len(source):
        if source[pos].isspace():
            pos += 1
        elif source.startswith("/*", pos):
            end = source.find("*/", pos + 2)
            if end < 0:
                return False
            pos = end + 2
        elif source.startswith("//", pos):
            pos = source.find("\n", pos + 2)
            if pos < 0:
                return False
        else:
            return source[pos] in "=;,[)"
    return False


def translate(source: str, *, collect_non_ascii: list[str] | None = None) -> str:
    """把中文 C 源码翻译成标准 C 源码。"""
    source = normalize_fullwidth(source)
    out: list[str] = []
    i, limit = 0, len(source)
    line_start = True
    in_directive = False
    after_type = False
    # 每层括号独立记录是否正在声明；函数实参、初值列表内的逗号不是新声明。
    declarations = [False]

    while i < limit:
        ch = source[i]

        if ch == "\n":
            if in_directive and not source.endswith(("\\", "\\\r"), 0, i):
                in_directive = False
                after_type = False
            out.append(ch)
            i += 1
            line_start = True
            continue

        if ch in " \t\r\f\v" or ch == "\u3000":
            out.append(" " if ch == "\u3000" else ch)
            i += 1
            continue

        if source.startswith("//", i):
            end = source.find("\n", i)
            end = limit if end < 0 else end
            out.append(source[i:end])
            i = end
            line_start = False
            continue

        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                raise 中文C错误("注释没有结束，少了一个 */", source, i)
            end += 2
            out.append(source[i:end])
            i = end
            # 块注释在预处理时相当于一个空格，内部换行也不开始新指令。
            continue

        if ch in "\"'":
            after_type = False
            end = _scan_quoted(source, i, ch)
            out.append(source[i:end])
            i = end
            line_start = False
            continue

        if ch == "#" and line_start:
            in_directive = True
            after_type = False
            text, i = _translate_directive(source, i)
            out.append(text)
            line_start = False
            continue

        if _is_ident_start(ch):
            end = i + 1
            while end < limit and _is_ident_char(source[end]):
                end += 1
            word = source[i:end]

            if (after_type and not in_directive and word in LIBRARY_FUNCTIONS
                    and _declarator_ends_here(source, end)):
                raise 中文C错误(f"「{word}」是库函数名（{LIBRARY_FUNCTIONS[word]}），请给变量换个名字", source, i)
            c_word = KEYWORDS.get(word, word)
            is_type = c_word.split()[-1] in _SCALAR_TYPES
            if (after_type and not in_directive and not is_type and c_word not in _QUALIFIERS
                    and _declarator_ends_here(source, end)):
                declarations[-1] = True
            after_type = is_type or (after_type and c_word in _QUALIFIERS)
            if word in KEYWORDS:
                out.append(KEYWORDS[word])
            else:
                prefix = _keyword_prefix(word)
                rest = word[len(prefix):] if prefix else ""
                if prefix in TYPE_KEYWORDS and rest.isascii():
                    raise 中文C错误(
                        f"「{word}」以类型关键字「{prefix}」开头，"
                        f"看起来是忘了加空格：{prefix} {rest}",
                        source,
                        i,
                    )
                if collect_non_ascii is not None and not word.isascii():
                    collect_non_ascii.append(word)
                out.append(word)

            i = end
            line_start = False
            continue

        if not in_directive:
            if ch in "([{":
                declarations.append(False)
            elif ch in ")]}" and len(declarations) > 1:
                declarations.pop()
            elif ch == ";":
                declarations[-1] = False
        after_type = (after_type and ch == "*") or (ch == "," and declarations[-1] and not in_directive)
        out.append(ch)
        i += 1
        line_start = False

    return "".join(out)


# ---------------------------------------------------------------------------
# 编译与运行
# ---------------------------------------------------------------------------

DIAGNOSTIC_RULES: list[tuple[str, str]] = [
    (r"expected ';' after", "这里少了一个分号「;」"),
    (r"use of undeclared identifier '([^']+)'", "「\\1」没有声明：请检查拼写或先声明再使用"),
    (r"expected ',' or ';' before", "这里少了一个分号「;」（也可能是逗号）"),
    (r"expected ';' at end", "这一行声明少了一个分号「;」"),
    (r"expected ';' before", "这里少了一个分号「;」"),
    (r"^expected '\)'(?: before|$)", "这里少了一个右括号「)」"),
    (r"expected '\(' before", "这里少了一个左括号「(」"),
    (r"expected declaration or statement at end of input",
     "文件末尾可能少了一个右花括号「}」"),
    (r"'([^']+)' undeclared", "「\\1」没有定义：是不是拼错了，或者忘了先声明？"),
    (r"implicit declaration of function '([^']+)'",
     "函数「\\1」没有声明：是不是忘了 #包含 对应的头文件？"),
    (r"format '([^']+)' expects argument of type '([^']+)'",
     "格式符「\\1」要求的是 \\2 类型的参数"),
    (r"unused variable '([^']+)'", "变量「\\1」定义了但一直没用过"),
    (r"control reaches end of non-void function",
     "这个函数要返回值，但有一条路径可能没有「返回」"),
    (r"too few arguments to function", "函数调用时给的参数比定义的少"),
    (r"too many arguments to function", "函数调用时给的参数比定义的多"),
    (r"redefinition of '([^']+)'", "「\\1」被重复定义了"),
    (r"stray '\\(?:[23][0-7]{2}|x[89a-fA-F][0-9a-fA-F])' in program",
     "编译器不接受这个非 ASCII 字节：请检查源码编码；若使用中文标识符，请使用 GCC 10 或更高版本"),
    (r"stray '\\' in program", "多了一个反斜杠「\\」"),
    (r"lvalue required", "赋值号左边必须是一个能存东西的变量"),
    (r"expected expression before", "这里缺一个值或表达式"),
    (r"invalid operands to binary", "这两个东西不能这样运算（类型不匹配）"),
    (r"expected identifier", "这里应该是一个名字"),
    (r"conflicting types for '([^']+)'", "「\\1」前后的声明类型不一致"),
    (r"^(?:(?:'return'|return) with no value|non-void function '[^']+' should return a value)\b",
     "这个函数需要返回值，请在「返回」后写一个值"),
    (r"^(?:(?:'return'|return) with a value|void function '[^']+' should not return a value)\b",
     "这个函数不应返回值，请改成「返回;」"),
    (r"assignment makes integer from pointer", "把指针当成整数赋值了"),
    (r"unterminated comment", "注释没有结束"),
]

_DIAG_LINE = re.compile(
    r"^(.+?):(\d+):(?:(\d+):)?\s*(fatal error|error|warning|note):\s*(.*)$"
)


# 用虚拟文件名区分主程序和恰好叫 prog.c 的外部文件。
_MAIN_UNIT = "<zhc-main>"


def _find_compiler() -> str:
    for name in ("gcc", "cc", "clang"):
        path = shutil.which(name)
        if path:
            return path
    raise 中文C错误("没找到 C 编译器（gcc / cc / clang）。请先装一个，或者只用默认模式看翻译结果。")


def _hidden_window() -> dict:
    """Windows 上别让 gcc / 程序弹出黑框。"""
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


_GCC_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})


_UCN = re.compile(r"\\(?:u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8}))")
_UNDECLARED = re.compile(r"^(?:use of undeclared identifier '([^']+)'|'([^']+)' undeclared\b)")


def _display_name(name: str) -> str:
    # GCC 在 C locale 下会用通用字符名表示中文。只还原标识符，不解码路径、原文或控制字符。
    def restore(match):
        value = int(match[1] or match[2], 16)
        if 128 <= value <= 0x10ffff and _is_ident_char(chr(value)):
            return chr(value)
        return match[0]
    return _UCN.sub(restore, name)


def _translate_message(message: str) -> str | None:
    # 只规范化匹配用的副本；未知报错、--详细 和结构化 raw 保留原文。
    # 文件名和用户写的 #error 内容不是编译器措辞，不替换其中的标点。
    if message == "#error" or message.startswith("#error "):
        return "预处理指令 #error：" + (message[6:].strip() or "源文件要求停止编译")
    missing = re.fullmatch(r"(.+): No such file or directory", message) or re.fullmatch(
        r"['‘](.+)['’] file not found", message)
    if missing:
        return f"找不到文件「{missing[1]}」：请检查文件名和包含路径。"
    message = message.translate(_GCC_QUOTES)
    if re.match(r"^(?:unknown type name 'bool'|use of undeclared identifier '(?:bool|true|false)'|'(?:bool|true|false)' undeclared)", message):
        return "使用「布尔」「真」「假」前，请检查文件开头是否有 #包含 <布尔文件>。"
    for pattern, chinese in DIAGNOSTIC_RULES:
        match = re.search(pattern, message)
        if not match:
            continue
        text = chinese
        for index, group in enumerate(match.groups(), 1):
            text = text.replace(f"\\{index}", _display_name(group))
        return text
    return None


def _input_address_hint(raw: str, line: str) -> str | None:
    # 仅对单个整数、单个变量且实际传了 int 的情况给出示范。指针类型不匹配时不能再加 &。
    warning = raw.translate(_GCC_QUOTES)
    expected = re.search(r"format '(%\d*[di])' expects argument of type 'int \*', but argument 2 has type 'int'", warning)
    if not expected and not re.search(r"format specifies type 'int \*' but the argument has type 'int'", warning):
        return None
    calls = re.findall(r'\b(输入|读入|scanf)\s*[(（]\s*["“](%\d*[di])["”]\s*[,，]\s*([^\W\d]\w*)\s*[)）]', line)
    # GCC 有时把源码中的 %4d 简写成 %d；改法仍要保留学生写的宽度。
    if len(calls) != 1 or (expected and calls[0][1][-1] != expected[1][-1]):
        return None
    function, spec, name = calls[0]
    return f'读取整数要告诉程序把数存在哪里。请检查「{name}」前是否少了 &，例如：{function}("{spec}", &{name})。'


def _print_warnings(stderr: str, verbose: bool, source_text: str = "") -> None:
    """只展示能给出具体改法的提醒；不把成功的编译说成失败。"""
    lines = source_text.splitlines() if stderr else []
    seen = set()
    for line in stderr.splitlines():
        match = _DIAG_LINE.search(line)
        if not match or match[4] != "warning":
            continue
        file, row, _, _, raw = match.groups()
        if re.search(r"assignment used as truth value|using the result of an assignment as a condition", raw):
            hint = "条件里的「=」是赋值。如果要判断是否相等，请用「==」。"
        elif "division by zero" in raw:
            hint = "除数不能是 0，请检查除法或取余运算。"
        elif "uninitialized" in raw:
            hint = "可能在赋值前就用了变量，请先给它一个初始值。"
        elif "-Wformat" in raw:
            source = lines[int(row) - 1] if file == _MAIN_UNIT and 0 < int(row) <= len(lines) else ""
            hint = (_input_address_hint(raw, source) or _translate_message(raw)
                    or "格式符和参数可能不匹配，请检查输入或输出的格式与参数。")
        elif "control reaches end of non-void function" in raw:
            hint = _translate_message(raw)
        else:
            continue
        where = "" if file == _MAIN_UNIT else file + " "
        message = f"提醒：{where}第 {row} 行：{hint}"
        if message not in seen:
            print(message, file=sys.stderr)
            seen.add(message)
    if verbose and stderr:
        print(stderr, end="" if stderr.endswith("\n") else "\n", file=sys.stderr)


def _unlocated_diagnostics(stderr: str) -> list[str]:
    """链接器通常不给源文件行号。认得的翻译，其他实质性报错不能吞掉。"""
    messages = []
    for raw in stderr.splitlines():
        if not raw.strip():
            continue
        symbol = re.search(r"undefined reference to [`'‘](.+?)['’](?:$|\s)", raw)
        if not symbol:
            symbol = re.search(r"(?:ld.lld|ld64.lld|lld-link)(?:\.exe)?: error: (?:undefined symbol|undefined reference): (.+)$", raw)
        if symbol:
            messages.append(f"链接失败：找不到「{_display_name(symbol[1])}」的定义；请检查拼写和参与链接的文件。")
        elif re.match(r"^Undefined symbols for architecture ", raw):
            messages.append("链接失败：以下符号没有找到定义。")
        elif re.match(r'^\s+"([^"]+)", referenced from:', raw):
            messages.append("找不到符号「" + raw.split('"', 2)[1] + "」的定义。")
        elif re.search(r"ld returned \d+ exit status|linker command failed with exit code", raw):
            if not messages:
                messages.append("链接失败（链接器原文）：" + raw)
        elif not ("in function " in raw.lower() and raw.endswith(":")):
            messages.append("编译器原文：" + raw)
    return list(dict.fromkeys(messages)) or ["编译失败（编译器没有给出具体信息）。"]


def _semicolon_example(lines: list[str], index: int, raw: str) -> tuple[str, bool]:
    """有的编译器指向语句末尾，有的指向下一条语句。只在有把握的行末示范。"""
    def statement(line: str) -> str:
        # 不能用 split("//")，字符串中也可能有网址。
        for part in _INPUT_PROTECTED.finditer(line):
            if part[0].startswith("//"):
                return line[:part.start()].strip()
        return line.strip()

    current = statement(lines[index - 1])
    previous = statement(lines[index - 2]) if index > 1 else ""

    def plausible(line: str) -> bool:
        if not line or line.endswith((";", "；", "。", "{", "}", "｛", "｝", ",", "，")):
            return False
        return bool(re.match(r"^(?:输出行?|打印行?|输入|读入|printf|scanf|puts)\s*[(（].*[)）]$", line)
                    or re.fullmatch(r"[\w\s*]+[=＝]\s*[\w.\-+]+", line))

    if "before" in raw and plausible(previous) and not plausible(current):
        return previous, True
    if plausible(current):
        return current, False
    return "", False


def _print_diagnostics(stderr: str, verbose: bool, source_text: str = "") -> None:
    source_lines = source_text.splitlines()
    errors = parse_diagnostics(stderr, source_text)
    seen = set()
    for item in errors:
        file, index = item["file"], item["line"]
        is_main = file == _MAIN_UNIT
        location = f"第 {index} 行" if is_main else f"{file} 第 {index} 行"
        if not is_main and item["column"]:
            location += f"第 {item['column']} 列"
        message = item["message"] if item["message"] != item["raw"] else "编译器原文：" + item["raw"]
        # 如同一行的 bool 和 true 均未定义，只显示一次相同的头文件建议。
        if (location, message) in seen:
            continue
        seen.add((location, message))
        print(f"{location}：{message}", file=sys.stderr)
        if is_main and 0 < index <= len(source_lines):
            example = ""
            if "少了一个分号" in message or "少了分号" in message:
                example, above = _semicolon_example(source_lines, index, item["raw"])
                if above:
                    print(f"    上一行 > {example}", file=sys.stderr)
            current = source_lines[index - 1].strip()
            if current:
                print(f"    > {current}", file=sys.stderr)
            if example:
                print(f"    试试改成 > {example};", file=sys.stderr)
    if errors:
        print(f"编译失败，共 {len(errors)} 个错误。", file=sys.stderr)
    else:
        for message in _unlocated_diagnostics(stderr):
            print(message, file=sys.stderr)
    if verbose and stderr:
        print("编译器完整原文：", file=sys.stderr)
        print(stderr, end="" if stderr.endswith("\n") else "\n", file=sys.stderr)


_INPUT_FUNCTIONS = {"scanf", "getchar", "fgets"}
_INPUT_PROTECTED = re.compile(r"//[^\n]*|/\*[\s\S]*?(?:\*/|$)|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'")
_INPUT_IDENT = r"[^\W\d]\w*"


def _input_macro_target(body: str) -> str | None:
    """仅识别对象式名字别名，或函数式宏直接转发的一次调用。"""
    if body.startswith("("):
        forward = re.fullmatch(rf"\(([^()]*)\)\s*({_INPUT_IDENT})\s*\([^()]*\)\s*", body)
        if forward and forward[2] not in re.findall(_INPUT_IDENT, forward[1]):
            return forward[2]
        return None
    name = body.strip()
    return name if re.fullmatch(_INPUT_IDENT, name) else None


def _needs_input(source: str) -> bool:
    """对已翻译的 C 按源码顺序判断；遇到调用才解析当时有效的本文件宏。"""
    source = re.sub(r"\\\r?\n", "", source)
    def mask(match: re.Match) -> str:
        text = match[0]
        return (" " if text.startswith("/") else "@") + "\n" * text.count("\n")

    aliases: dict[str, str | None] = {}
    previous = None
    for line in _INPUT_PROTECTED.sub(mask, source).splitlines():
        if line.lstrip().startswith("#"):
            definition = re.fullmatch(rf"\s*#\s*(define|undef)\s+({_INPUT_IDENT})(.*)", line)
            if definition:
                directive, name, body = definition.groups()
                if directive == "undef":
                    aliases.pop(name, None)
                else:
                    aliases[name] = _input_macro_target(body)
            previous = None
            continue
        for token in re.findall(r"\w+|[^\s]", line):
            if token == "(" and previous is not None:
                name, seen = previous, set()
                while name in aliases and name not in seen:
                    seen.add(name)
                    name = aliases[name]
                if name not in seen and name in _INPUT_FUNCTIONS:
                    return True
            previous = token
    return False


def _cache_key(preprocessed: bytes, compiler: str) -> str:
    try:
        stamp = str(os.path.getmtime(compiler))
    except OSError:
        stamp = ""
    digest = hashlib.sha256()
    for part in (CACHE_VERSION, compiler, stamp, *COMPILE_FLAGS, "-lm", os.environ.get("LIBRARY_PATH", "")):
        digest.update(part.encode("utf-8"))
        digest.update(b"\0")
    digest.update(preprocessed)
    return digest.hexdigest()[:40]


def _cache_path(key: str) -> str:
    suffix = ".exe" if os.name == "nt" else ""
    return os.path.join(CACHE_DIR, key + suffix)


def _cache_lookup(key: str) -> str | None:
    path = _cache_path(key)
    try:
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            return path
    except OSError:
        pass
    return None


def _prune_cache() -> None:
    try:
        entries = [entry for entry in os.scandir(CACHE_DIR) if entry.is_file() and not entry.name.endswith((".tmp", ".diag"))]
        if len(entries) <= CACHE_LIMIT:
            return
        entries.sort(key=lambda entry: entry.stat().st_mtime, reverse=True)
        for entry in entries[CACHE_LIMIT:]:
            try:
                os.unlink(entry.path)
                os.unlink(entry.path + ".diag")
            except OSError:
                pass
    except OSError:
        pass


def _cache_store(key: str, exe_path: str, diagnostics: bytes) -> None:
    try:
        os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
        destination = _cache_path(key)
        # 先写诊断再发布程序；缓存命中也必须显示同样的编译提醒。
        for suffix in (".diag", ""):
            fd, temporary = tempfile.mkstemp(dir=CACHE_DIR, suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as handle:
                    if suffix:
                        handle.write(diagnostics)
                    else:
                        with open(exe_path, "rb") as program:
                            shutil.copyfileobj(program, handle)
                if not suffix:
                    shutil.copymode(exe_path, temporary)
                os.replace(temporary, destination + suffix)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
        _prune_cache()
    except OSError:
        pass


def _compile_program(
    c_source: str, compiler: str, use_cache: bool = True, source_dir: str | None = None
) -> tuple[str | None, str | None, str | None, int, bool]:
    """返回 (exe, workdir, stderr, 退出码, 是否缓存命中)。"""
    source = (f'#line 1 "{_MAIN_UNIT}"\n' + c_source).encode("utf-8")
    flags = [compiler, *COMPILE_FLAGS]
    # w64devkit's linker may expand its own short path into an ANSI-unrepresentable name.
    # Supply its actual startup objects and libraries before the built-in search paths.
    private_gcc = os.environ.get("ZHC_PRIVATE_GCC", "")
    if os.name == "nt" and private_gcc and os.path.normcase(compiler) == os.path.normcase(private_gcc):
        kit = os.path.dirname(os.path.dirname(private_gcc)).replace("\\", "/")
        flags += [f"-B{kit}/lib/gcc/x86_64-w64-mingw32/16.2.0/", f"-B{kit}/lib/"]
    key = None
    preprocess_log = b""
    if use_cache:
        # 哈希和编译使用同一份展开结果；嵌套头文件、宏和搜索路径均由编译器解析。
        cpp = subprocess.run([*flags, "-E", "-x", "c", "-"],
                             input=source, cwd=source_dir, capture_output=True, **_hidden_window())
        if cpp.returncode:
            return None, None, decode_output(cpp.stderr), cpp.returncode, False
        preprocess_log = cpp.stderr
        key = _cache_key(cpp.stdout, compiler)
        cached = _cache_lookup(key)
        if cached:
            try:
                with open(cached + ".diag", "rb") as handle:
                    diagnostics = preprocess_log + handle.read()
            except OSError:
                pass  # 旧缓存或清理未完成：重新编译，不能默默漏掉提醒。
            else:
                return cached, None, decode_output(diagnostics), 0, True

    workdir = tempfile.mkdtemp(prefix="zhc-")
    exe_path = os.path.join(workdir, "prog.exe" if os.name == "nt" else "prog")
    with open(os.path.join(workdir, "prog.c"), "wb") as handle:
        handle.write(c_source.encode("utf-8"))
    if use_cache:
        intermediate = os.path.join(workdir, "prog.i")
        with open(intermediate, "wb") as handle:
            handle.write(cpp.stdout)
        inputs = [intermediate]
    else:
        inputs = ["-x", "c", "-"]
    compiled = subprocess.run(
        [*flags, *inputs, "-o", exe_path, "-lm"],
        input=None if use_cache else source, cwd=source_dir, capture_output=True, **_hidden_window(),
    )
    if compiled.returncode != 0:
        return None, workdir, decode_output(compiled.stderr), compiled.returncode, False

    if key is not None:
        _cache_store(key, exe_path, compiled.stderr)
    return exe_path, workdir, decode_output(preprocess_log + compiled.stderr), 0, False


_OUTPUT_LIMIT = 1024 * 1024
_OUTPUT_HINT = "程序输出超过 1 MiB，已停止。请检查循环是否有结束条件，输入用完后是否还在重复输出。"


class _OutputLimitExceeded(Exception):
    pass


def _run_bounded(exe: str, data: bytes | None, timeout: int | None) -> subprocess.CompletedProcess:
    """同时读取两路输出；不要等程序退出才检查大小。None 保留终端输入。"""
    buffers = [bytearray(), bytearray()]
    lock = threading.Lock()
    overflow = threading.Event()
    with subprocess.Popen([exe], stdin=subprocess.PIPE if data is not None else None,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_hidden_window()) as process:
        def drain(stream, buf):
            while chunk := stream.read1(32768):
                with lock:
                    if len(buffers[0]) + len(buffers[1]) + len(chunk) > _OUTPUT_LIMIT:
                        overflow.set()
                        process.kill()
                        return
                    buf.extend(chunk)

        def feed():
            try:
                with process.stdin:
                    process.stdin.write(data)
            except BrokenPipeError:
                pass  # 程序可以只读输入中的一部分。

        workers = [threading.Thread(target=drain, args=pair)
                   for pair in zip((process.stdout, process.stderr), buffers)]
        if data is not None:
            workers.append(threading.Thread(target=feed))
        for worker in workers:
            worker.start()
        try:
            process.wait(timeout=timeout)
        except BaseException as exc:
            process.kill()
            process.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                for worker in workers:
                    worker.join()
                exc.stdout, exc.stderr = map(bytes, buffers)
            raise
        for worker in workers:
            worker.join()
        if overflow.is_set():
            raise _OutputLimitExceeded
        return subprocess.CompletedProcess([exe], process.returncode, *map(bytes, buffers))


def _cleanup_build(directory: str | None) -> None:
    if not directory:
        return
    # Windows 偶尔在程序结束后短暂占用 exe；仅重试本次编译的临时目录。
    for delay in (0, 0.05, 0.15, 0.3):
        if delay:
            time.sleep(delay)
        try:
            shutil.rmtree(directory)
            return
        except FileNotFoundError:
            return
        except OSError:
            if os.name != "nt":
                return


def compile_and_run(
    c_source: str,
    *,
    verbose: bool = False,
    stdin_text: str | None = None,
    original_source: str = "",
    source_dir: str | None = None,
    use_cache: bool = True,
) -> int:
    compiler = _find_compiler()
    exe_path, workdir, compile_stderr, compile_code, cached = _compile_program(
        c_source, compiler, use_cache, source_dir
    )
    if exe_path is None:
        _print_diagnostics(compile_stderr or "", verbose, original_source)
        if verbose and workdir:
            print(f"（中间文件保留在 {workdir}）", file=sys.stderr)
        elif workdir:
            _cleanup_build(workdir)
        return compile_code

    _print_warnings(compile_stderr or "", verbose, original_source)
    if cached and verbose:
        print("（使用编译缓存）", file=sys.stderr)

    try:
        # 读键盘的程序在交互终端里不设超时；否则 10 秒兜底，防止死循环
        needs_input = _needs_input(c_source)
        interactive = sys.stdin.isatty()
        use_timeout = stdin_text is not None or not needs_input or not interactive
        run = _run_bounded(exe_path, None if stdin_text is None else stdin_text.encode("utf-8"),
                           10 if use_timeout else None)
    except _OutputLimitExceeded:
        print(_OUTPUT_HINT, file=sys.stderr)
        return 1
    except subprocess.TimeoutExpired:
        if needs_input and stdin_text is None:
            print("程序运行超过 10 秒：可能是在等键盘输入，可以用 --输入 提供。", file=sys.stderr)
        else:
            print("程序运行超过 10 秒，已经停止（是死循环吗？）", file=sys.stderr)
        return -1
    finally:
        _cleanup_build(workdir)

    output = normalize_newlines(decode_output(run.stdout))
    error_output = normalize_newlines(decode_output(run.stderr))
    if output:
        print(output, end="")
    if error_output:
        print(error_output, file=sys.stderr, end="")

    return run.returncode


_SIMPLE_DECL = re.compile(
    r"^\s*(?:整数|字符|单精度|双精度|布尔|int|char|float|double|bool)\s+([^\W\d]\w*)\s*(?=[=＝;；。\[【])",
)
_MISSING_COMMA = re.compile(
    r'^(?P<function>输出|打印|printf|输入|读入|scanf)\s*[(（]\s*(?:"(?:[^"\\]|\\.)*"|“[^”]*”)'
    r'(?P<gap>\s*)(?P<name>[^\W\d]\w*)\s*[)）]\s*[;；。]?$'
)


def _declaration_lines(source: str) -> list[str]:
    # 先按翻译器规则处理全角注释与引号，再遮住字面量和注释，保留原行号。
    try:
        normalized = normalize_fullwidth(source)
    except 中文C错误:
        return []
    return _INPUT_PROTECTED.sub(lambda m: ' ' + '\n' * m[0].count('\n'), normalized).splitlines()


def _source_hint(message: str, raw: str, line: str, row: int, code: list[str]) -> str:
    """只使用主程序的原始行，保留原始编译器消息供 --详细 查看。"""
    plain = raw.translate(_GCC_QUOTES)
    if plain.startswith("expected ')'"):
        match = _MISSING_COMMA.fullmatch(line)
        if match:
            if match['function'] in ('输入', '读入', 'scanf'):
                return '输入格式和变量之间可能少了逗号「,」。读整数时还要检查变量名前是否少了 &。'
            fixed = line[:match.start('gap')] + ', ' + line[match.end('gap'):]
            return f"格式和参数之间可能少了逗号「,」。试试改成：{fixed}"
    missing = _UNDECLARED.match(plain)
    if missing:
        name = _display_name(missing[1] or missing[2])
        if len(name) < 2 or name.isascii() or name not in line:
            return message
        # 只在当前代码块中找明显的简单声明；有多个近似名字时不猜。
        candidates = set()
        for n in range(min(row - 1, len(code)) - 1, -1, -1):
            if '{' in code[n] or '}' in code[n]:
                break
            decl = _SIMPLE_DECL.match(code[n])
            if decl and len(decl[1]) == len(name) and sum(a != b for a, b in zip(decl[1], name)) == 1:
                candidates.add(decl[1])
        if len(candidates) == 1:
            return f"「{name}」没有声明。你是不是想写「{next(iter(candidates))}」？"
    return message


def parse_diagnostics(stderr: str, source_text: str = "") -> list[dict]:
    """把 gcc 的报错行解析成结构化列表，供界面或测试使用。"""
    lines = source_text.splitlines()
    code = None
    items: list[dict] = []
    for raw_line in stderr.splitlines():
        match = _DIAG_LINE.search(raw_line)
        if not match:
            continue
        file, line_number, column, kind, message = match.groups()
        if "error" not in kind:
            continue
        chinese = _translate_message(message)
        if chinese and file == _MAIN_UNIT and 0 < int(line_number) <= len(lines):
            if code is None and "undeclared" in message:
                code = _declaration_lines(source_text)
            row = int(line_number)
            chinese = _source_hint(chinese, message, lines[row - 1].strip(), row, code or [])
        items.append(
            {
                "file": file,
                "line": int(line_number),
                "column": int(column) if column else 0,
                "message": chinese or message,
                "raw": message,
            }
        )
    return items


@contextmanager
def _prepare_source(source: str, use_cache: bool):
    """给出 (编译结果模板, 可执行文件)，离开上下文时回收本次编译目录。"""
    result: dict = {
        "ok": False,
        "stage": "",
        "line": 0,
        "message": "",
        "errors": [],
        "output": "",
        "stderr": "",
        "returncode": None,
        "c_code": "",
        "duration": 0.0,
        "cached": False,
    }

    try:
        c_code = translate(source)
    except 中文C错误 as error:
        result.update(
            stage="翻译",
            line=error.line,
            message=error.message,
        )
        yield result, None
        return

    result["c_code"] = c_code

    try:
        compiler = _find_compiler()
    except 中文C错误 as error:
        result.update(
            stage="编译",
            message=error.message,
        )
        yield result, None
        return

    exe_path, workdir, compile_stderr, _compile_code, cached = _compile_program(
        c_code, compiler, use_cache
    )
    try:
        if exe_path is None:
            errors = parse_diagnostics(compile_stderr or "", source)
            if errors:
                message = errors[0]["message"]
            else:
                message = "\n".join(_unlocated_diagnostics(compile_stderr or ""))
            result.update(
                stage="编译",
                errors=errors,
                message=message,
            )
        result["cached"] = cached
        yield result, exe_path
    finally:
        if workdir:
            _cleanup_build(workdir)


def _execute_prepared(prepared, stdin_text: str | None, started: float, reused: bool = False) -> dict:
    template, exe_path = prepared
    result = dict(template, reused=reused)
    if exe_path is not None:
        try:
            run = _run_bounded(exe_path, (stdin_text or "").encode("utf-8"), 10)
        except _OutputLimitExceeded:
            result.update(stage="运行", message=_OUTPUT_HINT)
        except subprocess.TimeoutExpired as error:
            result.update(
                stage="运行",
                output=normalize_newlines(decode_output(error.stdout or b"")),
                stderr=normalize_newlines(decode_output(error.stderr or b"")),
                message="程序运行超过 10 秒：可能是死循环，或一直在等输入。",
            )
        else:
            result.update(
                ok=run.returncode == 0,
                stage="完成" if run.returncode == 0 else "运行",
                message="" if run.returncode == 0 else f"程序以非零退出码 {run.returncode} 结束。",
                output=normalize_newlines(decode_output(run.stdout)),
                stderr=normalize_newlines(decode_output(run.stderr)),
                returncode=run.returncode,
            )
    result["duration"] = round(time.perf_counter() - started, 2)
    return result


def run_source(source: str, stdin_text: str | None = None, use_cache: bool = True) -> dict:
    """单次运行：翻译 → 编译或缓存检查 → 执行，不保留会话程序。"""
    started = time.perf_counter()
    with _prepare_source(source, use_cache) as prepared:
        return _execute_prepared(prepared, stdin_text, started)


class DesktopRuns:
    """快速试跑显式复用一次构建，不冒充已重新验证头文件的编译缓存。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._lease = ExitStack()
        self._source = None
        self._prepared = None
        self._closed = False

    def _discard(self):
        self._source = self._prepared = None
        self._lease.close()

    def close(self):
        with self._lock:
            self._closed = True
            self._discard()

    def _quick_build(self, source: str):
        # 调用方持锁直至用完可执行文件；相同源码在预编译和运行间共享构建。
        if self._prepared and self._source == source:
            if self._prepared[1] is None:
                # 交给紧接着的请求一次真实诊断，不必再编一遍同一份错误草稿。
                failed = self._prepared
                self._discard()
                return failed, False
            if os.path.isfile(self._prepared[1]):
                return self._prepared, True
        self._discard()
        prepared = self._lease.enter_context(_prepare_source(source, use_cache=False))
        if prepared[1] is None:
            self._discard()
        else:
            self._source, self._prepared = source, prepared
        return prepared, False

    def prepare(self, source: str) -> dict:
        # 后台任务不排队，不让旧草稿在一次主动运行后才开始编译。
        if not self._lock.acquire(blocking=False):
            return {"ok": False, "busy": True}
        try:
            if self._closed:
                raise RuntimeError("运行会话已关闭")
            prepared, _ = self._quick_build(source)
            if prepared[1] is None:
                self._source, self._prepared = source, prepared
            return {"ok": prepared[1] is not None}
        finally:
            self._lock.release()

    def run(self, source: str, stdin_text: str | None = None, *, use_cache=True, quick=False) -> dict:
        started = time.perf_counter()
        # 不允许并发请求在一个程序仍执行时删除它。普通运行有独立的编译目录。
        with self._lock:
            if self._closed:
                raise RuntimeError("运行会话已关闭")
            if quick:
                prepared, reused = self._quick_build(source)
                return _execute_prepared(prepared, stdin_text, started, reused)
            self._discard()
        return run_source(source, stdin_text, use_cache)


# ---------------------------------------------------------------------------
# 命令行
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        prog="zhc", description="中文 C 原型翻译器（中文关键字 → 标准 C）"
    )
    parser.add_argument("源文件", help="要翻译的 .zhc 或 .c 文件")
    parser.add_argument("-o", "--输出", help="把翻译结果写到这个文件")
    parser.add_argument("--运行", action="store_true", help="翻译后编译并运行")
    parser.add_argument("--输入", default=None,
                        help="运行前把这些文字喂给程序；用 \\n 表示换行")
    parser.add_argument("--竞赛", action="store_true",
                        help="检查能否导出到竞赛环境（ASCII 标识符）")
    parser.add_argument("--详细", action="store_true", help="保留编译器的英文原文")
    parser.add_argument("--无缓存", action="store_true",
                        help="每次重新编译，不使用编译缓存")
    parser.add_argument("--版本", action="version", version=f"zhc {VERSION}")
    args = parser.parse_args(argv)

    try:
        source = read_source(args.源文件)
    except OSError as error:
        print(f"打不开文件：{error}", file=sys.stderr)
        return 2

    non_ascii: list[str] = []
    try:
        c_code = translate(source, collect_non_ascii=non_ascii)
    except 中文C错误 as error:
        print(f"{args.源文件}:{error.line}:{error.column}: {error.message}",
              file=sys.stderr)
        if args.详细 and error.line:
            lines = source.splitlines()
            if 0 < error.line <= len(lines):
                print(f"    {lines[error.line - 1]}", file=sys.stderr)
        return 2

    if args.竞赛 and non_ascii:
        unique = list(dict.fromkeys(non_ascii))
        print("竞赛模式提醒：", file=sys.stderr)
        print("  下面这些名字不是 ASCII，评测机不一定接受，导出前请改成拼音或英文：",
              file=sys.stderr)
        print("  " + "、".join(unique), file=sys.stderr)

    if args.输出:
        with open(args.输出, "w", encoding="utf-8") as handle:
            handle.write(c_code)
        print(f"已写出 {args.输出}", file=sys.stderr)
    elif not args.运行:
        sys.stdout.write(c_code)

    if args.运行:
        stdin_text = None
        if args.输入 is not None:
            stdin_text = args.输入.replace("\\n", "\n")
        try:
            return compile_and_run(
                c_code,
                verbose=args.详细,
                stdin_text=stdin_text,
                original_source=source,
                source_dir=os.path.dirname(os.path.abspath(args.源文件)),
                use_cache=not args.无缓存,
            )
        except 中文C错误 as error:
            print(f"运行失败：{error.message}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
