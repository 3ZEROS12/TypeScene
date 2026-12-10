// TypeWords 本地静态服务器：直接托管 .output/public，避免 nuxt dev 的启动成本。
// 零第三方依赖，仅使用 Node 内置模块。
import http from 'node:http'
import https from 'node:https'
import path from 'node:path'
import { createReadStream, promises as fsp } from 'node:fs'

const root = path.resolve(import.meta.dirname, '..')
const publicRoot = path.join(root, 'public')
const outputRoot = path.join(root, '.output', 'public')

const parsedPort = Number.parseInt(process.env.PORT ?? '', 10)
const port = Number.isInteger(parsedPort) && parsedPort >= 0 && parsedPort <= 65535 ? parsedPort : 5567

const BAIDU_ENDPOINT = 'https://api.fanyi.baidu.com/api/trans/vip/translate'
const HOP_BY_HOP = new Set([
  'connection',
  'keep-alive',
  'proxy-authenticate',
  'proxy-authorization',
  'proxy-connection',
  'te',
  'trailer',
  'transfer-encoding',
  'upgrade',
  'expect',
])

// 这些路径必须优先读取 public/，保证修改字典/列表/外部配置后无需重新构建即可生效
const PUBLIC_FIRST = ['/dicts', '/list', '/config', '/sound', '/imgs', '/libs']
const RANGE_EXTENSIONS = new Set(['.mp3', '.wav', '.ogg', '.mp4', '.webm', '.json'])

const MIME_TYPES = Object.freeze({
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.mp3': 'audio/mpeg',
  '.wav': 'audio/wav',
  '.ogg': 'audio/ogg',
  '.vtt': 'text/vtt; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
})

class HttpError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

function mimeType(file) {
  return MIME_TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream'
}

function cacheControl(pathname, file) {
  if (pathname.startsWith('/_nuxt/')) return 'public, max-age=31536000, immutable'
  const ext = path.extname(file).toLowerCase()
  if (ext === '.html' || ext === '.json') return 'no-cache'
  return 'public, max-age=3600'
}

function prefersPublic(pathname) {
  if (pathname === '/favicon.ico') return true
  return PUBLIC_FIRST.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`))
}

// 解析 URL 路径并确保结果留在 base 目录内；越界返回 null
function safeJoin(base, pathname) {
  const resolved = path.resolve(base, pathname.replace(/^\/+/, ''))
  if (resolved === base) return resolved
  return resolved.startsWith(base + path.sep) ? resolved : null
}

async function lookup(base, pathname) {
  const target = safeJoin(base, pathname)
  if (!target) throw new HttpError(403, 'Forbidden')

  let stat
  try {
    stat = await fsp.stat(target)
  } catch {
    return null
  }
  if (stat.isDirectory()) {
    const indexFile = path.join(target, 'index.html')
    try {
      const indexStat = await fsp.stat(indexFile)
      if (indexStat.isFile()) return { file: indexFile, stat: indexStat }
    } catch {}
    return null
  }
  return stat.isFile() ? { file: target, stat } : null
}

async function resolveStatic(pathname) {
  if (prefersPublic(pathname)) {
    const hit = await lookup(publicRoot, pathname)
    if (hit) return hit
  }
  return lookup(outputRoot, pathname)
}

function parseRange(header, size) {
  if (typeof header !== 'string') return null
  const match = /^bytes=(\d*)-(\d*)$/.exec(header.trim())
  if (!match || (match[1] === '' && match[2] === '')) return null

  let start
  let end
  if (match[1] === '') {
    const suffix = Number.parseInt(match[2], 10)
    if (suffix <= 0) return 'unsatisfiable'
    start = Math.max(0, size - suffix)
    end = size - 1
  } else {
    start = Number.parseInt(match[1], 10)
    end = match[2] === '' ? size - 1 : Math.min(Number.parseInt(match[2], 10), size - 1)
  }
  if (start > end || start >= size) return 'unsatisfiable'
  return { start, end }
}

function sendError(req, res, status, message, extraHeaders = {}) {
  if (res.headersSent) {
    res.destroy()
    return
  }
  const body = message
  res.writeHead(status, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
    'Cache-Control': 'no-store',
    ...extraHeaders,
  })
  res.end(req.method === 'HEAD' ? undefined : body)
}

async function sendFile(req, res, pathname, file, stat) {
  const ext = path.extname(file).toLowerCase()
  const rangeable = RANGE_EXTENSIONS.has(ext)
  const headers = {
    'Content-Type': mimeType(file),
    'Cache-Control': cacheControl(pathname, file),
  }
  if (rangeable) headers['Accept-Ranges'] = 'bytes'

  let status = 200
  let streamOptions = {}
  if (rangeable && req.headers.range) {
    const range = parseRange(req.headers.range, stat.size)
    if (range === 'unsatisfiable') {
      sendError(req, res, 416, 'Range Not Satisfiable', {
        'Content-Range': `bytes */${stat.size}`,
        'Accept-Ranges': 'bytes',
      })
      return
    }
    if (range) {
      status = 206
      headers['Content-Range'] = `bytes ${range.start}-${range.end}/${stat.size}`
      headers['Content-Length'] = range.end - range.start + 1
      streamOptions = { start: range.start, end: range.end }
    }
  }
  if (headers['Content-Length'] === undefined) headers['Content-Length'] = stat.size

  res.writeHead(status, headers)
  if (req.method === 'HEAD') {
    res.end()
    return
  }

  const stream = createReadStream(file, streamOptions)
  stream.on('error', () => {
    if (!res.headersSent) {
      sendError(req, res, 500, 'Internal Server Error')
    } else {
      res.destroy()
    }
  })
  stream.pipe(res)
}

function proxyBaidu(req, res, rawUrl) {
  const queryIndex = rawUrl.indexOf('?')
  const query = queryIndex >= 0 ? rawUrl.slice(queryIndex) : ''
  const target = new URL(BAIDU_ENDPOINT)

  const headers = { ...req.headers }
  for (const name of HOP_BY_HOP) delete headers[name]
  headers.host = target.host

  let finished = false
  const fail = () => {
    if (finished || res.writableEnded) return
    finished = true
    if (res.headersSent) {
      res.destroy()
      return
    }
    const body = JSON.stringify({ ok: false, error: 'bad_gateway' })
    res.writeHead(502, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body),
      'Cache-Control': 'no-store',
    })
    res.end(body)
  }

  const upstream = https.request(
    {
      protocol: 'https:',
      hostname: target.hostname,
      servername: target.hostname,
      port: 443,
      path: `${target.pathname}${query}`,
      method: req.method,
      headers,
      timeout: 20000,
    },
    (upstreamRes) => {
      if (finished) {
        upstreamRes.resume()
        return
      }
      const responseHeaders = { ...upstreamRes.headers }
      for (const name of HOP_BY_HOP) delete responseHeaders[name]
      res.writeHead(upstreamRes.statusCode || 502, responseHeaders)
      upstreamRes.pipe(res)
      upstreamRes.on('error', fail)
    },
  )

  upstream.on('timeout', () => upstream.destroy(new Error('upstream timeout')))
  upstream.on('error', fail)
  req.on('aborted', () => upstream.destroy())
  res.on('close', () => {
    if (!res.writableEnded) upstream.destroy()
  })
  req.pipe(upstream)
}

function isSpaFallbackCandidate(pathname) {
  const ext = path.posix.extname(pathname).toLowerCase()
  return ext === '' || ext === '.html'
}

async function handleRequest(req, res) {
  try {
    const method = req.method || 'GET'
    const rawUrl = req.url || '/'

    let url
    try {
      url = new URL(rawUrl, 'http://localhost')
    } catch {
      sendError(req, res, 400, 'Bad Request')
      return
    }

    let pathname
    try {
      pathname = decodeURIComponent(url.pathname)
    } catch {
      sendError(req, res, 400, 'Bad Request')
      return
    }
    if (pathname.includes('\0')) {
      sendError(req, res, 400, 'Bad Request')
      return
    }

    if (pathname === '/__health') {
      if (method !== 'GET' && method !== 'HEAD') {
        sendError(req, res, 405, 'Method Not Allowed', { Allow: 'GET, HEAD' })
        return
      }
      const body = JSON.stringify({
        ok: true,
        app: 'typewords',
        mode: 'static',
        pid: process.pid,
        uptime: Math.round(process.uptime()),
      })
      res.writeHead(200, {
        'Content-Type': 'application/json; charset=utf-8',
        'Content-Length': Buffer.byteLength(body),
        'Cache-Control': 'no-store',
      })
      res.end(method === 'HEAD' ? undefined : body)
      return
    }

    if (pathname === '/baidu') {
      if (method !== 'GET' && method !== 'POST') {
        sendError(req, res, 405, 'Method Not Allowed', { Allow: 'GET, POST' })
        return
      }
      proxyBaidu(req, res, rawUrl)
      return
    }

    if (method !== 'GET' && method !== 'HEAD') {
      sendError(req, res, 405, 'Method Not Allowed', { Allow: 'GET, HEAD' })
      return
    }

    const hit = await resolveStatic(pathname)
    if (hit) {
      await sendFile(req, res, pathname, hit.file, hit.stat)
      return
    }

    if (isSpaFallbackCandidate(pathname)) {
      const fallback = path.join(outputRoot, '200.html')
      try {
        const stat = await fsp.stat(fallback)
        if (stat.isFile()) {
          await sendFile(req, res, pathname, fallback, stat)
          return
        }
      } catch {}
    }

    sendError(req, res, 404, 'Not Found')
  } catch (error) {
    if (error instanceof HttpError) {
      sendError(req, res, error.status, error.message)
      return
    }
    console.error('[serve] request failed:', error)
    sendError(req, res, 500, 'Internal Server Error')
  }
}

const servers = []
let shuttingDown = false

function closeAll() {
  let remaining = servers.length
  let finished = false
  const finish = () => {
    if (finished) return
    finished = true
    process.exit(0)
  }
  if (remaining === 0) {
    finish()
    return
  }
  for (const server of servers) {
    server.close(() => {
      remaining -= 1
      if (remaining === 0) finish()
    })
    server.closeAllConnections?.()
  }
  setTimeout(finish, 2000).unref()
}

function shutdown(signal) {
  if (shuttingDown) return
  shuttingDown = true
  console.log(`[serve] ${signal} received, shutting down`)
  closeAll()
}

function fatal(message) {
  if (shuttingDown) return
  shuttingDown = true
  console.error(`[serve] ${message}`)
  for (const server of servers) {
    try {
      server.close()
    } catch {}
    server.closeAllConnections?.()
  }
  process.exit(1)
}

function listen(host) {
  return new Promise((resolve, reject) => {
    const server = http.createServer(handleRequest)
    const onError = (error) => {
      server.close()
      reject(error)
    }
    server.once('error', onError)
    server.listen({ host, port }, () => {
      server.removeListener('error', onError)
      server.on('error', (error) => console.error(`[serve] ${host} error:`, error))
      servers.push(server)
      console.log(`[serve] listening on http://${host}:${server.address().port}`)
      resolve(server)
    })
  })
}

async function main() {
  if (!(await fsp.stat(outputRoot).then((stat) => stat.isDirectory(), () => false))) {
    console.error(`[serve] missing build output at ${outputRoot}; run "nuxt generate" first`)
    process.exit(1)
  }

  try {
    await listen('127.0.0.1')
  } catch (error) {
    fatal(`cannot listen on 127.0.0.1:${port} (${error.code || error.message})`)
    return
  }

  try {
    await listen('::1')
  } catch (error) {
    if (error.code === 'EADDRINUSE') {
      fatal(`port ${port} is already in use on ::1`)
      return
    }
    console.warn(`[serve] IPv6 loopback unavailable (${error.code || error.message}); continuing on IPv4`)
  }

  process.on('SIGINT', () => shutdown('SIGINT'))
  process.on('SIGTERM', () => shutdown('SIGTERM'))
}

main().catch((error) => fatal(error?.stack || String(error)))
