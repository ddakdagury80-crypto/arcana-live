# -*- coding: utf-8 -*-
# 내담자 상담방 직접 입장 차단 · 자동 퇴장 제거(상담사 [내담자 내보내기]) 앱 로직 자체 점검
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
  app._lastRoomKickTs = 0;
  app._lastTableTs = 0;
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
// 상담사가 [내담자 내보내기]를 눌러 서버 방 기록에 남은 한 줄
function kickChatRow(nickname, roomId, ts) {
  var when = ts === undefined ? Date.now() : ts;
  return {
    id: 'kick-' + when,
    room_id: roomId === undefined ? 'room-on' : roomId,
    sender: '시스템',
    sender_role: 'system',
    msg_type: 'room_kick',
    text: JSON.stringify({ noticeText: '상담사가 상담을 마무리해 로비로 이동했습니다.', roomId: roomId === undefined ? 'room-on' : roomId, nickname: nickname, ts: when, by: '상담사' }),
    time_label: '방금 전',
    created_at: new Date(when).toISOString()
  };
}
function kickCalls() {
  return fake.calls.filter(function (c) { return c.kind === 'broadcast' && c.payload && c.payload.event === 'room_kick'; });
}
function chatInserts() {
  return fake.calls.filter(function (c) { return c.kind === 'insert' && c.table === 'room_chats'; });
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
    "상담 완료돼도 내담자는 방에 머물고, 나갔다 다시 들어오면 막힌다": r"""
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
  globalThis.__inRoom = app.currentRoomId;
  // 상담사가 [상담 완료]를 누른다. (예전에는 여기서 20초 안에 자동으로 내보내졌다)
  queueCalled('별빛', 'room-on', 'done');
  return app.loadSpeakerQueue().then(function () { return tick(30); });
}).then(function () {
  globalThis.__stayed = {
    roomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom')
  };
  // 스스로 로비로 나간 뒤 다시 들어오려 하면 막힌다.
  return app.exitRoomToLobby(false);
}).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    stayed: globalThis.__stayed,
    currentRoomId: app.currentRoomId,
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    roomHidden: el('roomView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "줄에서 빠져도 내담자는 방에 머문다": r"""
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
  globalThis.__inRoom = app.currentRoomId;
  fake.tableRows.speaker_queue = [];
  return app.loadSpeakerQueue().then(function () { return tick(30); });
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "상담사 화면에만 [내담자 내보내기] 버튼": r"""
reset();
setupCounselor();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    kickHidden: el('roomKickClientBtn').classList.contains('hidden'),
    roomHidden: el('roomView').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "관리자 화면에도 [내담자 내보내기] 버튼": r"""
reset();
setupAdmin();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-off', true);
}).then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    kickHidden: el('roomKickClientBtn').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "내담자 화면에는 [내담자 내보내기] 버튼이 없다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    kickHidden: el('roomKickClientBtn').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "내담자 기기는 내보내기를 실행할 수 없다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__inRoom = app.currentRoomId;
  fake.calls.length = 0;
  return app.kickClientFromRoom();
}).then(function () {
  return tick(10);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    broadcasts: kickCalls().length,
    inserts: chatInserts().length,
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "상담사가 내보내면 실시간 신호와 방 기록이 함께 나간다": r"""
reset();
setupCounselor();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  app.speakerQueue = [queueRow('별빛', 'room-on', 'called')];
  fake.calls.length = 0;
  return app.kickClientFromRoom();
}).then(function () {
  return tick(10);
}).then(function () {
  var bcast = kickCalls();
  var ins = chatInserts();
  var parsed = null;
  if (ins.length && ins[0].rows && ins[0].rows[0]) {
    try { parsed = JSON.parse(ins[0].rows[0].text); } catch (err) {}
  }
  globalThis.__res = {
    broadcasts: bcast.length,
    bcastRoom: bcast.length ? bcast[0].payload.payload.roomId : '',
    bcastNick: bcast.length ? bcast[0].payload.payload.nickname : '',
    bcastTs: bcast.length ? bcast[0].payload.payload.ts : 0,
    inserts: ins.length,
    insertType: ins.length ? ins[0].rows[0].msg_type : '',
    insertRoom: ins.length ? ins[0].rows[0].room_id : '',
    parsed: parsed,
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "내담자 기기: 내보내기 신호를 받으면 바로 로비로": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__inRoom = app.currentRoomId;
  app.handleRoomKick({ roomId: 'room-on', nickname: '별빛', ts: Date.now(), by: '상담사' });
  return tick(40);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "내보낸 뒤 새로고침해도 다시 들어오지 못한다": r"""
reset();
setupClient();
lobbyRooms();
localStorage.setItem('arcana.lastRoom', 'room-on');
queueCalled('별빛', 'room-on', 'done');
globalThis.__done = false;
app.init().then(function () {
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    roomHidden: el('roomView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    hasCalled: null
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "다른 사람 이름의 내보내기 신호는 무시": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__inRoom = app.currentRoomId;
  app.handleRoomKick({ roomId: 'room-on', nickname: '다른사람', ts: Date.now() });
  return tick(30);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "오래된 내보내기 신호는 무시": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__inRoom = app.currentRoomId;
  app.handleRoomKick({ roomId: 'room-on', nickname: '별빛', ts: Date.now() - 600000 });
  return tick(30);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "다른 방의 내보내기 신호는 무시": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__inRoom = app.currentRoomId;
  app.handleRoomKick({ roomId: 'room-off', nickname: '별빛', ts: Date.now() });
  return tick(30);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "같은 내보내기 신호로 두 번 튕기지 않는다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  var ts = Date.now();
  app.handleRoomKick({ roomId: 'room-on', nickname: '별빛', ts: ts });
  return tick(20).then(function () {
    // 같은 신호가 다시 와도(방송 + 기록 + 동기화) 기억해 둔 시각으로 걸러진다.
    globalThis.__first = app.currentRoomId;
    app.handleRoomKick({ roomId: 'room-on', nickname: '별빛', ts: ts });
    return tick(20);
  });
}).then(function () {
  globalThis.__res = {
    firstCurrentRoomId: globalThis.__first,
    currentRoomId: app.currentRoomId,
    stored: localStorage.getItem('arcana.lastRoomKickTs'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "방송을 놓쳐도 서버 기록으로 로비에 나간다": r"""
reset();
setupClient();
lobbyRooms();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  queueCalled('별빛', 'room-on', 'called');
  return app.enterRoom('room-on', false);
}).then(function () {
  globalThis.__inRoom = app.currentRoomId;
  fake.tableRows.room_chats = [kickChatRow('별빛', 'room-on', Date.now())];
  return app.loadRoomChatsFromCloud();
}).then(function () {
  return tick(40);
}).then(function () {
  globalThis.__res = {
    inRoom: globalThis.__inRoom,
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "상담사 방 입장: 부른 내담자가 없으면 방은 대기중": r"""
reset();
setupCounselor();
lobbyRooms();
fake.tableRows.speaker_queue = [];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  fake.calls.length = 0;
  return app.enterRoom('room-on', true);
}).then(function () {
  var room = app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {};
  globalThis.__res = {
    currentRoomId: app.currentRoomId,
    roomStatus: room.status || '',
    rpcStatuses: fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_set_room_status'; })
      .map(function (c) { return c.args.p_status; }),
    pingActive: app._roomStatusTimer != null,
    html: gridHtml(),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "상담사가 [상담하기]를 누르면 방이 상담 중": r"""
reset();
setupCounselor();
lobbyRooms();
fake.tableRows.speaker_queue = [queueRow('별빛', null, 'waiting')];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  return app.loadSpeakerQueue();
}).then(function () {
  globalThis.__before = {
    roomStatus: (app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {}).status || '',
    pingActive: app._roomStatusTimer != null
  };
  fake.calls.length = 0;
  // 서버 함수가 줄을 '부름(called)'으로 바꾸는 것을 흉내낸다.
  fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'called')];
  return app.callSpeaker('q-별빛');
}).then(function () {
  var room = app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {};
  globalThis.__res = {
    before: globalThis.__before,
    currentRoomId: app.currentRoomId,
    roomStatus: room.status || '',
    rpcStatuses: fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_set_room_status'; })
      .map(function (c) { return c.args.p_status; }),
    pingActive: app._roomStatusTimer != null,
    html: gridHtml(),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "[상담 완료]를 누르면 방이 바로 대기중으로 돌아간다": r"""
reset();
setupCounselor();
lobbyRooms();
fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'called')];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  return tick(10);
}).then(function () {
  globalThis.__before = {
    roomStatus: (app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {}).status || '',
    pingActive: app._roomStatusTimer != null
  };
  app.notifyRoomStatus('room-on');
  fake.calls.length = 0;
  // 서버 함수가 줄을 '상담 완료(done)'로 바꾸는 것을 흉내낸다.
  fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'done')];
  return app.setSpeakerStatus('q-별빛', 'done');
}).then(function () {
  app.notifyRoomStatus('room-on');
  var room = app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {};
  globalThis.__res = {
    before: globalThis.__before,
    roomStatus: room.status || '',
    rpcStatuses: fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_set_room_status'; })
      .map(function (c) { return c.args.p_status; }),
    pingActive: app._roomStatusTimer != null,
    html: gridHtml(),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "[내담자 내보내기]를 누르면 방이 바로 대기중으로 돌아간다": r"""
reset();
setupCounselor();
lobbyRooms();
fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'called')];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  globalThis.__before = {
    roomStatus: (app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {}).status || '',
    pingActive: app._roomStatusTimer != null
  };
  fake.calls.length = 0;
  fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'done')];
  return app.kickClientFromRoom();
}).then(function () {
  return tick(20);
}).then(function () {
  var room = app.state.rooms.find(function (r) { return r.id === 'room-on'; }) || {};
  globalThis.__res = {
    before: globalThis.__before,
    roomStatus: room.status || '',
    rpcStatuses: fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_set_room_status'; })
      .map(function (c) { return c.args.p_status; }),
    pingActive: app._roomStatusTimer != null,
    html: gridHtml(),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "60초 핑은 부른 내담자가 없으면 상담 중으로 덮어쓰지 않는다": r"""
reset();
setupCounselor();
lobbyRooms();
fake.tableRows.speaker_queue = [];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  return app.enterRoom('room-on', true);
}).then(function () {
  var origSetInterval = setInterval;
  var captured = null;
  setInterval = function (fn, ms) { captured = { fn: fn, ms: ms }; return 77; };
  fake.calls.length = 0;
  app.speakerQueue = [];
  app.startRoomStatusPing('room-on');
  var pingMs = captured ? captured.ms : 0;
  var timerSet = app._roomStatusTimer;
  if (captured) captured.fn();
  var afterEmpty = {
    timer: app._roomStatusTimer,
    rpcStatuses: fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_set_room_status'; })
      .map(function (c) { return c.args.p_status; })
  };
  // 부른 내담자가 생기면 핑이 다시 '상담 중'을 보낸다.
  fake.calls.length = 0;
  app.speakerQueue = [queueRow('별빛', 'room-on', 'called')];
  if (captured) captured.fn();
  var afterCalled = {
    rpcStatuses: fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_set_room_status'; })
      .map(function (c) { return c.args.p_status; })
  };
  app.stopRoomStatusPing();
  setInterval = origSetInterval;
  globalThis.__res = {
    ms: pingMs,
    timerSet: timerSet,
    afterEmpty: afterEmpty,
    afterCalled: afterCalled
  };
  globalThis.__done = true;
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

# ── 상담 완료 뒤 자동 퇴장 제거 · 상담사 [내담자 내보내기] ──────────────
p1 = res["상담 완료돼도 내담자는 방에 머물고, 나갔다 다시 들어오면 막힌다"]
checks.append(("상담 완료 전에는 내담자가 방에 들어가 있다",
               bool(p1) and p1.get("inRoom") == "room-on", p1))
checks.append(("[상담 완료] 뒤에도 내담자는 방에 그대로 머문다 (자동 퇴장 없음)",
               bool(p1) and p1.get("stayed", {}).get("roomId") == "room-on"
               and p1.get("stayed", {}).get("roomHidden") is False, p1))
checks.append(("자동 퇴장 안내 문구가 사라졌다",
               bool(p1) and not any("상담이 끝나 로비로 돌아왔어요" in x for x in p1.get("logs", [])),
               p1.get("logs") if p1 else None))
checks.append(("상담 완료 뒤 스스로 나갔다가 다시 들어오면 막힌다",
               bool(p1) and p1.get("currentRoomId") is None and p1.get("roomHidden") is True
               and p1.get("savedRoom") is None, p1))

p2 = res["줄에서 빠져도 내담자는 방에 머문다"]
checks.append(("줄에서 빠져도 내담자는 방에 머문다",
               bool(p2) and p2.get("inRoom") == "room-on" and p2.get("currentRoomId") == "room-on"
               and p2.get("roomHidden") is False, p2))

p3 = res["상담사 화면에만 [내담자 내보내기] 버튼"]
checks.append(("상담사 화면에는 [내담자 내보내기] 버튼이 보인다",
               bool(p3) and p3.get("currentRoomId") == "room-on" and p3.get("kickHidden") is False, p3))

p4 = res["관리자 화면에도 [내담자 내보내기] 버튼"]
checks.append(("관리자 화면에도 [내담자 내보내기] 버튼이 보인다",
               bool(p4) and p4.get("currentRoomId") == "room-off" and p4.get("kickHidden") is False, p4))

p5 = res["내담자 화면에는 [내담자 내보내기] 버튼이 없다"]
checks.append(("내담자 화면에서는 [내담자 내보내기] 버튼이 숨는다",
               bool(p5) and p5.get("currentRoomId") == "room-on" and p5.get("kickHidden") is True, p5))

p6 = res["내담자 기기는 내보내기를 실행할 수 없다"]
checks.append(("내담자가 kickClientFromRoom을 불러도 방에 그대로 있다",
               bool(p6) and p6.get("currentRoomId") == "room-on" and p6.get("inRoom") == "room-on", p6))
checks.append(("내담자 기기에서는 내보내기 신호가 나가지 않는다",
               bool(p6) and p6.get("broadcasts") == 0 and p6.get("inserts") == 0, p6))

p7 = res["상담사가 내보내면 실시간 신호와 방 기록이 함께 나간다"]
checks.append(("상담사가 내보내면 실시간 신호(room_kick)가 즉시 나간다",
               bool(p7) and p7.get("broadcasts") == 1, p7))
checks.append(("신호에는 방·닉네임·시각이 담긴다",
               bool(p7) and p7.get("bcastRoom") == "room-on" and p7.get("bcastNick") == "별빛"
               and (p7.get("bcastTs") or 0) > 0, p7))
checks.append(("같은 신호를 방 기록에도 한 줄 남긴다",
               bool(p7) and p7.get("inserts") >= 1 and p7.get("insertType") == "room_kick"
               and p7.get("insertRoom") == "room-on", p7))
checks.append(("방 기록에는 내담자 이름과 시각이 함께 저장된다",
               bool(p7) and (p7.get("parsed") or {}).get("nickname") == "별빛"
               and (p7.get("parsed") or {}).get("roomId") == "room-on"
               and ((p7.get("parsed") or {}).get("ts") or 0) > 0, p7))
checks.append(("상담사 화면에 '내담자를 로비로 내보냈어요' 안내가 뜬다",
               bool(p7) and any("내담자를 로비로 내보냈어요" in x for x in p7.get("logs", [])),
               p7.get("logs") if p7 else None))

p8 = res["내담자 기기: 내보내기 신호를 받으면 바로 로비로"]
checks.append(("내보내기 신호를 받은 내담자는 방에서 나간다",
               bool(p8) and p8.get("inRoom") == "room-on" and p8.get("currentRoomId") is None, p8))
checks.append(("내보낸 뒤 화면은 로비로 바뀐다",
               bool(p8) and p8.get("roomHidden") is True and p8.get("lobbyHidden") is False, p8))
checks.append(("내보낸 내담자 기기의 방 기억(arcana.lastRoom)이 지워진다",
               bool(p8) and p8.get("savedRoom") is None, p8))
checks.append(("내보낼 때 상담사가 마무리했다고 알려 준다",
               bool(p8) and any("상담사가 상담을 마무리해 로비로 이동했어요" in x for x in p8.get("logs", [])),
               p8.get("logs") if p8 else None))

p9 = res["내보낸 뒤 새로고침해도 다시 들어오지 못한다"]
checks.append(("내보낸 내담자는 새로고침해도 방으로 복귀하지 않는다",
               bool(p9) and not p9.get("error") and p9.get("currentRoomId") is None
               and p9.get("roomHidden") is True and p9.get("savedRoom") is None, p9))

p10 = res["다른 사람 이름의 내보내기 신호는 무시"]
checks.append(("다른 사람 이름의 내보내기 신호에는 방에 머문다",
               bool(p10) and p10.get("currentRoomId") == "room-on" and p10.get("roomHidden") is False, p10))

p11 = res["오래된 내보내기 신호는 무시"]
checks.append(("오래된 내보내기 신호에는 방에 머문다",
               bool(p11) and p11.get("currentRoomId") == "room-on", p11))

p12 = res["다른 방의 내보내기 신호는 무시"]
checks.append(("다른 방의 내보내기 신호에는 방에 머문다",
               bool(p12) and p12.get("currentRoomId") == "room-on", p12))

p13 = res["같은 내보내기 신호로 두 번 튕기지 않는다"]
checks.append(("한 번 내보내면 처리한 시각을 기기에 적어 둔다",
               bool(p13) and bool(p13.get("stored")) and p13.get("firstCurrentRoomId") is None, p13))
checks.append(("같은 신호가 다시 와도 오류 없이 로비에 머문다",
               bool(p13) and p13.get("currentRoomId") is None, p13))

p14 = res["방송을 놓쳐도 서버 기록으로 로비에 나간다"]
checks.append(("실시간 신호를 놓친 내담자도 서버 기록으로 로비로 나간다",
               bool(p14) and p14.get("inRoom") == "room-on" and p14.get("currentRoomId") is None
               and p14.get("roomHidden") is True, p14))
checks.append(("기록으로 나갈 때도 방 기억을 지운다", bool(p14) and p14.get("savedRoom") is None, p14))

# ── 방 상태를 실제 상담 상태와 맞춤 (입장·상담하기·상담 완료·내보내기) ──────
q1 = res["상담사 방 입장: 부른 내담자가 없으면 방은 대기중"]
checks.append(("상담사가 방에 들어가면 방 상태가 'waiting'이 된다",
               bool(q1) and q1.get("currentRoomId") == "room-on" and q1.get("roomStatus") == "waiting", q1))
checks.append(("방 입장 시 서버에는 'counseling'이 아니라 'waiting'만 보낸다",
               bool(q1) and q1.get("rpcStatuses") == ["waiting"], q1))
checks.append(("부른 내담자가 없으면 60초 핑도 켜지 않는다",
               bool(q1) and q1.get("pingActive") is False, q1))
checks.append(("로비 배지가 바로 '대기중'으로 바뀐다",
               bool(q1) and "● 상담 중" not in q1.get("html", "") and "대기중" in q1.get("html", ""),
               (q1 or {}).get("html", "")[:600]))

q2 = res["상담사가 [상담하기]를 누르면 방이 상담 중"]
checks.append(("[상담하기] 전에는 방이 대기중이다",
               bool(q2) and q2.get("before", {}).get("roomStatus") == "waiting"
               and q2.get("before", {}).get("pingActive") is False, q2))
checks.append(("[상담하기]를 누르면 방 상태가 'counseling'이 된다",
               bool(q2) and q2.get("roomStatus") == "counseling"
               and "counseling" in q2.get("rpcStatuses", []), q2))
checks.append(("[상담하기]를 누르면 60초 핑이 켜진다", bool(q2) and q2.get("pingActive") is True, q2))
checks.append(("로비 배지가 바로 '● 상담 중'으로 바뀐다",
               bool(q2) and "● 상담 중" in q2.get("html", ""), (q2 or {}).get("html", "")[:600]))

q3 = res["[상담 완료]를 누르면 방이 바로 대기중으로 돌아간다"]
checks.append(("[상담 완료] 전에는 방이 상담 중이고 핑이 켜져 있다",
               bool(q3) and q3.get("before", {}).get("roomStatus") == "counseling"
               and q3.get("before", {}).get("pingActive") is True, q3))
checks.append(("[상담 완료]를 누르면 방 상태가 즉시 'waiting'이 된다",
               bool(q3) and q3.get("roomStatus") == "waiting"
               and "waiting" in q3.get("rpcStatuses", []), q3))
checks.append(("[상담 완료]를 누르면 60초 핑이 멈춘다", bool(q3) and q3.get("pingActive") is False, q3))
checks.append(("로비 배지가 '대기중'으로 바뀐다",
               bool(q3) and "● 상담 중" not in q3.get("html", "") and "대기중" in q3.get("html", ""),
               (q3 or {}).get("html", "")[:600]))
checks.append(("[상담 완료] 전 상태 알림은 '상담 중' 안내다",
               bool(q3) and any("현재 상담 중이에요" in x for x in q3.get("logs", [])),
               (q3 or {}).get("logs")))
checks.append(("[상담 완료] 뒤 상태 알림도 '대기 중' 문구로 바뀐다",
               bool(q3) and any("현재 대기 중이에요" in x for x in q3.get("logs", [])),
               (q3 or {}).get("logs")))

q4 = res["[내담자 내보내기]를 누르면 방이 바로 대기중으로 돌아간다"]
checks.append(("[내담자 내보내기] 전에는 방이 상담 중이고 핑이 켜져 있다",
               bool(q4) and q4.get("before", {}).get("roomStatus") == "counseling"
               and q4.get("before", {}).get("pingActive") is True, q4))
checks.append(("[내담자 내보내기]를 누르면 방 상태가 즉시 'waiting'이 된다",
               bool(q4) and q4.get("roomStatus") == "waiting"
               and "waiting" in q4.get("rpcStatuses", []), q4))
checks.append(("[내담자 내보내기]를 누르면 60초 핑이 멈춘다", bool(q4) and q4.get("pingActive") is False, q4))
checks.append(("로비 배지가 '대기중'으로 바뀐다",
               bool(q4) and "● 상담 중" not in q4.get("html", "") and "대기중" in q4.get("html", ""),
               (q4 or {}).get("html", "")[:600]))
checks.append(("내보내기 안내 문구는 그대로 뜬다",
               bool(q4) and any("내담자를 로비로 내보냈어요" in x for x in q4.get("logs", [])),
               (q4 or {}).get("logs")))

q5 = res["60초 핑은 부른 내담자가 없으면 상담 중으로 덮어쓰지 않는다"]
checks.append(("핑 주기는 60초(60000ms)다", bool(q5) and q5.get("ms") == 60000, q5))
checks.append(("핑이 켜지면 타이머가 등록된다", bool(q5) and q5.get("timerSet") is not None, q5))
checks.append(("부른 내담자가 없을 때 핑은 'counseling'을 보내지 않고 멈춘다",
               bool(q5) and q5.get("afterEmpty", {}).get("rpcStatuses") == []
               and q5.get("afterEmpty", {}).get("timer") is None, q5))
checks.append(("부른 내담자가 있으면 핑이 'counseling'을 보낸다",
               bool(q5) and "counseling" in q5.get("afterCalled", {}).get("rpcStatuses", []), q5))

# ── 코드 정적 점검 ────────────────────────────────────────────────
checks.append(("notifyRoomStatus 함수가 앱에 있다", "notifyRoomStatus(roomId) {" in html))
checks.append(("enterRoom 앞부분에 내담자 차단이 있다",
               "if (this.isClientUser()) {" in html[html.find("async openRoom(roomId, silentEntry) {"):html.find("async openRoom(roomId, silentEntry) {") + 900]))
checks.append(("내담자는 상담사가 부른 사람만 들어가는지 확인한다", "hasCalledTicket" in html))
checks.append(("줄 동기화 때 내담자 화면을 자동으로 맞춘다", "syncClientRoomByQueue" in html))
checks.append(("새로고침 복귀에도 내담자 차단이 있다", "const restoreAllowed = !this.isClientUser() || await this.hasCalledTicket(savedRoom);" in html))
checks.append(("내담자 차단 시 방 기억(LAST_ROOM_KEY)을 지운다",
               html.count("localStorage.removeItem(LAST_ROOM_KEY)") >= 2))
checks.append(("상담사·관리자 전용 [내담자 내보내기] 버튼이 있다",
               'id="roomKickClientBtn"' in html and "app.kickClientFromRoom()" in html
               and "🚪 내담자 내보내기" in html))
checks.append(("내보내기 버튼은 내담자 화면에서 숨는다",
               "kickBtn.classList.toggle('hidden', isClient)" in html))
checks.append(("내보내기 기능에 내담자 권한 검사가 있다",
               "async kickClientFromRoom() {" in html
               and "if (this.isClientUser()) return;" in html[html.find("async kickClientFromRoom() {"):html.find("async kickClientFromRoom() {") + 400]))
checks.append(("방 실시간 채널이 내보내기 신호(room_kick)를 듣는다",
               ".on('broadcast', { event: 'room_kick' }" in html))
checks.append(("방 기록 동기화도 내보내기 신호를 본다",
               "m.msgType === 'room_kick'" in html))
checks.append(("줄 동기화는 더 이상 내담자를 자동으로 내보내지 않는다",
               "exitRoomToLobby" not in html[html.find("async syncClientRoomByQueue() {"):html.find("async syncClientRoomByQueue() {") + 1400]))
checks.append(("방 입장 때 무조건 'counseling'으로 켜지 않고 상담 상태에 맞춘다",
               "await this.loadSpeakerQueue();" in html[html.find("if (staffInRoom) {"):html.find("if (staffInRoom) {") + 500]
               and "syncRoomStatusWithQueue(room.id)" in html[html.find("if (staffInRoom) {"):html.find("if (staffInRoom) {") + 500]))
checks.append(("핑 콜백은 called 내담자가 없으면 덮어쓰지 않는다",
               "if (!this.roomHasCalledClient(roomId)) {" in html[html.find("startRoomStatusPing(roomId) {"):html.find("startRoomStatusPing(roomId) {") + 500]))
checks.append(("방 상태를 바꾸면 로컬 방 목록과 로비 화면도 바로 갱신한다",
               "applyLocalRoomStatus(roomId, status);" in html and "this.renderLobby();" in html[html.find("applyLocalRoomStatus(roomId, status) {"):html.find("applyLocalRoomStatus(roomId, status) {") + 400]))
checks.append(("[상담하기]는 즉시 '상담 중'+핑으로 맞춘다",
               "if (targetRoomId) await this.syncRoomStatusWithQueue(targetRoomId);" in html))
checks.append(("[상담 완료]는 다른 called 내담자가 없으면 '대기중'+핑 정지로 맞춘다",
               "if (targetRoomId) await this.syncRoomStatusWithQueue(targetRoomId, id);" in html))
checks.append(("[내담자 내보내기]도 방 상태를 상담 상태에 맞춘다",
               "await this.syncRoomStatusWithQueue(roomId);" in html[html.find("async kickClientFromRoom() {"):html.find("async kickClientFromRoom() {") + 2600]))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
