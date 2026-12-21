/* Service worker: the app also works offline. When online it always fetches the latest version. */
const CACHE = "nss-v14";
const FILES = ["./", "index.html", "style.css", "app.js", "vault.js", "match.js", "dishes.js", "sauce.js", "eggs.js", "icons.js", "i18n.js", "vendor/argon2.umd.min.js", "vendor/qrcode.js",
  "manifest.webmanifest", "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png"];

self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting())));

self.addEventListener("activate", (e) => e.waitUntil(
  caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
    return res;
  }).catch(() => caches.match(e.request).then((res) => res || caches.match("./"))));
});
