# -*- coding: utf-8 -*-
"""手工打 VSIX（不依赖 vsce）：zip + vsixmanifest + content types。"""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "vscode-zhc"
DIST = ROOT / "dist"
DIST.mkdir(exist_ok=True)

shutil.copy2(ROOT / "zhc.py", EXT / "zhc.py")
for name in ("LICENSE", "CHANGELOG.md"):
    shutil.copy2(ROOT / name, EXT / name)

package = json.loads((EXT / "package.json").read_text(encoding="utf-8"))
version = package["version"]

manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
  <Metadata>
    <Identity Language="en-US" Id="{package['name']}" Version="{version}" Publisher="{package['publisher']}" />
    <DisplayName>{escape(package['displayName'])}</DisplayName>
    <Description xml:space="preserve">{escape(package['description'])}</Description>
    <Tags>中文,C,zhc</Tags>
    <Categories>Programming Languages</Categories>
    <GalleryFlags>Public</GalleryFlags>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{package['engines']['vscode']}" />
    </Properties>
  </Metadata>
  <Installation>
    <InstallationTarget Id="Microsoft.VisualStudio.Code" />
  </Installation>
  <Dependencies />
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true" />
  </Assets>
</PackageManifest>
"""

content_types = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json" />
  <Default Extension=".js" ContentType="application/javascript" />
  <Default Extension=".md" ContentType="text/markdown" />
  <Default Extension=".py" ContentType="text/x-python" />
  <Default Extension=".png" ContentType="image/png" />
  <Default Extension=".svg" ContentType="image/svg+xml" />
  <Default Extension=".vsixmanifest" ContentType="text/xml" />
</Types>
"""

output = DIST / f"zhc-{version}.vsix"
with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
    archive.writestr("[Content_Types].xml", content_types)
    archive.writestr("extension.vsixmanifest", manifest)
    # 只发布运行所需文件；安装开发依赖后也不能将 node_modules 或测试夹具打入。
    for name in ("package.json", "README.md", "LICENSE", "CHANGELOG.md", "extension.js", "runner.js", "setup.js",
                 "zhc.py", "data.json", "language-configuration.json", "syntaxes/zhc.tmLanguage.json",
                 "media/icon.png", "media/run.png"):
        archive.write(EXT / name, "extension/" + name)

print(f"已生成 {output}（{output.stat().st_size} 字节）")
