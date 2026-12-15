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

  // 模拟 PATH 中能启动却不是可用 Python 的候选；用户程序的退出码不能触发重跑。
  const marker = path.join(folder, "count.txt");
  const code = "from pathlib import Path; p=Path('count.txt'); p.open('a').write('x'); raise SystemExit(7)";
  const probe = await runner.execWithPython(["-c", code], {
    cwd: folder, pythonCandidates: [process.execPath, result.command, result.command],
  });
  if (probe.command !== result.command || probe.error?.code !== 7 || fs.readFileSync(marker, "utf8") !== "x") {
    throw new Error("解释器回退或退出码处理不对");
  }

  const literal = path.join(folder, "字面量.zhc");
  const original = '＃包含《输入输出。头文件》\n整数 主函数（）｛输出（"%zu", sizeof(『ab』)）；返回 0；｝';
  fs.writeFileSync(literal, original, "utf8");
  const preserved = await runner.runFile(literal, zhcPath, { cwd: folder });
  if (!preserved.ok || preserved.stdout !== "3" || fs.readFileSync(literal, "utf8") !== original) {
    throw new Error("全角头文件或字符串语义改变");
  }

  const inputFile = path.join(folder, "输入.zhc");
  fs.writeFileSync(
    inputFile,
    [
      "#包含 <输入输出文件>",
      "#define IN scanf",
      "",
      "整数 主函数()",
      "{",
      "    整数 年龄 = 0;",
      '    IN("%d", &年龄);',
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

  // 运行器本身不应改写字符串；教学例子在读数失败时提示，不得用初始值继续计算。
  const lesson = path.resolve(__dirname, "..", "教学", "例子", "第03课-问候.zhc");
  for (const stdinText of ["", "１２", "十二", "--运行"]) {
    const r = await runner.runFile(lesson, zhcPath, { cwd: folder, stdinText });
    if (!r.ok || !r.stdout.includes("例如 12") || r.stdout.includes("明年")) {
      throw Error(`年龄输入 ${stdinText} 未给出改法：${JSON.stringify(r)}`);
    }
  }
  // 与 ▶ 同一运行器。同一份已保存的主程序不变，只动嵌套头文件。
  const outer = path.join(folder, "outer.h"), inner = path.join(folder, "inner.h");
  fs.writeFileSync(outer, '#include "inner.h"\n');
  fs.writeFileSync(file, '/* 说明 */ ＃包含《输入输出。头文件》\n#包含 "outer.h"\n整数 主函数(){ 输出("%4d", VALUE); 返回 0; }\n');
  const again = () => runner.runFile(file, zhcPath, { cwd: folder });
  for (const [value, want] of [[7, "   7"], [12, "  12"]]) {
    fs.writeFileSync(inner, "#define VALUE " + value + "\n");
    const actual = await again();
    if (!actual.ok || actual.stdout !== want) throw Error("嵌套头文件更新或空格不对：" + JSON.stringify(actual));
  }
  fs.writeFileSync(inner, "\n#error BAD_RULE\n");
  const broken = await again();
  if (broken.ok || !/inner\.h 第 2 行/.test(broken.stderr) || !broken.stderr.includes("BAD_RULE") || broken.stderr.includes("#包含")) {
    throw Error("头文件错误来源不对：" + JSON.stringify(broken));
  }
  fs.unlinkSync(inner);
  const deleted = await again();
  if (deleted.ok || deleted.stdout || !deleted.stderr.includes("找不到文件「inner.h」")) throw Error("删除头文件后没有明确报错：" + JSON.stringify(deleted));
  fs.writeFileSync(file, '整数 加分(整数 n); 整数 主函数(){ 返回 加分(1); }');
  const link = await again();
  if (link.ok || !/找不到(?:符号)?「_?加分」的定义/.test(link.stderr)) throw Error("链接错误缺少中文或符号：" + JSON.stringify(link));

  console.log("后台运行检查通过，耗时 " + result.duration + " ms");
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
