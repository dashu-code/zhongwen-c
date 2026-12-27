// 回归测试：多根工作区里，第一个根没有 zhc.py，源码在第二个根。
// 期望：解析到第二个根的 zhc.py，并且工作目录是第二个根。
const assert = require("node:assert/strict");
const Module = require("module");
const fs = require("fs");
const os = require("os");
const path = require("path");

const projectRoot = path.resolve(__dirname, "..");
const firstRoot = fs.mkdtempSync(path.join(os.tmpdir(), "zhc-other-root-"));
const file = path.join(projectRoot, "我的中文C", "01-你好.zhc");

const captured = {};
let output = "";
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
    executeCommand: () => Promise.resolve(),
  },
  workspace: {
    onDidChangeTextDocument: () => ({ dispose() {} }),
    getWorkspaceFolder(uri) {
      return this.workspaceFolders.find(folder => uri.fsPath.startsWith(folder.uri.fsPath + path.sep));
    },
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
      clear() { output = ""; },
      show() {},
      append(s) { output += s; },
      appendLine(s) { output += s + "\n"; },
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

// 运行器是替身，未打包时也给它一个存在且可唯一识别的内置脚本路径。
const bundled = path.join(firstRoot, "bundled.py");
fs.writeFileSync(bundled, "# test fixture");
const extension = require(path.join(projectRoot, "vscode-zhc", "extension.js"));
extension.activate({
  subscriptions: [],
  asAbsolutePath: (name) => name === "zhc.py" ? bundled : path.join(projectRoot, "vscode-zhc", name),
  globalState: { get: () => true, update: () => Promise.resolve() },
});

(async () => {
  let starter;
  const openDocument = mockVscode.workspace.openTextDocument;
  mockVscode.workspace.openTextDocument = async options => { starter = options; return {}; };
  await commands["zhc.newFile"]();
  mockVscode.workspace.openTextDocument = openDocument;
  assert.equal(starter.language, "zhc");
  for (const example of [file, path.join(projectRoot, "教学", "例子", "第01课-你好.zhc")]) {
    assert.equal(starter.content, fs.readFileSync(example, "utf8").replace(/\r\n/g, "\n"), example);
  }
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
  // 控制 save、输入框及进程的完成顺序，不用固定延迟去赌竞态。
  const turn = () => new Promise(resolve => setImmediate(resolve));
  function deferred() {
    let resolve, reject;
    const promise = new Promise((a, b) => { resolve = a; reject = b; });
    return { resolve, reject, promise };
  }
  const run = commands["zhc.run"];
  const docB = { ...editor.document, uri: { scheme: "file", fsPath: path.join(firstRoot, "B.zhc") } };
  const select = document => { mockVscode.window.activeTextEditor = { document }; };
  // 反方向：A 没有脚本，B 有。不能跑到 B 的目录或默认借用 B 的脚本。
  select(docB);
  await run();
  assert.equal(captured.script, bundled);
  assert.equal(captured.options.cwd, firstRoot);
  const previousConfig = mockVscode.workspace.getConfiguration;
  mockVscode.workspace.getConfiguration = () => ({get: (key, fallback) => key === "script" ? expectedScript : fallback});
  await run();
  assert.equal(captured.script, expectedScript);
  assert.equal(captured.options.cwd, firstRoot);
  mockVscode.workspace.getConfiguration = previousConfig;
  select(editor.document);
  for (const oldLast of [true, false]) {
    const a = deferred(), b = deferred();
    mockRunner.runFile = file => file === docB.uri.fsPath ? b.promise : a.promise;
    const old = run(); await turn(); select(docB);
    const recent = run(); await turn();
    if (oldLast) { b.resolve({ stdout: "B  " }); await recent; a.reject(Error("旧请求失败")); }
    else { a.resolve({ stdout: "A 的输出" }); await old; b.resolve({ stdout: "B  " }); }
    await Promise.all([old, recent]);
    assert.match(output, /^▶ 运行 B\.zhc\n/);
    assert.ok(output.endsWith("B  ") && !/A 的输出|旧请求失败/.test(output));
    select(editor.document);
  }
  for (const [stdout, stderr] of [["   7  ", ""], [" \n\n", ""], ["", "  错误\n"], ["", ""], ["a", "b"], ["a\n", "b\n"]]) {
    mockRunner.runFile = async () => ({ stdout, stderr }); await run();
    const body = output.slice(output.indexOf("✓ 运行完成\n\n") + "✓ 运行完成\n\n".length);
    assert.equal(body, stdout && stderr ? stdout + (stdout.endsWith("\n") ? "" : "\n") + "── 标准错误 ──\n" + stderr : stdout || stderr || "（没有输出）\n");
  }
  let calls = 0;
  mockRunner.runFile = async () => { calls++; return { stdout: "新一轮" }; };
  const save = deferred(); select({ ...editor.document, save: () => save.promise });
  const waitingSave = run(); select(docB); await run(); save.resolve(true); await waitingSave;
  assert.equal(calls, 1); assert.ok(output.endsWith("新一轮"));
  const input = deferred(); let token;
  mockVscode.window.showInputBox = (_options, t) => { token = t; return input.promise; };
  select({ ...editor.document, getText: () => "输入(&n);" });
  const waitingInput = run(); await turn(); select(docB); await run();
  assert.equal(token.isCancellationRequested, true); input.resolve(undefined); await waitingInput;
  assert.equal(calls, 2); assert.ok(output.endsWith("新一轮"));
  mockVscode.window.showInputBox = async () => undefined;
  select({ ...editor.document, getText: () => "输入(&n);" }); await run();
  assert.equal(calls, 2); assert.match(output, /已取消运行/);
  // 只换活动编辑器，不发起新运行：解释器设置、脚本和工作目录仍取自 A。
  const pendingSave = deferred(); let configUri;
  mockVscode.workspace.getConfiguration = (_, uri) => { configUri = uri; return {get: (_, fallback) => fallback}; };
  mockRunner.runFile = async (file, script, options) => {
    assert.equal(file, editor.document.uri.fsPath); assert.equal(script, expectedScript);
    assert.equal(options.cwd, projectRoot); return { stdout: "原工作区" };
  };
  select({ ...editor.document, save: () => pendingSave.promise });
  const switching = run(); select(docB); pendingSave.resolve(true); await switching;
  assert.equal(configUri, editor.document.uri); assert.ok(output.endsWith("原工作区"));
  fs.unlinkSync(bundled);
  fs.rmdirSync(firstRoot);
  console.log("多根工作区与运行命令的输入传递通过");
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
