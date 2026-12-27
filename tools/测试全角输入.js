// 检查 .zhc 的全角输入规则：只在代码位置转，字符串/注释里不动。
const Module = require("module");
const path = require("path");

class Position {
  constructor(offset) {
    this.offset = offset;
  }
}
class Range {
  constructor(start, end) {
    this.start = start;
    this.end = end;
  }
}
class TextEdit {
  static replace(range, newText) {
    return { range, newText };
  }
}

const mockVscode = {
  Position,
  Range,
  TextEdit,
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
  CompletionItem: class {},
  MarkdownString: class {},
  SnippetString: class {},
  Hover: class {},
  Uri: { file: (value) => ({ fsPath: value }) },
  workspace: {
    getConfiguration: () => ({ get: (key, fallback) => fallback }),
  },
};

const originalLoad = Module._load;
Module._load = function (request) {
  if (request === "vscode") return mockVscode;
  return originalLoad.apply(this, arguments);
};

const extension = require(path.join(__dirname, "..", "vscode-zhc", "extension.js"));
const { onTypeFormatting, insideStringOrComment, needsInput } = extension._test;

function document(text) {
  return {
    languageId: "zhc",
    getText: () => text,
    offsetAt: (position) => position.offset,
    positionAt: (offset) => new Position(offset),
  };
}

function expectEdit(name, text, offset, expected) {
  const edits = onTypeFormatting(document(text), new Position(offset));
  if (edits.length !== 1 || edits[0].newText !== expected) {
    throw new Error(name + " 失败：" + JSON.stringify(edits));
  }
}

function expectNoEdit(name, text, offset) {
  const edits = onTypeFormatting(document(text), new Position(offset));
  if (edits.length !== 0) {
    throw new Error(name + " 不该转换：" + JSON.stringify(edits));
  }
}

expectEdit("单个括号", "输出（你好）", 3, "(");
expectEdit("成对括号", "输出（）", 3, "()");
expectEdit("闭合括号", "输出（）", 4, "()");
expectEdit("分号", "输出；", 3, ";");
expectEdit("等号", "整数 a＝b", 5, "=");
expectEdit("引号成对", '输出（“”）', 4, '""');
expectEdit("全角尖括号成对", "#包含 ＜＞", 5, "<>");
expectNoEdit("未补对的左引号先保留", "输出(“", 4);
expectEdit("书名号成对", "输出《》", 3, "<>");
expectEdit("全角字母", "整数 ａ", 4, "a");
expectEdit("全角数字", "整数 １", 4, "1");

expectNoEdit("字符串里的分号", '输出（“a；b”）', 6);
expectNoEdit("注释里的分号", "／／ ；", 4);
expectNoEdit("块注释里的括号", "／＊ （ ＊／", 4);

if (!insideStringOrComment('输出（“a；b') || !insideStringOrComment("／／ ；")) {
  throw new Error("字符串/注释识别失败");
}
if (insideStringOrComment("输出（")) {
  throw new Error("代码位置被误判成字符串");
}

if (!needsInput('输入（“%d”，&a）；') || !needsInput('scanf（"%d", &a）;')) {
  throw new Error("全角括号的输入没有被识别");
}
if (needsInput('// 输入（“%d”，&a）；')) {
  throw new Error("注释里的输入被误判");
}
if (needsInput('输出（“输入（”）；')) {
  throw new Error("字符串里的输入被误判");
}
expectEdit("双层角引号是字符串", "输出『』", 3, '""');
if (needsInput('输出(＂输入(＂);') || needsInput('输出(『甲『乙』输入(』);')) {
  throw new Error("字符串中的输入不应弹框");
}
expectEdit("半角头文件开括号配半角闭括号", "#包含 <数学》", 8, ">");
const header = "#包含 <输入输出。头文件>";
expectNoEdit("头文件内的句号", header, header.indexOf("。") + 1);
for (const prefix of ["/* 注释 */ ", "／＊ 跨行\n＊／ "]) {
  const included = prefix + header;
  expectNoEdit("注释后头文件名", included, included.indexOf("。") + 1);
  const notIncluded = "int a; " + included;
  expectEdit("实际代码后不是指令", notIncluded, notIncluded.indexOf("。") + 1, ";");
}
if (!needsInput("ｓｃａｎｆ　（")) throw new Error("没有识别粘贴的全角输入");

for (const [label, code, expected] of require("../tests/input-detection.json")) {
  if (needsInput(code) !== expected) throw new Error("输入检测结果不符：" + label);
}
console.log("全角输入与宏别名检测通过");


