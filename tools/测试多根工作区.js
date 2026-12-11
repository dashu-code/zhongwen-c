// 回归测试：多根工作区里，第一个根没有 zhc.py，源码在第二个根。
// 期望：解析到第二个根的 zhc.py，并且工作目录是第二个根。
const Module = require("module");
const fs = require("fs");
const os = require("os");
const path = require("path");

const projectRoot = path.resolve(__dirname, "..");
const firstRoot = fs.mkdtempSync(path.join(os.tmpdir(), "zhc-other-root-"));
const file = path.join(projectRoot, "我的中文C", "01-你好.zhc");

const captured = {};
const commands = {};

class CompletionItem { constructor(label, kind) { this.label = label; this.kind = kind; } }
class MarkdownString { constructor(value) { this.value = value || ""; } appendMarkdown(v) { this.value += v; } }
class SnippetString { constructor(value) { this.value = value; } }
class Range { constructor(start, end) { this.start = start; this.end = end; } }
class Hover { constructor(contents, range) { this.contents = contents; this.range = range; } }

let text = "＃包含《输入输出。头文件》\n整数 主函数（）｛输出（『ab』）；｝";
let prompts = 0;
const editor = {
  document: {
    languageId: "zhc",
    isUntitled: false,
    uri: { scheme: "file", fsPath: file },
    getText: () => text,
    save: async () => true,
  },
};

const panel = {
  webview: { html: "" },
  reveal() {},
  onDidDispose: () => ({ dispose() {} }),
  dispose() {},
};

const mockVscode = {
  CompletionItemKind: { TypeParameter: 1, Keyword: 2, Function: 3, Constant: 4, Snippet: 5, Text: 6 },
  StatusBarAlignment: { Left: 1, Right: 2 },
  ViewColumn: { Beside: 2 },
  CompletionItem, MarkdownString, SnippetString, Range, Hover,
  Uri: { file: (value) => ({ fsPath: value }) },
  languages: {
    registerCompletionItemProvider: () => ({}),
    registerHoverProvider: () => ({}),
    registerOnTypeFormattingEditProvider: () => ({}),
  },
  commands: {
    registerCommand: (name, handler) => {
      commands[name] = handler;
      return {};
    },
    executeCommand: () => Promise.resolve(),
  },
  workspace: {
    workspaceFolders: [
      { uri: { fsPath: firstRoot } },
      { uri: { fsPath: projectRoot } },
    ],
    getConfiguration: () => ({ get: (key, fallback) => fallback }),
    applyEdit: () => { throw new Error("运行或翻译不能改写原稿"); },
    openTextDocument: () => Promise.resolve({}),
  },
  window: {
    activeTextEditor: editor,
    showInputBox: async () => { prompts++; return "42"; },
    createStatusBarItem: () => ({ show() {}, hide() {}, dispose() {} }),
    onDidChangeActiveTextEditor: () => ({ dispose() {} }),
    showInformationMessage: () => Promise.resolve(undefined),
    showErrorMessage: (message) => {
      captured.error = message;
      return Promise.resolve(undefined);
    },
    createOutputChannel: () => ({
      clear() {},
      show() {},
      appendLine() {},
      dispose() {},
    }),
    showTextDocument: () => Promise.resolve({}),
    createWebviewPanel: () => panel,
  },
};

const mockRunner = {
  runFile: async (targetFile, script, options) => {
    captured.file = targetFile;
    captured.script = script;
    captured.options = options;
    return { ok: true, code: 0, stdout: "ok", stderr: "", duration: 1 };
  },
  translateFile: async (target) => { captured.translated = target; return { ok: true, stdout: "", stderr: "" }; },
};

const originalLoad = Module._load;
Module._load = function (request) {
  if (request === "vscode") return mockVscode;
  if (request === "./runner") return mockRunner;
  return originalLoad.apply(this, arguments);
};

const extension = require(path.join(projectRoot, "vscode-zhc", "extension.js"));
extension.activate({
  subscriptions: [],
  asAbsolutePath: (name) => path.join(projectRoot, "vscode-zhc", name),
  globalState: { get: () => true, update: () => Promise.resolve() },
});

(async () => {
  await commands["zhc.run"]();
  await commands["zhc.translate"]();
  if (captured.file !== file || captured.translated !== file) throw new Error("没有使用原稿");
  const expectedScript = path.join(projectRoot, "zhc.py");
  console.log("解析到的 zhc.py:", captured.script);
  console.log("运行目录:", captured.options && captured.options.cwd);
  console.log("报错信息:", captured.error || "无");
  if (path.resolve(captured.script || "") !== path.resolve(expectedScript)) {
    throw new Error("没有解析到第二个工作区根里的 zhc.py");
  }
  if (!captured.options || path.resolve(captured.options.cwd) !== path.resolve(projectRoot)) {
    throw new Error("运行目录不是源码所在的项目根");
  }
  text = '#define IN scanf\nIN("%d", &n);';
  await commands["zhc.run"]();
  if (prompts !== 1 || captured.options.stdinText !== "42") throw new Error("宏输入没有传给运行器");
  text = "gets(buf);";
  await commands["zhc.run"]();
  if (prompts !== 1 || captured.options.stdinText !== undefined) throw new Error("gets 不应触发输入框");
  console.log("多根工作区与运行命令的输入传递通过");
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
