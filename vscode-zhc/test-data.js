// 检查补全数据完整性和前缀匹配。运行：node vscode-zhc/test-data.js
const fs = require("fs");
const path = require("path");
const data = require("./data.json");

const labels = data.items.map((item) => item.label);
const unique = new Set(labels);
if (unique.size !== labels.length) {
  throw new Error("补全数据里有重复的 label");
}

const required = [
  "整数", "字符", "如果", "否则", "循环", "对于", "只要", "当",
  "输出", "打印", "输入", "读入", "主函数", "空指针", "结构体",
];
for (const name of required) {
  if (!unique.has(name)) {
    throw new Error("缺少补全项：" + name);
  }
}

const hit = data.items.filter((item) => item.label.startsWith("整"));
if (!hit.some((item) => item.label === "整数")) {
  throw new Error("输入「整」时补不到「整数」");
}

const shu = data.items
  .filter((item) => item.label.startsWith("输"))
  .map((item) => item.label);
for (const name of ["输出", "输入", "输出行"]) {
  if (!shu.includes(name)) {
    throw new Error("输入「输」时少了：" + name);
  }
}

for (const item of data.items) {
  if (!item.c || !item.kind) {
    throw new Error("补全项字段不全：" + item.label);
  }
}

const localCourse = path.join(__dirname, "教学", "大纲.md");
const coursePath = fs.existsSync(localCourse)
  ? localCourse
  : path.join(__dirname, "..", "教学", "大纲.md");
if (!fs.existsSync(coursePath)) {
  throw new Error("缺少课程文档：教学/大纲.md");
}

const language = require("./language-configuration.json");
const autoOpens = new Set(
  (language.autoClosingPairs || []).map((pair) => pair.open)
);
for (const character of ["（", "｛", "【", "《", "“", "‘", "「", "『"]) {
  if (!autoOpens.has(character)) {
    throw new Error("缺少全角自动配对：" + character);
  }
}
const bracketOpens = new Set(
  (language.brackets || []).map((pair) => pair[0])
);
for (const character of ["（", "｛", "【", "《"]) {
  if (!bracketOpens.has(character)) {
    throw new Error("缺少全角括号匹配：" + character);
  }
}

console.log("补全数据 " + data.items.length + " 条，检查通过");
