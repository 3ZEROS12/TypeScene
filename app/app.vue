<script setup lang="ts">
import { setTheme, THEME_STORAGE_KEY } from '@/core/hooks/theme.ts'
import { withAppBaseURL } from '@/core/utils/base-url.ts'

const route = useRoute()
const runtimeConfig = useRuntimeConfig()
const siteOrigin = String(runtimeConfig.public.origin || 'http://localhost:5567').replace(/\/$/, '')

if (import.meta.client) {
  try {
    setTheme(localStorage.getItem(THEME_STORAGE_KEY) || 'sage')
  } catch {
    setTheme('sage')
  }
}

const canonicalURL = $computed(() => {
  const effectiveOrigin = import.meta.client ? window.location.origin : siteOrigin
  return new URL(withAppBaseURL(route.path), `${effectiveOrigin}/`).toString()
})

const nonIndexableRoutePrefixes = [
  '/fsrs',
  '/import',
  '/practice-articles',
  '/practice-sentences',
  '/practice-words',
  '/rrweb',
  '/setting',
  '/test',
  '/words-test',
]

const robotsContent = $computed(() => {
  const hostname = import.meta.client ? window.location.hostname : new URL(`${siteOrigin}/`).hostname
  const isDevelopmentHost = ['localhost', '127.0.0.1'].includes(hostname)
  const isFunctionalPage = nonIndexableRoutePrefixes.some(prefix =>
    route.path === prefix || route.path.startsWith(`${prefix}/`)
  )

  return isDevelopmentHost || isFunctionalPage
    ? 'noindex, nofollow, noarchive'
    : 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1'
})

useHead(() => ({
  link: [
    {
      key: 'canonical',
      rel: 'canonical',
      href: canonicalURL,
    },
  ],
  meta: [
    {
      key: 'robots',
      name: 'robots',
      content: robotsContent,
    },
  ],
}))
</script>

<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
</template>
