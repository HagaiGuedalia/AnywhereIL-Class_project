'use strict';
// The service worker intentionally caches no HTML, API responses, or private data.
// Installation enables the PWA shell; every navigation still requires the server.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
