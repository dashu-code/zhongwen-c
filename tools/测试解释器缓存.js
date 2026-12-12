// 用可控的子进程替身区分“没有启动”和“程序已经运行后报错”。
const assert = require("node:assert/strict");
const cp = require("node:child_process");
let probes = [], runs = [], unavailable = false, failure;
const oldExec = cp.execFile;
cp.execFile = (bin, args, options, done) => {
  const probe = args.includes("-c");
  (probe ? probes : runs).push(bin);
  const missing = unavailable && bin === "p1";
  const error = missing ? { code: "ENOENT", syscall: "spawn p1" } : (probe ? null : failure);
  done(error, probe && !error ? "zhc-python-ok\n" : "", "");
};
const { execWithPython } = require("../vscode-zhc/runner");
cp.execFile = oldExec;
(async () => {
  const options = { cwd: "a", pythonCandidates: ["p1", "p2"] };
  const run = () => execWithPython(["zhc.py", "程序.zhc"], options);
  await run(); await run(); assert.deepEqual(probes, ["p1"]); assert.deepEqual(runs, ["p1", "p1"]);
  options.cwd = "b"; await run(); assert.deepEqual(probes.splice(0), ["p1", "p1"]);
  process.env.VIRTUAL_ENV = "cache-test"; await run(); assert.deepEqual(probes.splice(0), ["p1"]);
  process.env.PATH += require("node:path").delimiter + "cache-test"; await run(); assert.deepEqual(probes.splice(0), ["p1"]);
  options.pythonCandidates.reverse(); await run(); assert.deepEqual(probes.splice(0), ["p2"]);
  options.pythonCandidates.reverse(); await run(); unavailable = true; runs = []; probes = [];
  assert.equal((await run()).command, "p2"); assert.deepEqual(runs, ["p1", "p2"]); assert.deepEqual(probes, ["p1", "p2"]);
  for (const error of [{ code: 7 }, { code: null, killed: true }]) {
    failure = undefined; await run(); runs = []; probes = [];
    failure = error; assert.equal((await run()).error, error);
    assert.deepEqual(runs, ["p2"]); assert.deepEqual(probes, []);
  }
  console.log("解释器缓存命中、上下文失效、启动失败回退以及不重复执行通过");
})().catch(e => { console.error(e); process.exitCode = 1; });
