import { asObject, asText, findNode, readText } from './profileTrace'
import { formatAbility, formatItems, formatTopics } from './profileFormat'
import { buildRelation, buildSecrets } from './profileSections'

const PENDING = '[数据加载中]'
const UNKNOWN = '[未知]'

/**
 * 人物档案总装层：把 trace 容器合成为 ProfileDrawer 所需的视图模型。
 * 这是档案逻辑的公共出口，pickTrace 同时从这里透出。
 */
export function buildProfile(role, trace) {
  const isAi = role === 'ai'
  const missing = trace ? UNKNOWN : PENDING

  // A 组 实体认知：角色容器 / 用户容器
  const charNode = findNode(trace, 'char', 'A')
  const userNode = findNode(trace, 'user', 'A')

  const targetNode = isAi ? charNode : userNode
  const peerNode = isAi ? userNode : charNode

  const targetData = asObject(targetNode?.data)
  const peerData = asObject(peerNode?.data)
  const targetUserState = asObject(targetData.user_state)
  const peerUserState = asObject(peerData.user_state)

  const namePaths = [
    'display_name',
    'name',
    'self',
    'user',
    'char_name',
    'user_name',
    'character_name',
    'user_state.name',
    'user_state.display_name',
  ]

  const targetName =
    readText(targetData, namePaths) ||
    readText(targetNode, ['label']) ||
    missing

  const peerName =
    readText(peerData, namePaths) ||
    readText(peerNode, ['label']) ||
    (isAi ? readText(targetUserState, ['peer', 'user']) : '') ||
    missing

  const identityNode = findNode(trace, 'identity')
  const identity =
    readText(targetData, [
      'identity',
      'role',
      'role_name',
      'occupation',
      'user_state.identity',
    ]) ||
    (isAi
      ? readText(asObject(identityNode?.data), ['identity', 'role']) ||
        readText(identityNode, ['label'])
      : '') ||
    missing

  const emotionNode = findNode(trace, 'emotion') || findNode(trace, 'emotionEngine')
  const emotionData = asObject(emotionNode?.data)
  const emotionNodeLabel = readText(emotionNode, ['label'])
  const isGenericEmotionLabel =
    emotionNodeLabel === '情绪' || emotionNodeLabel === '情绪容器'

  const emotionValue = asText(
    emotionData.emotion_value ?? emotionData.value ?? emotionData.emotion,
  )
  const emotionLabel =
    readText(emotionData, ['emotion_label', 'emotion', 'mood_label']) ||
    (isGenericEmotionLabel ? '' : emotionNodeLabel) ||
    (emotionValue ? `情绪值 ${emotionValue}` : '') ||
    missing

  const abilityData = asObject(findNode(trace, 'ability')?.data)
  const ability = formatAbility(abilityData) || missing

  const itemData = asObject(findNode(trace, 'item')?.data)
  const items = formatItems(itemData) || missing

  const userMood =
    readText(targetUserState, ['mood', 'emotion', 'status', 'state']) || ''

  const topics = formatTopics(targetUserState.top_topics) || missing

  const info = isAi
    ? [
        { k: '身份', v: identity },
        { k: '当前情绪', v: emotionLabel },
        {
          k: '身体状态',
          v:
            readText(targetData, ['body', 'physical_state', 'physical', 'condition']) ||
            missing,
        },
        {
          k: '心理状态',
          v:
            readText(targetData, ['mind', 'mental_state', 'mental', 'psychology']) ||
            missing,
        },
        { k: '能力档位', v: ability },
      ]
    : [
        { k: '身份', v: identity },
        { k: '当前状态', v: userMood || missing },
        { k: '持有物品', v: items },
        { k: '关注', v: topics },
      ]

  const relation = buildRelation(trace, peerName, peerUserState, missing)
  const secrets = buildSecrets(
    role,
    trace,
    targetData,
    targetName,
    identityNode,
    missing,
  )

  const initial =
    targetName && !targetName.startsWith('[') ? targetName.slice(0, 1) : '?'

  return {
    name: targetName,
    initial,
    info,
    relation,
    secrets,
    missing,
  }
}

export { pickTrace } from './profileTrace'
