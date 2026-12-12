"""检查打包后的真实 VSIX：版本、运行文件、翻译器内容和无开发依赖。"""
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "vscode-zhc"
package = json.loads((EXT / "package.json").read_text(encoding="utf-8"))
version = package["version"]
with zipfile.ZipFile(ROOT / "dist" / f"zhc-{version}.vsix") as z:
    assert z.testzip() is None
    assert len(set(z.namelist())) == len(z.namelist())
    meta = json.loads(z.read("extension/package.json"))
    assert meta == package
    assert ElementTree.fromstring(z.read("extension.vsixmanifest")).find(".//{*}Identity").get("Version") == version
    for name in [meta["main"].removeprefix("./"), meta["icon"], "runner.js", "setup.js", "data.json", "media/run.png",
                 *[g["path"].removeprefix("./") for g in meta["contributes"]["grammars"]],
                 meta["contributes"]["languages"][0]["configuration"].removeprefix("./")]:
        assert z.read("extension/" + name) == (EXT / name).read_bytes(), name
    for name in ("zhc.py", "CHANGELOG.md", "LICENSE"):
        assert z.read("extension/" + name) == (ROOT / name).read_bytes(), name
    assert not any("node_modules/" in n or "test-" in n or n.endswith("package-lock.json") for n in z.namelist())
print(f"VSIX {version} 校验通过")
