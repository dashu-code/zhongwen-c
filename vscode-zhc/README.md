# 中文 C · VS Code 扩展

装一次，之后打开 `.zhc` 文件：高亮、补全、悬停、点 ▶ 运行。不打开终端，不弹黑框。

## 安装

在 VS Code 扩展面板搜 **中文 C**，或 `zhongwen-code.zhc`，点 **Install**，然后 `Ctrl+Shift+P` → `Developer: Reload Window`。

也可以从 VSIX 装：扩展面板右上角 `...` → 「从 VSIX 安装…」→ 选 [GitHub Releases](https://github.com/dashu-code/zhongwen-c/releases/latest) 下载的 `.vsix`，再重载窗口。

## 三步开始

1. `Ctrl+Shift+P` → 「中文 C: 新建示例文件」。
2. `Ctrl+S` 保存成 `.zhc`。
3. 点编辑器右上角 ▶，或按 `Ctrl+Enter`；底部打开「输出」面板。

程序里有 `输入` 时，点 ▶ 会先弹一个输入框，多个值用空格隔开。

## 全角标点

示例默认用半角。输入全角 `（`、`；`、`“` 这类语法符号时，会自动转成英文 `(`、`;`、`"`；全角字母和数字也会转。字符串和注释里不转。设置 `zhc.autoHalfWidth` 可以关掉。

粘贴的全角代码可以直接运行或翻译；这两个命令不改写源码。

输入框支持直接输入调用、当前文件内的 `#define IN scanf` 别名及简单的函数式转发。仅定义宏不会弹框；不读取头文件、不求值条件编译或完整展开复杂宏。此提示不改变程序的编译方式。

## 课程

课程在 GitHub，不打包进扩展：

<https://github.com/dashu-code/zhongwen-c/blob/main/COURSE.md>

Bilibili 链接以后也放在这个页面。

## 补全

- 打 `整` → `整数`；打 `输` → `输出 / 输入 / 输出行`。
- 没弹就 `Ctrl+Space`。
- 中文输入法选字期间可能不弹，提交后会弹。

## 设置（一般不用动）

| 设置 | 默认 | 说明 |
|---|---|---|
| `zhc.python` | 空 | 自动尝试 `python`、`py -3`、`python3` |
| `zhc.script` | 空 | 先用工作区 `zhc.py`，再用扩展自带副本 |

## 前提

Python 3.10+ 和 `gcc` 在 PATH。缺了运行时会提示，不会打开终端。

## 隐私

不联网、不收集数据。运行和翻译只在本机调用 Python 和 gcc。

## 命令

- 「中文 C: 运行当前文件」：▶ 按钮或 `Ctrl+Enter`
- 「中文 C: 新建示例文件」
- 「中文 C: 查看翻译结果」：新开一个 C 文件看生成的代码













