const CACHE = 'avito-deal-finder-v2'
const APP_ROOT_URL = new URL('./', self.registration.scope)
const APP_ROOT = APP_ROOT_URL.pathname
const appAsset = (path) => new URL(path, APP_ROOT_URL).href
const SHELL = [
  APP_ROOT_URL.href,
  appAsset('manifest.webmanifest'),
  appAsset('icons/icon-192.png'),
  appAsset('icons/icon-512.png'),
]

function appUrl(value) {
  const raw = String(value || '').trim()
  if (!raw || raw === '/') return APP_ROOT_URL.href
  try {
    const target = raw.startsWith(APP_ROOT)
      ? new URL(raw, self.location.origin)
      : new URL(raw.replace(/^\/+/, ''), APP_ROOT_URL)
    if (target.origin !== self.location.origin || !target.pathname.startsWith(APP_ROOT)) return APP_ROOT_URL.href
    return target.href
  } catch {
    return APP_ROOT_URL.href
  }
}

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)))
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))))
  self.clients.claim()
})

self.addEventListener('push', (event) => {
  let data = { title: 'AVITO AI DEAL FINDER', body: 'Появилось новое уведомление', url: APP_ROOT_URL.href }
  try { if (event.data) data = { ...data, ...event.data.json() } } catch { /* empty push */ }
  event.waitUntil(self.registration.showNotification(data.title, {
    body: data.body,
    icon: appAsset('icons/icon-192.png'),
    badge: appAsset('icons/icon-192.png'),
    data: { url: appUrl(data.url) },
    tag: data.url || data.title,
    renotify: true,
  }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const target = appUrl(event.notification.data?.url)
  event.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windows) => {
    for (const client of windows) {
      if (client.url.startsWith(APP_ROOT_URL.href) && 'focus' in client) {
        client.navigate(target)
        return client.focus()
      }
    }
    return clients.openWindow(target)
  }))
})

self.addEventListener('fetch', (event) => {
  const request = event.request
  const url = new URL(request.url)
  const apiPath = new URL('api/', APP_ROOT_URL).pathname
  if (request.method !== 'GET' || url.origin !== self.location.origin ||
      url.pathname.startsWith('/api/') || url.pathname.startsWith(apiPath)) return

  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).then((response) => {
      const copy = response.clone()
      caches.open(CACHE).then((cache) => cache.put(APP_ROOT_URL.href, copy))
      return response
    }).catch(() => caches.match(APP_ROOT_URL.href)))
    return
  }
  event.respondWith(caches.match(request).then((cached) => cached || fetch(request).then((response) => {
    if (response.ok) caches.open(CACHE).then((cache) => cache.put(request, response.clone()))
    return response
  })))
})
