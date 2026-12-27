// 由 vscode_host.py 复制到临时目录后启动。所有配置与编辑均在隔离的宿主里。
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');
const { workspace, window, commands } = vscode;
const log = text => fs.appendFileSync(path.join(__dirname, 'result.txt'), text + '\n');

async function until(read, expected, label) {
  const deadline = Date.now() + 6000;
  let actual;
  do {
    actual = read();
    if (actual === expected) return;
    await new Promise(resolve => setTimeout(resolve, 40));
  } while (Date.now() < deadline);
  assert.equal(actual, expected, label);
}

async function open(name, initial) {
  const file = path.join(__dirname, name);
  fs.writeFileSync(file, initial.replace('▏', ''));
  const doc = await workspace.openTextDocument(vscode.Uri.file(file));
  const editor = await window.showTextDocument(doc, { preview: false });
  const at = doc.positionAt(initial.includes('▏') ? initial.indexOf('▏') : initial.length);
  editor.selection = new vscode.Selection(at, at);
  await until(() => window.activeTextEditor === editor && editor.selection.active.isEqual(at), true, name);
  return editor;
}

function marked(editor) {
  const text = editor.document.getText(), offset = editor.document.offsetAt(editor.selection.active);
  return text.slice(0, offset) + '▏' + text.slice(offset);
}

async function type(name, initial, steps) {
  const editor = await open(name, initial);
  for (const [text, expected] of steps) {
    if (text === 'undo') await commands.executeCommand('undo');
    else await commands.executeCommand('type', { text });
    await until(() => marked(editor), expected, `${name} 输入 ${text}`);
    assert(editor.selection.isEmpty, name);
  }
  assert(await editor.document.save());
  log(`通过 ${name} ${marked(editor)}`);
}

async function run(name, body, expected, ok = false) {
  const editor = await open(name, `#包含 <输入输出文件>\n\n整数 主函数()\n{\n    ${body}\n    返回 0;\n}\n`);
  assert.equal(editor.document.languageId, 'zhc');
  await commands.executeCommand('zhc.run');
  const panel = () => workspace.textDocuments.find(doc => doc.uri.scheme === 'output' &&
    doc.getText().includes('▶ 运行 ' + name))?.getText().replace(/\r\n/g, '\n') || '';
  try {
    await until(() => panel().includes(ok ? '✓ 运行完成' : '✗ 运行失败') && panel().includes(expected), true, name);
    assert.doesNotMatch(panel(), /上一行 > \{|\\U0000/);
  } catch (error) { log(panel()); throw error; }
  log('通过 ' + name + ' ' + expected);
}

exports.run = async () => {
  try {
    const extension = vscode.extensions.getExtension('zhongwen-code.zhc');
    assert.equal(path.relative(__dirname, extension.extensionPath), 'extension');
    await extension.activate();
    log(`VS Code ${vscode.version} / 中文 C ${extension.packageJSON.version}`);
    // 首次打开时，语言配置由工作台异步加载。先确认中文括号已经被识别，
    // 不把配置尚未加载时输入的单个全角符号误当成自动配对结果。
    const warmup = await open('配对规则.zhc', '▏（）');
    const deadline = Date.now() + 6000;
    while (marked(warmup) === '▏（）' && Date.now() < deadline) {
      await commands.executeCommand('editor.action.jumpToBracket');
      await new Promise(resolve => setTimeout(resolve, 60));
    }
    assert.equal(marked(warmup), '（▏）');
    await type('中文括号.zhc', '输出', [['（', '输出(▏)'], ['1', '输出(1▏)'], ['）', '输出(1)▏']]);
    await type('成对撤销.zhc', '输出', [['（', '输出(▏)'], ['undo', '输出▏']]);
    await type('连续收口.zhc', '输出', [['（', '输出(▏)'], ['“', '输出("▏")'], ['你好', '输出("你好▏")'],
      ['”', '输出("你好"▏)'], ['）', '输出("你好")▏'], ['；', '输出("你好");▏']]);
    await type('英文收口.zhc', '输出', [['（', '输出(▏)'], ['“', '输出("▏")'], ['好', '输出("好▏")'],
      ['"', '输出("好"▏)'], [')', '输出("好")▏']]);
    await type('混合收口.zhc', '输出', [['（', '输出(▏)'], ['“', '输出("▏")'], ['好', '输出("好▏")'],
      ['"', '输出("好"▏)'], ['）', '输出("好")▏']]);
    await type('英文内层.zhc', '输出', [['（', '输出(▏)'], ['"', '输出("▏")'], ['好', '输出("好▏")'],
      ['"', '输出("好"▏)'], ['）', '输出("好")▏']]);
    await type('嵌套括号.zhc', '输出', [['（', '输出(▏)'], ['（', '输出((▏))'], ['2', '输出((2▏))'],
      ['）', '输出((2)▏)'], ['）', '输出((2))▏']]);
    await type('下标.zhc', '分数', [['【', '分数[▏]'], ['3', '分数[3▏]']]);
    await type('花括号.zhc', '', [['｛', '{▏}'], ['1', '{1▏}']]);
    await type('注释.zhc', '// 你好', [['；', '// 你好；▏']]);
    await type('字符串.zhc', '输出("▏");', [['；', '输出("；▏");']]);
    for (const ext of ['c', 'cpp']) await type('普通.' + ext, 'int n', [['；', 'int n；▏']]);
    await workspace.getConfiguration('editor').update('autoClosingQuotes', 'never', vscode.ConfigurationTarget.Global);
    await workspace.getConfiguration('editor').update('autoClosingBrackets', 'never', vscode.ConfigurationTarget.Global);
    await type('手动配对.zhc', '输出(▏);', [['“', '输出(“▏);'], ['好', '输出(“好▏);'], ['”', '输出(“好”▏);']]);
    await workspace.getConfiguration('editor').update('autoClosingQuotes', undefined, vscode.ConfigurationTarget.Global);
    await workspace.getConfiguration('editor').update('autoClosingBrackets', undefined, vscode.ConfigurationTarget.Global);
    await workspace.getConfiguration('zhc').update('autoHalfWidth', false, vscode.ConfigurationTarget.Global);
    await type('关闭转换.zhc', '输出', [['（', '输出（▏）'], ['1', '输出（1▏）']]);
    await type('关闭引号转换.zhc', '输出(▏);', [['“', '输出(“▏”);'], ['好', '输出(“好▏”);']]);
    await workspace.getConfiguration('zhc').update('autoHalfWidth', true, vscode.ConfigurationTarget.Global);
    await run('正常.zhc', '输出("你好，世界！\\n");', '你好，世界！', true);
    await run('名片.zhc', '输出("我是小禾。\\n");\n    输出("我喜欢画画。\\n");', '我是小禾。\n我喜欢画画。', true);
    await run('少分号.zhc', '输出("我是小禾。\\n")\n    输出("我喜欢画画。\\n");', '试试改成 > 输出("我是小禾。\\n");');
    await run('同音字.zhc', '整数 年龄 = 12;\n    输出("%d", 年令);', '「年令」没有声明。你是不是想写「年龄」');
    await run('少逗号.zhc', '整数 年龄 = 12;\n    输出("%d" 年龄);', '试试改成：输出("%d", 年龄);');
    await run('布尔.zhc', '布尔 完成 = 真;', '#包含 <布尔文件>');
    log('PASS');
  } catch (error) { log(error.stack); throw error; }
};
