#!/usr/bin/env node
/**
 * 清理指定目录中的私有 / 不可再分发第三方词库与音频，确保发行产物与公开包不含受版权限制的数据。
 * 用法：
 *   node scripts/purge-private-data.mjs <dir> [--dry-run]
 */

import fs from 'node:fs'
import path from 'node:path'

const args = process.argv.slice(2)
const dryRun = args.includes('--dry-run')
const targetArg = args.find(a => !a.startsWith('--'))

if (!targetArg) {
  console.error('用法: node scripts/purge-private-data.mjs <dir> [--dry-run]')
  process.exit(2)
}

const targetDir = path.resolve(targetArg)
if (!fs.existsSync(targetDir)) {
  console.error(`目录不存在: ${targetDir}`)
  process.exit(2)
}

const listDir = path.join(targetDir, 'list')
const targets = new Set()

if (fs.existsSync(listDir)) {
  const entries = fs.readdirSync(listDir).filter(name => name.endsWith('.local.json'))
  for (const name of entries) {
    const localListPath = path.join(listDir, name)
    targets.add(localListPath)
    try {
      const items = JSON.parse(fs.readFileSync(localListPath, 'utf8'))
      if (Array.isArray(items)) {
        const isArticle = name.includes('article')
        const dictSubDir = path.join(targetDir, 'dicts', 'en', isArticle ? 'article' : 'word')
        for (const item of items) {
          if (item && typeof item.url === 'string' && item.url.trim()) {
            const rel = item.url.replace(/^\/+/, '')
            targets.add(path.join(dictSubDir, rel))
          }
        }
      }
    } catch (err) {
      console.error(`解析 ${localListPath} 失败:`, err.message)
      process.exit(1)
    }
  }
}

targets.add(path.join(targetDir, 'dicts', 'en', 'word', 'lookup_index.local.json'))
targets.add(path.join(targetDir, 'sound', 'article', 'nce3'))
targets.add(path.join(targetDir, 'sound', 'article', 'bbc6min'))

const sortedTargets = Array.from(targets).sort()
let removedCount = 0

for (const absPath of sortedTargets) {
  const exists = fs.existsSync(absPath)
  const rel = path.relative(targetDir, absPath)
  if (!exists) {
    console.log(`[skip] ${rel} (不存在)`)
    continue
  }
  if (dryRun) {
    console.log(`[dry-run] 将删除 ${rel}`)
  } else {
    fs.rmSync(absPath, { recursive: true, force: true })
    removedCount += 1
    console.log(`[removed] ${rel}`)
  }
}

if (!dryRun) {
  const remaining = sortedTargets.filter(p => fs.existsSync(p))
  if (remaining.length > 0) {
    console.error('以下私有数据未能清除:')
    for (const p of remaining) console.error(' -', path.relative(targetDir, p))
    process.exit(1)
  }
  console.log(`清理完成：共移除 ${removedCount} 项私有数据。`)
} else {
  console.log(`Dry-run 完成：共发现 ${sortedTargets.filter(p => fs.existsSync(p)).length} 项待移除私有数据（清单共 ${sortedTargets.length} 项）。`)
}
