import { ref, type Ref } from 'vue'
import { isLocalRuntimeHost } from './base-url.ts'
import { resourceWrap } from './index'

function toLocalOverlayPath(path: string): string {
  return path.replace(/\.json$/i, '.local.json')
}

async function fetchJsonArray(url: string): Promise<any[] | null> {
  try {
    const res = await fetch(resourceWrap(url))
    if (!res.ok) return null
    const data = await res.json()
    return Array.isArray(data) ? data : null
  } catch {
    return null
  }
}

function mergeDictLists(baseList: any[], localList: any[]): any[] {
  if (!localList.length) return baseList
  const merged = [...baseList]
  const idIndexMap = new Map<string, number>()

  merged.forEach((item, idx) => {
    const key = item?.id !== undefined && item?.id !== null ? String(item.id) : ''
    if (key) idIndexMap.set(key, idx)
  })

  for (const item of localList) {
    if (!item || typeof item !== 'object') continue
    const key = item.id !== undefined && item.id !== null ? String(item.id) : ''
    if (key && idIndexMap.has(key)) {
      merged[idIndexMap.get(key)!] = item
    } else {
      if (key) idIndexMap.set(key, merged.length)
      merged.push(item)
    }
  }
  return merged
}

/**
 * 加载公开词库/文章列表并合并同目录可选的 `*.local.json` 本地叠加层。
 * 叠加层不存在、404 或格式无效时静默降级为仅返回基础列表。
 */
export async function fetchDictListJson<T = any>(path: string): Promise<T[]> {
  const localPath = toLocalOverlayPath(path)
  const shouldProbeLocal = isLocalRuntimeHost() && localPath !== path
  const [baseRes, localList] = await Promise.all([
    fetch(resourceWrap(path)),
    shouldProbeLocal ? fetchJsonArray(localPath) : Promise.resolve(null),
  ])

  const baseData = baseRes.ok ? await baseRes.json().catch(() => []) : []
  const baseList = Array.isArray(baseData) ? baseData : []
  return mergeDictLists(baseList, localList ?? []) as T[]
}

/**
 * 响应式读取公开词库/文章列表并合并 `*.local.json` 本地叠加层，兼容 `useFetch(...).json()` 解构方式。
 */
export function useDictListJson<T = any>(path: string): {
  data: Ref<T[] | null>
  isFetching: Ref<boolean>
} {
  const data = ref<T[] | null>(null) as Ref<T[] | null>
  const isFetching = ref(true)

  if (typeof window !== 'undefined') {
    fetchDictListJson<T>(path)
      .then(list => {
        data.value = list
      })
      .catch(() => {
        data.value = []
      })
      .finally(() => {
        isFetching.value = false
      })
  } else {
    isFetching.value = false
  }

  return { data, isFetching }
}
