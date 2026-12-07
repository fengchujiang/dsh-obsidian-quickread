import { createContext, useContext } from 'react'

/** 主题上下文：亮色默认 / 深色，跟随设置或系统。 */
export type ThemeMode = 'system' | 'light' | 'dark'

export interface ThemeContextValue {
  mode: ThemeMode
  resolved: 'light' | 'dark'
  setMode: (mode: ThemeMode) => void
}

export const ThemeContext = createContext<ThemeContextValue>({
  mode: 'system',
  resolved: 'light',
  setMode: () => {},
})

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext)
}

/** 根据模式计算实际生效的主题。 */
export function resolveTheme(mode: ThemeMode, prefersDark: boolean): 'light' | 'dark' {
  if (mode === 'system') return prefersDark ? 'dark' : 'light'
  return mode
}
