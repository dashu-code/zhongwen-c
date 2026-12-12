# -*- mode: python ; coding: utf-8 -*-


from pathlib import Path

archive = Path(SPECPATH)
repo = archive.parents[1]

a = Analysis(
    [str(archive / 'app.py')],
    pathex=[str(repo)],
    binaries=[],
    datas=[(str(archive / 'ui.html'), '.'), (str(archive / 'lessons.html'), '.'),
           (str(repo / '教学'), '教学')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='中文C',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(archive / 'assets' / 'icon.ico')],
)
