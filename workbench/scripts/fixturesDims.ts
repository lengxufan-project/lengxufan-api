/** P0 frontmatter beats P1 JSON beats P2 heading; conflicts carry reasons. */
export const DIM_PRIORITY = `---
race: 精灵
---

# 缇娜

## 种族

矮人

## 道德光谱

守序善良

## 隶属势力

铁卫同盟

\`\`\`json
{"moral":"95","species":"半精灵","affiliation":{"faction":"星轨议会","role":"斥候"},"conflicts":[
  {"target":"寒鸦","reason":"争夺雾港矿石"},
  {"target":"","reason":"空目标"},
  {"target":"秦墨"},
  {"reason":"无目标"},
  "坏项"
]}
\`\`\`
`;

/** Clamp, label mapping, and P1-invalid → P2 fallback. */
export const DIM_CLAMP = `# 石心

## 种族

兽人

## 道德光谱

混乱邪恶

## 隶属势力

铁卫同盟

\`\`\`json
{"moral": 140, "faction": 42}
\`\`\`
`;

export const DIM_INVALID_MORAL = `# 无名

## 道德光谱

说不清
`;

/** Faction with coalition and a faction-level conflict. */
export const DIM_FACTION = `# 铁卫同盟

\`\`\`json
{"coalition":"北境盟约","conflicts":[{"target":"星轨议会","reason":"边境哨线归属"}]}
\`\`\`
`;

export const DIM_EMPTY = `# 路人

## 身份

过客
`;
