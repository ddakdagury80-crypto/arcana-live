# -*- coding: utf-8 -*-
# 내담자 상담방 직접 입장 차단 + 상담 상태 알림 전환 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_내담자_입장차단_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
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
    textContent: '', innerHTML: '', value: '', checked: false, dataset: {},
    scrollTop: 0, scrollHeight: 0, clientHeight: 0, offsetParent: null, offsetWidth: 0,
    addEventListener: function () {}, scrollIntoView: function () {}, appendChild: function () {}, focus: function () {},
    querySelectorAll: function () { return []; }, querySelector: function () { return null; }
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
window.scrollY = 0;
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
function reset() {
  fake.calls.length = 0;
  fake.selectRows = [];
  fake.tableRows = {};
  fake.tableRows.profiles = [];
  fake.selectError = null;
  _store = {};
  _els = {};
  logs.length = 0;
  app.state.chats = {};
  app.state.currentUser = null;
  app.state.users = [];
  app.state.rooms = [];
  app.currentRoomId = null;
  app.chatChannel = null;
  app.adminUserId = null;
  app.speakerQueue = [];
  app._enterRoomBusy = false;
  app._queueSyncBusy = false;
  app._initializing = false;
  // 실제 화면에서는 방 화면(#roomView)이 숨김 상태로 시작한다.
  document.getElementById('roomView').classList.add('hidden');
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function gridHtml() { return document.getElementById('roomListGrid').innerHTML; }

// 서버에서 내려오는 방 두 개: 하나는 상담 중, 하나는 대기 중
function roomRows() {
  var nowIso = new Date().toISOString();
  return [
    { id: 'room-on', title: '상담중인 방', host_name: '상담사', host_id: 'u-host', category: '연애', price: 10,
      spreads: '1,3,5', status: 'counseling', status_at: nowIso },
    { id: 'room-off', title: '대기중인 방', host_name: '상담사', host_id: 'u-host', category: '진로', price: 10,
      spreads: '1,3,5', status: 'waiting', status_at: nowIso }
  ];
}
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
}
function tick(n) {
  var p = Promise.resolve();
  var count = n || 20;
  for (var i = 0; i < count; i++) p = p.then(function () {});
  return p;
}
function lobbyRooms() {
  fake.tableRows.rooms = roomRows();
  fake.selectRows = roomRows();
}
// 상담사가 부른 내담자 줄 한 줄 (닉네임을 적어 둔 기기 = 이 내담자)
function queueCalled(nickname, roomId, status) {
  fake.tableRows.speaker_queue = [
    { id: 'q-' + nickname, nickname: nickname, status: status || 'called', created_at: '2026-12-18T01:00:00Z', counselor: '상담사', room_id: roomId === undefined ? 'room-on' : roomId }
  ];
  localStorage.setItem('arcana.queueNickname', nickname);
}
function queueRow(nickname, roomId, status) {
  return { id: 'q-' + nickname, nickname: nickname, status: status || 'called', created_at: '2026-12-18T01:00:00Z', counselor: '상담사', room_id: roomId === undefined ? 'room-on' : roomId };
}
"""

SCENARIOS = {
    "내담자 로비: 입장 버튼 대신 상담 상태 알림 버튼": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  globalThis.__res = { html: gridHtml(), rooms: app.state.rooms.length };
  globalThis.__done = true;
});
""",
    "상담 중인 방의 알림 문구": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  app.notifyRoomStatus('room-on');
  globalThis.__res = { logs: logs.slice() };
  globalThis.__done = true;
});
""",
    "대기 중인 방의 알림 문구": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  app.notifyRoomStatus('room-off');
  globalThis.__res = { logs: logs.slice() };
  globalThis.__done = true;
});
""",
    "내담자가 enterRoom을 직접 불러도 들어가지지 않는다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.lastRoom', 'room-on');
  return app.enterRoom('room-on', false).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      lobbyHidden: el('lobbyView').classList.contains('hidden'),
      roomHidden: el('roomView').classList.contains('hidden'),
      savedRoom: localStorage.getItem('arcana.lastRoom'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "내담자가 조용히(자동) 들어와도 막힌다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-off', true).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      savedRoom: localStorage.getItem('arcana.lastRoom'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "내담자 새로고침: 기억한 방으로 복귀하지 않고 로비": r"""
reset();
setupClient();
lobbyRooms();
localStorage.setItem('arcana.lastRoom', 'room-on');
globalThis.__done = false;
app.init().then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    roomHidden: el('roomView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담사 로비: 기존 입장 버튼 유지": r"""
reset();
setupCounselor();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  globalThis.__res = { html: gridHtml() };
  globalThis.__done = true;
});
""",
    "상담사는 enterRoom으로 방에 들어간다": r"""
reset();
setupCounselor();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      lobbyHidden: el('lobbyView').classList.contains('hidden'),
      roomHidden: el('roomView').classList.contains('hidden'),
      savedRoom: localStorage.getItem('arcana.lastRoom')
    };
    globalThis.__done = true;
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "관리자도 입장 버튼과 enterRoom을 그대로 쓴다": r"""
reset();
setupAdmin();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  var html = gridHtml();
  return app.enterRoom('room-off', true).then(function () {
    globalThis.__res = {
      html: html,
      currentRoomId: app.currentRoomId,
      roomHidden: el('roomView').classList.contains('hidden')
    };
    globalThis.__done = true;
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담사 새로고침: 기억한 방으로 복귀": r"""
reset();
setupCounselor();
lobbyRooms();
localStorage.setItem('arcana.lastRoom', 'room-on');
globalThis.__done = false;
app.init().then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    roomHidden: el('roomView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom')
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "불린 내담자: 로비 카드가 '상담방 들어가기' 버튼": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  app.speakerQueue = [queueRow('별빛', 'room-on', 'called')];
  localStorage.setItem('arcana.queueNickname', '별빛');
  app.renderLobby();
  globalThis.__res = { html: gridHtml() };
  globalThis.__done = true;
});
""",
    "불린 내담자는 enterRoom으로 상담방에 들어간다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      roomHidden: el('roomView').classList.contains('hidden'),
      lobbyHidden: el('lobbyView').classList.contains('hidden'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "줄에만 있고 부르지 않았으면 막힌다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'waiting');
  return app.enterRoom('room-on', false).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      savedRoom: localStorage.getItem('arcana.lastRoom'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "다른 방으로 불렸으면 그 방에는 못 들어간다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-off', false).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "불린 내담자는 새로고침해도 상담방으로 복귀": r"""
reset();
setupClient();
lobbyRooms();
localStorage.setItem('arcana.lastRoom', 'room-on');
queueCalled('별빛', 'room-on', 'called');
globalThis.__done = false;
app.init().then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "부르면 줄 동기화가 내담자를 상담방으로 자동 안내": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.loadSpeakerQueue().then(function () {
    return tick(30);
  }).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      roomHidden: el('roomView').classList.contains('hidden'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "상담 완료되면 로비로 돌아가고 다시 입장이 막힌다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.loadSpeakerQueue();
}).then(function () {
  return tick(30);
}).then(function () {
  var inRoom = app.currentRoomId;
  localStorage.setItem('arcana.lastRoom', 'room-on');
  queueCalled('별빛', 'room-on', 'done');
  return app.loadSpeakerQueue().then(function () {
    return tick(30);
  }).then(function () {
    return app.enterRoom('room-on', true);
  }).then(function () {
    globalThis.__res = {
      inRoom: inRoom,
      currentRoomId: app.currentRoomId,
      lobbyHidden: el('lobbyView').classList.contains('hidden'),
      roomHidden: el('roomView').classList.contains('hidden'),
      savedRoom: localStorage.getItem('arcana.lastRoom'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
    "줄에서 빠지면 로비로 돌아간다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.loadSpeakerQueue();
}).then(function () {
  return tick(30);
}).then(function () {
  var inRoom = app.currentRoomId;
  fake.tableRows.speaker_queue = [];
  return app.loadSpeakerQueue().then(function () {
    return tick(30);
  }).then(function () {
    globalThis.__res = {
      inRoom: inRoom,
      currentRoomId: app.currentRoomId,
      lobbyHidden: el('lobbyView').classList.contains('hidden'),
      logs: logs.slice()
    };
    globalThis.__done = true;
  });
});
""",
}

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)


def drain():
    for _ in range(500):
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

a = res["내담자 로비: 입장 버튼 대신 상담 상태 알림 버튼"]
checks.append(("내담자 로비에 방 두 개가 그려진다", bool(a) and a.get("rooms") == 2, a))
checks.append(("내담자 화면에 '1:1 타로 상담방 입장하기' 버튼이 없다",
               bool(a) and "1:1 타로 상담방 입장하기" not in a.get("html", ""), a.get("html", "")[:600]))
checks.append(("내담자 화면에 enterRoom 호출이 없다",
               bool(a) and "enterRoom(" not in a.get("html", ""), a.get("html", "")[:600]))
checks.append(("내담자 화면 버튼은 notifyRoomStatus 를 부른다",
               bool(a) and "app.notifyRoomStatus('room-on')" in a.get("html", "")
               and "app.notifyRoomStatus('room-off')" in a.get("html", ""), a.get("html", "")[:600]))
checks.append(("상담 중인 방은 '● 현재 상담 중 (상태 알림)' 버튼",
               bool(a) and "● 현재 상담 중 (상태 알림)" in a.get("html", ""), a.get("html", "")[:600]))
checks.append(("대기 중인 방은 '○ 현재 대기 중 (상태 알림)' 버튼",
               bool(a) and "○ 현재 대기 중 (상태 알림)" in a.get("html", ""), a.get("html", "")[:600]))

b = res["상담 중인 방의 알림 문구"]
checks.append(("상담 중 알림: 방 제목과 '현재 상담 중' 안내가 뜬다",
               bool(b) and any("「상담중인 방」 방은 현재 상담 중이에요" in x for x in b.get("logs", [])),
               b.get("logs") if b else None))
checks.append(("상담 중 알림: 내담자 줄로 안내한다",
               bool(b) and any("내담자 줄에 신청하시면 차례대로 안내해 드립니다" in x for x in b.get("logs", [])),
               b.get("logs") if b else None))

c = res["대기 중인 방의 알림 문구"]
checks.append(("대기 중 알림: 방 제목과 '현재 대기 중' 안내가 뜬다",
               bool(c) and any("「대기중인 방」 방은 현재 대기 중이에요" in x for x in c.get("logs", [])),
               c.get("logs") if c else None))
checks.append(("대기 중 알림: 순서대로 진행한다고 안내한다",
               bool(c) and any("상담사가 순서대로 진행합니다" in x for x in c.get("logs", [])),
               c.get("logs") if c else None))

d = res["내담자가 enterRoom을 직접 불러도 들어가지지 않는다"]
checks.append(("내담자가 enterRoom을 불러도 방에 들어가지지 않는다",
               bool(d) and d.get("currentRoomId") is None, d))
checks.append(("내담자 화면은 로비에 머문다(로비 보임·방 숨김)",
               bool(d) and d.get("lobbyHidden") is False and d.get("roomHidden") is True, d))
checks.append(("내담자 기기에 방 기억(arcana.lastRoom)이 남지 않는다",
               bool(d) and d.get("savedRoom") is None, d))
checks.append(("막힌 대신 상담 상태 알림이 뜬다",
               bool(d) and any("현재 상담 중이에요" in x for x in d.get("logs", [])), d.get("logs") if d else None))

e = res["내담자가 조용히(자동) 들어와도 막힌다"]
checks.append(("조용한 자동 입장도 내담자는 막힌다",
               bool(e) and e.get("currentRoomId") is None and e.get("savedRoom") is None, e))
checks.append(("자동 입장 때는 알림을 띄우지 않는다",
               bool(e) and not any("toast:" in x for x in e.get("logs", [])), e.get("logs") if e else None))

f = res["내담자 새로고침: 기억한 방으로 복귀하지 않고 로비"]
checks.append(("새로고침 뒤 내담자가 방으로 복귀하지 않는다", bool(f) and not f.get("error") and f.get("currentRoomId") is None,
               f))
checks.append(("새로고침 뒤 내담자 화면은 로비", bool(f) and f.get("lobbyHidden") is False and f.get("roomHidden") is True, f))
checks.append(("새로고침 뒤 내담자 기기의 방 기억이 지워진다", bool(f) and f.get("savedRoom") is None, f))

g = res["상담사 로비: 기존 입장 버튼 유지"]
checks.append(("상담사 로비에 '1:1 타로 상담방 입장하기' 버튼이 있다",
               bool(g) and "1:1 타로 상담방 입장하기" in g.get("html", ""), g.get("html", "")[:600] if g else None))
checks.append(("상담사 로비 버튼은 enterRoom 을 부른다",
               bool(g) and "app.enterRoom('room-on')" in g.get("html", ""), g.get("html", "")[:600] if g else None))
checks.append(("상담사 화면에는 상태 알림 버튼이 없다",
               bool(g) and "notifyRoomStatus" not in g.get("html", ""), g.get("html", "")[:600] if g else None))

h = res["상담사는 enterRoom으로 방에 들어간다"]
checks.append(("상담사는 방에 들어간다", bool(h) and h.get("currentRoomId") == "room-on", h))
checks.append(("상담사 화면은 방으로 바뀐다", bool(h) and h.get("lobbyHidden") is True and h.get("roomHidden") is False, h))
checks.append(("상담사 기기는 방을 기억한다", bool(h) and h.get("savedRoom") == "room-on", h))

i = res["관리자도 입장 버튼과 enterRoom을 그대로 쓴다"]
checks.append(("관리자 로비에도 입장 버튼이 있다",
               bool(i) and "1:1 타로 상담방 입장하기" in i.get("html", ""), i.get("html", "")[:600] if i else None))
checks.append(("관리자도 enterRoom으로 방에 들어간다",
               bool(i) and i.get("currentRoomId") == "room-off" and i.get("roomHidden") is False, i))

j = res["상담사 새로고침: 기억한 방으로 복귀"]
checks.append(("상담사는 새로고침해도 기억한 방으로 복귀한다",
               bool(j) and not j.get("error") and j.get("currentRoomId") == "room-on"
               and j.get("roomHidden") is False, j))

k = res["불린 내담자: 로비 카드가 '상담방 들어가기' 버튼"]
checks.append(("불린 내담자의 방 카드에는 '상담사가 불렀어요 · 상담방 들어가기' 버튼이 나온다",
               bool(k) and "상담사가 불렀어요 · 상담방 들어가기" in k.get("html", ""),
               k.get("html", "")[:600] if k else None))
checks.append(("불린 내담자 카드에는 '1:1 타로 상담방 입장하기'가 없다",
               bool(k) and "1:1 타로 상담방 입장하기" not in k.get("html", ""), k.get("html", "")[:600] if k else None))

l2 = res["불린 내담자는 enterRoom으로 상담방에 들어간다"]
checks.append(("불린 내담자는 방에 들어간다", bool(l2) and l2.get("currentRoomId") == "room-on", l2))
checks.append(("불린 내담자 화면은 방으로 바뀔다",
               bool(l2) and l2.get("roomHidden") is False and l2.get("lobbyHidden") is True, l2))
checks.append(("불린 내담자에게 안내 알림이 뜬다",
               bool(l2) and any("상담사가 부르셨어요" in x for x in l2.get("logs", [])), l2.get("logs") if l2 else None))

m2 = res["줄에만 있고 부르지 않았으면 막힌다"]
checks.append(("줄에만 있고 부르지 않은 내담자는 방에 못 들어간다",
               bool(m2) and m2.get("currentRoomId") is None and m2.get("savedRoom") is None, m2))
checks.append(("그때는 상담 상태 알림을 보여 준다",
               bool(m2) and any("현재 상담 중이에요" in x for x in m2.get("logs", [])), m2.get("logs") if m2 else None))

n2 = res["다른 방으로 불렸으면 그 방에는 못 들어간다"]
checks.append(("다른 방으로 불렸으면 그 방에는 못 들어간다",
               bool(n2) and n2.get("currentRoomId") is None, n2))
checks.append(("다른 방으로 불렸을 때는 들어간다는 말을 하지 않고 상태만 알린다",
               bool(n2) and not any("상담방 들어가기를 눌러" in x for x in n2.get("logs", [])), n2.get("logs") if n2 else None))

o2 = res["불린 내담자는 새로고침해도 상담방으로 복귀"]
checks.append(("새로고침해도 불린 내담자는 상담방으로 복귀한다",
               bool(o2) and not o2.get("error") and o2.get("currentRoomId") == "room-on"
               and o2.get("roomHidden") is False, o2))

# ── 코드 정적 점검 ────────────────────────────────────────────────
checks.append(("notifyRoomStatus 함수가 앱에 있다", "notifyRoomStatus(roomId) {" in html))
checks.append(("enterRoom 앞부분에 내담자 차단이 있다",
               "if (this.isClientUser()) {" in html[html.find("async openRoom(roomId, silentEntry) {"):html.find("async openRoom(roomId, silentEntry) {") + 900]))
checks.append(("내담자는 상담사가 부른 사람만 들어가는지 확인한다", "hasCalledTicket" in html))
checks.append(("줄 동기화 때 내담자 화면을 자동으로 맞춘다", "syncClientRoomByQueue" in html))
checks.append(("새로고침 복귀에도 내담자 차단이 있다", "const restoreAllowed = !this.isClientUser() || await this.hasCalledTicket(savedRoom);" in html))
checks.append(("내담자 차단 시 방 기억(LAST_ROOM_KEY)을 지운다",
               html.count("localStorage.removeItem(LAST_ROOM_KEY)") >= 2))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
