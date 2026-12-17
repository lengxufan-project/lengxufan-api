const SIZES = {
  sm: 'h-8 w-8 text-sm',
  md: 'h-9 w-9 text-sm',
  lg: 'h-12 w-12 text-base',
}

/**
 * 通用头像：AI（冷旭帆）为蓝色，用户为绿色。
 * 纯展示组件，通过 onClick 可选打开人物档案。
 */
export default function Avatar({
  name = '陆银',
  size = 'sm',
  onClick,
  className = '',
  title,
}) {
  const isAI = name === '冷旭帆'

  return (
    <div
      onClick={onClick}
      title={title ?? (onClick ? '查看档案' : undefined)}
      className={`flex shrink-0 items-center justify-center rounded-full font-bold transition-opacity ${
        SIZES[size] || SIZES.sm
      } ${
        isAI
          ? 'bg-blue-600/30 text-blue-200'
          : 'bg-emerald-600/25 text-emerald-200'
      } ${onClick ? 'cursor-pointer hover:opacity-80' : ''} ${className}`}
    >
      {isAI ? '冷' : '我'}
    </div>
  )
}
