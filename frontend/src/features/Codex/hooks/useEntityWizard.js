import { useState } from 'react'
import { useCodexStore } from '../stores/useCodexStore'
import { buildAttributes, validateName } from '../utils/entityWizardForm'

const EMPTY_VISUAL = { scenery: '', clothing: '', item: '' }

/**
 * 新建实体向导的状态与提交逻辑（模块 C）。
 * 409 带 suggest_create 时置 suggest=true，由 UI 询问是否连建势力。
 */
export default function useEntityWizard({ onClose, onOpenGraph }) {
  const items = useCodexStore((state) => state.items)
  const createEntity = useCodexStore((state) => state.createEntity)
  const updateEntity = useCodexStore((state) => state.updateEntity)
  const loadList = useCodexStore((state) => state.loadList)

  const [step, setStep] = useState(1)
  const [name, setName] = useState('')
  const [entityType, setEntityType] = useState('character')
  const [race, setRace] = useState('')
  const [moral, setMoral] = useState('')
  const [faction, setFaction] = useState('')
  const [resource, setResource] = useState('')
  const [visual, setVisual] = useState(EMPTY_VISUAL)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [conflict, setConflict] = useState(null)
  const [suggest, setSuggest] = useState(false)
  const [success, setSuccess] = useState(null)

  const handleVisual = (key, value) =>
    setVisual((prev) => ({ ...prev, [key]: value }))

  const submit = async ({ createFaction = false } = {}) => {
    const nameError = validateName(name)
    if (nameError) {
      setError(nameError)
      return
    }
    setSubmitting(true)
    setError('')
    setConflict(null)
    setSuccess(null)
    const publicAttributes = buildAttributes({
      race, moral, faction, resource, ...visual,
    })
    const result = await createEntity({
      name: name.trim(),
      entityType,
      publicAttributes,
      createFaction,
    })
    setSubmitting(false)
    if (result.ok) {
      setSuggest(false)
      setSuccess({ name: name.trim(), entityType })
      return
    }
    if (result.conflict) {
      if (result.raw?.suggest_create) {
        setSuggest(true)
        return
      }
      const existing = items.find((item) => item.name === name.trim())
      setConflict({ existing: existing || null, attributes: publicAttributes })
      return
    }
    setError(
      entityType === 'faction'
        ? `势力实体尚未接入：${result.error || '后端返回错误'}`
        : result.error || '创建失败，请稍后重试',
    )
  }

  const handleUpdate = async () => {
    if (!conflict?.existing?.entity_id) {
      await loadList()
      setError('列表已刷新，同名实体未找到，请重新选择条目后再试。')
      return
    }
    setSubmitting(true)
    const result = await updateEntity(
      conflict.existing.entity_id,
      conflict.attributes,
    )
    setSubmitting(false)
    if (result.ok) onClose?.()
    else setError(result.error || '更新失败')
  }

  const handleNext = () => {
    if (step === 1) {
      const message = validateName(name)
      if (message) {
        setError(message)
        return
      }
    }
    setError('')
    setStep(step + 1)
  }

  const cancelSuggest = () => {
    setSuggest(false)
    setFaction('')
    setError('已清空隶属势力，可重新提交。')
  }

  return {
    step, setStep, name, setName, entityType, setEntityType,
    race, setRace, moral, setMoral, faction, setFaction,
    resource, setResource, visual, handleVisual,
    submitting, error, conflict, suggest, success,
    submit, handleUpdate, handleNext, cancelSuggest,
    openGraph: () => {
      onOpenGraph?.()
      onClose?.()
    },
  }
}
