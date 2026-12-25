/* 🎙️ 루나봇 전용 홈 화면 추가(PWA)용 최소 서비스 워커.
   캐시·오프라인 기능은 하지 않고, 홈 화면 앱으로 설치될 수 있게 자리만 잡는다.
   (모든 요청은 브라우저가 평소처럼 서버에서 받는다 — 응답을 가로채지 않음) */
self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', () => {
  // 아무것도 가로채지 않는다 (네트워크 그대로).
});
