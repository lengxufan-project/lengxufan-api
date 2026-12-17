import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from 'react'
import { useReducedMotion } from 'framer-motion'
import DialogueText from './DialogueText'
import { parseDialogue } from '../../utils/dialogueParser'
import { advanceTyping, buildTypingPlan } from '../../utils/typewriterPlan'

/**
 * 打字机驱动的台词渲染（只负责驱动，节奏/切片在 typewriterPlan）。
 *
 * - animate=false：直接整段渲染（历史消息、上一轮已收敛）。
 * - animate=true ：rAF 按帧推进，setState 每帧最多一次；>2000 字自动每帧 3 字。
 * - prefers-reduced-motion：直接整段显示。
 * - finish()：供“点击气泡立即完成”调用，返回是否确实在吐字。
 */
const TypewriterDialogue = forwardRef(function TypewriterDialogue(
  { text, animate = false },
  ref,
) {
  const segments = useMemo(() => parseDialogue(text), [text])
  const plan = useMemo(
    () => (animate ? buildTypingPlan(segments) : null),
    [animate, segments],
  )
  const reduced = useReducedMotion() === true
  const total = plan?.total ?? 0
  const [visible, setVisible] = useState(0)
  const stateRef = useRef({ visible: 0, holdMs: 0, accMs: 0 })
  const progressRef = useRef(0)
  const rafRef = useRef(0)

  useImperativeHandle(
    ref,
    () => ({
      finish() {
        if (!animate || reduced || !total) return false
        if (progressRef.current >= total) return false
        progressRef.current = total
        stateRef.current = { visible: total, holdMs: 0, accMs: 0 }
        setVisible(total)
        cancelAnimationFrame(rafRef.current)
        return true
      },
    }),
    [animate, reduced, total],
  )

  useEffect(() => {
    if (!animate || reduced || !plan || plan.total === 0) return undefined

    let raf = 0
    let last = performance.now()
    stateRef.current = {
      ...stateRef.current,
      visible: progressRef.current,
      holdMs: 0,
      accMs: 0,
    }

    const tick = (now) => {
      const delta = Math.min(64, now - last)
      last = now
      const before = stateRef.current.visible
      const next = advanceTyping(plan, stateRef.current, delta)
      stateRef.current = next

      if (next.visible !== before) {
        progressRef.current = next.visible
        setVisible(next.visible)
      }
      if (next.visible < plan.total) raf = requestAnimationFrame(tick)
      else rafRef.current = 0
    }

    raf = requestAnimationFrame(tick)
    rafRef.current = raf

    return () => {
      cancelAnimationFrame(raf)
      if (rafRef.current === raf) rafRef.current = 0
    }
  }, [animate, reduced, plan])

  return (
    <DialogueText
      segments={segments}
      visibleChars={animate && !reduced ? visible : null}
    />
  )
})

export default TypewriterDialogue
