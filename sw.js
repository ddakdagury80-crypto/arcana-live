/* 아르카나 라이브 서비스 워커 — 상담사·관리자 상단 알림(showNotification)용 최소 스크립트.
   캐시·오프라인 기능은 하지 않고, 알림 클릭 시 열려 있는 앱 창을 앞으로 가져오기만 한다. */
self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => {
      for (const client of list) {
        if (client && typeof client.focus === 'function') {
          return client.focus().catch(() => {});
        }
      }
      if (self.clients && typeof self.clients.openWindow === 'function') {
        return self.clients.openWindow('./');
      }
      return undefined;
    })
  );
});
