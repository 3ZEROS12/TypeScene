import { useSettingStore } from '../stores/setting.ts'

export type AppTheme = 'paper' | 'sage' | 'dark'
export type ThemePreference = AppTheme | 'auto'

export interface ThemeOption {
  value: ThemePreference
  label: string
  hint: string
  bg: string
  card: string
  ink: string
  accent: string
}

export const THEME_STORAGE_KEY = 'typescene-theme'

export const THEME_OPTIONS: ThemeOption[] = [
  {
    value: 'paper',
    label: '暖纸白',
    hint: '低蓝光微暖纸面，默认护眼',
    bg: '#F5F2EB',
    card: '#FCFBF7',
    ink: '#24221F',
    accent: '#2F6F6D',
  },
  {
    value: 'sage',
    label: '护眼灰绿',
    hint: '柔和鼠尾草灰绿，缓解长时阅读疲劳',
    bg: '#ECF2EC',
    card: '#F6F9F5',
    ink: '#1D2720',
    accent: '#2E6F5E',
  },
  {
    value: 'dark',
    label: '柔雾深炭',
    hint: '低对比深炭底配柔灰白字，无白字光晕',
    bg: '#17191C',
    card: '#202328',
    ink: '#D8DCE2',
    accent: '#6FA8A5',
  },
  {
    value: 'auto',
    label: '跟随系统',
    hint: '自动匹配系统深浅偏好（浅色对应暖纸白）',
    bg: '#EFECE4',
    card: '#FCFBF7',
    ink: '#24221F',
    accent: '#2F6F6D',
  },
]

const THEME_CLASSES: AppTheme[] = ['paper', 'sage', 'dark']
const THEME_COLORS: Record<AppTheme, string> = {
  paper: '#F5F2EB',
  sage: '#ECF2EC',
  dark: '#17191C',
}

export function normalizeTheme(val?: string | null): ThemePreference {
  if (!val || val === 'light') return 'paper'
  if (val === 'paper' || val === 'sage' || val === 'dark' || val === 'auto') {
    return val
  }
  return 'paper'
}

export function resolveTheme(val?: string | null): AppTheme {
  const pref = normalizeTheme(val)
  return pref === 'auto' ? getSystemTheme() : pref
}

// 获取系统主题（浅色默认映射为暖纸白）
export function getSystemTheme(): AppTheme {
  if (import.meta.server) return 'paper'
  if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }
  return 'paper'
}

// 按暖纸白 -> 护眼灰绿 -> 柔雾深炭顺序循环切换
export function swapTheme(theme: AppTheme): AppTheme {
  if (theme === 'paper') return 'sage'
  if (theme === 'sage') return 'dark'
  return 'paper'
}

export function getThemeLabel(val?: string | null): string {
  const pref = normalizeTheme(val)
  const hit = THEME_OPTIONS.find(item => item.value === pref)
  return hit ? hit.label : '暖纸白'
}

// 监听系统主题变化
export function listenToSystemThemeChange(call: (theme: AppTheme) => void) {
  if (import.meta.server) return
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
    call(e.matches ? 'dark' : 'paper')
  })
}

export function setTheme(val: string) {
  const pref = normalizeTheme(val)
  const applied = resolveTheme(pref)
  if (import.meta.client) {
    const root = document.documentElement
    root.classList.remove('light', ...THEME_CLASSES)
    root.classList.add(applied)
    try {
      localStorage.setItem(THEME_STORAGE_KEY, pref)
    } catch {}
    const meta = document.querySelector('meta[name="theme-color"]')
    if (meta) {
      meta.setAttribute('content', THEME_COLORS[applied])
    }
  }
}

export default function useTheme() {
  const settingStore = useSettingStore()

  listenToSystemThemeChange((systemTheme: AppTheme) => {
    if (normalizeTheme(settingStore.theme) !== 'auto') return
    setTheme(systemTheme)
  })

  function toggleTheme() {
    const current = getTheme()
    const next = swapTheme(current)
    settingStore.theme = next
    setTheme(next)
  }

  function applyTheme(val: ThemePreference) {
    settingStore.theme = val
    setTheme(val)
  }

  // 获取当前实际生效的主题名称
  function getTheme(): AppTheme {
    if (import.meta.client) {
      return resolveTheme(settingStore.theme)
    }
    return 'paper'
  }

  return {
    toggleTheme,
    applyTheme,
    setTheme,
    getTheme,
  }
}
