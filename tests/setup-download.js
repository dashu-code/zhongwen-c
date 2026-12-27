// 模拟 curl 结果，校验实际下载参数；真实解压、哈希和运行另由 windows-setup.js 检查。
const assert = require('node:assert/strict');
const path = require('node:path');
const { tools, download } = require('../vscode-zhc/setup');

module.exports = async () => {
  process.env.SystemRoot ??= 'C:\\Windows'; // Linux 上只生成参数，不启动 curl。
  const { gcc, python } = tools;
  async function check(tool, failures, count, { cancel = false, partial = false } = {}) {
    const ctrl = new AbortController(), calls = [], reports = [];
    const dest = partial ? __filename : path.join(__dirname, 'not-created.archive');
    const fake = async (exe, args, opts) => {
      calls.push(args);
      assert.equal(path.basename(exe), 'curl.exe');
      assert.equal(opts.signal, ctrl.signal);
      assert.equal(opts.cwd, path.dirname(dest));
      assert.equal(args[args.indexOf('--max-filesize') + 1], String(tool.bytes));
      assert.equal(args[args.indexOf('--proto-redir') + 1], '=https');
      assert.equal(args[args.indexOf('--proto') + 1], '=https');
      assert.equal(args[args.indexOf('--output') + 1], path.basename(dest));
      if (cancel) ctrl.abort();
      if (failures.length) throw Object.assign(new Error('curl'), { code: failures.shift() });
    };
    const errorExpected = failures.length === count;
    const result = download(tool, dest, ctrl.signal, text => reports.push(text), fake);
    if (cancel) await assert.rejects(result, { name: 'AbortError' });
    else if (errorExpected) await assert.rejects(result, /下载失败/);
    else await result;
    assert.equal(calls.length, count);
    assert.equal(calls[0].at(-1), tool.url);
    if (count === 2) {
      assert.deepEqual(calls[1].slice(-3), ['--header', 'Accept: application/octet-stream',
        'https://api.github.com/repos/skeeto/w64devkit/releases/assets/833966976']);
      assert(reports.some(text => text.includes('GitHub')));
    }
  }
  await check(gcc, [], 1);
  await check(gcc, [56], 2);  // 连接被重置，备用入口成功。
  await check(gcc, [28, 56], 2);
  await check(gcc, [56], 1, { cancel: true });
  await check(gcc, [56], 1, { partial: true });
  for (const code of [23, 60, 63, 'ENOENT']) await check(gcc, [code], 1);
  await check(python, [56], 1);
};
