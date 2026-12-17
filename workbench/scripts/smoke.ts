import type { DocumentRecord } from '../src/domain/types';
import { parseMarkdownDocument } from '../src/parser/parseCore';
import { buildWrite, draftFromDocument } from '../src/parser/markdownEdit';
import { verifyDocumentAnchors } from '../src/parser/anchorsVerify';
import { decodeText, encodeText, hashText } from '../src/fs/textCodec';
import { buildSyncBundle, toEntityRecord } from '../src/services/syncRecords';
import { resolveRelationTargets } from '../src/storage/relationResolve';
import { CHARACTER, FRONTMATTER, RELATIONS, TOLERANT } from './fixtures';
import { runDimensionSmoke } from './smokeDims';
import { runGraphSmoke } from './smokeGraph';

let passed = 0;
const failures: string[] = [];

function check(name: string, condition: boolean, detail = ''): void {
  if (condition) {
    passed += 1;
    return;
  }
  failures.push(detail ? `${name} — ${detail}` : name);
}

async function makeDoc(text: string, path = 'a.md'): Promise<DocumentRecord> {
  const hash = await hashText(text);
  return {
    id: `m::${path}`,
    mountId: 'm',
    path,
    text,
    bom: 'none',
    eol: text.includes('\r\n') ? 'crlf' : 'lf',
    encoding: 'utf-8',
    mtime: 1,
    size: text.length,
    hash,
    parsed: parseMarkdownDocument({ path, text, mtime: 1, size: text.length, hash }),
    parsedAt: 1,
  };
}

async function main(): Promise<void> {
  const charDoc = await makeDoc(CHARACTER);
  check('标题实体名', charDoc.parsed.name === '林雪帆', charDoc.parsed.name);
  check('属性顺序', charDoc.parsed.attributes.map((a) => a.key).join('|') === '身份|阵营');
  check('属性值', charDoc.parsed.attributes[0].value === '北境巡林人');
  check('JSON 扩展', Array.isArray(charDoc.parsed.extensions.tags));
  check('锚点自校验', (verifyDocumentAnchors(charDoc, CHARACTER), true));

  let anchorThrew = false;
  try {
    verifyDocumentAnchors(charDoc, CHARACTER.replace('林雪帆', '林雪'));
  } catch {
    anchorThrew = true;
  }
  check('锚点漂移可检出', anchorThrew);

  const fmDoc = await makeDoc(FRONTMATTER, 'factions/qin-mo.md');
  check('P0 frontmatter 覆盖标题', fmDoc.parsed.name === '秦墨', fmDoc.parsed.name);
  check('P0 名称来源', fmDoc.parsed.nameSource === 'frontmatter');
  check('P0 派系识别', fmDoc.parsed.kind === 'faction');
  const fmDraft = { ...draftFromDocument(fmDoc), name: '新名字' };
  const fmWrite = buildWrite(fmDoc, fmDraft);
  check('非标题来源不改名', fmWrite.edits.length === 0, JSON.stringify(fmWrite.edits));

  const tolDoc = await makeDoc(TOLERANT, 'broken.md');
  const codes = tolDoc.parsed.issues.map((issue) => issue.code);
  check('缺空格标题容错', tolDoc.parsed.name === '缺空格', tolDoc.parsed.name);
  check('缺空格有告警', codes.includes('heading_missing_space'));
  check('坏 JSON 记录错误', codes.includes('json_invalid'));
  check('坏 JSON 不中断文档', tolDoc.parsed.attributes.length === 2);

  const relDoc = await makeDoc(RELATIONS, 'relations.md');
  const rawRelations = relDoc.parsed.relations;
  check('关系抽取条数', rawRelations.length === 3, String(rawRelations.length));
  check(
    '关系目标与类型',
    rawRelations.map((item) => `${item.targetName}:${item.type}`).join('|') === '秦墨:同门|寒鸦:宿敌|星轨议会:related',
    rawRelations.map((item) => `${item.targetName}:${item.type}`).join('|'),
  );
  const relCodes = relDoc.parsed.issues.map((item) => item.code);
  check('非法关系跳过并记 issue', relCodes.filter((code) => code?.startsWith('relation_')).length === 2, String(relCodes));
  check('关系抽取不影响文档', relDoc.parsed.name === '林雪帆' && relDoc.parsed.attributes.length === 1);

  const shapeDoc = await makeDoc('# 甲\n\n```json\n{"relations":{"to":"乙"}}\n```\n', 'shape.md');
  check(
    '关系非数组容错',
    shapeDoc.parsed.relations.length === 0 && shapeDoc.parsed.issues.some((item) => item.code === 'relations_invalid_shape'),
  );

  const bundle = buildSyncBundle({
    mountId: 'm',
    results: [relDoc.parsed],
    textByPath: new Map([['relations.md', RELATIONS]]),
    metaByPath: new Map([['relations.md', { bom: 'none', eol: 'lf', encoding: 'utf-8' }]]),
    failures: [],
    now: 1,
  });
  check('关系入库条数', bundle.relations.length === 3, String(bundle.relations.length));
  check('关系源实体键', bundle.relations[0].sourceEntityKey === relDoc.parsed.entityKey);
  check('入库目标默认待解析', bundle.relations.every((item) => item.targetEntityKey === null));

  const mounted = toEntityRecord('m', fmDoc);
  const resolved = resolveRelationTargets(bundle.relations, [mounted]);
  check(
    '已挂载目标解析',
    resolved.find((item) => item.targetName === '秦墨')?.targetEntityKey === mounted.entityKey,
  );
  check(
    '未挂载目标为 null 且不报错',
    resolved.filter((item) => item.targetName !== '秦墨').every((item) => item.targetEntityKey === null),
  );

  const crlfText = '# 甲\r\n\r\n## 身份\r\n战士\r\n\r\n## 说明\r\n正文保持原样。\r\n';
  const crlfDoc = await makeDoc(crlfText, 'crlf.md');
  const crlfDraft = draftFromDocument(crlfDoc);
  crlfDraft.attributes[0] = { ...crlfDraft.attributes[0], value: '法师' };
  const written = buildWrite(crlfDoc, crlfDraft);
  check('CRLF 往返', (written.text.match(/\r\n/g) ?? []).length === (written.text.match(/\n/g) ?? []).length);
  check('正文未被整篇重写', written.text.includes('## 说明\r\n正文保持原样。'));
  check('局部替换命中', written.text.includes('## 身份\r\n法师'));

  const reparsed = parseMarkdownDocument({
    path: 'crlf.md',
    text: written.text,
    mtime: 2,
    size: written.text.length,
    hash: await hashText(written.text),
  });
  check('写回后可再解析', reparsed.attributes[0].value === '法师');

  const bomRound = decodeText(`\uFEFF${crlfText}`);
  check('BOM 剥离', bomRound.text === crlfText && bomRound.bom === 'utf8');
  check('BOM 复原', encodeText(bomRound.text, bomRound.bom).startsWith('\uFEFF'));
  check('EOL 检测', bomRound.eol === 'crlf', bomRound.eol);

  await runDimensionSmoke(check, makeDoc);
  runGraphSmoke(check);

  if (failures.length) {
    failures.forEach((item) => console.error(`✗ ${item}`));
    throw new Error(`smoke 失败：${failures.length} 项，通过 ${passed} 项`);
  }
  console.log(`✓ smoke 通过：${passed} 项`);
}

void main();
