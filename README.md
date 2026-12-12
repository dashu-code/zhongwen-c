# 中文 C（zhc）

在 VS Code 里用中文写 C：扩展负责高亮、补全和一键运行；代码先翻译成标准 C，再交给 gcc。

源码：<https://github.com/dashu-code/zhongwen-c>

本项目只以 **VS Code 扩展**的形式开发和发布，不需要另开独立桌面程序。

## 三步开始

1. **装扩展**：按 `Ctrl+Shift+X` 打开扩展面板，搜 **中文 C**（或 `zhongwen-code.zhc`），点 **Install**。
2. **重载窗口**：`Ctrl+Shift+P` → `Developer: Reload Window`。
3. **写第一个程序**：`Ctrl+Shift+P` → 「中文 C: 新建示例文件」→ 按 `Ctrl+S` 保存成 `.zhc` → 点编辑器右上角的「中」（运行当前文件）（或按 `Ctrl+Enter`）。

完整步骤见 [教程.md](教程.md)。

输出出现在底部的「输出」面板里（下拉选「中文 C」）。**不打开终端，不弹黑框。**

课程在 GitHub：[COURSE.md](https://github.com/dashu-code/zhongwen-c/blob/main/COURSE.md)。

## 它还是 C 吗

是。`zhc` 只做词法替换：不改语义、不加运行时、不换标准库。`输出` 就是 `printf`，`整数` 就是 `int`，`输入` 就是 `scanf`。

真正“不是 C”的地方只有三处，而且都在编译之前：

1. `.zhc` 不能直接交给 gcc，要先过一遍 `zhc.py`；
2. 类型关键字必须和名字分开（`整数 x`，不能写 `整数a`）；
3. `输出`、`时间` 这些库函数名占用了标识符，不能再当变量名。像 `整数 时间 = 1;` 这样的简单标量声明会提示换名；不做完整 C 声明解析。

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
| 自己的语法分析器 | 未做 |

## 课程

课程不打包进扩展，统一放在 GitHub：

- [中文 C 课程](https://github.com/dashu-code/zhongwen-c/blob/main/COURSE.md)
- 里面有教学大纲、第 1–10 课、教师手册
- Bilibili：筹备中，以后链接也补在 `COURSE.md`

想直接写，进 `我的中文C/`，从 `01-你好.zhc` 开始。

## 项目结构

- `vscode-zhc/` —— VS Code 扩展源码（语法、补全、运行器）
- [GitHub Releases](https://github.com/dashu-code/zhongwen-c/releases/latest) —— 下载当前离线 `.vsix` 安装包；0.2.0–0.6.8 的 17 个安装包另存于 0.6.9 发布页的历史归档，原[历史版本](https://github.com/dashu-code/zhongwen-c/tree/0d21d6a9ad82d72c90c7d8d21547b04d51f7fd87/dist) 保留在旧提交中。
- `zhc.py` —— 中文 C → 标准 C 的翻译器
- `教学/` —— 大纲、10 课教案、教师手册
- `我的中文C/` —— 四个起步程序
- `examples/` —— 十一个示例
- `tests/`、`tools/` —— 测试与复盘工具
- `app.py`、`ui.html` —— 历史桌面原型，仅保留，不是扩展入口

## 开发者

命令行、测试、重新打包都放在 [开发者.md](开发者.md)。普通使用不需要看。

## 许可证

MIT，见 [LICENSE](LICENSE)。

## 已知限制

1. 语法错误仍由 gcc 发现，扩展只是把常见报错翻译成中文；还没有自己的语法分析器。
2. 中文输入法选字期间补全可能不弹，提交后弹；`Ctrl+Space` 可以强制弹出。
3. 翻译需要 Python 3.10+；编译运行还需要 C 编译器在 PATH。生成的 C 保留中文变量名（如 `苹果`），直接编译这种 UTF-8 标识符请使用 [GCC 10 或更高版本](https://gcc.gnu.org/gcc-10/changes.html)。若变量、函数名都用 ASCII，这一版本限制不由中文关键字本身引起。
4. 以类型关键字开头的纯中文标识符（如 `整数类型`）会被当作变量名；如果本意是声明，请写成 `整数 类型`。
5. 一键运行会识别 `输入` / `读入`、`scanf`、`getchar`、`fgets`，以及当前源文件内形如 `#define IN scanf` 的名字别名、别名链和简单的函数式转发（如 `#define READ(p) scanf("%d", p)`）。输入提示是词法判断，不读取头文件、不求值条件编译，也不展开复杂宏；未提示时可在命令行用 `--运行 --输入 42` 显式传入数据。`gets` 不再触发提示。














