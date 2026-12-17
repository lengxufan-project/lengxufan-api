import { asObject, asText, findNode, readText } from './profileTrace'
import { parsePercent, toPercent } from './profileFormat'

/**
 * 档案关系 / 隐藏设定构建层：只负责从 trace 容器中提取关系与秘密。
 */

function buildRelation(trace, targetName, targetUserState, fallback) {
  const relationNode = findNode(trace, 'relation', 'A')
  const relationData = asObject(relationNode?.data)

  const nodeLabel = readText(relationNode, ['label'])
  const genericLabel = nodeLabel === '关系网容器' || nodeLabel === '关系网'
  const stage =
    readText(relationData, ['relation', 'stage']) ||
    (genericLabel ? '' : nodeLabel) ||
    fallback

  let trustPct = toPercent(relationData.trust_percent)
  if (trustPct === null) trustPct = toPercent(relationData.trust)
  if (trustPct === null) trustPct = toPercent(targetUserState.trust)

  if (trustPct === null) {
    const trustSource = [
      readText(relationNode, ['details']),
      readText(relationData, ['relation', 'stage']),
      readText(targetUserState, ['relationship']),
    ].join(' ')
    trustPct = parsePercent(trustSource)
  }

  const peerName = asText(targetName)
  const hasPeerName = peerName && !peerName.startsWith('[')

  return {
    label: hasPeerName ? `与${peerName} · 信任度` : '信任度',
    trustPct,
    stage,
  }
}

function buildSecrets(role, trace, targetData, targetName, identityNode, fallback) {
  const secrets = []
  const seen = new Set()

  const push = (key, value) => {
    const text = asText(value)
    if (!text) return

    const signature = `${key}:${text}`
    if (seen.has(signature)) return
    seen.add(signature)
    secrets.push({ k: key, v: text })
  }

  const isRealName = (name) => name && !name.startsWith('[')
  const belongsToTarget = (owner) => {
    const ownerName = asText(owner)
    if (!ownerName) return true
    if (!isRealName(targetName)) return true
    return ownerName.includes(targetName) || targetName.includes(ownerName)
  }

  // A 组容器里直接携带的隐藏信息
  push('隐藏身份', readText(targetData, ['hidden_identity', 'hidden', 'secret_identity']))
  push('秘密', readText(targetData, ['secret', 'hidden_secret', 'secret_detail']))

  // C 组独立容器：按 target 判断是否属于当前人物
  const hiddenNode = findNode(trace, 'hidden')
  if (hiddenNode) {
    const hiddenData = asObject(hiddenNode.data)
    const hiddenValue =
      readText(hiddenData, ['hidden', 'hidden_identity', 'identity', 'name']) ||
      readText(hiddenNode, ['label'])
    if (belongsToTarget(readText(hiddenData, ['target', 'who', 'owner']))) {
      push('隐藏身份', hiddenValue)
    }
  }

  const secretNode = findNode(trace, 'secret')
  if (secretNode) {
    const secretData = asObject(secretNode.data)
    const secretValue =
      readText(secretData, ['secret', 'content', 'detail', 'value']) ||
      readText(secretNode, ['label'])

    if (belongsToTarget(readText(secretData, ['target', 'who', 'owner']))) {
      push('秘密', secretValue)
    }

    const policy = readText(secretData, ['disclosure_policy', 'policy'])
    if (policy) push('披露策略', policy)
  }

  // 身份核心里只有 AI 自己的立场；用户身份不应错读 AI 的立场。
  const stance =
    readText(targetData, ['stance', 'position']) ||
    (role === 'ai'
      ? readText(asObject(identityNode?.data), ['stance', 'position'])
      : '')
  if (stance) push('立场', stance)

  if (!secrets.length) {
    secrets.push({ k: '隐藏设定', v: fallback })
  }

  return secrets
}

export { buildRelation, buildSecrets }
