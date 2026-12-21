# -*- coding: utf-8 -*-
# 상담사·관리자용 대기 숫자 배지·상단 알림·작게 줄이기 미니 동그라미 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_대기숫자_알림_미니아이콘_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
sw_path = os.path.join(ROOT, 'sw.js')
sw_js = open(sw_path, encoding='utf-8').read() if os.path.exists(sw_path) else ''
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ────────────────────────────────────────────
var window = globalThis;
function fakeEl(id) {
  var set = {};
  var el = {
    id: id || '',
    classList: {
      add: function () { for (var i = 0; i < arguments.length; i++) set[arguments[i]] = true; },
      remove: function () { for (var i = 0; i < arguments.length; i++) delete set[arguments[i]]; },
      toggle: function (c, force) {
        if (force === undefined) force = !set[c];
        if (force) set[c] = true; else delete set[c];
        return !!force;
      },
      contains: function (c) { return !!set[c]; }
    },
    style: { setProperty: function () {} },
    textContent: '', innerHTML: '', value: '', checked: false, disabled: false, dataset: {},
    scrollTop: 0, scrollHeight: 0, clientHeight: 0, offsetParent: null, offsetWidth: 0,
    addEventListener: function () {}, scrollIntoView: function () {}, appendChild: function () {}, focus: function () {},
    querySelectorAll: function () { return []; }, querySelector: function () { return null; },
    getBoundingClientRect: function () { return { left: 282, top: 558, width: 64, height: 64 }; },
    setPointerCapture: function () {}
  };
  return el;
}
var _els = {};
var document = {
  getElementById: function (id) { if (!_els[id]) _els[id] = fakeEl(id); return _els[id]; },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function () { return fakeEl(); },
  head: { appendChild: function () {} },
  documentElement: null,
  body: fakeEl('body'),
  hidden: false,
  title: 'ARCANA LIVE — 아르카나 라이브',
  addEventListener: function () {}
};
document.documentElement = fakeEl('html');
var _store = {};
var localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(_store, k) ? _store[k] : null; },
  setItem: function (k, v) { _store[k] = String(v); },
  removeItem: function (k) { delete _store[k]; }
};
var sessionStorage = { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} };
var structuredClone = function (v) { return JSON.parse(JSON.stringify(v)); };
var setInterval = function () { return 1; };
var clearInterval = function () {};
var setTimeout = function () { return 1; };
var clearTimeout = function () {};
var fetch = function () { return Promise.resolve({ ok: true, json: function () { return Promise.resolve({}); }, text: function () { return Promise.resolve(''); } }); };
var logs = [];
var alert = function (m) { logs.push('alert:' + m); };
var confirm = function () { return true; };
var Blob = function () {};
var URL = { createObjectURL: function () { return 'blob:x'; } };
window.addEventListener = function () {};
window.scrollTo = function () {};
window.scrollY = 0;
window.innerWidth = 360;
window.innerHeight = 640;
window.focus = function () { logs.push('focus'); };
window.matchMedia = function () { return { matches: false }; };
window.navigator = { standalone: false };
window.location = { hash: '', search: '', href: 'https://ddakdagury80-crypto.github.io/arcana-live/', hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/' };
var _seq = 0;
window.crypto = {
  randomUUID: function () { _seq++; return '00000000-0000-4000-8000-' + ('000000000000' + _seq).slice(-12); },
  getRandomValues: function (arr) { for (var i = 0; i < arr.length; i++) arr[i] = (i * 37 + 11) % 256; return arr; }
};

// ── 서버(수파베이스) 흉내내기 ──────────────────────────────────────────
var fake = {
  calls: [],
  selectRows: [],
  tableRows: {},
  selectError: null,
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    return Promise.resolve({ data: null, error: null });
  },
  channel: function () {
    var ch = {
      on: function () { return ch; },
      subscribe: function () { return ch; },
      send: function (p) { fake.calls.push({ kind: 'broadcast', payload: p }); return Promise.resolve(); }
    };
    return ch;
  },
  removeChannel: function () { return Promise.resolve(); },
  from: function (table) {
    var q = {
      _table: table,
      select: function () { return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows, opts) { fake.calls.push({ kind: 'upsert', table: table, rows: rows, opts: opts }); return Promise.resolve({ data: null, error: null }); },
      update: function () { return this; },
      delete: function () { return this; },
      eq: function () { return this; },
      maybeSingle: function () { return Promise.resolve({ data: null, error: null }); },
      then: function (res, rej) {
        var rows = Object.prototype.hasOwnProperty.call(fake.tableRows, table) ? fake.tableRows[table] : fake.selectRows;
        var payload = fake.selectError ? { data: null, error: fake.selectError } : { data: rows, error: null };
        return Promise.resolve(payload).then(res, rej);
      }
    };
    return q;
  },
  auth: {
    getSession: function () { return Promise.resolve({ data: { session: { user: { id: 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', is_anonymous: true }, access_token: 'anon-token' } } }); },
    signInAnonymously: function () { return Promise.resolve({ data: { user: { id: 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', is_anonymous: true }, session: { user: { id: 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', is_anonymous: true }, access_token: 'anon-token' } }, error: null }); },
    signOut: function () { return Promise.resolve({}); },
    onAuthStateChange: function () {},
    signInWithPassword: function () { return Promise.resolve({ data: null, error: { message: 'no' } }); }
  }
};
window.supabase = { createClient: function () { return fake; } };
"""

BASE = r"""
var results = [];
function check(name, cond, extra) {
  results.push({ name: name, ok: Boolean(cond), extra: extra === undefined ? '' : String(extra) });
}
var badgeCalls = [];
var clearBadgeCalls = [];
function installBadge(opts) {
  opts = opts || {};
  badgeCalls = [];
  clearBadgeCalls = [];
  window.navigator.setAppBadge = function (n) {
    badgeCalls.push(n);
    if (opts.throwOnSet) throw new Error('no badge');
    return opts.reject ? Promise.reject(new Error('no')) : Promise.resolve();
  };
  window.navigator.clearAppBadge = function () {
    clearBadgeCalls.push(1);
    if (opts.throwOnClear) throw new Error('no clear');
    return Promise.resolve();
  };
}
function removeBadge() { delete window.navigator.setAppBadge; delete window.navigator.clearAppBadge; }
var _notes = [];
function installNotification(permission, requestResult) {
  _notes = [];
  function FakeNotification(title, opts) {
    _notes.push({ via: 'new', title: title, body: (opts && opts.body) || '', tag: (opts && opts.tag) || '' });
    this.close = function () {};
  }
  FakeNotification.permission = permission || 'default';
  FakeNotification.requestPermission = function () {
    _notes.push({ via: 'request' });
    if (requestResult) FakeNotification.permission = requestResult;
    return Promise.resolve(requestResult || FakeNotification.permission);
  };
  globalThis.Notification = FakeNotification;
}
function removeNotification() { delete globalThis.Notification; }
function reset() {
  fake.calls.length = 0;
  fake.selectRows = [];
  fake.tableRows = {};
  fake.tableRows.profiles = [];
  fake.selectError = null;
  _store = {};
  _els = {};
  logs.length = 0;
  _notes = [];
  badgeCalls = [];
  clearBadgeCalls = [];
  removeBadge();
  removeNotification();
  if (window.navigator.serviceWorker) delete window.navigator.serviceWorker;
  document.title = 'ARCANA LIVE — 아르카나 라이브';
  app.state.chats = {};
  app.state.currentUser = null;
  app.state.users = [];
  app.state.rooms = [];
  app.currentRoomId = null;
  app.chatChannel = null;
  app.adminUserId = null;
  app.speakerQueue = [];
  app._staffQueueLastCount = null;
  app._staffQueueLastIds = [];
  app._staffQueueSyncing = false;
  app._staffMiniReturnView = '';
  app._staffMiniDrag = null;
  app._staffMiniJustDragged = false;
  app._staffSwRegistering = false;
  app._initializing = false;
  app._enterRoomBusy = false;
  app._queueSyncBusy = false;
  app._callPopupShowingKey = '';
  app._callPopupRoomId = '';
  // 화면 상태: 방 화면 숨김, 로비 표시
  document.getElementById('roomView').classList.add('hidden');
  document.getElementById('lobbyView').classList.remove('hidden');
  document.getElementById('staffQueueMiniDock').classList.add('hidden');
  document.getElementById('staffQueueMiniBadge').classList.add('hidden');
  document.getElementById('staffAlertRow').classList.remove('hidden');
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function setupClient() {
  app.state.users = [{ id: 'u-client', name: '내담자', role: 'client', coins: 10, email: 'c@x.kr' }];
  app.state.currentUser = 'u-client';
}
function setupCounselor() {
  app.state.users = [{ id: 'u-host', name: '상담사', role: 'counselor', coins: 0, email: 'h@x.kr' }];
  app.state.currentUser = 'u-host';
}
function setupAdmin() {
  app.state.users = [{ id: 'u-admin', name: '유진', role: 'admin', coins: 0, email: 'a@x.kr' }];
  app.state.currentUser = 'u-admin';
  app.adminUserId = 'u-admin';
}
function qRow(id, nickname, status, createdAt) {
  return { id: id, nickname: nickname, status: status || 'waiting', created_at: createdAt || '2026-12-21T00:00:00Z', counselor: '상담사', room_id: 'room-on' };
}
function tick(n) {
  var p = Promise.resolve();
  var count = n || 20;
  for (var i = 0; i < count; i++) p = p.then(function () {});
  return p;
}
"""

SCENARIOS = {
    "대기 숫자 배지·탭 제목: 상담사 화면에서 대기 인원에 맞춰 바뀐다": r"""
reset(); setupCounselor(); installBadge();
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
globalThis.__two = {
  badgeCalls: badgeCalls.slice(), clearBadgeCalls: clearBadgeCalls.slice(),
  title: document.title, miniBadge: el('staffQueueMiniBadge').textContent,
  miniHidden: el('staffQueueMiniBadge').classList.contains('hidden')
};
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'done')];
app.renderSpeakerQueue();
globalThis.__one = {
  badgeCalls: badgeCalls.slice(), title: document.title,
  miniBadge: el('staffQueueMiniBadge').textContent,
  miniHidden: el('staffQueueMiniBadge').classList.contains('hidden')
};
app.speakerQueue = [qRow('q1', '별빛', 'done')];
app.renderSpeakerQueue();
globalThis.__zero = {
  clearBadgeCalls: clearBadgeCalls.slice(), title: document.title,
  miniHidden: el('staffQueueMiniBadge').classList.contains('hidden')
};
globalThis.__res = { two: globalThis.__two, one: globalThis.__one, zero: globalThis.__zero };
globalThis.__done = true;
""",
    "배지 미지원·오류 브라우저에서도 탭 제목은 안전하게 바뀐다": r"""
reset(); setupCounselor();
var noSupportThrow = false;
try { app.speakerQueue = [qRow('q1', '별빛', 'waiting')]; app.renderSpeakerQueue(); } catch (e) { noSupportThrow = String(e); }
var noSupportTitle = document.title;
installBadge({ throwOnSet: true, throwOnClear: true });
var throwErr = false;
try { app.renderSpeakerQueue(); app.speakerQueue = []; app.renderSpeakerQueue(); } catch (e) { throwErr = String(e); }
globalThis.__res = { noSupportThrow: noSupportThrow, noSupportTitle: noSupportTitle, throwErr: throwErr };
globalThis.__done = true;
""",
    "내담자 화면에서는 배지·탭 제목 숫자가 뜨지 않는다": r"""
reset(); setupClient(); installBadge();
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
globalThis.__res = {
  badgeCalls: badgeCalls.slice(), clearBadgeCalls: clearBadgeCalls.length,
  title: document.title, miniHidden: el('staffQueueMiniBadge').classList.contains('hidden')
};
globalThis.__done = true;
""",
    "관리자도 대기 숫자 배지·탭 제목이 적용된다": r"""
reset(); setupAdmin(); installBadge();
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting'), qRow('q3', '햇살', 'called')];
app.renderSpeakerQueue();
globalThis.__res = { badgeCalls: badgeCalls.slice(), title: document.title, miniBadge: el('staffQueueMiniBadge').textContent };
globalThis.__done = true;
""",
    "상단 알림: 새 신청으로 대기 인원이 늘면 service worker 의 showNotification 을 먼저 쓴다": r"""
reset(); setupCounselor(); installBadge(); installNotification('granted');
var swShown = [];
window.navigator.serviceWorker = {
  getRegistration: function () {
    return Promise.resolve({
      showNotification: function (title, opts) { swShown.push({ title: title, body: (opts && opts.body) || '', tag: (opts && opts.tag) || '' }); return Promise.resolve(); }
    });
  },
  register: function () { return Promise.resolve({}); }
};
globalThis.__done = false;
// 첫 동기화(기준선): 알림이 오면 안 된다.
app.speakerQueue = [qRow('q1', '별빛', 'waiting')];
app.renderSpeakerQueue();
globalThis.__baselineNotes = _notes.length;
// 새 신청이 들어와 2명이 된다.
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
tick(10).then(function () {
  globalThis.__res = {
    baselineNotes: globalThis.__baselineNotes, swShown: swShown, notes: _notes.slice(),
    badgeCalls: badgeCalls.slice(), title: document.title
  };
  globalThis.__done = true;
});
""",
    "상단 알림: service worker 가 없거나 실패하면 new Notification 으로 대신 띄운다": r"""
reset(); setupCounselor(); installNotification('granted');
globalThis.__done = false;
app.speakerQueue = [qRow('q1', '별빛', 'waiting')];
app.renderSpeakerQueue();
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
tick(10).then(function () {
  globalThis.__res = { notes: _notes.slice() };
  globalThis.__done = true;
});
""",
    "상단 알림: 권한이 없으면(default/denied) 띄우지 않는다": r"""
reset(); setupCounselor(); installNotification('default');
app.speakerQueue = [qRow('q1', '별빛', 'waiting')];
app.renderSpeakerQueue();
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
var defaultCount = _notes.length;
Notification.permission = 'denied';
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting'), qRow('q3', '햇살', 'waiting')];
app.renderSpeakerQueue();
globalThis.__res = { defaultCount: defaultCount, deniedCount: _notes.length };
globalThis.__done = true;
""",
    "상단 알림: 인원이 그대로거나 줄어들면(부르기·완료) 띄우지 않는다": r"""
reset(); setupCounselor(); installNotification('granted');
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
// 한 명을 불러도(called) 줄 인원은 그대로 2명
app.speakerQueue = [qRow('q1', '별빛', 'called'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
var sameCount = _notes.length;
// 한 명 완료(done) → 1명
app.speakerQueue = [qRow('q1', '별빛', 'done'), qRow('q2', '달빛', 'waiting')];
app.renderSpeakerQueue();
globalThis.__res = { sameCount: sameCount, afterDoneCount: _notes.length };
globalThis.__done = true;
""",
    "loadSpeakerQueue: 첫 읽기는 기준선만 잡고, 다음 읽기에서 새 신청을 알린다": r"""
reset(); setupCounselor(); installBadge(); installNotification('granted');
fake.tableRows.speaker_queue = [qRow('q1', '별빛', 'waiting')];
globalThis.__done = false;
app.loadSpeakerQueue().then(function () { return tick(20); }).then(function () {
  globalThis.__afterFirst = { notes: _notes.slice(), badgeCalls: badgeCalls.slice(), title: document.title };
  fake.tableRows.speaker_queue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting')];
  return app.loadSpeakerQueue().then(function () { return tick(30); });
}).then(function () {
  globalThis.__res = {
    afterFirst: globalThis.__afterFirst, notes: _notes.slice(),
    badgeCalls: badgeCalls.slice(), title: document.title
  };
  globalThis.__done = true;
});
""",
    "알림 켜기 버튼: default → 누르면 권한을 요청하고 granted 로 바뀐다": r"""
reset(); setupCounselor(); installNotification('default', 'granted');
globalThis.__done = false;
app.renderSpeakerQueue();
globalThis.__before = {
  btnText: el('staffAlertEnableBtn').textContent,
  disabled: el('staffAlertEnableBtn').disabled,
  state: el('staffAlertState').textContent
};
Promise.resolve(app.enableStaffQueueAlerts()).then(function (ok) {
  return tick(5).then(function () {
    globalThis.__res = {
      before: globalThis.__before, ok: ok, notes: _notes.slice(),
      btnText: el('staffAlertEnableBtn').textContent,
      disabled: el('staffAlertEnableBtn').disabled,
      state: el('staffAlertState').textContent,
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "알림 켜기 버튼: 내담자는 권한을 요청할 수 없고, granted 면 안내 문구가 바뀐다": r"""
reset(); setupClient(); installNotification('default', 'granted');
var clientResult = app.enableStaffQueueAlerts();
var clientNotes = _notes.length;
reset(); setupCounselor(); installNotification('granted');
app.renderSpeakerQueue();
globalThis.__res = {
  clientResult: clientResult, clientNotes: clientNotes,
  btnText: el('staffAlertEnableBtn').textContent,
  disabled: el('staffAlertEnableBtn').disabled,
  state: el('staffAlertState').textContent
};
globalThis.__done = true;
""",
    "작게 줄이기: 상담방에서 접으면 미니 동그라미만 남고 대기 숫자 배지가 실시간으로 바뀐다": r"""
reset(); setupCounselor(); installBadge();
el('roomView').classList.remove('hidden');
el('lobbyView').classList.add('hidden');
app.currentRoomId = 'room-on';
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting'), qRow('q3', '햇살', 'waiting')];
var collapsed = app.collapseToStaffMini();
globalThis.__collapsed = {
  ok: collapsed,
  roomHidden: el('roomView').classList.contains('hidden'),
  lobbyHidden: el('lobbyView').classList.contains('hidden'),
  dockHidden: el('staffQueueMiniDock').classList.contains('hidden'),
  badge: el('staffQueueMiniBadge').textContent,
  badgeHidden: el('staffQueueMiniBadge').classList.contains('hidden'),
  title: document.title
};
// 미니 상태에서 대기 인원이 늘면 배지가 바로 바뀐다.
app.speakerQueue = [qRow('q1', '별빛', 'waiting'), qRow('q2', '달빛', 'waiting'), qRow('q3', '햇살', 'waiting'), qRow('q4', '구름', 'waiting'), qRow('q5', '바람', 'waiting')];
app.renderSpeakerQueue();
globalThis.__updated = {
  badge: el('staffQueueMiniBadge').textContent,
  dockHidden: el('staffQueueMiniDock').classList.contains('hidden'),
  title: document.title
};
// 미니 아이콘을 한 번 누르면 원래 화면으로 펼쳐진다.
var expanded = app.expandStaffMiniOnClick();
globalThis.__res = {
  collapsed: globalThis.__collapsed, updated: globalThis.__updated, expanded: expanded,
  roomHiddenAfter: el('roomView').classList.contains('hidden'),
  lobbyHiddenAfter: el('lobbyView').classList.contains('hidden'),
  dockHiddenAfter: el('staffQueueMiniDock').classList.contains('hidden')
};
globalThis.__done = true;
""",
    "작게 줄이기: 로비에서 접으면 펼칠 때 로비로 돌아오고, 내담자는 접을 수 없다": r"""
reset(); setupAdmin(); installBadge();
el('roomView').classList.add('hidden');
el('lobbyView').classList.remove('hidden');
var adminCollapsed = app.collapseToStaffMini();
var lobbyHiddenMini = el('lobbyView').classList.contains('hidden');
app.expandStaffMini();
globalThis.__admin = {
  collapsed: adminCollapsed, lobbyHiddenMini: lobbyHiddenMini,
  lobbyHiddenAfter: el('lobbyView').classList.contains('hidden'),
  roomHiddenAfter: el('roomView').classList.contains('hidden'),
  dockHiddenAfter: el('staffQueueMiniDock').classList.contains('hidden')
};
reset(); setupClient(); installBadge();
el('roomView').classList.remove('hidden');
el('lobbyView').classList.add('hidden');
var clientCollapsed = app.collapseToStaffMini();
globalThis.__res = {
  admin: globalThis.__admin, clientCollapsed: clientCollapsed,
  clientRoomHidden: el('roomView').classList.contains('hidden'),
  clientDockHidden: el('staffQueueMiniDock').classList.contains('hidden')
};
globalThis.__done = true;
""",
    "미니 동그라미 드래그: 끌면 위치가 옮겨지고, 끌고 난 클릭은 펼쳐지지 않는다": r"""
reset(); setupCounselor(); installBadge();
el('roomView').classList.remove('hidden');
app.collapseToStaffMini();
app.beginStaffMiniDrag({ clientX: 300, clientY: 580 });
app.moveStaffMiniDrag({ clientX: 140, clientY: 260 });
app.endStaffMiniDrag();
globalThis.__afterDrag = {
  left: el('staffQueueMiniDock').style.left, top: el('staffQueueMiniDock').style.top,
  right: el('staffQueueMiniDock').style.right, bottom: el('staffQueueMiniDock').style.bottom,
  justDragged: app._staffMiniJustDragged
};
var blocked = app.expandStaffMiniOnClick();
globalThis.__blocked = { result: blocked, dockHidden: el('staffQueueMiniDock').classList.contains('hidden') };
var second = app.expandStaffMiniOnClick();
globalThis.__res = {
  afterDrag: globalThis.__afterDrag, blocked: globalThis.__blocked, second: second,
  dockHiddenAfter: el('staffQueueMiniDock').classList.contains('hidden'),
  roomHiddenAfter: el('roomView').classList.contains('hidden')
};
globalThis.__done = true;
""",
    "역할별 버튼 표시: '작게 줄이기' 버튼은 상담사·관리자에게만 보인다": r"""
reset(); setupCounselor();
app.applyRoomRoleLayout();
var staffMiniHidden = el('roomMiniBtn').classList.contains('hidden');
reset(); setupClient();
app.applyRoomRoleLayout();
var clientMiniHidden = el('roomMiniBtn').classList.contains('hidden');
globalThis.__res = { staffMiniHidden: staffMiniHidden, clientMiniHidden: clientMiniHidden };
globalThis.__done = true;
""",
    "서비스 워커 등록: register('./sw.js') 를 안전하게 부른다": r"""
reset(); setupCounselor();
var regUrls = [];
window.navigator.serviceWorker = { register: function (url) { regUrls.push(url); return Promise.resolve({}); } };
var withSw = app.registerStaffServiceWorker();
var again = app.registerStaffServiceWorker();
delete window.navigator.serviceWorker;
var withoutSw = app.registerStaffServiceWorker();
globalThis.__res = { withSw: withSw, again: again, withoutSw: withoutSw, regUrls: regUrls };
globalThis.__done = true;
""",
}

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)


def drain():
    for _ in range(800):
        if ctx.eval("globalThis.__done === true"):
            return True
        ctx.execute_pending_job()
    return False


res = {}
for name, code in SCENARIOS.items():
    ctx.eval("globalThis.__done = false; globalThis.__res = null;")
    ctx.eval(code)
    if ctx.eval("globalThis.__done === true || globalThis.__res !== null"):
        ok = True
    else:
        ok = drain()
    res[name] = json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None

checks = []

# ── 마크업·스타일·배포 설정 ──────────────────────────────────────────────
checks.append(("앱 제목 기본값은 'ARCANA LIVE — 아르카나 라이브'", "<title>ARCANA LIVE — 아르카나 라이브</title>" in html, None))
checks.append(("미니 동그라미(#staffQueueMiniDock·#staffQueueMiniBtn·#staffQueueMiniBadge) 마크업이 있다",
               'id="staffQueueMiniDock"' in html and 'id="staffQueueMiniBtn"' in html and 'id="staffQueueMiniBadge"' in html, None))
checks.append(("미니 동그라미는 64×64px 둥근 원형·다크 금박 스타일 CSS 를 쓴다",
               "#staffQueueMiniDock {" in html and "width: 64px;" in html and "height: 64px;" in html and "border-radius: 9999px;" in html
               and "border: 2px solid rgba(231, 199, 122, 0.88)" in html and "radial-gradient(circle at 30% 22%, #3b3060" in html, None))
checks.append(("미니 동그라미 숫자 배지는 빨간/금색 원형 배지다",
               "#staffQueueMiniBadge {" in html and "border-radius: 9999px;" in html and "#e5484d" in html and "#e7c77a" in html, None))
checks.append(("미니 아이콘 클릭 → app.expandStaffMiniOnClick(), 드래그 핸들러 연결",
               'onclick="app.expandStaffMiniOnClick()"' in html and 'onpointerdown="app.beginStaffMiniDrag(event)"' in html
               and 'onpointermove="app.moveStaffMiniDrag(event)"' in html and 'onpointerup="app.endStaffMiniDrag(event)"' in html, None))
checks.append(("'🔘 작게 줄이기' 버튼이 상담방(roomMiniBtn)·로비(lobbyMiniBtn)에 있다",
               'id="roomMiniBtn"' in html and 'id="lobbyMiniBtn"' in html and html.count("🔘 작게 줄이기") >= 2
               and 'onclick="app.collapseToStaffMini()"' in html, None))
checks.append(("상담방 안에 알림 권한 켜기 버튼(#staffAlertEnableBtn)이 있다",
               'id="staffAlertEnableBtn"' in html and 'onclick="app.enableStaffQueueAlerts()"' in html and 'id="staffAlertState"' in html
               and 'id="roomQueuePanel"' in html and html.find('id="staffAlertEnableBtn"') > html.find('id="roomQueuePanel"'), None))
checks.append(("setAppBadge / clearAppBadge 를 안전하게 호출한다",
               "navigator.setAppBadge(n)" in html and "navigator.clearAppBadge()" in html
               and "typeof navigator.setAppBadge === 'function'" in html and "typeof navigator.clearAppBadge === 'function'" in html, None))
checks.append(("상단 알림은 registration.showNotification 우선, 없으면 new Notification",
               "reg.showNotification(title, options)" in html and "new Notification(title, options)" in html
               and "navigator.serviceWorker.register('./sw.js')" in html, None))
checks.append(("상단 알림 제목 형식: '아르카나 라이브 · 상담 대기 N명'",
               "'아르카나 라이브 · 상담 대기 ' + n + '명'" in html, None))
checks.append(("서비스 워커 파일 sw.js 가 있고 notificationclick 을 처리한다",
               bool(sw_js) and "notificationclick" in sw_js and "addEventListener('fetch'" not in sw_js, None))

# ── 1) 대기 숫자 배지·탭 제목 ────────────────────────────────────────────
a = res["대기 숫자 배지·탭 제목: 상담사 화면에서 대기 인원에 맞춰 바뀐다"]
checks.append(("대기 2명 → setAppBadge(2)", bool(a) and a["two"].get("badgeCalls") == [2], a["two"] if a else None))
checks.append(("대기 2명 → 탭 제목 '(2) ARCANA LIVE — 아르카나 라이브'", bool(a) and a["two"].get("title") == "(2) ARCANA LIVE — 아르카나 라이브", a["two"].get("title") if a else None))
checks.append(("대기 2명 → 미니 배지 '2' 표시", bool(a) and a["two"].get("miniBadge") == "2" and a["two"].get("miniHidden") is False, a["two"] if a else None))
checks.append(("완료 1명을 빼면 1명 → setAppBadge(1)·제목 '(1)'", bool(a) and a["one"].get("badgeCalls") == [2, 1] and a["one"].get("title") == "(1) ARCANA LIVE — 아르카나 라이브", a["one"] if a else None))
checks.append(("대기 0명 → clearAppBadge()·원래 제목·미니 배지 숨김",
               bool(a) and len(a["zero"].get("clearBadgeCalls")) == 1 and a["zero"].get("title") == "ARCANA LIVE — 아르카나 라이브"
               and a["zero"].get("miniHidden") is True, a["zero"] if a else None))

b = res["배지 미지원·오류 브라우저에서도 탭 제목은 안전하게 바뀐다"]
checks.append(("setAppBadge 가 없어도 오류 없이 탭 제목을 바꾼다",
               bool(b) and b.get("noSupportThrow") is False and b.get("noSupportTitle") == "(1) ARCANA LIVE — 아르카나 라이브", b))
checks.append(("setAppBadge/clearAppBadge 가 던져도 앱이 멈추지 않는다", bool(b) and b.get("throwErr") is False, b))

c = res["내담자 화면에서는 배지·탭 제목 숫자가 뜨지 않는다"]
checks.append(("내담자 화면은 setAppBadge 를 부르지 않는다", bool(c) and c.get("badgeCalls") == [], c))
checks.append(("내담자 화면 탭 제목은 원래 제목 그대로", bool(c) and c.get("title") == "ARCANA LIVE — 아르카나 라이브", c))
checks.append(("내담자 화면 미니 배지는 숨김 상태", bool(c) and c.get("miniHidden") is True, c))

d = res["관리자도 대기 숫자 배지·탭 제목이 적용된다"]
checks.append(("관리자(admin)도 setAppBadge(3)·제목 '(3)'·미니 배지 '3'",
               bool(d) and d.get("badgeCalls") == [3] and d.get("title") == "(3) ARCANA LIVE — 아르카나 라이브" and d.get("miniBadge") == "3", d))

# ── 2) 상단 알림 ─────────────────────────────────────────────────────────
e = res["상단 알림: 새 신청으로 대기 인원이 늘면 service worker 의 showNotification 을 먼저 쓴다"]
checks.append(("첫 기준선(1명)에서는 알림을 보내지 않는다", bool(e) and e.get("baselineNotes") == 0, e))
checks.append(("2명으로 늘면 showNotification 을 1건 부른다", bool(e) and len(e.get("swShown", [])) == 1, e.get("swShown") if e else None))
checks.append(("알림 제목은 '아르카나 라이브 · 상담 대기 2명'", bool(e) and e["swShown"] and e["swShown"][0].get("title") == "아르카나 라이브 · 상담 대기 2명", e["swShown"] if e else None))
checks.append(("알림 본문에 새 신청자 '달빛' 안내가 들어간다", bool(e) and e["swShown"] and "달빛님이 새로 신청했어요." in e["swShown"][0].get("body", ""), e["swShown"] if e else None))
checks.append(("showNotification 을 쓰면 new Notification 으로 중복 띄우지 않는다", bool(e) and len(e.get("notes", [])) == 0, e.get("notes") if e else None))
checks.append(("알림이 늘 때 배지·제목도 함께 갱신된다", bool(e) and e.get("badgeCalls") == [1, 2] and e.get("title") == "(2) ARCANA LIVE — 아르카나 라이브", e))

f = res["상단 알림: service worker 가 없거나 실패하면 new Notification 으로 대신 띄운다"]
checks.append(("service worker 가 없으면 new Notification 으로 1건 띄운다", bool(f) and len(f.get("notes", [])) == 1 and f["notes"][0].get("via") == "new", f.get("notes") if f else None))
checks.append(("대체 알림 제목·본문도 같은 형식이다",
               bool(f) and f["notes"] and f["notes"][0].get("title") == "아르카나 라이브 · 상담 대기 2명"
               and "달빛님이 새로 신청했어요." in f["notes"][0].get("body", ""), f.get("notes") if f else None))

g = res["상단 알림: 권한이 없으면(default/denied) 띄우지 않는다"]
checks.append(("권한이 default 면 알림을 띄우지 않는다", bool(g) and g.get("defaultCount") == 0, g))
checks.append(("권한이 denied 여도 알림을 띄우지 않는다", bool(g) and g.get("deniedCount") == 0, g))

h = res["상단 알림: 인원이 그대로거나 줄어들면(부르기·완료) 띄우지 않는다"]
checks.append(("부르기(called)로 상태만 바뀌면 알림이 없다", bool(h) and h.get("sameCount") == 0, h))
checks.append(("완료(done)로 인원이 줄면 알림이 없다", bool(h) and h.get("afterDoneCount") == 0, h))

i = res["loadSpeakerQueue: 첫 읽기는 기준선만 잡고, 다음 읽기에서 새 신청을 알린다"]
checks.append(("첫 loadSpeakerQueue 에서는 알림이 없고 배지·제목만 맞춘다",
               bool(i) and i["afterFirst"].get("notes") == [] and i["afterFirst"].get("badgeCalls") == [1]
               and i["afterFirst"].get("title") == "(1) ARCANA LIVE — 아르카나 라이브", i["afterFirst"] if i else None))
checks.append(("새 신청이 추가된 다음 loadSpeakerQueue 에서 알림 1건과 setAppBadge(2)",
               bool(i) and len(i.get("notes", [])) == 1 and i["notes"][0].get("title") == "아르카나 라이브 · 상담 대기 2명"
               and i.get("badgeCalls") == [1, 2] and i.get("title") == "(2) ARCANA LIVE — 아르카나 라이브", i))

j = res["알림 켜기 버튼: default → 누르면 권한을 요청하고 granted 로 바뀐다"]
checks.append(("누르기 전 버튼 문구는 '🔔 새 신청 알림 켜기'", bool(j) and j["before"].get("btnText") == "🔔 새 신청 알림 켜기" and j["before"].get("disabled") is False, j["before"] if j else None))
checks.append(("누르면 Notification.requestPermission() 을 부른다", bool(j) and j.get("ok") is True and any(n.get("via") == "request" for n in j.get("notes", [])), j))
checks.append(("granted 가 되면 버튼이 '🔔 새 신청 알림 켜짐' 으로 바뀌고 안내가 뜬다",
               bool(j) and j.get("btnText") == "🔔 새 신청 알림 켜짐" and j.get("disabled") is True
               and "상단 알림으로 알려 드려요" in j.get("state", ""), j))

k = res["알림 켜기 버튼: 내담자는 권한을 요청할 수 없고, granted 면 안내 문구가 바뀐다"]
checks.append(("내담자가 enableStaffQueueAlerts 를 불러도 권한을 요청하지 않는다", bool(k) and k.get("clientResult") is False and k.get("clientNotes") == 0, k))
checks.append(("이미 granted 면 권한 요청 없이 '켜짐' 상태로 표시된다", bool(k) and k.get("btnText") == "🔔 새 신청 알림 켜짐" and k.get("disabled") is True, k))

# ── 3) 작게 줄이기 미니 동그라미 ─────────────────────────────────────────
l = res["작게 줄이기: 상담방에서 접으면 미니 동그라미만 남고 대기 숫자 배지가 실시간으로 바뀐다"]
checks.append(("상담방에서 작게 줄이기 → 상담방·로비가 접히고 미니 동그라미가 보인다",
               bool(l) and l["collapsed"].get("ok") is True and l["collapsed"].get("roomHidden") is True
               and l["collapsed"].get("lobbyHidden") is True and l["collapsed"].get("dockHidden") is False, l["collapsed"] if l else None))
checks.append(("접힌 미니 아이콘에 현재 대기 인원 '3' 이 보인다",
               bool(l) and l["collapsed"].get("badge") == "3" and l["collapsed"].get("badgeHidden") is False
               and l["collapsed"].get("title") == "(3) ARCANA LIVE — 아르카나 라이브", l["collapsed"] if l else None))
checks.append(("미니 상태에서 대기 인원이 5명으로 늘면 배지가 '5' 로 바로 바뀐다",
               bool(l) and l["updated"].get("badge") == "5" and l["updated"].get("dockHidden") is False
               and l["updated"].get("title") == "(5) ARCANA LIVE — 아르카나 라이브", l["updated"] if l else None))
checks.append(("미니 아이콘을 한 번 누르면 상담방으로 바로 펼쳐지고 미니 아이콘은 숨는다",
               bool(l) and l.get("expanded") is True and l.get("roomHiddenAfter") is False
               and l.get("lobbyHiddenAfter") is True and l.get("dockHiddenAfter") is True, l))

m = res["작게 줄이기: 로비에서 접으면 펼칠 때 로비로 돌아오고, 내담자는 접을 수 없다"]
checks.append(("관리자가 로비에서 접기 → 로비가 접히고 미니가 보인다", bool(m) and m["admin"].get("collapsed") is True and m["admin"].get("lobbyHiddenMini") is True, m["admin"] if m else None))
checks.append(("펼치면 로비로 돌아오고 미니 아이콘은 숨는다",
               bool(m) and m["admin"].get("lobbyHiddenAfter") is False and m["admin"].get("roomHiddenAfter") is True and m["admin"].get("dockHiddenAfter") is True, m["admin"] if m else None))
checks.append(("내담자는 작게 줄이기를 할 수 없다(화면 그대로·미니 숨김)",
               bool(m) and m.get("clientCollapsed") is False and m.get("clientRoomHidden") is False and m.get("clientDockHidden") is True, m))

n = res["미니 동그라미 드래그: 끌면 위치가 옮겨지고, 끌고 난 클릭은 펼쳐지지 않는다"]
checks.append(("드래그하면 미니 동그라미가 손가락 위치를 따라 이동한다(오른쪽·아래 고정 해제)",
               bool(n) and n["afterDrag"].get("left") == "122px" and n["afterDrag"].get("top") == "238px"
               and n["afterDrag"].get("right") == "auto" and n["afterDrag"].get("bottom") == "auto", n["afterDrag"] if n else None))
checks.append(("끌고 난 직후의 클릭은 펼쳐지지 않는다", bool(n) and n["blocked"].get("result") is False and n["blocked"].get("dockHidden") is False, n["blocked"] if n else None))
checks.append(("그다음 클릭에 펼쳐지고 미니 아이콘은 숨는다",
               bool(n) and n.get("second") is True and n.get("dockHiddenAfter") is True and n.get("roomHiddenAfter") is False, n))

o = res["역할별 버튼 표시: '작게 줄이기' 버튼은 상담사·관리자에게만 보인다"]
checks.append(("상담사에게 roomMiniBtn 이 보인다", bool(o) and o.get("staffMiniHidden") is False, o))
checks.append(("내담자에게 roomMiniBtn 이 숨겨진다", bool(o) and o.get("clientMiniHidden") is True, o))

p = res["서비스 워커 등록: register('./sw.js') 를 안전하게 부른다"]
checks.append(("serviceWorker 가 있으면 ./sw.js 를 한 번 등록한다", bool(p) and p.get("withSw") is True and p.get("again") is True and p.get("regUrls") == ["./sw.js"], p))
checks.append(("serviceWorker 가 없어도 오류 없이 넘어간다", bool(p) and p.get("withoutSw") is False, p))

passed = 0
for name, ok, extra in checks:
    if ok:
        passed += 1
        print("통과 ", name)
    else:
        print("실패 ", name, "→", extra)
print()
print("총 %d개 · 실패 %d개" % (len(checks), len(checks) - passed))
sys.exit(0 if passed == len(checks) else 1)
