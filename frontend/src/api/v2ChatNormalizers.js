/** v2 响应中事件/实体/记忆/场景/ trace 的字段归一化。 */

import { asArray, asNumber, asString, isObject } from './v2ChatUtils'

/**
 * 单个事件对象（后端 events.user / events.ai 各一份）。
 * 本轮语义：
 *   user: initiator_kind=user, ownership=append_only, sealed=false
 *   ai:   initiator_kind=ai,   ownership=ai_locked,   sealed=true, causal_parent=本轮 user 事件
 *   event_time 为叙事时间（无时区，每轮 +1 分钟）；record_time 为 UTC 落库时间。
 */
export function normalizeEvent(raw) {
  if (!isObject(raw)) return null

  return {
    id: asString(raw.event_id),
    threadId: asString(raw.thread_id, 'main'),
    sequence: asNumber(raw.sequence),
    eventTime: asString(raw.event_time),
    recordTime: asString(raw.record_time),
    initiator: asString(raw.initiator),
    initiatorKind: asString(raw.initiator_kind, 'unknown'),
    action: asString(raw.action),
    actionType: asString(raw.action_type, 'speak'),
    sceneId: asString(raw.scene_id, 'default'),
    causalParent: raw.causal_parent ?? null,
    payload: isObject(raw.payload) ? raw.payload : {},
    ownership: asString(raw.ownership, 'append_only'),
    sealed: raw.sealed === true,
    prevHash: asString(raw.prev_hash),
    recordHash: asString(raw.record_hash),
  }
}

export function normalizeEntity(raw) {
  if (!isObject(raw)) return null

  return {
    entityId: asString(raw.entity_id),
    entityType: asString(raw.entity_type),
    name: asString(raw.name),
    gender: asString(raw.gender),
    hasSecrets: raw.has_secrets === true,
    publicAttributes: isObject(raw.public_attributes)
      ? raw.public_attributes
      : {},
  }
}

export function normalizeMemory(raw) {
  if (!isObject(raw)) return null
  const anchor = isObject(raw.anchor) ? raw.anchor : {}

  return {
    id: asString(raw.memory_id),
    content: asString(raw.content),
    tier: asString(raw.tier, 'active'),
    importance: asNumber(raw.importance),
    kind: asString(raw.kind, 'episodic'),
    sourceEventId: asString(anchor.event_id),
    sourceQuote: asString(anchor.quote),
    sourceSpeaker: asString(anchor.speaker),
    sourceOrigin: asString(anchor.origin, 'unknown'),
    createdAt: asString(raw.created_at),
    tags: asArray(raw.tags).map((tag) => String(tag)),
  }
}

export function normalizeScene(raw) {
  if (!isObject(raw)) return null

  return {
    sceneId: asString(raw.scene_id, 'default'),
    location: asString(raw.location),
    narrativeTime: asString(raw.narrative_time),
    tick: asNumber(raw.tick),
    eventCount: asNumber(raw.event_count),
    lastEventId: raw.last_event_id ?? null,
    mainlineThread: asString(raw.mainline_thread, 'main'),
    // 主线与在场者：/v2/chat 与 /v2/state 都会返回，旧数据缺失时保持空值。
    mainlineGoal: asString(raw.mainline_goal),
    mainlineStatus: asString(raw.mainline_status, 'idle'),
    mainlineTurns: asNumber(raw.mainline_turns) ?? 0,
    presentEntities: asArray(raw.present_entities).filter(isObject),
    infoChannels: asArray(raw.info_channels).map((item) => String(item)),
  }
}

export function normalizeTrace(raw) {
  return asArray(raw)
    .filter(isObject)
    .map((item) => {
      const { stage, elapsed_ms: elapsedRaw, ...extra } = item
      const stageName = asString(stage, 'unknown')

      // secret_guard 是后端新增的硬拦截阶段，显式收敛为稳定结构。
      if (stageName === 'secret_guard') {
        return {
          stage: stageName,
          elapsedMs: asNumber(elapsedRaw) ?? 0,
          blocked: item.blocked === true,
          hits: asNumber(item.hits) ?? 0,
        }
      }

      return {
        stage: stageName,
        elapsedMs: asNumber(elapsedRaw) ?? 0,
        ...extra,
      }
    })
}

/**
 * 秘密硬拦截结果归一化。
 *
 * 后端新增顶层 secret_blocked 与 trace 中的 secret_guard{blocked,hits}。
 * 字段缺失（旧响应 / 契约漂移）时按 false / 0 兜底，并在 contractDrift 标记，
 * 透视面板据此提示“契约漂移”，而不是误判为“本轮未拦截”。
 */
export function normalizeSecrets(source, trace, user, character, privateNoteCount) {
  const guardStage = trace.find((item) => item.stage === 'secret_guard') || null
  const hasBlockedField = typeof source.secret_blocked === 'boolean'

  return {
    userHasSecrets: user?.hasSecrets === true,
    characterHasSecrets: character?.hasSecrets === true,
    privateNoteCount,
    // 优先取顶层字段；顶层缺失时退回 trace 阶段，两者都没有则 false。
    guardTriggered: hasBlockedField
      ? source.secret_blocked
      : guardStage?.blocked === true,
    guardHits: guardStage?.hits ?? 0,
    contractDrift: {
      secretBlocked: !hasBlockedField,
      secretGuard: !guardStage,
    },
  }
}
