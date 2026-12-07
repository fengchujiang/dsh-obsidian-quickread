/** 线性图标集（内联 SVG，currentColor 跟随主题；对齐原型图的细线图标风格）。 */

const base = {
  width: 18,
  height: 18,
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.7,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
  'aria-hidden': true,
}

export function HomeIcon() {
  return (
    <svg {...base}>
      <path d="M4 10.5 12 4l8 6.5" />
      <path d="M6 9.5V20h12V9.5" />
      <path d="M10 20v-5h4v5" />
    </svg>
  )
}

export function LinkIcon() {
  return (
    <svg {...base}>
      <path d="M10 14a4.5 4.5 0 0 0 6.4 0l2.1-2.1a4.5 4.5 0 0 0-6.4-6.4L11 6.6" />
      <path d="M14 10a4.5 4.5 0 0 0-6.4 0L5.5 12.1a4.5 4.5 0 0 0 6.4 6.4L13 17.4" />
    </svg>
  )
}

export function BookIcon() {
  return (
    <svg {...base}>
      <path d="M5 4.5h9a3 3 0 0 1 3 3V19a3 3 0 0 0-3-3H5z" />
      <path d="M5 4.5V19" />
      <path d="M19 4.5v14.5" />
    </svg>
  )
}

export function ChartIcon() {
  return (
    <svg {...base}>
      <path d="M4 20V4" />
      <path d="M4 20h16" />
      <path d="M8 16v-5M12 16V7M16 16v-3M20 16v-6" />
    </svg>
  )
}

export function SparkleIcon() {
  return (
    <svg {...base}>
      <path d="M12 3v4M12 17v4M3 12h4M17 12h4" />
      <path d="m6.3 6.3 2.8 2.8M14.9 14.9l2.8 2.8M17.7 6.3l-2.8 2.8M9.1 14.9l-2.8 2.8" />
    </svg>
  )
}

export function ClockIcon() {
  return (
    <svg {...base}>
      <circle cx={12} cy={12} r={9} />
      <path d="M12 7.5V12l3 1.8" />
    </svg>
  )
}

export function GearIcon() {
  return (
    <svg {...base}>
      <circle cx={12} cy={12} r={3.2} />
      <path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5 5l1.6 1.6M17.4 17.4 19 19M19 5l-1.6 1.6M6.6 17.4 5 19" />
    </svg>
  )
}

export function SearchIcon() {
  return (
    <svg {...base} width={16} height={16}>
      <circle cx={11} cy={11} r={6.5} />
      <path d="m16 16 4 4" />
    </svg>
  )
}

export function BellIcon() {
  return (
    <svg {...base} width={17} height={17}>
      <path d="M6 9a6 6 0 0 1 12 0c0 4 1.5 5.5 1.5 5.5H4.5S6 13 6 9" />
      <path d="M10 18.5a2 2 0 0 0 4 0" />
    </svg>
  )
}

export function PlusIcon() {
  return (
    <svg {...base} width={15} height={15}>
      <path d="M12 5v14M5 12h14" />
    </svg>
  )
}

export function OpenIcon() {
  return (
    <svg {...base} width={14} height={14}>
      <path d="M14 4h6v6" />
      <path d="M20 4 11 13" />
      <path d="M18 13v6H5V6h6" />
    </svg>
  )
}

/** 播放三角 —— 用于「开始」类主按钮（番茄钟）。实心填充，视觉重量与线性图标协调。 */
export function PlayIcon() {
  return (
    <svg {...base} width={14} height={14} fill="currentColor" stroke="none">
      <path d="M8 5.2 18.5 12 8 18.8z" />
    </svg>
  )
}

/** 暂停双竖 —— 用于「暂停」态主按钮（番茄钟）。 */
export function PauseIcon() {
  return (
    <svg {...base} width={14} height={14} fill="currentColor" stroke="none">
      <rect x={7} y={5} width={3.6} height={14} rx={1} />
      <rect x={13.4} y={5} width={3.6} height={14} rx={1} />
    </svg>
  )
}

export function CopyIcon() {
  return (
    <svg {...base} width={14} height={14}>
      <rect x={8} y={8} width={12} height={12} rx={2} />
      <path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" />
    </svg>
  )
}

export function FileIcon() {
  return (
    <svg {...base} width={15} height={15}>
      <path d="M6 3h8l4 4v14H6z" />
      <path d="M14 3v4h4" />
    </svg>
  )
}

/**
 * 太阳图标 —— **插件主图标**（用户规格 0.17.4）。
 *
 * 用于：左栏入口行、右栏快捷面板 tab、会话标题旁按钮。
 * 中心圆 + 8 道光芒，线性风格与其他图标一致（`currentColor` 跟随主题）。
 * `size` 可覆盖默认 18px（宿主会传自己的尺寸）。
 */
export function SunIcon({ size }: { size?: number } = {}) {
  const s = size ?? 18
  return (
    <svg {...base} width={s} height={s}>
      <circle cx={12} cy={12} r={4.2} />
      <path d="M12 2.4v2.2M12 19.4v2.2" />
      <path d="M2.4 12h2.2M19.4 12h2.2" />
      <path d="M5.2 5.2 6.8 6.8M17.2 17.2l1.6 1.6" />
      <path d="M18.8 5.2 17.2 6.8M6.8 17.2 5.2 18.8" />
    </svg>
  )
}
