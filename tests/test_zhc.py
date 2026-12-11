# -*- coding: utf-8 -*-
"""zhc 词法器的最小测试集。运行：python tests/test_zhc.py"""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import zhc  # noqa: E402


class 翻译测试(unittest.TestCase):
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


class 编译测试(unittest.TestCase):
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

    def test_run_source_成功(self):
        result = zhc.run_source(
            '#包含 <输入输出文件>\n整数 主函数() { 输出("hi\\n"); 返回 0; }\n'
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["output"], "hi\n")
        self.assertIn("printf", result["c_code"])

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

