# -*- coding: utf-8 -*-
# 채팅 질문 고정 + 자동 스크롤 위치 보존 앱 로직 자체 점검 — python3 로 실행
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
  pgHandler: null,
  broadcastHandlers: {},
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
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
      _table: table, _op: null,
      select: function (cols) { this._op = 'select'; this._cols = cols; return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows, opts) { fake.calls.push({ kind: 'upsert', table: table, rows: rows, opts: opts }); return Promise.resolve({ data: null, error: null }); },
      update: function () { this._op = 'update'; return this; },
      delete: function () { this._op = 'delete'; return this; },
      eq: function () { return this; },
      maybeSingle: function () { return Promise.resolve({ data: null, error: null }); },
      then: function (res, rej) {
        return Promise.resolve(fake.selectError ? { data: null, error: fake.selectError } : { data: fake.selectRows, error: null }).then(res, rej);
      }
    };
    return q;
  },
  auth: {
    getSession: function () { return Promise.resolve({ data: { session: null } }); },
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
  app._lastChatHtml = null;
  app._scrollToBottomNext = false;
  app.adminUserId = null;
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function box() { return document.getElementById('chatLogBox'); }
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
"""

SCENARIOS = {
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
    pinnedText: el('pinnedQuestionText').textContent,
    pinnedTime: el('pinnedQuestionTime').textContent,
    sentTime: app.state.chats['room-1'][app.state.chats['room-1'].length - 1].time,
    chatHtml: b.innerHTML,
    inputValue: el('clientQuestionInput').value,
    scrollTop: b.scrollTop
  };
  globalThis.__done = true;
});
""",
    "가장 최근 질문 하나만 고정": r"""
reset();
setupClientRoom();
app.state.chats['room-1'] = [
  { sender: '내담자', senderRole: 'client', msgType: 'question', text: '첫 번째 질문', time: '10:01' },
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '대화', time: '10:02' },
  { sender: '내담자', senderRole: 'client', msgType: 'question', text: '두 번째 질문', time: '10:03' },
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '또 대화', time: '10:04' }
];
app.renderChat();
var html = box().innerHTML;
globalThis.__res = {
  pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
  pinnedText: el('pinnedQuestionText').textContent,
  pinnedTime: el('pinnedQuestionTime').textContent,
  questionLabelCount: (html.match(/❓ 질문/g) || []).length
};
""",
    "상담사 화면: 고정 패널·질문 입력칸 숨김, 질문 올려도 안 깨짐": r"""
reset();
setupCounselorRoom();
app.applyRoomRoleLayout();
var formHiddenForStaff = el('clientQuestionForm').classList.contains('hidden');
app.state.chats['room-1'] = [
  { sender: '내담자', senderRole: 'client', msgType: 'question', text: '내담자 질문', time: '10:01' }
];
app.renderChat();
var pinnedHiddenForStaff = el('pinnedQuestionBox').classList.contains('hidden');
el('clientQuestionInput').value = '상담사가 남긴 질문';
globalThis.__done = false;
app.sendClientQuestion({ preventDefault: function () {} }).then(function () {
  var inserts = fake.calls.filter(function (c) { return c.kind === 'insert' && c.table === 'room_chats'; });
  globalThis.__res = {
    formHiddenForStaff: formHiddenForStaff,
    pinnedHiddenForStaff: pinnedHiddenForStaff,
    inserts: inserts,
    last: app.state.chats['room-1'][app.state.chats['room-1'].length - 1],
    pinnedStillHidden: el('pinnedQuestionBox').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "저장된 채팅에서 최신 질문 복원(pullSavedChatsOnly)": r"""
reset();
setupClientRoom();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify([
  { sender: '내담자', senderRole: 'client', msgType: 'question', text: '저장된 옛 질문', time: '09:50' },
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '대화', time: '09:55' },
  { sender: '내담자', senderRole: 'client', msgType: 'question', text: '저장된 최신 질문', time: '09:59' }
]));
app.pullSavedChatsOnly('room-1');
globalThis.__res = {
  pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
  pinnedText: el('pinnedQuestionText').textContent,
  chatCount: (app.state.chats['room-1'] || []).length
};
""",
    "방 새로 입장(enterRoom): 최신 질문 복원·맨 아래 스크롤": r"""
reset();
setupClientRoom();
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify([
  { sender: '내담자', senderRole: 'client', msgType: 'question', text: '다시 입장해도 보여야 할 질문', time: '09:59' },
  { sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '환영합니다', time: '10:00' }
]));
var b = box();
b.scrollHeight = 400; b.clientHeight = 200; b.scrollTop = 200;
globalThis.__done = false;
app.enterRoom('room-1', true).then(function () {
  globalThis.__res = {
    pinnedHidden: el('pinnedQuestionBox').classList.contains('hidden'),
    pinnedText: el('pinnedQuestionText').textContent,
    scrollTop: b.scrollTop,
    handlerReady: typeof fake.pgHandler === 'function'
  };
  globalThis.__done = true;
});
""",
    "실시간 새 질문 수신(subscribeChatRealtime)": r"""
reset();
setupClientRoom();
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
    pinnedText: el('pinnedQuestionText').textContent,
    chatHtml: box().innerHTML,
    chatCount: (app.state.chats['room-1'] || []).length
  };
  globalThis.__done = true;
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
    pinnedText: el('pinnedQuestionText').textContent,
    pinnedTime: el('pinnedQuestionTime').textContent,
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
checks.append(("고정 패널이 보이고 질문 내용·시간이 표시된다",
               bool(d) and d["pinnedHidden"] is False and d["pinnedText"] == "그 사람은 지금 나를 어떻게 생각하고 있을까요?" and d["pinnedTime"] == d["sentTime"] and bool(d["sentTime"]),
               d))
checks.append(("채팅 기록에 '❓ 질문' 강조 블록으로 그려진다",
               bool(d) and "❓ 질문" in d["chatHtml"] and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" in d["chatHtml"]
               and "border-2 border-[#B76E79]" in d["chatHtml"], d.get("chatHtml") if d else None))
checks.append(("질문 올리면 입력 칸이 비워진다", bool(d) and d["inputValue"] == "", d))
checks.append(("질문 올리면 맨 아래로 내려간다", bool(d) and d["scrollTop"] == 800, d))

e = res["가장 최근 질문 하나만 고정"]
checks.append(("고정 패널에는 가장 최근 질문 하나만", bool(e) and e["pinnedHidden"] is False
               and e["pinnedText"] == "두 번째 질문" and e["pinnedTime"] == "10:03", e))
checks.append(("질문 두 개가 각각 강조 블록으로 그려진다", bool(e) and e["questionLabelCount"] == 2, e))

f = res["상담사 화면: 고정 패널·질문 입력칸 숨김, 질문 올려도 안 깨짐"]
fins = (f or {}).get("inserts") or []
frow = fins[0]["rows"][0] if fins and fins[0].get("rows") else {}
checks.append(("상담사 화면에서 질문 입력 칸 숨김", bool(f) and f["formHiddenForStaff"] is True, f))
checks.append(("상담사 화면에서 고정 패널 숨김", bool(f) and f["pinnedHiddenForStaff"] is True and f["pinnedStillHidden"] is True, f))
checks.append(("상담사가 질문을 올려도 오류 없이 question으로 저장",
               bool(f) and len(fins) == 1 and frow.get("msg_type") == "question" and frow.get("sender_role") == "counselor"
               and f["last"].get("msgType") == "question", f))

g = res["저장된 채팅에서 최신 질문 복원(pullSavedChatsOnly)"]
checks.append(("저장된 채팅에서 최신 질문이 고정 패널에 복원", bool(g) and g["pinnedHidden"] is False
               and g["pinnedText"] == "저장된 최신 질문" and g["chatCount"] == 3, g))

h = res["방 새로 입장(enterRoom): 최신 질문 복원·맨 아래 스크롤"]
checks.append(("enterRoom 후 고정 패널에 최신 질문 표시", bool(h) and h["pinnedHidden"] is False
               and h["pinnedText"] == "다시 입장해도 보여야 할 질문", h))
checks.append(("enterRoom 후 맨 아래 근처였으면 맨 아래로", bool(h) and h["scrollTop"] == 400, h))
checks.append(("실시간 구독 핸들러 등록", bool(h) and h["handlerReady"] is True, h))

i = res["실시간 새 질문 수신(subscribeChatRealtime)"]
checks.append(("실시간으로 질문이 오면 고정 패널 갱신", bool(i) and i["pinnedHidden"] is False
               and i["pinnedText"] == "실시간으로 올라온 질문" and i["chatCount"] == 1, i))
checks.append(("실시간 질문도 채팅 기록에 강조 블록으로 표시", bool(i) and "❓ 질문" in i["chatHtml"] and "실시간으로 올라온 질문" in i["chatHtml"], i))

j = res["서버 채팅 불러오기(loadRoomChatsFromCloud) 질문 반영"]
checks.append(("서버에서 불러온 최신 질문이 고정 패널에 표시", bool(j) and j["pinnedHidden"] is False
               and j["pinnedText"] == "서버의 최신 질문" and j["pinnedTime"] == "10:12" and j["chatCount"] == 3, j))

# HTML 구조 정적 점검 (한국어 라벨·위치·기존 톤)
checks.append(("질문 입력 칸(#clientQuestionInput)과 '질문 올리기' 버튼이 따로 있다",
               'id="clientQuestionInput"' in html and "질문 올리기" in html and 'id="clientQuestionForm"' in html))
checks.append(("'내 질문' 라벨이 화면에 분명히 표시된다", "❓ 내 질문" in html))
checks.append(("고정 패널(#pinnedQuestionBox)이 #chatLogBox 위에 있다",
               0 < html.find('id="pinnedQuestionBox"') < html.find('id="chatLogBox"')))
checks.append(("고정 패널은 채팅 스크롤 영역(#chatLogBox) 밖에 있다",
               html.find('</div>', html.find('id="pinnedQuestionBox"')) < html.find('id="chatLogBox"')))
checks.append(("기존 오팔·로즈골드 색상 톤·keep-all 사용",
               "#FDF4F7" in html[html.find('id="pinnedQuestionBox"'):html.find('id="clientQuestionForm"') + 1200]
               and "keep-all" in html[html.find('id="pinnedQuestionBox"'):html.find('id="pinnedQuestionBox"') + 400]))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
