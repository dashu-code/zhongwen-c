"""在独立的 VS Code 扩展宿主中，验证实际 VSIX 中的输入、光标和运行结果。"""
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


def find_code() -> Path:
    command = shutil.which('code')
    if not command:
        raise SystemExit('请安装桌面版 VS Code，或用 --code 指定 VS Code 可执行文件。')
    launcher = Path(command).resolve()
    if sys.platform == 'win32' and launcher.suffix.lower() == '.cmd':
        return launcher.parent.parent / 'Code.exe'
    return launcher


def check(code: Path, vsix: Path) -> None:
    with tempfile.TemporaryDirectory(prefix='zhc-host-', ignore_cleanup_errors=True) as temp:
        root = Path(temp)
        with zipfile.ZipFile(vsix) as package:
            for name in package.namelist():
                if name.startswith('extension/'):
                    package.extract(name, root)
        test = root / 'host.cjs'
        shutil.copyfile(ROOT / 'tests/vscode_host.cjs', test)
        settings = root / 'profile/User/settings.json'
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({
            'zhc.python': sys.executable, 'telemetry.telemetryLevel': 'off', 'update.mode': 'none',
            'extensions.autoUpdate': False, 'extensions.autoCheckUpdates': False,
            'workbench.startupEditor': 'none', 'files.hotExit': 'off', 'chat.disableAIFeatures': True,
        }), encoding='utf-8')
        env = os.environ.copy()
        for key in ('ELECTRON_RUN_AS_NODE', 'VSCODE_IPC_HOOK_CLI'):
            env.pop(key, None)
        command = [str(code), '--new-window', '--skip-welcome', '--skip-release-notes', '--disable-updates',
                   '--disable-extension=vscode.git',
                   f'--user-data-dir={root / "profile"}', f'--extensions-dir={root / "extensions"}',
                   f'--extensionDevelopmentPath={root / "extension"}', f'--extensionTestsPath={test}']
        if sys.platform == 'win32':
            env['LOCALAPPDATA'] = str(root / 'local')
        else:
            env['XDG_CACHE_HOME'] = str(root / 'cache')
        log = root / 'result.txt'
        try:
            result = subprocess.run(command, cwd=root, env=env, timeout=120)
        finally:
            report = log.read_text('utf-8') if log.exists() else ''
            print(report, flush=True)
        if result.returncode or not report.endswith('PASS\n'):
            raise SystemExit(f'真实 VS Code 测试失败（退出码 {result.returncode}）；须同时收到 PASS。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code', type=Path, help='Code.exe 或 VS Code 可执行文件')
    parser.add_argument('--vsix', type=Path, help='默认使用当前版本的 dist 安装包')
    args = parser.parse_args()
    version = json.loads((ROOT / 'vscode-zhc/package.json').read_text('utf-8'))['version']
    check((args.code or find_code()).resolve(), args.vsix or ROOT / 'dist' / f'zhc-{version}.vsix')
