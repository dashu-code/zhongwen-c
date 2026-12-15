# 中文 C（zhc）

在 VS Code 里用中文写 C：`整数` 对应 `int`，`输出` 对应 `printf`。扩展提供高亮、补全和一键运行；程序会翻译成标准 C，交给本机的 C 编译器，不需要独立桌面程序。

## 第一次来？从这里开始

- 电脑还没配过环境：**[点击进入第 0 课](docs/配置环境.md)** ←  跟着 Windows x64 安装步骤准备 VS Code、Python、GCC 和中文 C 扩展，直到自己的电脑显示第一句问候。
- 电脑已经能运行：**[点击进入第 1 课](教学/第01课-让计算机说话.md)** ←  自己学或跟班学，都从做一张屏幕名片开始。

[查看十课目录](课程目录.md) · [下载课程和示例（整个项目 ZIP）](https://github.com/dashu-code/zhongwen-c/archive/refs/heads/main.zip)。第一次试运行不必下载项目；跟课时解压，示例在 `教学/例子/`。

## 我该装哪个版本？

- **收到老师发来的 `中文C-一键配置-试用版-1.2.1.vsix`？** [点击看试用版安装步骤](docs/配置环境.md#安装一键配置试用版) ← 仅适用于本机 Windows x64。配置成功后点「开始第 1 课」，无需另装 MSYS2。
- **没有收到试用包？** 安装下方的正式版。1.1.0 没有「一键配置」，请先按[第 0 课](docs/配置环境.md)准备环境。

## 安装正式版并运行第一个程序

1. 在 VS Code 按 `Ctrl+Shift+X`，搜索并安装 [中文 C（zhongwen-code.zhc）](https://marketplace.visualstudio.com/items?itemName=zhongwen-code.zhc)。离线安装包在 [GitHub Releases](https://github.com/dashu-code/zhongwen-c/releases/latest)。运行需要 Python 3.10+ 和 PATH 中的 C 编译器；用 GCC 编译中文变量名时需要 [GCC 10+](https://gcc.gnu.org/gcc-10/changes.html)。
2. 按 `Ctrl+Shift+P`，选择 **中文 C: 新建示例文件**，再按 `Ctrl+S` 保存为 `.zhc` 文件。
3. 点编辑器右上角的 **「中」**，或按 `Ctrl+Enter`。结果显示在底部的 **输出 → 中文 C**，不需要打开终端。

## 接下来去哪儿

| 我想…… | 入口 |
|---|---|
| 跟着写第一个程序，或解决安装和运行问题 | [入门教程](docs/教程.md) · [常见问题](docs/常见问题.md) |
| 找示例改一改 | [四个起步程序](我的中文C/) · [更多示例](examples/) |
| 用中文 C 上课 | [课程目录与教师手册](课程目录.md) |
| 查中文关键字、了解翻译规则 | [关键字表](docs/关键字表.md) · [设计说明](docs/设计.md) |
| 改代码、跑测试或打包 | [贡献指南](CONTRIBUTING.md) · [开发者指南](docs/开发者.md) |

扩展源码在 [vscode-zhc/](vscode-zhc/)，翻译器是 [zhc.py](zhc.py)。[旧桌面原型](legacy/desktop/) 仅作归档，不是安装入口。

## 已知限制

1. 语法错误仍由 gcc 发现，扩展只是把常见报错翻译成中文；还没有自己的语法分析器。
2. 中文输入法选字期间补全可能不弹，提交后弹；`Ctrl+Space` 可以强制弹出。
3. 以类型关键字开头的纯中文标识符（如 `整数类型`）会被当作变量名；如果本意是声明，请写成 `整数 类型`。
4. `输出` 和 `时间` 等库函数名不能用作变量名；例如 `整数 时间 = 1;` 会提示换名。
5. 一键运行会识别 `输入` / `读入`、`scanf`、`getchar`、`fgets`，以及当前源文件内形如 `#define IN scanf` 的名字别名、别名链和简单的函数式转发（如 `#define READ(p) scanf("%d", p)`）。输入提示是词法判断，不读取头文件、不求值条件编译，也不展开复杂宏；未提示时可在命令行用 `--运行 --输入 42` 显式传入数据。`gets` 不再触发提示。

MIT 许可证，见 [LICENSE](LICENSE)。
