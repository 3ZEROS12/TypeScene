import fs from 'node:fs'
import path from 'node:path'

const targetDir = path.resolve(process.cwd(), process.argv[2] || '.output/public/_nuxt')

if (!fs.existsSync(targetDir)) {
  console.error(`Scoped CSS check failed: directory not found: ${targetDir}`)
  process.exit(1)
}

const files = fs
  .readdirSync(targetDir)
  .filter((name) => fs.statSync(path.join(targetDir, name)).isFile())

const cssIds = new Map()
const jsIds = new Map()

for (const file of files) {
  const isCss = file.endsWith('.css')
  const isJs = file.endsWith('.js')
  if (!isCss && !isJs) continue

  const content = fs.readFileSync(path.join(targetDir, file), 'utf8')
  const targetMap = isCss ? cssIds : jsIds

  for (const match of content.matchAll(/data-v-([0-9a-f]{8})/g)) {
    const id = match[1]
    let list = targetMap.get(id)
    if (!list) {
      list = []
      targetMap.set(id, list)
    }
    if (!list.includes(file)) {
      list.push(file)
    }
  }
}

const matched = [...cssIds.keys()].filter((id) => jsIds.has(id))
const cssOnly = [...cssIds.keys()].filter((id) => !jsIds.has(id))
const jsOnly = [...jsIds.keys()].filter((id) => !cssIds.has(id))

if (matched.length === 0 || cssOnly.length > 0 || jsOnly.length > 0) {
  console.error(`Scoped CSS check failed in ${targetDir}:`)
  console.error(`  matched: ${matched.length}, cssOnly: ${cssOnly.length}, jsOnly: ${jsOnly.length}`)
  for (const id of cssOnly) {
    console.error(`  CSS-only data-v-${id} in: ${cssIds.get(id).join(', ')}`)
  }
  for (const id of jsOnly) {
    console.error(`  JS-only data-v-${id} in: ${jsIds.get(id).join(', ')}`)
  }
  process.exit(1)
}

console.log(`Scoped CSS check passed: ${matched.length} matched data-v IDs, 0 mismatches.`)
