# 🌙 AI 상담사 루나(로그인 마키 카드 · 로비 방 카드 · 무료 타로 방 · 능청 수다) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_AI상담사_루나_앱로직.py
#
# 확인하는 것
#   · 로그인 화면 상담사 카드 마키에 '루나' 카드(AI 상담사 · 상시 대기 · 무료 · 무료 타로 & 수다 · 실제 상담사 화보 사진 아바타)가
#     항상 보이고, 실제 상담사 카드의 개수·모양(상태 배지 없음)은 그대로인지
#   · 로비 방 목록에 'AI 상담사 루나' 카드가 상담사가 아무도 없어도 항상 보이고,
#     DB rooms(상태·개수)는 건드리지 않으며 0 MC·무료 입장 표시가 되어 있는지
#   · enterLunaRoom 이 DB·코인·서버 호출 없이 전용 방을 열고, 로비/로그아웃/홈 이동 때 화면이 꼬이지 않는지
#   · 1장/3장 카드 뽑기: 기존 78장 덱 데이터·덱 그림(본심 카드/유니버셜/마르세유)·일상어 풀이를 재사용하고
#     카드 한 줄 평 + 종합 조언 + 이어서 물어보기 버튼이 만들어지는지
#   · 자유 수다: 인사·정체·야식·피곤·연애·위로·칭찬·직장·돈·잠·타로·사랑해·모르는 말 등에서
#     딱딱한 오류 문구 없이 능청스럽게 대답하고, 같은 문장을 연달아 반복하지 않는지
#   · 채팅 속 타로 질문('그 사람 속마음 봐 줘')이 실제 카드 뽑기로 이어지고, 같은 질문은 다시 뽑지 않는지
#   · 방 구조(정적): 주제 칩 6개·빠른 수다 칩 4개·입력칸·카드 뽑기 버튼·로비로 버튼이 있고
#     외부 AI API·서버 저장(supabaseClient) 코드가 루나 블록에 없는지

import json, re, quickjs

html = open('/workspace/work/arcana-live/index.html', encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ──────────────────────────────────────────────
var window = globalThis;
function fakeEl() {
  return {
    classList: { add(){}, remove(){}, toggle(){ return false; }, contains(){ return false; } },
    style: { setProperty(){} }, textContent: '', innerHTML: '', value: '', checked: false, dataset: {},
    addEventListener(){}, scrollIntoView(){}, appendChild(){}, focus(){},
    querySelectorAll(){ return []; }
  };
}
var document = {
  getElementById(id){ return trackedEl(id); },
  querySelector(){ return null; },
  querySelectorAll(){ return []; },
  createElement(){ return fakeEl(); },
  head: { appendChild(){} },
  documentElement: null,
  body: fakeEl(),
  addEventListener(){}
};
var _tracked = {};
function trackedEl(id) {
  if (!_tracked[id]) {
    var el = fakeEl();
    var classes = {};
    var attrs = {};
    el.id = id;
    el._classes = classes;
    el._attrs = attrs;
    el._scrolled = 0;
    el.disabled = false;
    el.classList = {
      add: function (c) { classes[c] = true; },
      remove: function () { for (var ci = 0; ci < arguments.length; ci++) delete classes[arguments[ci]]; },
      toggle: function (c, force) {
        if (force === undefined) { if (classes[c]) delete classes[c]; else classes[c] = true; }
        else if (force) classes[c] = true;
        else delete classes[c];
        return !!classes[c];
      },
      contains: function (c) { return !!classes[c]; }
    };
    el.setAttribute = function (k, v) { attrs[k] = String(v); };
    el.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; };
    el.scrollIntoView = function () { el._scrolled++; };
    _tracked[id] = el;
  }
  return _tracked[id];
}
document.documentElement = fakeEl();
var _store = {};
var localStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_store, k) ? _store[k] : null; },
  setItem(k, v){ _store[k] = String(v); },
  removeItem(k){ delete _store[k]; }
};
var _ss = {};
var sessionStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_ss, k) ? _ss[k] : null; },
  setItem(k, v){ _ss[k] = String(v); },
  removeItem(k){ delete _ss[k]; }
};
var structuredClone = function (v) { return JSON.parse(JSON.stringify(v)); };
var setInterval = function () { return 1; };
var clearInterval = function () {};
var pendingTimers = [];
var setTimeout = function (fn) { pendingTimers.push(fn); return pendingTimers.length; };
var clearTimeout = function () {};
var logs = [];
var alert = function (m) { logs.push('alert:' + m); };
var confirm = function (m) { logs.push('confirm:' + m); return true; };
var Blob = function () {};
var URL = { createObjectURL: function () { return 'blob:x'; } };
window.addEventListener = function () {};
window.scrollTo = function () {};
window.matchMedia = function () { return { matches: false }; };
window.navigator = { standalone: false };
window.location = { hash: '', search: '', href: 'https://ddakdagury80-crypto.github.io/arcana-live/', hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/' };
var historyCalls = [];
window.history = { replaceState: function (state, title, url) { historyCalls.push(url); window.location.hash = ''; window.location.search = ''; } };
window.crypto = {
  randomUUID: function () { return '11111111-1111-4111-8111-111111111111'; },
  getRandomValues: function (arr) { for (var i = 0; i < arr.length; i++) arr[i] = 7; return arr; }
};

// ── 서버(수파베이스) 흉내내기 ──────────────────────────────────────────
var fake = {
  calls: [],
  session: null,
  anonSession: null,
  profilesRows: [],
  channel: function () { return { on: function () { return this; }, subscribe: function () { return this; }, send: function () { return Promise.resolve(); } }; },
  removeChannel: function () {},
  from: function (table) {
    var q = {
      _table: table, _op: null,
      select: function () { this._op = 'select'; return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows) { fake.calls.push({ kind: 'upsert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      update: function (patch) { this._op = 'update'; this._patch = patch; return this; },
      delete: function () { this._op = 'delete'; return this; },
      eq: function (col, val) {
        if (this._op === 'update') fake.calls.push({ kind: 'update', table: table, patch: this._patch, col: col, val: val });
        if (this._op === 'delete') fake.calls.push({ kind: 'delete', table: table, col: col, val: val });
        return this;
      },
      then: function (res) {
        var data = [];
        if (this._op === 'select' && table === 'profiles') data = fake.profilesRows || [];
        return Promise.resolve(this._op === 'select' ? { data: data, error: null } : { data: null, error: null }).then(res);
      }
    };
    return q;
  },
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    if (typeof fake.onRpc === 'function') return Promise.resolve(fake.onRpc(name, args));
    return Promise.resolve(fake.rpcResult || { data: null, error: null });
  },
  auth: {
    getSession: function () { fake.calls.push({ kind: 'auth', name: 'getSession' }); return Promise.resolve({ data: { session: fake.session } }); },
    signInAnonymously: function () {
      fake.calls.push({ kind: 'auth', name: 'signInAnonymously' });
      fake.session = fake.anonSession;
      return Promise.resolve({ data: { user: fake.anonSession ? fake.anonSession.user : null, session: fake.anonSession }, error: null });
    },
    signInWithOAuth: function (opts) { fake.calls.push({ kind: 'auth', name: 'signInWithOAuth', opts: opts }); return Promise.resolve({ data: { provider: opts && opts.provider, url: 'https://example.test/authorize' }, error: null }); },
    setSession: function (tokens) { return Promise.resolve({ data: { user: null, session: null }, error: null }); },
    exchangeCodeForSession: function (code) { return Promise.resolve({ data: { session: null }, error: { message: 'not used' } }); },
    signInWithPassword: function () { return Promise.resolve({ data: null, error: { message: 'no' } }); },
    signUp: function () { return Promise.resolve({ data: null, error: { message: 'no' } }); },
    signOut: function () { fake.calls.push({ kind: 'auth', name: 'signOut' }); fake.session = null; return Promise.resolve({}); },
    onAuthStateChange: function () {}
  }
};
window.supabase = { createClient: function () { return fake; } };
var fetch = function () { return Promise.resolve({ ok: true, json: function(){ return Promise.resolve({}); }, text: function(){ return Promise.resolve(''); } }); };
"""

BASE = r"""
function reset() {
  fake.calls.length = 0;
  fake.session = null;
  fake.anonSession = null;
  fake.profilesRows = [];
  fake.rpcResult = null;
  fake.onRpc = null;
  _store = {};
  _ss = {};
  _tracked = {};
  logs.length = 0;
  pendingTimers.length = 0;
  if (typeof app.resetOAuthButtonLocksOnReturn === 'function') {}
  app._lunaRng = null;
  app.lunaState = null;
  app.state.users = [
    { id: 'u-client', name: '건중', email: 'me@example.com', role: 'client', coins: 7, specialty: '', bank: '' },
    { id: 'u-counselor', name: '화람타로', email: 'h@example.com', role: 'counselor', coins: 0, specialty: '종합 타로', bank: '계좌' },
    { id: '00000000-0000-4000-8000-000000000003', name: '하늘빛 내담자', email: 'sky@arcanalave.kr', role: 'client', coins: 0, specialty: '', bank: '', demo: true }
  ];
  app.state.rooms = [];
  app.state.chats = {};
  app.state.currentUser = null;
  app.adminUserId = null;
  app.currentRoomId = null;
  app._authCounselors = [];
  app.toast = function (m) { logs.push('toast:' + m); };
  document.getElementById('lunaRoomView').classList.add('hidden');
  document.getElementById('lobbyView').classList.add('hidden');
  document.getElementById('roomView').classList.add('hidden');
  document.getElementById('authScreen').classList.remove('hidden');
  document.getElementById('lunaReadingResult').classList.add('hidden');
  document.getElementById('lunaReadingResult').innerHTML = '';
  document.getElementById('lunaChatLog').innerHTML = '';
  document.getElementById('lunaQuestionInput').value = '';
  document.getElementById('lunaChatInput').value = '';
  document.getElementById('lunaHeroAvatar').innerHTML = '';
}
function room(id, host, hostId, extra) {
  return Object.assign({ id: id, title: host + ' 상담방', hostName: host, hostId: hostId || ('h-' + id), category: '종합 타로', price: 50, uprightOnly: false, status: 'waiting', statusAt: '', cardArt: '', bgImage: '', bgStyle: '#fff' }, extra || {});
}
function allCalls() { return fake.calls.slice(); }
function gridHtml() { return document.getElementById('roomListGrid').innerHTML; }
function galleryHtml() { return document.getElementById('authCounselorGallery').innerHTML; }
function lunaAnswers() { return app.lunaState.messages.filter(function (m) { return m.who === 'luna'; }).map(function (m) { return m.text; }); }
function lastLunaAnswer() { var a = lunaAnswers(); return a.length ? a[a.length - 1] : ''; }
function poolHas(pool, text) { return (pool || []).some(function (t) { return String(t).replace(/\{name\}/g, '건중') === text; }); }
app.toast = function (m) { logs.push('toast:' + m); };
"""

SCENARIOS = {
    "로그인 마키: 상담사 카드 줄 맨 앞에 항상 루나 카드가 보인다": r"""
reset();
var rooms = [
  room('r1', '유진', 'u1', { cardArt: '', status: 'waiting' }),
  room('r2', '화람타로', 'u2', { status: 'away' }),
  room('r3', '포레스트 티로', 'u3', { status: 'counseling' })
];
app.renderAuthShowcase(rooms, []);
var html = galleryHtml();
globalThis.__res = {
  hasLunaCard: html.indexOf('auth-luna-card') !== -1,
  hasAiBadge: html.indexOf('AI 상담사') !== -1,
  hasAlwaysBadge: html.indexOf('상시 대기') !== -1,
  hasFreeBadge: html.indexOf('>무료<') !== -1,
  lunaName: html.indexOf('auth-luna-name">루나<') !== -1,
  subLabel: html.indexOf('무료 타로 &amp; 수다') !== -1,
  hasPhoto: html.indexOf('auth-luna-art') !== -1 && html.indexOf('assets/luna-tarot-loop.webp') !== -1 && html.indexOf('<svg') === -1,
  lunaAnimatedWebp: html.indexOf('auth-luna-media') !== -1 && (function () {
    var at = html.indexOf('auth-luna-card');
    var end = html.indexOf('auth-counselor-card', at);
    var seg = at >= 0 ? html.slice(at, end >= 0 ? end : at + 1200) : '';
    return seg.indexOf('auth-luna-media') !== -1 && seg.indexOf('assets/luna-tarot-loop.webp') !== -1 && seg.indexOf('<video') === -1;
  })(),
  lunaImgAliveCss: html_full.indexOf('#authScreen .auth-luna-card .auth-luna-media') !== -1 && html_full.indexOf('animation: lunaGentleAlive 4.6s ease-in-out infinite') !== -1,
  aria: html.indexOf('AI 상담사 루나') !== -1,
  counselorCards: html.split('auth-counselor-card').length - 1,
  lunaFirst: html.indexOf('auth-luna-card') < html.indexOf('auth-counselor-card'),
  noStatusWords: html.indexOf('부재중') === -1 && html.indexOf('상담 중') === -1 && html.indexOf('대기중') === -1,
  hasCounselorNames: html.indexOf('유진') !== -1 && html.indexOf('화람타로') !== -1 && html.indexOf('포레스트 티로') !== -1,
  noRpc: allCalls().length === 0
};
""",
    "로그인 마키: 상담사가 한 명도 없어도 루나 카드 한 장이 보인다": r"""
reset();
app.renderAuthShowcase([], []);
var html = galleryHtml();
globalThis.__res = {
  hasLuna: html.indexOf('auth-luna-card') !== -1,
  noEmptyPlaceholder: html.indexOf('card-back-a.jpg') === -1,
  hasBadges: html.indexOf('AI 상담사') !== -1 && html.indexOf('상시 대기') !== -1 && html.indexOf('무료') !== -1,
  singleClass: document.getElementById('authCounselorGallery').classList.contains('is-single'),
  noCounselorCard: html.indexOf('auth-counselor-card') === -1
};
""",
    "로비: 상담사 방이 없어도 AI 상담사 루나 카드가 항상 맨 앞에 보인다": r"""
reset();
app.state.currentUser = 'u-client';
app.state.rooms = [];
app.renderLobby();
var html = gridHtml();
var before = app.state.rooms.length;
var htmlAfter;
globalThis.__res = {
  hasLunaCard: html.indexOf('luna-lobby-card') !== -1,
  hasTitle: html.indexOf('AI 상담사 루나') !== -1,
  hasPills: html.indexOf('AI 상담사') !== -1 && html.indexOf('상시 대기') !== -1 && html.indexOf('>무료<') !== -1 && html.indexOf('0 MC') !== -1,
  hasEnterBtn: html.indexOf('app.enterLunaRoom()') !== -1,
  hasFullBleedVideo: html.indexOf('luna-lobby-media') !== -1 && /<video[^>]*autoplay[^>]*loop[^>]*muted[^>]*playsinline[^>]*preload="auto"[^>]*poster="assets\/luna-tarot-portrait\.jpg/.test(html) && html.indexOf('assets/luna-tarot-loop.mp4') !== -1,
  hasFallbackWebp: html.indexOf('luna-lobby-fallback') !== -1 && html.indexOf('data-src="assets/luna-tarot-loop.webp') !== -1,
  hasShade: html.indexOf('luna-lobby-shade') !== -1,
  hasCopy: html.indexOf('무료 타로 &amp; 능청스러운 수다 · 사람 상담사가 아닌 AI예요') !== -1,
  noOldAvatar: html.indexOf('luna-lobby-avatar') === -1,
  hasEmptyNotice: html.indexOf('AI 상담사 루나가 항상 기다리고 있어요') !== -1,
  roomsUntouched: before === 0 && app.state.rooms.length === 0,
  hasRoomDataId: html.indexOf('data-room-id="ai-luna-room"') !== -1,
  noFakeRoomInState: !(app.state.rooms || []).some(function (r) { return r && r.id === 'ai-luna-room'; })
};
""",
    "로비: 실제 상담방 카드들과 함께 보이고 방 개수·카드 일러스트 계산은 그대로다": r"""
reset();
app.state.currentUser = 'u-client';
var art = 'data:image/png;base64,AAAA';
app.state.rooms = [
  room('r1', '유진', 'u1', { title: '유진의 연애 리딩', cardArt: art, status: 'waiting' }),
  room('r2', '화람타로', 'u2', { title: '화람 종합 타로', status: 'away' })
];
app.renderLobby();
var html = gridHtml();
globalThis.__res = {
  hasLuna: html.indexOf('luna-lobby-card') !== -1,
  hasRooms: html.indexOf('유진의 연애 리딩') !== -1 && html.indexOf('화람 종합 타로') !== -1,
  artCards: html.split('card-art-card').length - 1,
  lunaFirst: html.indexOf('luna-lobby-card') < html.indexOf('유진의 연애 리딩'),
  badge: document.getElementById('roomCountBadge').textContent,
  noBackdropInline: html.indexOf('backdrop-filter') === -1,
  lunaHasVideo: html.indexOf('luna-lobby-media') !== -1 && html.indexOf('<video') !== -1,
  lunaNotCardArtCard: (function () {
    var at = html.indexOf('luna-lobby-card');
    return at !== -1 && html.slice(at, at + 200).indexOf('card-art-card') === -1;
  })()
};
""",
    "무료 입장: enterLunaRoom 은 DB·코인·서버 호출 없이 전용 방을 열고 인사한다": r"""
reset();
app.state.currentUser = 'u-client';
app.state.rooms = [room('r1', '유진', 'u1')];
app.renderLobby();
var coinsBefore = app.state.users[0].coins;
var roomsBefore = app.state.rooms.length;
var callsBefore = allCalls().length;
app.enterLunaRoom();
var view = document.getElementById('lunaRoomView');
globalThis.__res = {
  viewShown: !view.classList.contains('hidden'),
  lobbyHidden: document.getElementById('lobbyView').classList.contains('hidden'),
  authHidden: document.getElementById('authScreen').classList.contains('hidden'),
  roomHidden: document.getElementById('roomView').classList.contains('hidden'),
  heroVideo: (function () {
    var at = html_full.indexOf('id="lunaHeroAvatar"');
    var seg = at >= 0 ? html_full.slice(at, at + 900) : '';
    return /<video[^>]*autoplay[^>]*loop[^>]*muted[^>]*playsinline[^>]*preload="auto"[^>]*poster="assets\/luna-tarot-portrait\.jpg/.test(seg) && seg.indexOf('assets/luna-tarot-loop.mp4') !== -1;
  })(),
  heroFallbackImg: (function () {
    var at = html_full.indexOf('id="lunaHeroAvatar"');
    var seg = at >= 0 ? html_full.slice(at, at + 900) : '';
    return seg.indexOf('luna-hero-media') !== -1 && seg.indexOf('luna-hero-fallback') !== -1 && seg.indexOf('assets/luna-tarot-loop.webp') !== -1;
  })(),
  chatAvatarPhoto: document.getElementById('lunaChatLog').innerHTML.indexOf('luna-avatar-img') !== -1 && document.getElementById('lunaChatLog').innerHTML.indexOf('assets/luna-tarot-portrait.jpg') !== -1,
  greeting: lunaAnswers().length === 1 && lunaAnswers()[0].indexOf('건중') !== -1 && lunaAnswers()[0].indexOf('AI 상담사 루나') !== -1,
  chatHtml: document.getElementById('lunaChatLog').innerHTML.indexOf('luna-bubble--luna') !== -1,
  noCalls: allCalls().length === callsBefore,
  coinsSame: app.state.users[0].coins === coinsBefore && coinsBefore === 7,
  roomsSame: app.state.rooms.length === roomsBefore,
  noCoinText: String(view.innerHTML || '').length >= 0,
  readingHidden: document.getElementById('lunaReadingResult').classList.contains('hidden')
};
""",
    "히어로 영상 재생 보강: 자동재생이 막히면 애니메이션 WebP 로 바꾸고 속성을 강제한다": r"""
reset();
var fakeVideo = {
  muted: false, defaultMuted: false, playsInline: false, preload: 'metadata', paused: true, ended: false,
  readyState: 1, networkState: 2, currentTime: 0, error: null,
  attrs: {}, listeners: {},
  setAttribute: function (k, v) { this.attrs[k] = v; },
  addEventListener: function (k, fn) { this.listeners[k] = fn; },
  play: function () { return Promise.reject(new Error('NotAllowedError')); },
  pause: function () { this.paused = true; }
};
var origQS = document.querySelector;
document.querySelector = function (sel) { return sel === '#lunaHeroAvatar video' ? fakeVideo : null; };
document.getElementById('lunaHeroFallbackImg').setAttribute('data-src', 'assets/luna-tarot-loop.webp?v=20261231a');
document.getElementById('lunaHeroFallbackImg').setAttribute('src', '');
document.getElementById('lunaHeroAvatar').classList.remove('is-webp');
app._lunaHeroRetryBound = false;
app.state.currentUser = 'u-client';
app.enterLunaRoom();
var wrap = document.getElementById('lunaHeroAvatar');
globalThis.__done = false;
Promise.resolve().then(function () { return null; }).then(function () {
  var img = document.getElementById('lunaHeroFallbackImg');
  document.querySelector = origQS;
  globalThis.__res = {
    isWebp: wrap.classList.contains('is-webp'),
    imgSrc: img.getAttribute('src'),
    forcedMuted: fakeVideo.muted === true && fakeVideo.defaultMuted === true && fakeVideo.playsInline === true,
    attrMuted: fakeVideo.attrs.muted === '',
    attrInline: fakeVideo.attrs.playsinline === '',
    attrWebkit: fakeVideo.attrs['webkit-playsinline'] === '',
    preload: fakeVideo.preload,
    retryBound: app._lunaHeroRetryBound === true,
    canplayBound: typeof fakeVideo.listeners.canplay === 'function',
    playingBound: typeof fakeVideo.listeners.playing === 'function'
  };
  globalThis.__done = true;
});
""",
    "로비 루나 카드 영상 보강: 자동재생이 막히면 애니메이션 WebP 로 바꾸고 속성을 강제한다": r"""
reset();
var fakeCard = {
  classList: (function () { var c = {}; return { add: function (k) { c[k] = true; }, remove: function (k) { delete c[k]; }, contains: function (k) { return !!c[k]; } }; })(),
  isConnected: true,
  _lunaLobbyRetry: null,
  video: null, img: null,
  querySelector: function (sel) { return sel === 'video' ? this.video : (sel === '.luna-lobby-fallback' ? this.img : null); }
};
var fakeVideo = {
  muted: false, defaultMuted: false, playsInline: false, preload: 'metadata', paused: true, ended: false,
  readyState: 1, networkState: 2, currentTime: 0, error: null,
  attrs: {}, listeners: {},
  setAttribute: function (k, v) { this.attrs[k] = v; },
  addEventListener: function (k, fn) { this.listeners[k] = fn; },
  play: function () { return Promise.reject(new Error('NotAllowedError')); },
  pause: function () { this.paused = true; }
};
var fakeImg = {
  attrs: {},
  getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
  setAttribute: function (k, v) { this.attrs[k] = v; }
};
fakeImg.attrs['data-src'] = 'assets/luna-tarot-loop.webp?v=20261231a';
fakeImg.attrs['src'] = '';
fakeCard.video = fakeVideo; fakeCard.img = fakeImg;
var origQS = document.querySelector;
document.querySelector = function (sel) { return sel === '#roomListGrid .luna-lobby-card' ? fakeCard : null; };
app._lunaLobbyRetryBound = false;
app._lunaLobbyAliveTimer = null;
app.startLunaLobbyVideo();
globalThis.__done = false;
Promise.resolve().then(function () { return null; }).then(function () {
  document.querySelector = origQS;
  globalThis.__res = {
    isWebp: fakeCard.classList.contains('is-webp'),
    imgSrc: fakeImg.attrs.src,
    forcedMuted: fakeVideo.muted === true && fakeVideo.defaultMuted === true && fakeVideo.playsInline === true,
    attrMuted: fakeVideo.attrs.muted === '',
    attrInline: fakeVideo.attrs.playsinline === '',
    attrWebkit: fakeVideo.attrs['webkit-playsinline'] === '',
    preload: fakeVideo.preload,
    retryBound: app._lunaLobbyRetryBound === true,
    canplayBound: typeof fakeVideo.listeners.canplay === 'function',
    playingBound: typeof fakeVideo.listeners.playing === 'function',
    retryFn: typeof fakeCard._lunaLobbyRetry === 'function'
  };
  globalThis.__done = true;
});
""",
    "로비 루나 카드 영상 보강: 1.3초 뒤에도 재생되지 않으면 WebP 로 바꾼다": r"""
reset();
var fakeCard = {
  classList: (function () { var c = {}; return { add: function (k) { c[k] = true; }, remove: function (k) { delete c[k]; }, contains: function (k) { return !!c[k]; } }; })(),
  isConnected: true, _lunaLobbyRetry: null, video: null, img: null,
  querySelector: function (sel) { return sel === 'video' ? this.video : (sel === '.luna-lobby-fallback' ? this.img : null); }
};
var fakeVideo = {
  muted: false, defaultMuted: false, playsInline: false, preload: 'auto', paused: true, ended: false,
  readyState: 1, networkState: 2, currentTime: 0, error: null, attrs: {}, listeners: {},
  setAttribute: function (k, v) { this.attrs[k] = v; },
  addEventListener: function (k, fn) { this.listeners[k] = fn; },
  play: function () { return Promise.resolve(); },
  pause: function () { this.paused = true; }
};
var fakeImg = {
  attrs: { 'data-src': 'assets/luna-tarot-loop.webp?v=20261231a', 'src': '' },
  getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
  setAttribute: function (k, v) { this.attrs[k] = v; }
};
fakeCard.video = fakeVideo; fakeCard.img = fakeImg;
var origQS = document.querySelector;
document.querySelector = function (sel) { return sel === '#roomListGrid .luna-lobby-card' ? fakeCard : null; };
app._lunaLobbyRetryBound = false;
app._lunaLobbyAliveTimer = null;
app.startLunaLobbyVideo();
var timers = pendingTimers.slice();
for (var i = 0; i < timers.length; i++) { try { timers[i](); } catch (e) {} }
document.querySelector = origQS;
globalThis.__res = {
  isWebp: fakeCard.classList.contains('is-webp'),
  imgSrc: fakeImg.attrs.src,
  paused: fakeVideo.paused,
  timerCount: timers.length
};
""",
    "무료 입장: 로그인 전에는 들어올 수 없고 안내만 뜬다": r"""
reset();
app.enterLunaRoom();
globalThis.__res = {
  viewHidden: document.getElementById('lunaRoomView').classList.contains('hidden'),
  toast: logs.filter(function (m) { return m.indexOf('toast:') === 0; })[0] || '',
  noState: !app.lunaState
};
""",
    "1장 리딩: 주제 칩 → 질문 자동 입력 → 카드 1장 + 한 줄 평 + 종합 조언": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
app.selectLunaTopic('love');
var qVal = document.getElementById('lunaQuestionInput').value;
var reading = app.handleLunaDraw({ preventDefault: function(){} });
var html = document.getElementById('lunaReadingResult').innerHTML;
var c = reading.cards[0];
globalThis.__res = {
  topic: app.lunaState.topic,
  qVal: qVal,
  cards: reading.cards.length,
  spread: reading.spread,
  question: reading.question,
  lunaKey: reading.lunaKey,
  topicLabel: reading.topicLabel,
  deck: reading.deck,
  cardId: c.cardId,
  cardIdOk: /^(maj-\d+|min-(wands|cups|swords|pentacles)-\d{2})$/.test(c.cardId),
  name: c.name,
  lineHasName: c.line.indexOf(c.name) !== -1,
  lineHasShort: c.line.indexOf(c.short) !== -1,
  lineLong: c.line.length > 30,
  headline: reading.summary.headline,
  flow: reading.summary.flow,
  advice: reading.summary.advice,
  closing: reading.summary.closing,
  htmlHasSummary: html.indexOf('루나의 종합 조언') !== -1,
  htmlHasLine: html.indexOf('luna-line-text') !== -1,
  htmlHasContinue: html.indexOf('app.lunaContinueFromReading()') !== -1,
  htmlHasNew: html.indexOf('app.newLunaReading()') !== -1,
  htmlHasFree: html.indexOf('무료 0 MC') !== -1,
  htmlHasImg: html.indexOf('assets/decameron/') !== -1,
  htmlHasPinkBorder: html.indexOf('luna-card-frame') !== -1,
  shown: !document.getElementById('lunaReadingResult').classList.contains('hidden'),
  noServer: allCalls().length === 0,
  coinsSame: app.state.users[0].coins === 7
};
""",
    "3장 리딩·덱 전환: 카드 3장이 겹치지 않고, 덱 그림(유니버셜↔본심 카드)이 바뀐다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
app.setLunaSpread(3);
app.setLunaDeck('universal');
document.getElementById('lunaQuestionInput').value = '그 사람과 다시 만날 수 있을까?';
var reading = app.handleLunaDraw({ preventDefault: function(){} });
var htmlU = document.getElementById('lunaReadingResult').innerHTML;
var deckAtDraw = reading.deck;
var ids = reading.cards.map(function (c) { return c.cardId; });
var unique = ids.filter(function (v, i) { return ids.indexOf(v) === i; }).length;
app.setLunaDeck('decameron');
var htmlD = document.getElementById('lunaReadingResult').innerHTML;
globalThis.__res = {
  cards: reading.cards.length,
  uniqueCards: unique,
  positions: reading.cards.map(function (c) { return c.posLabel; }).join(','),
  topicLabel: reading.topicLabel,
  lunaKey: reading.lunaKey,
  deckUniversal: deckAtDraw,
  universalImgs: htmlU.indexOf('commons.wikimedia.org') !== -1,
  hasThreeCols: htmlU.indexOf('is-count-3') !== -1,
  verdict: reading.summary.verdict,
  headline: reading.summary.headline,
  flow: reading.summary.flow,
  advice: reading.summary.advice,
  deckNow: app.lunaState.deck,
  readingDeckNow: reading.deck,
  decameronImgs: htmlD.indexOf('assets/decameron/') !== -1,
  universalGone: htmlD.indexOf('commons.wikimedia.org') === -1,
  eachHasLine: reading.cards.every(function (c) { return c.line && c.line.indexOf(c.name) !== -1; }),
  noServer: allCalls().length === 0
};
""",
    "타로 질문: '금전' 주제 + 3장 + 역방향 카드가 섞여도 조언·마무리가 나온다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
app.setLunaSpread(3);
app.selectLunaTopic('money');
var reading = app.handleLunaDraw({ preventDefault: function(){} });
var revCards = reading.cards.filter(function (c) { return c.isReversed; });
var revWordingOk = revCards.every(function (c) { return /(거꾸로|역방향|갸웃|뒤집혀)/.test(c.line); });
globalThis.__res = {
  lunaKey: reading.lunaKey,
  topicLabel: reading.topicLabel,
  cards: reading.cards.length,
  allLines: reading.cards.every(function (c) { return c.line.length > 30 && c.short && c.short.length > 0; }),
  reversedOrUpright: reading.cards.every(function (c) { return typeof c.isReversed === 'boolean'; }),
  revWordingOk: revWordingOk,
  revCount: revCards.length,
  hasAdvice: !!reading.summary.advice,
  hasClosing: reading.summary.closing.indexOf('루나는 언제든') !== -1 || reading.summary.closing.length > 20,
  hasMoneyTopic: reading.summary.headline.length > 10
};
""",
    "능청 수다: 빠른 칩 4개와 주요 의도가 딱딱한 오류 없이 받아쳐진다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
(async function () {
  var chips = ['오늘 좀 지쳤어', '야식 뭐 먹지', '나 좀 칭찬해 줘'];
  var chipOut = [];
  for (var i = 0; i < chips.length; i++) {
    await app.lunaQuickChat(chips[i]);
    chipOut.push(lastLunaAnswer());
  }
  var probes = ['안녕', '너 누구야', '심심해', '오늘 너무 힘들어', '사랑해', '직장에서 힘들었어', '돈이 없다', '잠이 안 와', '나 위로해 줘', 'ㅁㄴㅇㄹ', '오늘 날씨 어때', '농담 하나 해 줘', '고마워', '잘 가'];
  var out = {};
  for (var j = 0; j < probes.length; j++) {
    await app.lunaReceiveChat(probes[j]);
    out[probes[j]] = lastLunaAnswer();
  }
  var all = lunaAnswers().slice(1);
  globalThis.__res = {
    chipOut: chipOut,
    out: out,
    allAnswered: all.every(function (t) { return t && t.length > 10; }),
    noErrorPhrase: all.every(function (t) { return t.indexOf('이해하지 못') === -1 && t.indexOf('알 수 없') === -1; }),
    tiredMentions: /(지쳤|고생|퇴근|피곤|야근|수고|쉬어)/.test(chipOut[0]),
    hungryMentions: /(야식|배고|라면|떡볶이|치킨|피자|메뉴)/.test(chipOut[1]),
    complimentMentions: /(칭찬|당신|센스|멋|별|만 점)/.test(chipOut[2]),
    identityMentionsAI: (out['너 누구야'] || '').indexOf('AI') !== -1,
    loveYouMentions: /(좋아|사랑|고백|콧등|보고)/.test(out['사랑해'] || ''),
    workMentions: /(직장|회사|상사|일이|이직|카드|억울)/.test(out['직장에서 힘들었어'] || ''),
    moneyMentions: /(돈|금전|지출|카드|월급)/.test(out['돈이 없다'] || ''),
    sleepMentions: /(잠|밤|새벽|눈|자야|푹 자기)/.test(out['잠이 안 와'] || ''),
    comfortMentions: /(속상|우산|화|울|힘들|편들|괜찮)/.test(out['나 위로해 줘'] || ''),
    unknownCheeky: /(다시|설명|말해|들려|수정구슬|다시 한 번|흥미|귀)/.test(out['ㅁㄴㅇㄹ'] || ''),
    greetOk: /(안녕|반가|어서|오셨)/.test(out['안녕'] || ''),
    boredOk: /(심심|지루|카드|수정구슬|뽑|괴롭|취미|할 일)/.test(out['심심해'] || ''),
    thanksOk: /(천만|별말|고맙|저장)/.test(out['고마워'] || ''),
    byeOk: /(잘 가|안녕히|또 오|기다)/.test(out['잘 가'] || ''),
    noDrawFromPlainChat: app.lunaState.reading === null,
    chatHasBubbles: document.getElementById('lunaChatLog').innerHTML.indexOf('luna-bubble--user') !== -1
  };
  globalThis.__done = true;
})();
""",
    "능청 수다: 같은 말을 여러 번 해도 같은 대답이 연달아 반복되지 않는다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
(async function () {
  var same = [];
  for (var i = 0; i < 10; i++) { await app.lunaQuickChat('야식 뭐 먹지'); same.push(lastLunaAnswer()); }
  var unknown = [];
  for (var j = 0; j < 12; j++) { await app.lunaReceiveChat('우주선을 타고 싶어 ' + j); unknown.push(lastLunaAnswer()); }
  var consecutiveRepeat = 0;
  for (var k = 1; k < same.length; k++) { if (same[k] === same[k - 1]) consecutiveRepeat++; }
  var unknownRepeat = 0;
  for (var m = 1; m < unknown.length; m++) { if (unknown[m] === unknown[m - 1]) unknownRepeat++; }
  globalThis.__res = {
    distinctSame: same.filter(function (v, idx) { return same.indexOf(v) === idx; }).length,
    consecutiveRepeat: consecutiveRepeat,
    distinctUnknown: unknown.filter(function (v, idx) { return unknown.indexOf(v) === idx; }).length,
    unknownRepeat: unknownRepeat,
    everyNonEmpty: same.concat(unknown).every(function (t) { return t.length > 10; })
  };
  globalThis.__done = true;
})();
""",
    "채팅 속 타로 질문: '그 사람 속마음 봐 줘' → 카드 1장 자동 리딩 + 같은 질문은 다시 뽑지 않는다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
app.lunaQuickChat('그 사람 속마음 봐 줘');
var r1 = app.lunaState.reading;
var seq1 = app.lunaState.readingSeq;
var html1 = document.getElementById('lunaReadingResult').innerHTML;
var inputQ = document.getElementById('lunaQuestionInput').value;
app.lunaQuickChat('그 사람 속마음 봐 줘');
var seq2 = app.lunaState.readingSeq;
globalThis.__res = {
  readingMade: !!r1,
  cards: r1 ? r1.cards.length : 0,
  question: r1 ? r1.question : '',
  topicLabel: r1 ? r1.topicLabel : '',
  lunaKey: r1 ? r1.lunaKey : '',
  seq1: seq1,
  seq2: seq2,
  noRedraw: seq1 === 1 && seq2 === 1,
  inputSynced: inputQ === '그 사람 속마음 봐 줘',
  replyMentionsCard: /(카드|뽑|펼쳐|두구두구)/.test(lastLunaAnswer()),
  secondReplyMentionsAlready: /(이미|펴|방금|같은 질문)/.test(lastLunaAnswer()),
  resultShown: html1.indexOf('루나의 종합 조언') !== -1,
  shown: !document.getElementById('lunaReadingResult').classList.contains('hidden')
};
""",
    "이어 묻기: '이어서 물어보기' 후 '그 카드 더 쉽게 설명해 줘'가 방금 카드로 답한다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
app.selectLunaTopic('work');
app.handleLunaDraw({ preventDefault: function(){} });
var r = app.lunaState.reading;
var countBefore = app.lunaState.messages.length;
app.lunaContinueFromReading();
var countAfter = app.lunaState.messages.length;
globalThis.__done = false;
app.lunaReceiveChat('그 카드 더 쉽게 설명해 줘').then(function () {
  var ans = lastLunaAnswer();
  globalThis.__res = {
    continueAdded: countAfter > countBefore,
    mentionsCardName: ans.indexOf(r.cards[0].name) !== -1,
    mentionsShort: ans.indexOf(r.cards[0].short) !== -1,
    mentionsHeadline: ans.indexOf(r.summary.headline) !== -1,
    sameReading: app.lunaState.readingSeq === 1,
    noError: ans.indexOf('이해하지 못') === -1
  };
  globalThis.__done = true;
});
""",
    "이어 묻기: 카드가 없을 때 '이 카드 무슨 뜻이야'는 타로 안내로 받아친다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
app.lunaReceiveChat('이 카드 무슨 뜻이야').then(function () {
  globalThis.__res = { ans: lastLunaAnswer(), noError: lastLunaAnswer().indexOf('이해하지 못') === -1 };
  globalThis.__done = true;
});
""",
    "새로 카드 뽑기·로비로·홈 이동: 화면 전환이 꼬이지 않는다": r"""
reset();
app.state.currentUser = 'u-client';
app.state.rooms = [room('r1', '유진', 'u1')];
app.enterLunaRoom();
app.selectLunaTopic('today');
app.handleLunaDraw({ preventDefault: function(){} });
var had = !!app.lunaState.reading;
app.newLunaReading();
var cleared = app.lunaState.reading === null && document.getElementById('lunaReadingResult').classList.contains('hidden');
app.exitLunaRoom();
var afterExit = {
  lunaHidden: document.getElementById('lunaRoomView').classList.contains('hidden'),
  lobbyShown: !document.getElementById('lobbyView').classList.contains('hidden'),
  lobbyHasLunaCard: gridHtml().indexOf('luna-lobby-card') !== -1,
  chatKept: app.lunaState.messages.length >= 1
};
app.enterLunaRoom();
globalThis.__done = false;
app.goHome().then(function () {
  globalThis.__res = {
    had: had,
    cleared: cleared,
    afterExit: afterExit,
    goHomeExited: document.getElementById('lunaRoomView').classList.contains('hidden') && !document.getElementById('lobbyView').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "로그아웃: 루나 방을 열어 둔 채 로그아웃해도 방 화면이 남지 않는다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
app.logout().then(function () {
  globalThis.__res = {
    lunaHidden: document.getElementById('lunaRoomView').classList.contains('hidden'),
    authShown: !document.getElementById('authScreen').classList.contains('hidden'),
    galleryHasLuna: galleryHtml().indexOf('auth-luna-card') !== -1
  };
  globalThis.__done = true;
});
""",
    "정적 점검: 방 구조·칩·안내 문구·900줄 대사·무료 AI 연동(키 노출 없음)": r"""
reset();
var viewStart = html_room_html.indexOf('id="lunaRoomView"');
var viewEnd = html_room_html.indexOf('</section>', viewStart);
var roomHtml = viewStart >= 0 ? html_room_html.slice(viewStart, viewEnd) : '';
var mStart = html_full.indexOf('lunaEnsureState() {');
var mEnd = html_full.indexOf('async init() {', mStart);
var lunaBlock = mStart >= 0 ? html_full.slice(mStart, mEnd) : '';
globalThis.__res = {
  roomHtmlLen: roomHtml.length,
  hasTopicChips: (roomHtml.match(/data-luna-topic=/g) || []).length,
  hasSpreadBtns: (roomHtml.match(/data-luna-spread=/g) || []).length,
  hasDeckBtns: (roomHtml.match(/data-luna-deck=/g) || []).length,
  hasQuickChips: ['오늘 좀 지쳤어', '야식 뭐 먹지', '그 사람 속마음 봐 줘', '나 좀 칭찬해 줘'].every(function (t) { return html_full.indexOf(t) !== -1; }),
  hasChatInput: html_full.indexOf('id="lunaChatInput"') !== -1 && html_full.indexOf('app.handleLunaChatSend(event)') !== -1,
  hasDrawForm: html_full.indexOf('id="lunaQuestionForm"') !== -1 && html_full.indexOf('app.handleLunaDraw(event)') !== -1,
  hasNewBtn: html_full.indexOf('app.newLunaReading()') !== -1,
  hasLobbyBtns: html_full.indexOf('app.exitLunaRoom()') !== -1,
  hasBadges: roomHtml.indexOf('AI 상담사') !== -1 && roomHtml.indexOf('상시 대기') !== -1 && roomHtml.indexOf('>무료<') !== -1 && roomHtml.indexOf('0 MC') !== -1,
  hasAiNotice: roomHtml.indexOf('사람 상담사가 아닌') !== -1 && roomHtml.indexOf('저장되지 않아요') !== -1,
  hasAurora: roomHtml.indexOf('luna-aurora') !== -1 && roomHtml.indexOf('luna-stars') !== -1,
  hasLunaShell: roomHtml.indexOf('luna-shell') !== -1,
  lunaBlockLen: lunaBlock.length,
  noSupabaseInLuna: lunaBlock.indexOf('supabaseClient') === -1 && lunaBlock.indexOf('.from(') === -1 && lunaBlock.indexOf('.rpc(') === -1,
  usesLunaChatFn: lunaBlock.indexOf('/functions/v1/luna-chat') !== -1 && lunaBlock.indexOf('lunaCallAi(payload)') !== -1 && lunaBlock.indexOf("method: 'POST'") !== -1,
  noXhrInLuna: lunaBlock.indexOf('XMLHttpRequest') === -1,
  noLocalStorageInLuna: lunaBlock.indexOf('localStorage') === -1,
  noAiKeyInHtml: !/gemini|generativelanguage|AIza/i.test(html_full),
  noExternalAiSdk: !/openai|anthropic|chatgpt|claude\.ai/i.test(lunaBlock),
  footerNoticeNew: html_full.indexOf('AI 상담사 루나 · 무료 AI로 답하고, 한도·오류 시 기본 대사로 전환돼요') !== -1,
  footerNoticeOldGone: html_full.indexOf('외부 AI 서버 없이 브라우저에서만 동작해요') === -1,
  privacyExternalAi: html_priv.indexOf('외부 AI 처리') !== -1 && html_priv.indexOf('AI 상담사 \'루나\'의 대화 응답을 생성할 때') !== -1,
  pendingConst: html_full.indexOf("const LUNA_AI_PENDING_TEXT = '루나가 생각하고 있어요…';") !== -1 && html_full.indexOf('const LUNA_AI_TIMEOUT_MS = 8000;') !== -1 && html_full.indexOf('const LUNA_AI_HISTORY_TURNS = 10;') !== -1,
  pendingClassCss: html_full.indexOf('.luna-bubble--pending {') !== -1 && html_full.indexOf('luna-msg--pending') !== -1,
  poolOrder: Object.keys(LUNA_CHAT_POOLS).join(','),
  poolSizes: Object.keys(LUNA_CHAT_POOLS).reduce(function (acc, k) { acc[k] = LUNA_CHAT_POOLS[k].length; return acc; }, {}),
  poolTotal: Object.keys(LUNA_CHAT_POOLS).reduce(function (s, k) { return s + LUNA_CHAT_POOLS[k].length; }, 0),
  poolUnique: (function () { var seen = {}; var dup = 0; var short = 0; Object.keys(LUNA_CHAT_POOLS).forEach(function (k) { LUNA_CHAT_POOLS[k].forEach(function (line) { if (seen[line]) dup++; seen[line] = 1; if (typeof line !== 'string' || line.length <= 10) short++; if (/\{[^}]*\}/.test(line.replace(/\{name\}/g, ''))) short++; }); }); return dup === 0 && short === 0; })(),
  noErrorPhrase: html_full.indexOf('이해하지 못했습니다') === -1,
  lunaConstsExist: html_full.indexOf('const LUNA_TOPICS = [') !== -1 && html_full.indexOf('const LUNA_CHAT_POOLS = {') !== -1,
  reuseDeckData: lunaBlock.indexOf('FULL_78_DECK') !== -1 && lunaBlock.indexOf('readingshouldnot') === -1 && lunaBlock.indexOf('detectReadingTopic') !== -1 && lunaBlock.indexOf('readingCardPlainMeaning') !== -1,
  marqueeCardInShowcase: html_full.indexOf('lunaMarqueeCardHtml()') !== -1,
  lobbyCardInLobby: html_full.indexOf('const lunaCard = this.lunaLobbyCardHtml();') !== -1,
  enterHidesLobby: html_full.indexOf("document.getElementById('lobbyView').classList.add('hidden');\n        document.getElementById('roomView').classList.add('hidden');\n        const view = document.getElementById('lunaRoomView');") !== -1,
  cssPresent: html_full.indexOf('.luna-lobby-card {') !== -1 && html_full.indexOf('.luna-shell {') !== -1 && html_full.indexOf('.auth-luna-card {') !== -1,
  heroVideoInRoom: /<video[^>]*autoplay[^>]*loop[^>]*muted[^>]*playsinline[^>]*preload="auto"[^>]*poster="assets\/luna-tarot-portrait\.jpg/.test(roomHtml) && roomHtml.indexOf('assets/luna-tarot-loop.mp4') !== -1,
  heroFallbackInRoom: roomHtml.indexOf('luna-hero-media') !== -1 && roomHtml.indexOf('luna-hero-fallback') !== -1 && roomHtml.indexOf('assets/luna-tarot-loop.webp') !== -1,
  heroAliveCss: html_full.indexOf('@keyframes lunaGentleAlive') !== -1 && html_full.indexOf('animation: lunaGentleAlive') !== -1,
  heroWideCss: /\.luna-hero-video \{[^}]*width: 100%;[^}]*max-width: 300px;[^}]*aspect-ratio: 3 \/ 4;/.test(html_full),
  heroFallbackJs: html_full.indexOf('lunaHeroShowWebpFallback() {') !== -1 && html_full.indexOf('heroVideo.defaultMuted = true') !== -1 && html_full.indexOf('heroVideo.playsInline = true') !== -1 && html_full.indexOf("heroVideo.setAttribute('webkit-playsinline', '')") !== -1,
  marqueeAnimCss: html_full.indexOf('#authScreen .auth-luna-card .auth-luna-media') !== -1 && html_full.indexOf('animation: lunaGentleAlive 4.6s ease-in-out infinite') !== -1,
  lobbyFullBleedCss: /\.luna-lobby-card \{[^}]*min-height: 360px;[^}]*background: #120c18/.test(html_full) && /\.luna-lobby-media \{[^}]*animation: lunaGentleAlive 4.6s ease-in-out infinite/.test(html_full) && /\.luna-lobby-media video,\s*\.luna-lobby-media \.luna-lobby-fallback \{[^}]*object-fit: cover;[^}]*object-position: center 12%/.test(html_full) && html_full.indexOf('.luna-lobby-shade {') !== -1 && html_full.indexOf('.luna-lobby-card.is-webp .luna-lobby-media .luna-lobby-fallback { visibility: visible; }') !== -1,
  lobbyFallbackJs: html_full.indexOf('startLunaLobbyVideo() {') !== -1 && html_full.indexOf("card.classList.add('is-webp')") !== -1 && html_full.indexOf("video.addEventListener('canplay', attemptPlay)") !== -1 && html_full.indexOf("video.addEventListener('playing', backToVideo)") !== -1,
  lobbyMediaCall: html_full.indexOf('this.startLunaLobbyVideo();') !== -1,
  lunaLoopConsts: html_full.indexOf("var LUNA_LOOP_MP4_URL = 'assets/luna-tarot-loop.mp4?v=20261231a';") !== -1 && html_full.indexOf("var LUNA_LOOP_WEBP_URL = 'assets/luna-tarot-loop.webp?v=20261231a';") !== -1,
  lunaUrlsFresh: html_full.indexOf('luna-tarot-loop.mp4?v=20261230b') === -1 && html_full.indexOf('luna-tarot-loop.webp?v=20261230b') === -1 && html_full.indexOf('luna-tarot-portrait.jpg?v=20261230b') === -1 && html_full.indexOf('luna-tarot-loop.mp4?v=20261231a') !== -1,
  noOldSvgAvatar: html_full.indexOf('lunaAvMouthClip') === -1 && html_full.indexOf('lunaArtMouthClip') === -1 && html_full.indexOf('lunaRoundAvatarSvg') === -1 && html_full.indexOf('lunaCardArtSvg') === -1,
  avatarObjectPos: html_full.indexOf('object-position: center 20%') !== -1
};
""",
    "무료 AI: luna-chat 이 답하면 생각 중 말풍선이 실제 AI 답변으로 바뀐다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
var fetchCalls = [];
var aiReply = '건중님, 오늘 상사한테 혼나서 얼마나 지쳤어요. 루나가 다 들어드릴게요. 따뜻한 거 마시고 푹 쉬어요.';
fetch = function (url, opts) {
  fetchCalls.push({ url: url, method: opts && opts.method, headers: opts && opts.headers, body: opts && opts.body });
  if (url.indexOf('/functions/v1/luna-chat') !== -1) {
    return Promise.resolve({ ok: true, status: 200, json: function () { return Promise.resolve({ ok: true, reply: aiReply, model: 'test-model' }); } });
  }
  return Promise.resolve({ ok: true, json: function () { return Promise.resolve({}); } });
};
globalThis.__done = false;
(async function () {
  // 먼저 한 번 대화를 쌓아 둔다(기본 목은 {} → 기본 대사로 전환)
  await app.lunaReceiveChat('안녕 루나');
  var firstBase = lastLunaAnswer();
  // 방금 뽑은 카드도 있는 상태로 만들어 lastReading 전달을 본다
  app.state.currentUser = 'u-client';
  app.selectLunaTopic('mind');
  app.lunaDrawCards('그 사람 속마음이 궁금해', 1, {});
  fetchCalls.length = 0;
  var p = app.lunaReceiveChat('오늘 회사에서 상사한테 혼나서 너무 지쳐');
  var pendingNow = lastLunaAnswer() === '루나가 생각하고 있어요…';
  var pendingHtml = document.getElementById('lunaChatLog').innerHTML;
  var pendingClass = pendingHtml.indexOf('luna-bubble--pending') !== -1 && pendingHtml.indexOf('루나가 생각하고 있어요…') !== -1;
  var text = await p;
  var call = fetchCalls[0] || {};
  var body = {};
  try { body = JSON.parse(call.body || '{}'); } catch (e) {}
  var history = body.history || [];
  var htmlAfter = document.getElementById('lunaChatLog').innerHTML;
  // 대화 기록은 최근 10턴(20개)을 넘기지 않는다
  var st = app.lunaState;
  var saved = st.messages;
  var filled = [];
  for (var i = 0; i < 30; i++) filled.push({ who: (i % 2 === 0) ? 'user' : 'luna', text: '기록 ' + i });
  filled.push({ who: 'user', text: '질문' });
  st.messages = filled;
  st.messages.push({ who: 'luna', text: '루나가 생각하고 있어요…', pending: true });
  var payload = app.lunaBuildAiPayload('질문');
  st.messages = saved;
  globalThis.__res = {
    firstBaseOk: firstBase === aiReply,
    pendingNow: pendingNow,
    pendingClass: pendingClass,
    fetchCount: fetchCalls.length,
    url: call.url || '',
    method: call.method || '',
    hasApikey: !!(call.headers && call.headers.apikey),
    noGeminiKeyInClient: !/gemini|AIza/i.test(JSON.stringify(call.headers || {})) && !/gemini|AIza/i.test(call.body || ''),
    noBearerSecret: !(call.headers && call.headers.Authorization),
    bodyMessage: body.message || '',
    bodyUserName: body.userName || '',
    bodyTopic: body.topic || '',
    historyLen: history.length,
    historyRolesOk: history.every(function (h) { return (h.role === 'user' || h.role === 'luna') && typeof h.text === 'string' && h.text.length > 0; }),
    historyExcludesCurrent: !history.some(function (h) { return h.text === '오늘 회사에서 상사한테 혼나서 너무 지쳐'; }),
    hasLastReading: !!(body.lastReading && body.lastReading.cards && body.lastReading.cards.length === 1 && body.lastReading.cards[0].name && typeof body.lastReading.cards[0].isReversed === 'boolean'),
    returnedText: text || '',
    finalBubble: lastLunaAnswer(),
    aiShown: htmlAfter.indexOf(aiReply) !== -1 && lastLunaAnswer() === aiReply,
    pendingGone: htmlAfter.indexOf('루나가 생각하고 있어요…') === -1 && htmlAfter.indexOf('luna-bubble--pending') === -1,
    noPendingFlagLeft: app.lunaState.messages.every(function (m) { return !m.pending; }),
    cappedHistoryLen: (payload.history || []).length,
    cappedFirst: (payload.history || [])[0] ? payload.history[0].text : '',
    cappedHistoryExcludesPending: !(payload.history || []).some(function (h) { return h.text === '루나가 생각하고 있어요…'; })
  };
  globalThis.__done = true;
})();
""",
    "무료 AI: 오프라인·fallback·HTTP 오류면 티 없이 900줄 기본 대사로 전환된다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
(async function () {
  var out = {};
  // 1) 네트워크 오류
  fetch = function () { return Promise.reject(new Error('offline')); };
  var t1 = await app.lunaReceiveChat('오늘 너무 지쳐');
  out.t1 = t1;
  out.t1Base = poolHas(LUNA_CHAT_POOLS.tired, t1);
  out.t1NotPending = t1 !== '루나가 생각하고 있어요…' && t1.indexOf('오류') === -1 && t1.indexOf('실패') === -1;
  // 2) 서버가 fallback: true 반환(한도 초과 등)
  fetch = function () { return Promise.resolve({ ok: true, status: 200, json: function () { return Promise.resolve({ ok: false, fallback: true, reason: 'rate_limited' }); } }); };
  var t2 = await app.lunaReceiveChat('야식 뭐 먹지');
  out.t2 = t2;
  out.t2Base = poolHas(LUNA_CHAT_POOLS.hungry, t2);
  // 3) HTTP 503
  fetch = function () { return Promise.resolve({ ok: false, status: 503, json: function () { return Promise.resolve({}); } }); };
  var t3 = await app.lunaReceiveChat('나 좀 칭찬해 줘');
  out.t3 = t3;
  out.t3Base = poolHas(LUNA_CHAT_POOLS.compliment, t3);
  // 4) ok:true 인데 빈 답
  fetch = function () { return Promise.resolve({ ok: true, status: 200, json: function () { return Promise.resolve({ ok: true, reply: '   ' }); } }); };
  var t4 = await app.lunaReceiveChat('고마워');
  out.t4 = t4;
  out.t4Base = poolHas(LUNA_CHAT_POOLS.thanks, t4);
  var html = document.getElementById('lunaChatLog').innerHTML;
  out.noPendingLeft = html.indexOf('루나가 생각하고 있어요…') === -1 && app.lunaState.messages.every(function (m) { return !m.pending; });
  out.noErrorBubble = html.indexOf('오류') === -1 && html.indexOf('실패') === -1 && html.indexOf('fallback') === -1;
  out.allBase = out.t1Base && out.t2Base && out.t3Base && out.t4Base;
  globalThis.__res = out;
  globalThis.__done = true;
})();
""",
    "무료 AI: 8초 안에 답이 없으면 타임아웃으로 기본 대사로 넘어간다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
fetch = function () { return new Promise(function () {}); };
var before = pendingTimers.length;
var p = app.lunaReceiveChat('야식 뭐 먹지');
var pendingNow = lastLunaAnswer() === '루나가 생각하고 있어요…';
var timers = pendingTimers.slice(before);
timers.forEach(function (fn) { try { fn(); } catch (e) {} });
p.then(function (text) {
  globalThis.__res = {
    pendingNow: pendingNow,
    timerScheduled: timers.length >= 1,
    finalText: text,
    inHungryPool: poolHas(LUNA_CHAT_POOLS.hungry, text),
    resolvedNotPending: lastLunaAnswer() === text && lastLunaAnswer() !== '루나가 생각하고 있어요…',
    noPendingFlagLeft: app.lunaState.messages.every(function (m) { return !m.pending; })
  };
  globalThis.__done = true;
});
""",
    "대사 900줄: 18개 묶음이 각 50줄이고 최근 24줄까지 기억해 근접 중복을 막는다": r"""
reset();
app.state.currentUser = 'u-client';
app.enterLunaRoom();
globalThis.__done = false;
(async function () {
  fetch = function () { return Promise.resolve({ ok: true, json: function () { return Promise.resolve({}); } }); };
  var seen = [];
  for (var i = 0; i < 30; i++) { await app.lunaReceiveChat('우주선을 타고 싶어 ' + i); seen.push(lastLunaAnswer()); }
  var dupWithin20 = 0;
  var dupWithin24 = 0;
  for (var a = 0; a < seen.length; a++) {
    for (var b = a + 1; b < seen.length; b++) {
      if (seen[a] === seen[b]) {
        if (b - a <= 20) dupWithin20++;
        if (b - a <= 24) dupWithin24++;
      }
    }
  }
  var recentLen = (app.lunaState.recent['chat_default'] || []).length;
  var smallPoolSeq = [];
  for (var k = 0; k < 6; k++) smallPoolSeq.push(app.lunaPickLine('followup', LUNA_FOLLOWUP_LINES));
  var smallAdjacent = 0;
  for (var m = 1; m < smallPoolSeq.length; m++) { if (smallPoolSeq[m] === smallPoolSeq[m - 1]) smallAdjacent++; }
  globalThis.__res = {
    distinct: seen.filter(function (v, idx) { return seen.indexOf(v) === idx; }).length,
    dupWithin20: dupWithin20,
    dupWithin24: dupWithin24,
    recentLen: recentLen,
    smallAdjacent: smallAdjacent,
    smallPoolOk: smallPoolSeq.every(function (x) { return LUNA_FOLLOWUP_LINES.indexOf(x) !== -1; })
  };
  globalThis.__done = true;
})();
""",
}


ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)
ctx.eval("var html_full = " + json.dumps(html) + "; var html_room_html = " + json.dumps(html) + ";")
ctx.eval("var html_priv = " + json.dumps(open('/workspace/work/arcana-live/privacy.html', encoding='utf-8').read()) + ";")


def drain():
    for _ in range(2000):
        if ctx.eval("globalThis.__done === true"):
            return True
        ctx.execute_pending_job()
    return False


res = {}


def run(name, code):
    ctx.eval("globalThis.__done = false; globalThis.__res = null;")
    ctx.eval(code)
    if ctx.eval("globalThis.__done === true || globalThis.__res !== null"):
        ok = True
    else:
        ok = drain()
    return json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None


for name, code in SCENARIOS.items():
    res[name] = run(name, code)

checks = []


def add(name, ok, detail=None):
    checks.append((name, bool(ok), detail))


a = res["로그인 마키: 상담사 카드 줄 맨 앞에 항상 루나 카드가 보인다"]
add("로그인 마키에 루나 카드(auth-luna-card)가 맨 앞에 그려진다",
    a and a["hasLunaCard"] and a["lunaFirst"] and a["counselorCards"] == 3, a)
add("루나 카드에 AI 상담사 · 상시 대기 · 무료 배지와 '루나 · 무료 타로 & 수다'가 보인다",
    a and a["hasAiBadge"] and a["hasAlwaysBadge"] and a["hasFreeBadge"] and a["lunaName"] and a["subLabel"], a)
add("루나 카드에 실제 상담사 화보가 애니메이션 WebP(img)로 들어가고 영상 대신 가벼운 이미지로 움직인다(마키 복제 대비)",
    a and a["hasPhoto"] and a["aria"] and a["lunaAnimatedWebp"] and a["lunaImgAliveCss"], a)
add("로그인 마키 카드는 상태 배지(부재중·상담 중·대기중) 없이 기존과 같은 톤을 유지한다",
    a and a["noStatusWords"] and a["hasCounselorNames"], a)
add("마키를 그리는 동안 서버 호출을 새로 하지 않는다", a and a["noRpc"], a)

b = res["로그인 마키: 상담사가 한 명도 없어도 루나 카드 한 장이 보인다"]
add("상담사가 없어도 루나 카드가 빈 카드 뒤로 사라지지 않고 한 장으로 보인다",
    b and b["hasLuna"] and b["noEmptyPlaceholder"] and b["noCounselorCard"], b)
add("상담사가 없을 때는 is-single(가운데 한 장)로 놓인다", b and b["singleClass"], b)
add("루나 카드 하나에도 세 배지가 모두 보인다", b and b["hasBadges"], b)

c = res["로비: 상담사 방이 없어도 AI 상담사 루나 카드가 항상 맨 앞에 보인다"]
add("상담사 방이 없어도 로비 맨 앞에 AI 상담사 루나 카드가 보인다",
    c and c["hasLunaCard"] and c["hasTitle"] and c["hasEnterBtn"] and c["hasRoomDataId"], c)
add("로비 루나 카드에 AI 상담사 · 상시 대기 · 무료 · 0 MC 가 표시된다",
    c and c["hasPills"], c)
add("로비 루나 카드에 풀블리드 무음 루프 영상·애니메이션 WebP 대체·다크 그라데이션·안내 문구가 있다",
    c and c["hasFullBleedVideo"] and c["hasFallbackWebp"] and c["hasShade"] and c["hasCopy"] and c["noOldAvatar"] and c["hasEmptyNotice"], c)
add("루나 방은 DB rooms 에 끼워 넣지 않는다(상태 배열·개수 그대로)",
    c and c["roomsUntouched"] and c["noFakeRoomInState"], c)

d = res["로비: 실제 상담방 카드들과 함께 보이고 방 개수·카드 일러스트 계산은 그대로다"]
add("실제 상담방 카드들과 함께 보이고 루나 카드가 맨 앞이다",
    d and d["hasLuna"] and d["hasRooms"] and d["lunaFirst"], d)
add("카드 일러스트 개수 계산(card-art-card)은 실제 방 수 하나만 센다", d and d["artCards"] == 1, d)
add("로비 방 개수 배지에 AI 루나 상시 대기를 덧붙여 안내한다", d and "AI 루나 상시 대기" in d["badge"], d)
add("루나 카드는 유진 영상 카드처럼 풀블리드지만 card-art-card 계산을 건드리지 않고, 로비 인라인 블러도 없다", d and d["noBackdropInline"] and d["lunaHasVideo"] and d["lunaNotCardArtCard"], d)

e = res["무료 입장: enterLunaRoom 은 DB·코인·서버 호출 없이 전용 방을 열고 인사한다"]
add("enterLunaRoom 이 로비를 숨기고 루나 방을 연다", e and e["viewShown"] and e["lobbyHidden"] and e["authHidden"] and e["roomHidden"], e)
add("루나 방을 열면 히어로 영상·애니메이션 WebP 대체 이미지와 화보 아바타, 첫 인사가 준비된다", e and e["heroVideo"] and e["heroFallbackImg"] and e["chatAvatarPhoto"] and e["greeting"] and e["chatHtml"], e)
add("입장·대화에 서버(DB·RPC) 호출이 0건이고 코인·방 목록이 그대로다",
    e and e["noCalls"] and e["coinsSame"] and e["roomsSame"], e)
add("아직 카드를 뽑기 전에는 리딩 결과가 숨겨져 있다", e and e["readingHidden"], e)

r = res["히어로 영상 재생 보강: 자동재생이 막히면 애니메이션 WebP 로 바꾸고 속성을 강제한다"]
add("히어로 영상에 muted·playsInline·preload=auto 를 스크립트로 강제한다",
    r and r["forcedMuted"] and r["attrMuted"] and r["attrInline"] and r["attrWebkit"] and r["preload"] == "auto", r)
add("play() 가 거부되면 애니메이션 WebP 로 전환하고 필요할 때만 내려받는다",
    r and r["isWebp"] and r["imgSrc"] == "assets/luna-tarot-loop.webp?v=20261231a", r)
add("손가락 터치·화면 복귀·canplay·playing 이벤트로 다시 재생하도록 걸어 둔다",
    r and r["retryBound"] and r["canplayBound"] and r["playingBound"], r)

f = res["무료 입장: 로그인 전에는 들어올 수 없고 안내만 뜬다"]
add("로그인 전에는 루나 방이 열리지 않고 안내 토스트만 뜬다",
    f and f["viewHidden"] and f["noState"] and "로그인" in f["toast"], f)

g = res["1장 리딩: 주제 칩 → 질문 자동 입력 → 카드 1장 + 한 줄 평 + 종합 조언"]
add("주제 칩(연애)을 누르면 질문이 자동으로 들어가고 주제가 잡힌다",
    g and g["topic"] == "love" and "연애" in g["qVal"], g)
add("카드 뽑기로 1장 리딩이 만들어지고 기존 78장 덱의 실제 카드 id 를 쓴다",
    g and g["cards"] == 1 and g["spread"] == 1 and g["cardIdOk"], g)
add("카드 한 줄 평에 카드 이름과 일상어 풀이가 들어가고 충분히 구체적이다",
    g and g["lineHasName"] and g["lineHasShort"] and g["lineLong"], g)
add("종합 조언(한 줄 결론·흐름·오늘 해 볼 것·마무리)이 모두 만들어진다",
    g and g["headline"] and g["flow"] and g["advice"] and g["closing"], g)
add("결과 화면에 카드 그림(본심 카드 로컬 이미지)·루나의 종합 조언·이어서/새로 버튼·무료 표시가 나온다",
    g and g["htmlHasSummary"] and g["htmlHasLine"] and g["htmlHasImg"] and g["htmlHasContinue"] and g["htmlHasNew"] and g["htmlHasFree"] and g["htmlHasPinkBorder"] and g["shown"], g)
add("1장 리딩도 무료(0 MC)이고 서버 호출·코인 차감이 없다", g and g["noServer"] and g["coinsSame"], g)

h = res["3장 리딩·덱 전환: 카드 3장이 겹치지 않고, 덱 그림(유니버셜↔본심 카드)이 바뀐다"]
add("3장 스프레드가 과거·현재·미래 자리로 3장 뽑히고 카드가 겹치지 않는다",
    h and h["cards"] == 3 and h["uniqueCards"] == 3 and h["positions"] == "과거,현재,미래", h)
add("재회 질문이 재회 주제로 잡히고 판단형 결론(verdict)이 나온다",
    h and h["topicLabel"] == "재회" and h["verdict"] in ("positive", "conditional", "cautious"), h)
add("유니버셜 덱을 고르면 기존 유니버셜 그림(위키미디어 공용)으로 그린다",
    h and h["deckUniversal"] == "universal" and h["universalImgs"] and h["hasThreeCols"], h)
add("본심 카드로 바꾸면 결과 카드 그림도 로컬 assets/decameron 그림으로 다시 그린다",
    h and h["deckNow"] == "decameron" and h["readingDeckNow"] == "decameron" and h["decameronImgs"] and h["universalGone"], h)
add("3장 모두 카드 이름이 들어간 한 줄 평을 따로 갖는다", h and h["eachHasLine"], h)
add("3장 리딩도 서버 호출이 0건이다", h and h["noServer"], h)

i = res["타로 질문: '금전' 주제 + 3장 + 역방향 카드가 섞여도 조언·마무리가 나온다"]
add("금전 주제가 금전으로 잡히고 3장 모두 한 줄 평·일상어 풀이가 있다",
    i and i["topicLabel"] == "금전" and i["cards"] == 3 and i["allLines"], i)
add("정·역방향이 섞여도 조언과 마무리 문장이 만들어진다",
    i and i["hasAdvice"] and i["hasClosing"] and i["revWordingOk"], i)

j = res["능청 수다: 빠른 칩 4개와 주요 의도가 딱딱한 오류 없이 받아쳐진다"]
add("빠른 수다 칩(지쳤어·야식·칭찬)이 각각 상황에 맞게 능청스럽게 대꾸한다",
    j and j["tiredMentions"] and j["hungryMentions"] and j["complimentMentions"], j)
add("인사·정체·사랑해·직장·돈·잠·위로·심심·감사·작별·농담·날씨에 알맞은 대답이 나온다",
    j and j["greetOk"] and j["identityMentionsAI"] and j["loveYouMentions"] and j["workMentions"] and j["moneyMentions"] and j["sleepMentions"] and j["comfortMentions"] and j["boredOk"] and j["thanksOk"] and j["byeOk"], j)
add("모르는 말에도 딱딱한 오류 문구 없이 능청스럽게 되묻고 대화를 잇는다",
    j and j["unknownCheeky"] and j["noErrorPhrase"] and j["allAnswered"], j)
add("평범한 수다로는 카드를 뽑지 않고, 대화가 말풍선으로 쌓인다",
    j and j["noDrawFromPlainChat"] and j["chatHasBubbles"], j)

k = res["능청 수다: 같은 말을 여러 번 해도 같은 대답이 연달아 반복되지 않는다"]
add("같은 말('야식 뭐 먹지')을 10번 해도 여러 가지 대답이 번갈아 나온다",
    k and k["distinctSame"] >= 5 and k["consecutiveRepeat"] == 0, k)
add("모르는 말을 12번 해도 같은 대답이 연달아 나오지 않는다",
    k and k["distinctUnknown"] >= 5 and k["unknownRepeat"] == 0, k)
add("모든 대답이 비어 있지 않은 한국어 문장이다", k and k["everyNonEmpty"], k)

l = res["채팅 속 타로 질문: '그 사람 속마음 봐 줘' → 카드 1장 자동 리딩 + 같은 질문은 다시 뽑지 않는다"]
add("'그 사람 속마음 봐 줘'가 속마음 주제 카드 1장 리딩으로 이어진다",
    l and l["readingMade"] and l["cards"] == 1 and l["topicLabel"] == "속마음" and l["lunaKey"] == "mind", l)
add("채팅 질문이 위 타로 질문칸에 맞춰지고 결과 화면이 펼쳐진다",
    l and l["inputSynced"] and l["resultShown"] and l["shown"], l)
add("같은 질문을 다시 말하면 새로 뽑지 않고 이미 펼쳐 둔 결과를 안내한다",
    l and l["noRedraw"] and l["replyMentionsCard"] and l["secondReplyMentionsAlready"], l)

m = res["이어 묻기: '이어서 물어보기' 후 '그 카드 더 쉽게 설명해 줘'가 방금 카드로 답한다"]
add("'이어서 물어보기'가 채팅에 안내를 붙이고 입력을 준비한다", m and m["continueAdded"], m)
add("'그 카드 더 쉽게 설명해 줘'가 방금 카드 이름·풀이·결론으로 답한다",
    m and m["mentionsCardName"] and m["mentionsShort"] and m["mentionsHeadline"] and m["sameReading"], m)
add("이어 묻기 답변에도 딱딱한 오류 문구가 없다", m and m["noError"], m)

n = res["이어 묻기: 카드가 없을 때 '이 카드 무슨 뜻이야'는 타로 안내로 받아친다"]
add("카드를 뽑기 전 '이 카드 무슨 뜻이야'는 타로 뽑기 안내로 부드럽게 받아친다",
    n and ("타로" in n["ans"] or "카드" in n["ans"] or "뽑" in n["ans"]) and n["noError"], n)

o = res["새로 카드 뽑기·로비로·홈 이동: 화면 전환이 꼬이지 않는다"]
add("'새로 카드 뽑기'가 결과를 비우고 입력칸을 준비한다", o and o["had"] and o["cleared"], o)
add("'로비로'가 루나 방을 닫고 로비(루나 카드 포함)로 돌아가며 대화는 유지한다",
    o and o["afterExit"]["lunaHidden"] and o["afterExit"]["lobbyShown"] and o["afterExit"]["lobbyHasLunaCard"] and o["afterExit"]["chatKept"], o)
add("ARCANA LIVE(goHome)를 눌러도 루나 방이 닫히고 로비로 간다", o and o["goHomeExited"], o)

p = res["로그아웃: 루나 방을 열어 둔 채 로그아웃해도 방 화면이 남지 않는다"]
add("루나 방을 연 채 로그아웃하면 방 화면이 사라지고 로그인 화면(루나 카드 포함)으로 돌아간다",
    p and p["lunaHidden"] and p["authShown"] and p["galleryHasLuna"], p)

q = res["정적 점검: 방 구조·칩·안내 문구·900줄 대사·무료 AI 연동(키 노출 없음)"]
add("방 안에 주제 칩 6개·장수 2개·덱 3개·카드 뽑기 폼·채팅 입력·빠른 수다 칩 4개가 있다",
    q and q["hasTopicChips"] == 6 and q["hasSpreadBtns"] == 2 and q["hasDeckBtns"] == 3 and q["hasDrawForm"] and q["hasChatInput"] and q["hasQuickChips"], q)
add("방 상단·카드에 AI 상담사 · 상시 대기 · 무료 · 0 MC 와 '사람 상담사가 아닌 AI' 안내가 있다",
    q and q["hasBadges"] and q["hasAiNotice"], q)
add("새로 카드 뽑기·로비로 버튼과 오로라·별빛·유리 카드 배경(luna-shell/aurora/stars)이 있다",
    q and q["hasNewBtn"] and q["hasLobbyBtns"] and q["hasAurora"] and q["hasLunaShell"] and q["cssPresent"], q)
add("루나 방 코드 블록은 supabaseClient DB 호출·localStorage 없이 luna-chat Edge Function 만 부르고, 앱 어디에도 AI 비밀키·외부 AI SDK 가 없다",
    q and q["noSupabaseInLuna"] and q["usesLunaChatFn"] and q["noXhrInLuna"] and q["noLocalStorageInLuna"] and q["noAiKeyInHtml"] and q["noExternalAiSdk"], q)
add("루나 방 하단 안내 문구가 '무료 AI로 답하고, 한도·오류 시 기본 대사로 전환돼요'로 바뀌고 옛 문구는 없어졌다(개인정보 외부 AI 안내는 그대로)",
    q and q["footerNoticeNew"] and q["footerNoticeOldGone"] and q["privacyExternalAi"], q)
add("대기 말풍선 상수(루나가 생각하고 있어요…, 8초 타임아웃, 10턴 기록)와 대기 말풍선 CSS 가 있다",
    q and q["pendingConst"] and q["pendingClassCss"], q)
POOL_ORDER = "greet,identity,love,love_you,hungry,tired,bored,comfort,compliment,work,money,sleep,tarot,thanks,bye,weather,joke,default"
add("LUNA_CHAT_POOLS 18개 묶음이 각 50줄(총 900줄)이고 모든 줄이 서로 다르며 빈 줄·잘못된 자리표시자가 없다",
    q and q["poolOrder"] == POOL_ORDER and q["poolTotal"] >= 900 and all(v >= 50 for v in q["poolSizes"].values()) and len(q["poolSizes"]) == 18 and q["poolUnique"], q and q["poolSizes"])
add("딱딱한 오류 문구('이해하지 못했습니다')가 앱 어디에도 없다", q and q["noErrorPhrase"], q)
add("기존 78장 덱 데이터(FULL_78_DECK)·주제 감지·일상어 풀이를 그대로 재사용한다",
    q and q["lunaConstsExist"] and q["reuseDeckData"], q)
add("로그인 마키와 로비 방 목록에 루나 카드가 실제로 연결돼 있다",
    q and q["marqueeCardInShowcase"] and q["lobbyCardInLobby"], q)
add("루나 방 히어로에 무음 루프 영상(autoplay·loop·muted·playsinline·preload=auto·poster)이 들어가고 옛 만화 눈·입 SVG 아바타 코드는 남지 않는다",
    q and q["heroVideoInRoom"] and q["noOldSvgAvatar"] and q["avatarObjectPos"], q)
add("히어로에 애니메이션 WebP 대체 이미지·큰 프레임(최대 300px, 3:4)·고개 까딱임 CSS·재생 보강 JS 가 들어간다",
    q and q["heroFallbackInRoom"] and q["heroAliveCss"] and q["heroWideCss"] and q["heroFallbackJs"], q)
add("로그인 마키 루나 카드 미디어에 고개 까딱임 CSS(lunaGentleAlive)가 걸려 있다", q and q["marqueeAnimCss"], q)
add("로비 루나 카드가 풀블리드 영상 CSS(360px·cover·object-position center 12%·다크 그라데이션·WebP 전환)로 구성된다",
    q and q["lobbyFullBleedCss"] and q["lobbyFallbackJs"], q)
add("로비를 그릴 때(방이 없을 때도) 루나 카드 영상 재생·WebP 대체를 시작하고, 루나 미디어 주소는 새 캐시버스트(?v=20261231a)를 쓴다",
    q and q["lobbyMediaCall"] and q["lunaLoopConsts"] and q["lunaUrlsFresh"], q)

lb = res["로비 루나 카드 영상 보강: 자동재생이 막히면 애니메이션 WebP 로 바꾸고 속성을 강제한다"]
add("로비 루나 카드 영상에 muted·playsInline·preload=auto 를 스크립트로 강제한다",
    lb and lb["forcedMuted"] and lb["attrMuted"] and lb["attrInline"] and lb["attrWebkit"] and lb["preload"] == "auto", lb)
add("로비 루나 카드 영상 play() 가 거부되면 애니메이션 WebP 로 전환하고 필요할 때만 내려받는다",
    lb and lb["isWebp"] and lb["imgSrc"] == "assets/luna-tarot-loop.webp?v=20261231a", lb)
add("로비 루나 카드 영상에 canplay·playing 이벤트와 touch·visibility 재시도를 걸어 둔다",
    lb and lb["retryBound"] and lb["canplayBound"] and lb["playingBound"] and lb["retryFn"], lb)

lb2 = res["로비 루나 카드 영상 보강: 1.3초 뒤에도 재생되지 않으면 WebP 로 바꾼다"]
add("로비 루나 카드 영상이 1.3초 뒤에도 재생되지 않으면(절전·디코딩 실패) WebP 로 바꾼다",
    lb2 and lb2["isWebp"] and lb2["imgSrc"] == "assets/luna-tarot-loop.webp?v=20261231a" and lb2["timerCount"] == 1, lb2)

ai1 = res["무료 AI: luna-chat 이 답하면 생각 중 말풍선이 실제 AI 답변으로 바뀐다"]
add("평범한 수다는 luna-chat Edge Function 을 POST 로 부르고, 기다리는 동안 '루나가 생각하고 있어요…' 말풍선이 보인다",
    ai1 and ai1["pendingNow"] and ai1["pendingClass"] and ai1["fetchCount"] == 1 and ai1["url"].endswith("/functions/v1/luna-chat") and ai1["method"] == "POST", ai1)
add("요청에 apikey(공개 키)만 싣고 AI 비밀키·Authorization 비밀값은 클라이언트에 없다",
    ai1 and ai1["hasApikey"] and ai1["noGeminiKeyInClient"] and ai1["noBearerSecret"], ai1)
add("요청 본문에 message·userName·topic·history(현재 메시지 제외)와 방금 뽑은 카드(lastReading)가 들어간다",
    ai1 and ai1["bodyMessage"] == "오늘 회사에서 상사한테 혼나서 너무 지쳐" and ai1["bodyUserName"] == "건중" and ai1["bodyTopic"] == "속마음" and ai1["historyLen"] >= 1 and ai1["historyRolesOk"] and ai1["historyExcludesCurrent"] and ai1["hasLastReading"], ai1)
add("AI 답변이 오면 대기 말풍선 자리에 그대로 끼워지고 대기 표시는 사라진다",
    ai1 and ai1["aiShown"] and ai1["finalBubble"] == ai1["returnedText"] and ai1["pendingGone"] and ai1["noPendingFlagLeft"], ai1)
add("기록은 최근 10턴(20개)만 보내고 대기 말풍선은 기록에서 뺀다",
    ai1 and ai1["cappedHistoryLen"] == 20 and ai1["cappedFirst"] == "기록 10" and ai1["cappedHistoryExcludesPending"], ai1)

ai2 = res["무료 AI: 오프라인·fallback·HTTP 오류면 티 없이 900줄 기본 대사로 전환된다"]
add("네트워크 오류·fallback:true·HTTP 503·빈 답에서도 티 나는 오류 없이 900줄 기본 대사로 자연스럽게 전환된다",
    ai2 and ai2["allBase"] and ai2["t1NotPending"] and ai2["noErrorBubble"] and ai2["noPendingLeft"], ai2)

ai3 = res["무료 AI: 8초 안에 답이 없으면 타임아웃으로 기본 대사로 넘어간다"]
add("8초 타임아웃 타이머를 걸어 두고, 시간이 지나면 대기 말풍선을 기본 대사로 바꾼다",
    ai3 and ai3["pendingNow"] and ai3["timerScheduled"] and ai3["inHungryPool"] and ai3["resolvedNotPending"] and ai3["noPendingFlagLeft"], ai3)

ai4 = res["대사 900줄: 18개 묶음이 각 50줄이고 최근 24줄까지 기억해 근접 중복을 막는다"]
add("같은 말을 30번 해도 24줄 이내에 같은 대사가 다시 나오지 않고(최근 사용 기억), 대답이 충분히 다양하다",
    ai4 and ai4["distinct"] >= 25 and ai4["dupWithin20"] == 0 and ai4["dupWithin24"] == 0, ai4)
add("최근 사용 기억은 최대 24줄로 유지되고, 작은 묶음(3줄)에서도 연속 반복이 없다",
    ai4 and ai4["recentLen"] == 24 and ai4["smallAdjacent"] == 0 and ai4["smallPoolOk"], ai4)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:600])
print()
print("총 %d개 · 실패 %d개" % (len(checks), fails))
raise SystemExit(1 if fails else 0)
