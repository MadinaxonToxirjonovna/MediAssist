/* Minimal service worker — registers so the site is PWA-installable.
 * No precache here; the browser cache + same-origin static files are enough
 * for the MVP. Background push is intentionally not implemented (would need
 * a backend Web Push scheduler). */

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", () => {
  // Pass through.
});
