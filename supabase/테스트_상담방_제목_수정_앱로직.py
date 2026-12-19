# -*- coding: utf-8 -*-
# ✏️ 상담방 안에서 방 이름(제목) 바꾸기 — 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_상담방_제목_수정_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ────────────────────────────────────────────────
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
    textContent: '', innerHTML: '', value: '', checked: false, dataset: {},
    scrollTop: 0, scrollHeight: 0, clientHeight: 0,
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
var fetch = function () { return Promise.resolve({ ok: true, json: function () { return Promise.resolve({}); }, text: function () { return Promise.resolve(''); } }); };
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

// ── 서버(수파베이스) 흉내내기 ──────────────────────────────────────────
var fake = {
  calls: [],
  selectRows: [],
  selectError: null,
  deleteRows: [],
  deleteError: null,
  rpcResult: null,
  maybeSingleResult: null,
  pgHandler: null,
  broadcastHandlers: {},
  channelObj: null,
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    if (fake.rpcResult && typeof fake.rpcResult === 'function') return Promise.resolve(fake.rpcResult(name, args));
    return Promise.resolve({ data: null, error: null });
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
      delete: function () {
        this._op = 'delete';
        this._del = { kind: 'delete', table: table, filters: {} };
        fake.calls.push(this._del);
        return this;
      },
      eq: function (col, val) { this._filters[col] = val; if (this._del) this._del.filters[col] = val; return this; },
      maybeSingle: function () { return Promise.resolve(fake.maybeSingleResult || { data: null, error: null }); },
      then: function (res, rej) {
        var payload;
        if (this._op === 'delete') {
          payload = fake.deleteError ? { data: null, error: fake.deleteError } : { data: fake.deleteRows, error: null };
        } else {
          payload = fake.selectError ? { data: null, error: fake.selectError } : { data: fake.selectRows, error: null };
        }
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
function reset() {
  fake.calls.length = 0;
  fake.selectRows = [];
  fake.selectError = null;
  fake.deleteRows = [];
  fake.deleteError = null;
  fake.rpcResult = null;
  fake.maybeSingleResult = null;
  fake.pgHandler = null;
  fake.broadcastHandlers = {};
  fake.channelObj = null;
  _store = {};
  _els = {};
  logs.length = 0;
  app.state.chats = {};
  app.state.currentUser = null;
  app.state.users = [];
  app.state.rooms = [];
  app.currentRoomId = null;
  app.chatChannel = null;
  app.roomsChannel = null;
  app.spreadCount = 3;
  app.drawnCards = [];
  app.availableDeck = [];
  app.activeDetailIndex = null;
  app._lastTableTs = 0;
  app.adminUserId = null;
  app._deletedQuestionIds = null;
  app._lastChatHtml = null;
  app._lastPinnedHtml = null;
  app._lastRoomMediaCheckAt = 0;
  app._roomMediaChecking = false;
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function findRpcs(name) {
  var out = [];
  for (var i = 0; i < fake.calls.length; i++) {
    var c = fake.calls[i];
    if (c.kind === 'rpc' && c.name === name) out.push(c);
  }
  return out;
}
function setupCounselorRoom() {
  app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0 }];
  app.state.currentUser = 'u-host';
  app.state.rooms = [
    { id: 'room-1', title: '테스트 상담방', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: '' },
    { id: 'room-other', title: '남의 상담방', hostName: '다른상담사', hostId: 'u-other', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
  ];
  app.currentRoomId = 'room-1';
  setRoomOwnerKey('room-1', 'owner-key-room1-0123456789');
  setRoomOwnerKey('room-other', 'owner-key-other-0123456789');
  el('currentRoomTitle').textContent = '테스트 상담방';
  el('roomRenameBtn').classList.add('hidden');
  el('roomRenameForm').classList.add('hidden');
  el('roomRenameInput').value = '';
}
function setupClientRoom() {
  app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 10 }];
  app.state.currentUser = 'u-client';
  app.state.rooms = [
    { id: 'room-1', title: '테스트 상담방', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: '' }
  ];
  app.currentRoomId = 'room-1';
  el('currentRoomTitle').textContent = '테스트 상담방';
  el('roomRenameBtn').classList.remove('hidden');
  el('roomRenameForm').classList.remove('hidden');
  el('roomRenameInput').value = '내담자가 바꾸려는 이름';
}
function setupAdminRoom() {
  app.state.users = [{ id: 'u-admin', name: '대표 관리자', role: 'admin', coins: 0 }];
  app.state.currentUser = 'u-admin';
  app.state.rooms = [
    { id: 'room-1', title: '테스트 상담방', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'counseling', statusAt: '' }
  ];
  app.currentRoomId = 'room-1';
  el('currentRoomTitle').textContent = '테스트 상담방';
  el('roomRenameBtn').classList.add('hidden');
  el('roomRenameForm').classList.add('hidden');
  el('roomRenameInput').value = '';
}
"""

SCENARIOS = {
    # 1) 상담사가 폼을 열고 새 이름을 저장하면 서버 함수·화면·로컬 저장·로비에 모두 반영된다
    "상담사가 방 이름을 바꾸면 서버·화면·저장·로비에 바로 반영된다": r"""
reset(); setupCounselorRoom();
app.applyRoomRoleLayout();
var btnShownForStaff = !el('roomRenameBtn').classList.contains('hidden');
var formHiddenBefore = el('roomRenameForm').classList.contains('hidden');
var opened = app.openRoomRenameForm();
var formOpen = !el('roomRenameForm').classList.contains('hidden');
var btnHiddenWhileOpen = el('roomRenameBtn').classList.contains('hidden');
var prefilled = el('roomRenameInput').value;
el('roomRenameInput').value = '  유진 대표의 새 연애 리딩  ';
fake.rpcResult = function (name, args) {
  return { data: { ok: true, title: args.p_title }, error: null };
};
globalThis.__done = false;
app.saveRoomTitle({ preventDefault: function () {} }).then(function (result) {
  var rpcs = findRpcs('arcana_set_room_title');
  var byId = {};
  app.state.rooms.forEach(function (r) { byId[r.id] = r; });
  var saved = localStorage.getItem(STORAGE_KEY) || '';
  globalThis.__res = {
    btnShownForStaff: btnShownForStaff,
    formHiddenBefore: formHiddenBefore,
    opened: opened,
    formOpen: formOpen,
    btnHiddenWhileOpen: btnHiddenWhileOpen,
    prefilled: prefilled,
    result: result,
    rpcCount: rpcs.length,
    rpcRoom: rpcs.length ? rpcs[0].args.p_room_id : '',
    rpcKey: rpcs.length ? rpcs[0].args.p_owner_key : '',
    rpcTitle: rpcs.length ? rpcs[0].args.p_title : '',
    roomTitle: byId['room-1'].title,
    otherTitle: byId['room-other'].title,
    titleText: el('currentRoomTitle').textContent,
    lobbyHasNew: el('roomListGrid').innerHTML.indexOf('유진 대표의 새 연애 리딩') !== -1,
    lobbyHasOld: el('roomListGrid').innerHTML.indexOf('테스트 상담방') !== -1,
    savedHasNew: saved.indexOf('유진 대표의 새 연애 리딩') !== -1,
    formClosed: el('roomRenameForm').classList.contains('hidden'),
    btnVisibleAfter: !el('roomRenameBtn').classList.contains('hidden'),
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 2) 서버가 다듬은 이름을 돌려주면 그 이름을 쓴다
    "서버가 돌려준 최종 이름으로 화면과 로컬이 맞춰진다": r"""
reset(); setupCounselorRoom();
app.openRoomRenameForm();
el('roomRenameInput').value = '임시 이름';
fake.rpcResult = function () { return { data: { ok: true, title: '서버가 다듬은 이름' }, error: null }; };
globalThis.__done = false;
app.saveRoomTitle().then(function (result) {
  globalThis.__res = {
    result: result,
    roomTitle: app.state.rooms[0].title,
    titleText: el('currentRoomTitle').textContent,
    savedHas: (localStorage.getItem(STORAGE_KEY) || '').indexOf('서버가 다듬은 이름') !== -1
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 3) 실패(권한 없음·없는 방)는 이름을 바꾸지 않고 한국어 안내를 띄우며 폼은 열어 둔다
    "서버가 권한 없음·없는 방을 돌려주면 이름을 그대로 두고 친절한 안내를 띄운다": r"""
reset(); setupCounselorRoom();
app.openRoomRenameForm();
globalThis.__done = false;
var seq = [
  { data: { ok: false, reason: 'forbidden' }, error: null },
  { data: { ok: false, reason: 'not_found' }, error: null },
  { data: { ok: false, reason: 'too_long' }, error: null },
  { data: { ok: false, reason: 'empty_title' }, error: null },
  { data: { ok: false, reason: 'bad_id' }, error: null },
  { data: null, error: { message: 'network' } }
];
var idx = 0;
fake.rpcResult = function () { return seq[idx++]; };
el('roomRenameInput').value = '새 이름';
app.saveRoomTitle().then(function (r1) {
  return app.saveRoomTitle().then(function (r2) {
    return app.saveRoomTitle().then(function (r3) {
      return app.saveRoomTitle().then(function (r4) {
        return app.saveRoomTitle().then(function (r5) {
          return app.saveRoomTitle().then(function (r6) {
            globalThis.__res = {
              results: [r1, r2, r3, r4, r5, r6],
              rpcCount: findRpcs('arcana_set_room_title').length,
              roomTitle: app.state.rooms[0].title,
              titleText: el('currentRoomTitle').textContent,
              formStillOpen: !el('roomRenameForm').classList.contains('hidden'),
              toasts: logs.slice()
            };
            globalThis.__done = true;
          });
        });
      });
    });
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 4) 빈 이름·80자 초과는 서버를 부르지 않고 앱에서 먼저 막는다
    "빈 이름과 80자 초과는 서버를 부르지 않고 앱에서 먼저 막는다": r"""
reset(); setupCounselorRoom();
app.openRoomRenameForm();
fake.rpcResult = function (name, args) { return { data: { ok: true, title: args.p_title }, error: null }; };
globalThis.__done = false;
el('roomRenameInput').value = '   ';
app.saveRoomTitle().then(function (rEmpty) {
  el('roomRenameInput').value = '가'.repeat(81);
  return app.saveRoomTitle().then(function (rLong) {
    el('roomRenameInput').value = '나'.repeat(80);
    return app.saveRoomTitle().then(function (rMax) {
      globalThis.__res = {
        rEmpty: rEmpty,
        rLong: rLong,
        rMax: rMax,
        rpcCount: findRpcs('arcana_set_room_title').length,
        rpcTitle: (findRpcs('arcana_set_room_title')[0] || { args: {} }).args.p_title,
        roomTitleLen: app.state.rooms[0].title.length,
        toasts: logs.slice()
      };
      globalThis.__done = true;
    });
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 5) 내담자·내담자 기기에서는 버튼·폼이 숨고, 폼을 열거나 저장하지 못한다
    "내담자는 방 이름 바꾸기 버튼·폼이 숨고 이름을 바꾸지 못한다": r"""
reset(); setupClientRoom();
app.applyRoomRoleLayout();
var btnHidden = el('roomRenameBtn').classList.contains('hidden');
var formHidden = el('roomRenameForm').classList.contains('hidden');
var opened = app.openRoomRenameForm();
var formStillHidden = el('roomRenameForm').classList.contains('hidden');
globalThis.__done = false;
app.saveRoomTitle({ preventDefault: function () {} }).then(function (res) {
  globalThis.__res = {
    btnHidden: btnHidden,
    formHidden: formHidden,
    opened: opened,
    formStillHidden: formStillHidden,
    res: res,
    rpcCount: findRpcs('arcana_set_room_title').length,
    roomTitle: app.state.rooms[0].title,
    titleText: el('currentRoomTitle').textContent,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",

    # 6) 방에 들어갈 때·역할 배치 때 폼이 닫히고, 관리자에게는 버튼이 보인다
    "역할 배치에서 상담사·관리자에게 버튼이 보이고 폼은 닫힌다": r"""
reset(); setupCounselorRoom();
app.applyRoomRoleLayout();
var staffBtnShown = !el('roomRenameBtn').classList.contains('hidden');
var staffFormHidden = el('roomRenameForm').classList.contains('hidden');
app.openRoomRenameForm();
var opened = !el('roomRenameForm').classList.contains('hidden');
app.closeRoomRenameForm();
var closedByCancel = el('roomRenameForm').classList.contains('hidden');
var btnBack = !el('roomRenameBtn').classList.contains('hidden');
reset(); setupAdminRoom();
app.applyRoomRoleLayout();
var adminBtnShown = !el('roomRenameBtn').classList.contains('hidden');
var adminFormHidden = el('roomRenameForm').classList.contains('hidden');
globalThis.__res = {
  staffBtnShown: staffBtnShown,
  staffFormHidden: staffFormHidden,
  opened: opened,
  closedByCancel: closedByCancel,
  btnBack: btnBack,
  adminBtnShown: adminBtnShown,
  adminFormHidden: adminFormHidden
};
""",

    # 7) 4초마다 현재 방 조회에서 title 도 받아 내담자 기기 제목이 자동으로 바뀐다
    "현재 방 조회에서 바뀐 방 이름을 받아 내담자 화면 제목도 자동으로 바뀐다": r"""
reset(); setupClientRoom();
fake.maybeSingleResult = { data: { id: 'room-1', bg_image: '', bg_style: '#fff', title: '상담사가 바꾼 새 방 이름' }, error: null };
globalThis.__done = false;
app.refreshCurrentRoomMediaFromCloud();
Promise.resolve().then(function () {}).then(function () {}).then(function () {}).then(function () {
  var sel = null;
  for (var i = 0; i < fake.calls.length; i++) {
    if (fake.calls[i].kind === 'select' && fake.calls[i].table === 'rooms') sel = fake.calls[i];
  }
  globalThis.__res = {
    selectCols: sel ? sel.cols : '',
    roomTitle: app.state.rooms[0].title,
    titleText: el('currentRoomTitle').textContent,
    savedHas: (localStorage.getItem(STORAGE_KEY) || '').indexOf('상담사가 바꾼 새 방 이름') !== -1,
    checkingReset: app._roomMediaChecking === false
  };
  globalThis.__done = true;
});
""",

    # 8) 서버 함수를 부를 수 없는 환경에서도 화면·로컬은 바뀐다
    "서버 함수를 부를 수 없어도 상담사 기기 화면과 로컬에는 새 이름이 저장된다": r"""
reset(); setupCounselorRoom();
var origRpc = fake.rpc;
fake.rpc = undefined;
app.openRoomRenameForm();
el('roomRenameInput').value = '오프라인 새 이름';
globalThis.__done = false;
app.saveRoomTitle().then(function (result) {
  fake.rpc = origRpc;
  globalThis.__res = {
    result: result,
    roomTitle: app.state.rooms[0].title,
    titleText: el('currentRoomTitle').textContent,
    savedHas: (localStorage.getItem(STORAGE_KEY) || '').indexOf('오프라인 새 이름') !== -1
  };
  globalThis.__done = true;
}).catch(function (e) {
  fake.rpc = origRpc;
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
}


ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)


def drain():
    for _ in range(3000):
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


a = res["상담사가 방 이름을 바꾸면 서버·화면·저장·로비에 바로 반영된다"]
add("상담사에게는 ✏️ 방 이름 바꾸기 버튼이 보이고 폼은 처음에 닫혀 있다",
    a and a["btnShownForStaff"] is True and a["formHiddenBefore"] is True, a)
add("버튼을 누르면 인라인 폼이 열리고 현재 방 이름이 미리 채워지며 버튼은 숨는다",
    a and a["opened"] is True and a["formOpen"] is True and a["prefilled"] == "테스트 상담방"
    and a["btnHiddenWhileOpen"] is True, a)
add("저장하면 arcana_set_room_title 을 방 번호·이 기기 방 열쇠·앞뒤 공백을 지운 이름으로 1번 부른다",
    a and a["rpcCount"] == 1 and a["rpcRoom"] == "room-1"
    and a["rpcKey"] == "owner-key-room1-0123456789"
    and a["rpcTitle"] == "유진 대표의 새 연애 리딩", a)
add("성공하면 방 제목·화면 제목·로컬 저장·로비 카드에 새 이름이 즉시 반영된다",
    a and a["result"] and a["result"]["ok"] is True and a["result"]["title"] == "유진 대표의 새 연애 리딩"
    and a["roomTitle"] == "유진 대표의 새 연애 리딩"
    and a["titleText"] == "유진 대표의 새 연애 리딩"
    and a["savedHasNew"] is True and a["lobbyHasNew"] is True and a["lobbyHasOld"] is False, a)
add("남의 방 이름은 건드리지 않는다", a and a["otherTitle"] == "남의 상담방", a)
add("저장 후 폼은 닫히고 버튼은 다시 보이며 완료 토스트가 뜬다",
    a and a["formClosed"] is True and a["btnVisibleAfter"] is True
    and any("방 이름을" in t and "바꿨습니다" in t for t in a["toasts"]), a)

b = res["서버가 돌려준 최종 이름으로 화면과 로컬이 맞춰진다"]
add("서버가 돌려준 title 로 방 제목·화면·저장이 맞춰진다",
    b and b["result"] and b["result"]["ok"] is True and b["roomTitle"] == "서버가 다듬은 이름"
    and b["titleText"] == "서버가 다듬은 이름" and b["savedHas"] is True, b)

c = res["서버가 권한 없음·없는 방을 돌려주면 이름을 그대로 두고 친절한 안내를 띄운다"]
add("실패 사유마다 ok=false 와 reason 을 돌려주고 이름·화면은 그대로 둔다",
    c and len(c["results"]) == 6
    and [r and r.get("reason") for r in c["results"]] ==
        ["forbidden", "not_found", "too_long", "empty_title", "bad_id", "db_error"]
    and all(r and r.get("ok") is False for r in c["results"])
    and c["roomTitle"] == "테스트 상담방" and c["titleText"] == "테스트 상담방", c)
add("권한 없음은 방 주인 상담사·관리자만 바꿀 수 있다고 안내한다",
    c and any("상담사" in t and "관리자" in t and "바꿀 수 있어요" in t for t in c["toasts"]), c)
add("없는 방은 로비에서 확인하라고, 길이·빈 이름·방 정보·기타 오류도 한국어로 안내한다",
    c and any("로비에서" in t for t in c["toasts"])
    and any("80자 이하" in t for t in c["toasts"])
    and any("입력해 주세요" in t for t in c["toasts"])
    and any("방 정보" in t for t in c["toasts"])
    and any("다시 시도" in t for t in c["toasts"]), c)
add("실패하면 서버를 6번 불렀고 폼은 계속 열려 있어 고칠 수 있다",
    c and c["rpcCount"] == 6 and c["formStillOpen"] is True, c)

d = res["빈 이름과 80자 초과는 서버를 부르지 않고 앱에서 먼저 막는다"]
add("빈 이름은 서버를 부르지 않고 empty_title 로 막는다",
    d and d["rEmpty"] and d["rEmpty"]["ok"] is False and d["rEmpty"]["reason"] == "empty_title"
    and any("입력해 주세요" in t for t in d["toasts"]), d)
add("81자는 서버를 부르지 않고 too_long 으로 막는다",
    d and d["rLong"] and d["rLong"]["ok"] is False and d["rLong"]["reason"] == "too_long"
    and any("80자 이하" in t for t in d["toasts"]), d)
add("80자는 정확히 통과해 서버 함수를 1번 부르고 이름이 바뀐다",
    d and d["rMax"] and d["rMax"]["ok"] is True and d["rpcCount"] == 1
    and d["rpcTitle"] == "나" * 80 and d["roomTitleLen"] == 80, d)

e = res["내담자는 방 이름 바꾸기 버튼·폼이 숨고 이름을 바꾸지 못한다"]
add("applyRoomRoleLayout 이 내담자에게서 버튼과 폼을 모두 숨긴다",
    e and e["btnHidden"] is True and e["formHidden"] is True, e)
add("내담자가 폼을 열려 해도 열리지 않고 버튼도 다시 보이지 않는다",
    e and e["opened"] is False and e["formStillHidden"] is True, e)
add("내담자가 저장을 불러도 서버를 부르지 않고 이름이 그대로다",
    e and e["res"] and e["res"]["ok"] is False and e["res"]["reason"] == "forbidden"
    and e["rpcCount"] == 0 and e["roomTitle"] == "테스트 상담방"
    and e["titleText"] == "테스트 상담방", e)
add("내담자에게는 상담사·관리자만 바꿀 수 있다고 안내한다",
    e and any("상담사·관리자만" in t for t in e["toasts"]), e)

f = res["역할 배치에서 상담사·관리자에게 버튼이 보이고 폼은 닫힌다"]
add("역할 배치 뒤 상담사에게 버튼이 보이고 폼은 닫혀 있다",
    f and f["staffBtnShown"] is True and f["staffFormHidden"] is True, f)
add("취소를 누르면 폼이 닫히고 버튼이 다시 보인다",
    f and f["opened"] is True and f["closedByCancel"] is True and f["btnBack"] is True, f)
add("관리자에게도 버튼이 보이고 폼은 닫혀 있다",
    f and f["adminBtnShown"] is True and f["adminFormHidden"] is True, f)

g = res["현재 방 조회에서 바뀐 방 이름을 받아 내담자 화면 제목도 자동으로 바뀐다"]
add("현재 방 조회가 title 칸을 함께 골라 온다",
    g and "title" in g["selectCols"] and "bg_image" in g["selectCols"] and "bg_style" in g["selectCols"], g)
add("바뀐 제목이 내담자 기기 화면·로컬 저장에 자동 반영된다",
    g and g["roomTitle"] == "상담사가 바꾼 새 방 이름"
    and g["titleText"] == "상담사가 바꾼 새 방 이름" and g["savedHas"] is True
    and g["checkingReset"] is True, g)

h = res["서버 함수를 부를 수 없어도 상담사 기기 화면과 로컬에는 새 이름이 저장된다"]
add("서버 함수를 부를 수 없어도 저장은 성공하고 화면·로컬이 바뀐다",
    h and h["result"] and h["result"]["ok"] is True and h["roomTitle"] == "오프라인 새 이름"
    and h["titleText"] == "오프라인 새 이름" and h["savedHas"] is True, h)

# ── HTML·JS 정적 점검 ───────────────────────────────────────────────────
rv = html.find('id="roomView"')
deckbar = html.find('id="roomDeckStyleBar"')
title_pos = html.find('id="currentRoomTitle"')
btn_pos = html.find('id="roomRenameBtn"')
form_pos = html.find('id="roomRenameForm"')
add("상담방 상단 제목(#currentRoomTitle) 아래·방 덱 바 위에 ✏️ 방 이름 바꾸기 버튼이 있다",
    rv > 0 and title_pos > rv and btn_pos > title_pos and btn_pos < deckbar
    and '✏️ 방 이름 바꾸기</button>' in html
    and 'onclick="app.openRoomRenameForm()"' in html
    and 'id="roomRenameBtn"' in html and 'class="hidden' in html[btn_pos:btn_pos + 400])
add("인라인 수정 폼(#roomRenameForm)에 입력 칸·저장·취소가 있고 80자 제한이 있다",
    form_pos > 0 and form_pos < deckbar
    and 'id="roomRenameInput"' in html and 'maxlength="80"' in html
    and 'onsubmit="app.saveRoomTitle(event)"' in html
    and '>저장</button>' in html and '>취소</button>' in html
    and 'onclick="app.closeRoomRenameForm()"' in html)
add("applyRoomRoleLayout 이 내담자일 때 #roomRenameBtn 과 #roomRenameForm 을 숨긴다",
    "const renameBtn = document.getElementById('roomRenameBtn');" in html
    and "const renameForm = document.getElementById('roomRenameForm');" in html
    and "if (renameBtn) renameBtn.classList.toggle('hidden', isClient);" in html
    and "if (renameForm && isClient) renameForm.classList.add('hidden');" in html)
add("saveRoomTitle 이 arcana_set_room_title 을 방 번호·방 열쇠·새 이름으로 부른다",
    "async saveRoomTitle(e) {" in html
    and "supabaseClient.rpc('arcana_set_room_title', {" in html
    and "p_room_id: room.id," in html
    and "p_owner_key: getRoomOwnerKey(room.id) || ''" in html
    and "p_title: nextTitle" in html)
add("saveRoomTitle 이 성공 시 room.title·#currentRoomTitle·save()·renderLobby() 를 즉시 갱신한다",
    "room.title = nextTitle;" in html
    and "if (titleEl) titleEl.textContent = nextTitle;" in html
    and "this.renderLobby();" in html
    and "this.toast('✏️ 방 이름을 「' + nextTitle + '」로 바꿨습니다.');" in html)
add("saveRoomTitle 이 forbidden·empty_title·too_long·not_found·bad_id 를 한국어로 안내한다",
    all(("reason === '" + r + "'") in html for r in
        ["forbidden", "empty_title", "too_long", "not_found", "bad_id"])
    and "이 방의 이름은 방 주인 상담사(또는 대표 관리자)만 바꿀 수 있어요." in html
    and "방 이름은 80자 이하로 입력해 주세요." in html
    and "방 이름을 입력해 주세요." in html)
add("방에 들어갈 때(openRoom) 이름 바꾸기 폼을 닫는다",
    (lambda s, c, e: s > 0 and s < c < e)(
        html.find("document.getElementById('currentRoomTitle').textContent = room.title;"),
        html.find("this.closeRoomRenameForm();", html.find("document.getElementById('currentRoomTitle').textContent = room.title;")),
        html.find("this.applyRoomSpreads(room);", html.find("document.getElementById('currentRoomTitle').textContent = room.title;"))))
add("4초 주기 현재 방 조회가 title 도 골라 와 #currentRoomTitle 과 로컬을 갱신한다",
    "supabaseClient.from('rooms').select('id, bg_image, bg_style, title, card_art').eq('id', rid)" in html
    and "const newTitle = String(row.title || '').trim();" in html
    and "room.title = newTitle;" in html
    and "if (titleEl) titleEl.textContent = room.title;" in html)
add("로비 카드 제목은 HTML 이스케이프해서 그린다",
    "const safeTitle = escapeAttr(room.title);" in html
    and "room.title + '</h3>'" not in html
    and "safeTitle + '</h3>'" in html)

# ── 마이그레이션 SQL 정적 점검 ─────────────────────────────────────────
mig_path = os.path.join(ROOT, 'supabase', 'migrations', '20261219000010_상담방_제목_수정.sql')
mig = open(mig_path, encoding='utf-8').read() if os.path.isfile(mig_path) else ''
add("마이그레이션 파일에 arcana_set_room_title(p_room_id, p_owner_key, p_title) 함수가 있다",
    'create or replace function public.arcana_set_room_title(' in mig
    and 'p_room_id text,' in mig and 'p_owner_key text,' in mig and 'p_title text' in mig
    and 'returns jsonb' in mig and 'security definer' in mig)
add("빈 방 번호(bad_id)·빈 이름(empty_title)·80자 초과(too_long)를 검사한다",
    "'reason', 'bad_id'" in mig and "'reason', 'empty_title'" in mig
    and "'reason', 'too_long'" in mig and 'length(v_title) > 80' in mig
    and "btrim(coalesce(p_title, ''" in mig)
add("기존 배경 함수와 같은 주인 열쇠·대표 관리자 권한 확인과 not_found·forbidden 이 있다",
    'public.arcana_is_admin()' in mig and 'public.arcana_hash_key(p_owner_key)' in mig
    and 'owner_key_hash' in mig and "'reason', 'not_found'" in mig
    and "'reason', 'forbidden'" in mig and 'is distinct from' in mig)
add("통과하면 rooms.title 을 바꾸고 {ok:true, title}을, 실패하면 db_error 를 돌려준다",
    'update public.rooms\n     set title = v_title\n   where id = p_room_id;' in mig
    and "jsonb_build_object('ok', true, 'title', v_title)" in mig
    and "'reason', 'db_error'" in mig)
add("anon·authenticated 실행 권한을 주고 public 전체 권한은 거둔다",
    'revoke all on function public.arcana_set_room_title(text, text, text) from public;' in mig
    and 'grant execute on function public.arcana_set_room_title(text, text, text) to anon, authenticated;' in mig)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest and rest[0] is not None:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print("\n총 %d개 · 실패 %d개" % (len(checks), fails))
sys.exit(1 if fails else 0)
