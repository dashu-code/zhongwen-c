// 中文 C 的 VS Code 扩展：高亮由 TextMate 语法负责，这里管补全、悬停和一键运行。
const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const data = require("./data.json");
const runner = require("./runner");
const setup = require("./setup");

let runGeneration = 0;
let pendingInput;
let outputChannel;

const STARTER = [
  "#包含 <输入输出文件>",
  "",
  "整数 主函数()",
  "{",
  '    输出("你好，世界！\\n");',
  "    返回 0;",
  "}",
  "",
].join("\n");

const KIND_MAP = {
  type: vscode.CompletionItemKind.TypeParameter,
  control: vscode.CompletionItemKind.Keyword,
  function: vscode.CompletionItemKind.Function,
  constant: vscode.CompletionItemKind.Constant,
};

const TEMPLATES = [
  {
    label: "主函数（模板）",
    prefix: "主函数",
    detail: "完整程序骨架",
    doc: "生成 `整数 主函数() { ... 返回 0; }`",
    snippet: "整数 主函数()\n{\n    $0\n    返回 0;\n}",
  },
  {
    label: "如果（模板）",
    prefix: "如果",
    detail: "if 骨架",
    doc: "生成 `如果 (条件) { ... }`",
    snippet: "如果 (${1:条件})\n{\n    $0\n}",
  },
  {
    label: "循环（模板）",
    prefix: "循环",
    detail: "for 骨架",
    doc: "生成 `循环 (整数 i = 0; i < n; i = i + 1) { ... }`",
    snippet:
      "循环 (整数 ${1:i} = 0; ${1:i} < ${2:n}; ${1:i} = ${1:i} + 1)\n{\n    $0\n}",
  },
  {
    label: "只要（模板）",
    prefix: "只要",
    detail: "while 骨架",
    doc: "生成 `只要 (条件) { ... }`",
    snippet: "只要 (${1:条件})\n{\n    $0\n}",
  },
];

function wordRange(document, position) {
  return document.getWordRangeAtPosition(position, /[\p{L}\p{N}_]+/u);
}

function completionProvider() {
  return {
    provideCompletionItems(document, position) {
      const range = wordRange(document, position);
      const prefix = range ? document.getText(range) : "";
      const replacement = range
        ? new vscode.Range(range.start, position)
        : undefined;

      const items = [];
      for (const entry of data.items) {
        if (prefix && !entry.label.startsWith(prefix)) {
          continue;
        }
        const item = new vscode.CompletionItem(
          entry.label,
          KIND_MAP[entry.kind] || vscode.CompletionItemKind.Text
        );
        item.detail = "→ " + entry.c;
        item.documentation = new vscode.MarkdownString(
          entry.doc || "对应 C 的 `" + entry.c + "`。"
        );
        item.insertText = entry.label;
        item.filterText = entry.label;
        item.sortText = entry.label;
        item.range = replacement;
        items.push(item);
      }

      for (const template of TEMPLATES) {
        if (
          prefix &&
          !template.label.startsWith(prefix) &&
          !template.prefix.startsWith(prefix)
        ) {
          continue;
        }
        const item = new vscode.CompletionItem(
          template.label,
          vscode.CompletionItemKind.Snippet
        );
        item.detail = template.detail;
        item.documentation = new vscode.MarkdownString(template.doc);
        item.insertText = new vscode.SnippetString(template.snippet);
        item.filterText = template.prefix;
        item.sortText = "~" + template.label;
        item.range = replacement;
        items.push(item);
      }

      return items;
    },
  };
}

function hoverProvider() {
  const index = new Map(data.items.map((item) => [item.label, item]));
  return {
    provideHover(document, position) {
      const range = wordRange(document, position);
      if (!range) {
        return undefined;
      }
      const word = document.getText(range);
      const entry = index.get(word);
      if (!entry) {
        return undefined;
      }
      const markdown = new vscode.MarkdownString();
      markdown.appendMarkdown(
        "**" + word + "** → `" + entry.c + "`\n\n" + (entry.doc || "")
      );
      return new vscode.Hover(markdown, range);
    },
  };
}

function workspaceFolders() {
  return (vscode.workspace.workspaceFolders || []).map(
    (folder) => folder.uri.fsPath
  );
}

function fileRoot(uri) {
  if (uri.scheme !== "file") {
    return undefined;
  }
  const file = uri.fsPath;
  for (const root of workspaceFolders()) {
    if (file === root || file.startsWith(root + path.sep)) {
      return root;
    }
  }
  return path.dirname(file);
}

function firstExistingFile(candidates) {
  for (const candidate of candidates) {
    if (!candidate) {
      continue;
    }
    try {
      if (fs.statSync(candidate).isFile()) {
        return candidate;
      }
    } catch (_) {
      // 继续找下一个
    }
  }
  return undefined;
}

function resolveScript(context, uri) {
  const config = vscode.workspace.getConfiguration("zhc", uri);
  const configured = String(config.get("script", "") || "").trim();
  const candidates = [];

  if (configured) {
    if (path.isAbsolute(configured)) {
      candidates.push(configured);
    } else {
      const root = fileRoot(uri) || workspaceFolders()[0];
      if (root) {
        candidates.push(path.join(root, configured));
      }
      candidates.push(configured);
    }
  }

  const activeRoot = fileRoot(uri);
  if (activeRoot) {
    candidates.push(path.join(activeRoot, "zhc.py"));
  }
  for (const root of workspaceFolders()) {
    candidates.push(path.join(root, "zhc.py"));
  }
  candidates.push(context.asAbsolutePath("zhc.py"));

  return firstExistingFile(candidates) || candidates[candidates.length - 1];
}

function runCwd(script, uri) {
  if (script) {
    const scriptRoot = path.dirname(script);
    for (const root of workspaceFolders()) {
      if (scriptRoot === root || scriptRoot.startsWith(root + path.sep)) {
        return root;
      }
    }
  }
  return fileRoot(uri) || path.dirname(uri.fsPath);
}

function pythonCandidates(uri) {
  const configured = String(
    vscode.workspace.getConfiguration("zhc", uri).get("python", "") || ""
  ).trim();
  return configured ? [configured] : undefined;
}

function setupRoot(context) {
  if (process.platform !== 'win32' || process.arch !== 'x64' || vscode.env?.remoteName ||
      context.globalStorageUri?.scheme !== 'file') return undefined;
  return path.join(context.globalStorageUri.fsPath, 'toolchain');
}

function runtimeOptions(context, uri) {
  const root = setupRoot(context), configured = pythonCandidates(uri);
  return root ? setup.runtime(root, configured) : { pythonCandidates: configured };
}

const ready = new Set(), configuring = new Map();
function ensureTools(context, uri, explicit = false) {
  const root = setupRoot(context);
  if (!root) {
    if (explicit) vscode.window.showInformationMessage('一键配置仅支持本机 Windows x64 版 VS Code。其他环境请手动准备 Python 和 C 编译器。');
    return Promise.resolve(!explicit);
  }
  if (!vscode.workspace.isTrusted) {
    vscode.window.showWarningMessage('当前是受限模式，未安装或运行工具。请仅在自己创建或信任的文件夹中配置。');
    return Promise.resolve(false);
  }
  const configured = pythonCandidates(uri), key = JSON.stringify([root, configured]);
  if (!explicit && ready.has(key)) return Promise.resolve(true);
  if (configuring.has(key)) return configuring.get(key);
  ready.delete(key);
  const task = Promise.resolve(vscode.window.withProgress({ location: vscode.ProgressLocation.Notification,
    title: '中文 C：配置编程环境', cancellable: true }, async (progress, token) => {
    const controller = new AbortController();
    const cancel = token.onCancellationRequested(() => controller.abort());
    try {
      const ok = await setup.configure({ root, configured, script: context.asAbsolutePath('zhc.py'),
        signal: controller.signal, report: message => progress.report({ message }),
        confirm: async keys => {
          const items = keys.map(k => setup.tools[k]);
          const total = Math.ceil(items.reduce((n,t) => n + t.bytes, 0) / 1e6);
          return await vscode.window.showInformationMessage(`需要下载${items.map(t => t.label).join('、')}（约 ${total} MB）。`,
            { modal: true, detail: 'Python 来自 python.org，GCC 来自 w64devkit 官方 GitHub 发布页。下载后校验，只供中文 C 使用，不改系统 Path。' }, '帮我安装') === '帮我安装';
        } });
      if (ok) ready.add(key);
      return ok;
    } catch (e) {
      if (!controller.signal.aborted) {
        getOutput().appendLine('环境配置失败：' + e.message);
        // Do not retry recursively until this task has left the in-flight map.
        void vscode.window.showErrorMessage('中文 C 未配置完成：' + e.message, '重试配置').then(choice => {
          if (choice) vscode.commands.executeCommand('zhc.setup');
        });
      }
      return false;
    } finally { cancel.dispose(); }
  }));
  configuring.set(key, task);
  return task.finally(() => configuring.delete(key));
}

function activeEditor() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "zhc") {
    vscode.window.showInformationMessage("先打开或新建一个 .zhc 文件。");
    return undefined;
  }
  return editor;
}

// 两个编辑器功能共用引号/注释边界；不改动文本。-1 表示直到文末仍未结束。
const QUOTES = new Map([
  ['"', ['"']], ["'", ["'"]], ["＂", ["＂"]], ["＇", ["＇"]],
  ["‘", ["’"]], ["“", ["”", true]], ["「", ["」", true]], ["『", ["』", true]],
]);
function protectedEnd(text, i) {
  const pair = text.slice(i, i + 2);
  if (pair === "//" || pair === "／／") return text.indexOf("\n", i + 2);
  if (pair === "/*" || pair === "／＊") {
    const end = text.indexOf(pair === "/*" ? "*/" : "＊／", i + 2);
    return end < 0 ? -1 : end + 2;
  }
  const open = text[i];
  if (!QUOTES.has(open)) return 0;
  const [close, nested] = QUOTES.get(open);
  let depth = 1;
  for (let j = i + 1; j < text.length; j++) {
    if (text[j] === "\\") j++;
    else if (nested && text[j] === open) depth++;
    else if (text[j] === close && --depth === 0) return j + 1;
  }
  return -1;
}

// 输入提示只检查本文件，不执行预处理器。两个前端共用同一组行为用例。
function inputCode(source) {
  source = source.replace(/\\\r?\n/g, "");
  const parts = [];
  let start = 0;
  for (let i = 0; i < source.length;) {
    const end = protectedEnd(source, i);
    if (!end) { i++; continue; }
    const next = end < 0 ? source.length : end;
    parts.push(source.slice(start, i), QUOTES.has(source[i]) ? "@" : " ",
      source.slice(i, next).replace(/[^\n]/g, ""));
    start = i = next;
  }
  parts.push(source.slice(start));
  return parts.join("")
    .replace(/[！-～]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) - 0xfee0))
    .replace(/[\p{L}\p{N}_]+/gu, (word) => word === "输入" || word === "读入" ? "scanf" : word);
}

function inputMacroTarget(body) {
  if (body.startsWith("(")) {
    const forward = /^\(([^()]*)\)\s*([\p{L}_][\p{L}\p{N}_]*)\s*\([^()]*\)\s*$/u.exec(body);
    if (forward && !(forward[1].match(/[\p{L}_][\p{L}\p{N}_]*/gu) || []).includes(forward[2])) return forward[2];
    return null;
  }
  const name = body.trim();
  return /^[\p{L}_][\p{L}\p{N}_]*$/u.test(name) ? name : null;
}

function needsInput(source) {
  const functions = new Set(["scanf", "getchar", "fgets"]);
  const aliases = new Map();
  let previous = null;
  for (const line of inputCode(source).split(/\r?\n/)) {
    if (line.trimStart().startsWith("#")) {
      const def = /^\s*#\s*(define|定义|undef|取消定义)\s+([\p{L}_][\p{L}\p{N}_]*)(.*)$/u.exec(line);
      if (def) {
        if (def[1] === "undef" || def[1] === "取消定义") aliases.delete(def[2]);
        else aliases.set(def[2], inputMacroTarget(def[3]));
      }
      previous = null;
      continue;
    }
    for (const [token] of line.matchAll(/[\p{L}\p{N}_]+|\S/gu)) {
      if (token === "(" && previous !== null) {
        let name = previous;
        const seen = new Set();
        while (aliases.has(name) && !seen.has(name)) {
          seen.add(name);
          name = aliases.get(name);
        }
        if (!seen.has(name) && functions.has(name)) return true;
      }
      previous = token;
    }
  }
  return false;
}

const TO_ASCII = {
  "（": "(", "）": ")", "｛": "{", "｝": "}", "【": "[", "】": "]",
  "；": ";", "，": ",", "：": ":", "、": ",", "。": ";",
  "＜": "<", "＞": ">", "〈": "<", "〉": ">", "《": "<", "》": ">",
  "＝": "=", "＋": "+", "－": "-", "＊": "*", "／": "/",
  "％": "%", "！": "!", "＆": "&", "｜": "|", "＾": "^",
  "～": "~", "？": "?", "＃": "#", "“": '"', "”": '"',
  "‘": "'", "’": "'", "「": '"', "」": '"', "『": '"', "』": '"',
};
const PAIR_CLOSE = {
  "（": "）", "｛": "｝", "【": "】", "“": "”", "‘": "’",
  "〈": "〉", "《": "》", "「": "」", "『": "』",
};
const PAIR_CLOSE_ASCII = {
  "（": ")", "｛": "}", "【": "]", "“": '"', "‘": "'",
  "〈": ">", "《": ">", "「": '"', "『": '"',
};
const PAIR_OPEN = {
  "）": "（", "｝": "｛", "】": "【", "”": "“", "’": "‘",
  "〉": "〈", "》": "《", "」": "「", "』": "『",
};
for (let i = 0; i < 10; i += 1) {
  TO_ASCII[String.fromCharCode(0xff10 + i)] = String(i);
}
for (let i = 0; i < 26; i += 1) {
  TO_ASCII[String.fromCharCode(0xff21 + i)] = String.fromCharCode(65 + i);
  TO_ASCII[String.fromCharCode(0xff41 + i)] = String.fromCharCode(97 + i);
}
const ON_TYPE_TRIGGERS = Object.keys(TO_ASCII);

// null 表示光标仍在注释/字符串内。已结束的块注释是空白，不引入逻辑换行。
function codeLineBefore(text) {
  let prefix = "", start = 0;
  for (let i = 0; i < text.length;) {
    const end = protectedEnd(text, i);
    if (end < 0) return null;
    if (end) {
      prefix += text.slice(start, i) + (QUOTES.has(text[i]) ? "@" : " ");
      start = i = end;
    } else {
      if (text[i] === "\n") { prefix = ""; start = i + 1; }
      i++;
    }
  }
  return prefix + text.slice(start);
}

function insideStringOrComment(text) {
  return codeLineBefore(text) === null;
}

function onTypeFormatting(document, position) {
  if (!vscode.workspace.getConfiguration("zhc").get("autoHalfWidth", true)) {
    return [];
  }
  const offset = document.offsetAt(position);
  if (offset <= 0) {
    return [];
  }
  const text = document.getText();
  const startOffset = offset - 1;
  const typed = text.slice(startOffset, offset);
  if (!(typed in TO_ASCII)) {
    return [];
  }
  const before = text.slice(0, startOffset);
  // 头文件名中的「。」是别名的一部分，不是分号。
  const line = codeLineBefore(before);
  if (line === null) return [];
  const header = /^\s*[＃#]\s*(?:包含|include)\s*([<＜《〈])[^>＞》〉]*$/u.exec(line);
  if (header && !(header[1] === "<" && TO_ASCII[typed] === ">")) {
    return [];
  }

  const next = text.slice(offset, offset + 1);
  const close = PAIR_CLOSE[typed];
  if (close && next === close) {
    return [
      vscode.TextEdit.replace(
        new vscode.Range(
          document.positionAt(startOffset),
          document.positionAt(offset + 1)
        ),
        TO_ASCII[typed] + PAIR_CLOSE_ASCII[typed]
      ),
    ];
  }

  const open = PAIR_OPEN[typed];
  if (open) {
    const previous = text.slice(startOffset - 1, startOffset);
    if (previous === open) {
      return [
        vscode.TextEdit.replace(
          new vscode.Range(
            document.positionAt(startOffset - 1),
            position
          ),
          TO_ASCII[open] + TO_ASCII[typed]
        ),
      ];
    }
  }

  return [
    vscode.TextEdit.replace(
      new vscode.Range(document.positionAt(startOffset), position),
      TO_ASCII[typed]
    ),
  ];
}

function getOutput() {
  if (!outputChannel) {
    outputChannel = vscode.window.createOutputChannel("中文 C");
  }
  return outputChannel;
}

function renderResult(channel, result) {
  if (result.missingPython) {
    channel.appendLine(
      "✗ 没找到 Python。请先安装 Python 3.10 或更新版本，然后重试。"
    );
    return;
  }
  if (result.timedOut) {
    channel.appendLine("✗ 运行超过 20 秒，已经停止。");
    return;
  }
  if (result.error) {
    channel.appendLine("✗ " + String(result.error));
    return;
  }

  const ok = result.ok !== false;
  const duration =
    typeof result.duration === "number" ? " · " + result.duration + " ms" : "";
  const code = ok ? "" : " · 退出码 " + (result.code ?? "?");
  channel.appendLine((ok ? "✓ 运行完成" : "✗ 运行失败") + duration + code);
  channel.appendLine("");

  const { stdout, stderr } = result;
  if (!stdout && !stderr) channel.appendLine("（没有输出）");
  if (stdout) channel.append(stdout);
  if (stdout && stderr) {
    if (!stdout.endsWith("\n")) channel.append("\n");
    channel.appendLine("── 标准错误 ──");
  }
  if (stderr) channel.append(stderr);
}

async function runCurrentFile(context) {
  const editor = activeEditor();
  if (!editor) {
    return;
  }
  if (editor.document.isUntitled) {
    vscode.window.showInformationMessage(
      "先按 Ctrl+S 保存成 .zhc 文件，再运行。"
    );
    return;
  }

  // 在第一个 await 前确定归属。旧进程可自行结束，但不再动新面板。
  const generation = ++runGeneration;
  if (pendingInput) pendingInput.cancel();
  const { document } = editor;
  const uri = document.uri;
  const file = uri.fsPath;
  const channel = getOutput();
  channel.clear();
  channel.show(true);
  channel.appendLine("▶ 运行 " + path.basename(file));
  try {
    const saved = await document.save();
    if (generation !== runGeneration) return;
    if (!saved) {
      channel.appendLine("文件未保存，已取消运行。");
      return;
    }
    if (!await ensureTools(context, uri)) {
      if (generation === runGeneration) channel.appendLine('本次没有运行。可在命令面板选择「中文 C: 一键配置编程环境」重试。');
      return;
    }
    if (generation !== runGeneration) return;
    let stdinText;
    if (needsInput(document.getText())) {
      const prompt = new vscode.CancellationTokenSource();
      pendingInput = prompt;
      try {
        stdinText = await vscode.window.showInputBox({
          prompt: "这个程序要读键盘：输入什么？多个值用空格隔开",
          placeHolder: "例如 12", ignoreFocusOut: true,
        }, prompt.token);
      } finally {
        if (pendingInput === prompt) pendingInput = undefined;
        prompt.dispose();
      }
      if (generation !== runGeneration) return;
      if (stdinText === undefined) {
        channel.appendLine("已取消运行。");
        return;
      }
    }
    const script = resolveScript(context, uri);
    if (!fs.existsSync(script)) {
      const message = "找不到 zhc.py：扩展安装不完整，请重新安装中文 C。";
      channel.appendLine("✗ " + message);
      vscode.window.showErrorMessage(message);
      return;
    }
    const result = await runner.runFile(file, script, {
      ...runtimeOptions(context, uri), cwd: runCwd(script, uri), stdinText,
    });
    if (generation !== runGeneration) return;
    channel.appendLine("");
    renderResult(channel, result);
  } catch (error) {
    if (generation !== runGeneration) return;
    channel.appendLine("✗ 运行器出错：" + String(error));
  }
}

async function translateCurrentFile(context) {
  const editor = activeEditor();
  if (!editor) {
    return;
  }
  if (editor.document.isUntitled) {
    vscode.window.showInformationMessage(
      "先按 Ctrl+S 保存成 .zhc 文件，再翻译。"
    );
    return;
  }

  if (!(await editor.document.save())) return;
  const file = editor.document.uri.fsPath;
  const script = resolveScript(context, editor.document.uri);
  if (!fs.existsSync(script)) {
    vscode.window.showErrorMessage(
      "找不到 zhc.py：扩展安装不完整，请重新安装中文 C。"
    );
    return;
  }
  const result = await runner.translateFile(file, script, {
    cwd: runCwd(script, editor.document.uri),
    ...runtimeOptions(context, editor.document.uri),
  });

  if (result.missingPython) {
    vscode.window.showErrorMessage("没找到 Python，请先安装 Python 3.10+。");
    return;
  }
  if (!result.ok) {
    vscode.window.showErrorMessage(
      (result.stderr || result.stdout).trim() || "翻译失败"
    );
    return;
  }

  const document = await vscode.workspace.openTextDocument({
    content: result.stdout,
    language: "c",
  });
  await vscode.window.showTextDocument(document, { preview: false });
}

async function newFile() {
  const document = await vscode.workspace.openTextDocument({
    content: STARTER,
    language: "zhc",
  });
  await vscode.window.showTextDocument(document, { preview: false });
  vscode.window.showInformationMessage(
    "按 Ctrl+S 保存成 .zhc 文件，然后点右上角「中」运行。"
  );
}

function activate(context) {
  const status = vscode.window.createStatusBarItem(
    vscode.StatusBarAlignment.Left,
    100
  );
  status.text = "$(play) 运行 中文 C";
  status.tooltip = "运行当前 .zhc 文件（Ctrl+Enter）";
  status.command = "zhc.run";
  context.subscriptions.push(status);

  function updateStatus() {
    const editor = vscode.window.activeTextEditor;
    if (editor && editor.document.languageId === "zhc") {
      status.show();
    } else {
      status.hide();
    }
  }
  updateStatus();
  context.subscriptions.push(
    vscode.window.onDidChangeActiveTextEditor(updateStatus)
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('zhc.setup', async () => {
      if (await ensureTools(context, vscode.window.activeTextEditor?.document.uri, true)) {
        const choice = await vscode.window.showInformationMessage('配置完成！已实际编译并运行：你好，世界！', '新建示例');
        if (choice) await newFile();
      }
    }),
    vscode.languages.registerCompletionItemProvider("zhc", completionProvider()),
    vscode.languages.registerHoverProvider("zhc", hoverProvider()),
    vscode.languages.registerOnTypeFormattingEditProvider(
      "zhc",
      { provideOnTypeFormattingEdits: onTypeFormatting },
      ...ON_TYPE_TRIGGERS
    ),
    vscode.commands.registerCommand("zhc.run", () => runCurrentFile(context)),
    vscode.commands.registerCommand("zhc.translate", () =>
      translateCurrentFile(context)
    ),
    vscode.commands.registerCommand("zhc.newFile", newFile)
  );

  const welcomed = context.globalState.get("zhc.welcomed");
  if (!welcomed) {
    context.globalState.update("zhc.welcomed", true);
    vscode.window
      .showInformationMessage(
        "欢迎使用中文 C！新建示例后，点右上角「中」运行。",
        ...(setupRoot(context) ? ['一键配置'] : []), "新建示例"
      )
      .then((choice) => {
        if (choice === '一键配置') vscode.commands.executeCommand('zhc.setup');
        else if (choice === "新建示例") {
          vscode.commands.executeCommand("zhc.newFile");
        }
      });
  }
}

function deactivate() {
  ++runGeneration;
  if (pendingInput) pendingInput.cancel();
  if (outputChannel) {
    outputChannel.dispose();
    outputChannel = undefined;
  }
}

module.exports = {
  activate,
  deactivate,
  _test: { onTypeFormatting, insideStringOrComment, needsInput },
};
