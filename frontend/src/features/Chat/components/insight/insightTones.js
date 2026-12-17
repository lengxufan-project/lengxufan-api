/** 系统透视面板的配色映射：复用 holo 系列色，语义色只用于警示。 */
export const TONES = {
  ai: {
    text: 'rgba(214, 252, 255, 0.94)',
    dim: 'rgba(125, 232, 255, 0.5)',
    border: 'rgba(125, 232, 255, 0.28)',
    bg: 'rgba(56, 189, 248, 0.07)',
    glow: 'rgba(125, 232, 255, 0.5)',
  },
  user: {
    text: 'rgba(209, 250, 229, 0.92)',
    dim: 'rgba(110, 231, 183, 0.5)',
    border: 'rgba(110, 231, 183, 0.26)',
    bg: 'rgba(16, 185, 129, 0.07)',
    glow: 'rgba(110, 231, 183, 0.45)',
  },
  neutral: {
    text: 'rgba(203, 213, 225, 0.72)',
    dim: 'rgba(148, 163, 184, 0.42)',
    border: 'rgba(148, 163, 184, 0.2)',
    bg: 'rgba(255, 255, 255, 0.025)',
    glow: 'rgba(148, 163, 184, 0.3)',
  },
  warn: {
    text: 'rgba(253, 230, 138, 0.9)',
    dim: 'rgba(251, 191, 36, 0.5)',
    border: 'rgba(251, 191, 36, 0.28)',
    bg: 'rgba(251, 191, 36, 0.05)',
    glow: 'rgba(251, 191, 36, 0.4)',
  },
  clear: {
    text: 'rgba(167, 243, 208, 0.78)',
    dim: 'rgba(110, 231, 183, 0.38)',
    border: 'rgba(110, 231, 183, 0.2)',
    bg: 'rgba(16, 185, 129, 0.04)',
    glow: 'rgba(110, 231, 183, 0.3)',
  },
  danger: {
    text: 'rgba(254, 202, 202, 0.9)',
    dim: 'rgba(248, 113, 113, 0.48)',
    border: 'rgba(248, 113, 113, 0.28)',
    bg: 'rgba(239, 68, 68, 0.05)',
    glow: 'rgba(248, 113, 113, 0.4)',
  },
}

export function toneOf(key) {
  return TONES[key] || TONES.neutral
}
