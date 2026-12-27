// Windows x64 only. Tool URLs and hashes come from the two upstream release pages;
// neither a workspace setting nor a downloaded manifest may substitute an artifact.
const fs = require('fs');
const fsp = fs.promises;
const path = require('path');
const crypto = require('crypto');
const { promisify } = require('util');
const { execFile, execFileSync } = require('child_process');
const exec = promisify(execFile);
const runner = require('./runner');
const tools = {
  python: { label: 'Python', id: 'python-3.14.11', bytes: 12663205, exe: 'python.exe',
    url: 'https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip',
    sha: '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964' },
  gcc: { label: 'GCC 编译器', id: 'w64devkit-2.12.0', bytes: 69533216, exe: 'w64devkit/bin/gcc.exe',
    url: 'https://github.com/skeeto/w64devkit/releases/download/v2.12.0/w64devkit-x64-2.12.0.7z.exe',
    // 同一发布附件的 GitHub 官方 API；升级版本时与 url、大小和摘要一起更新。
    assetUrl: 'https://api.github.com/repos/skeeto/w64devkit/releases/assets/833966976',
    sha: '1d4842404cc394b15e49978707e8995c8ba29da366bcd2c34561381ddd556d5e' },
};
const MB = n => (n / 1000000).toFixed(1);
const systemExe = name => path.join(process.env.SystemRoot, 'System32', name + '.exe');
const aliases = new Map();
function toolRoot(root) {
  if (!/[^\x00-\x7f]/.test(root) || !fs.existsSync(root)) return root;
  if (!aliases.has(root)) {
    let alias = root;
    try {
      // No path interpolation: cwd is passed to Windows as Unicode. Some GCC
      // helpers still use the ANSI code page to locate their own executables.
      const out = execFileSync(systemExe('cmd'), ['/d','/u','/c','for %I in (.) do @echo %~fsI'],
        { cwd: root, encoding: 'utf16le', windowsHide: true, timeout: 5000 }).trim();
      if (path.isAbsolute(out) && fs.realpathSync.native(out) === fs.realpathSync.native(root)) alias = out;
    } catch { /* 8.3 aliases may be disabled; keep the real directory */ }
    aliases.set(root, alias);
  }
  return aliases.get(root);
}
const bin = (root, key) => path.join(root, tools[key].id, tools[key].exe);
function gccPrefixes(exe) {
  const root = path.dirname(path.dirname(exe));
  return ['lib/gcc/x86_64-w64-mingw32/16.2.0', 'lib'].map(rel => '-B' + path.join(root, rel).replace(/\\/g,'/') + '/');
}
const pathKey = env => Object.keys(env).find(k => k.toLowerCase() === 'path') || 'Path';
const searchDirs = env => (env[pathKey(env)] || '').split(';').map(s => s.replace(/^"|"$/g,'')).filter(s => path.isAbsolute(s));
function systemPythons(env) {
  const dirs = searchDirs(env), candidates = [];
  for (const name of ['py', 'python', 'python3']) {
    for (const dir of dirs) {
      const exe = path.join(dir, name + '.exe');
      if (fs.existsSync(exe)) candidates.push(name === 'py' ? `"${exe}" -3` : exe);
    }
  }
  return candidates;
}
function runtime(root, configured, base = process.env) {
  root = toolRoot(root);
  const env = { ...base }, key = pathKey(env);
  if (fs.existsSync(bin(root, 'gcc'))) {
    const gcc = bin(root, 'gcc');
    env[key] = path.dirname(gcc) + ';' + (env[key] || '');
    env.ZHC_PRIVATE_GCC = gcc;
  }
  const py = bin(root, 'python');
  return { env, pythonCandidates: configured || (fs.existsSync(py) ? [py] : systemPythons(env)) };
}
async function scratch(root, action) {
  await fsp.mkdir(root, { recursive: true });
  const dir = await fsp.mkdtemp(path.join(root, 'setup-'));
  try { return await action(dir); }
  finally {
    if (path.dirname(path.resolve(dir)) === path.resolve(root))
      await fsp.rm(dir, { recursive: true, force: true, maxRetries: 3, retryDelay: 150 });
  }
}
const cSource = '#include <stdio.h>\nint main(void){int 苹果=42;printf("%d",苹果);return 0;}';
async function ccWorks(file, dir, env, diagnose = false) {
  try {
    const source = path.join(dir, 'test.c'), target = path.join(dir, 'probe.exe');
    await fsp.writeFile(source, cSource, 'utf8');
    const opts = { cwd: dir, env, windowsHide: true, timeout: 30000 };
    const prefixes = env.ZHC_PRIVATE_GCC === file ? gccPrefixes(file) : [];
    await exec(file, [...prefixes, '-std=c11', '-finput-charset=UTF-8', 'test.c', '-o', 'probe.exe'], opts);
    return (await exec(target, [], opts)).stdout === '42';
  } catch (err) {
    if (diagnose) throw new Error('专用 GCC 试编译失败：' + (err.stderr || err.message).trim().slice(0, 1000));
    return false;
  }
}
function compiler(env) {
  // Same order as zhc.py; a broken higher-priority GCC must not be masked by clang.
  const dirs = searchDirs(env);
  let cc;
  for (const name of ['gcc.exe', 'cc.exe', 'clang.exe']) {
    cc = dirs.map(d => path.join(d, name)).find(f => fs.existsSync(f));
    if (cc) break;
  }
  return cc;
}

// 只记上次实测通过的工具指纹，不持久化命令或路径，也不复用学生的编译结果。
async function environmentStamp(root, configured, script, baseEnv) {
  const { env, pythonCandidates } = runtime(root, configured, baseEnv);
  const cc = compiler(env);
  if (!cc || !pythonCandidates.length) return undefined;
  const interpreters = pythonCandidates.map(command => runner.parseCommand(command)[0]);
  // 无法用绝对路径定位的自定义命令，不复用跨窗口检查。
  if (!interpreters.every(file => file && path.isAbsolute(file))) return undefined;
  const keys = Object.keys(env).filter(k => /^(?:path$|pathext$|python|py_|virtual_env$|conda_prefix$|gcc_|cpath$|c_include_path$|library_path$|compiler_path$)/i.test(k)).sort();
  try {
    const files = await Promise.all([script, __filename, cc, ...interpreters].map(async file => {
      const stat = await fsp.stat(file);
      return [file, stat.size, stat.mtimeMs, stat.ctimeMs];
    }));
    return crypto.createHash('sha256').update(JSON.stringify([
      files, pythonCandidates, keys.map(k => [k, env[k]]), tools.python.id, tools.gcc.id,
    ])).digest('hex');
  } catch { return undefined; }
}

async function missingTools(opts, dir) {
  const cc = compiler(opts.env);
  const [py, usableCC] = await Promise.all([
    runner.execWithPython(['-c', 'print(42)'], { ...opts, cwd: dir }), cc && ccWorks(cc, dir, opts.env),
  ]);
  return [...(py.error || py.missingPython || py.stdout.trim() !== '42' ? ['python'] : []), ...(usableCC ? [] : ['gcc'])];
}
async function download(tool, dest, signal, report, run = exec) {
  const timer = setInterval(() => {
    try { report(`下载 ${tool.label}：${MB(fs.statSync(dest).size)} / ${MB(tool.bytes)} MB`); } catch { /* not yet created */ }
  }, 1000);
  const attempt = (...source) => run(systemExe('curl'), [
    '--disable', '--fail', '--silent', '--show-error', '--location', '--proto', '=https',
    '--proto-redir', '=https', '--connect-timeout', '20', '--speed-limit', '1024', '--speed-time', '60',
    '--max-time', '1800', '--max-filesize', String(tool.bytes), '--output', path.basename(dest), ...source,
  ], { cwd: path.dirname(dest), windowsHide: true, signal });
  try {
    signal.throwIfAborted();
    try {
      await attempt(tool.url);
    } catch (error) {
      signal.throwIfAborted();
      // 仅在连接失败且尚未收到文件时换一次官方入口。不重下部分文件，
      // 不重试证书、磁盘、大小或完整性错误，两条路径都由 installOne 校验。
      if (!tool.assetUrl || ![6, 7, 28, 52, 55, 56].includes(error.code) ||
          fs.statSync(dest, { throwIfNoEntry: false })?.size) throw error;
      report(`${tool.label} 连接中断，正在通过 GitHub 官方备用入口重试…`);
      await attempt('--header', 'Accept: application/octet-stream', tool.assetUrl);
    }
  } catch (e) {
    if (signal.aborted) throw signal.reason;
    throw new Error(`${tool.label} 下载失败。请检查网络、可用磁盘空间以及 Windows 自带的 curl 后重试。`);
  } finally { clearInterval(timer); }
}
async function verify(tool, file) {
  const hash = crypto.createHash('sha256');
  if ((await fsp.stat(file)).size === tool.bytes) {
    for await (const chunk of fs.createReadStream(file)) hash.update(chunk);
    if (hash.digest('hex') === tool.sha) return;
  }
  throw new Error(`${tool.label} 安装包不完整或校验不符，未解压、未运行。`);
}
async function installOne(root, key, signal, report, fetch = download) {
  const tool = tools[key];
  return scratch(root, async dir => {
    const archive = path.join(dir, 'download.archive'), unpack = path.join(dir, 'unpacked');
    report(`准备下载 ${tool.label}（${MB(tool.bytes)} MB）`);
    await fetch(tool, archive, signal, report);
    await verify(tool, archive);
    signal.throwIfAborted();
    report(`校验通过，正在解压 ${tool.label}…`);
    await fsp.mkdir(unpack);
    const opts = { cwd: dir, windowsHide: true, timeout: 300000, signal };
    // Windows bsdtar reads both ZIP and self-extracting 7z as data; do not launch the installer.
    // Pass the Unicode directory via CreateProcessW's cwd, not bsdtar's ANSI argv.
    try { await exec(systemExe('tar'), ['-xf', '../download.archive'], { ...opts, cwd: unpack }); }
    catch (e) { if (signal.aborted) throw e; throw new Error(`解压 ${tool.label} 失败，请检查磁盘空间或改用第 0 课的手动安装。`); }
    const usable = async (folder, diagnose = false) => {
      const exe = path.join(folder, tool.exe);
      if (!fs.existsSync(exe)) return false;
      if (key === 'gcc') return ccWorks(exe, dir, { ...process.env, ZHC_PRIVATE_GCC: exe, [pathKey(process.env)]: path.dirname(exe) + ';' + process.env.PATH }, diagnose);
      try { return (await exec(exe, ['-c', 'import sys;print(sys.version_info >= (3,10))'], opts)).stdout.trim() === 'True'; } catch { return false; }
    };
    if (!await usable(unpack, true)) throw new Error(`${tool.label} 解压后未能运行。`);
    signal.throwIfAborted();
    // Never expose a partially unpacked directory. A simultaneous successful installer can win the rename.
    const target = path.join(root, tool.id);
    const backup = path.join(dir, 'previous');
    if (fs.existsSync(target)) {
      if (await usable(target)) return;
      await fsp.rename(target, backup);
    }
    try { await fsp.rename(unpack, target); }
    catch (e) {
      if (await usable(target)) return;
      if (fs.existsSync(backup) && !fs.existsSync(target)) await fsp.rename(backup, target);
      throw e;
    }
  });
}
async function configure({root, script, configured, baseEnv, confirm, report, signal, fetch}) {
  await fsp.mkdir(root, { recursive: true });
  root = toolRoot(root);
  return scratch(root, async dir => {
    const opts = () => runtime(root, configured, baseEnv);
    signal.throwIfAborted();
    const sample = path.join(dir, '验证.zhc');
    await fsp.writeFile(sample, '#包含 <输入输出文件>\n整数 主函数(){整数 苹果=42;输出("你好，世界！%d",苹果);返回 0;}\n');
    async function verifySample(options) {
      report('正在实际运行含中文变量的问候程序…');
      const r = await runner.execWithPython([script, sample, '--运行', '--无缓存'], { ...options, cwd: dir });
      signal.throwIfAborted();
      if (!r.missingPython && !r.error && r.stdout.trim() === '你好，世界！42') return null;
      return new Error('工具未通过实际编译运行检查。' + (r.stderr || '').trim().slice(0, 400));
    }
    report('检查已有的 Python 和 C 编译器…');
    const current = opts();
    // 已有完整工具时，成功运行一次样例就够了，不再额外编译探针。
    let failure;
    if (compiler(current.env) && current.pythonCandidates.length) {
      failure = await verifySample(current);
      if (!failure) return true;
    }
    const missing = await missingTools(current, dir);
    signal.throwIfAborted();
    if (configured && missing.includes('python')) throw new Error('设置 zhc.python 指定的解释器不可用。请改正该路径，或清空它再点一键配置。');
    if (failure && !missing.length) throw failure;
    if (missing.length && !await confirm(missing)) return false;
    for (const key of missing) { signal.throwIfAborted(); await installOne(root, key, signal, report, fetch); }
    signal.throwIfAborted();
    failure = await verifySample(opts());
    if (failure) throw failure;
    return true;
  });
}
module.exports = { configure, runtime, tools, verify, environmentStamp, download };
