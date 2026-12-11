// 启动 TypeWords：静态产物 + 轻量 HTTP 服务（scripts/serve.mjs）。
// 负责启动互斥、健康检查、僵尸进程回收、构建新鲜度校验；失败时弹窗并给出日志位置。
import http from 'node:http'
import net from 'node:net'
import path from 'node:path'
import { spawn, execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import {
  appendFileSync,
  closeSync,
  existsSync,
  mkdirSync,
  openSync,
  readFileSync,
  readdirSync,
  renameSync,
  rmSync,
  statSync,
  unlinkSync,
  writeFileSync,
} from 'node:fs'

const root = path.resolve(import.meta.dirname, '..')
const port = 5567
const url = `http://localhost:${port}`
const logDir = path.join(root, 'logs')
const launchLog = path.join(logDir, 'launch.log')
const buildLog = path.join(logDir, 'build.log')
const serverLog = path.join(logDir, 'server.log')
const pidFile = path.join(root, '.dev.pid')
const lockFile = path.join(root, '.launch.lock')
const nuxtLockFile = path.join(root, '.nuxt', 'nuxt.lock')
const metaFile = path.join(root, '.output', '.build-meta.json')
const indexHtml = path.join(root, '.output', 'public', 'index.html')
const entryHtml = path.join(root, '.output', 'public', '200.html')
const serveEntry = path.join(root, 'scripts', 'serve.mjs')
const PUBLIC_DUPLICATE_DIRS = ['dicts', 'list', 'sound', 'imgs', 'libs']

const LOCK_STALE_MS = 180_000
const UNPARSED_LOCK_STALE_MS = 5_000
const LOCK_WAIT_MS = 60_000
const HEALTH_TIMEOUT_MS = 1_000
const SERVE_BOOT_MS = 15_000

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

function log(msg) {
  try {
    mkdirSync(logDir, { recursive: true })
    appendFileSync(launchLog, `[${new Date().toISOString()}] ${msg}\n`)
  } catch {}
}

function normPath(value) {
  return String(value || '').replace(/\\/g, '/').toLowerCase()
}

const rootNorm = normPath(root)

// ---------- 浏览器 / 弹窗 ----------

function findAppBrowser() {
  const candidates = [
    process.env.ProgramFiles && path.join(process.env.ProgramFiles, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    process.env['ProgramFiles(x86)'] && path.join(process.env['ProgramFiles(x86)'], 'Google', 'Chrome', 'Application', 'chrome.exe'),
    process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    process.env['ProgramFiles(x86)'] && path.join(process.env['ProgramFiles(x86)'], 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    process.env.ProgramFiles && path.join(process.env.ProgramFiles, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
  ]
  return candidates.find((p) => p && existsSync(p)) || null
}

function openBrowser() {
  try {
    const appBrowser = findAppBrowser()
    const [cmd, args] = appBrowser
      ? [appBrowser, [`--app=${url}`]]
      : ['rundll32.exe', ['url.dll,FileProtocolHandler', url]]
    const child = spawn(cmd, args, {
      detached: true,
      windowsHide: false,
      stdio: 'ignore',
    })
    child.once('error', () => {})
    child.unref()
  } catch (e) {
    log(`打开浏览器失败：${e && e.message ? e.message : e}`)
  }
}

const psQuote = (value) => `'${String(value).replace(/'/g, "''")}'`

function showPopup(message, title = 'TypeScene') {
  const script = [
    'Add-Type -AssemblyName System.Windows.Forms',
    `[System.Windows.Forms.MessageBox]::Show(${psQuote(message)}, ${psQuote(title)}, 'OK', 'Error') | Out-Null`,
  ].join('; ')
  try {
    const child = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', script], {
      detached: true,
      windowsHide: true,
      stdio: 'ignore',
    })
    child.once('error', () => {})
    child.unref()
    return
  } catch {}
  // mshta 兜底：只用于 PowerShell 不可用的极端情况
  try {
    const text = String(message).replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/\r?\n/g, '\\n')
    const child = spawn('mshta.exe', [`javascript:alert('${text}');close()`], {
      detached: true,
      windowsHide: true,
      stdio: 'ignore',
    })
    child.once('error', () => {})
    child.unref()
  } catch {}
}

// ---------- 健康检查 ----------

function probeHealth(host, timeout) {
  return new Promise((resolve) => {
    let settled = false
    const finish = (value) => {
      if (settled) return
      settled = true
      resolve(value)
    }
    let req
    try {
      req = http.get({ host, port, path: '/__health', timeout }, (res) => {
        let body = ''
        res.setEncoding('utf8')
        res.on('data', (chunk) => {
          body += chunk
          if (body.length > 8192) req.destroy()
        })
        res.on('end', () => {
          if (res.statusCode !== 200) return finish(false)
          try {
            const data = JSON.parse(body)
            finish(Boolean(data && data.ok === true && data.app === 'typewords'))
          } catch {
            finish(false)
          }
        })
        res.on('error', () => finish(false))
      })
      req.on('timeout', () => {
        req.destroy()
        finish(false)
      })
      req.on('error', () => finish(false))
    } catch {
      finish(false)
    }
  })
}

async function isHealthy(timeout = HEALTH_TIMEOUT_MS) {
  if (await probeHealth('localhost', timeout)) return true
  return probeHealth('127.0.0.1', timeout)
}

async function waitForHealth(totalMs, intervalMs) {
  const deadline = Date.now() + totalMs
  for (;;) {
    if (await isHealthy(800)) return true
    if (Date.now() >= deadline) return false
    await sleep(Math.max(0, Math.min(intervalMs, deadline - Date.now())))
  }
}

function tcpAlive(host, timeout = 600) {
  return new Promise((resolve) => {
    let settled = false
    const socket = net.connect({ host, port })
    const finish = (value) => {
      if (settled) return
      settled = true
      socket.destroy()
      resolve(value)
    }
    socket.once('connect', () => finish(true))
    socket.once('error', () => finish(false))
    setTimeout(() => finish(false), timeout)
  })
}

async function portInUse() {
  if (await tcpAlive('127.0.0.1')) return true
  return tcpAlive('::1')
}

// ---------- 启动互斥 ----------

let lockHeld = false
let heartbeat = null

function readLock() {
  let mtime = 0
  try {
    mtime = statSync(lockFile).mtimeMs
  } catch {
    return null
  }
  let info = null
  try {
    const parsed = JSON.parse(readFileSync(lockFile, 'utf8'))
    if (parsed && typeof parsed === 'object') info = parsed
  } catch {}
  return {
    pid: Number(info && info.pid) || 0,
    time: Number(info && info.time) || 0,
    mtime,
    parsed: Boolean(info),
  }
}

function pidAlive(pid) {
  if (!pid) return false
  try {
    process.kill(pid, 0)
    return true
  } catch (e) {
    return e && e.code === 'EPERM'
  }
}

function lockAge(lock) {
  return Date.now() - Math.max(lock.time || 0, lock.mtime || 0)
}

function acquireLock() {
  let fd
  try {
    fd = openSync(lockFile, 'wx')
  } catch (e) {
    if (e && e.code === 'EEXIST') return false
    throw e
  }
  try {
    writeFileSync(fd, JSON.stringify({ pid: process.pid, time: Date.now() }))
    return true
  } catch (e) {
    try {
      closeSync(fd)
    } catch {}
    fd = undefined
    try {
      unlinkSync(lockFile)
    } catch {}
    throw e
  } finally {
    if (fd !== undefined) {
      try {
        closeSync(fd)
      } catch {}
    }
  }
}

// 心跳用“写临时文件 + rename”原子替换，避免等待方读到半截 JSON。
function writeLockAtomic(payload) {
  const tmp = `${lockFile}.${process.pid}.tmp`
  writeFileSync(tmp, payload)
  renameSync(tmp, lockFile)
}

function startHeartbeat() {
  stopHeartbeat()
  heartbeat = setInterval(() => {
    try {
      writeLockAtomic(JSON.stringify({ pid: process.pid, time: Date.now() }))
    } catch {}
  }, 30_000)
  if (typeof heartbeat.unref === 'function') heartbeat.unref()
}

function stopHeartbeat() {
  if (heartbeat) {
    clearInterval(heartbeat)
    heartbeat = null
  }
}

function releaseLock() {
  if (!lockHeld) return
  lockHeld = false
  stopHeartbeat()
  try {
    unlinkSync(lockFile)
  } catch {}
}

function lockIsStale(lock) {
  if (!lock) return true
  // 仅在刚 open('wx') 到 writeFileSync 之间的极短窗口内锁可能暂时不可解析；超过宽限期视为坏锁/崩溃残留。
  if (!lock.parsed) return lockAge(lock) >= UNPARSED_LOCK_STALE_MS
  return !pidAlive(lock.pid) || lockAge(lock) >= LOCK_STALE_MS
}

// 原子地移除过期锁：先 rename 占位，再校验内容仍是刚才看到的那把锁。
// 期间若持有者释放并被新进程抢到，则把锁放回，避免破坏别人的互斥。
function removeStaleLock(lock) {
  if (!lock) return true
  const tmp = `${lockFile}.stale-${process.pid}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
  try {
    renameSync(lockFile, tmp)
  } catch {
    return false
  }
  let moved = null
  try {
    const parsed = JSON.parse(readFileSync(tmp, 'utf8'))
    moved = { pid: Number(parsed.pid) || 0, time: Number(parsed.time) || 0 }
  } catch {}
  const sameLock =
    (moved && moved.pid === lock.pid && moved.time === lock.time) ||
    (!moved && lock.pid === 0) // 内容不可解析时仅按 mtime 判断，保持旧行为
  if (!sameLock) {
    try {
      if (!existsSync(lockFile)) renameSync(tmp, lockFile)
    } catch {}
    try {
      unlinkSync(tmp)
    } catch {}
    return false
  }
  try {
    unlinkSync(tmp)
  } catch {}
  log(`清理过期启动锁（pid=${lock.pid || 'unknown'}，age=${Math.round(lockAge(lock) / 1000)}s）`)
  return true
}

// 抢锁：已被持有且仍活跃则等待对方就绪；持有者已退出或锁过期则清理后重抢。
async function acquireLaunchLock() {
  const start = Date.now()
  for (;;) {
    if (acquireLock()) {
      lockHeld = true
      startHeartbeat()
      return true
    }

    const initial = readLock()
    if (lockIsStale(initial)) {
      if (!removeStaleLock(initial)) {
        await sleep(500)
        if (Date.now() - start >= LOCK_WAIT_MS) {
          log('无法清理过期的启动锁，放弃本次启动')
          showPopup(`TypeWords 无法清理过期启动锁：\n${lockFile}\n\n请查看日志：\n${launchLog}`, 'TypeWords 启动失败')
          process.exitCode = 1
          return false
        }
      }
      continue
    }

    if (await waitForHealth(1_200, 250)) {
      log('另一个实例已在运行，直接打开浏览器')
      openBrowser()
      return false
    }

    const retryUntil = Date.now() + 2_000
    let holderGone = false
    while (Date.now() < retryUntil) {
      await sleep(250)
      if (await waitForHealth(700, 200)) {
        log('另一个实例已在运行，直接打开浏览器')
        openBrowser()
        return false
      }
      const lock = readLock()
      if (lockIsStale(lock)) {
        removeStaleLock(lock)
        holderGone = true
        break
      }
    }

    if (!holderGone && Date.now() - start >= LOCK_WAIT_MS) {
      log('另一个启动流程仍在进行，60 秒内未就绪，放弃本次启动')
      showPopup(`另一个 TypeWords 启动流程超过 60 秒仍未就绪。\n\n请查看日志：\n${launchLog}`, 'TypeWords 启动失败')
      process.exitCode = 1
      return false
    }
  }
}

// ---------- 进程 / 端口诊断 ----------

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

// 通过 PowerShell CIM 查询进程（ids 为空表示所有 node.exe）；失败返回 null。
function queryProcesses(ids) {
  const filter = ids && ids.length ? ids.map((id) => `ProcessId=${id}`).join(' or ') : "Name='node.exe'"
  const script = [
    `$p = Get-CimInstance Win32_Process -Filter "${filter}" | Select-Object ProcessId,Name,CommandLine`,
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

function tasklistNames(pids) {
  const map = new Map()
  try {
    const out = execFileSync('tasklist.exe', ['/FO', 'CSV', '/NH'], {
      encoding: 'utf8',
      windowsHide: true,
      timeout: 20_000,
    })
    for (const line of out.split(/\r?\n/)) {
      if (!line.trim()) continue
      const cols = line.split('","').map((col) => col.replace(/^"|"$/g, ''))
      const pid = Number(cols[1])
      if (pid > 0 && pids.includes(pid)) map.set(pid, cols[0])
    }
  } catch {}
  return map
}

function isTypewordsCmd(cmd) {
  if (!cmd) return false
  const c = normPath(cmd)
  if (c.includes(rootNorm)) return true
  if (/serve\.mjs/i.test(c)) return true
  if (/nuxt\.mjs/i.test(c)) return true
  if (/(?:^|[\s"'/])nuxt\s+dev\b/i.test(c)) return true
  return false
}

function killTree(pid) {
  try {
    execFileSync('taskkill.exe', ['/F', '/T', '/PID', String(pid)], {
      windowsHide: true,
      stdio: 'ignore',
    })
    return true
  } catch {
    return false
  }
}

async function waitPortFree(ms) {
  const deadline = Date.now() + ms
  while (Date.now() < deadline) {
    if (!(await portInUse())) return true
    await sleep(200)
  }
  return !(await portInUse())
}

// 端口被占但健康检查不通过：清理本项目残留进程；若是无关进程则弹窗告知并放弃。
async function ensurePortAvailable() {
  if (!(await portInUse())) return true

  log(`端口 ${port} 被占用且未通过健康检查，开始诊断占用进程`)
  const ownerPids = getPortOwners()
  if (!ownerPids.length) {
    log('netstat 未找到监听进程，等待端口释放')
    if (await waitPortFree(4_000)) return true
    showPopup(`端口 ${port} 仍被占用。\n\n请查看日志：\n${launchLog}`, 'TypeWords 启动失败')
    return false
  }

  const infos = queryProcesses(ownerPids)
  const infoMap = new Map((infos || []).map((info) => [info.pid, info]))
  const names = infos ? null : tasklistNames(ownerPids)

  const ours = new Set()
  const foreign = []
  for (const pid of ownerPids) {
    const info = infoMap.get(pid)
    const name = String((info && info.name) || (names && names.get(pid)) || '').toLowerCase()
    const cmd = (info && info.cmd) || ''
    if (name === 'node.exe') {
      // 无法读取命令行时，按本项目端口约定视为残留实例
      if (!cmd || isTypewordsCmd(cmd)) ours.add(pid)
      else foreign.push({ pid, name, cmd })
    } else {
      foreign.push({ pid, name: name || 'unknown', cmd })
    }
  }

  if (foreign.length) {
    const detail = foreign
      .map((item) => `PID ${item.pid} (${item.name}): ${item.cmd ? item.cmd.slice(0, 300) : '无命令行信息'}`)
      .join('\n')
    log(`端口 ${port} 被无关进程占用：\n${detail}`)
    showPopup(
      `端口 ${port} 被其它程序占用，TypeWords 无法启动。\n\n${detail}\n\n请关闭该程序后重试。日志：\n${launchLog}`,
      'TypeWords 启动失败',
    )
    return false
  }

  // 附带的全局扫描：本项目根目录下残留的 node 进程一并清理（不含自身）
  const nodes = queryProcesses(null)
  if (nodes) {
    for (const proc of nodes) {
      if (proc.pid === process.pid) continue
      const cmd = normPath(proc.cmd)
      if (cmd.includes(rootNorm) && /(serve\.mjs|nuxt\.mjs|nuxt\s+dev)/i.test(cmd)) ours.add(proc.pid)
    }
  }

  for (const pid of ours) {
    if (pid === process.pid) continue
    const ok = killTree(pid)
    log(`清理残留进程 pid=${pid}：${ok ? '已终止' : '终止失败'}`)
  }

  try {
    unlinkSync(pidFile)
  } catch {}
  try {
    unlinkSync(nuxtLockFile)
  } catch {}

  if (!(await waitPortFree(6_000))) {
    log('清理后端口仍被占用')
    showPopup(`端口 ${port} 仍被占用，无法启动。\n\n请查看日志：\n${launchLog}`, 'TypeWords 启动失败')
    return false
  }
  log('端口已释放，继续启动')
  return true
}

// ---------- 构建新鲜度 ----------

function collectFiles(relDir, out) {
  let entries
  try {
    entries = readdirSync(path.join(root, relDir), { withFileTypes: true })
  } catch {
    return
  }
  entries.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))
  for (const entry of entries) {
    const rel = `${relDir}/${entry.name}`
    if (entry.isDirectory()) {
      if (entry.name === 'node_modules' || entry.name === '.git') continue
      collectFiles(rel, out)
    } else if (entry.isFile()) {
      if (rel === 'app/components.d.ts') continue // Nuxt 自动生成，不参与指纹
      out.push(rel)
    }
  }
}

function fingerprint() {
  const hash = createHash('sha256')
  for (const rel of ['nuxt.config.ts', 'package.json']) {
    let content = ''
    try {
      content = readFileSync(path.join(root, rel))
    } catch {}
    hash.update(`${rel}:`)
    hash.update(content)
    hash.update('\n')
  }
  const entries = []
  collectFiles('app', entries)
  collectFiles('i18n', entries)
  entries.sort()
  for (const rel of entries) {
    try {
      const st = statSync(path.join(root, rel))
      hash.update(`${rel}:${st.size}:${Math.trunc(st.mtimeMs)}\n`)
    } catch {}
  }
  return hash.digest('hex')
}

function readBuildMeta() {
  try {
    const data = JSON.parse(readFileSync(metaFile, 'utf8'))
    return data && typeof data.hash === 'string' ? data.hash : null
  } catch {
    return null
  }
}

function isRootBaseBuild() {
  for (const file of [indexHtml, entryHtml]) {
    if (!existsSync(file)) return false
    try {
      const html = readFileSync(file, 'utf8')
      if (!html.includes('baseURL:"/"')) return false
      if (html.includes('baseURL:"/TypeScene') || html.includes('/TypeScene/_nuxt/')) return false
    } catch {
      return false
    }
  }
  return true
}

async function ensureFreshBuild(hash) {
  const rootBaseOk = isRootBaseBuild()
  if (existsSync(entryHtml) && readBuildMeta() === hash && rootBaseOk) {
    log('构建产物已是最新，跳过 nuxt generate')
    return true
  }

  if (!rootBaseOk && existsSync(entryHtml)) {
    log('检测到构建产物 baseURL 非根路径，重新执行 nuxt generate')
  } else {
    log(existsSync(entryHtml) ? '构建产物已过期，开始 nuxt generate' : '缺少构建产物，开始 nuxt generate')
  }
  mkdirSync(logDir, { recursive: true })
  appendFileSync(buildLog, `\n[${new Date().toISOString()}] nuxt generate (fingerprint=${hash})\n`)
  const out = openSync(buildLog, 'a')

  const code = await new Promise((resolve) => {
    let child
    try {
      child = spawn(process.execPath, ['node_modules/nuxt/bin/nuxt.mjs', 'generate'], {
        cwd: root,
        windowsHide: true,
        stdio: ['ignore', out, out],
        env: {
          ...process.env,
          NUXT_APP_BASE_URL: '/',
          ORIGIN: '',
          NODE_PATH: path.join(root, 'node_modules', '.pnpm', 'node_modules'),
        },
      })
    } catch (e) {
      appendFileSync(buildLog, `[spawn error] ${e && e.message ? e.message : e}\n`)
      return resolve(-1)
    }
    let settled = false
    const done = (value) => {
      if (settled) return
      settled = true
      resolve(value)
    }
    child.once('error', (e) => {
      appendFileSync(buildLog, `[error] ${e && e.message ? e.message : e}\n`)
      done(-1)
    })
    child.once('exit', (exitCode) => done(typeof exitCode === 'number' ? exitCode : -1))
  })

  try {
    closeSync(out)
  } catch {}

  if (code !== 0) {
    log(`nuxt generate 失败（exit=${code}），详情见 logs/build.log`)
    showPopup(
      `TypeWords 构建失败（exit=${code}）。\n\n请查看构建日志：\n${buildLog}\n\n启动日志：\n${launchLog}`,
      'TypeWords 启动失败',
    )
    return false
  }

  try {
    mkdirSync(path.dirname(metaFile), { recursive: true })
    writeFileSync(metaFile, `${JSON.stringify({ hash })}\n`)
  } catch (e) {
    log(`写入构建标记失败：${e && e.message ? e.message : e}`)
  }

  if (!existsSync(entryHtml)) {
    log('构建完成但缺少 .output/public/200.html')
    showPopup(
      `构建完成但缺少入口文件：\n${entryHtml}\n\n请查看构建日志：\n${buildLog}`,
      'TypeWords 启动失败',
    )
    return false
  }

  // serve.mjs 对这些目录直接读取 public/，构建后清理 .output/public 里的重复副本以节省磁盘空间
  const outPublic = path.join(root, '.output', 'public')
  for (const dir of PUBLIC_DUPLICATE_DIRS) {
    const src = path.join(root, 'public', dir)
    const dst = path.join(outPublic, dir)
    if (existsSync(src) && existsSync(dst)) {
      try {
        rmSync(dst, { recursive: true, force: true })
      } catch (e) {
        log(`清理冗余构建目录 ${dir} 失败：${e && e.message ? e.message : e}`)
      }
    }
  }

  log('nuxt generate 完成')
  return true
}

// ---------- 启动静态服务 ----------

function rotateServerLog() {
  try {
    const st = statSync(serverLog)
    if (st.size <= 1024 * 1024) return
    const bak = `${serverLog}.bak`
    try {
      unlinkSync(bak)
    } catch {}
    renameSync(serverLog, bak)
  } catch {}
}

function launchServer() {
  rotateServerLog()
  mkdirSync(logDir, { recursive: true })
  const out = openSync(serverLog, 'a')
  try {
    const child = spawn(process.execPath, [serveEntry], {
      cwd: root,
      detached: true,
      windowsHide: true,
      stdio: ['ignore', out, out],
      env: { ...process.env, PORT: String(port) },
    })
    child.once('error', (e) => log(`启动 serve.mjs 失败：${e && e.message ? e.message : e}`))
    child.unref()
    if (!child.pid) throw new Error('serve.mjs 未返回 PID')
    writeFileSync(pidFile, String(child.pid))
    return child.pid
  } finally {
    try {
      closeSync(out)
    } catch {}
  }
}

// ---------- 主流程 ----------

async function main() {
  mkdirSync(logDir, { recursive: true })

  if ((await isHealthy(1_200)) && isRootBaseBuild()) {
    log(`${url} 已在运行，直接打开浏览器`)
    openBrowser()
    return
  }

  if (!(await acquireLaunchLock())) return

  try {
    const hash = fingerprint()
    if (await isHealthy(1_200)) {
      if (!isRootBaseBuild()) {
        if (!(await ensureFreshBuild(hash)) || !isRootBaseBuild()) {
          process.exitCode = 1
          return
        }
      }
      log(`${url} 已在运行，直接打开浏览器`)
      openBrowser()
      return
    }

    if (!(await ensurePortAvailable())) {
      process.exitCode = 1
      return
    }

    if (!(await ensureFreshBuild(hash))) {
      process.exitCode = 1
      return
    }

    if (!existsSync(serveEntry)) {
      log(`缺少服务入口：${serveEntry}`)
      showPopup(`TypeWords 缺少静态服务入口：\n${serveEntry}\n请先恢复该文件。`, 'TypeWords 启动失败')
      process.exitCode = 1
      return
    }

    const pid = launchServer()
    log(`静态服务器已启动（pid=${pid}），等待健康检查`)

    if (await waitForHealth(SERVE_BOOT_MS, 200)) {
      log(`${url} 就绪`)
      openBrowser()
    } else {
      log('服务器启动超时：15 秒内未通过健康检查')
      showPopup(
        `TypeWords 服务器启动超时。\n\n请查看日志：\n${serverLog}\n${launchLog}`,
        'TypeWords 启动失败',
      )
      process.exitCode = 1
    }
  } finally {
    releaseLock()
  }
}

main()
  .catch((e) => {
    log(`启动异常：${e && e.stack ? e.stack : String(e)}`)
    showPopup(
      `TypeWords 启动失败：${(e && e.message) || e}\n\n请查看日志：\n${launchLog}`,
      'TypeWords 启动失败',
    )
    process.exitCode = 1
  })
  .finally(releaseLock)
