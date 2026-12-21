# -*- coding: utf-8 -*-
# 내담자 상담사 호출 팝업 알림 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_내담자_호출팝업_앱로직.py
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

# ── 호출 팝업 전용 도우미 ───────────────────────────────────────────────
BASE += r"""
function freshModal() {
  app._callPopupShowingKey = '';
  app._callPopupRoomId = '';
  var m = document.getElementById('clientCallModal');
  m.classList.add('hidden');
  m.classList.remove('flex');
  return m;
}
function popupInfo() {
  return {
    hidden: el('clientCallModal').classList.contains('hidden'),
    flex: el('clientCallModal').classList.contains('flex'),
    showingKey: app._callPopupShowingKey || '',
    roomId: app._callPopupRoomId || '',
    title: el('clientCallTitle').textContent || '',
    bodyHtml: el('clientCallBody').innerHTML || '',
    bodyText: String(el('clientCallBody').innerHTML || '').replace(/<[^>]*>/g, ''),
    roomHtml: el('clientCallRoom').innerHTML || '',
    roomText: String(el('clientCallRoom').innerHTML || '').replace(/<[^>]*>/g, ''),
    ack: localStorage.getItem('arcana.callPopupAck') || ''
  };
}
function calledRow(nickname, roomId, calledAt, id) {
  var r = queueRow(nickname, roomId, 'called');
  if (id) r.id = id;
  r.called_at = calledAt || '2026-12-20T10:00:00.000Z';
  r.counselor = '유진';
  return r;
}
"""

SCENARIOS = {
    "호출 팝업 마크업·스타일·버튼": r"""
globalThis.__res = {
  hasModal: !!document.getElementById('clientCallModal'),
  title: el('clientCallTitle').textContent,
  enterBtn: el('clientCallEnterBtn').textContent,
  laterBtn: el('clientCallLaterBtn').textContent
};
globalThis.__done = true;
""",
    "신청한 내담자: 상담사 호출 → 팝업 표시(닉네임·상담사·방 이름)": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'waiting')];
  return app.loadSpeakerQueue().then(function () { return tick(40); });
}).then(function () {
  globalThis.__before = popupInfo();
  // 상담사가 [상담하기]를 누름 (줄이 called + called_at, counselor 기록)
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(60); });
}).then(function () {
  globalThis.__res = {
    before: globalThis.__before,
    after: popupInfo(),
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "다른 내담자 호출에는 팝업이 뜨지 않는다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [calledRow('다른별', 'room-on', '2026-12-20T10:00:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(40); });
}).then(function () {
  globalThis.__res = { info: popupInfo(), currentRoomId: app.currentRoomId, logs: logs.slice() };
  globalThis.__done = true;
});
""",
    "잠시 뒤 확인 → 같은 호출 건은 다시 안 뜬다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(50); });
}).then(function () {
  globalThis.__shown = popupInfo();
  app.dismissCallPopup();
  globalThis.__afterDismiss = popupInfo();
  // 같은 호출 건으로 다시 동기화한다. (로비에 있어도 ack 때문에 다시 뜨지 않아야 한다)
  return app.exitRoomToLobby(false).then(function () { return tick(20); });
}).then(function () {
  globalThis.__inLobby = app.currentRoomId;
  return app.loadSpeakerQueue().then(function () { return tick(50); });
}).then(function () {
  globalThis.__res = {
    shown: globalThis.__shown,
    afterDismiss: globalThis.__afterDismiss,
    lobbyRoomId: globalThis.__inLobby,
    again: popupInfo()
  };
  globalThis.__done = true;
});
""",
    "새로 다시 호출되면(새 called_at) 팝업이 다시 뜬다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  // 앞선 호출 건은 이미 '잠시 뒤 확인'으로 닫아 둔 상태
  localStorage.setItem('arcana.callPopupAck', 'q-별빛|2026-12-20T10:00:00.000Z');
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:05:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(50); });
}).then(function () {
  globalThis.__res = { info: popupInfo(), currentRoomId: app.currentRoomId };
  globalThis.__done = true;
});
""",
    "지금 상담방 들어가기 버튼 → 입장 + 팝업 닫힘": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  // 아직 자동 입장 전에 팝업이 떠 있는 상태를 만든다.
  var shown = app.showClientCallPopup(fake.tableRows.speaker_queue[0], 'room-on');
  globalThis.__shown = shown ? popupInfo() : null;
  globalThis.__beforeRoom = app.currentRoomId;
  return app.enterRoomFromCallPopup().then(function () { return tick(80); });
}).then(function () {
  globalThis.__res = {
    shown: globalThis.__shown,
    beforeRoom: globalThis.__beforeRoom,
    after: popupInfo(),
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    savedRoom: localStorage.getItem('arcana.lastRoom'),
    logs: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "자동 안내로 이미 방에 들어가 있을 때 버튼을 누르면 팝업만 닫힌다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(60); });
}).then(function () {
  globalThis.__auto = { info: popupInfo(), roomId: app.currentRoomId };
  return app.enterRoomFromCallPopup().then(function () { return tick(20); });
}).then(function () {
  globalThis.__res = {
    auto: globalThis.__auto,
    after: popupInfo(),
    currentRoomId: app.currentRoomId,
    roomHidden: el('roomView').classList.contains('hidden'),
    lobbyHidden: el('lobbyView').classList.contains('hidden'),
    ack: localStorage.getItem('arcana.callPopupAck') || ''
  };
  globalThis.__done = true;
});
""",
    "이미 그 상담방에 들어가 있으면 팝업이 안 뜬다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  app.currentRoomId = 'room-on';
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(40); });
}).then(function () {
  globalThis.__res = { info: popupInfo(), currentRoomId: app.currentRoomId };
  globalThis.__done = true;
});
""",
    "호출이 끝나면(done) 떠 있던 팝업이 닫힌다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  return app.loadSpeakerQueue().then(function () { return tick(60); });
}).then(function () {
  globalThis.__shown = popupInfo();
  fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'done')];
  return app.loadSpeakerQueue().then(function () { return tick(30); });
}).then(function () {
  globalThis.__res = { shown: globalThis.__shown, after: popupInfo() };
  globalThis.__done = true;
});
""",
    "4초 폴링(pollMyQueueQuickly)이 호출을 감지해 팝업을 띄운다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  localStorage.setItem('arcana.queueNickname', '별빛');
  fake.tableRows.speaker_queue = [queueRow('별빛', 'room-on', 'waiting')];
  return app.loadSpeakerQueue().then(function () { return tick(40); });
}).then(function () {
  globalThis.__before = popupInfo();
  fake.tableRows.speaker_queue = [calledRow('별빛', 'room-on', '2026-12-20T10:00:00.000Z')];
  app.pollMyQueueQuickly();
  return tick(80);
}).then(function () {
  globalThis.__res = { before: globalThis.__before, after: popupInfo(), currentRoomId: app.currentRoomId };
  globalThis.__done = true;
});
""",
    "실시간 구독 등록(speaker_queue)": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
app.speakerQueueChannel = null;
app.subscribeSpeakerQueueRealtime();
globalThis.__res = {
  channelSet: !!app.speakerQueueChannel,
  repeatedOk: (function () { try { app.subscribeSpeakerQueueRealtime(); return true; } catch (e) { return false; } })()
};
globalThis.__done = true;
""",
    "웹 알림은 Notification 권한이 이미 granted일 때만 보낸다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
globalThis.__created = [];
function FakeNotification(title, opts) {
  globalThis.__created.push({ title: title, body: (opts && opts.body) || '', tag: (opts && opts.tag) || '' });
  this.close = function () {};
}
FakeNotification.permission = 'granted';
globalThis.Notification = FakeNotification;
var grantedRes = app.notifyClientCallWebPush('k1', '별빛님, 유진 상담사님이 지금 부르고 있어요!', '상담중인 방');
var grantedCount = globalThis.__created.length;
FakeNotification.permission = 'default';
var defaultRes = app.notifyClientCallWebPush('k2', '별빛님, 유진 상담사님이 지금 부르고 있어요!', '상담중인 방');
var defaultCount = globalThis.__created.length;
FakeNotification.permission = 'denied';
var deniedRes = app.notifyClientCallWebPush('k3', '별빛님, 유진 상담사님이 지금 부르고 있어요!', '상담중인 방');
delete globalThis.Notification;
var noneRes = app.notifyClientCallWebPush('k4', '별빛님', '상담중인 방');
globalThis.__res = {
  grantedRes: grantedRes, grantedCount: grantedCount, created: globalThis.__created,
  defaultRes: defaultRes, defaultCount: defaultCount, deniedRes: deniedRes, noneRes: noneRes
};
globalThis.__done = true;
""",
    "차임벨: AudioContext가 없으면 조용히 넘어가고, 있으면 부드러운 음을 울린다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
var withoutCtx = app.playCallChime();
globalThis.__osc = [];
function FakeGain() { this.gain = { setValueAtTime: function () {}, exponentialRampToValueAtTime: function () {} }; this.connect = function () {}; }
function FakeOsc() { this.frequency = { setValueAtTime: function () {} }; this.connect = function () {}; this.start = function () {}; this.stop = function () {}; }
function FakeAudioContext() {
  var self = this;
  this.state = 'running'; this.currentTime = 0; this.destination = {};
  this.createOscillator = function () { var o = new FakeOsc(); globalThis.__osc.push(o); return o; };
  this.createGain = function () { return new FakeGain(); };
  return self;
}
window.AudioContext = FakeAudioContext;
app._callChimeCtx = null;
var withCtx = app.playCallChime();
delete window.AudioContext;
app._callChimeCtx = null;
globalThis.__res = { withoutCtx: withoutCtx, withCtx: withCtx, oscCount: globalThis.__osc.length };
globalThis.__done = true;
""",
    "불린 내담자 새로고침 복귀 때는 호출 팝업이 방을 가리지 않는다": r"""
reset(); setupClient(); lobbyRooms(); freshModal();
localStorage.setItem('arcana.lastRoom', 'room-on');
queueCalled('별빛', 'room-on', 'called');
fake.tableRows.speaker_queue[0].called_at = '2026-12-20T10:00:00.000Z';
fake.tableRows.speaker_queue[0].counselor = '유진';
globalThis.__done = false;
app.init().then(function () {
  return tick(60).then(function () {
    globalThis.__res = {
      currentRoomId: app.currentRoomId,
      roomHidden: el('roomView').classList.contains('hidden'),
      info: popupInfo()
    };
    globalThis.__done = true;
  });
}).catch(function (e) {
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

m = res["호출 팝업 마크업·스타일·버튼"]
checks.append(("호출 팝업 모달(#clientCallModal)이 있다", bool(m) and m.get("hasModal") is True, m))
checks.append(("제목은 '🔔 상담사 호출 알림'", 'id="clientCallTitle"' in html and '>🔔 상담사 호출 알림</h3>' in html, None))
checks.append(("버튼: '🚪 지금 상담방 들어가기'", 'id="clientCallEnterBtn"' in html and '>🚪 지금 상담방 들어가기</button>' in html, None))
checks.append(("버튼: '잠시 뒤 확인'", 'id="clientCallLaterBtn"' in html and '>잠시 뒤 확인</button>' in html, None))
checks.append(("입장 버튼은 app.enterRoomFromCallPopup() 호출", 'onclick="app.enterRoomFromCallPopup()"' in html and 'id="clientCallEnterBtn"' in html, None))
checks.append(("닫기 버튼은 app.dismissCallPopup() 호출", 'onclick="app.dismissCallPopup()"' in html and 'id="clientCallLaterBtn"' in html, None))
checks.append(("팝업 마크업이 다크 금박 스타일 클래스(ctl-call-card)를 쓴다", 'id="clientCallModal"' in html and "ctl-call-card" in html, None))
checks.append(("팝업 CSS: 어두운 배경 + 금박 테두리 + 320px 카드", "#clientCallModal" in html and "border: 1.5px solid rgba(231, 199, 122, 0.88)" in html and "max-width: 320px" in html, None))
checks.append(("팝업 CSS: 숨김 규칙(.hidden)이 표시 규칙보다 우선", "#clientCallModal.hidden { display: none !important; }" in html and "#clientCallModal.flex { display: flex; }" in html, None))

a = res["신청한 내담자: 상담사 호출 → 팝업 표시(닉네임·상담사·방 이름)"]
checks.append(("호출 전에는 팝업이 떠 있지 않다", bool(a) and a["before"].get("hidden") is True and a["before"].get("showingKey") == "", a["before"] if a else None))
checks.append(("모달이 표시 상태가 된다(hidden 제거 + flex)", bool(a) and a["after"].get("hidden") is False and a["after"].get("flex") is True, a["after"] if a else None))
checks.append(("제목 '🔔 상담사 호출 알림'", bool(a) and a["after"].get("title") == "🔔 상담사 호출 알림", a["after"].get("title") if a else None))
checks.append(("본문: '별빛님, 유진 상담사님이 지금 부르고 있어요!'", bool(a) and "별빛님, 유진 상담사님이 지금 부르고 있어요!" in a["after"].get("bodyText", ""), a["after"].get("bodyText") if a else None))
checks.append(("방 이름 '「상담중인 방」' 표시", bool(a) and "「상담중인 방」" in a["after"].get("roomText", ""), a["after"].get("roomText") if a else None))
checks.append(("호출 건 열쇠는 id + called_at", bool(a) and a["after"].get("showingKey") == "q-별빛|2026-12-20T10:00:00.000Z", a["after"].get("showingKey") if a else None))
checks.append(("기존 자동 안내는 유지되어 방으로 들어간다", bool(a) and a.get("currentRoomId") == "room-on" and a.get("roomHidden") is False, a))

c = res["다른 내담자 호출에는 팝업이 뜨지 않는다"]
checks.append(("남의 호출에는 팝업이 뜨지 않는다", bool(c) and c["info"].get("hidden") is True and c["info"].get("showingKey") == "", c["info"] if c else None))
checks.append(("남의 호출로 내가 방에 끌려가지 않는다", bool(c) and c.get("currentRoomId") is None, c))

d = res["잠시 뒤 확인 → 같은 호출 건은 다시 안 뜬다"]
checks.append(("처음에는 팝업이 떠 있다", bool(d) and d["shown"].get("hidden") is False and d["shown"].get("showingKey") == "q-별빛|2026-12-20T10:00:00.000Z", d["shown"] if d else None))
checks.append(("'잠시 뒤 확인'을 누르면 팝업이 닫힌다", bool(d) and d["afterDismiss"].get("hidden") is True and d["afterDismiss"].get("showingKey") == "", d["afterDismiss"] if d else None))
checks.append(("닫은 호출 건을 localStorage에 기록한다", bool(d) and d["afterDismiss"].get("ack") == "q-별빛|2026-12-20T10:00:00.000Z", d["afterDismiss"].get("ack") if d else None))
checks.append(("로비에서 같은 호출 건을 다시 동기화해도 팝업이 안 뜬다", bool(d) and d["again"].get("hidden") is True and d["again"].get("showingKey") == "", d["again"] if d else None))

e = res["새로 다시 호출되면(새 called_at) 팝업이 다시 뜬다"]
checks.append(("닫아 둔 호출 건이어도 새 called_at 이면 팝업이 다시 뜬다", bool(e) and e["info"].get("hidden") is False and e["info"].get("showingKey") == "q-별빛|2026-12-20T10:05:00.000Z", e["info"] if e else None))
checks.append(("재호출 팝업에도 닉네임·상담사·방이 보인다", bool(e) and "별빛님, 유진 상담사님이 지금 부르고 있어요!" in e["info"].get("bodyText", "") and "「상담중인 방」" in e["info"].get("roomText", ""), e["info"].get("bodyText") if e else None))

f = res["지금 상담방 들어가기 버튼 → 입장 + 팝업 닫힘"]
checks.append(("버튼을 누르기 전 팝업이 떠 있다", bool(f) and f["shown"] and f["shown"].get("hidden") is False and f.get("beforeRoom") is None, f["shown"] if f else None))
checks.append(("'지금 상담방 들어가기'를 누르면 팝업이 닫힌다", bool(f) and f["after"].get("hidden") is True and f["after"].get("showingKey") == "", f["after"] if f else None))
checks.append(("'지금 상담방 들어가기'를 누르면 해당 방에 들어간다", bool(f) and f.get("currentRoomId") == "room-on" and f.get("roomHidden") is False and f.get("lobbyHidden") is True, f))
checks.append(("입장한 방을 기기에 기억한다(arcana.lastRoom)", bool(f) and f.get("savedRoom") == "room-on", f.get("savedRoom") if f else None))
checks.append(("누른 호출 건을 확인(ack) 처리한다", bool(f) and f["after"].get("ack") == "q-별빛|2026-12-20T10:00:00.000Z", f["after"].get("ack") if f else None))

g = res["자동 안내로 이미 방에 들어가 있을 때 버튼을 누르면 팝업만 닫힌다"]
checks.append(("자동 안내로 방에 들어가도 호출 팝업은 떠 있다", bool(g) and g["auto"]["info"].get("hidden") is False and g["auto"].get("roomId") == "room-on", g["auto"] if g else None))
checks.append(("그 상태에서 버튼을 누르면 방은 그대로, 팝업만 닫힌다", bool(g) and g["after"].get("hidden") is True and g.get("currentRoomId") == "room-on" and g.get("roomHidden") is False and g.get("lobbyHidden") is True, g))

h = res["이미 그 상담방에 들어가 있으면 팝업이 안 뜬다"]
checks.append(("이미 그 방 안이면 호출 팝업으로 가리지 않는다", bool(h) and h["info"].get("hidden") is True and h["info"].get("showingKey") == "", h["info"] if h else None))

i = res["호출이 끝나면(done) 떠 있던 팝업이 닫힌다"]
checks.append(("호출 중에는 팝업이 떠 있다", bool(i) and i["shown"].get("hidden") is False, i["shown"] if i else None))
checks.append(("호출이 done 으로 바뀌면 팝업이 닫힌다", bool(i) and i["after"].get("hidden") is True and i["after"].get("showingKey") == "", i["after"] if i else None))

j = res["4초 폴링(pollMyQueueQuickly)이 호출을 감지해 팝업을 띄운다"]
checks.append(("폴링 전에는 팝업이 없다", bool(j) and j["before"].get("hidden") is True, j["before"] if j else None))
checks.append(("pollMyQueueQuickly가 호출 변화를 감지해 팝업을 띄운다", bool(j) and j["after"].get("hidden") is False and j["after"].get("showingKey") == "q-별빛|2026-12-20T10:00:00.000Z", j["after"] if j else None))
checks.append(("4초 폴링과 실시간 구독을 init에서 등록한다", "setInterval(() => this.pollMyQueueQuickly(), 4000)" in html and "this.subscribeSpeakerQueueRealtime();" in html, None))
checks.append(("speaker_queue 실시간 구독: table speaker_queue, 채널 speaker-queue-live", "'speaker-queue-live'" in html and "table: 'speaker_queue'" in html and "'postgres_changes'" in html, None))
checks.append(("loadSpeakerQueue가 called_at 까지 읽는다", "select('id,nickname,status,created_at,called_at,counselor,room_id')" in html, None))

k = res["실시간 구독 등록(speaker_queue)"]
checks.append(("subscribeSpeakerQueueRealtime 이 채널을 만든다", bool(k) and k.get("channelSet") is True and k.get("repeatedOk") is True, k))

l = res["웹 알림은 Notification 권한이 이미 granted일 때만 보낸다"]
checks.append(("권한이 granted 면 웹 알림을 1건 보낸다", bool(l) and l.get("grantedRes") is True and l.get("grantedCount") == 1, l))
checks.append(("웹 알림 제목은 '🔔 상담사 호출 알림'", bool(l) and l.get("created") and l["created"][0].get("title") == "🔔 상담사 호출 알림", l.get("created") if l else None))
checks.append(("웹 알림 본문에 닉네임·상담사·방 이름이 들어간다", bool(l) and l.get("created") and "별빛님, 유진 상담사님이 지금 부르고 있어요!" in l["created"][0].get("body", "") and "「상담중인 방」" in l["created"][0].get("body", ""), l.get("created") if l else None))
checks.append(("default/denied/Notification 없음이면 웹 알림을 보내지 않는다", bool(l) and l.get("defaultRes") is False and l.get("deniedRes") is False and l.get("noneRes") is False and l.get("defaultCount") == 1, l))
checks.append(("호출 알림 자동 경로는 권한 요청(requestPermission)을 하지 않는다",
               "requestPermission" not in html[html.find("notifyClientCallWebPush(key, bodyText, roomTitle) {"):html.find("notifyStaffQueueWebPush(")], None))
checks.append(("권한 요청은 상담사가 알림 버튼(enableStaffQueueAlerts)을 눌렀을 때만 한다",
               'onclick="app.enableStaffQueueAlerts()"' in html and "Notification.requestPermission()" in html, None))

n = res["차임벨: AudioContext가 없으면 조용히 넘어가고, 있으면 부드러운 음을 울린다"]
checks.append(("AudioContext가 없어도 오류 없이 넘어간다", bool(n) and n.get("withoutCtx") is False, n))
checks.append(("AudioContext가 있으면 차임벨 음 4개를 울린다", bool(n) and n.get("withCtx") is True and n.get("oscCount") == 4, n))

o = res["불린 내담자 새로고침 복귀 때는 호출 팝업이 방을 가리지 않는다"]
checks.append(("새로고침해도 불린 내담자는 방으로 복귀한다", bool(o) and not o.get("error") and o.get("currentRoomId") == "room-on" and o.get("roomHidden") is False, o))
checks.append(("이미 방에 들어가 복귀했으므로 팝업은 뜨지 않는다", bool(o) and o["info"].get("hidden") is True and o["info"].get("showingKey") == "", o["info"] if o else None))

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
