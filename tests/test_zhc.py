# -*- coding: utf-8 -*-
"""zhc 词法器的最小测试集。运行：python tests/test_zhc.py"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import pathlib
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import zhc  # noqa: E402


class 翻译测试(unittest.TestCase):
    def test_行首块注释在两遍扫描中都等价于空格(self):
        for prefix in ("/* 注释 */", "/* 一\n二 */ /* 三 */", "／＊ 全角\n ＊／"):
            with self.subTest(prefix=prefix):
                self.assertTrue(zhc.translate(prefix + " ＃包含《输入输出。头文件》").endswith(" #include<stdio.h>"))
                self.assertNotIn("#include", zhc.translate("int a; " + prefix + " #包含《输入输出。头文件》"))
        self.assertIn("#define X /* 注释\n*/ 1", zhc.translate("#定义 X /* 注释\n*/ 1"))

    def test_基本关键字(self):
        self.assertEqual(zhc.translate("整数 a = 1;"), "int a = 1;")

    def test_字符串里不翻译(self):
        out = zhc.translate('打印("整数 如果 返回");')
        self.assertTrue(out.startswith("printf"))
        self.assertIn('"整数 如果 返回"', out)

    def test_字符字面量不翻译(self):
        out = zhc.translate("字符 c = '如';")
        self.assertEqual(out, "char c = '如';")

    def test_注释里不翻译(self):
        out = zhc.translate("// 整数 a\n整数 b;")
        self.assertIn("// 整数 a", out)
        self.assertIn("int b;", out)

    def test_头文件名(self):
        self.assertEqual(zhc.translate("#包含 <输入输出>\n"), "#include <stdio.h>\n")

    def test_英文指令原样保留(self):
        self.assertEqual(zhc.translate("#include <stdio.h>\n"), "#include <stdio.h>\n")

    def test_如果指令(self):
        out = zhc.translate('#如果 1\n输出("a");\n#结束如果\n')
        self.assertIn("#if 1", out)
        self.assertIn("#endif", out)

    def test_英文if指令(self):
        self.assertEqual(zhc.translate("#if 1\n#endif\n"), "#if 1\n#endif\n")

    def test_布尔类型(self):
        out = zhc.translate("布尔 旗 = 真;\n布尔 关 = 假;")
        self.assertIn("bool 旗 = true;", out)
        self.assertIn("bool 关 = false;", out)

    def test_布尔头文件(self):
        self.assertEqual(
            zhc.translate("#包含 <布尔文件>\n"),
            "#include <stdbool.h>\n",
        )

    def test_中英混写(self):
        out = zhc.translate("int 数 = 1; 整数 b = 2;")
        self.assertIn("int 数 = 1;", out)
        self.assertIn("int b = 2;", out)

    def test_否则如果(self):
        out = zhc.translate("如果 (a) {} 否则如果 (b) {} 否则 {}")
        self.assertIn("else if", out)
        self.assertIn("else", out)

    def test_对于循环(self):
        out = zhc.translate("对于 (整数 i = 0; i < 10; i++) {}")
        self.assertIn("for (int i = 0; i < 10; i++)", out)

    def test_关键字粘连会报错(self):
        with self.assertRaises(zhc.中文C错误) as ctx:
            zhc.translate("整数a = 1;")
        self.assertIn("空格", str(ctx.exception))

    def test_关键字开头的变量名(self):
        for name in ("循环次数", "返回值", "输出结果", "整数类型"):
            with self.subTest(name):
                self.assertEqual(
                    zhc.translate(f"整数 {name} = 1;"),
                    f"int {name} = 1;",
                )

    def test_输出输入别名(self):
        self.assertEqual(zhc.translate('输出("你好\\n");'), 'printf("你好\\n");')
        self.assertEqual(zhc.translate('输入("%d", &a);'), 'scanf("%d", &a);')
        self.assertEqual(zhc.translate('输出行("你好");'), 'puts("你好");')

    def test_语义名和习惯名都合法(self):
        self.assertEqual(
            zhc.translate("循环 (整数 i = 0; i < 3; i = i + 1) {}"),
            "for (int i = 0; i < 3; i = i + 1) {}",
        )
        self.assertEqual(zhc.translate("只要 (a > 0) {}"), "while (a > 0) {}")
        self.assertEqual(zhc.translate("先做 {} 当 (a);"), "do {} while (a);")
        self.assertEqual(zhc.translate("类型别名 整数 年龄;"), "typedef int 年龄;")
        self.assertEqual(zhc.translate("只读 整数 x = 1;"), "const int x = 1;")

    def test_未知单词原样保留(self):
        self.assertEqual(zhc.translate("整数 我的名字 = 1;"), "int 我的名字 = 1;")

    def test_英文源码不变(self):
        source = "int main(void) { return 0; }\n"
        self.assertEqual(zhc.translate(source), source)

    def test_收集非ASCII标识符(self):
        names: list[str] = []
        zhc.translate("整数 总数 = 0;", collect_non_ascii=names)
        self.assertIn("总数", names)
        self.assertNotIn("整数", names)

    def test_全角标点自动转换(self):
        self.assertEqual(zhc.translate("整数 a = 1；"), "int a = 1;")
        self.assertEqual(
            zhc.translate("如果（a ＞ 0）｛ 返回 1； ｝"),
            "if(a > 0){ return 1; }",
        )

    def test_中文引号自动转换(self):
        self.assertEqual(zhc.translate('打印（“你好”）；'), 'printf("你好");')

    def test_字符串里的全角不转换(self):
        out = zhc.translate('打印("你好，世界！")；')
        self.assertIn('"你好，世界！"', out)

    def test_字符串里的全角格式符(self):
        self.assertEqual(
            zhc.translate('输出（“得分：％d＼n”）；'),
            'printf("得分：%d\\n");',
        )

    def test_全角文字不应误作格式符(self):
        for text in ("进度 １００％", "文件夹 C：＼temp", "C：＼new＼readme", "折扣％，价格"):
            self.assertEqual(zhc.translate(f'输出行("{text}");'), f'puts("{text}");')
        self.assertEqual(zhc.translate('输出("％02d％％＼n",5);'), 'printf("%02d%%\\n",5);')

    def test_同一声明中的库函数名(self):
        for src in ("整数 年龄 = 0, 时间 = 1;", "int x, /*...*/ *输出;", "整数 x[2] = {1,2}, 输入;",
                    "整数 x = f(1,2), y = 1, 时间;", "循环(整数 i=0, 时间=0; i<3; i++){}"):
            with self.subTest(src=src), self.assertRaisesRegex(zhc.中文C错误, "库函数名"):
                zhc.translate(src)
        for src in ("整数 x = f(a, 时间);", "整数 x = (a, 时间);", "整数 x; f(a, 时间);",
                    "整数 x[] = {a, 时间};", "foo((整数)a, 时间);", "foo(a, 输出);"):
            self.assertIn("time" if "时间" in src else "printf", zhc.translate(src))

    def test_注释里的全角不转换(self):
        out = zhc.translate("// 全角，注释！\n整数 a = 1；")
        self.assertIn("// 全角，注释！", out)
        self.assertIn("int a = 1;", out)

    def test_全角数字和字母(self):
        self.assertEqual(zhc.translate("整数 Ａ = １２;"), "int A = 12;")

    def test_全角注释标记(self):
        self.assertEqual(zhc.translate('打印("x");／／ 注释'), 'printf("x");// 注释')

    def test_全角井号指令(self):
        self.assertEqual(zhc.translate("＃包含 <输入输出>\n"), "#include <stdio.h>\n")

    def test_中文输入法原文(self):
        source = (
            "＃包含《输入输出》\n"
            "\n"
            "整数 主函数（）\n"
            "｛\n"
            "　　输出（“你好，世界！”）；\n"
            "　　返回 ０；\n"
            "｝\n"
        )
        code = zhc.translate(source)
        self.assertIn("int main()", code)
        self.assertIn('printf("你好，世界！");', code)

    def test_引号里套引号(self):
        self.assertEqual(
            zhc.translate('输出（“他说“你好””）；'),
            'printf("他说“你好”");',
        )
        self.assertEqual(
            zhc.translate('输出("他说“你好”")；'),
            'printf("他说“你好”");',
        )

    def test_完整头文件名(self):
        self.assertEqual(
            zhc.translate("＃包含《输入输出文件》\n"), "#include<stdio.h>\n"
        )
        self.assertEqual(
            zhc.translate("＃包含《数学文件》\n"), "#include<math.h>\n"
        )
        self.assertEqual(
            zhc.translate("＃包含《输入输出。文件》\n"), "#include<stdio.h>\n"
        )

    def test_头文件没结束会报错(self):
        with self.assertRaises(zhc.中文C错误):
            zhc.translate("＃包含 <输入输出")

    def test_书名号和方头括号(self):
        self.assertEqual(zhc.translate("＃包含《输入输出》\n"), "#include<stdio.h>\n")
        self.assertEqual(
            zhc.translate("整数 分数【3】 ＝ ｛１，２，３｝；"),
            "int 分数[3] = {1,2,3};",
        )

    def test_角括号引号(self):
        self.assertEqual(zhc.translate("输出（「你好」）；"), 'printf("你好");')
        self.assertEqual(zhc.translate("输出（『你好』）；"), 'printf("你好");')
        self.assertEqual(
            zhc.translate("输出（「他说『你好』」）；"),
            'printf("他说『你好』");',
        )

    def test_其他中文括号和中点(self):
        self.assertEqual(zhc.translate("整数 a〔3〕；"), "int a[3];")
        self.assertEqual(zhc.translate("单精度 x ＝ ３·１４；"), "float x = 3.14;")

    def test_例子都能翻译(self):
        examples = pathlib.Path(__file__).resolve().parents[1] / "examples"
        for path in examples.glob("*.zhc"):
            with self.subTest(path.name):
                code = zhc.translate(path.read_text(encoding="utf-8"))
                self.assertIn("main", code)

    def test_CRLF换行保留(self):
        self.assertEqual(zhc.translate("整数 a = 1;\r\n"), "int a = 1;\r\n")

    def test_全角空格当空格(self):
        self.assertEqual(zhc.translate("整数\u3000a = 1;"), "int a = 1;")

    def test_注释没结束会报错(self):
        with self.assertRaises(zhc.中文C错误):
            zhc.translate("/* 没写完")

    def test_不认识的指令会报错(self):
        with self.assertRaises(zhc.中文C错误):
            zhc.translate("#abc\n")

    def test_注释和字符串里的scanf不算输入(self):
        self.assertFalse(zhc._needs_input('// scanf("%d", &a);\n'))
        self.assertFalse(zhc._needs_input('printf("scanf");'))
        self.assertTrue(zhc._needs_input('scanf("%d", &a);'))

    def test_输入检测与扩展共享用例(self):
        import json

        fixture = pathlib.Path(__file__).with_name("input-detection.json")
        for label, source, expected in json.loads(fixture.read_text(encoding="utf-8")):
            with self.subTest(label=label):
                self.assertEqual(zhc._needs_input(zhc.translate(source)), expected)

    def test_版本与扩展一致(self):
        import json

        package = (
            pathlib.Path(__file__).resolve().parents[1]
            / "vscode-zhc"
            / "package.json"
        )
        data = json.loads(package.read_text(encoding="utf-8"))
        self.assertEqual(zhc.VERSION, data["version"])


class 诊断测试(unittest.TestCase):
    def test_来源位置与主程序摘行不能串用(self):
        import contextlib
        import io

        for file, position, column in [(r"C:\项目 A\prog.c", "2:4", 4), ("prog.c", "2", 0)]:
            with self.subTest(file=file):
                raw = "expected ';' before 'return'"
                stderr = f"{file}:{position}: error: {raw}"
                [item] = zhc.parse_diagnostics(stderr)
                self.assertEqual((item["file"], item["line"], item["column"], item["raw"]), (file, 2, column, raw))
                out = io.StringIO()
                with contextlib.redirect_stderr(out):
                    zhc._print_diagnostics(stderr, False, "错误摘行一\n错误摘行二")
                self.assertIn(f"{file} 第 2 行", out.getvalue())
                self.assertNotIn("错误摘行", out.getvalue())

    def test_未定位诊断保留符号或原文(self):
        for left, right in [("`", "'"), ("'", "'"), ("‘", "’")]:
            raw = f"ld: x.o: undefined reference to {left}加分{right}\ncollect2: error: ld returned 1 exit status"
            [msg] = zhc._unlocated_diagnostics(raw)
            self.assertIn("找不到「加分」的定义", msg)
        for raw in ['ld.lld: error: undefined symbol: 加分', 'Undefined symbols for architecture arm64:\n  "_加分", referenced from:']:
            self.assertIn("加分」的定义", "\n".join(zhc._unlocated_diagnostics(raw)))
        self.assertEqual(zhc._unlocated_diagnostics("ld: unknown ‘苹果’"), ["编译器原文：ld: unknown ‘苹果’"])
        self.assertIn("‘苹果’", zhc._translate_message("#error ‘苹果’"))
        for raw in ["苹果.h: No such file or directory", "'苹果.h' file not found"]:
            self.assertIn("找不到文件「苹果.h」", zhc._translate_message(raw))

    def test_缺分号在两种引号下都有中文和上下文(self):
        import contextlib
        import io

        for left, right in [("'", "'"), ("‘", "’")]:
            with self.subTest(left=left):
                raw = f"expected {left},{right} or {left};{right} before {left}printf{right}"
                stderr = f"{zhc._MAIN_UNIT}:6:5: error: " + raw
                [item] = zhc.parse_diagnostics(stderr)
                self.assertIn("少了一个分号", item["message"])
                self.assertEqual((item["line"], item["column"], item["raw"]), (6, 5, raw))
                out = io.StringIO()
                with contextlib.redirect_stderr(out):
                    zhc._print_diagnostics(stderr, True, "\n" * 4 + "整数 a = 1\n打印();")
                self.assertIn("上一行 > 整数 a = 1", out.getvalue())
                self.assertIn(stderr, out.getvalue())

    def test_标识符显示中文但保留诊断原文(self):
        for name in [r'\U00005e74\U00004ee4', r'\u5e74\u4ee4', '年令']:
            raw = f"'{name}' undeclared (first use in this function)"
            source = '整数 年龄 = 12;\n输出("%d", 年令);'
            [item] = zhc.parse_diagnostics(f'{zhc._MAIN_UNIT}:2:12: error: {raw}', source)
            self.assertIn('「年令」', item['message'])
            self.assertIn('「年龄」', item['message'])
            self.assertEqual(item['raw'], raw)
            [header] = zhc.parse_diagnostics(f'other.h:2:12: error: {raw}', source)
            self.assertNotIn('年龄', header['message'])
        for name in [r'\U00110000', r'\ud800', r'\u000a']:
            self.assertIn(name, zhc._translate_message(f"'{name}' undeclared"))
        for text in [r'#error \u5e74', r'\u5e74.h: No such file or directory']:
            self.assertIn(r'\u5e74', zhc._translate_message(text))
        raw = r"'\U00005e74\U00004ee4' undeclared"
        for earlier in ['// 整数 年龄;', '整数 年龄;\n整数 年级;', '输出("整数 年龄;");',
                        '／＊\n整数 年龄;\n＊／', '{\n整数 年龄;\n}']:
            source = earlier + '\n输出("%d", 年令);'
            [item] = zhc.parse_diagnostics(f'{zhc._MAIN_UNIT}:{len(source.splitlines())}:3: error: {raw}', source)
            self.assertNotIn('年龄', item['message'])

    def test_分号区分语句末尾和下一行(self):
        import contextlib
        import io
        for row in (2, 3):
            raw = f"{zhc._MAIN_UNIT}:{row}:5: error: expected ';' before 'printf'"
            source = '{\n    输出("你好")\n    输出("世界");\n}'
            out = io.StringIO()
            with contextlib.redirect_stderr(out):
                zhc._print_diagnostics(raw, True, source)
            result = out.getvalue()
            self.assertIn('输出("你好");', result)
            self.assertNotIn('上一行 > {', result)
            self.assertNotIn('输出("世界");;', result)
            self.assertIn(raw, result)

    def test_输出少逗号不误报括号(self):
        raw = r"expected ')' before '\U00005e74\U00009f84'"
        for call in ['输出', 'printf']:
            source = f'{call}("%d" 年龄);'
            [item] = zhc.parse_diagnostics(f'{zhc._MAIN_UNIT}:1:1: error: {raw}', source)
            self.assertIn('逗号', item['message'])
            self.assertIn(f'{call}("%d", 年龄);', item['message'])
            self.assertNotIn('右括号', item['message'])
            self.assertEqual(item['raw'], raw)
        for source in ['输出("%d", 年龄;', '输出("你好";', '如果 (分数 > 90 {']:
            [item] = zhc.parse_diagnostics(f'{zhc._MAIN_UNIT}:1:1: error: {raw}', source)
            self.assertIn('右括号', item['message'])

        [item] = zhc.parse_diagnostics(f'{zhc._MAIN_UNIT}:1:1: error: {raw}', '输入("%d" 年龄);')
        self.assertIn('逗号', item['message'])
        self.assertIn('&', item['message'])
        self.assertNotIn('输入("%d", 年龄)', item['message'])

    def test_分号提示不会插到注释里(self):
        for line in ['输出("http://abc") // 说明', '输出("http://abc")']:
            self.assertEqual(zhc._semicolon_example([line], 1, "expected ';' before"),
                             ('输出("http://abc")', False))

    def test_缺少布尔头文件(self):
        for raw in ["unknown type name 'bool'", "'true' undeclared", 'use of undeclared identifier ‘false’']:
            self.assertIn('#包含 <布尔文件>', zhc._translate_message(raw))

    def test_输入漏地址符只在明确时提示(self):
        import contextlib
        import io
        warning = "format '%4d' expects argument of type 'int *', but argument 2 has type 'int' [-Wformat=]"
        def display(source, raw=warning, name=zhc._MAIN_UNIT):
            output = io.StringIO()
            with contextlib.redirect_stderr(output):
                zhc._print_warnings(f'{name}:1:1: warning: {raw}', False, source)
            return output.getvalue()
        self.assertIn('输入("%4d", &年龄)', display('如果 (输入("%4d", 年龄) != 1)'))
        self.assertIn('输入("%4d", &年龄)', display('输入("%4d", 年龄);', warning.replace('%4d', '%d')))
        self.assertNotIn('&年龄', display('输入("%4d", 年龄);', name='other.h'))
        self.assertNotIn('&年龄', display('输出("%4d", 年龄);'))
        self.assertNotIn('&年龄', display('输入("%4d", 年龄);', warning.replace("has type 'int'", "has type 'double *'")))
        self.assertNotIn('&&', display('输入("%4d", &年龄);'))

    def test_真实编译器提示输入缺地址符(self):
        # 只调用编译器，绝不执行把整数当地址的程序。
        source = '#包含 <输入输出文件>\n整数 主函数(){\n整数 年龄 = 0;\n如果 (0) 输入("%4d", 年龄);\n返回 0;\n}'
        _, build, stderr, code, _ = zhc._compile_program(zhc.translate(source), zhc._find_compiler(), False)
        if build:
            self.addCleanup(zhc._cleanup_build, build)
        self.assertEqual(code, 0, stderr)
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            zhc._print_warnings(stderr, True, source)
        self.assertIn('输入("%4d", &年龄)', out.getvalue())
        self.assertIn(stderr, out.getvalue())

    def test_返回值诊断不能把有值与无值说反(self):
        for token in ("return", "'return'", "‘return’"):
            for detail, expected in (
                ("with no value, in function returning non-void", "这个函数需要返回值"),
                ("with a value, in function returning void", "这个函数不应返回值"),
            ):
                with self.subTest(token=token, detail=detail):
                    raw = f"{token} {detail} [-Wreturn-mismatch]"
                    [item] = zhc.parse_diagnostics("prog.c:2:3: error: " + raw)
                    self.assertIn(expected, item["message"])
                    self.assertEqual(item["raw"], raw)

    def test_clang返回值诊断(self):
        for raw, expected in (
            ("non-void function 'main' should return a value [-Wreturn-type]", "这个函数需要返回值"),
            ("void function 'f' should not return a value [-Wreturn-type]", "这个函数不应返回值"),
        ):
            with self.subTest(raw=raw):
                [item] = zhc.parse_diagnostics("prog.c:1:2: error: " + raw)
                self.assertIn(expected, item["message"])
                self.assertEqual(item["raw"], raw)

    def test_真实编译器返回值诊断(self):
        # 旧 GCC 可只发警告；只在测试中升级，保证两种情况都走真实错误处理路径。
        with mock.patch.object(zhc, "COMPILE_FLAGS", [*zhc.COMPILE_FLAGS, "-Werror"]):
            for source, expected in (
                ("整数 主函数(){ 返回; }", "这个函数需要返回值"),
                ("空 f(){ 返回 1; } 整数 主函数(){ 返回 0; }", "这个函数不应返回值"),
            ):
                with self.subTest(source=source):
                    result = zhc.run_source(source, use_cache=False)
                    self.assertEqual(result["stage"], "编译")
                    self.assertIn(expected, result["message"])

    def test_未知报错保留原始引号(self):
        text = "unrecognized example ‘苹果’"
        [item] = zhc.parse_diagnostics("prog.c:2:3: error: " + text)
        self.assertEqual((item["message"], item["raw"]), (text, text))

    def test_旧编译器高位字节提示不误判其他字符(self):
        for byte in (r"stray '\346' in program", r"stray ‘\xE8’ in program"):
            message = zhc._translate_message(byte)
            self.assertIn("GCC 10", message or "")
            self.assertIn("编码", message or "")
        self.assertIsNone(zhc._translate_message("stray '@' in program"))
        self.assertIsNone(zhc._translate_message(r"stray '\012' in program"))
        self.assertIn("反斜杠", zhc._translate_message(r"stray '\' in program"))

    def test_中文库名声明(self):
        for src in ("整数 时间 = 1;", "int /* 注释 */ 输出;", "字符 * 输入[3];", "空 f(整数 时间) {}"):
            with self.subTest(src=src), self.assertRaisesRegex(zhc.中文C错误, "库函数名"):
                zhc.translate(src)
        self.assertIn("time(0)", zhc.translate("整数 主函数(){返回 时间(0);}"))
        self.assertEqual(zhc.translate("整数 时间戳 = 1;"), "int 时间戳 = 1;")
        self.assertIn("sizeof(int) * time(0)", zhc.translate("求大小(整数) * 时间(0)"))
        self.assertIn("#define DECL int time", zhc.translate("#定义 DECL 整数 时间"))

    @unittest.skipUnless(sys.platform.startswith("linux"), "在 Linux CI 对真实 GCC 验证两种 locale")
    def test_真实gcc两种locale均给出中文提示(self):
        import subprocess

        root = pathlib.Path(__file__).resolve().parents[1]
        for name in ("C", "C.UTF-8"):
            with self.subTest(locale=name):
                env = dict(os.environ, LC_ALL=name, LANGUAGE="", PYTHONUTF8="1")
                subprocess.run([sys.executable, "-c", "import locale;locale.setlocale(locale.LC_ALL, '')"], env=env, check=True)
                p = subprocess.run([sys.executable, "zhc.py", "tests/错误-少分号.zhc", "--运行", "--无缓存"],
                                   cwd=root, env=env, capture_output=True, text=True, encoding="utf-8")
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("第 6 行：这里少了一个分号", p.stderr)
                self.assertIn("上一行 > 整数 a = 1", p.stderr)


class 读取测试(unittest.TestCase):
    def _临时文件(self, data: bytes) -> str:
        handle, path = tempfile.mkstemp(suffix=".zhc")
        os.close(handle)
        with open(path, "wb") as file:
            file.write(data)
        self.addCleanup(os.unlink, path)
        return path

    def test_读取GBK文件(self):
        path = self._临时文件("整数 a = 1;\n".encode("gbk"))
        self.assertEqual(zhc.read_source(path), "整数 a = 1;\n")

    def test_读取带BOM的UTF8(self):
        path = self._临时文件("整数 a = 1;\n".encode("utf-8-sig"))
        self.assertEqual(zhc.read_source(path), "整数 a = 1;\n")

    def test_解码UTF8输出(self):
        self.assertEqual(zhc.decode_output("你好".encode("utf-8")), "你好")

    def test_解码GBK输出(self):
        self.assertEqual(zhc.decode_output("你好".encode("gbk")), "你好")

    def test_输出换行归一(self):
        self.assertEqual(zhc.normalize_newlines("a\r\nb\r\n"), "a\nb\n")


class 课堂输入测试(unittest.TestCase):
    root = pathlib.Path(__file__).resolve().parents[1]

    def check_example(self, name, cases):
        source = (self.root / '教学' / '例子' / name).read_text('utf-8')
        self.assertTrue(zhc._needs_input(zhc.translate(source)))
        with zhc._prepare_source(source, use_cache=False) as prepared:
            for given, expected in cases:
                with self.subTest(name=name, given=given):
                    result = zhc._execute_prepared(prepared, given, 0)
                    self.assertTrue(result['ok'], result['message'])
                    self.assertEqual(result['output'], expected + '\n')

    def test_单个整数拒绝小数后缀及溢出(self):
        age = '第03课-问候.zhc'
        self.assertEqual((self.root / '我的中文C/04-问年龄.zhc').read_text('utf-8'),
                         (self.root / '教学' / '例子' / age).read_text('utf-8'))
        for name, upper, zero, top in [(age, 150, '明年你就 1 岁了。', '明年你就 151 岁了。'),
                                      ('第04课-及格.zhc', 100, '不及格', '及格'),
                                      ('第05课-等级.zhc', 100, '不及格', '优秀')]:
            prompt = '你今年几岁？' if name == age else '请输入分数：'
            error = prompt + f'请输入 0 到 {upper} 的整数，例如 {12 if name == age else 85}。'
            invalid = ['', '１２', '-1', str(upper + 1), '12.5', '100.5', '90abc', '1 2', '9' * 40, '00001']
            self.check_example(name, [('0', prompt + zero), (f' +{upper} \t\r\n', prompt + top),
                                      *[(given, error) for given in invalid]])

    def test_统计按人数读完整整数(self):
        prompt = '要统计几个人的成绩？'
        first = prompt + '第 1 个成绩：'
        second = first + '第 2 个成绩：'
        error = '成绩须为 0 到 100 的整数。'
        self.check_example('第10课-成绩统计.zhc', [
            *[(given, prompt + '人数须为 1 到 100 的整数。')
              for given in ['', '0', '101', '12.5', '100.5', '90abc', '9' * 40, '00001 90', '2+70 80']],
            ('2 7.5 100', first + error), ('2 70abc 100', first + error),
            *[('2 70 ' + given, second + error)
              for given in ['', '100.5', '90abc', '100 abc', '101', '90 80', '9' * 40, '00001']],
            ('2\n70\n100\n', second + '平均分 85，最高分 100'),
            ('2 70\t100  ', second + '平均分 85，最高分 100'),
            ('100 ' + '100 ' * 100, prompt + ''.join(f'第 {n} 个成绩：' for n in range(1, 101)) + '平均分 100，最高分 100'),
        ])


class 编译测试(unittest.TestCase):
    def test_警告保留位置且不影响成功运行(self):
        import contextlib
        import io
        source = '#包含 <输入输出文件>\n整数 主函数(){整数 x=5; 如果(x = 0) 返回 1; 输出("ok"); 返回 0;}'
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(zhc, 'CACHE_DIR', tmp):
            for cache, verbose in ((False, True), (True, False), (True, True)):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
                    code = zhc.compile_and_run(zhc.translate(source), use_cache=cache, verbose=verbose)
                self.assertEqual((code, stdout.getvalue()), (0, 'ok'), stderr.getvalue())
                self.assertIn('提醒：第 2 行', stderr.getvalue())
                self.assertIn('「==」', stderr.getvalue())
                if cache and verbose:
                    self.assertIn('使用编译缓存', stderr.getvalue())
            clean = io.StringIO()
            with contextlib.redirect_stderr(clean), contextlib.redirect_stdout(io.StringIO()):
                zhc.compile_and_run(zhc.translate(source.replace('x = 0', 'x == 0')))
            self.assertEqual(clean.getvalue(), '')

    def test_两路输出合计超限后停止(self):
        # 每路都不足 1 MiB，两路合计超过限额。即使限制失效也不会无限输出。
        source = '#包含 <输入输出文件>\n整数 主函数(){循环(整数 i=0; i<60000; i++){输出("1234567890"); fputs("abcdefghij",stderr);}}'
        run = zhc.run_source(source)
        self.assertFalse(run['ok'])
        self.assertIn('输出超过', run['message'])
        self.assertIsNone(run['returncode'])

    def test_猜数字输入耗尽不能刷屏(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / 'examples/猜数字.zhc').read_text('utf-8')
        # 固定答案，确保猜错后确实再读一次，而非偶然猜中。
        self.assertIn('随机数() % 100 + 1', source)
        source = source.replace('随机数() % 100 + 1', '42')
        with zhc._prepare_source(source, use_cache=False) as prepared:
            for given, expected in [('', '没有更多数字'), ('十二', '没有更多数字'), ('1', '没有更多数字'),
                                    ('0', '请输入 1 到 100'), ('10 42', '猜对了！你用了 2 次')]:
                with self.subTest(given=given):
                    result = zhc._execute_prepared(prepared, given, 0)
                    self.assertTrue(result['ok'], result['message'])
                    self.assertIn(expected, result['output'])
                    self.assertLess(len(result['output']), 200)

    def test_缓存键随源码变化(self):
        self.assertNotEqual(
            zhc._cache_key(b"int a;", "gcc"),
            zhc._cache_key(b"int b;", "gcc"),
        )

    def test_编译缓存命中(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(zhc, "CACHE_DIR", folder):
            source = "int main(){return 0;}"
            first = zhc.run_source(source)
            second = zhc.run_source(source)
            self.assertTrue(first["ok"], first["message"])
            self.assertFalse(first["cached"])
            self.assertTrue(second["cached"])
            self.assertEqual(second["returncode"], 0)

    def test_嵌套头文件改变或删除时不能命中旧缓存(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "outer.h").write_text('#include "value.h"', encoding="utf-8")
            header = root / "value.h"
            source = '#include <outer.h>\nint main(){return VALUE;}'
            with mock.patch.dict(os.environ, CPATH=tmp), mock.patch.object(zhc, "CACHE_DIR", str(root / "cache")):
                for value in (1, 2):
                    header.write_text(f"#define VALUE {value}", encoding="utf-8")
                    result = zhc.run_source(source)
                    self.assertFalse(result["cached"])
                    self.assertEqual(result["returncode"], value, result["message"])
                self.assertTrue(zhc.run_source(source)["cached"])
                header.unlink()
                self.assertEqual(zhc.run_source(source)["stage"], "编译")

    def test_没有编译器时给中文提示(self):
        from unittest import mock

        with mock.patch("shutil.which", return_value=None):
            with self.assertRaises(zhc.中文C错误) as ctx:
                zhc._find_compiler()
        self.assertIn("编译器", str(ctx.exception))

    def test_没有编译器时main不崩溃(self):
        import contextlib
        import io
        import os
        import tempfile
        from unittest import mock

        handle, path = tempfile.mkstemp(suffix=".zhc")
        os.close(handle)
        with open(path, "w", encoding="utf-8") as file:
            file.write("整数 主函数() { 返回 0; }")
        try:
            stderr = io.StringIO()
            with mock.patch("shutil.which", return_value=None), \
                    contextlib.redirect_stderr(stderr):
                code = zhc.main([path, "--运行"])
        finally:
            os.unlink(path)

        self.assertEqual(code, 2)
        self.assertIn("运行失败", stderr.getvalue())

    def test_隐藏窗口参数(self):
        import subprocess

        flags = zhc._hidden_window()
        if os.name == "nt":
            self.assertEqual(flags.get("creationflags"), subprocess.CREATE_NO_WINDOW)
        else:
            self.assertEqual(flags, {})

    def test_快速试跑仅复用本会话且重新读取输入(self):
        code = '#包含 <输入输出文件>\n整数 主函数(){整数 x=0; 输入("%d", &x); 输出("%d",x); 返回 0;}'
        session = zhc.DesktopRuns()
        self.addCleanup(session.close)
        folders = []
        compile_program = zhc._compile_program
        def track(*args):
            built = compile_program(*args)
            if built[1]: folders.append(pathlib.Path(built[1]))
            return built
        with mock.patch.object(zhc, "_compile_program", side_effect=track) as cc:
            first = session.run(code, "11", quick=True)
            self.assertEqual((first["output"], first["reused"]), ("11", False))
            with mock.patch.object(zhc, "_find_compiler", side_effect=AssertionError("不应调用编译器")):
                hit = session.run(code, "42", quick=True)
            self.assertEqual((hit["output"], hit["reused"], hit["cached"]), ("42", True, False))
            self.assertEqual(cc.call_count, 1)
            other = zhc.DesktopRuns()
            try:
                independent = other.run(code, "13", quick=True)
                self.assertEqual((independent["output"], independent["reused"]), ("13", False))
            finally:
                other.close()
            self.assertEqual(cc.call_count, 2)
            changed = session.run(code.replace('返回 0', '返回 7'), "8", quick=True)
            self.assertEqual((changed["output"], changed["returncode"], changed["reused"]), ("8", 7, False))
            self.assertFalse(folders[0].exists())
            bad = session.run("整数 主函数(){ 整数 x = ; }", "", quick=True)
            self.assertEqual(bad["stage"], "编译")
            self.assertFalse(any(p.exists() for p in folders))
            again = session.run(code, "4", quick=True)
            self.assertEqual((again["output"], again["reused"]), ("4", False))
        session.close()
        self.assertFalse(any(p.exists() for p in folders))

    def test_停笔只构建不执行且出错不跑旧程序(self):
        session = zhc.DesktopRuns()
        self.addCleanup(session.close)
        with tempfile.TemporaryDirectory(dir=".") as folder:
            marker = pathlib.Path(os.path.relpath(folder)) / "ran"
            code = f'#include <stdio.h>\nint main(){{FILE *f=fopen("{marker.as_posix()}", "w"); return f ? fclose(f) : 1;}}'
            self.assertEqual(session.prepare(code), {"ok": True})
            self.assertFalse(marker.exists(), "预编译不能执行程序")
            result = session.run(code, quick=True)
            self.assertTrue(result["reused"] and result["ok"])
            self.assertTrue(marker.is_file())
            marker.unlink()
            bad = "int main(){return missing_name;}"
            with mock.patch.object(zhc, "_compile_program", wraps=zhc._compile_program) as cc:
                self.assertEqual(session.prepare(bad), {"ok": False})
                self.assertEqual(session.run(bad, quick=True)["stage"], "编译")
                self.assertEqual(cc.call_count, 1)
            self.assertFalse(marker.exists())
            self.assertFalse(session.run(code, quick=True)["reused"])
            self.assertTrue(marker.is_file())

    def test_预编译中点运行只构建一次(self):
        session = zhc.DesktopRuns()
        self.addCleanup(session.close)
        code = "int main(){return 7;}"
        entered, resume = threading.Event(), threading.Event()
        original = zhc._compile_program

        def slow(*args):
            entered.set()
            self.assertTrue(resume.wait(10))
            return original(*args)

        with mock.patch.object(zhc, "_compile_program", side_effect=slow) as cc, ThreadPoolExecutor(2) as pool:
            prep = pool.submit(session.prepare, code)
            try:
                self.assertTrue(entered.wait(10))
                self.assertTrue(session.prepare("int main(){return 8;}")["busy"])
                run = pool.submit(session.run, code, quick=True)
            finally:
                resume.set()
            self.assertTrue(prep.result()["ok"])
            result = run.result()
            self.assertEqual((result["reused"], result["returncode"], cc.call_count), (True, 7, 1))

    def test_快速试跑与外部头文件刷新(self):
        session = zhc.DesktopRuns()
        self.addCleanup(session.close)
        source = '#include <score.h>\nint main(){return SCORE;}'
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, CPATH=tmp):
            header = pathlib.Path(tmp) / "score.h"
            header.write_text("#define SCORE 1", encoding="ascii")
            self.assertEqual(session.run(source, quick=True)["returncode"], 1)
            header.write_text("#define SCORE 2", encoding="ascii")
            frozen = session.run(source, quick=True)
            self.assertEqual((frozen["returncode"], frozen["reused"]), (1, True))
            with mock.patch.object(zhc, "CACHE_DIR", str(pathlib.Path(tmp) / "cache")):
                fresh = session.run(source)
            self.assertEqual((fresh["returncode"], fresh["reused"]), (2, False))
            again = session.run(source, quick=True)
            self.assertEqual((again["returncode"], again["reused"]), (2, False))

    def test_run_source_成功(self):
        result = zhc.run_source(
            '#包含 <输入输出文件>\n整数 主函数() { 输出("hi\\n"); 返回 0; }\n'
        )
        self.assertTrue(result["ok"])
        self.assertEqual((result["stage"], result["returncode"]), ("完成", 0))
        self.assertEqual(result["output"], "hi\n")
        self.assertIn("printf", result["c_code"])

    def test_run_source_超时保留已捕获输出但没有退出码(self):
        import subprocess

        timeout = subprocess.TimeoutExpired("prog", 10, output=b"before\r\n", stderr=b"slow\n")
        with mock.patch.object(zhc, "_find_compiler", return_value="gcc"), \
                mock.patch.object(zhc, "_compile_program", return_value=("prog", None, None, 0, False)), \
                mock.patch.object(zhc, "_run_bounded", side_effect=timeout):
            result = zhc.run_source("整数 主函数(){返回 0;}")
        self.assertFalse(result["ok"])
        self.assertEqual((result["stage"], result["returncode"]), ("运行", None))
        self.assertIn("超过 10 秒", result["message"])
        self.assertEqual((result["output"], result["stderr"]), ("before\n", "slow\n"))

    def test_run_source_语法错误(self):
        result = zhc.run_source("整数 主函数() { 整数 a = 1 }\n")
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "编译")
        self.assertTrue(result["errors"])

    def test_run_source_链接错误也有提示(self):
        result = zhc.run_source("整数 辅助函数() { 返回 0; }\n")
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "编译")
        self.assertIn("链接失败", result["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

