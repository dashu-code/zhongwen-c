// 后台运行测试：不经过 VS Code，直接验证 runner 能编译、运行、拿到输出。
// 运行：node vscode-zhc/test-runner.js
const fs = require("fs");
const os = require("os");
const path = require("path");
const runner = require("./runner");

async function main() {
  const local = path.join(__dirname, "zhc.py");
  const zhcPath = fs.existsSync(local)
    ? local
    : path.join(__dirname, "..", "zhc.py");
  if (!fs.existsSync(zhcPath)) {
    throw new Error("找不到 zhc.py");
  }

  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "zhc-runner-"));
  const file = path.join(folder, "测试.zhc");
  fs.writeFileSync(
    file,
    [
      "#包含 <输入输出文件>",
      "",
      "整数 主函数()",
      "{",
      '    输出("runner ok\\n");',
      "    返回 0;",
      "}",
      "",
    ].join("\n"),
    "utf8"
  );

  const result = await runner.runFile(file, zhcPath, { cwd: folder });
  if (!result.ok || !result.stdout.includes("runner ok")) {
    throw new Error("运行结果不对：" + JSON.stringify(result));
  }

  const missing = await runner.runFile(file, zhcPath, {
    cwd: folder,
    pythonCandidates: ["definitely-not-python-xyz"],
  });
  if (!missing.missingPython) {
    throw new Error("缺 Python 时没有报 missingPython");
  }

  const inputFile = path.join(folder, "输入.zhc");
  fs.writeFileSync(
    inputFile,
    [
      "#包含 <输入输出文件>",
      "",
      "整数 主函数()",
      "{",
      "    整数 年龄 = 0;",
      '    输入("%d", &年龄);',
      '    输出("%d\\n", 年龄 + 1);',
      "    返回 0;",
      "}",
      "",
    ].join("\n"),
    "utf8"
  );
  const withInput = await runner.runFile(inputFile, zhcPath, {
    cwd: folder,
    stdinText: "12",
  });
  if (!withInput.ok || !withInput.stdout.includes("13")) {
    throw new Error("带输入运行不对：" + JSON.stringify(withInput));
  }

  console.log("后台运行检查通过，耗时 " + result.duration + " ms");
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
