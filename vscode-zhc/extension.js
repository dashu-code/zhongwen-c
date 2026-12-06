// 中文 C 的 VS Code 扩展：高亮由 TextMate 语法负责，这里管补全、悬停、一键运行和课程。
const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const data = require("./data.json");
const runner = require("./runner");

let extensionContext;
let outputPanel;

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

function activeFileRoot() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.uri.scheme !== "file") {
    return undefined;
  }
  const file = editor.document.uri.fsPath;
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

function resolveScript(context) {
  const config = vscode.workspace.getConfiguration("zhc");
  const configured = String(config.get("script", "") || "").trim();
  const candidates = [];

  if (configured) {
    if (path.isAbsolute(configured)) {
      candidates.push(configured);
    } else {
      const root = activeFileRoot() || workspaceFolders()[0];
      if (root) {
        candidates.push(path.join(root, configured));
      }
      candidates.push(configured);
    }
  }

  const activeRoot = activeFileRoot();
  if (activeRoot) {
    candidates.push(path.join(activeRoot, "zhc.py"));
  }
  for (const root of workspaceFolders()) {
    candidates.push(path.join(root, "zhc.py"));
  }
  candidates.push(context.asAbsolutePath("zhc.py"));

  return firstExistingFile(candidates) || candidates[candidates.length - 1];
}

function runCwd(script, file) {
  if (script) {
    const scriptRoot = path.dirname(script);
    for (const root of workspaceFolders()) {
      if (scriptRoot === root || scriptRoot.startsWith(root + path.sep)) {
        return root;
      }
    }
  }
  return activeFileRoot() || path.dirname(file);
}

function pythonCandidates() {
  const configured = String(
    vscode.workspace.getConfiguration("zhc").get("python", "") || ""
  ).trim();
  return configured ? [configured] : undefined;
}

function activeEditor() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "zhc") {
    vscode.window.showInformationMessage("先打开或新建一个 .zhc 文件。");
    return undefined;
  }
  return editor;
}

function needsInput(source) {
  return /(输入|读入)\s*\(|scanf\s*\(/.test(source);
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => {
    switch (character) {
      case "&":
        return "&amp;";
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      case '"':
        return "&quot;";
      default:
        return "&#39;";
    }
  });
}

function outputHtml(text, options = {}) {
  const label = options.label || "";
  const errorClass = options.error ? " error" : "";
  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  body {
    margin: 0;
    padding: 18px 20px;
    background: #F7F4ED;
    color: #1F1E1D;
    font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .bar { color: #6E6A63; font-size: 12px; margin-bottom: 12px; }
  pre {
    margin: 0;
    padding: 16px 18px;
    background: #FFFDF9;
    border: 1px solid #E6E1D6;
    border-radius: 12px;
    font-family: "Cascadia Code", Consolas, "Microsoft YaHei", monospace;
    font-size: 13.5px;
    line-height: 1.8;
    white-space: pre-wrap;
    word-break: break-word;
  }
  pre.error { color: #A33A2A; }
</style>
</head>
<body>
  <div class="bar">${escapeHtml(label)}</div>
  <pre class="${errorClass}">${escapeHtml(text)}</pre>
</body>
</html>`;
}

function ensurePanel() {
  if (outputPanel) {
    outputPanel.reveal(vscode.ViewColumn.Beside);
    return outputPanel;
  }
  outputPanel = vscode.window.createWebviewPanel(
    "zhc.output",
    "中文 C 输出",
    vscode.ViewColumn.Beside,
    { enableScripts: false, retainContextWhenHidden: true }
  );
  outputPanel.onDidDispose(() => {
    outputPanel = undefined;
  });
  return outputPanel;
}

function renderResult(panel, result) {
  if (result.missingPython) {
    panel.webview.html = outputHtml(
      "没找到 Python。请先安装 Python 3.10 或更新版本，然后重试。",
      { error: true, label: "缺少运行环境" }
    );
    return;
  }
  if (result.timedOut) {
    panel.webview.html = outputHtml("运行超过 20 秒，已经停止。", {
      error: true,
      label: "超时",
    });
    return;
  }

  const text =
    [result.stdout || "", result.stderr || ""]
      .filter((part) => part.trim())
      .join("\n")
      .trim() || "（没有输出）";
  const failed = !result.ok;
  const label = failed
    ? "运行失败 · 退出码 " + result.code
    : "运行完成 · " + result.duration + " ms";
  panel.webview.html = outputHtml(text, { error: failed, label });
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

  await editor.document.save();
  const file = editor.document.uri.fsPath;

  let stdinText;
  if (needsInput(editor.document.getText())) {
    stdinText = await vscode.window.showInputBox({
      prompt: "这个程序要读键盘：输入什么？多个值用空格隔开",
      placeHolder: "例如 12",
      ignoreFocusOut: true,
    });
    if (stdinText === undefined) {
      return;
    }
  }

  const panel = ensurePanel();
  panel.webview.html = outputHtml("运行中…", { label: "正在编译并运行" });

  const script = resolveScript(context);
  if (!fs.existsSync(script)) {
    vscode.window.showErrorMessage(
      "找不到 zhc.py：扩展安装不完整，请重新安装中文 C。"
    );
    return;
  }

  try {
    const result = await runner.runFile(file, script, {
      cwd: runCwd(script, file),
      pythonCandidates: pythonCandidates(),
      stdinText,
    });
    renderResult(panel, result);
  } catch (error) {
    panel.webview.html = outputHtml(String(error), {
      error: true,
      label: "运行器出错",
    });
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

  await editor.document.save();
  const file = editor.document.uri.fsPath;
  const script = resolveScript(context);
  if (!fs.existsSync(script)) {
    vscode.window.showErrorMessage(
      "找不到 zhc.py：扩展安装不完整，请重新安装中文 C。"
    );
    return;
  }
  const result = await runner.translateFile(file, script, {
    cwd: runCwd(script, file),
    pythonCandidates: pythonCandidates(),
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
    "按 Ctrl+S 保存成 .zhc 文件，然后点右上角 ▶ 运行。"
  );
}

async function openCourse(context) {
  const uri = vscode.Uri.file(
    context.asAbsolutePath(path.join("教学", "大纲.md"))
  );
  if (!fs.existsSync(uri.fsPath)) {
    vscode.window.showErrorMessage("找不到课程文档。");
    return;
  }
  await vscode.commands.executeCommand("markdown.showPreview", uri);
}

function activate(context) {
  extensionContext = context;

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
    vscode.languages.registerCompletionItemProvider("zhc", completionProvider()),
    vscode.languages.registerHoverProvider("zhc", hoverProvider()),
    vscode.commands.registerCommand("zhc.run", () => runCurrentFile(context)),
    vscode.commands.registerCommand("zhc.translate", () =>
      translateCurrentFile(context)
    ),
    vscode.commands.registerCommand("zhc.newFile", newFile),
    vscode.commands.registerCommand("zhc.course", () => openCourse(context))
  );

  const welcomed = context.globalState.get("zhc.welcomed");
  if (!welcomed) {
    context.globalState.update("zhc.welcomed", true);
    vscode.window
      .showInformationMessage(
        "中文 C 已就绪：点编辑器右上角 ▶ 运行，Ctrl+Enter 也可以。",
        "新建示例",
        "打开课程"
      )
      .then((choice) => {
        if (choice === "新建示例") {
          vscode.commands.executeCommand("zhc.newFile");
        }
        if (choice === "打开课程") {
          vscode.commands.executeCommand("zhc.course");
        }
      });
  }
}

function deactivate() {
  if (outputPanel) {
    outputPanel.dispose();
    outputPanel = undefined;
  }
}

module.exports = { activate, deactivate };
