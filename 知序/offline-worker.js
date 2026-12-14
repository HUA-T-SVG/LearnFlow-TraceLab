// VERSION and FILES are inserted by Vite. Never cache API, uploads or user data.
const prefix = 'learnflow-shell-' + self.registration.scope + '-'
const name = prefix + VERSION
const urls = new Set(FILES.map(file => new URL(file, self.registration.scope).href))
const entry = new URL('index.html', self.registration.scope).href

self.addEventListener('install', event => {
  event.waitUntil(caches.open(name).then(cache => cache.addAll(
    [...urls].map(url => new Request(url, { cache: 'reload' }))
  )))
})
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(prefix) && key !== name) await caches.delete(key)
    }
    await self.clients.claim()
  })())
})
self.addEventListener('fetch', event => {
  const request = event.request
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (request.mode === 'navigate' && (url.pathname === new URL(self.registration.scope).pathname ||
      url.pathname === new URL(entry).pathname)) {
    event.respondWith(fetch(request).catch(() => caches.open(name).then(cache => cache.match(entry))))
  } else if (urls.has(url.href)) {
    // Precache and module requests can have different Origin headers (Vary: Origin).
    // Match the exact build URL used at install, limited to this static allowlist.
    event.respondWith(caches.open(name).then(async cache => await cache.match(url.href) || fetch(request)))
  }
})
