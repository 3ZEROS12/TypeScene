export default defineNuxtPlugin(nuxtApp => {
  window.onerror = function (msg, url, line, col, err) {
    console.warn('[TypeScene js error]', msg, err)
  }

  window.addEventListener(
    'error',
    e => {
      if (e.target !== window) {
        const target = e.target as HTMLElement | null
        const src = (target as HTMLScriptElement | HTMLImageElement | null)?.src
        if (src) {
          console.warn('[TypeScene resource error]', src)
        }
      }
    },
    true
  )

  nuxtApp.vueApp.config.errorHandler = (err, _instance, info) => {
    console.warn('[TypeScene vue error]', err, info)
  }
})
