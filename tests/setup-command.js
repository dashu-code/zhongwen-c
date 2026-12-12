// Extension host seam: use real command handlers, replace only UI/installer/runner.
const assert = require('node:assert/strict'), path = require('node:path'), Module = require('node:module');
Object.defineProperty(process,'platform',{ value:'win32' });
Object.defineProperty(process,'arch',{value:'x64'});
const commands={}, lines=[], info=[]; let allow=false, checks=0, runs=0, failRun=false;
const noop=()=>({dispose(){}}), uri={scheme:'file',fsPath:path.join(__dirname,'student.zhc')};
const vscode={ CompletionItemKind:{}, StatusBarAlignment:{}, ProgressLocation:{Notification:1}, env:{},
  commands:{registerCommand:(k,f)=>{commands[k]=f;return noop();},executeCommand:k=>commands[k]()},
  languages:{registerHoverProvider:noop,registerCompletionItemProvider:noop,registerOnTypeFormattingEditProvider:noop},
  workspace:{isTrusted:true,getConfiguration:()=>({get:(_,v)=>v})},
  window:{activeTextEditor:{document:{languageId:'zhc',uri,save:async()=>true,getText:()=>''}},
    createStatusBarItem:()=>({show(){},hide(){}}),onDidChangeActiveTextEditor:noop,
    createOutputChannel:()=>({clear(){},show(){},appendLine:s=>lines.push(s),append:s=>lines.push(s)}),
    showInformationMessage:async(text,...args)=>{info.push([text,...args]); if(args.includes('帮我安装')&&allow)return '帮我安装';},
    showWarningMessage:noop,showErrorMessage:async()=>{},
    withProgress:(_,fn)=>fn({report(){}},{onCancellationRequested:noop})}};
const setup={tools:{gcc:{label:'GCC',bytes:123}},runtime:()=>({env:{test:'private'}}),
  configure:async({confirm,script})=>{checks++;assert.equal(script,path.join(__dirname,'../zhc.py'));return confirm(['gcc']);}};
const runner={runFile:async(_,__,opts)=>{assert.equal(opts.env.test,'private');runs++;return {ok:!failRun,code:failRun?1:0,stdout:'hi'};}};
const load=Module._load;
Module._load=function(request,parent,...rest){if(request==='vscode')return vscode;
  if(parent?.filename.endsWith('extension.js')&&request==='./setup')return setup;
  if(parent?.filename.endsWith('extension.js')&&request==='./runner')return runner;
  return load.call(this,request,parent,...rest);};
const ext=require('../vscode-zhc/extension');Module._load=load;
ext.activate({subscriptions:[],globalState:{get:()=>false,update(){}},globalStorageUri:{scheme:'file',fsPath:__dirname},
  asAbsolutePath:f=>path.join(__dirname,'..',f)});
(async()=>{
 assert(info[0].includes('一键配置'));assert(commands['zhc.setup']);
 vscode.workspace.isTrusted=false;await commands['zhc.run']();assert.equal(checks,0);assert.equal(runs,0);
 vscode.workspace.isTrusted=true;await commands['zhc.run']();assert.equal(checks,1);assert.equal(runs,0);
 allow=true;await Promise.all([commands['zhc.run'](),commands['zhc.run']()]);assert.equal(checks,2);assert.equal(runs,1);
 failRun=true;await commands['zhc.run']();assert.equal(checks,2);assert.equal(runs,2); // a program error never reinstalls or reruns
 await commands['zhc.setup']();assert.equal(checks,3);assert.equal(runs,2);
 assert(info.some(([s])=>s.includes('配置完成')));console.log('一键配置：欢迎入口、信任、取消、复用、运行衔接均通过。');
})().catch(e=>{console.error(e);process.exitCode=1;});
