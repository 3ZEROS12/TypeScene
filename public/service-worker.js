const CACHE_PREFIX = 'typescene-cache-'
const CACHE_NAME = `${CACHE_PREFIX}v2`

self.addEventListener('install', event => {
  event.waitUntil(self.skipWaiting())
})

self.addEventListener('activate', event => {
  event.waitUntil(
    caches
      .keys()
      .then(keys =>
        Promise.all(
          keys.filter(key => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME).map(key => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  )
})

function isImmutableAsset(pathname) {
  return pathname.includes('/_nuxt/')
}

function isCacheableStatic(pathname) {
  return (
    pathname.includes('/dicts/') ||
    pathname.includes('/list/') ||
    pathname.includes('/imgs/') ||
    pathname.includes('/libs/') ||
    pathname.endsWith('.svg') ||
    pathname.endsWith('.ico') ||
    pathname.endsWith('.webmanifest')
  )
}

async function cacheFirst(request) {
  const cached = await caches.match(request)
  if (cached) return cached
  const response = await fetch(request)
  if (response && response.ok && response.type === 'basic') {
    const cache = await caches.open(CACHE_NAME)
    cache.put(request, response.clone()).catch(() => {})
  }
  return response
}

async function networkFirst(request, isNavigation) {
  try {
    let fetchTarget = request
    if (isNavigation) {
      try {
        fetchTarget = new Request(request, { cache: 'no-cache' })
      } catch {
        fetchTarget = request
      }
    }
    const response = await fetch(fetchTarget)
    if (response && response.ok && response.type === 'basic') {
      const cache = await caches.open(CACHE_NAME)
      cache.put(request, response.clone()).catch(() => {})
    }
    return response
  } catch (err) {
    const cached = await caches.match(request)
    if (cached) return cached
    if (isNavigation) {
      const scope = self.registration ? self.registration.scope : self.location.href
      const spaShell =
        (await caches.match(new URL('200.html', scope).href)) ||
        (await caches.match(new URL('index.html', scope).href))
      if (spaShell) return spaShell
    }
    throw err
  }
}

self.addEventListener('fetch', event => {
  const { request } = event
  if (request.method !== 'GET') return
  if (request.headers.has('range')) return

  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return

  if (isImmutableAsset(url.pathname)) {
    event.respondWith(cacheFirst(request))
    return
  }

  const isNavigation = request.mode === 'navigate'
  if (isNavigation || isCacheableStatic(url.pathname)) {
    event.respondWith(networkFirst(request, isNavigation))
  }
})
