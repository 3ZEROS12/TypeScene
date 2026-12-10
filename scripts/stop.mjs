// 停止 TypeWords 后台服务：按 .dev.pid 结束进程树，再按命令行与端口兜底清理，最后清锁。
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { appendFileSync, existsSync, mkdirSync, readFileSync, unlinkSync } from 'node:fs'

const root = path.resolve(import.meta.dirname, '..')
const port = 5567
const logDir = path.join(root, 'logs')
const launchLog = path.join(logDir, 'launch.log')
const pidFile = path.join(root, '.dev.pid')
const lockFile = path.join(root, '.launch.lock')
const nuxtLockFile = path.join(root, '.nuxt', 'nuxt.lock')

const normPath = (value) => String(value || '').replace(/\\/g, '/').toLowerCase()
const rootNorm = normPath(root)

function log(msg) {
  try {
    mkdirSync(logDir, { recursive: true })
    appendFileSync(launchLog, `[${new Date().toISOString()}] ${msg}\n`)
  } catch {}
}

function killTree(pid, reason) {
  try {
    execFileSync('taskkill.exe', ['/F', '/T', '/PID', String(pid)], {
      windowsHide: true,
      stdio: 'ignore',
    })
    log(`killed pid=${pid}${reason ? ` (${reason})` : ''}`)
    return true
  } catch {
    return false
  }
}

// 所有 node.exe 进程；PowerShell 不可用时返回 null，由端口兜底。
function queryNodeProcesses() {
  const script = [
    '$p = Get-CimInstance Win32_Process -Filter "Name=\'node.exe\'" | Select-Object ProcessId,Name,CommandLine',
    'if ($p) { ConvertTo-Json -InputObject @($p) -Compress }',
  ].join('; ')
  try {
    const out = execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', script], {
      encoding: 'utf8',
      windowsHide: true,
      timeout: 20_000,
    })
    const text = out.trim()
    if (!text) return []
    const parsed = JSON.parse(text)
    return (Array.isArray(parsed) ? parsed : [parsed]).map((p) => ({
      pid: Number(p.ProcessId),
      name: String(p.Name || ''),
      cmd: String(p.CommandLine || ''),
    }))
  } catch (e) {
    log(`PowerShell 进程查询失败：${e && e.message ? e.message : e}`)
    return null
  }
}

function getPortOwners() {
  const pids = new Set()
  try {
    const out = execFileSync('netstat.exe', ['-ano', '-p', 'TCP'], {
      encoding: 'utf8',
      windowsHide: true,
      timeout: 15_000,
    })
    for (const line of out.split(/\r?\n/)) {
      if (!/LISTENING/i.test(line)) continue
      if (!/:5567\s/.test(line)) continue
      const cols = line.trim().split(/\s+/)
      const pid = Number(cols[cols.length - 1])
      if (pid > 0) pids.add(pid)
    }
  } catch (e) {
    log(`netstat 查询失败：${e && e.message ? e.message : e}`)
  }
  return [...pids]
}

const killed = new Set()
const killOnce = (pid, reason) => {
  if (!pid || pid === process.pid || killed.has(pid)) return false
  const ok = killTree(pid, reason)
  if (ok) killed.add(pid)
  return ok
}

let stopped = false

if (existsSync(pidFile)) {
  const pid = Number(readFileSync(pidFile, 'utf8').trim())
  if (pid > 0 && killOnce(pid, 'from .dev.pid')) stopped = true
  try {
    unlinkSync(pidFile)
  } catch {}
}

// 命令行兜底：本仓库下残留的 serve.mjs / nuxt 进程
const nodes = queryNodeProcesses()
if (nodes) {
  for (const proc of nodes) {
    if (proc.pid === process.pid) continue
    const cmd = normPath(proc.cmd)
    if (!cmd.includes(rootNorm)) continue
    if (!/(serve\.mjs|nuxt\.mjs)/i.test(cmd)) continue
    if (killOnce(proc.pid, 'command line')) stopped = true
  }
} else {
  log('跳过命令行清理（PowerShell 不可用）')
}

// 端口兜底：仍然监听 5567 的进程
for (const pid of getPortOwners()) {
  if (killOnce(pid, `listening on ${port}`)) stopped = true
}

for (const file of [nuxtLockFile, lockFile]) {
  try {
    unlinkSync(file)
  } catch {}
}

log(stopped ? 'stopped' : 'not running')
