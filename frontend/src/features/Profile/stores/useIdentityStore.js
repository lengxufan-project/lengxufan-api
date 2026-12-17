import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'
import { initV2Identity } from '@/api/identityApi'
import { updateEntity } from '@/api/codexApi'

/**
 * 本地身份档案 + 本地会话 UID。
 *
 * 初始化流程：
 *   1. AuthView 生成 UID 写入 userId；
 *   2. 身份初始化调用 POST /api/v2/identity：
 *      { user_id, char_id, name, identity, persona, tags }。
 *      后端幂等创建/更新 user 实体，并返回真实 char_id 与 user_entity_id；
 *      前端持久化这两个 id，后续 chat 与 /api/v2/state 全部复用。
 *   3. 仅在后端不可达时写入 localStorage 兜底，保证界面不被阻塞。
 *
 * secret：后端没有秘密写入接口，只保存在本地 localStorage。
 */
const STORAGE_KEY = 'lengxufan-identity-store'
const FALLBACK_KEY = 'lengxufan-identity-fallback'
const DEFAULT_USER_ID = 'demo'
const DEFAULT_CHAR_ID = 'lengxufan'
const DEFAULT_TAGS = { chaos: 0, law: 0, deception: 0 }

function normalizeTags(tags) {
  return {
    chaos: Number(tags?.chaos) || 0,
    law: Number(tags?.law) || 0,
    deception: Number(tags?.deception) || 0,
  }
}

function errorText(result, fallback) {
  if (result?.error instanceof Error) return result.error.message
  if (typeof result?.error === 'string' && result.error) return result.error
  return fallback
}

export const useIdentityStore = create(
  persist(
    (set, get) => ({
      userId: DEFAULT_USER_ID,
      charId: DEFAULT_CHAR_ID,
      authMethod: null,
      name: '',
      identity: '',
      persona: '',
      secret: '',
      tags: DEFAULT_TAGS,
      entityId: null,
      submitStatus: 'idle',
      submitError: null,
      submitFallback: false,
      submitHttpStatus: null,
      submitFallbackSaved: null,
      submittedAt: null,
      personaSaveStatus: 'idle',
      personaSaveError: null,

      /** AuthView 登录成功后写入本地会话 UID。 */
      setSession: ({ userId, method }) =>
        set({
          userId: String(userId || DEFAULT_USER_ID),
          authMethod: method ?? null,
        }),

      /**
       * 提交身份：调用 POST /api/v2/identity 幂等建立玩家实体。
       * 成功时持久化后端返回的 char_id 与 user_entity_id；
       * 仅在后端不可达时写入本地兜底，保证界面不被阻塞。
       */
      submitIdentity: async ({ name, identity, persona, tags }) => {
        const trimmedName = String(name || '').trim()
        if (!trimmedName) {
          set({ submitError: '名字必填', submitStatus: 'error' })
          return { ok: false, error: new Error('名字必填') }
        }

        const identityText = String(identity || '').trim()
        const personaText = String(persona || '').trim()
        const nextTags = normalizeTags(tags)
        const userId = get().userId || DEFAULT_USER_ID
        const charId = get().charId || DEFAULT_CHAR_ID

        set({
          name: trimmedName,
          identity: identityText,
          persona: personaText,
          tags: nextTags,
          submitStatus: 'submitting',
          submitError: null,
          submitFallback: false,
          submitHttpStatus: null,
        })

        const result = await initV2Identity({
          userId,
          charId,
          name: trimmedName,
          identity: identityText,
          persona: personaText,
          tags: nextTags,
        })

        if (result.ok) {
          const payload = result.data || {}
          const nextCharId = String(payload.char_id || charId).trim() || DEFAULT_CHAR_ID
          const entityId =
            String(payload.user_entity_id || payload.user?.entity_id || '').trim() ||
            get().entityId
          set({
            entityId,
            charId: nextCharId,
            submitStatus: 'ready',
            submittedAt: Date.now(),
            submitError: null,
            submitFallback: false,
            submitHttpStatus: result.status ?? 200,
          })
          return result
        }

        // 后端给出了可读的未知角色错误时，用 available_char_ids 自动纠正一次。
        if (
          result.status === 404 &&
          result.code === 'unknown_char_id' &&
          Array.isArray(result.availableCharIds) &&
          result.availableCharIds.length > 0
        ) {
          const correctedCharId = result.availableCharIds.includes(DEFAULT_CHAR_ID)
            ? DEFAULT_CHAR_ID
            : String(result.availableCharIds[0])
          const retry = await initV2Identity({
            userId,
            charId: correctedCharId,
            name: trimmedName,
            identity: identityText,
            persona: personaText,
            tags: nextTags,
          })
          if (retry.ok) {
            const payload = retry.data || {}
            set({
              entityId:
                String(payload.user_entity_id || payload.user?.entity_id || '').trim() ||
                get().entityId,
              charId: String(payload.char_id || correctedCharId).trim(),
              submitStatus: 'ready',
              submittedAt: Date.now(),
              submitError: null,
              submitFallback: false,
              submitHttpStatus: retry.status ?? 200,
            })
            return retry
          }
          result.error = retry.error || result.error
          result.status = retry.status ?? result.status
        }

        // 接口不通：把真实状态码与档案写入 localStorage 兜底，然后照常进 Hub。
        const httpStatus = result.status ?? null
        const detail = errorText(result, '初始化请求失败')
        let fallbackSaved
        try {
          localStorage.setItem(
            FALLBACK_KEY,
            JSON.stringify({
              userId,
              name: trimmedName,
              identity: identityText,
              persona: personaText,
              tags: nextTags,
              httpStatus,
              detail,
              at: Date.now(),
            }),
          )
          fallbackSaved = true
        } catch {
          fallbackSaved = false
        }

        set({
          submitStatus: 'ready',
          submittedAt: Date.now(),
          submitError: null,
          submitFallback: true,
          submitHttpStatus: httpStatus,
          submitFallbackSaved: fallbackSaved,
        })
        return { ok: true, fallback: true, status: httpStatus, error: result.error }
      },

      /** 修改公开人设：PUT /api/v2/entities/<id>，失败保留原文与真实错误。 */
      updatePersona: async (persona) => {
        const entityId = get().entityId
        const personaText = String(persona || '').trim()

        // Phase 2 起不再显式建实体：没有 entityId 时只写本地档案，
        // 不再让「保存公开人设」变成永远点不动的死链接。
        if (!entityId) {
          set({ persona: personaText, personaSaveStatus: 'saved-local', personaSaveError: null })
          return { ok: true, local: true }
        }

        set({ personaSaveStatus: 'saving', personaSaveError: null })
        const result = await updateEntity(entityId, {
          public_persona: personaText,
          ...normalizeTags(get().tags),
        })

        if (!result.ok) {
          const detail = errorText(
            result,
            `保存失败（HTTP ${result.status}）`,
          )
          // 后端不可用也不给红色报错：降级为本地保存。
          set({
            persona: personaText,
            personaSaveStatus: 'saved-local',
            personaSaveError: null,
          })
          return { ok: true, local: true, status: result.status, error: result.error, detail }
        }

        set({
          persona: personaText,
          personaSaveStatus: 'saved',
          personaSaveError: null,
        })
        return { ok: true, status: result.status }
      },

      reset: () =>
        set({
          name: '',
          identity: '',
          persona: '',
          secret: '',
          tags: DEFAULT_TAGS,
          entityId: null,
          submitStatus: 'idle',
          submitError: null,
          submitFallback: false,
          submitHttpStatus: null,
          submitFallbackSaved: null,
          submittedAt: null,
          personaSaveStatus: 'idle',
          personaSaveError: null,
        }),
    }),
    {
      name: STORAGE_KEY,
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        userId: state.userId,
        charId: state.charId,
        authMethod: state.authMethod,
        name: state.name,
        identity: state.identity,
        persona: state.persona,
        // 秘密仅保存在本地；不写入任何后端。
        secret: state.secret,
        tags: state.tags,
        entityId: state.entityId,
        submitFallback: state.submitFallback,
        submitHttpStatus: state.submitHttpStatus,
        submittedAt: state.submittedAt,
      }),
    },
  ),
)
