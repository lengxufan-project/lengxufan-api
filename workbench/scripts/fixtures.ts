export const CHARACTER = `# 林雪帆

## 身份

北境巡林人

## 阵营

星轨议会

\`\`\`json
{"tags":["游侠"],"age":27}
\`\`\`
`;

export const FRONTMATTER = `---
name: 秦墨
type: faction
id: qin-mo
---

# 旧标题

## 领地

雾港
`;

export const TOLERANT = `#缺空格

## 属性一

正文

\`\`\`json
{"a":1
"b":2}
\`\`\`

## 悬空
`;

export const RELATIONS = `# 林雪帆

## 职责

巡林

\`\`\`json
{"relations":[
  {"to":"秦墨","type":"同门"},
  {"name":"寒鸦","kind":"宿敌","at":"北境雪线"},
  "星轨议会",
  {"to":123},
  null
]}
\`\`\`
`;
