/**
 * v2 系统透视面板 —— 认知快照的纯派生。
 * 输入归一化后的 cognition，输出可渲染行；不做请求、不持有状态。
 */

import {
  CONFIDENCE_RANGE_LABEL,
  formatConfidence,
  formatRecordTime,
  shortId,
  toConfidencePercent,
} from './v2InsightFormat'

const PREDICATE_LABELS = {
  identity_claim: '身份自称',
  attitude: '态度倾向',
}

function predicateLabel(predicate) {
  return PREDICATE_LABELS[predicate] || predicate || '未知维度'
}

/** 误解条目的降级原因：优先展示压制关系，其次状态与半衰期。 */
function misconceptionReason(belief) {
  if (belief.supersededBy) return `被 ${shortId(belief.supersededBy)} 压制`
  if (belief.status && belief.status !== 'active') return `状态 ${belief.status}`
  if (Number.isFinite(belief.halfLifeHours)) {
    return `置信度按 ${belief.halfLifeHours}h 半衰期衰减`
  }
  return '降级原因未标注'
}

function buildBeliefRow(belief, index, isMisconception = false) {
  return {
    key: belief.id || `belief-${index}`,
    predicate: belief.predicate || '—',
    predicateLabel: predicateLabel(belief.predicate),
    value: belief.value || '—',
    confidence: formatConfidence(belief.confidence),
    // 进度条按 0.95 上限换算，避免被误读为 0–1 满值。
    confidencePercent: toConfidencePercent(belief.confidence),
    status: belief.status || 'active',
    halfLife: Number.isFinite(belief.halfLifeHours)
      ? `${belief.halfLifeHours}h`
      : null,
    evidenceCount: Array.isArray(belief.evidence) ? belief.evidence.length : 0,
    supersededBy: belief.supersededBy ? shortId(belief.supersededBy) : null,
    reason: isMisconception ? misconceptionReason(belief) : null,
  }
}

export function buildCognitionModel(cognition) {
  const activeRaw = Array.isArray(cognition?.activeBeliefs)
    ? cognition.activeBeliefs
    : []
  const misconceptionRaw = Array.isArray(cognition?.misconceptions)
    ? cognition.misconceptions
    : []
  const topConfidence = Number(cognition?.topConfidence)

  return {
    subjectId: cognition?.subjectId || '—',
    activeBeliefs: activeRaw.map((item, index) => buildBeliefRow(item, index)),
    misconceptions: misconceptionRaw.map((item, index) =>
      buildBeliefRow(item, index, true),
    ),
    topConfidenceText: formatConfidence(topConfidence),
    topConfidencePercent: toConfidencePercent(topConfidence),
    generatedAt: cognition?.generatedAt
      ? formatRecordTime(cognition.generatedAt)
      : '—',
    rangeLabel: CONFIDENCE_RANGE_LABEL,
  }
}
