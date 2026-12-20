# -*- coding: utf-8 -*-
# 원하는 리딩 내용 골라 복사하기(상담사·관리자 화면 전용) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_리딩골라복사_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ──────────────────────────────────────────────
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
  app.spreadCount = 3;
  app.drawnCards = [];
  app.availableDeck = [];
  app._readingQuestionKey = null;
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function readingHidden() { return el('overallReadingPanel').classList.contains('hidden'); }
function readingHtml() { return el('overallReadingBody').innerHTML; }
function setupRoom(role) {
  if (role === 'counselor') {
    app.state.users = [{ id: 'u-host', name: '상담사', role: 'counselor', coins: 0 }];
    app.state.currentUser = 'u-host';
  } else {
    app.state.users = [{ id: 'u-client', name: '내담자', role: 'client', coins: 10 }];
    app.state.currentUser = 'u-client';
  }
  app.state.rooms = [{
    id: 'room-1', title: '테스트 상담방', hostName: '상담사', hostId: 'u-host', category: '연애', price: '10',
    spreads: [1, 3, 5], spreadCount: 3
  }];
  app.currentRoomId = 'room-1';
}
// 카드 3장을 뽑은 상태로 만든다. (바보 정방향 · 연인 역방향 · 컵 에이스 정방향)
function drawThree() {
  function pick(id, rev) { return Object.assign({}, DECK_MAP_BY_ID.get(id), { isReversed: rev }); }
  app.spreadCount = 3;
  app.drawnCards = [pick('maj-0', false), pick('maj-6', true), pick('min-cups-01', false)];
}
function drawFive() {
  function pick(id, rev) { return Object.assign({}, DECK_MAP_BY_ID.get(id), { isReversed: rev }); }
  app.spreadCount = 5;
  app.drawnCards = [
    pick('maj-0', false), pick('maj-4', false), pick('maj-6', true), pick('maj-17', false), pick('maj-21', false)
  ];
}
var Q_L = '11111111-1111-4111-8111-111111111201';
var Q_W = '11111111-1111-4111-8111-111111111202';
function loveQ(id) {
  return { id: id || Q_L, sender: '내담자', senderRole: 'client', msgType: 'question', text: '그 사람은 지금 나를 어떻게 생각하고 있을까요?', time: '10:01' };
}
function workQ(id) {
  return { id: id || Q_W, sender: '내담자', senderRole: 'client', msgType: 'question', text: '지금 회사에서 이직하는 게 좋을까요?', time: '10:02' };
}
function pickCard(id, rev) { return Object.assign({}, DECK_MAP_BY_ID.get(id), { isReversed: rev }); }
function drawCustom(spec) {
  app.spreadCount = spec.length;
  app.drawnCards = spec.map(function (p) { return pickCard(p[0], p[1]); });
}
function askQ(text, id) {
  return { id: id || Q_W, sender: '내담자', senderRole: 'client', msgType: 'question', text: text, time: '10:03' };
}
"""


BASE += r"""
function beginnerHidden() { return el('beginnerScriptPanel').classList.contains('hidden'); }
function beginnerHtml() { return el('beginnerScriptBody').innerHTML; }
var _baseReset = reset;
reset = function () {
  _baseReset();
  app._lastBeginnerHtml = null;
  app._beginnerScriptCopy = '';
  app._beginnerScriptSpeech = '';
  try { delete navigator.clipboard; } catch (err) {}
};
function loveQ2(id) { return loveQ(id); }
function reunionAsk(text) { return askQ(text, '11111111-1111-4111-8111-111111111299'); }
var POOL = ['maj-0','maj-4','maj-6','maj-15','maj-16','maj-18','maj-19','maj-21','min-wands-03','min-cups-01','min-cups-05','min-cups-09','min-swords-02','min-swords-10','min-pentacles-08','min-pentacles-14'];
"""

BASE2 = r"""
reset = (function () {
  var prev = reset;
  return function () {
    prev();
    app.readingSelectedKeys = [];
    app._overallPickItems = [];
    app._beginnerPickItems = [];
    app._lastReadingPickHtml = null;
    app.deckStyle = 'universal';
    try { delete navigator.clipboard; } catch (err) {}
  };
})();
function pickHidden() { return el('readingPickPanel').classList.contains('hidden'); }
function pickHtml() { return el('readingPickBody').innerHTML; }
function pickCount() {
  var m = pickHtml().match(/\((\d+)개 선택됨\)/);
  return m ? Number(m[1]) : -1;
}
function checkedKeys() {
  var h = readingHtml() + '|' + beginnerHtml();
  var out = [];
  var re = /<input[^>]*data-reading-pick="([^"]+)"[^>]*>/g;
  var m;
  while ((m = re.exec(h))) { if (/ checked/.test(m[0])) out.push(m[1]); }
  return out;
}
function pickItemKeys() {
  var items = app.getReadingPickItems();
  var ks = [];
  for (var i = 0; i < items.length; i++) ks.push(items[i].key);
  return ks;
}
function pickItemText(key) {
  var items = app.getReadingPickItems();
  for (var i = 0; i < items.length; i++) if (items[i].key === key) return items[i].text;
  return '';
}
function hasChip(html, key) {
  return html.indexOf('data-reading-pick="' + key + '"') !== -1
    && html.indexOf('data-reading-pick-chip="' + key + '"') !== -1;
}
"""

SCENARIOS = {
    "내담자 화면: 카드 3장과 질문이 있어도 골라 복사 바는 숨김·빈 내용": r"""
reset();
setupRoom('client');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var st = {
  role: app.isClientUser(),
  hidden: pickHidden(),
  html: pickHtml(),
  items: app.getReadingPickItems().length,
  overallHidden: readingHidden(),
  beginnerHidden: beginnerHidden()
};
app.toggleReadingPick('overall-answer', true);
st.hiddenAfterToggle = pickHidden();
st.htmlAfterToggle = pickHtml();
st.itemsAfterToggle = app.getReadingPickItems().length;
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
st.ok = ok;
st.captured = captured;
st.logs = logs.slice();
globalThis.__res = st;
""",
    "상담사 화면: 카드가 없으면 골라 복사 바는 숨김": r"""
reset();
setupRoom('counselor');
app.state.chats['room-1'] = [];
app.renderChat();
globalThis.__res = { hidden: pickHidden(), html: pickHtml(), items: app.getReadingPickItems().length };
""",
    "상담사 화면: 카드 1장 부분 상태(3장 스프레드)에서는 초보 말하기 3개 항목만 고를 수 있다": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-0', false]]);
app.spreadCount = 3;
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
globalThis.__res = {
  hidden: pickHidden(), html: pickHtml(), keys: pickItemKeys(),
  overallHidden: readingHidden(), beginnerHtml: beginnerHtml()
};
""",
    "상담사 화면: 3장+연애 질문 — 종합 5개와 초보 3개, 총 8개 선택 항목": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
globalThis.__res = {
  hidden: pickHidden(), html: pickHtml(), keys: pickItemKeys(), count: pickCount(),
  overallHtml: readingHtml(), beginnerHtml: beginnerHtml(),
  script: app.buildBeginnerSpeakingScript(),
  texts: (function () {
    var o = {};
    var its = app.getReadingPickItems();
    for (var i = 0; i < its.length; i++) o[its[i].key] = its[i].text;
    return o;
  })()
};
""",
    "2개 선택: 질문에 대한 답 + 초보 ① 한 줄 핵심 결론만 복사된다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.toggleReadingPick('overall-answer', true);
app.toggleReadingPick('beginner-headline', true);
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
var result = {
  count: pickCount(), checked: checkedKeys(), selected: app.readingSelectedKeys.slice(),
  html: pickHtml(), ok: ok, captured: captured,
  texts: (function () {
    var o = {};
    var its = app.getReadingPickItems();
    for (var i = 0; i < its.length; i++) o[its[i].key] = its[i].text;
    return o;
  })()
};
Promise.resolve().then(function () {
  result.logs = logs.slice();
  globalThis.__res = result;
  globalThis.__done = true;
});
""",
    "선택 없이 복사하면 안내 토스트만 띄운다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var calls = 0;
var captured = '';
navigator.clipboard = { writeText: function (t) { calls++; captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
globalThis.__res = { ok: ok, calls: calls, captured: captured, logs: logs.slice(), count: pickCount() };
""",
    "토글 해제·전체 선택·선택 비우기": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var total = pickItemKeys().length;
app.toggleReadingPick('overall-card-2', true);
var afterOne = pickCount();
app.toggleReadingPick('overall-card-2', false);
var afterOff = pickCount();
var allOk = app.selectAllReadingPick();
var afterAll = pickCount();
var checkedAll = checkedKeys();
var clr = app.clearReadingPick();
var afterClear = pickCount();
var afterClearHtml = pickHtml();
globalThis.__res = {
  total: total, afterOne: afterOne, afterOff: afterOff, allOk: allOk, afterAll: afterAll,
  checkedAll: checkedAll, clr: clr, afterClear: afterClear, afterClearHtml: afterClearHtml,
  selected: app.readingSelectedKeys.slice()
};
""",
    "채팅 입력창에 넣기: 선택한 2개만 한 줄로 들어가고 자동 전송되지 않는다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.toggleReadingPick('overall-answer', true);
app.toggleReadingPick('beginner-headline', true);
fake.calls.length = 0;
var input = el('chatInput');
input.value = '';
var ok = app.fillChatWithSelectedReading();
var v1 = input.value;
input.value = '상담 메모';
var ok2 = app.fillChatWithSelectedReading();
var v2 = input.value;
var inserts = 0;
for (var i = 0; i < fake.calls.length; i++) if (fake.calls[i].kind === 'insert' || fake.calls[i].kind === 'upsert') inserts++;
input.value = '원래 글';
app.clearReadingPick();
var ok3 = app.fillChatWithSelectedReading();
globalThis.__res = {
  ok: ok, ok2: ok2, ok3: ok3, v1: v1, v2: v2, v3: input.value, inserts: inserts,
  ans: pickItemText('overall-answer'), head: pickItemText('beginner-headline'),
  card1: pickItemText('overall-card-1'), logs: logs.slice()
};
""",
    "질문·덱이 바뀌어도 선택은 유지되고 복사는 최신 문구로 갱신된다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ(), workQ()];
app.renderChat();
app.toggleReadingPick('overall-answer', true);
app.toggleReadingPick('overall-card-2', true);
app.toggleReadingPick('beginner-headline', true);
var beforeAns = pickItemText('overall-answer');
var beforeHead = pickItemText('beginner-headline');
app.selectReadingQuestion(Q_W);
var afterQCount = pickCount();
var afterQChecked = checkedKeys();
var afterQAns = pickItemText('overall-answer');
var afterQCard2 = pickItemText('overall-card-2');
var afterQHead = pickItemText('beginner-headline');
var capturedQ = '';
navigator.clipboard = { writeText: function (t) { capturedQ = t; return Promise.resolve(); } };
var okQ = app.copySelectedReading();
app.applyDeckStyle('marseille');
var afterDeckCount = pickCount();
var afterDeckAns = pickItemText('overall-answer');
var afterDeckChecked = checkedKeys();
var capturedM = '';
navigator.clipboard = { writeText: function (t) { capturedM = t; return Promise.resolve(); } };
var okM = app.copySelectedReading();
globalThis.__res = {
  beforeAns: beforeAns, beforeHead: beforeHead, afterQCount: afterQCount, afterQChecked: afterQChecked,
  afterQAns: afterQAns, afterQCard2: afterQCard2, afterQHead: afterQHead, capturedQ: capturedQ, okQ: okQ,
  afterDeckCount: afterDeckCount, afterDeckAns: afterDeckAns, afterDeckChecked: afterDeckChecked,
  capturedM: capturedM, okM: okM, selected: app.readingSelectedKeys.slice()
};
""",
    "질문이 사라졌다 다시 생겨도 선택은 유지되고 없는 항목만 건너뛴다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.toggleReadingPick('overall-answer', true);
app.toggleReadingPick('overall-closing', true);
app.toggleReadingPick('beginner-advice', true);
var beforeCount = pickCount();
app.state.chats['room-1'] = [];
app.updatePinnedQuestion();
var noQCount = pickCount();
var noQKeys = pickItemKeys();
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
app.state.chats['room-1'] = [loveQ()];
app.updatePinnedQuestion();
var backCount = pickCount();
var backChecked = checkedKeys();
globalThis.__res = {
  beforeCount: beforeCount, noQCount: noQCount, noQKeys: noQKeys, ok: ok, captured: captured,
  backCount: backCount, backChecked: backChecked, selected: app.readingSelectedKeys.slice(),
  adviceText: pickItemText('beginner-advice'), closingText: (function () {
    app.selectReadingQuestion(Q_L);
    return pickItemText('overall-closing');
  })()
};
""",
    "질문이 없을 때는 카드 요약 3개와 전체 흐름을 고를 수 있다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [];
app.renderChat();
var keys = pickItemKeys();
app.toggleReadingPick('overall-flow', true);
app.toggleReadingPick('beginner-advice', true);
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
globalThis.__res = {
  keys: keys, count: pickCount(), ok: ok, captured: captured,
  flow: pickItemText('overall-flow'), adv: app.buildBeginnerSpeakingScript().advice,
  card1: pickItemText('overall-card-1'), html: pickHtml(), overallHtml: readingHtml()
};
""",
    "5장 스프레드: 카드별 이야기 5개가 모두 선택 항목이 된다": r"""
reset();
setupRoom('counselor');
drawFive();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var keys = pickItemKeys();
app.toggleReadingPick('overall-card-5', true);
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
globalThis.__res = {
  keys: keys, ok: ok, captured: captured, card5: pickItemText('overall-card-5'),
  count: pickCount(), overallHtml: readingHtml()
};
""",
    "카드를 다시 뽑아 스프레드가 바뀌어도 선택은 유지된다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.toggleReadingPick('overall-card-2', true);
app.toggleReadingPick('beginner-headline', true);
var beforeCount = pickCount();
app.spreadCount = 5;
app.drawnCards = [];
app.renderBoard();
var emptyHidden = pickHidden();
var emptyItems = app.getReadingPickItems().length;
var emptyHtml = pickHtml();
drawFive();
app.renderBoard();
var afterFiveHidden = pickHidden();
var afterFiveCount = pickCount();
var afterFiveChecked = checkedKeys();
var afterFiveCard2 = pickItemText('overall-card-2');
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copySelectedReading();
globalThis.__res = {
  beforeCount: beforeCount, emptyHidden: emptyHidden, emptyItems: emptyItems,
  emptyHtml: emptyHtml, afterFiveHidden: afterFiveHidden, afterFiveCount: afterFiveCount, afterFiveChecked: afterFiveChecked,
  afterFiveCard2: afterFiveCard2, ok: ok, captured: captured, selected: app.readingSelectedKeys.slice(),
  afterFiveHtml: pickHtml()
};
""",
    "HTML 이스케이프: 질문 속 태그는 선택 체크·복사에도 글자로만 다룬다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [{ id: Q_L, sender: '내담자', senderRole: 'client', msgType: 'question', text: '그 사람 마음이 <img src=x onerror=alert(1)> 일까요?', time: '10:01' }];
app.renderChat();
app.toggleReadingPick('overall-answer', true);
app.toggleReadingPick('beginner-headline', true);
globalThis.__res = {
  hidden: pickHidden(), pickHtml: pickHtml(), overallHtml: readingHtml(), beginnerHtml: beginnerHtml(),
  selected: app.readingSelectedKeys.slice(), ans: pickItemText('overall-answer')
};
""",
}

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)
ctx.eval(BASE)
ctx.eval(BASE2)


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


def plain(html_text):
    t = re.sub(r'<[^>]+>', ' ', html_text or '')
    t = (t.replace('&lt;', '<').replace('&gt;', '>')
          .replace('&quot;', '"').replace('&#39;', "'").replace('&amp;', '&'))
    return re.sub(r'\s+', ' ', t).strip()


# ── 1. 내담자 화면 ──────────────────────────────────────────────────────
a = res["내담자 화면: 카드 3장과 질문이 있어도 골라 복사 바는 숨김·빈 내용"]
checks.append(("내담자 화면에서는 카드·질문이 있어도 골라 복사 바가 숨겨지고 본문이 빈다",
               bool(a) and a["role"] is True and a["hidden"] is True and a["html"] == ""
               and a["items"] == 0, a))
checks.append(("내담자 화면에서 선택·복사를 불러도 바가 뜨지 않고 복사되지 않는다",
               bool(a) and a["hiddenAfterToggle"] is True and a["htmlAfterToggle"] == ""
               and a["itemsAfterToggle"] == 0 and a["ok"] is False and a["captured"] == "", a))
checks.append(("기존 종합 해석·초보 말하기 패널도 내담자 화면에서는 그대로 숨김",
               bool(a) and a["overallHidden"] is True and a["beginnerHidden"] is True, a))

# ── 2. 카드 없음 / 부분 상태 ───────────────────────────────────────────
b = res["상담사 화면: 카드가 없으면 골라 복사 바는 숨김"]
checks.append(("상담사 화면에서 카드가 없으면 골라 복사 바가 숨겨진다",
               bool(b) and b["hidden"] is True and b["html"] == "" and b["items"] == 0, b))

c = res["상담사 화면: 카드 1장 부분 상태(3장 스프레드)에서는 초보 말하기 3개 항목만 고를 수 있다"]
checks.append(("카드 1장 부분 상태에서는 초보 말하기 3개만 선택 항목으로 열린다",
               bool(c) and c["hidden"] is False and c["keys"] == ["beginner-headline", "beginner-story", "beginner-advice"]
               and c["overallHidden"] is True, c))
checks.append(("부분 상태에서도 초보 말하기 3단에 선택 체크가 붙는다",
               bool(c) and all(("data-reading-pick=\"" + k + "\"") in c["beginnerHtml"] for k in
                               ["beginner-headline", "beginner-story", "beginner-advice"]), c))

# ── 3. 3장+질문: 항목 구성 ─────────────────────────────────────────────
d = res["상담사 화면: 3장+연애 질문 — 종합 5개와 초보 3개, 총 8개 선택 항목"]
dk = (d or {}).get("keys") or []
checks.append(("상담사 화면 3장+질문에서 골라 복사 바가 보이고 8개 항목이 열린다",
               bool(d) and d["hidden"] is False and dk == [
                   "overall-answer", "overall-card-1", "overall-card-2", "overall-card-3", "overall-closing",
                   "beginner-headline", "beginner-story", "beginner-advice"] and d["count"] == 0, dk))
dt = plain((d or {}).get("html", ""))
checks.append(("바 제목이 '☑️ 원하는 리딩 골라 복사 (0개 선택됨)'로 보이고 안내·버튼 4개가 있다",
               "☑️ 원하는 리딩 골라 복사 (0개 선택됨)" in dt
               and all(x in dt for x in ["전체 선택", "선택 비우기", "📋 선택한 리딩 복사", "💬 선택한 리딩 채팅창에 넣기"])
               and all(x in (d or {}).get("html", "") for x in
                       ["app.selectAllReadingPick()", "app.clearReadingPick()", "app.copySelectedReading()", "app.fillChatWithSelectedReading()"]), dt[:500]))
dh = (d or {}).get("html", "")
checks.append(("종합 해석 각 섹션과 카드 1~3, 초보 3단 모두 자기 자리에 체크가 붙는다",
               all(("data-reading-pick=\"" + k + "\"") in ((d or {}).get("overallHtml", "") + (d or {}).get("beginnerHtml", ""))
                   for k in ["overall-answer", "overall-card-1", "overall-card-2", "overall-card-3", "overall-closing",
                             "beginner-headline", "beginner-story", "beginner-advice"]), None))
texts = (d or {}).get("texts") or {}
sc = (d or {}).get("script") or {}
checks.append(("각 항목 텍스트가 화면에 그려진 최신 리딩 문구와 같다",
               texts.get("beginner-headline") == sc.get("headline")
               and texts.get("beginner-story") == sc.get("story")
               and texts.get("beginner-advice") == sc.get("advice")
               and "지금 딱 결론부터 말씀드리면" in texts.get("overall-answer", "")
               and "「바보」 카드가 과거 자리에" in texts.get("overall-card-1", "")
               and "「연인」 카드가 현재 자리에" in texts.get("overall-card-2", "")
               and "「컵 에이스」 카드가 미래 자리에" in texts.get("overall-card-3", "")
               and "「컵 에이스」 카드가 말하는" in texts.get("overall-closing", ""), list(texts.keys())))

# ── 4. 2개 선택 복사 ────────────────────────────────────────────────────
e = res["2개 선택: 질문에 대한 답 + 초보 ① 한 줄 핵심 결론만 복사된다"]
et = (e or {}).get("texts") or {}
cap = (e or {}).get("captured", "")
checks.append(("질문에 대한 답과 초보 ① 한 줄 핵심 결론을 체크하면 (2개 선택됨)으로 바뀐다",
               bool(e) and e["count"] == 2 and e["checked"] == ["overall-answer", "beginner-headline"]
               and e["selected"] == ["overall-answer", "beginner-headline"], e))
checks.append(("선택한 2개 항목만 복사되고 라벨과 최신 문구가 들어간다",
               bool(e) and e["ok"] is True
               and "✦ 질문에 대한 답" in cap and et.get("overall-answer", "") in cap
               and "① 한 줄 핵심 결론" in cap and et.get("beginner-headline", "") in cap, cap[:500]))
checks.append(("체크하지 않은 카드별 이야기·마무리 조언·초보 ②·③은 복사에서 빠진다",
               bool(e) and all(et.get(k, "MISSING") not in cap for k in
                               ["overall-card-1", "overall-card-2", "overall-card-3", "overall-closing",
                                "beginner-story", "beginner-advice"])
               and "✦ 카드별 이야기" not in cap and "✦ 마무리 조언" not in cap
               and "② 카드 연결해서 풀어 말하기" not in cap and "③ 마무리 조언 한마디" not in cap, cap[:500]))
checks.append(("복사 완료 토스트가 '선택한 2개 리딩을 복사했어요'로 뜬다",
               bool(e) and any(l == "toast:선택한 2개 리딩을 복사했어요" for l in e.get("logs", [])), e.get("logs")))
checks.append(("복사된 두 항목은 질문에 대한 답 → 한 줄 핵심 결론 순서로 깔끔하게 이어진다",
               bool(e) and cap.find("✦ 질문에 대한 답") < cap.find("① 한 줄 핵심 결론")
               and "\n\n" in cap and cap.startswith("✦ 질문에 대한 답\n"), cap[:200]))

# ── 5. 빈 선택 ─────────────────────────────────────────────────────────
f = res["선택 없이 복사하면 안내 토스트만 띄운다"]
checks.append(("아무것도 선택하지 않고 복사하면 복사하지 않고 안내 토스트를 띄운다",
               bool(f) and f["ok"] is False and f["calls"] == 0 and f["captured"] == ""
               and any("toast:먼저 복사할 리딩 항목을 하나 이상 골라 주세요." == l for l in f.get("logs", [])), f))

# ── 6. 토글/전체/비우기 ─────────────────────────────────────────────────
g = res["토글 해제·전체 선택·선택 비우기"]
checks.append(("체크·해제가 실시간으로 선택 수에 반영된다",
               bool(g) and g["total"] == 8 and g["afterOne"] == 1 and g["afterOff"] == 0, g))
checks.append(("전체 선택을 누르면 8개가 모두 체크되고 선택 비우기로 0개가 된다",
               bool(g) and g["allOk"] is True and g["afterAll"] == 8 and len(g["checkedAll"]) == 8
               and set(g["checkedAll"]) == set(["overall-answer", "overall-card-1", "overall-card-2", "overall-card-3",
                                                "overall-closing", "beginner-headline", "beginner-story", "beginner-advice"])
               and g["clr"] is True and g["afterClear"] == 0 and g["selected"] == [], g))
checks.append(("선택을 비운 뒤에도 바와 버튼·안내는 그대로 남는다",
               bool(g) and "(0개 선택됨)" in plain(g["afterClearHtml"])
               and "📋 선택한 리딩 복사" in plain(g["afterClearHtml"])
               and "전체 선택" in plain(g["afterClearHtml"]), plain(g.get("afterClearHtml", ""))[:300]))

# ── 7. 채팅 입력창에 넣기 ──────────────────────────────────────────────
h = res["채팅 입력창에 넣기: 선택한 2개만 한 줄로 들어가고 자동 전송되지 않는다"]
v1 = (h or {}).get("v1", "")
checks.append(("선택한 2개 항목이 채팅 입력창에 한 줄로 들어간다",
               bool(h) and h["ok"] is True and h["ans"] and h["ans"] in v1 and h["head"] in v1
               and "\n" not in v1 and h["card1"] not in v1
               and "② 카드 연결해서 풀어 말하기" not in v1 and "③ 마무리 조언 한마디" not in v1, v1[:400]))
checks.append(("채팅 입력창에 넣기는 자동 전송하지 않는다",
               bool(h) and h["inserts"] == 0, h.get("inserts")))
checks.append(("이미 입력창에 글이 있으면 지우지 않고 뒤에 이어 붙인다",
               bool(h) and h["ok2"] is True and v1 and h["v2"].startswith("상담 메모 ") and h["head"] in h["v2"], h.get("v2", "")[:200]))
checks.append(("아무것도 선택하지 않으면 채팅 입력창을 건드리지 않는다",
               bool(h) and h["ok3"] is False and h["v3"] == "원래 글", h))

# ── 8. 상태 유지와 최신 문구 갱신 ──────────────────────────────────────
i = res["질문·덱이 바뀌어도 선택은 유지되고 복사는 최신 문구로 갱신된다"]
checks.append(("질문을 바꿔 다시 그려도 체크한 3개 선택이 그대로 유지된다",
               bool(i) and i["afterQCount"] == 3
               and i["afterQChecked"] == ["overall-answer", "overall-card-2", "beginner-headline"], i))
checks.append(("질문을 바꾸면 복사되는 답·카드·결론이 방금 갱신된 최신 문구로 바뀐다",
               bool(i) and i["okQ"] is True
               and i["afterQAns"] in i["capturedQ"] and i["afterQCard2"] in i["capturedQ"]
               and i["afterQHead"] in i["capturedQ"]
               and i["afterQAns"] != i["beforeAns"] and i["afterQHead"] != i["beforeHead"]
               and i["beforeAns"] not in i["capturedQ"], None))
checks.append(("덱을 바꿔도 선택이 유지되고 마르세유 기준 최신 문구가 복사된다",
               bool(i) and i["afterDeckCount"] == 3
               and i["afterDeckChecked"] == ["overall-answer", "overall-card-2", "beginner-headline"]
               and i["okM"] is True and i["afterDeckAns"] in i["capturedM"]
               and i["afterDeckAns"] != i["afterQAns"]
               and "마르세유 기준" in i["capturedM"]
               and i["selected"] == ["overall-answer", "overall-card-2", "beginner-headline"], None))

j = res["질문이 사라졌다 다시 생겨도 선택은 유지되고 없는 항목만 건너뛴다"]
checks.append(("질문이 모두 사라지면 없는 종합 해석 항목은 선택 수와 복사에서 빠진다",
               bool(j) and j["beforeCount"] == 3 and j["noQCount"] == 1
               and "overall-answer" not in j["noQKeys"] and "overall-closing" not in j["noQKeys"]
               and j["ok"] is True and j["adviceText"] in j["captured"]
               and j["closingText"] not in j["captured"], None))
checks.append(("질문이 다시 생기면 원래 체크해 둔 3개가 그대로 되살아난다",
               bool(j) and j["backCount"] == 3
               and j["backChecked"] == ["overall-answer", "overall-closing", "beginner-advice"]
               and j["selected"] == ["overall-answer", "overall-closing", "beginner-advice"], j))

k = res["질문이 없을 때는 카드 요약 3개와 전체 흐름을 고를 수 있다"]
kk = (k or {}).get("keys") or []
checks.append(("질문이 없으면 카드 요약 1~3·전체 흐름·초보 3단, 7개 항목이 열린다",
               bool(k) and kk == ["overall-card-1", "overall-card-2", "overall-card-3", "overall-flow",
                                  "beginner-headline", "beginner-story", "beginner-advice"], kk))
checks.append(("질문이 없을 때 고른 전체 흐름과 ③ 마무리 조언만 복사된다",
               bool(k) and k["count"] == 2 and k["ok"] is True
               and k["flow"] and k["flow"] in k["captured"] and k["adv"] in k["captured"]
               and k["card1"] not in k["captured"] and "✦ 카드 요약" not in k["captured"]
               and "① 한 줄 핵심 결론" not in k["captured"], (k or {}).get("captured", "")[:400]))
checks.append(("질문이 없을 때도 각 카드 요약과 전체 흐름에 선택 체크가 붙고 원래 문구가 유지된다",
               bool(k) and all(("data-reading-pick=\"" + x + "\"") in k["overallHtml"]
                               for x in ["overall-card-1", "overall-card-2", "overall-card-3", "overall-flow"])
               and "「바보」 카드가 과거 자리에 정방향으로 놓였어요." in plain(k["overallHtml"])
               and "정방향과 역방향이 섞여 있어요." in plain(k["overallHtml"]), None))

m = res["5장 스프레드: 카드별 이야기 5개가 모두 선택 항목이 된다"]
mk = (m or {}).get("keys") or []
checks.append(("5장 스프레드에서는 카드별 이야기 1~5가 모두 선택 항목으로 열린다",
               bool(m) and mk == ["overall-answer", "overall-card-1", "overall-card-2", "overall-card-3", "overall-card-4",
                                  "overall-card-5", "overall-closing", "beginner-headline", "beginner-story", "beginner-advice"]
               and all(("data-reading-pick=\"" + ("overall-card-" + str(n)) + "\"") in m["overallHtml"] for n in range(1, 6)), mk))
checks.append(("5장 중 체크한 카드(5번째) 이야기만 복사된다",
               bool(m) and m["ok"] is True and m["count"] == 1 and m["card5"] in m["captured"]
               and m["captured"].startswith("✦ 카드별 이야기 · 결과\n"), (m or {}).get("captured", "")[:300]))

n = res["카드를 다시 뽑아 스프레드가 바뀌어도 선택은 유지된다"]
checks.append(("스프레드를 바꿔 카드가 비면 바는 숨고, 5장을 다시 뽑으면 선택이 되살아난다",
               bool(n) and n["beforeCount"] == 2 and n["emptyHidden"] is True and n["emptyItems"] == 0 and n["emptyHtml"] == ""
               and n["afterFiveHidden"] is False and n["afterFiveCount"] == 2
               and n["afterFiveChecked"] == ["overall-card-2", "beginner-headline"], n))
checks.append(("다시 뽑은 5장 기준 최신 카드 2 이야기와 결론이 복사된다",
               bool(n) and n["ok"] is True and n["afterFiveCard2"] in n["captured"]
               and "「황제」 카드가 장애물 자리에" in n["afterFiveCard2"] and n["afterFiveCard2"] in n["captured"], (n or {}).get("captured", "")[:300]))

# ── 9. HTML 이스케이프 ────────────────────────────────────────────────
o = res["HTML 이스케이프: 질문 속 태그는 선택 체크·복사에도 글자로만 다룬다"]
oh = ((o or {}).get("pickHtml", "") + (o or {}).get("overallHtml", "") + (o or {}).get("beginnerHtml", ""))
checks.append(("질문 속 HTML 태그가 선택 바·리딩에 그대로 실행되지 않는다",
               bool(o) and o["hidden"] is False and "<img" not in oh
               and "&lt;img src=x onerror=alert(1)&gt;" in (o or {}).get("overallHtml", "")
               and o["selected"] == ["overall-answer", "beginner-headline"], None))

# ── 10. 코드 구조·문구 정적 점검 ─────────────────────────────────────
for s_ in ['id="readingPickPanel"', 'id="readingPickBody"', "☑️ 원하는 리딩 골라 복사", "개 선택됨)",
           "전체 선택", "선택 비우기", "📋 선택한 리딩 복사", "💬 선택한 리딩 채팅창에 넣기",
           "toggleReadingPick", "selectAllReadingPick", "clearReadingPick", "copySelectedReading",
           "fillChatWithSelectedReading", "renderReadingPickBar", "readingPickChipHtml",
           "readingSelectedKeys", "먼저 복사할 리딩 항목을 하나 이상 골라 주세요.",
           "선택한 ' + items.length + '개 리딩을 복사했어요", 'data-reading-pick=', 'data-reading-pick-chip=',
           "app.toggleReadingPick", "app.copySelectedReading()", "app.fillChatWithSelectedReading()"]:
    checks.append(("앱 코드에 '" + s_[:30] + "' 문구·함수가 들어 있다", s_ in html, None))

rp = html.find("renderReadingPickBar() {")
checks.append(("renderReadingPickBar는 내담자 화면(isClientUser)을 먼저 막아 숨긴다",
               rp > 0 and html.find("if (this.isClientUser())", rp) > 0
               and html.find("if (this.isClientUser())", rp) < html.find("const items = this.getReadingPickItems();", rp)
               and html.find("setBody('', false);", rp) < html.find("const items = this.getReadingPickItems();", rp), None))
rb = html.find("renderBeginnerScript() {")
checks.append(("renderBeginnerScript가 내담자 화면에서 선택 항목 목록도 비운다",
               rb > 0 and html.find("this._beginnerPickItems = [];", rb) > 0
               and html.find("this._beginnerPickItems = [];", rb) < html.find("const script = this.buildBeginnerSpeakingScript();", rb), None))
ro = html.find("renderOverallReading() {")
checks.append(("renderOverallReading이 초보 말하기 패널과 골라 복사 바를 함께 갱신한다",
               ro > 0 and html.find("this.renderBeginnerScript();", ro) > 0
               and html.find("this.renderBeginnerScript();", ro) < ro + 120
               and html.find("this.renderReadingPickBar();", ro) > 0, None))
checks.append(("골라 복사 바는 초보 말하기 패널과 별도 패널로, 내담자 화면 기본 숨김 상태로 들어 있다",
               'id="readingPickPanel" class="hidden' in html
               and html.find('id="readingPickPanel"') > html.find('id="beginnerScriptPanel"'), None))
checks.append(("기존 말하기 대본 복사·채팅 넣기 버튼과 선택한 리딩 버튼이 서로 구분된다",
               'onclick="app.copyBeginnerScript()"' in html and 'onclick="app.fillChatWithBeginnerScript()"' in html
               and 'onclick="app.copySelectedReading()"' in html and 'onclick="app.fillChatWithSelectedReading()"' in html, None))
checks.append(("골라 복사 기능은 상담사·관리자 전용 표시를 단다",
               "상담사·관리자 전용" in html and "원하는 리딩 골라 복사" in plain((d or {}).get("html", ""))
               or "상담사·관리자 전용" in plain((d or {}).get("html", "")), None))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
