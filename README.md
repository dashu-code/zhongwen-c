# 中文 C（zhc）

在 VS Code 里用中文写 C：扩展负责高亮、补全和一键运行；代码先翻译成标准 C，再交给 gcc。

源码：<https://github.com/dashu-code/zhongwen-c>

## 三步开始

1. **装扩展**：按 `Ctrl+Shift+X` 打开扩展面板，搜 **中文 C**（或 `zhongwen-code.zhc`），点 **Install**。
2. **重载窗口**：`Ctrl+Shift+P` → `Developer: Reload Window`。
3. **写第一个程序**：`Ctrl+Shift+P` → 「中文 C: 新建示例文件」→ 按 `Ctrl+S` 保存成 `.zhc` → 点编辑器右上角 ▶（或按 `Ctrl+Enter`）。

完整步骤见 [教程.md](教程.md)。

输出出现在底部的「输出」面板里（下拉选「中文 C」）。**不打开终端，不弹黑框。**

课程在 GitHub：[COURSE.md](https://github.com/dashu-code/zhongwen-c/blob/main/COURSE.md)。

## 它还是 C 吗

是。`zhc` 只做词法替换：不改语义、不加运行时、不换标准库。`输出` 就是 `printf`，`整数` 就是 `int`，`输入` 就是 `scanf`。

真正“不是 C”的地方只有三处，而且都在编译之前：

1. `.zhc` 不能直接交给 gcc，要先过一遍 `zhc.py`；
2. 类型关键字必须和名字分开（`整数 x`，不能写 `整数a`）；
3. `输出`、`时间` 这些库函数名占用了标识符，不能再当变量名。

## 现在能做什么

| 能力 | 状态 |
|---|---|
| VS Code 扩展：高亮 / 补全 / 悬停 / ▶ 运行 | 可用 |
| 课程链接（GitHub，Bilibili 预留） | 外部 |
| 中文关键字、全角符号、中文引号 | 可用 |
| 中文库函数名（输出 / 输入 / 申请内存…） | 可用 |
| 中英混写 | 可用 |
| 常见编译错误翻成中文 | 可用 |
| 导出标准 C | 可用 |
| 桌面版 exe（可选） | 可用 |
| 自己的语法分析器 | 未做 |

## 课程

课程不打包进扩展，统一放在 GitHub：

- [中文 C 课程](https://github.com/dashu-code/zhongwen-c/blob/main/COURSE.md)
- 里面有教学大纲、第 1–10 课、教师手册
- Bilibili：筹备中，以后链接也补在 `COURSE.md`

想直接写，进 `我的中文C/`，从 `01-你好.zhc` 开始。

## 项目结构

- `vscode-zhc/` —— VS Code 扩展源码（语法、补全、运行器）
- `dist/zhc-0.6.4.vsix` —— 扩展安装包
- `zhc.py` —— 中文 C → 标准 C 的翻译器
- `教学/` —— 大纲、10 课教案、教师手册
- `我的中文C/` —— 四个起步程序
- `examples/` —— 十一个示例
- `tests/`、`tools/` —— 测试与复盘工具
- `app.py`、`ui.html` —— 桌面版（可选）

## 开发者

命令行、测试、重新打包都放在 [开发者.md](开发者.md)。普通使用不需要看。

## 许可证

MIT，见 [LICENSE](LICENSE)。

## 已知限制

1. 语法错误仍由 gcc 发现，扩展只是把常见报错翻译成中文；还没有自己的语法分析器。
2. 中文输入法选字期间补全可能不弹，提交后弹；`Ctrl+Space` 可以强制弹出。
3. 运行和翻译需要 Python 3.10+ 与 gcc 在 PATH；缺了扩展会提示，不会打开终端。
4. 还没有 `LICENSE`，开源前要选一个。












