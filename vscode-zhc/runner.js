// 后台调用 zhc.py：不打开终端、不弹黑框，输出交给扩展显示。
const { execFile } = require("child_process");

const fs = require("fs");

const DEFAULT_PYTHONS = ["py -3", "python", "python3"];

function parseCommand(command) {
  const text = String(command).trim();
  if (fs.existsSync(text)) return [text]; // 允许带空格的解释器绝对路径
  return (text.match(/"[^"]+"|[^\s"]+/g) || []).map((part) => part.replace(/^"|"$/g, ""));
}

function execFileAsync(command, args, options = {}) {
  return new Promise((resolve) => {
    execFile(
      command,
      args,
      {
        windowsHide: true,
        timeout: 20000,
        maxBuffer: 8 * 1024 * 1024,
        encoding: "utf8",
        ...options,
      },
      (error, stdout, stderr) => {
        resolve({ error, stdout: stdout || "", stderr: stderr || "" });
      }
    );
  });
}

// 仅记住最近一次验证成功的解释器，不缓存程序、编译产物或输出。
let verified;
function interpreterKey(candidates, cwd, environment) {
  const env = Object.keys(environment).filter(k =>
    /^(?:PATH$|PATHEXT$|SYSTEMROOT$|VIRTUAL_ENV$|CONDA_PREFIX$|PYTHON|PY_|__PYVENV_LAUNCHER__)/i.test(k)
  ).sort().map(k => [k, environment[k]]);
  return JSON.stringify([candidates, cwd || process.cwd(), env]);
}

function neverStarted(error) {
  return error && ["ENOENT", "EACCES", "EPERM", "ENOEXEC", "ENOTDIR"].includes(error.code)
    && String(error.syscall).startsWith("spawn");
}

async function execWithPython(args, options = {}) {
  const candidates =
    Array.isArray(options.pythonCandidates)
      ? options.pythonCandidates
      : DEFAULT_PYTHONS;
  let lastError = null;

  const env = options.env || process.env;
  const key = interpreterKey(candidates, options.cwd, env);
  const execute = parts => execFileAsync(parts[0], [...parts.slice(1), ...args], { cwd: options.cwd, env });
  if (verified && verified.key === key) {
    const cached = verified;
    const result = await execute(cached.parts);
    // 已启动就绝不重跑；非零也可能是用户程序自己的退出码。
    if (result.error && verified === cached) verified = undefined;
    if (!neverStarted(result.error)) return { ...result, command: cached.candidate };
  }

  for (const candidate of candidates) {
    const parts = parseCommand(candidate);
    if (!parts.length) {
      continue;
    }
    // 先探测解释器；启动器存在但没有 Python，与用户程序非零退出是两回事。
    const probe = await execFileAsync(parts[0], [...parts.slice(1), "-c",
      "import sys; print('zhc-python-ok' if sys.version_info >= (3, 10) else '')"],
      { cwd: options.cwd, env, timeout: 5000 });
    if (probe.error || probe.stdout.trim() !== "zhc-python-ok") {
      lastError = probe.error;
      continue;
    }
    const result = await execute(parts);
    if (neverStarted(result.error)) { lastError = result.error; continue; }
    if (!result.error) verified = { key, parts, candidate };
    return { ...result, command: candidate };
  }

  return {
    missingPython: true,
    error: lastError,
    stdout: "",
    stderr: "",
    command: "",
  };
}

function normalize(result) {
  if (result.missingPython) {
    return {
      ok: false,
      code: 1,
      stdout: "",
      stderr: "",
      timedOut: false,
      missingPython: true,
      command: "",
    };
  }

  const error = result.error;
  const timedOut = !!(error && error.killed);
  const code = error ? (typeof error.code === "number" ? error.code : 1) : 0;
  return {
    ok: !error,
    code,
    stdout: result.stdout || "",
    stderr: result.stderr || "",
    timedOut,
    missingPython: false,
    command: result.command || "",
  };
}

async function runFile(file, zhcPath, options = {}) {
  const started = Date.now();
  const args = [zhcPath, file, "--运行"];
  if (typeof options.stdinText === "string") {
    args.push("--输入=" + options.stdinText);
  }
  const result = await execWithPython(args, options);
  return { ...normalize(result), duration: Date.now() - started };
}

async function translateFile(file, zhcPath, options = {}) {
  const result = await execWithPython([zhcPath, file], options);
  return normalize(result);
}

module.exports = { runFile, translateFile, execWithPython, parseCommand };
