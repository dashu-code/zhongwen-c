// 用 vscode-textmate 真正跑一遍语法，确认关键词、字符串、注释能拿到 scope。
// 运行前：npm install vscode-textmate vscode-oniguruma
// 运行：NODE_PATH=<node_modules> node vscode-zhc/test-grammar.js
const fs = require("fs");
const path = require("path");
const vsctm = require("vscode-textmate");
const oniguruma = require("vscode-oniguruma");

async function main() {
  const onigMain = require.resolve("vscode-oniguruma");
  const wasmPath = path.join(path.dirname(onigMain), "onig.wasm");
  const wasm = fs.readFileSync(wasmPath);
  const wasmBuffer = wasm.buffer.slice(
    wasm.byteOffset,
    wasm.byteOffset + wasm.byteLength
  );
  const onigLib = oniguruma.loadWASM(wasmBuffer).then(() => ({
    createOnigScanner: (patterns) => new oniguruma.OnigScanner(patterns),
    createOnigString: (value) => new oniguruma.OnigString(value),
  }));

  const grammarPath = path.join(__dirname, "syntaxes", "zhc.tmLanguage.json");
  const rawGrammar = vsctm.parseRawGrammar(
    fs.readFileSync(grammarPath, "utf8"),
    grammarPath
  );
  const registry = new vsctm.Registry({
    onigLib,
    loadGrammar: async (scopeName) =>
      scopeName === "source.zhc" ? rawGrammar : null,
  });
  const grammar = await registry.loadGrammar("source.zhc");
  if (!grammar) {
    throw new Error("语法没有加载成功");
  }

  const lines = [
    "＃包含 <输入输出文件>",
    "整数 主函数()",
    "{",
    '    输出("你好，世界！\\n");',
    '    如果 (分数 >= 60) { 返回 1; }',
    "    整数 总数 ＝ １ ＋ ２；",
    "    布尔 旗 ＝ 真；",
    "    输出（“全角引号”）；",
    "    输出（“甲”， “乙”）；",
    "    // 注释",
    "    ／／ 全角注释",
    "}",
  ];

  let stack = vsctm.INITIAL;
  const scopes = new Set();
  for (const line of lines) {
    const result = grammar.tokenizeLine(line, stack);
    stack = result.ruleStack;
    for (const token of result.tokens) {
      for (const scope of token.scopes) {
        scopes.add(scope);
      }
    }
  }

  const required = [
    "meta.preprocessor.zhc",
    "storage.type.zhc",
    "keyword.control.zhc",
    "support.function.zhc",
    "string.quoted.double.zhc",
    "comment.line.double-slash.zhc",
    "keyword.operator.zhc",
    "constant.language.zhc",
    "punctuation.definition.block.zhc",
    "punctuation.terminator.zhc",
    "punctuation.separator.zhc",
  ];
  for (const scope of required) {
    if (!scopes.has(scope)) {
      throw new Error("缺少 scope：" + scope);
    }
  }

  const found = [...scopes].filter((scope) => scope.endsWith(".zhc")).sort();
  console.log("语法高亮检查通过，命中 scope：");
  console.log(found.join("\n"));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
