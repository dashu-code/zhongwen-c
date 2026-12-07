// 中文 C 的 VS Code 扩展：高亮由 TextMate 语法负责，这里管补全、悬停和一键运行。
const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const data = require("./data.json");
const runner = require("./runner");

let extensionContext;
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
  const inputFunctions = new Set(["输入", "读入", "scanf", "getchar", "fgets", "gets"]);
  let i = 0;
  let quote = null;
  let depth = 0;
  let lineComment = false;
  let blockComment = false;

  while (i < source.length) {
    const ch = source[i];

    if (lineComment) {
      if (ch === "\n") {
        lineComment = false;
      }
      i += 1;
      continue;
    }
    if (blockComment) {
      if (source.startsWith("*/", i) || source.startsWith("＊／", i)) {
        blockComment = false;
        i += 2;
      } else {
        i += 1;
      }
      continue;
    }
    if (quote) {
      if (ch === "\\" && i + 1 < source.length) {
        i += 2;
        continue;
      }
      if (quote === "”") {
        if (ch === "“") {
          depth += 1;
          i += 1;
          continue;
        }
        if (ch === "”") {
          if (depth > 0) {
            depth -= 1;
          } else {
            quote = null;
          }
          i += 1;
          continue;
        }
        if (ch === '"') {
          quote = null;
          i += 1;
          continue;
        }
      } else if (quote === "’") {
        if (ch === "’" || ch === "'") {
          quote = null;
          i += 1;
          continue;
        }
      } else if (ch === quote) {
        quote = null;
        i += 1;
        continue;
      }
      i += 1;
      continue;
    }

    if (source.startsWith("//", i) || source.startsWith("／／", i)) {
      lineComment = true;
      i += 2;
      continue;
    }
    if (source.startsWith("/*", i) || source.startsWith("／＊", i)) {
      blockComment = true;
      i += 2;
      continue;
    }
    if (ch === '"' || ch === "“") {
      quote = ch === '"' ? '"' : "”";
      depth = 0;
      i += 1;
      continue;
    }
    if (ch === "'" || ch === "‘") {
      quote = ch === "'" ? "'" : "’";
      i += 1;
      continue;
    }
    if (ch === "「") {
      quote = "」";
      i += 1;
      continue;
    }
    if (ch === "『") {
      quote = "』";
      i += 1;
      continue;
    }

    if (/[\p{L}\p{N}_]/u.test(ch)) {
      let end = i + 1;
      while (end < source.length && /[\p{L}\p{N}_]/u.test(source[end])) {
        end += 1;
      }
      const word = source.slice(i, end);
      if (inputFunctions.has(word)) {
        let j = end;
        while (j < source.length && /[ \t]/.test(source[j])) {
          j += 1;
        }
        if (source[j] === "(" || source[j] === "（") {
          return true;
        }
      }
      i = end;
      continue;
    }

    i += 1;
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
  "‘": "'", "’": "'", "「": '"', "」": '"', "『": "'", "』": "'",
};
const PAIR_CLOSE = {
  "（": "）", "｛": "｝", "【": "】", "“": "”", "‘": "’",
  "〈": "〉", "《": "》", "「": "」", "『": "』",
};
const PAIR_CLOSE_ASCII = {
  "（": ")", "｛": "}", "【": "]", "“": '"', "‘": "'",
  "〈": ">", "《": ">", "「": '"', "『": "'",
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

function insideStringOrComment(text) {
  let i = 0;
  let quote = null;
  let depth = 0;
  let line = false;
  let block = false;

  while (i < text.length) {
    const ch = text[i];

    if (line) {
      if (ch === "\n") {
        line = false;
      }
      i += 1;
      continue;
    }
    if (block) {
      if (text.startsWith("*/", i) || text.startsWith("＊／", i)) {
        block = false;
        i += 2;
      } else {
        i += 1;
      }
      continue;
    }
    if (quote) {
      if (ch === "\\" && i + 1 < text.length) {
        i += 2;
        continue;
      }
      if (quote === "”") {
        if (ch === "“") {
          depth += 1;
          i += 1;
          continue;
        }
        if (ch === "”") {
          if (depth > 0) {
            depth -= 1;
          } else {
            quote = null;
          }
          i += 1;
          continue;
        }
        if (ch === '"') {
          quote = null;
          i += 1;
          continue;
        }
      } else if (quote === "’") {
        if (ch === "’" || ch === "'") {
          quote = null;
          i += 1;
          continue;
        }
      } else if (ch === quote) {
        quote = null;
        i += 1;
        continue;
      }
      i += 1;
      continue;
    }

    if (text.startsWith("//", i) || text.startsWith("／／", i)) {
      line = true;
      i += 2;
      continue;
    }
    if (text.startsWith("/*", i) || text.startsWith("／＊", i)) {
      block = true;
      i += 2;
      continue;
    }
    if (ch === '"' || ch === "“") {
      quote = ch === '"' ? '"' : "”";
      depth = 0;
      i += 1;
      continue;
    }
    if (ch === "'" || ch === "‘") {
      quote = ch === "'" ? "'" : "’";
      i += 1;
      continue;
    }
    if (ch === "「") {
      quote = "」";
      i += 1;
      continue;
    }
    if (ch === "『") {
      quote = "』";
      i += 1;
      continue;
    }
    i += 1;
  }

  return Boolean(quote || line || block);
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
  if (insideStringOrComment(text.slice(0, startOffset))) {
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

function toAscii(text) {
  const out = [];
  let i = 0;
  let quote = null;
  let depth = 0;
  let lineComment = false;
  let blockComment = false;

  while (i < text.length) {
    const ch = text[i];

    if (lineComment) {
      out.push(ch);
      if (ch === "\n") {
        lineComment = false;
      }
      i += 1;
      continue;
    }
    if (blockComment) {
      if (text.startsWith("＊／", i) || text.startsWith("*/", i)) {
        out.push("*/");
        blockComment = false;
        i += 2;
      } else {
        out.push(ch);
        i += 1;
      }
      continue;
    }
    if (quote) {
      if (ch === "\\" && i + 1 < text.length) {
        out.push(ch, text[i + 1]);
        i += 2;
        continue;
      }
      if (quote === "”") {
        if (ch === "“") {
          depth += 1;
          out.push(ch);
          i += 1;
          continue;
        }
        if (ch === "”") {
          if (depth > 0) {
            depth -= 1;
            out.push(ch);
          } else {
            out.push('"');
            quote = null;
          }
          i += 1;
          continue;
        }
        if (ch === '"') {
          out.push('"');
          quote = null;
          i += 1;
          continue;
        }
      } else if (quote === "’") {
        if (ch === "’" || ch === "'") {
          out.push("'");
          quote = null;
          i += 1;
          continue;
        }
      } else if (quote === "」" || quote === "』") {
        if (ch === quote) {
          out.push(quote === "」" ? '"' : "'");
          quote = null;
          i += 1;
          continue;
        }
      } else if (ch === quote) {
        out.push(quote);
        quote = null;
        i += 1;
        continue;
      }
      out.push(ch);
      i += 1;
      continue;
    }

    if (text.startsWith("／／", i) || text.startsWith("//", i)) {
      out.push("//");
      lineComment = true;
      i += 2;
      continue;
    }
    if (text.startsWith("／＊", i) || text.startsWith("/*", i)) {
      out.push("/*");
      blockComment = true;
      i += 2;
      continue;
    }
    if (ch === "“") {
      out.push('"');
      quote = "”";
      depth = 0;
      i += 1;
      continue;
    }
    if (ch === "”" || ch === '"') {
      out.push('"');
      quote = '"';
      i += 1;
      continue;
    }
    if (ch === "‘") {
      out.push("'");
      quote = "’";
      i += 1;
      continue;
    }
    if (ch === "’" || ch === "'") {
      out.push("'");
      quote = "'";
      i += 1;
      continue;
    }
    if (ch === "「") {
      out.push('"');
      quote = "」";
      i += 1;
      continue;
    }
    if (ch === "」") {
      out.push('"');
      quote = '"';
      i += 1;
      continue;
    }
    if (ch === "『") {
      out.push("'");
      quote = "』";
      i += 1;
      continue;
    }
    if (ch === "』") {
      out.push("'");
      quote = "'";
      i += 1;
      continue;
    }

    out.push(TO_ASCII[ch] || ch);
    i += 1;
  }

  return out.join("");
}

async function normalizeDocument(editor) {
  const original = editor.document.getText();
  const converted = toAscii(original);
  if (converted === original) {
    return false;
  }
  const edit = new vscode.WorkspaceEdit();
  edit.replace(
    editor.document.uri,
    new vscode.Range(
      editor.document.positionAt(0),
      editor.document.positionAt(original.length)
    ),
    converted
  );
  const applied = await vscode.workspace.applyEdit(edit);
  if (!applied) {
    return false;
  }
  await editor.document.save();
  return true;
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

  const text = [result.stdout || "", result.stderr || ""]
    .filter((part) => part.trim())
    .join("\n")
    .trim();
  channel.appendLine(text || "（没有输出）");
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
  const normalized = await normalizeDocument(editor);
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

  const channel = getOutput();
  channel.clear();
  channel.show(true);
  channel.appendLine("▶ 运行 " + path.basename(file));
  if (normalized) {
    channel.appendLine("（已自动把代码区的全角语法转成英文）");
  }

  const script = resolveScript(context);
  if (!fs.existsSync(script)) {
    channel.appendLine("");
    channel.appendLine(
      "✗ 找不到 zhc.py：扩展安装不完整，请重新安装中文 C。"
    );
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
    channel.appendLine("");
    renderResult(channel, result);
  } catch (error) {
    channel.appendLine("");
    channel.appendLine("✗ 运行器出错");
    channel.appendLine(String(error));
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
  await normalizeDocument(editor);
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
        "中文 C 已就绪：点编辑器右上角 ▶ 运行，Ctrl+Enter 也可以。",
        "新建示例"
      )
      .then((choice) => {
        if (choice === "新建示例") {
          vscode.commands.executeCommand("zhc.newFile");
        }
      });
  }
}

function deactivate() {
  if (outputChannel) {
    outputChannel.dispose();
    outputChannel = undefined;
  }
}

module.exports = {
  activate,
  deactivate,
  _test: { onTypeFormatting, insideStringOrComment, needsInput, toAscii },
};
