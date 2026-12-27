// 直接加载“已安装”的扩展，用假 vscode/runner 调 zhc.run，检查它最终传给 runner 的 zhc.py 路径。
const Module = require("module");
const fs = require("fs");
const os = require("os");
const path = require("path");

const installed = path.join(
  process.env.USERPROFILE,
  ".vscode",
  "extensions",
  `zhongwen-code.zhc-${require("../vscode-zhc/package.json").version}`
);
const workspace = fs.mkdtempSync(path.join(os.tmpdir(), "zhc-no-script-"));
const file = path.join(workspace, "测试.zhc");
fs.writeFileSync(
  file,
  '#包含 <输入输出文件>\n整数 主函数(){ 输出("hi\\n"); 返回 0; }\n',
  "utf8"
);

const captured = {};
const commands = {};

class CompletionItem { constructor(label, kind) { this.label = label; this.kind = kind; } }
class MarkdownString { constructor(value) { this.value = value || ""; } appendMarkdown(v) { this.value += v; } }
class SnippetString { constructor(value) { this.value = value; } }
class Range { constructor(start, end) { this.start = start; this.end = end; } }
class Hover { constructor(contents, range) { this.contents = contents; this.range = range; } }

const editor = {
  document: {
    languageId: "zhc",
    isUntitled: false,
    uri: { fsPath: file },
    getText: () => "",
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
  CancellationTokenSource: class { token = {}; cancel() { this.token.isCancellationRequested = true; } dispose() {} },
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
    executeCommand: (name) => {
      captured.executeCommand = name;
      return Promise.resolve();
    },
  },
  workspace: {
    onDidChangeTextDocument: () => ({ dispose() {} }),
    workspaceFolders: [{ uri: { fsPath: workspace } }],
    getConfiguration: () => ({ get: (key, fallback) => fallback }),
    applyEdit: () => Promise.resolve(true),
    openTextDocument: () => Promise.resolve({}),
  },
  window: {
    activeTextEditor: editor,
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
      append() {},
      appendLine() {},
      dispose() {},
    }),
    showTextDocument: () => Promise.resolve({}),
    createWebviewPanel: () => panel,
  },
};

const mockRunner = {
  runFile: async (targetFile, zhcPath, options) => {
    captured.file = targetFile;
    captured.zhcPath = zhcPath;
    captured.options = options;
    return { ok: true, code: 0, stdout: "ok", stderr: "", duration: 1 };
  },
  translateFile: async () => ({ ok: true, stdout: "", stderr: "" }),
};

const originalLoad = Module._load;
Module._load = function (request) {
  if (request === "vscode") return mockVscode;
  if (request === "./runner") return mockRunner;
  return originalLoad.apply(this, arguments);
};

const extension = require(path.join(installed, "extension.js"));
extension.activate({
  subscriptions: [],
  asAbsolutePath: (name) => path.join(installed, name),
  globalState: { get: () => true, update: () => Promise.resolve() },
});

(async () => {
  await commands["zhc.run"]();
  const expected = path.join(installed, "zhc.py");
  console.log("传给 runner 的 zhc.py:", captured.zhcPath);
  console.log("文件存在:", fs.existsSync(captured.zhcPath));
  console.log("报错信息:", captured.error || "无");
  if (path.resolve(captured.zhcPath || "") !== path.resolve(expected)) {
    throw new Error("没有解析到扩展自带的 zhc.py");
  }
  if (!fs.existsSync(captured.zhcPath)) {
    throw new Error("解析到的 zhc.py 不存在");
  }
  console.log("已安装扩展的解析逻辑通过");
})().catch((error) => {
  console.error(error);
  process.exit(1);
});

