export const LAST_BACKUP_AT_KEY = 'typescene-last-backup-at'
export const BACKUP_REMIND_SNOOZE_UNTIL_KEY = 'typescene-backup-snooze-until'

const DAY_MS = 86_400_000

export interface StorageHealthInfo {
  persisted: 'granted' | 'ungranted' | 'unsupported'
  usageBytes: number | null
  quotaBytes: number | null
}

export interface BackupReminderResult {
  show: boolean
  daysSinceBackup: number | null
  lastBackupAt: number | null
}

export function getLastBackupAt(): number | null {
  if (!import.meta.client) return null
  try {
    const raw = localStorage.getItem(LAST_BACKUP_AT_KEY)
    if (!raw) return null
    const parsed = Number(raw)
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null
  } catch {
    return null
  }
}

export function recordBackupExported(now = Date.now()): void {
  if (!import.meta.client) return
  try {
    localStorage.setItem(LAST_BACKUP_AT_KEY, String(now))
    localStorage.removeItem(BACKUP_REMIND_SNOOZE_UNTIL_KEY)
  } catch {}
}

export function snoozeBackupReminder(days = 7, now = Date.now()): void {
  if (!import.meta.client) return
  try {
    const until = now + Math.max(1, days) * DAY_MS
    localStorage.setItem(BACKUP_REMIND_SNOOZE_UNTIL_KEY, String(until))
  } catch {}
}

export function evaluateBackupReminder(params: {
  studyDays: number
  fsrsCount: number
  now?: number
}): BackupReminderResult {
  const now = params.now ?? Date.now()
  const lastBackupAt = getLastBackupAt()
  if (params.studyDays < 3 && params.fsrsCount < 30) {
    return { show: false, daysSinceBackup: null, lastBackupAt }
  }

  if (import.meta.client) {
    try {
      const snoozeRaw = localStorage.getItem(BACKUP_REMIND_SNOOZE_UNTIL_KEY)
      const snoozeUntil = snoozeRaw ? Number(snoozeRaw) : 0
      if (Number.isFinite(snoozeUntil) && snoozeUntil > now) {
        return { show: false, daysSinceBackup: null, lastBackupAt }
      }
    } catch {}
  }

  if (lastBackupAt === null) {
    return { show: true, daysSinceBackup: null, lastBackupAt: null }
  }

  const days = Math.max(0, Math.floor((now - lastBackupAt) / DAY_MS))
  return {
    show: days >= 14,
    daysSinceBackup: days,
    lastBackupAt,
  }
}

export async function inspectStorageHealth(): Promise<StorageHealthInfo> {
  if (!import.meta.client || typeof navigator === 'undefined' || !navigator.storage) {
    return { persisted: 'unsupported', usageBytes: null, quotaBytes: null }
  }

  let persisted: StorageHealthInfo['persisted'] = 'unsupported'
  if (typeof navigator.storage.persisted === 'function') {
    try {
      const isPersisted = await navigator.storage.persisted()
      persisted = isPersisted ? 'granted' : 'ungranted'
    } catch {
      persisted = 'unsupported'
    }
  }

  let usageBytes: number | null = null
  let quotaBytes: number | null = null
  if (typeof navigator.storage.estimate === 'function') {
    try {
      const est = await navigator.storage.estimate()
      if (typeof est.usage === 'number' && Number.isFinite(est.usage)) usageBytes = est.usage
      if (typeof est.quota === 'number' && Number.isFinite(est.quota)) quotaBytes = est.quota
    } catch {}
  }

  return { persisted, usageBytes, quotaBytes }
}

export function formatBytes(bytes: number | null): string {
  if (bytes === null || !Number.isFinite(bytes) || bytes < 0) return '未知'
  if (bytes < 1024) return `${bytes} B`
  const kb = bytes / 1024
  if (kb < 1024) return `${Math.round(kb)} KB`
  const mb = kb / 1024
  if (mb < 1024) return `${mb.toFixed(1)} MB`
  const gb = mb / 1024
  return `${gb.toFixed(2)} GB`
}
