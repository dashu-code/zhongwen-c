// 用一个假的 vscode 模块，验证补全和悬停真的能返回「整数」。
// 运行：node vscode-zhc/test-completion.js
const Module = require("module");

const registered = {};

class CompletionItem {
  constructor(label, kind) {
    this.label = label;
    this.kind = kind;
  }
}

class MarkdownString {
  constructor(value) {
    this.value = value || "";
  }
  appendMarkdown(value) {
    this.value += value;
  }
}

class SnippetString {
  constructor(value) {
    this.value = value;
  }
}

class Range {
  constructor(start, end) {
    this.start = start;
    this.end = end;
  }
}

class Hover {
  constructor(contents, range) {
    this.contents = contents;
    this.range = range;
  }
}

const mockVscode = {
  CompletionItemKind: {
    TypeParameter: 1,
    Keyword: 2,
    Function: 3,
    Constant: 4,
    Snippet: 5,
    Text: 6,
  },
  StatusBarAlignment: { Left: 1, Right: 2 },
  ViewColumn: { Beside: 2 },
  CompletionItem,
  MarkdownString,
  SnippetString,
  Range,
  Hover,
  Uri: { file: (value) => ({ fsPath: value, toString: () => value }) },
  languages: {
    registerCompletionItemProvider: (language, provider) => {
      registered.completion = provider;
      return {};
    },
    registerHoverProvider: (language, provider) => {
      registered.hover = provider;
      return {};
    },
    registerOnTypeFormattingEditProvider: () => ({}),
  },
  commands: {
    registerCommand: () => ({}),
    executeCommand: () => Promise.resolve(),
  },
  workspace: {
    onDidChangeTextDocument: () => ({ dispose() {} }),
    getConfiguration: () => ({ get: (key, fallback) => fallback }),
    workspaceFolders: [],
    openTextDocument: () => Promise.resolve({}),
  },
  window: {
    activeTextEditor: undefined,
    createStatusBarItem: () => ({
      text: "",
      tooltip: "",
      command: "",
      show() {},
      hide() {},
      dispose() {},
    }),
    onDidChangeActiveTextEditor: () => ({ dispose() {} }),
    showInformationMessage: () => Promise.resolve(undefined),
    showErrorMessage: () => Promise.resolve(undefined),
    showTextDocument: () => Promise.resolve({}),
    createWebviewPanel: () => ({
      webview: { html: "" },
      reveal() {},
      onDidDispose: () => ({ dispose() {} }),
      dispose() {},
    }),
  },
};

const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === "vscode") {
    return mockVscode;
  }
  return originalLoad.apply(this, arguments);
};

const extension = require("./extension.js");
extension.activate({
  subscriptions: [],
  asAbsolutePath: (name) => name,
  globalState: {
    get: () => true,
    update: () => Promise.resolve(),
  },
});

const document = {
  getWordRangeAtPosition: () => ({ start: 0 }),
  getText: () => "整",
};

const items = registered.completion.provideCompletionItems(document, 1);
if (!items.some((item) => item.label === "整数")) {
  throw new Error("补全「整」时没有返回「整数」");
}

const hoverDocument = {
  getWordRangeAtPosition: () => ({ start: 0 }),
  getText: () => "整数",
};
const hover = registered.hover.provideHover(hoverDocument, 2);
if (!hover || !String(hover.contents.value).includes("int")) {
  throw new Error("悬停「整数」时没有给出 int");
}

console.log("补全和悬停检查通过（补全返回 " + items.length + " 条）");
