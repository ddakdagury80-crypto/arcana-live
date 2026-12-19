# -*- coding: utf-8 -*-
# 🚪 로그아웃 시 상담방 유지 + '부재중(away)' 상태 — 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_상담방_부재중_상태_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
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
    style: { setProperty: function () {}, background: '' },
    textContent: '', innerHTML: '', value: '', checked: false, dataset: {},
    scrollTop: 0, scrollHeight: 0, clientHeight: 0, disabled: false,
    addEventListener: function () {}, scrollIntoView: function () {}, appendChild: function () {}, focus: function () {},
    querySelectorAll: function () { return []; }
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
var logs = [];
var alert = function (m) { logs.push('alert:' + m); };
var confirm = function () { return true; };
var Blob = function () {};
var URL = { createObjectURL: function () { return 'blob:x'; } };
window.addEventListener = function () {};
window.scrollTo = function () {};
window.matchMedia = function () { return { matches: false }; };
window.navigator = { standalone: false };
window.location = { hash: '', search: '', href: 'https://ddakdagury80-crypto.github.io/arcana-live/', hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/' };
var _seq = 0;
window.crypto = {
  randomUUID: function () { _seq++; return '00000000-0000-4000-8000-' + ('000000000000' + _seq).slice(-12); },
  getRandomValues: function (arr) { for (var i = 0; i < arr.length; i++) arr[i] = (i * 37 + 11) % 256; return arr; }
};

var fetch = function (url, opt) {
  fake.fetchCalls.push({ url: url, body: opt && opt.body ? JSON.parse(opt.body) : null, keepalive: !!(opt && opt.keepalive) });
  return Promise.resolve({ ok: true, json: function () { return Promise.resolve({}); }, text: function () { return Promise.resolve(''); } });
};

var fake = {
  calls: [],
  fetchCalls: [],
  tableRows: {},
  rpcResult: null,
  maybeSingleResult: null,
  broadcastHandlers: {},
  channelObj: null,
  auth: {
    session: null,
    getSession: function () { return Promise.resolve({ data: { session: fake.auth.session } }); },
    signInAnonymously: function () {
      fake.auth.session = { user: { id: 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', is_anonymous: true }, access_token: 'anon-token' };
      return Promise.resolve({ data: { user: fake.auth.session.user, session: fake.auth.session }, error: null });
    },
    signOut: function () { fake.calls.push({ kind: 'auth', name: 'signOut' }); fake.auth.session = null; return Promise.resolve({}); },
    onAuthStateChange: function () {},
    signInWithPassword: function () { return Promise.resolve({ data: null, error: { message: 'no' } }); }
  },
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    if (fake.rpcResult && typeof fake.rpcResult === 'function') return Promise.resolve(fake.rpcResult(name, args));
    return Promise.resolve({ data: { ok: true }, error: null });
  },
  channel: function (name) {
    var ch = {
      on: function (kind, filter, cb) {
        if (kind === 'postgres_changes') fake.pgHandler = cb;
        else if (kind === 'broadcast' && filter && filter.event) fake.broadcastHandlers[filter.event] = cb;
        return ch;
      },
      subscribe: function () { return ch; },
      send: function (p) { fake.calls.push({ kind: 'broadcast', payload: p }); return Promise.resolve(); }
    };
    fake.channelObj = ch;
    return ch;
  },
  removeChannel: function () { return Promise.resolve(); },
  from: function (table) {
    var q = {
      _table: table, _op: null, _filters: {},
      select: function (cols) { this._op = 'select'; this._cols = cols; fake.calls.push({ kind: 'select', table: table, cols: cols }); return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows, opts) { fake.calls.push({ kind: 'upsert', table: table, rows: rows, opts: opts }); return Promise.resolve({ data: null, error: null }); },
      update: function () { this._op = 'update'; return this; },
      delete: function () { this._op = 'delete'; fake.calls.push({ kind: 'delete', table: table }); return this; },
      eq: function (col, val) { this._filters[col] = val; return this; },
      maybeSingle: function () { return Promise.resolve(fake.maybeSingleResult || { data: null, error: null }); },
      then: function (res, rej) {
        var rows = fake.tableRows[table];
        var payload = { data: Array.isArray(rows) ? rows : [], error: null };
        return Promise.resolve(payload).then(res, rej);
      }
    };
    return q;
  }
};
window.supabase = { createClient: function () { return fake; } };
"""

BASE = r"""
function reset() {
  fake.calls.length = 0;
  fake.fetchCalls.length = 0;
  fake.tableRows = {};
  fake.rpcResult = null;
  fake.maybeSingleResult = null;
  fake.pgHandler = null;
  fake.broadcastHandlers = {};
  fake.channelObj = null;
  fake.auth.session = null;
  _store = {};
  _els = {};
  logs.length = 0;
  arcanaSession = null;
  arcanaSessionPromise = null;
  app.state.chats = {};
  app.state.currentUser = null;
  app.state.users = [];
  app.state.rooms = [];
  app.currentRoomId = null;
  app.chatChannel = null;
  app.roomsChannel = null;
  app.speakerQueue = [];
  app._loggingOut = false;
  app._roomStatusTimer = null;
  app._initializing = false;
  app.adminUserId = null;
  app.toast = function (m) { logs.push('toast:' + m); };
}
function el(id) { return document.getElementById(id); }
function findRpcs(name) {
  var out = [];
  for (var i = 0; i < fake.calls.length; i++) {
    if (fake.calls[i].kind === 'rpc' && fake.calls[i].name === name) out.push(fake.calls[i]);
  }
  return out;
}
function roomRow(r) {
  return {
    id: r.id, title: r.title || r.id, host_name: r.hostName, host_id: r.hostId,
    category: r.category || '종합 타로', price: r.price || 50, upright_only: false, spreads: '3',
    bg_style: r.bgStyle || '#fff', bg_image: r.bgImage || '', card_art: r.cardArt || '',
    status: r.status || 'waiting', status_at: r.statusAt || ''
  };
}
function setupLogoutRooms() {
  app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0, email: 'c@x' }];
  app.state.currentUser = 'u-host';
  app.state.rooms = [
    { id: 'room-own-a', title: '내 방 A', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: new Date().toISOString() },
    { id: 'room-own-b', title: '내 방 B', hostName: '유진', hostId: 'u-host', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' },
    { id: 'room-other', title: '남의 방', hostName: '다른상담사', hostId: 'u-other', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
  ];
  app.state.chats = { 'room-own-a': [{ sender: '시스템', text: '안녕' }], 'room-own-b': [] };
  localStorage.setItem(CHAT_SYNC_PREFIX + 'room-own-a', '[{"text":"안녕"}]');
  setRoomOwnerKey('room-own-a', 'owner-key-own-a-0123456789');
  setRoomOwnerKey('room-own-b', 'owner-key-own-b-0123456789');
  setRoomOwnerKey('room-other', 'owner-key-other-0123456789');
}
"""

SCENARIOS = {
    # 1) 상담사 로그아웃 — 방은 그대로 두고 본인 방만 '부재중'으로 저장
    "상담사가 로그아웃하면 본인 방을 지우지 않고 부재중으로 저장한다": r"""
reset(); setupLogoutRooms();
app.currentRoomId = null;
globalThis.__done = false;
app.logout().then(function () {
  var st = findRpcs('arcana_set_room_status');
  var byId = {};
  app.state.rooms.forEach(function (r) { byId[r.id] = r; });
  globalThis.__res = {
    closeCalls: findRpcs('arcana_close_room').length,
    statusCalls: st.map(function (c) { return { id: c.args.p_room_id, status: c.args.p_status, key: c.args.p_owner_key }; }),
    roomIds: app.state.rooms.map(function (r) { return r.id; }).sort(),
    statusA: byId['room-own-a'] ? byId['room-own-a'].status : null,
    statusB: byId['room-own-b'] ? byId['room-own-b'].status : null,
    statusOther: byId['room-other'] ? byId['room-other'].status : null,
    chatKept: !!(app.state.chats && app.state.chats['room-own-a']),
    localChatKept: localStorage.getItem(CHAT_SYNC_PREFIX + 'room-own-a') !== null,
    currentUser: app.state.currentUser,
    signOutCalls: fake.calls.filter(function (c) { return c.kind === 'auth' && c.name === 'signOut'; }).length,
    deleteCalls: fake.calls.filter(function (c) { return c.kind === 'delete'; }).length,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 2) 체험 모드 상담사 로그아웃 — 서버 방 상태를 건드리지 않는다
    "체험 모드 상담사 로그아웃은 서버 상태를 건드리지 않는다": r"""
reset();
app.state.users = [{ id: DEMO_ACCOUNT_IDS[0], name: '체험 상담사', role: 'counselor', demo: true, coins: 0 }];
app.state.currentUser = DEMO_ACCOUNT_IDS[0];
app.state.rooms = [
  { id: 'room-demo', title: '체험방', hostName: '체험 상담사', hostId: DEMO_ACCOUNT_IDS[0], category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: '' }
];
globalThis.__done = false;
app.logout().then(function () {
  globalThis.__res = {
    closeCalls: findRpcs('arcana_close_room').length,
    statusCalls: findRpcs('arcana_set_room_status').length,
    rooms: app.state.rooms.length,
    roomStatus: app.state.rooms[0] ? app.state.rooms[0].status : null,
    currentUser: app.state.currentUser
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 3) 내담자 로그아웃 — 방도 상태도 건드리지 않는다
    "내담자 로그아웃은 방과 상태를 건드리지 않는다": r"""
reset();
app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 0, email: 'b@x' }];
app.state.currentUser = 'u-client';
app.state.rooms = [
  { id: 'room-own-a', title: '상담사 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: '' }
];
setRoomOwnerKey('room-own-a', 'owner-key-own-a-0123456789');
globalThis.__done = false;
app.logout().then(function () {
  globalThis.__res = {
    closeCalls: findRpcs('arcana_close_room').length,
    statusCalls: findRpcs('arcana_set_room_status').length,
    rooms: app.state.rooms.length,
    roomStatus: app.state.rooms[0] ? app.state.rooms[0].status : null,
    currentUser: app.state.currentUser
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 4) 로그인하면 본인 부재중 방이 대기중/상담 중으로 돌아온다
    "상담사가 로그인하면 본인 부재중 방을 대기중 또는 상담 중으로 되돌린다": r"""
reset();
var rooms = [
  { id: 'room-away-wait', title: '부재중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, status: 'away', statusAt: '' },
  { id: 'room-away-called', title: '부른 내담자 있는 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, status: 'away', statusAt: '' },
  { id: 'room-wait', title: '이미 대기중', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, status: 'waiting', statusAt: '' },
  { id: 'room-other-away', title: '남의 부재중 방', hostName: '다른상담사', hostId: 'u-other', category: '연애', price: 50, status: 'away', statusAt: '' }
];
app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0, email: 'c@x' }];
fake.tableRows['rooms'] = rooms.map(roomRow);
fake.tableRows['speaker_queue'] = [{ id: 'q-1', nickname: '별빛', status: 'called', room_id: 'room-away-called' }];
setRoomOwnerKey('room-away-wait', 'owner-key-away-wait-012345');
setRoomOwnerKey('room-away-called', 'owner-key-away-called-0123');
var user = app.state.users[0];
globalThis.__done = false;
app.loginAsUser(user);
Promise.resolve().then(function () {}).then(function () {}).then(function () {}).then(function () {}).then(function () {});
var tries = 0;
var timer = setInterval(function () {}, 1);
""",

    # 5) 부재중 방에 상담사가 직접 들어가면 상태가 깨워진다
    "상담사가 부재중 방에 입장하면 대기중 또는 상담 중으로 바뀐다": r"""
reset();
app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0, email: 'c@x' }];
app.state.currentUser = 'u-host';
app.state.rooms = [
  { id: 'room-away', title: '부재중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, spreads: [3], bgStyle: '#fff', bgImage: '', cardArt: '', status: 'away', statusAt: '' }
];
app.state.chats = {};
setRoomOwnerKey('room-away', 'owner-key-room-away-0123456');
fake.tableRows['speaker_queue'] = [];
globalThis.__done = false;
app.openRoom('room-away', true).then(function () {
  var st = findRpcs('arcana_set_room_status');
  globalThis.__res = {
    status: app.state.rooms[0].status,
    calls: st.map(function (c) { return c.args.p_status; })
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 6) 부른 내담자가 남아 있는 부재중 방에 입장하면 '상담 중'
    "부른 내담자가 남아 있는 부재중 방에 입장하면 상담 중이 된다": r"""
reset();
app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0, email: 'c@x' }];
app.state.currentUser = 'u-host';
app.state.rooms = [
  { id: 'room-away', title: '부재중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, spreads: [3], bgStyle: '#fff', bgImage: '', cardArt: '', status: 'away', statusAt: '' }
];
app.state.chats = {};
setRoomOwnerKey('room-away', 'owner-key-room-away-0123456');
fake.tableRows['speaker_queue'] = [{ id: 'q-1', nickname: '별빛', status: 'called', room_id: 'room-away' }];
globalThis.__done = false;
app.openRoom('room-away', true).then(function () {
  var st = findRpcs('arcana_set_room_status');
  globalThis.__res = {
    status: app.state.rooms[0].status,
    calls: st.map(function (c) { return c.args.p_status; })
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 7) 로비 카드 배지·내담자 버튼 문구 (내담자 화면)
    "로비 카드에 상담 중·부재중·대기중 배지와 내담자 버튼 문구가 구분된다": r"""
reset();
app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 0, email: 'b@x' }];
app.state.currentUser = 'u-client';
app.state.rooms = [
  { id: 'room-c', title: '상담중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: new Date().toISOString() },
  { id: 'room-a', title: '부재중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'away', statusAt: '' },
  { id: 'room-w', title: '대기중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
];
app.renderLobby();
var g = el('roomListGrid').innerHTML;
globalThis.__res = { html: g };
""",

    # 8) 로비 카드 배지 (상담사 화면)
    "상담사 화면 로비 카드에도 부재중 배지가 보인다": r"""
reset();
app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0, email: 'c@x' }];
app.state.currentUser = 'u-host';
app.state.rooms = [
  { id: 'room-a', title: '부재중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'away', statusAt: '' },
  { id: 'room-c', title: '상담중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: new Date().toISOString() }
];
app.renderLobby();
globalThis.__res = { html: el('roomListGrid').innerHTML };
""",

    # 9) 상태 알림 문구 — 부재중
    "부재중 방 상태 알림은 상담사가 부재중이며 로그인 후 대기중으로 바뀐다고 안내한다": r"""
reset();
app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 0, email: 'b@x' }];
app.state.currentUser = 'u-client';
app.state.rooms = [
  { id: 'room-a', title: '부재중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, status: 'away', statusAt: '' },
  { id: 'room-c', title: '상담중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, status: 'counseling', statusAt: new Date().toISOString() },
  { id: 'room-w', title: '대기중 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, status: 'waiting', statusAt: '' }
];
app.notifyRoomStatus('room-a');
globalThis.__tAway = logs[logs.length - 1];
app.notifyRoomStatus('room-c');
globalThis.__tCounsel = logs[logs.length - 1];
app.notifyRoomStatus('room-w');
globalThis.__tWait = logs[logs.length - 1];
globalThis.__res = { away: globalThis.__tAway, counsel: globalThis.__tCounsel, wait: globalThis.__tWait };
""",

    # 10) pagehide 가드
    "이미 로그아웃 중이거나 부재중인 방은 pagehide가 대기중으로 덮어쓰지 않는다": r"""
reset();
app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0, email: 'c@x' }];
app.state.currentUser = 'u-host';
app.state.rooms = [{ id: 'room-a', title: '부재중 방', hostName: '유진', hostId: 'u-host', status: 'away', statusAt: '' }];
app.currentRoomId = 'room-a';
setRoomOwnerKey('room-a', 'owner-key-room-a-0123456789');
app._loggingOut = true;
app.markRoomWaitingOnExit();
var duringLogout = fake.fetchCalls.length;
app._loggingOut = false;
app.markRoomWaitingOnExit();
var awaySkip = fake.fetchCalls.length;
app.state.rooms[0].status = 'waiting';
app.markRoomWaitingOnExit();
var normal = fake.fetchCalls.length;
globalThis.__res = {
  duringLogout: duringLogout, awaySkip: awaySkip, normal: normal,
  body: fake.fetchCalls.length ? fake.fetchCalls[fake.fetchCalls.length - 1].body : null,
  keepalive: fake.fetchCalls.length ? fake.fetchCalls[fake.fetchCalls.length - 1].keepalive : null
};
""",

    # 11) roomIsAway·roomIsCounseling
    "부재중 방은 roomIsAway=true 이고 roomIsCounseling 은 언제나 false 다": r"""
reset();
var now = new Date().toISOString();
var old = new Date(Date.now() - 10 * 60 * 1000).toISOString();
globalThis.__res = {
  awayNow: app.roomIsAway({ status: 'away', statusAt: now }),
  awayCounseling: app.roomIsCounseling({ status: 'away', statusAt: now }),
  counselingNow: app.roomIsCounseling({ status: 'counseling', statusAt: now }),
  counselingOld: app.roomIsCounseling({ status: 'counseling', statusAt: old }),
  waitingAway: app.roomIsAway({ status: 'waiting' }),
  waitingCounseling: app.roomIsCounseling({ status: 'waiting', statusAt: now })
};
""",
}


ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)
ctx.eval(BASE)


def drain():
    for _ in range(5000):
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


# 4번 시나리오는 loginAsUser → refreshRoomsFromCloud 약속이 끝난 뒤 restore 가 돌므로
# 결과를 직접 기다려 기록한다.
SCEN_ORDER = list(SCENARIOS.keys())
for name in SCEN_ORDER:
    if name.startswith("상담사가 로그인하면"):
        code = SCENARIOS[name].replace(
            "var tries = 0;\nvar timer = setInterval(function () {}, 1);",
            """function finish() {
  var st = findRpcs('arcana_set_room_status');
  var byId = {};
  app.state.rooms.forEach(function (r) { byId[r.id] = r; });
  globalThis.__res = {
    statusCalls: st.map(function (c) { return { id: c.args.p_room_id, status: c.args.p_status, key: c.args.p_owner_key }; }),
    statuses: {
      awayWait: byId['room-away-wait'] ? byId['room-away-wait'].status : null,
      awayCalled: byId['room-away-called'] ? byId['room-away-called'].status : null,
      wait: byId['room-wait'] ? byId['room-wait'].status : null,
      otherAway: byId['room-other-away'] ? byId['room-other-away'].status : null
    }
  };
  globalThis.__done = true;
}
var n = 0;
function waitLoop() {
  n += 1;
  if (globalThis.__done === true) return;
  if (n > 60) { finish(); return; }
  Promise.resolve().then(waitLoop);
}
waitLoop();"""
        )
        res[name] = run(name, code)
    else:
        res[name] = run(name, SCENARIOS[name])

checks = []


def add(name, ok, detail=None):
    checks.append((name, bool(ok), detail))


a = res["상담사가 로그아웃하면 본인 방을 지우지 않고 부재중으로 저장한다"]
add("로그아웃해도 arcana_close_room 을 부르지 않는다 (방 삭제 없음)",
    a and a["closeCalls"] == 0 and a["deleteCalls"] == 0, a)
add("본인 방 2개만 p_status='away' 로 저장하고 남의 방은 건드리지 않는다",
    a and len(a["statusCalls"]) == 2
    and sorted([c["id"] for c in a["statusCalls"]]) == ["room-own-a", "room-own-b"]
    and all(c["status"] == "away" for c in a["statusCalls"]), a)
add("방 열쇠가 있는 기기에서는 열쇠를 함께 보낸다",
    a and all(c["key"] for c in a["statusCalls"]), a)
add("방 3개가 그대로 남아 있고 본인 방 상태가 로컬에서도 부재중이다",
    a and a["roomIds"] == ["room-other", "room-own-a", "room-own-b"]
    and a["statusA"] == "away" and a["statusB"] == "away"
    and a["statusOther"] == "waiting", a)
add("방 채팅(로컬 저장 포함)도 지우지 않는다",
    a and a["chatKept"] is True and a["localChatKept"] is True, a)
add("로그아웃 처리를 마치면 currentUser 가 비고 signOut 이 불린다",
    a and a["currentUser"] is None and a["signOutCalls"] == 1, a)

b = res["체험 모드 상담사 로그아웃은 서버 상태를 건드리지 않는다"]
add("체험 모드 로그아웃은 방 삭제·상태 변경 서버 호출이 모두 0이다",
    b and b["closeCalls"] == 0 and b["statusCalls"] == 0, b)
add("체험 모드 방은 그대로 남고 상태도 바뀌지 않는다",
    b and b["rooms"] == 1 and b["roomStatus"] == "counseling" and b["currentUser"] is None, b)

c = res["내담자 로그아웃은 방과 상태를 건드리지 않는다"]
add("내담자 로그아웃은 방 삭제·상태 변경 서버 호출이 0이고 방이 그대로다",
    c and c["closeCalls"] == 0 and c["statusCalls"] == 0 and c["rooms"] == 1
    and c["roomStatus"] == "counseling", c)

d = res["상담사가 로그인하면 본인 부재중 방을 대기중 또는 상담 중으로 되돌린다"]
add("로그인하면 본인 부재중 방 2개만 상태를 되돌린다",
    d and len(d["statusCalls"]) == 2
    and sorted([x["id"] for x in d["statusCalls"]]) == ["room-away-called", "room-away-wait"], d)
add("부른 내담자가 없는 방은 'waiting', 있는 방은 'counseling' 으로 되돌린다",
    d and {x["id"]: x["status"] for x in d["statusCalls"]} == {"room-away-wait": "waiting", "room-away-called": "counseling"}, d)
add("이미 대기중인 방과 남의 부재중 방은 건드리지 않는다",
    d and d["statuses"]["wait"] == "waiting" and d["statuses"]["otherAway"] == "away", d)
add("로컬 방 상태도 함께 바뀐다",
    d and d["statuses"]["awayWait"] == "waiting" and d["statuses"]["awayCalled"] == "counseling", d)

e = res["상담사가 부재중 방에 입장하면 대기중 또는 상담 중으로 바뀐다"]
add("부재중 방에 입장하면 상태가 waiting 으로 깨워진다",
    e and e["status"] == "waiting" and e["calls"] == ["waiting"], e)

f = res["부른 내담자가 남아 있는 부재중 방에 입장하면 상담 중이 된다"]
add("부른 내담자가 남아 있으면 입장 시 counseling 이 된다",
    f and f["status"] == "counseling" and f["calls"] == ["counseling"], f)

g = res["로비 카드에 상담 중·부재중·대기중 배지와 내담자 버튼 문구가 구분된다"]
gh = (g or {}).get("html", "")
add("로비 카드 배지에 ● 상담 중 / ○ 부재중 / 대기중 이 모두 구분되어 나온다",
    "● 상담 중" in gh and "○ 부재중" in gh and ">대기중<" in gh, gh[:600])
add("부재중 배지는 차분한 회색 계열 슬레이트 색이다",
    "bg-slate-100 text-slate-500 border border-slate-300 whitespace-nowrap\">○ 부재중" in gh, gh[:600])
add("내담자 버튼이 ● 현재 상담 중 / ○ 현재 부재중 / ○ 현재 대기 중 (상태 알림) 으로 구분된다",
    "● 현재 상담 중 (상태 알림)" in gh and "○ 현재 부재중 (상태 알림)" in gh
    and "○ 현재 대기 중 (상태 알림)" in gh, gh[:600])
add("부재중 방 버튼은 차분한 회색 계열이다",
    "bg-slate-100 text-slate-500 border border-slate-300 hover:bg-slate-200\">○ 현재 부재중 (상태 알림)" in gh, gh[:600])

h = res["상담사 화면 로비 카드에도 부재중 배지가 보인다"]
hh = (h or {}).get("html", "")
add("상담사 화면에도 ○ 부재중 과 ● 상담 중 배지가 보이고 입장 버튼이 있다",
    "○ 부재중" in hh and "● 상담 중" in hh and "1:1 타로 상담방 입장하기" in hh, hh[:600])

i = res["부재중 방 상태 알림은 상담사가 부재중이며 로그인 후 대기중으로 바뀐다고 안내한다"]
add("부재중 방 알림은 '상담사가 현재 부재중이에요. 로그인 후 대기중으로 바뀌면 신청할 수 있어요.' 라고 안내한다",
    i and "상담사가 현재 부재중이에요. 로그인 후 대기중으로 바뀌면 신청할 수 있어요." in i["away"], i)
add("상담 중·대기 중 알림 문구는 그대로 유지된다",
    i and "현재 상담 중이에요" in i["counsel"] and "현재 대기 중이에요" in i["wait"], i)

j = res["이미 로그아웃 중이거나 부재중인 방은 pagehide가 대기중으로 덮어쓰지 않는다"]
add("로그아웃 중(_loggingOut)에는 pagehide 가 대기중으로 덮어쓰지 않는다", j and j["duringLogout"] == 0, j)
add("부재중(away)인 방은 pagehide 가 대기중으로 덮어쓰지 않는다", j and j["awaySkip"] == 0, j)
add("일반 방은 예전처럼 keepalive 로 waiting 을 보낸다",
    j and j["normal"] == 1 and j["keepalive"] is True
    and j["body"] and j["body"].get("p_status") == "waiting" and j["body"].get("p_room_id") == "room-a", j)

k = res["부재중 방은 roomIsAway=true 이고 roomIsCounseling 은 언제나 false 다"]
add("부재중 방은 roomIsAway=true, roomIsCounseling=false 다",
    k and k["awayNow"] is True and k["awayCounseling"] is False, k)
add("최근 상담 중 방만 counseling 이고 오래된 핑·대기중은 false 다",
    k and k["counselingNow"] is True and k["counselingOld"] is False and k["waitingCounseling"] is False and k["waitingAway"] is False, k)

# ── HTML·JS 정적 점검 ───────────────────────────────────────────────────
logout_body = html[html.find('async logout() {'):html.find('getCurrentUser() {')]
cleanup_body = html[html.find('async cleanupCounselorRoomsOnLeave(user) {'):html.find('async logout() {')]
add("cleanupCounselorRoomsOnLeave 는 방을 지우지 않고 setRoomStatus(room.id, 'away') 만 부른다",
    "closeRoomInCloud" not in cleanup_body and "arcana_close_room" not in cleanup_body
    and "this.setRoomStatus(room.id, 'away')" in cleanup_body
    and "this.state.rooms = (this.state.rooms || []).filter" not in cleanup_body,
    cleanup_body[:600])
add("logout 은 방 닫기를 부르지 않고 상태 핑을 멈추며 _loggingOut 으로 감싼다",
    "closeRoomInCloud" not in logout_body and "stopRoomStatusPing()" in logout_body
    and "this._loggingOut = true" in logout_body and "this._loggingOut = false" in logout_body
    and "ensureArcanaSession()" in logout_body, logout_body[:800])
add("restoreAwayRoomsOnLogin 이 체험 모드 제외·본인 방·부른 내담자 기준으로 상태를 되돌린다",
    "async restoreAwayRoomsOnLogin(user)" in html
    and "user.demo" in html[html.find('async restoreAwayRoomsOnLogin(user)'):html.find('async cleanupCounselorRoomsOnLeave(user) {')]
    and "this.roomHasCalledClient(room.id) ? 'counseling' : 'waiting'" in html)
add("loginAsUser 와 init 이 restoreAwayRoomsOnLogin 을 부른다",
    html.count('restoreAwayRoomsOnLogin(') >= 4)
add("markRoomWaitingOnExit 에 _loggingOut 과 away 가드가 있다",
    "if (this._loggingOut) return;" in html
    and "if (exitingRoom && exitingRoom.status === 'away') return;" in html)
add("roomIsAway 와 away 를 배제하는 roomIsCounseling 이 있다",
    "roomIsAway(room) {" in html and "return Boolean(room && room.status === 'away');" in html
    and "this.roomIsAway(room) || room.status !== 'counseling'" in html)
add("notifyRoomStatus 가 부재중 문구를 따로 안내한다",
    "this.roomIsAway(room)" in html
    and "상담사가 현재 부재중이에요. 로그인 후 대기중으로 바뀌면 신청할 수 있어요." in html)
add("관리자 콘솔 방 목록에도 부재중 표시가 있다",
    "this.roomIsAway(r) ? '부재중' : (this.roomIsCounseling(r) ? '상담 중' : '대기중')" in html)

# ── 마이그레이션 SQL 정적 점검 ─────────────────────────────────────────
mig_path = os.path.join(ROOT, 'supabase', 'migrations', '20261219000012_상담방_부재중_상태.sql')
mig = open(mig_path, encoding='utf-8').read() if os.path.isfile(mig_path) else ''
add("마이그레이션이 arcana_set_room_status 의 허용 상태를 waiting·counseling·away 로 넓힌다",
    "create or replace function public.arcana_set_room_status(" in mig
    and "p_status not in ('waiting', 'counseling', 'away')" in mig
    and "returns jsonb" in mig and "security definer" in mig)
add("기존 보안·열쇠·관리자 검증을 그대로 유지한다",
    "public.arcana_is_admin()" in mig and "public.arcana_hash_key(p_owner_key)" in mig
    and "owner_key_hash" in mig and "'reason', 'not_found'" in mig
    and "'reason', 'forbidden'" in mig and "'reason', 'bad_status'" in mig
    and "'reason', 'bad_id'" in mig and "update public.rooms" in mig)
add("anon·authenticated 실행 권한을 주고 public 전체 권한은 거둔다",
    "revoke all on function public.arcana_set_room_status(text, text, text) from public;" in mig
    and "grant execute on function public.arcana_set_room_status(text, text, text) to anon, authenticated;" in mig)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest and rest[0] is not None:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print("\n총 %d개 · 실패 %d개" % (len(checks), fails))
sys.exit(1 if fails else 0)
