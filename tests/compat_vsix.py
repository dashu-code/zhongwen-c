"""从刚打包的 VSIX 验证 GCC 10 或 Windows GBK；不借用源码树中的运行器。"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
GCC10_SOURCE = '''#包含 <输入输出文件>
#if !defined(__GNUC__) || defined(__clang__) || __GNUC__ != 10
#error This test requires GCC 10
#endif
整数 加倍(整数 苹果) { 返回 苹果 * 2; }
整数 主函数() { 输出("%d", 加倍(21)); 返回 0; }
'''
GBK_SOURCE = r'''#包含 <输入输出文件>
整数 主函数() {
    fputs("来自源码", stderr);
    fputs("\xC4\xE3\xBA\xC3", stdout);
    返回 0;
}
'''
# 只在此适配 VS Code 的调用方式。译码、编译和运行均由交付包完成。
RUN_FILE = '''
const [runner, script, file, python] = process.argv.slice(1);
require(runner).runFile(file, script, {cwd: process.cwd(), pythonCandidates: [python]})
  .then(result => process.stdout.write(JSON.stringify(result)))
  .catch(error => { console.error(error); process.exitCode = 1; });
'''


def check(case: str, vsix: Path) -> None:
    if case == 'gcc10' and not sys.platform.startswith('linux'):
        raise SystemExit('gcc10 必须在 Linux 运行')
    if case == 'windows-gbk' and sys.platform != 'win32':
        raise SystemExit('windows-gbk 必须在原生 Windows 运行')
    gcc = shutil.which('gcc')
    if not gcc:
        raise SystemExit('在 PATH 中找不到 gcc')
    version = subprocess.check_output([gcc, '-dumpfullversion', '-dumpversion'], text=True).strip()
    print(f'{case}: {gcc} ({version})', flush=True)
    if case == 'gcc10' and version.split('.')[0] != '10':
        raise SystemExit(f'应使用 GCC 10，实际为 {version}')

    with tempfile.TemporaryDirectory(prefix='zhc-compat-') as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(vsix) as package:
            for member in ('extension/runner.js', 'extension/zhc.py'):
                package.extract(member, root)
        ext = root / 'extension'
        program = root / '兼容性.zhc'
        # 隔离缓存，避免曾经由其他编译器生成的程序让测试假绿。
        env = dict(os.environ, XDG_CACHE_HOME=str(root / 'cache'), LOCALAPPDATA=str(root / 'cache'))
        if case == 'gcc10':
            program.write_bytes(GCC10_SOURCE.encode('utf-8'))
            expected = ('42', '')
        else:
            program.write_bytes(GBK_SOURCE.encode('gbk'))
            # 打破 CI 默认 UTF-8 的巧合；Node 收到的仍应是正确的 UTF-8 文本。
            env.update(PYTHONIOENCODING='gbk', PYTHONUTF8='0')
            expected = ('你好', '来自源码')
        raw = subprocess.check_output(
            ['node', '-e', RUN_FILE, str(ext / 'runner.js'), str(ext / 'zhc.py'), str(program), sys.executable],
            cwd=root, env=env, timeout=40,
        )
        result = json.loads(raw.decode('utf-8'))
        if not result['ok'] or result['code'] != 0 or (result['stdout'], result['stderr']) != expected:
            raise AssertionError(f'实际运行结果 {result!r}，预期正常退出且输出 {expected!r}')
        print(f'通过：退出码 0，stdout={expected[0]!r}，stderr={expected[1]!r}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=('gcc10', 'windows-gbk'))
    parser.add_argument('--vsix', type=Path, help='可选：指定要测试的 VSIX')
    args = parser.parse_args()
    version = json.loads((ROOT / 'vscode-zhc/package.json').read_text(encoding='utf-8'))['version']
    check(args.case, args.vsix or ROOT / 'dist' / f'zhc-{version}.vsix')
