# -*- coding: utf-8 -*-
"""压力测试：写一批覆盖不同语法点的中文 C 程序，逐个翻译、编译、运行、对输出。

用法：python tools/压力测试.py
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

CASES: list[tuple] = [
    (
        "算术与类型",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 a = 7;
    整数 b = 3;
    输出("%d %d %d\\n", a + b, a / b, a % b);
    输出("%.2f %d\\n", (单精度)a / b, (整数)求大小(整数));
    返回 0;
}
""",
        "10 2 1\n2.33 4",
    ),
    (
        "三目与字符",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 分数 = 85;
    字符 等级 = 分数 >= 90 ? 'A' : (分数 >= 60 ? 'B' : 'C');
    输出("%c\\n", 等级);
    返回 0;
}
""",
        "B",
    ),
    (
        "循环跳出继续",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 和 = 0;
    对于 (整数 i = 1; i <= 10; i = i + 1)
    {
        如果 (i == 3) 继续;
        如果 (i == 8) 跳出;
        和 = 和 + i;
    }
    输出("%d\\n", 和);
    返回 0;
}
""",
        "25",
    ),
    (
        "只要与先做",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 n = 5;
    只要 (n > 0)
    {
        输出("%d", n);
        n = n - 1;
    }
    输出("\\n");
    先做
    {
        n = n + 1;
    } 只要 (n < 3);
    输出("%d\\n", n);
    返回 0;
}
""",
        "54321\n3",
    ),
    (
        "递归阶乘",
        """#包含 <输入输出文件>

整数 阶乘(整数 n)
{
    如果 (n <= 1) 返回 1;
    返回 n * 阶乘(n - 1);
}

整数 主函数()
{
    输出("%d\\n", 阶乘(5));
    返回 0;
}
""",
        "120",
    ),
    (
        "数组求和",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 分数【5】 = {90, 85, 77, 60, 95};
    整数 和 = 0;
    循环 (整数 i = 0; i < 5; i = i + 1)
    {
        和 = 和 + 分数[i];
    }
    输出("%d %d\\n", 和, 和 / 5);
    返回 0;
}
""",
        "407 81",
    ),
    (
        "二维数组",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 表[2][3] = {{1, 2, 3}, {4, 5, 6}};
    整数 和 = 0;
    对于 (整数 i = 0; i < 2; i = i + 1)
    {
        对于 (整数 j = 0; j < 3; j = j + 1)
        {
            和 = 和 + 表[i][j];
        }
    }
    输出("%d\\n", 和);
    返回 0;
}
""",
        "21",
    ),
    (
        "指针交换",
        """#包含 <输入输出文件>

空 交换(整数 *a, 整数 *b)
{
    整数 t = *a;
    *a = *b;
    *b = t;
}

整数 主函数()
{
    整数 x = 1;
    整数 y = 2;
    交换(&x, &y);
    输出("%d %d\\n", x, y);
    返回 0;
}
""",
        "2 1",
    ),
    (
        "结构体与别名",
        """#包含 <输入输出文件>

类型别名 结构体 坐标
{
    整数 x;
    整数 y;
} 点;

整数 主函数()
{
    点 p = {3, 4};
    输出("%d %d\\n", p.x, p.y);
    返回 0;
}
""",
        "3 4",
    ),
    (
        "枚举与选择",
        """#包含 <输入输出文件>

枚举 颜色 { 红, 绿, 蓝 };

整数 主函数()
{
    枚举 颜色 c = 绿;
    选择 (c)
    {
        情况 红: 输出("红\\n"); 跳出;
        情况 绿: 输出("绿\\n"); 跳出;
        默认: 输出("蓝\\n");
    }
    返回 0;
}
""",
        "绿",
    ),
    (
        "字符串函数",
        """#包含 <输入输出文件>
#包含 <字符串文件>

整数 主函数()
{
    字符 名字[20] = "张三";
    字符 问候[40];
    复制字符串(问候, "你好，");
    连接字符串(问候, 名字);
    输出("%s %d\\n", 问候, 字符串长度(问候));
    返回 0;
}
""",
        "你好，张三 15",
    ),
    (
        "动态内存",
        """#包含 <输入输出文件>
#包含 <标准库文件>

整数 主函数()
{
    整数 *p = (整数 *)申请内存(3 * 求大小(整数));
    循环 (整数 i = 0; i < 3; i = i + 1)
    {
        p[i] = i + 1;
    }
    整数 和 = p[0] + p[1] + p[2];
    释放内存(p);
    输出("%d\\n", 和);
    返回 0;
}
""",
        "6",
    ),
    (
        "宏与条件编译",
        """#包含 <输入输出文件>

#定义 平方(x) ((x)*(x))
#如果未定义 调试
#定义 调试 0
#结束如果

整数 主函数()
{
    输出("%d %d\\n", 平方(5), 调试);
    返回 0;
}
""",
        "25 0",
    ),
    (
        "全角与中文标点",
        """＃包含《输入输出文件》

整数 主函数（）
｛
　　输出（“全角：％d＼n”，１＋２）。
　　返回 ０。
｝
""",
        "全角：3",
    ),
    (
        "引号嵌套",
        """#包含 <输入输出文件>

整数 主函数()
{
    输出（“他说“你好，世界！”\\n”）;
    返回 0;
}
""",
        "他说“你好，世界！”",
    ),
    (
        "位运算",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 a = 5;
    整数 b = 3;
    输出("%d %d %d\\n", a & b, a | b, a ^ b);
    返回 0;
}
""",
        "1 7 6",
    ),
    (
        "sizeof 三种类型",
        """#包含 <输入输出文件>

整数 主函数()
{
    输出("%d %d %d\\n", (整数)求大小(字符), (整数)求大小(整数), (整数)求大小(双精度));
    返回 0;
}
""",
        "1 4 8",
    ),
    (
        "常量与静态",
        """#包含 <输入输出文件>

整数 主函数()
{
    常量 整数 N = 3;
    静态 整数 计数 = 0;
    计数 = 计数 + N;
    输出("%d\\n", 计数);
    返回 0;
}
""",
        "3",
    ),
    (
        "逻辑与年龄",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 年龄 = 15;
    如果 (年龄 >= 12 && 年龄 <= 18)
    {
        输出("青少年\\n");
    }
    返回 0;
}
""",
        "青少年",
    ),
    (
        "指针遍历",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 数组[3] = {1, 2, 3};
    整数 *p = 数组;
    输出("%d %d\\n", *p, *(p + 2));
    返回 0;
}
""",
        "1 3",
    ),
    (
        "数学函数",
        """#包含 <输入输出文件>
#包含 <数学文件>

整数 主函数()
{
    输出("%d %.0f\\n", (整数)开方(16), 乘方(2, 10));
    返回 0;
}
""",
        "4 1024",
    ),
    (
        "字符指针",
        """#包含 <输入输出文件>

整数 主函数()
{
    字符 *s = "abc";
    输出("%c%c\\n", s[0], s[2]);
    返回 0;
}
""",
        "ac",
    ),
    (
        "goto 与中文标签",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 i = 0;
开始：
    i = i + 1;
    如果 (i < 3) 跳转 开始;
    输出("%d\\n", i);
    返回 0;
}
""",
        "3",
    ),
    (
        "结构体指针",
        """#包含 <输入输出文件>

类型别名 结构体 坐标
{
    整数 x;
    整数 y;
} 点;

整数 主函数()
{
    点 q = {3, 4};
    点 *p = &q;
    p->x = 10;
    输出("%d %d\\n", p->x, p->y);
    返回 0;
}
""",
        "10 4",
    ),
    (
        "函数指针",
        """#包含 <输入输出文件>

整数 加法(整数 a, 整数 b)
{
    返回 a + b;
}

整数 主函数()
{
    整数 (*运算)(整数, 整数) = 加法;
    输出("%d\\n", 运算(3, 4));
    返回 0;
}
""",
        "7",
    ),
    (
        "switch 穿透",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 n = 2;
    选择 (n)
    {
        情况 1: 输出("一\\n");
        情况 2: 输出("二\\n");
        情况 3: 输出("三\\n"); 跳出;
        默认: 输出("其他\\n");
    }
    返回 0;
}
""",
        "二\n三",
    ),
    (
        "多行宏",
        """#包含 <输入输出文件>

#定义 最大值(a, b) \\
    ((a) > (b) ? (a) : (b))

整数 主函数()
{
    输出("%d\\n", 最大值(3, 5));
    返回 0;
}
""",
        "5",
    ),
    (
        "转义与百分号",
        """#包含 <输入输出文件>

整数 主函数()
{
    输出("A\\tB\\\\C\\"D\\n");
    输出("%d%%\\n", 50);
    返回 0;
}
""",
        "A\tB\\C\"D\n50%",
    ),
    (
        "sizeof 字符串",
        """#包含 <输入输出文件>

整数 主函数()
{
    输出("%d\\n", (整数)求大小("你好"));
    返回 0;
}
""",
        "7",
    ),
    (
        "无符号回绕",
        """#包含 <输入输出文件>

整数 主函数()
{
    无符号字符 x = 255;
    x = x + 1;
    输出("%d\\n", (整数)x);
    返回 0;
}
""",
        "0",
    ),
    (
        "读入与输出",
        """#包含 <输入输出文件>

整数 主函数()
{
    整数 年龄 = 0;
    输入("%d", &年龄);
    输出("%d\\n", 年龄 + 1);
    返回 0;
}
""",
        "13",
        "12\n",
    ),
]


def one_case(
    name: str, source: str, expected: str, stdin_text: str | None = None
) -> bool:
    try:
        code = zhc.translate(source)
    except zhc.中文C错误 as error:
        print(f"失败  {name}")
        print(f"      翻译报错 第{error.line}行：{error.message}")
        return False

    with tempfile.TemporaryDirectory(
        prefix="zhc-stress-", ignore_cleanup_errors=True
    ) as folder:
        workdir = pathlib.Path(folder)
        c_path = workdir / "prog.c"
        exe_path = workdir / ("prog.exe" if os.name == "nt" else "prog")
        c_path.write_text(code, encoding="utf-8")

        compile_result = subprocess.run(
            [
                "gcc", "-std=c11", "-Wall", "-Wextra",
                "-finput-charset=UTF-8", "-fexec-charset=UTF-8",
                str(c_path), "-o", str(exe_path), "-lm",
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if compile_result.returncode != 0:
            print(f"失败  {name}")
            print(compile_result.stderr.strip()[:800])
            return False

        try:
            run = subprocess.run(
                [str(exe_path)],
                input=None if stdin_text is None else stdin_text.encode("utf-8"),
                capture_output=True,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            print(f"失败  {name}（运行超时）")
            return False

        actual = run.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n").strip()
        if actual == expected.strip():
            print(f"通过  {name}")
            return True

        print(f"失败  {name}")
        print(f"      预期：{expected!r}")
        print(f"      实际：{actual!r}")
        return False


def main() -> int:
    passed = 0
    for case in CASES:
        name, source, expected = case[0], case[1], case[2]
        stdin_text = case[3] if len(case) > 3 else None
        if one_case(name, source, expected, stdin_text):
            passed += 1
    print(f"\n{passed}/{len(CASES)} 通过")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
