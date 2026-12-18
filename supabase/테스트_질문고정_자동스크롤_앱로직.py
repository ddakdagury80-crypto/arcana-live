# -*- coding: utf-8 -*-
# 채팅 질문 고정(누적) + 상담사 화면 표시 + 질문 지우기 + 자동 스크롤 위치 보존 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_질문고정_자동스크롤_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 (스크롤·classList 상태 추적 포함) ──────────────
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
  pgHandler: null,
  broadcastHandlers: {},
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    if (name === 'arcana_delete_question' && fake.rpcResult) return Promise.resolve(fake.rpcResult);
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
      select: function (cols) { this._op = 'select'; this._cols = cols; return this; },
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
      maybeSingle: function () { return Promise.resolve({ data: null, error: null }); },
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
    // 3단계 잠금 뒤로는 채팅 저장에 '로그인한 기기'(익명 세션)가 필요하다.
    // 이 검사는 '질문이 question 으로 저장되는지'를 보는 것이므로 세션이 있는 기기를 흥내낸다.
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
  fake.selectError = null;
  fake.deleteRows = [];
  fake.deleteError = null;
  fake.rpcResult = null;
  fake.pgHandler = null;
  fake.broadcastHandlers = {};
  _store = {};
  _els = {};
  logs.length = 0;
  app.state.chats = {};
  app.state.currentUser = null;
  app.state.users = [];
  app.state.rooms = [];
  app.currentRoomId = null;
  app.chatChannel = null;
  app._lastChatHtml = null;
  app._lastPinnedHtml = null;
  app._scrollToBottomNext = false;
  app._deletedQuestionIds = null;
  app.adminUserId = null;
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function box() { return document.getElementById('chatLogBox'); }
function pinnedHtml() { return document.getElementById('pinnedQuestionList').innerHTML; }
function pinnedLabel() { return document.getElementById('pinnedQuestionLabel').textContent; }
function pinnedCount() { return document.getElementById('pinnedQuestionCount').textContent; }
function deleteBtnCount() { return (pinnedHtml().match(/deletePinnedQuestion/g) || []).length; }
// 새로고침: 화면 요소와 기억은 새로, 브라우저 저장소(localStorage)는 그대로 둔다.
function reloadDevice() {
  _els = {};
  app.state.chats = {};
  app._lastChatHtml = null;
  app._lastPinnedHtml = null;
  app._deletedQuestionIds = null;
}
function setupClientRoom() {
  app.state.users = [{ id: 'u-client', name: '내담자', role: 'client', coins: 10 }];
  app.state.currentUser = 'u-client';
  app.state.rooms = [{
    id: 'room-1', title: '테스트 상담방', hostName: '상담사', hostId: 'u-host', category: '연애', price: '10',
    spreads: [1, 3, 5], spreadCount: 3
  }];
  app.currentRoomId = 'room-1';
}
function setupCounselorRoom() {
  app.state.users = [{ id: 'u-host', name: '상담사', role: 'counselor', coins: 0 }];
  app.state.currentUser = 'u-host';
  app.state.rooms = [{
    id: 'room-1', title: '테스트 상담방', hostName: '상담사', hostId: 'u-host', category: '연애', price: '10',
    spreads: [1, 3, 5], spreadCount: 3
  }];
  app.currentRoomId = 'room-1';
}
var Q1 = '11111111-1111-4111-8111-111111111101';
var Q2 = '11111111-1111-4111-8111-111111111102';
function twoQuestions() {
  return [
    { id: Q1, sender: '내담자', senderRole: 'client', msgType: 'question', text: '첫 번째 질문', time: '10:01' },
    { id: '11111111-1111-4111-8111-111111111103', sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '대화', time: '10:02' },
    { id: Q2, sender: '내담자', senderRole: 'client', msgType: 'question', text: '두 번째 질문', time: '10:03' }
  ];
}
"""

SCENARIOS = {
    # 2026-12-18: 내담자는 상담방에 직접 들어가지 않게 바뀌었다. (입장 버튼 → 상담 상태 알림)
    # 그래서 방 안에서 일어나는 일(채팅·질문 복원·실시간 수신)은 상담사 화면으로 확인한다.
    "맨 아래에 있을 때 자동으로 맨 아래로": r"""
reset();
setupClientRoom();
var b = box();
b.scrollHeight = 500; b.clientHeight = 200; b.scrollTop = 300;
app.state.chats['room-1'] = [
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '안녕하세요', time: '10:00' }
];
app.renderChat();
globalThis.__res = { after: b.scrollTop, html: b.innerHTML };
""",
    "위로 올려 보는 중이면 스크롤 위치 유지": r"""
reset();
setupClientRoom();
var b = box();
b.scrollHeight = 1000; b.clientHeight = 200; b.scrollTop = 100;
app.state.chats['room-1'] = [
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '첫 메시지', time: '10:00' }
];
app.renderChat();
var afterFirst = b.scrollTop;
app.state.chats['room-1'].push({ sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '새 메시지', time: '10:01' });
app.renderChat();
globalThis.__res = { afterFirst: afterFirst, afterSecond: b.scrollTop, html: b.innerHTML };
""",
    "내가 보낸 채팅은 강제로 맨 아래로": r"""
reset();
setupClientRoom();
var b = box();
b.scrollHeight = 1000; b.clientHeight = 200; b.scrollTop = 100;
app.state.chats['room-1'] = [
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '지난 대화', time: '10:00' }
];
el('chatInput').value = '제가 보낸 메시지';
globalThis.__done = false;
app.sendChatMessage({ preventDefault: function () {} }).then(function () {
  globalThis.__res = {
    after: b.scrollTop,
    last: app.state.chats['room-1'][app.state.chats['room-1'].length - 1],
    html: b.innerHTML
  };
  globalThis.__done = true;
});
""",
    "질문 올리기: 서버 저장·상태·고정 패널·강조 블록": r"""
reset();
setupClientRoom();
var b = box();
b.scrollHeight = 800; b.clientHeight = 200; b.scrollTop = 100;
app.applyRoomRoleLayout();
var formVisibleForClient = !el('clientQuestionForm').classList.contains('hidden');
el('clientQuestionInput').value = '  그 사람은 지금 나를 어떻게 생각하고 있을까요?  ';
globalThis.__done = false;
app.sendClientQuestion({ preventDefault: function () {} }).then(function () {
  var inserts = fake.calls.filter(function (c) { return c.kind === 'insert' && c.table === 'room_chats'; });
  globalThis.__res = {
    formVisibleForClient: formVisibleForClient,
    inserts: inserts,
    chats: app.state.chats['room-1'],
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    pinnedLabel: pinnedLabel(),
    deleteBtnCount: deleteBtnCount(),
    sentTime: app.state.chats['room-1'][app.state.chats['room-1'].length - 1].time,
    chatHtml: b.innerHTML,
    inputValue: el('clientQuestionInput').value,
    scrollTop: b.scrollTop
  };
  globalThis.__done = true;
});
""",
    "질문을 두 번 올리면 아래로 쌓인다": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
el('clientQuestionInput').value = '첫 질문입니다';
globalThis.__done = false;
app.sendClientQuestion({ preventDefault: function () {} }).then(function () {
  el('clientQuestionInput').value = '두 번째 질문입니다';
  return app.sendClientQuestion({ preventDefault: function () {} });
}).then(function () {
  globalThis.__res = {
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    firstPos: pinnedHtml().indexOf('첫 질문입니다'),
    secondPos: pinnedHtml().indexOf('두 번째 질문입니다'),
    chats: app.state.chats['room-1'].length,
    saved: localStorage.getItem('arcana_room_chat_sync_v1_room-1')
  };
  globalThis.__done = true;
});
""",
    "새로고침해도 쌓인 질문 두 개가 그대로": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
el('clientQuestionInput').value = '첫 질문입니다';
globalThis.__done = false;
app.sendClientQuestion({ preventDefault: function () {} }).then(function () {
  el('clientQuestionInput').value = '두 번째 질문입니다';
  return app.sendClientQuestion({ preventDefault: function () {} });
}).then(function () {
  reloadDevice();
  setupClientRoom();
  app.applyRoomRoleLayout();
  app.pullSavedChatsOnly('room-1');
  globalThis.__res = {
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    firstPos: pinnedHtml().indexOf('첫 질문입니다'),
    secondPos: pinnedHtml().indexOf('두 번째 질문입니다'),
    chatCount: (app.state.chats['room-1'] || []).length
  };
  globalThis.__done = true;
});
""",
    "상담사 화면: 고정 질문이 보이고 질문 입력 칸은 숨김": r"""
reset();
setupCounselorRoom();
app.applyRoomRoleLayout();
var formHiddenForStaff = el('clientQuestionForm').classList.contains('hidden');
app.state.chats['room-1'] = twoQuestions();
app.renderChat();
globalThis.__res = {
  formHiddenForStaff: formHiddenForStaff,
  pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
  pinnedHtml: pinnedHtml(),
  pinnedCount: pinnedCount(),
  pinnedLabel: pinnedLabel(),
  deleteBtnCount: deleteBtnCount(),
  chatHtml: box().innerHTML
};
""",
    "상담사가 질문을 지운다(서버 함수 성공)": r"""
reset();
setupCounselorRoom();
app.state.chats['room-1'] = twoQuestions();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(app.state.chats['room-1']));
app.renderChat();
var beforeHtml = pinnedHtml();
var beforeCount = pinnedCount();
fake.rpcResult = { data: { ok: true, removed: 1 }, error: null };
globalThis.__done = false;
app.deletePinnedQuestion(Q2).then(function () {
  var rpcCalls = fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === 'arcana_delete_question'; });
  var saved = localStorage.getItem('arcana_room_chat_sync_v1_room-1');
  globalThis.__res = {
    beforeHtml: beforeHtml,
    beforeCount: beforeCount,
    rpcCalls: rpcCalls,
    deleteCalls: fake.calls.filter(function (c) { return c.kind === 'delete'; }),
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    chatTexts: (app.state.chats['room-1'] || []).map(function (m) { return m.text; }),
    savedTexts: JSON.parse(saved || '[]').map(function (m) { return m.text; }),
    chatHtml: box().innerHTML,
    logs: logs
  };
  globalThis.__done = true;
});
""",
    "서버 삭제가 막혀도 이 기기에서는 지워진다": r"""
reset();
setupCounselorRoom();
app.state.chats['room-1'] = twoQuestions();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(app.state.chats['room-1']));
app.renderChat();
fake.rpcResult = null;
fake.deleteRows = [];
globalThis.__done = false;
app.deletePinnedQuestion(Q2).then(function () {
  var firstPass = {
    pinnedHtml: pinnedHtml(),
    hidden: el('pinnedQuestionBox').classList.contains('hidden'),
    deleteCalls: fake.calls.filter(function (c) { return c.kind === 'delete'; }),
    logs: logs.slice()
  };
  // 650ms 동기화가 서버에서 같은 질문을 다시 불러와도 되살아나면 안 된다.
  fake.selectRows = [
    { id: Q1, sender: '내담자', sender_role: 'client', msg_type: 'question', text: '첫 번째 질문', time_label: '10:01', created_at: '2026-12-18T01:01:00Z' },
    { id: Q2, sender: '내담자', sender_role: 'client', msg_type: 'question', text: '두 번째 질문', time_label: '10:03', created_at: '2026-12-18T01:03:00Z' }
  ];
  return app.loadRoomChatsFromCloud().then(function () { return firstPass; });
}).then(function (firstPass) {
  globalThis.__res = {
    firstPass: firstPass,
    afterSyncPinnedHtml: pinnedHtml(),
    afterSyncCount: pinnedCount(),
    chatTexts: (app.state.chats['room-1'] || []).map(function (m) { return m.text; })
  };
  globalThis.__done = true;
});
""",
    "방 안: 실시간 삭제 알림이 오면 고정 질문에서도 사라진다": r"""
reset();
setupCounselorRoom();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(twoQuestions()));
globalThis.__done = false;
app.enterRoom('room-1', true).then(function () {
  var beforeHtml = pinnedHtml();
  var handler = fake.broadcastHandlers['question_delete'];
  if (typeof handler === 'function') handler({ payload: { id: Q2 } });
  globalThis.__res = {
    handlerReady: typeof handler === 'function',
    beforeHtml: beforeHtml,
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    chatHtml: box().innerHTML,
    deleteBtnCount: deleteBtnCount()
  };
  globalThis.__done = true;
});
""",
    "저장된 채팅에서 질문 복원(pullSavedChatsOnly)": r"""
reset();
setupClientRoom();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify([
  { id: Q1, sender: '내담자', senderRole: 'client', msgType: 'question', text: '저장된 옛 질문', time: '09:50' },
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '대화', time: '09:55' },
  { id: Q2, sender: '내담자', senderRole: 'client', msgType: 'question', text: '저장된 최신 질문', time: '09:59' }
]));
app.pullSavedChatsOnly('room-1');
globalThis.__res = {
  pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
  pinnedHtml: pinnedHtml(),
  pinnedCount: pinnedCount(),
  chatCount: (app.state.chats['room-1'] || []).length
};
""",
    "방 새로 입장(enterRoom): 최신 질문 복원·맨 아래 스크롤": r"""
reset();
setupCounselorRoom();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify([
  { id: Q1, sender: '내담자', senderRole: 'client', msgType: 'question', text: '다시 입장해도 보여야 할 질문', time: '09:59' },
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '환영합니다', time: '10:00' }
]));
var b = box();
b.scrollHeight = 400; b.clientHeight = 200; b.scrollTop = 200;
globalThis.__done = false;
app.enterRoom('room-1', true).then(function () {
  globalThis.__res = {
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    scrollTop: b.scrollTop,
    handlerReady: typeof fake.pgHandler === 'function'
  };
  globalThis.__done = true;
});
""",
    "실시간 새 질문 수신(subscribeChatRealtime)": r"""
reset();
setupCounselorRoom();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify([]));
globalThis.__done = false;
app.enterRoom('room-1', true).then(function () {
  fake.pgHandler({
    new: {
      id: '11111111-1111-4111-8111-111111111111',
      sender: '내담자', sender_role: 'client', msg_type: 'question',
      text: '실시간으로 올라온 질문', time_label: '10:05'
    }
  });
  globalThis.__res = {
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    chatHtml: box().innerHTML,
    chatCount: (app.state.chats['room-1'] || []).length
  };
  globalThis.__done = true;
});
""",
    "내담자 화면: 상담사가 서버에서 지운 질문은 동기화 때 사라진다": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
app.state.chats['room-1'] = twoQuestions();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(app.state.chats['room-1']));
app.renderChat();
var beforePinned = pinnedHtml();
var beforeCount = pinnedCount();
// 상담사가 서버(room_chats)에서 두 번째 질문을 지웠다. 서버에는 첫 질문과 대화만 남았다.
fake.selectRows = [
  { id: Q1, sender: '내담자', sender_role: 'client', msg_type: 'question', text: '첫 번째 질문', time_label: '10:01', created_at: '2026-12-18T01:01:00Z' },
  { id: '11111111-1111-4111-8111-111111111103', sender: '상담사', sender_role: 'counselor', msg_type: 'chat', text: '대화', time_label: '10:02', created_at: '2026-12-18T01:02:00Z' }
];
globalThis.__done = false;
app.loadRoomChatsFromCloud().then(function () {
  globalThis.__res = {
    beforePinned: beforePinned,
    beforeCount: beforeCount,
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    chatTexts: (app.state.chats['room-1'] || []).map(function (m) { return m.text; }),
    savedTexts: JSON.parse(localStorage.getItem('arcana_room_chat_sync_v1_room-1') || '[]').map(function (m) { return m.text; }),
    chatHtml: box().innerHTML,
    deleteBtnCount: deleteBtnCount()
  };
  globalThis.__done = true;
});
""",
    "서버가 빈 목록을 돌려주면 남은 질문이 모두 사라진다": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(twoQuestions()));
app.pullSavedChatsOnly('room-1');
var beforeCount = pinnedCount();
var beforePinned = pinnedHtml();
// 방의 질문이 전부 지워져 서버가 0줄([])을 돌려준다.
fake.selectRows = [];
globalThis.__done = false;
app.loadRoomChatsFromCloud().then(function () {
  globalThis.__res = {
    beforePinned: beforePinned,
    beforeCount: beforeCount,
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    chatTexts: (app.state.chats['room-1'] || []).map(function (m) { return m.text; }),
    savedTexts: JSON.parse(localStorage.getItem('arcana_room_chat_sync_v1_room-1') || '[]').map(function (m) { return m.text; }),
    chatHtml: box().innerHTML
  };
  globalThis.__done = true;
});
""",
    "방금 올린 질문은 서버 응답 전까지 잠시 유지된다": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
el('clientQuestionInput').value = '방금 올린 질문';
var nowStart = Date.now();
globalThis.__done = false;
app.sendClientQuestion({ preventDefault: function () {} }).then(function () {
  var list = app.state.chats['room-1'] || [];
  var sent = list[list.length - 1];
  var pendingUntilInFuture = Boolean(sent && sent._localPendingUntil && sent._localPendingUntil > nowStart);
  fake.selectRows = [];  // 서버 목록에는 아직 이 질문이 안 보인다.
  return app.loadRoomChatsFromCloud().then(function () {
    var keptAfterSync = (app.state.chats['room-1'] || []).some(function (m) { return m.text === '방금 올린 질문'; });
    var pinnedAfterSync = pinnedHtml();
    var countAfterSync = pinnedCount();
    // 보호 시간이 지나고 서버에도 없으면 그때는 정리된다.
    (app.state.chats['room-1'] || []).forEach(function (m) {
      if (m.text === '방금 올린 질문') m._localPendingUntil = Date.now() - 1;
    });
    return app.loadRoomChatsFromCloud().then(function () {
      globalThis.__res = {
        pendingUntilInFuture: pendingUntilInFuture,
        keptAfterSync: keptAfterSync,
        pinnedAfterSync: pinnedAfterSync,
        countAfterSync: countAfterSync,
        goneAfterExpiry: !(app.state.chats['room-1'] || []).some(function (m) { return m.text === '방금 올린 질문'; }),
        pinnedHiddenAfterExpiry: el('pinnedQuestionBox').classList.contains('hidden'),
        pinnedHtmlAfterExpiry: pinnedHtml()
      };
      globalThis.__done = true;
    });
  });
});
""",
    "서버 채팅 불러오기(loadRoomChatsFromCloud) 질문 반영": r"""
reset();
setupClientRoom();
fake.selectRows = [
  { id: '11111111-1111-4111-8111-111111111112', sender: '내담자', sender_role: 'client', msg_type: 'question', text: '서버의 첫 질문', time_label: '10:10', created_at: '2026-12-18T01:10:00Z' },
  { id: '11111111-1111-4111-8111-111111111113', sender: '상담사', sender_role: 'counselor', msg_type: 'chat', text: '답변 대화', time_label: '10:11', created_at: '2026-12-18T01:11:00Z' },
  { id: '11111111-1111-4111-8111-111111111114', sender: '내담자', sender_role: 'client', msg_type: 'question', text: '서버의 최신 질문', time_label: '10:12', created_at: '2026-12-18T01:12:00Z' }
];
globalThis.__done = false;
app.loadRoomChatsFromCloud().then(function () {
  globalThis.__res = {
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedHtml: pinnedHtml(),
    pinnedCount: pinnedCount(),
    firstPos: pinnedHtml().indexOf('서버의 첫 질문'),
    secondPos: pinnedHtml().indexOf('서버의 최신 질문'),
    chatCount: (app.state.chats['room-1'] || []).length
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

a = res["맨 아래에 있을 때 자동으로 맨 아래로"]
checks.append(("맨 아래 근처면 렌더 뒤 맨 아래로 내려간다", bool(a) and a["after"] == 500, a))
checks.append(("채팅 내용이 그려진다", bool(a) and "안녕하세요" in a["html"]))

b = res["위로 올려 보는 중이면 스크롤 위치 유지"]
checks.append(("위로 올려 보는 중 렌더 후에도 스크롤 위치 유지", bool(b) and b["afterFirst"] == 100, b))
checks.append(("새 메시지가 와도 위로 올려 보는 중이면 위치 유지", bool(b) and b["afterSecond"] == 100, b))
checks.append(("새 메시지 내용은 그려진다", bool(b) and "새 메시지" in b["html"]))

c = res["내가 보낸 채팅은 강제로 맨 아래로"]
checks.append(("내가 보낸 채팅이면 맨 아래로 내려간다", bool(c) and c["after"] == 1000, c))
checks.append(("보낸 메시지가 상태에 저장된다", bool(c) and c["last"].get("text") == "제가 보낸 메시지" and c["last"].get("msgType") == "chat", c))

d = res["질문 올리기: 서버 저장·상태·고정 패널·강조 블록"]
ins = (d or {}).get("inserts") or []
row = ins[0]["rows"][0] if ins and ins[0].get("rows") else {}
checks.append(("내담자 화면에서 질문 입력 칸이 보인다", bool(d) and d["formVisibleForClient"] is True, d))
checks.append(("room_chats에 msg_type=question으로 저장", len(ins) == 1 and row.get("msg_type") == "question"
               and row.get("text") == "그 사람은 지금 나를 어떻게 생각하고 있을까요?"
               and row.get("sender") == "내담자" and row.get("sender_role") == "client"
               and row.get("room_id") == "room-1", row))
checks.append(("상태 채팅에 질문이 남는다", bool(d) and any(m.get("msgType") == "question" for m in d["chats"]), d))
checks.append(("내담자 화면 고정 패널 라벨은 '📌 고정된 내 질문'",
               bool(d) and d["pinnedLabel"] == "📌 고정된 내 질문", d.get("pinnedLabel") if d else None))
checks.append(("고정 패널이 보이고 질문 내용·시간이 표시된다",
               bool(d) and d["pinnedHidden"] is False
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" in d["pinnedHtml"]
               and d["sentTime"] and d["sentTime"] in d["pinnedHtml"] and d["pinnedCount"] == "1개",
               d))
checks.append(("내담자 화면에는 질문 지우기 버튼이 없다", bool(d) and d["deleteBtnCount"] == 0, d))
checks.append(("채팅 기록에 '❓ 질문' 강조 블록으로 그려진다",
               bool(d) and "❓ 질문" in d["chatHtml"] and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" in d["chatHtml"]
               and "border-2 border-[#B76E79]" in d["chatHtml"], d.get("chatHtml") if d else None))
checks.append(("질문 올리면 입력 칸이 비워진다", bool(d) and d["inputValue"] == "", d))
checks.append(("질문 올리면 맨 아래로 내려간다", bool(d) and d["scrollTop"] == 800, d))

e = res["질문을 두 번 올리면 아래로 쌓인다"]
checks.append(("질문을 두 번 올리면 고정 패널에 2개가 보인다",
               bool(e) and e["pinnedHidden"] is False and e["pinnedCount"] == "2개"
               and "첫 질문입니다" in e["pinnedHtml"] and "두 번째 질문입니다" in e["pinnedHtml"], e))
checks.append(("먼저 올린 질문이 위, 새 질문이 아래로 붙는다",
               bool(e) and 0 <= e["firstPos"] < e["secondPos"], e))
checks.append(("두 질문 모두 채팅 상태와 브라우저 저장소에 남는다",
               bool(e) and e["chats"] == 2 and "두 번째 질문입니다" in (e["saved"] or ""), e))

e2 = res["새로고침해도 쌓인 질문 두 개가 그대로"]
checks.append(("새로고침 뒤에도 질문 2개가 같은 순서로 복원된다",
               bool(e2) and e2["pinnedHidden"] is False and e2["pinnedCount"] == "2개"
               and 0 <= e2["firstPos"] < e2["secondPos"], e2))
checks.append(("새로고침 뒤 채팅 기록에도 두 질문이 남아 있다", bool(e2) and e2["chatCount"] == 2, e2))

f = res["상담사 화면: 고정 질문이 보이고 질문 입력 칸은 숨김"]
checks.append(("상담사 화면에서 질문 입력 칸 숨김", bool(f) and f["formHiddenForStaff"] is True, f))
checks.append(("상담사 화면에서도 고정 패널이 보인다", bool(f) and f["pinnedHidden"] is False, f))
checks.append(("상담사 화면 라벨은 '📌 고정된 질문'", bool(f) and f["pinnedLabel"] == "📌 고정된 질문", f.get("pinnedLabel") if f else None))
checks.append(("상담사 화면에도 질문 2개가 순서대로 보인다",
               bool(f) and f["pinnedCount"] == "2개"
               and 0 <= f["pinnedHtml"].find("첫 번째 질문") < f["pinnedHtml"].find("두 번째 질문"), f))
checks.append(("상담사 화면 질문마다 지우기 버튼이 있다", bool(f) and f["deleteBtnCount"] == 2, f))
checks.append(("상담사 화면 채팅 기록에 '❓ 질문' 강조 블록 유지", bool(f) and "❓ 질문" in f["chatHtml"], f))

g = res["상담사가 질문을 지운다(서버 함수 성공)"]
gcalls = (g or {}).get("rpcCalls") or []
gargs = gcalls[0]["args"] if gcalls else {}
gdel = (g or {}).get("deleteCalls") or []
checks.append(("지우기 전에는 질문 2개가 보인다", bool(g) and g["beforeCount"] == "2개"
               and "두 번째 질문" in g["beforeHtml"], g.get("beforeHtml") if g else None))
checks.append(("서버 함수 arcana_delete_question 을 방·질문 id 로 부른다",
               len(gcalls) == 1 and gargs.get("p_room_id") == "room-1" and gargs.get("p_question_id") == "11111111-1111-4111-8111-111111111102",
               gargs))
checks.append(("서버 함수가 성공하면 표 직접 삭제는 하지 않는다", bool(g) and len(gdel) == 0, gdel))
checks.append(("지운 질문은 고정 패널에서 빠진다",
               bool(g) and g["pinnedCount"] == "1개" and "두 번째 질문" not in g["pinnedHtml"]
               and "첫 번째 질문" in g["pinnedHtml"], g))
checks.append(("지운 질문은 채팅 상태·브라우저 저장소에서도 빠진다",
               bool(g) and "두 번째 질문" not in g["chatTexts"] and "두 번째 질문" not in g["savedTexts"], g))
checks.append(("지운 질문은 채팅 기록에서도 사라진다", bool(g) and "두 번째 질문" not in g["chatHtml"], g))
checks.append(("지우면 '질문을 지웠습니다.' 안내가 뜬다",
               bool(g) and any("질문을 지웠습니다" in x for x in g["logs"]), g.get("logs") if g else None))

h = res["서버 삭제가 막혀도 이 기기에서는 지워진다"]
hp = (h or {}).get("firstPass") or {}
hdel = hp.get("deleteCalls") or []
hfilter = hdel[0]["filters"] if hdel else {}
checks.append(("서버 함수가 없으면 표에서 직접 지우기를 시도한다",
               len(hdel) == 1 and hdel[0]["table"] == "room_chats"
               and hfilter.get("id") == "11111111-1111-4111-8111-111111111102"
               and hfilter.get("room_id") == "room-1", hdel))
checks.append(("서버가 막혀도 이 기기에서는 그 질문만 지워진다",
               bool(h) and "두 번째 질문" not in (hp.get("pinnedHtml") or "")
               and "첫 번째 질문" in (hp.get("pinnedHtml") or ""), hp))
checks.append(("서버가 막히면 정직하게 안내한다",
               any("이 기기에서만 지워졌습니다" in x for x in (hp.get("logs") or [])), hp.get("logs")))
checks.append(("동기화가 서버에서 다시 불러와도 지운 질문은 되살아나지 않는다",
               bool(h) and "두 번째 질문" not in h["afterSyncPinnedHtml"]
               and "두 번째 질문" not in h["chatTexts"] and h["afterSyncCount"] == "1개", h))

i2 = res["방 안: 실시간 삭제 알림이 오면 고정 질문에서도 사라진다"]
checks.append(("실시간 삭제 알림 핸들러가 등록된다", bool(i2) and i2["handlerReady"] is True, i2))
checks.append(("방 안에서도 지운 질문이 고정 패널에서 사라진다",
               bool(i2) and "두 번째 질문" not in i2["pinnedHtml"] and "첫 번째 질문" in i2["pinnedHtml"]
               and i2["pinnedCount"] == "1개", i2))
checks.append(("채팅 기록에서도 지운 질문이 사라진다", bool(i2) and "두 번째 질문" not in i2["chatHtml"], i2))
checks.append(("삭제 알림을 받아도 화면이 깨지지 않고 남은 질문만 보인다",
               bool(i2) and i2["deleteBtnCount"] == 1, i2))

j = res["저장된 채팅에서 질문 복원(pullSavedChatsOnly)"]
checks.append(("저장된 채팅에서 질문 2개가 순서대로 복원", bool(j) and j["pinnedHidden"] is False
               and j["pinnedCount"] == "2개" and "저장된 옛 질문" in j["pinnedHtml"]
               and "저장된 최신 질문" in j["pinnedHtml"] and j["chatCount"] == 3, j))

k = res["방 새로 입장(enterRoom): 최신 질문 복원·맨 아래 스크롤"]
checks.append(("enterRoom 후 고정 패널에 저장된 질문 표시", bool(k) and k["pinnedHidden"] is False
               and "다시 입장해도 보여야 할 질문" in k["pinnedHtml"], k))
checks.append(("enterRoom 후 맨 아래 근처였으면 맨 아래로", bool(k) and k["scrollTop"] == 400, k))
checks.append(("실시간 구독 핸들러 등록", bool(k) and k["handlerReady"] is True, k))

l = res["실시간 새 질문 수신(subscribeChatRealtime)"]
checks.append(("실시간으로 질문이 오면 고정 패널 갱신", bool(l) and l["pinnedHidden"] is False
               and "실시간으로 올라온 질문" in l["pinnedHtml"] and l["chatCount"] == 1, l))
checks.append(("실시간 질문도 채팅 기록에 강조 블록으로 표시", bool(l) and "❓ 질문" in l["chatHtml"] and "실시간으로 올라온 질문" in l["chatHtml"], l))

m = res["서버 채팅 불러오기(loadRoomChatsFromCloud) 질문 반영"]
checks.append(("서버에서 불러온 질문이 모두 고정 패널에 순서대로 표시", bool(m) and m["pinnedHidden"] is False
               and m["pinnedCount"] == "2개" and 0 <= m["firstPos"] < m["secondPos"] and m["chatCount"] == 3, m))

n = res["내담자 화면: 상담사가 서버에서 지운 질문은 동기화 때 사라진다"]
checks.append(("동기화 전에는 기기에 남은 질문 2개가 보인다", bool(n) and n["beforeCount"] == "2개"
               and "두 번째 질문" in n["beforePinned"], n.get("beforePinned") if n else None))
checks.append(("서버에서 사라진 질문은 내담자 고정 목록에서도 사라진다",
               bool(n) and n["pinnedCount"] == "1개" and "두 번째 질문" not in n["pinnedHtml"]
               and "첫 번째 질문" in n["pinnedHtml"], n))
checks.append(("서버에서 사라진 질문은 내담자 상태·브라우저 저장소에서도 빠진다",
               bool(n) and "두 번째 질문" not in n["chatTexts"] and "두 번째 질문" not in n["savedTexts"]
               and "첫 번째 질문" in n["chatTexts"], n))
checks.append(("서버에서 사라진 질문은 내담자 채팅 기록에서도 사라진다",
               bool(n) and "두 번째 질문" not in n["chatHtml"], n.get("chatHtml") if n else None))
checks.append(("동기화로 질문이 빠져도 내담자 화면에 지우기 버튼은 생기지 않는다",
               bool(n) and n["deleteBtnCount"] == 0, n))

o = res["서버가 빈 목록을 돌려주면 남은 질문이 모두 사라진다"]
checks.append(("동기화 전에는 저장된 질문 2개가 보인다", bool(o) and o["beforeCount"] == "2개", o.get("beforePinned") if o else None))
checks.append(("서버가 0줄을 돌려주면 고정 패널이 숨는다",
               bool(o) and o["pinnedHidden"] is True and o["pinnedHtml"] == "" and o["pinnedCount"] == "", o))
checks.append(("서버가 0줄을 돌려주면 질문은 상태·브라우저 저장소에서도 모두 사라진다",
               bool(o) and not any(t in ("첫 번째 질문", "두 번째 질문") for t in o["chatTexts"])
               and not any(t in ("첫 번째 질문", "두 번째 질문") for t in o["savedTexts"]), o))
checks.append(("질문이 아닌 대화 기록은 남는다", bool(o) and "대화" in o["chatTexts"], o))

p = res["방금 올린 질문은 서버 응답 전까지 잠시 유지된다"]
checks.append(("방금 올린 질문에 보호 시간이 붙는다", bool(p) and p["pendingUntilInFuture"] is True, p))
checks.append(("서버 목록에 아직 없어도 방금 올린 질문은 잠시 유지된다",
               bool(p) and p["keptAfterSync"] is True and "방금 올린 질문" in p["pinnedAfterSync"]
               and p["countAfterSync"] == "1개", p))
checks.append(("보호 시간이 지나고 서버에도 없으면 그때는 정리된다",
               bool(p) and p["goneAfterExpiry"] is True and p["pinnedHiddenAfterExpiry"] is True
               and "방금 올린 질문" not in p["pinnedHtmlAfterExpiry"], p))

# HTML 구조 정적 점검 (한국어 라벨·위치·기존 톤)
checks.append(("질문 입력 칸(#clientQuestionInput)과 '질문 올리기' 버튼이 따로 있다",
               'id="clientQuestionInput"' in html and "질문 올리기" in html and 'id="clientQuestionForm"' in html))
checks.append(("'내 질문' 라벨이 화면에 분명히 표시된다", "❓ 내 질문" in html))
checks.append(("고정 패널(#pinnedQuestionBox)이 #chatLogBox 위에 있다",
               0 < html.find('id="pinnedQuestionBox"') < html.find('id="chatLogBox"')))
checks.append(("질문 입력 칸(#clientQuestionForm)이 채팅 스크롤 영역 아래·채팅 입력 창(#chatInput) 바로 위에 있다",
               0 < html.find('id="chatLogBox"') < html.find('id="clientQuestionForm"') < html.find('id="chatInput"')))

panel_start = html.find('id="pinnedQuestionBox"')
panel_end = html.find('id="clientQuestionForm"')
panel_html = html[panel_start:panel_end]
checks.append(("고정 패널은 채팅 스크롤 영역(#chatLogBox) 밖에 있다",
               panel_end > 0 and html.find('</div>', html.find('id="pinnedQuestionBox"')) < html.find('id="chatLogBox"')))
checks.append(("고정 패널 목록은 높이 제한(max-h-32)과 스크롤(overflow-y-auto)을 갖는다",
               'id="pinnedQuestionList"' in panel_html and 'max-h-32' in panel_html and 'overflow-y-auto' in panel_html))
checks.append(("기존 오팔·로즈골드 색상 톤·keep-all 유지",
               "#FDF4F7" in panel_html and "keep-all" in panel_html))
checks.append(("고정 패널 안에 상담사 전용 지우기 버튼 코드가 있다",
               "deletePinnedQuestion" in html and "이 질문 지우기" in html))
checks.append(("서버 목록은 최신 150줄을 받아 오래된 순으로 다시 세운다",
               ".order('created_at', { ascending: false })" in html
               and "localeCompare" in html and "data" in html))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
