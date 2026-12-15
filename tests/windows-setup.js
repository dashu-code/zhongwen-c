// Run the installed payload from the VSIX, not the source tree. Optional argv[2:4]
// are two local copies of the same upstream archives; verification is never mocked.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises'), os = require('node:os'), path = require('node:path');
const { promisify } = require('node:util');
const exec = promisify(require('node:child_process').execFile);
async function main() {
  assert.equal(process.platform, 'win32');
  const tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'zhc-一键测试 '));
  try {
    const version = require('../vscode-zhc/package.json').version;
    const vsix = path.resolve(__dirname, '..', 'dist', `zhc-${version}.vsix`);
    const system = path.join(process.env.SystemRoot, 'System32');
    await fs.copyFile(vsix, path.join(tmp, 'payload.vsix'));
    await exec(path.join(system, 'tar.exe'), ['-xf', 'payload.vsix'], {cwd:tmp});
    const { configure, runtime, tools, environmentStamp } = require(path.join(tmp, 'extension/setup.js'));
    const { runFile } = require(path.join(tmp, 'extension/runner.js'));
    const root = path.join(tmp, '私有工具'), script = path.join(tmp, 'extension/zhc.py');
    const original = process.env.PATH, env = {...process.env};
    for (const k of Object.keys(env)) if (k.toLowerCase()==='path') delete env[k];
    env.Path = system; // No existing python or GCC on the simulated search path.
    const ctrl = new AbortController();
    const opts = { root, script, baseEnv: env, signal: ctrl.signal, report() {},
      confirm: async keys => {assert.deepEqual(keys, ['python','gcc']); return true;} };
    assert.equal(await configure({...opts, confirm: async () => false, fetch: assert.fail}), false);
    await assert.rejects(configure({...opts, fetch: (_, dest) => fs.writeFile(dest,'damaged')}), /校验不符/);
    assert.deepEqual(await fs.readdir(root), []);
    const stopped = new AbortController(); stopped.abort();
    await assert.rejects(configure({...opts, signal: stopped.signal, fetch: assert.fail}), {name:'AbortError'});
    const local = process.argv.slice(2);
    if (local.length) { assert.equal(local.length,2); opts.fetch=(t,d)=>fs.copyFile(local[t.label==='Python'?0:1],d); }
    assert.equal(await configure(opts), true);
    assert.equal(await configure({...opts, confirm: assert.fail, fetch: assert.fail}), true);
    const stamp = () => environmentStamp(root, undefined, script, env);
    const verified = await stamp();
    assert.match(verified, /^[a-f0-9]{64}$/);
    assert.equal(await stamp(), verified);
    assert.notEqual(await environmentStamp(root, undefined, script, {...env, CPATH: tmp}), verified);
    const actual = runtime(root, undefined, env);
    const pythonDir = path.dirname(actual.pythonCandidates[0]);
    assert.equal(await configure({...opts, root:path.join(tmp,'另一个用户'), baseEnv:{...env, Path:pythonDir+';'+system},
      confirm: async keys => {assert.deepEqual(keys,['gcc']);return false;}, fetch:assert.fail}),false);
    // A partially configured private kit must still use its private linker settings.
    const pythonHome = path.join(root, tools.python.id), saved = path.join(tmp, 'saved-python');
    await fs.rename(pythonHome, saved);
    try {
      assert.equal(await stamp(), undefined);
      assert.equal(await configure({...opts, confirm:async keys=>{assert.deepEqual(keys,['python']);return false;}, fetch:assert.fail}),false);
    }
    finally { await fs.rename(saved, pythonHome); }
    const example = path.join(tmp,'我的程序.zhc');
    await fs.writeFile(example,'#包含 <输入输出文件>\n整数 主函数(){整数 数; 输入("%d",&数); 输出("得分：%d",数); 返回 0;}');
    const r = await runFile(example, script, {...actual, cwd:tmp, stdinText:'42'});
    assert.equal(r.ok,true,r.stderr); assert.equal(r.stdout,'得分：42'); assert.equal(process.env.PATH,original);
    console.log('VSIX：取消、校验失败、缺两项、只缺一项、复用配置、中文路径与键盘输入均通过。');
  } finally { if (path.dirname(path.resolve(tmp))===path.resolve(os.tmpdir())) await fs.rm(tmp,{recursive:true,force:true,maxRetries:3}); }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
