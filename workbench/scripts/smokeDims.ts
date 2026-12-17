import type { Check, MakeDoc } from './smokeUtil';
import { DIM_CLAMP, DIM_EMPTY, DIM_FACTION, DIM_INVALID_MORAL, DIM_PRIORITY } from './fixturesDims';
import { buildSyncBundle } from '../src/services/syncRecords';
import { resolveRelationTargets } from '../src/storage/relationResolve';

const LABEL_ONLY = '# 标签\n\n## 道德光谱\n\n守序善良\n';

export async function runDimensionSmoke(check: Check, makeDoc: MakeDoc): Promise<void> {
  const doc = await makeDoc(DIM_PRIORITY, 'chars/tina.md');
  const dims = doc.parsed.dimensions;
  check('道德光谱 P1 字符串数字', dims.moralSpectrum === 95, String(dims.moralSpectrum));
  check('种族 P0 覆盖 P1/P2', dims.race === '精灵', String(dims.race));
  check(
    '隶属势力 JSON 对象优先',
    dims.factionMembership?.faction === '星轨议会' && dims.factionMembership?.role === '斥候',
    JSON.stringify(dims.factionMembership),
  );
  check('冲突目标抽取条数', dims.conflictTargets.length === 1, JSON.stringify(dims.conflictTargets));
  check('冲突 reason 可读', dims.conflictTargets[0]?.reason === '争夺雾港矿石');
  const codes = doc.parsed.issues.map((issue) => issue.code);
  check('非法冲突目标逐条跳过', codes.filter((code) => code === 'conflict_invalid_target').length === 3, String(codes));
  check('缺 reason 逐条跳过', codes.filter((code) => code === 'conflict_invalid_reason').length === 1, String(codes));

  const empty = await makeDoc(DIM_EMPTY, 'empty.md');
  check(
    '缺四维字段为 null/[]',
    empty.parsed.dimensions.moralSpectrum === null &&
      empty.parsed.dimensions.race === null &&
      empty.parsed.dimensions.factionMembership === null &&
      empty.parsed.dimensions.conflictTargets.length === 0 &&
      empty.parsed.dimensions.coalition === null,
  );

  const clamp = await makeDoc(DIM_CLAMP, 'clamp.md');
  check('越界 clamp 到 100', clamp.parsed.dimensions.moralSpectrum === 100, String(clamp.parsed.dimensions.moralSpectrum));
  const clampCodes = clamp.parsed.issues.map((issue) => issue.code);
  check('越界记 moral_clamped', clampCodes.includes('moral_clamped'), String(clampCodes));
  check('标签映射到区间中点', (await makeDoc(LABEL_ONLY, 'label.md')).parsed.dimensions.moralSpectrum === 80);
  const invalid = await makeDoc(DIM_INVALID_MORAL, 'bad-moral.md');
  check(
    '非法道德为 null 且记 issue',
    invalid.parsed.dimensions.moralSpectrum === null && invalid.parsed.issues.some((issue) => issue.code === 'moral_invalid'),
  );
  check('P1 无效隶属回退 P2', clamp.parsed.dimensions.factionMembership?.faction === '铁卫同盟');
  check('隶属无效记 membership_invalid', clampCodes.includes('membership_invalid'), String(clampCodes));
  check('种族 P2 属性行', clamp.parsed.dimensions.race === '兽人', String(clamp.parsed.dimensions.race));

  const faction = await makeDoc(DIM_FACTION, 'factions/iron.md');
  check('势力阵营抽取', faction.parsed.dimensions.coalition === '北境盟约');

  const bundle = buildSyncBundle({
    mountId: 'm',
    results: [doc.parsed, faction.parsed],
    textByPath: new Map([
      ['chars/tina.md', DIM_PRIORITY],
      ['factions/iron.md', DIM_FACTION],
    ]),
    metaByPath: new Map(),
    failures: [],
    now: 1,
  });
  check(
    'member_of 边',
    bundle.relations.some((item) => item.type === 'member_of' && item.targetName === '星轨议会'),
    JSON.stringify(bundle.relations.map((item) => item.type)),
  );
  const conflictEdge = bundle.relations.find((item) => item.type === 'conflict' && item.targetName === '寒鸦');
  check('conflict 边携带 reason', conflictEdge?.reason === '争夺雾港矿石', String(conflictEdge?.reason));
  check(
    'belongs_to 阵营边',
    bundle.relations.some((item) => item.type === 'belongs_to' && item.targetName === '北境盟约'),
  );

  const resolved = resolveRelationTargets(bundle.relations, bundle.entities);
  check('reason 读回不丢失', resolved.find((item) => item.type === 'conflict' && item.targetName === '寒鸦')?.reason === '争夺雾港矿石');
  check(
    '阵营目标解析为 coalition',
    resolved.find((item) => item.type === 'belongs_to')?.targetType === 'coalition',
  );
  check(
    '未挂载成员势力不报错',
    resolved.find((item) => item.type === 'member_of')?.targetEntityKey === null,
  );
}
