# 贡献指南

命令行、兼容性检查及打包约定见[开发者指南](docs/开发者.md)。以下命令均在仓库根目录执行。

## 开发环境

- Python 3.10+
- Node.js 20+
- gcc 在 PATH（跑测试用）

## 跑测试

```powershell
npm ci --prefix vscode-zhc
python tools/跑测试.py
```

这套测试包含翻译器单元测试、压力程序、教学例子、启动脚本、汇编对照，以及扩展的补全数据、补全/悬停、后台运行和语法 tokenize。

## 改扩展

扩展源码在 `vscode-zhc/`。改完运行：

```powershell
python tools/打包扩展.py
python tools/检查安装包.py
python tests/vscode_host.py
```

最后一条需要桌面版 VS Code，会用隔离窗口对实际安装包逐键输入并运行示例。

生成 `dist/zhc-<version>.vsix`。扩展里的 `zhc.py`、`LICENSE`、`CHANGELOG.md` 是打包时从仓库根目录复制的；`教学/` 不再打包，课程入口见[课程目录](课程目录.md)。`COURSE.md` 为已发布扩展和旧书签保留。

## 提交

- 提交前跑一遍 `python tools/跑测试.py`；
- 如果改了词表，重跑 `python tools/生成补全数据.py`；
- 如果改了扩展命令或界面，在 VS Code 里实际点一次 ▶；
- PR 说明改了什么、为什么改、怎么验证。
