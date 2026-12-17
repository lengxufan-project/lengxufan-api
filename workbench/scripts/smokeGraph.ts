import type { EntityRecord, EntityKind, Relation } from '../src/domain/types';
import type { Check } from './smokeUtil';
import { layoutEntities } from '../src/ui/graph/graphLayout';
import { buildGraph } from '../src/ui/graph/graphData';
import { analyzeConflict } from '../src/ui/graph/conflictCause';

let seq = 0;

function entity(name: string, kind: EntityKind, extra: Partial<EntityRecord> = {}): EntityRecord {
  seq += 1;
  return {
    id: `e${seq}`,
    mountId: 'm',
    documentId: `doc${seq}`,
    path: `${name}.md`,
    entityKey: `${kind}:${name}`,
    name,
    kind,
    source: 'heading',
    attributes: {},
    extensions: {},
    moralSpectrum: null,
    race: null,
    factionMembership: null,
    conflictTargets: [],
    coalition: null,
    updatedAt: 1,
    ...extra,
  };
}

function edge(
  source: EntityRecord,
  target: EntityRecord | null,
  type: string,
  reason: string | null = null,
): Relation {
  seq += 1;
  return {
    id: `rel-${seq}`,
    mountId: 'm',
    sourceDocId: source.documentId,
    sourceEntityKey: source.entityKey,
    targetName: target?.name ?? '未挂载',
    targetEntityKey: target?.entityKey ?? null,
    type,
    reason,
    sourceType: source.kind,
    targetType: target ? 'entity' : 'unknown',
    at: 1,
  };
}

export function runGraphSmoke(check: Check): void {
  const iron = entity('铁卫同盟', 'faction', { coalition: '北境盟约' });
  const council = entity('星轨议会', 'faction', {});
  const yan = entity('颜真', 'character', {
    race: '半精灵',
    moralSpectrum: 85,
    factionMembership: { faction: '铁卫同盟', role: '斥候' },
    conflictTargets: [
      { target: '寒鸦', reason: '旧仇：雪线伏击' },
      { target: '秦墨', reason: '争夺雾港矿石' },
    ],
  });
  const crow = entity('寒鸦', 'character', {
    race: '半精灵',
    moralSpectrum: -65,
    factionMembership: { faction: '星轨议会', role: '猎手' },
    conflictTargets: [
      { target: '颜真', reason: '争夺雾港的矿石配额' },
      { target: '秦墨', reason: '雾港矿石的运输权' },
    ],
  });
  const lin = entity('林雪帆', 'character', {
    race: '人类',
    moralSpectrum: -70,
    factionMembership: { faction: '星轨议会', role: '巡林人' },
  });
  const faceless = entity('无面', 'character', {});
  const a = entity('甲', 'character', {});
  const b = entity('乙', 'character', {});
  const entities = [iron, council, yan, crow, lin, faceless, a, b];

  const memberEdges = [
    edge(yan, iron, 'member_of'),
    edge(crow, council, 'member_of'),
    edge(lin, council, 'member_of'),
  ];
  const relations: Relation[] = [
    ...memberEdges,
    edge(yan, crow, 'conflict', '旧仇：雪线伏击'),
    edge(crow, yan, 'conflict', '争夺雾港的矿石配额'),
    edge(iron, council, 'conflict', '边境哨线归属'),
    edge(yan, faceless, 'conflict'),
    edge(a, b, 'conflict', '旧怨'),
  ];

  const layout = layoutEntities(entities, relations);
  const byId = new Map(layout.nodes.map((node) => [node.id, node]));
  check('graphData 组装边', buildGraph(entities, relations).edges.length === relations.length);
  check('阵营聚合节点', byId.get('coalition:北境盟约')?.kind === 'coalition', String(byId.get('coalition:北境盟约')?.y));
  check('阵营节点在最上层', (byId.get('coalition:北境盟约')?.y ?? 0) === -220);
  check('道德两端分置左右', byId.get(`entity:${yan.entityKey}`)?.x === 420 && byId.get(`entity:${crow.entityKey}`)?.x === -420);
  check(
    '同势力成员在列内相邻',
    byId.get(`entity:${crow.entityKey}`)?.x === byId.get(`entity:${lin.entityKey}`)?.x &&
      Math.abs((byId.get(`entity:${crow.entityKey}`)?.y ?? 0) - (byId.get(`entity:${lin.entityKey}`)?.y ?? 0)) === 90,
  );
  check('未挂载节点在最底部', layout.ghostY > Math.max(...layout.nodes.filter((n) => n.kind === 'character').map((n) => n.y)));
  check('势力成员索引', (layout.membersByFaction[iron.entityKey] ?? []).length === 1);

  const pair = analyzeConflict({ relation: relations[3], entities, relations });
  check('双端道德差值', pair.causes.find((item) => item.code === 'moral_gap')?.detail.includes('150') === true);
  check('共享冲突目标可推导', pair.causes.find((item) => item.code === 'shared_target')?.detail.includes('秦墨') === true);
  check('成因串联升级结论', pair.narrative.includes('冲突升级') && pair.narrative.includes('旧仇：雪线伏击'));
  check('严重度高', pair.severity === 'high');

  const missing = analyzeConflict({ relation: relations[6], entities, relations });
  check(
    '单端缺道德 → 数据不足',
    missing.causes.find((item) => item.code === 'moral_gap')?.available === false &&
      missing.causes.find((item) => item.code === 'moral_gap')?.detail === '数据不足',
  );

  const factionPair = analyzeConflict({ relation: relations[5], entities, relations });
  check('势力冲突成员聚合计数', factionPair.aggregation?.count === 1, JSON.stringify(factionPair.aggregation));
  check(
    '成员下钻可读',
    factionPair.aggregation?.members[0]?.sourceName === '颜真' &&
      factionPair.aggregation.members[0].targetName === '寒鸦',
  );

  const handwrittenOnly = analyzeConflict({ relation: relations[7], entities, relations });
  check('仅有单一成因', handwrittenOnly.narrative === '仅有单一成因：手写原因「旧怨」', handwrittenOnly.narrative);
}
