# -*- coding: utf-8 -*-
# 초보 상담사용 바로 말하기 종합 해석(상담사·관리자 화면 전용) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_초보상담사_말하기종합해석_앱로직.py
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

SCENARIOS = {
    "내담자 화면: 카드 다 뽑고 질문이 있어도 초보 말하기 패널은 숨김": r"""
reset();
setupRoom('client');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.renderBoard();
var hiddenAfter = beginnerHidden();
var htmlAfter = beginnerHtml();
var speechAfter = app._beginnerScriptSpeech || '';
app.selectReadingQuestion(Q_L);
globalThis.__res = {
  role: app.isClientUser(),
  hiddenAfter: hiddenAfter,
  htmlAfter: htmlAfter,
  speechAfter: speechAfter,
  hiddenAfterSelect: beginnerHidden(),
  htmlAfterSelect: beginnerHtml()
};
""",
    "상담사 화면: 카드가 아직 없으면 안내 문구만 보이고 버튼은 없다": r"""
reset();
setupRoom('counselor');
app.state.chats['room-1'] = [];
app.renderChat();
globalThis.__res = { hidden: beginnerHidden(), html: beginnerHtml(), copy: app._beginnerScriptCopy || '' };
""",
    "상담사 화면: 카드 1장만 뽑았을 때 현재 1장 기준으로 3단 대본이 나온다": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-0', false]]);
app.spreadCount = 3;
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var sc = app.buildBeginnerSpeakingScript();
globalThis.__res = { hidden: beginnerHidden(), html: beginnerHtml(), meta: sc.metaLine, story: sc.story };
""",
    "상담사 화면: 3장+연애 질문 — 3단 대본·키워드 칩 3개·원터치 버튼": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var sc = app.buildBeginnerSpeakingScript();
globalThis.__res = { hidden: beginnerHidden(), html: beginnerHtml(), script: sc };
""",
    "5장 스프레드: 다섯 자리를 한 편의 이야기로 잇고 조언 자리 카드로 마무리한다": r"""
reset();
setupRoom('counselor');
drawFive();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var sc = app.buildBeginnerSpeakingScript();
globalThis.__res = { hidden: beginnerHidden(), html: beginnerHtml(), script: sc };
""",
    "덱 전환: 같은 카드라도 유니버셜·마르세유·데카메론풍에 따라 대본이 달라진다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.applyDeckStyle('universal');
var u = beginnerHtml();
var us = app.buildBeginnerSpeakingScript();
app.applyDeckStyle('marseille');
var m = beginnerHtml();
var ms = app.buildBeginnerSpeakingScript();
app.applyDeckStyle('decameron');
var d = beginnerHtml();
var ds = app.buildBeginnerSpeakingScript();
app.applyDeckStyle('universal');
var u2 = beginnerHtml();
globalThis.__res = { u: u, m: m, d: d, u2: u2, us: us, ms: ms, ds: ds };
""",
    "실시간 질문: 새 질문이 들어오면 목록이 갱신되고 질문을 고르면 대본이 즉시 바뀐다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var firstHtml = beginnerHtml();
var firstScript = app.buildBeginnerSpeakingScript();
app.state.chats['room-1'].push(workQ());
app.updatePinnedQuestion();
var addedHtml = beginnerHtml();
app.selectReadingQuestion(Q_W);
var switchedHtml = beginnerHtml();
var switchedScript = app.buildBeginnerSpeakingScript();
app.selectReadingQuestion(Q_L);
var backHtml = beginnerHtml();
var backScript = app.buildBeginnerSpeakingScript();
globalThis.__res = {
  firstHtml: firstHtml, firstScript: firstScript, addedHtml: addedHtml,
  switchedHtml: switchedHtml, switchedScript: switchedScript,
  backHtml: backHtml, backScript: backScript
};
""",
    "질문 삭제: 지운 질문 내용이 대본에서 빠지고 남은 질문으로 다시 맞춰진다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ(), workQ()];
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(app.state.chats['room-1']));
app.renderChat();
var beforeHtml = beginnerHtml();
var beforeScript = app.buildBeginnerSpeakingScript();
fake.rpcResult = { data: { ok: true, removed: 1 }, error: null };
globalThis.__done = false;
app.deletePinnedQuestion(Q_L).then(function () {
  globalThis.__res = {
    beforeHtml: beforeHtml, beforeScript: beforeScript,
    afterHtml: beginnerHtml(), afterScript: app.buildBeginnerSpeakingScript()
  };
  globalThis.__done = true;
});
""",
    "카드 추가·스프레드 변경: 카드를 한 장씩 뽑거나 스프레드를 바꾸면 대본이 바로 다시 맞춰진다": r"""
reset();
setupRoom('counselor');
app.spreadCount = 3;
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var emptyHtml = beginnerHtml();
app.drawnCards = [pickCard('maj-0', false)];
app.renderBoard();
var oneHtml = beginnerHtml();
app.drawnCards = [pickCard('maj-0', false), pickCard('maj-6', true)];
app.renderBoard();
var twoHtml = beginnerHtml();
app.setSpreadCount(5);
var afterSpreadHtml = beginnerHtml();
globalThis.__res = { emptyHtml: emptyHtml, oneHtml: oneHtml, twoHtml: twoHtml, afterSpreadHtml: afterSpreadHtml };
""",
    "복사 버튼: ①·②·③ 전체 대본이 클립보드로 복사된다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copyBeginnerScript();
globalThis.__res = { ok: ok, captured: captured, script: app.buildBeginnerSpeakingScript() };
""",
    "복사 버튼: 카드가 없을 때는 복사하지 않고 안내만 한다": r"""
reset();
setupRoom('counselor');
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var captured = '';
navigator.clipboard = { writeText: function (t) { captured = t; return Promise.resolve(); } };
var ok = app.copyBeginnerScript();
globalThis.__res = { ok: ok, captured: captured, logs: logs.slice() };
""",
    "채팅 입력창에 넣기: 대본이 입력창에 들어가고 자동 전송되지 않는다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
fake.calls.length = 0;
var input = el('chatInput');
input.value = '';
var ok = app.fillChatWithBeginnerScript();
var value1 = input.value;
input.value = '상담 메모';
var ok2 = app.fillChatWithBeginnerScript();
var value2 = input.value;
var inserts = 0;
for (var i = 0; i < fake.calls.length; i++) if (fake.calls[i].kind === 'insert' || fake.calls[i].kind === 'upsert') inserts++;
globalThis.__res = { ok: ok, ok2: ok2, value1: value1, value2: value2, inserts: inserts, logs: logs.slice() };
""",
    "채팅 입력창에 넣기: 카드가 없으면 입력창을 건드리지 않는다": r"""
reset();
setupRoom('counselor');
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
var input = el('chatInput');
input.value = '원래 글';
var ok = app.fillChatWithBeginnerScript();
globalThis.__res = { ok: ok, value: input.value };
""",
    "HTML 이스케이프: 질문의 태그는 대본에서 글자로만 표시된다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [{ id: Q_L, sender: '내담자', senderRole: 'client', msgType: 'question', text: '그 사람 마음이 <img src=x onerror=alert(1)> 일까요?', time: '10:01' }];
app.renderChat();
globalThis.__res = { hidden: beginnerHidden(), html: beginnerHtml() };
""",
    "매트릭스: 1·3·5장 × 3덱 × 5질문 × 정·역 조합마다 3단 대본이 규칙대로 나온다": r"""
reset();
var decks = ['universal', 'marseille', 'decameron'];
var spreads = [1, 3, 5];
var qs = ['그 사람은 지금 나를 어떻게 생각하고 있을까요?', '지금 회사에서 이직하는 게 좋을까요?', '올해 사업 투자를 늘려도 될까요?', '요즘 몸이 아프고 컨디션이 안 좋은데 회복될까요?', ''];
var out = [];
for (var d = 0; d < decks.length; d++) {
  for (var s = 0; s < spreads.length; s++) {
    for (var qi = 0; qi < qs.length; qi++) {
      for (var mode = 0; mode < 2; mode++) {
        reset();
        setupRoom('counselor');
        app.applyDeckStyle(decks[d]);
        var n = spreads[s];
        var spec = [];
        for (var i = 0; i < n; i++) {
          var id = POOL[(d * 3 + s + qi + i) % POOL.length];
          var rev = mode === 1 ? true : ((i + qi) % 2 === 1);
          spec.push([id, rev]);
        }
        drawCustom(spec);
        app.spreadCount = n;
        var q = qs[qi];
        app.state.chats['room-1'] = q ? [askQ(q, '11111111-1111-4111-8111-111111111201')] : [];
        app._readingQuestionKey = null;
        app.updatePinnedQuestion();
        var sc = app.buildBeginnerSpeakingScript();
        out.push({
          deck: decks[d], spread: n, qi: qi, mode: mode,
          hidden: beginnerHidden(), html: beginnerHtml(),
          headline: sc.headline, story: sc.story, advice: sc.advice,
          chips: sc.chips, meta: sc.metaLine
        });
      }
    }
  }
}
globalThis.__res = { rows: out };
""",
}

SCENARIOS = SCENARIOS

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)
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

LOVE_ACTIONS_UP = [
    '오늘 상대에게 솔직한 한마디를 먼저 건네 보세요.',
    '상대가 최근에 나에게 해 준 말 중 기억에 남는 한마디를 떠올리고, 고마운 마음을 짧게 전해 보세요.',
    '연락을 기다리기만 하지 말고, 부담 없는 안부 문자 하나를 먼저 보내 보세요.'
]
LOVE_ACTIONS_REV = [
    '오늘은 연락을 잠시 멈추고 상대의 최근 행동 세 가지만 적어 보세요.',
    '서운했던 일을 그대로 쏟아내기보다, 나는 이럴 때 속상했다는 걸 한 번만 부드럽게 말해 보세요.',
    '답을 재촉하기 전에 내가 상대에게 바라는 것 한 가지를 종이에 또박또박 적어 보세요.'
]

def plain(html_text):
    t = re.sub(r'<[^>]+>', ' ', html_text or '')
    t = (t.replace('&lt;', '<').replace('&gt;', '>')
          .replace('&quot;', '"').replace('&#39;', "'").replace('&amp;', '&'))
    return re.sub(r'\s+', ' ', t).strip()


def sentences_of(text):
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+', text) if len(x.strip()) >= 10]


def duplicate_sentences(text):
    seen = {}
    for s in sentences_of(text):
        seen[s] = seen.get(s, 0) + 1
    return [s for s, n in seen.items() if n > 1]


JOSA_BATCHIM = {'을': True, '를': False, '과': True, '와': False, '이라는': True, '라는': False}


def josa_problems(text):
    bad = []
    for m in re.finditer(r'(.)(이라는|라는|을|를|과|와)(?![가-힣])', text):
        prev, j = m.group(1), m.group(2)
        code = ord(prev)
        if not (0xAC00 <= code <= 0xD7A3):
            continue
        if (((code - 0xAC00) % 28) != 0) != JOSA_BATCHIM[j]:
            bad.append(prev + j)
    return bad


def script_text(sc):
    return ' '.join([sc.get('headline', ''), sc.get('story', ''), sc.get('advice', ''),
                     (sc.get('chips') or {}).get('mood', ''),
                     (sc.get('chips') or {}).get('point', ''),
                     (sc.get('chips') or {}).get('caution', ''),
                     sc.get('meta', '')])


def bullets(text):
    return [b for b in text.split('·') if b.strip()]


# ── 1. 내담자 화면에서는 보이지 않는다 ───────────────────────────────────
a = res["내담자 화면: 카드 다 뽑고 질문이 있어도 초보 말하기 패널은 숨김"]
checks.append(("내담자 화면에서는 카드를 다 뽑고 질문이 있어도 초보 말하기 패널이 숨겨진다",
               bool(a) and a["role"] is True and a["hiddenAfter"] is True and a["htmlAfter"] == "" and a["speechAfter"] == "", a))
checks.append(("내담자 화면에서 질문 선택이 불려도 초보 말하기 패널은 숨김·빈 내용 그대로다",
               bool(a) and a["hiddenAfterSelect"] is True and a["htmlAfterSelect"] == "", a))

# ── 2. 카드가 없을 때 안내 ───────────────────────────────────────────────
b = res["상담사 화면: 카드가 아직 없으면 안내 문구만 보이고 버튼은 없다"]
bt = plain((b or {}).get("html", ""))
checks.append(("상담사 화면에서 카드가 없으면 초보 말하기 패널이 보인다", bool(b) and b["hidden"] is False, b))
checks.append(("카드가 없을 때 '카드를 뽑으면 바로 말할 수 있는 종합 대본이 여기에 정리됩니다' 안내가 보인다",
               "카드를 뽑으면 바로 말할 수 있는 종합 대본이 여기에 정리됩니다" in bt, bt))
checks.append(("카드가 없을 때는 복사·채팅 넣기 버튼이 없고 복사할 대본도 비어 있다",
               "말하기 대본 복사" not in (b or {}).get("html", "")
               and "채팅 입력창에 넣기" not in (b or {}).get("html", "")
               and (b or {}).get("copy") == "", b))

# ── 3. 카드 1장(부분) 기준 ───────────────────────────────────────────────
c = res["상담사 화면: 카드 1장만 뽑았을 때 현재 1장 기준으로 3단 대본이 나온다"]
ct = plain((c or {}).get("html", ""))
checks.append(("카드가 1장만 뽑혀도 상담사 화면에는 현재 1장 기준 대본이 보인다",
               bool(c) and c["hidden"] is False and "현재 1장 기준 (전체 3장 중)" in (c or {}).get("meta", ""), c))
checks.append(("1장 대본에도 ① 결론·② 연결 이야기·③ 마무리 조언 세 단이 모두 있다",
               "① 한 줄 핵심 결론" in ct and "② 카드 연결해서 풀어 말하기" in ct and "③ 마무리 조언 한마디" in ct
               and "지금 카드 전체 흐름을 한마디로 말씀드리면," in ct
               and "먼저 과거 자리의 「바보」 카드에서" in ct
               and "결국엔" in ct and "쪽으로 풀릴 가능성이 커요." in ct
               and "그래서 당장은" in ct and "보시는 걸 추천드려요." in ct, ct))

# ── 4. 3장 + 연애 질문 ──────────────────────────────────────────────────
d = res["상담사 화면: 3장+연애 질문 — 3단 대본·키워드 칩 3개·원터치 버튼"]
dh = (d or {}).get("html", "")
dt = plain(dh)
ds = (d or {}).get("script") or {}
checks.append(("상담사 화면에서 카드 3장과 질문이 있으면 초보 말하기 패널이 보인다", bool(d) and d["hidden"] is False, d))
checks.append(("① 한 줄 핵심 결론이 '지금 카드 전체 흐름을 한마디로 말씀드리면,'으로 시작한다",
               dt.count("지금 카드 전체 흐름을 한마디로 말씀드리면,") == 1
               and ds.get("headline", "").startswith("지금 카드 전체 흐름을 한마디로 말씀드리면, "), dt[:500]))
checks.append(("② 세 카드를 따로 나열하지 않고 '먼저~ 이어지는 흐름에서는~ 결국엔~' 한 이야기로 잇는다",
               ds.get("story", "").startswith("먼저 과거 자리의 「바보」 카드에서")
               and "이어지는 흐름에서는 현재 자리의 「연인」 카드가" in ds.get("story", "")
               and "결국엔 미래 자리의 「컵 에이스」 카드의" in ds.get("story", "")
               and ds.get("story", "").count("쪽으로 풀릴 가능성이 커요.") == 1
               and "다만 「연인」 카드가 역방향이라" in ds.get("story", ""), ds.get("story")))
checks.append(("② 카드별 이야기 문단(기존 패널 형식)이 아니라 한 문단으로 이어진다",
               "「바보」 카드가 과거 자리에" not in dt and "「연인」 카드가 현재 자리에" not in dt, dt))
checks.append(("③ 마무리 조언이 '그래서 당장은 ~ 보시는 걸 추천드려요.' 문장으로 끝난다",
               ds.get("advice", "").startswith("그래서 당장은 ")
               and ds.get("advice", "").endswith("보시는 걸 추천드려요.")
               and any(act[:-1].replace("보세요", "보시는 걸 추천드려요") in ds.get("advice", "") for act in (LOVE_ACTIONS_UP + LOVE_ACTIONS_REV)), ds.get("advice")))
chips = ds.get("chips") or {}
checks.append(("키워드 요약 칩 3개(분위기·핵심 포인트·주의점)가 대본 위에 붙는다",
               "분위기" in dt and "핵심 포인트" in dt and "주의점" in dt
               and bool(chips.get("mood")) and bool(chips.get("point")) and bool(chips.get("caution"))
               and chips.get("caution") == "「연인」 역방향부터 정리"
               and "상대 마음 읽기" in chips.get("point", ""), chips))
checks.append(("질문 원문과 질문 주제·스프레드·덱 기준이 대본 머리말에 표시된다",
               "질문: 「그 사람은 지금 나를 어떻게 생각하고 있을까요?」" in dt
               and "질문 주제: 연애·속마음·재회" in dt
               and "과거·현재·미래 3장" in dt and "유니버셜 기준" in dt, dt[:500]))
checks.append(("원터치 '📋 말하기 대본 복사'와 '💬 채팅 입력창에 넣기' 버튼이 들어 있다",
               "📋 말하기 대본 복사" in dt and "💬 채팅 입력창에 넣기" in dt
               and 'onclick="app.copyBeginnerScript()"' in dh
               and 'onclick="app.fillChatWithBeginnerScript()"' in dh, dh[-500:]))
checks.append(("3장 대본에 같은 문장이 반복되지 않고 금지 문구·깨진 값이 없다",
               duplicate_sentences(ds.get("headline", "") + " " + ds.get("story", "") + " " + ds.get("advice", "")) == []
               and all(p not in script_text(ds) for p in ["습니다", "ㅂ니다", "이라는 결", "쪽이에요", "보여 줍니다", "의 기운이", "undefined", "null", "NaN"])
               and josa_problems(script_text(ds)) == [], josa_problems(script_text(ds))))

# ── 5. 5장 스프레드 ─────────────────────────────────────────────────────
e = res["5장 스프레드: 다섯 자리를 한 편의 이야기로 잇고 조언 자리 카드로 마무리한다"]
es = (e or {}).get("script") or {}
estory = es.get("story", "")
checks.append(("5장 스프레드 대본이 다섯 자리 카드를 순서대로 한 이야기로 잇는다",
               bool(e) and e["hidden"] is False
               and "현재 상황 자리의 「바보」 카드에서" in estory
               and "장애물 자리의 「황제」 카드가" in estory
               and "조언 자리의 「연인」 카드가" in estory
               and "주변 환경 자리의 「별」 카드가" in estory
               and "결과 자리의 「세계」 카드의" in estory
               and "쪽으로 풀릴 가능성이 커요." in estory, estory))
checks.append(("5장 마무리 조언은 조언 자리(3번째) 카드의 방향에 맞는 행동을 추천한다",
               any(act[:-1].replace("보세요", "보시는 걸 추천드려요") in es.get("advice", "") for act in (LOVE_ACTIONS_UP + LOVE_ACTIONS_REV))
               and es.get("metaLine", "").find("오각 5장") >= 0, es.get("advice")))
checks.append(("5장 대본에 깨진 값·반복 문장이 없다",
               all(p not in script_text(es) for p in ["undefined", "null", "NaN", "습니다"])
               and duplicate_sentences(es.get("headline", "") + " " + estory + " " + es.get("advice", "")) == [], es))

# ── 6. 덱 전환 ──────────────────────────────────────────────────────────
f = res["덱 전환: 같은 카드라도 유니버셜·마르세유·데카메론풍에 따라 대본이 달라진다"]
checks.append(("덱을 바꾸면 초보 말하기 대본이 즉시 새 덱 기준으로 바뀐다",
               bool(f) and f["u"] != f["m"] and f["m"] != f["d"] and f["d"] != f["u"], None))
checks.append(("덱마다 기준 문구가 다르다(유니버셜·마르세유·데카메론풍)",
               "유니버셜 기준" in plain(f.get("u", "")) and "유니버셜 카드로 보면" in plain(f.get("u", ""))
               and "마르세유 기준" in plain(f.get("m", "")) and "마르세유 카드로 보면" in plain(f.get("m", ""))
               and "데카메론풍 기준" in plain(f.get("d", "")) and "데카메론풍 카드로 보면" in plain(f.get("d", "")), None))
checks.append(("마르세유 대본에는 원소(불·물·공기·흙) 읽기가, 데카메론풍 대본에는 사람 사이의 결 읽기가 들어간다",
               any(w in (f.get("ms") or {}).get("headline", "") + (f.get("ms") or {}).get("chips", {}).get("mood", "") for w in ["불", "물", "공기", "흙", "메이저"])
               and any(w in (f.get("ds") or {}).get("headline", "") + (f.get("ds") or {}).get("chips", {}).get("mood", "") for w in ["끌림", "마음", "말과 자존심", "현실 계산", "큰 흐름"]), None))
checks.append(("같은 덱으로 되돌리면 대본 내용도 처음과 같아진다", bool(f) and f["u"] == f["u2"], None))

# ── 7. 실시간 질문 ──────────────────────────────────────────────────────
g = res["실시간 질문: 새 질문이 들어오면 목록이 갱신되고 질문을 고르면 대본이 즉시 바뀐다"]
checks.append(("질문이 새로 들어오면 초보 말하기 대본 HTML이 즉시 갱신된다",
               bool(g) and g["firstHtml"] != g["addedHtml"] and "질문 선택" in plain(g["addedHtml"]), None))
checks.append(("질문을 고르면 그 질문 원문·주제에 맞게 대본이 바로 바뀐다",
               "지금 회사에서 이직하는 게 좋을까요?" in g["switchedScript"].get("headline", "") + g["switchedScript"].get("metaLine", "") + plain(g["switchedHtml"])
               and "직장·이직·취업" in g["switchedScript"].get("metaLine", "")
               and "일의 방향 잡기" in (g["switchedScript"].get("chips") or {}).get("point", "")
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" in g["backScript"].get("metaLine", "") + plain(g["backHtml"])
               and "연애·속마음·재회" in g["backScript"].get("metaLine", ""), g["switchedScript"].get("metaLine")))
checks.append(("질문 선택을 되돌리면 대본도 처음 질문 기준으로 돌아온다",
               g["firstHtml"] == g["backHtml"] or (g["firstScript"].get("headline") == g["backScript"].get("headline") and g["firstScript"].get("story") == g["backScript"].get("story")), None))

# ── 8. 질문 삭제 ────────────────────────────────────────────────────────
h = res["질문 삭제: 지운 질문 내용이 대본에서 빠지고 남은 질문으로 다시 맞춰진다"]
checks.append(("질문을 지우면 대본에서 지운 질문 내용이 빠진다",
               bool(h) and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" in h["beforeHtml"]
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" not in h["afterHtml"], None))
checks.append(("질문을 지운 뒤 남은 질문 기준으로 대본이 다시 맞춰진다",
               bool(h) and "지금 회사에서 이직하는 게 좋을까요?" in h["afterHtml"]
               and "직장·이직·취업" in h["afterScript"].get("metaLine", ""), h.get("afterScript", {}).get("metaLine")))

# ── 9. 카드 추가·스프레드 변경 ──────────────────────────────────────────
i = res["카드 추가·스프레드 변경: 카드를 한 장씩 뽑거나 스프레드를 바꾸면 대본이 바로 다시 맞춰진다"]
checks.append(("카드를 한 장씩 새로 뽑을 때마다 대본이 현재 카드 수에 맞게 갱신된다",
               bool(i) and "카드를 뽑으면 바로 말할 수 있는 종합 대본이 여기에 정리됩니다" in plain(i["emptyHtml"])
               and "현재 1장 기준 (전체 3장 중)" in plain(i["oneHtml"])
               and "현재 2장 기준 (전체 3장 중)" in plain(i["twoHtml"])
               and i["oneHtml"] != i["twoHtml"], None))
checks.append(("스프레드 모드를 바꾸면 대본도 새 스프레드 기준으로 다시 계산된다",
               "카드를 뽑으면 바로 말할 수 있는 종합 대본이 여기에 정리됩니다" in plain(i["afterSpreadHtml"]), None))

# ── 10. 복사 ────────────────────────────────────────────────────────────
j = res["복사 버튼: ①·②·③ 전체 대본이 클립보드로 복사된다"]
cap = (j or {}).get("captured", "")
checks.append(("복사 버튼을 누르면 ①·②·③ 전체 대본이 클립보드로 들어간다",
               bool(j) and j["ok"] is True
               and "① 한 줄 핵심 결론" in cap and "② 카드 연결해서 풀어 말하기" in cap and "③ 마무리 조언 한마디" in cap
               and j["script"]["headline"] in cap and j["script"]["story"] in cap and j["script"]["advice"] in cap
               and "질문: 「그 사람은 지금 나를 어떻게 생각하고 있을까요?」" in cap, cap[:400]))
k = res["복사 버튼: 카드가 없을 때는 복사하지 않고 안내만 한다"]
checks.append(("카드가 없을 때 복사 버튼을 누르면 복사하지 않고 안내만 띄운다",
               bool(k) and k["ok"] is False and k["captured"] == ""
               and any("복사할 말하기 대본이 없어요" in l for l in k.get("logs", [])), k))

# ── 11. 채팅 입력창에 넣기 ──────────────────────────────────────────────
l = res["채팅 입력창에 넣기: 대본이 입력창에 들어가고 자동 전송되지 않는다"]
v1 = (l or {}).get("value1", "")
v2 = (l or {}).get("value2", "")
checks.append(("채팅 입력창에 넣기를 누르면 대본 3단이 입력창에 들어간다",
               bool(l) and l["ok"] is True
               and "지금 카드 전체 흐름을 한마디로 말씀드리면," in v1
               and "먼저 과거 자리의 「바보」 카드에서" in v1
               and "그래서 당장은" in v1 and "보시는 걸 추천드려요." in v1
               and "\n" not in v1, v1[:300]))
checks.append(("채팅 입력창에 넣기는 자동 전송하지 않는다",
               bool(l) and l["inserts"] == 0, l.get("inserts") if l else None))
checks.append(("채팅 입력창에 이미 글이 있으면 지우지 않고 뒤에 이어 붙인다",
               bool(l) and l["ok2"] is True and v2.startswith("상담 메모 ") and "지금 카드 전체 흐름을 한마디로 말씀드리면," in v2, v2[:120]))
m = res["채팅 입력창에 넣기: 카드가 없으면 입력창을 건드리지 않는다"]
checks.append(("카드가 없을 때 채팅 입력창에 넣기를 누르면 입력창을 건드리지 않는다",
               bool(m) and m["ok"] is False and m["value"] == "원래 글", m))

# ── 12. HTML 이스케이프 ─────────────────────────────────────────────────
n = res["HTML 이스케이프: 질문의 태그는 대본에서 글자로만 표시된다"]
nh = (n or {}).get("html", "")
checks.append(("질문의 HTML 태그는 실행되지 않고 글자로만 표시된다",
               bool(n) and n["hidden"] is False and "<img" not in nh and "&lt;img src=x onerror=alert(1)&gt;" in nh, nh[:400]))

# ── 13. 매트릭스 전수 점검 ──────────────────────────────────────────────
o = res["매트릭스: 1·3·5장 × 3덱 × 5질문 × 정·역 조합마다 3단 대본이 규칙대로 나온다"]
rows = (o or {}).get("rows") or []
checks.append(("매트릭스 90개 조합이 모두 생성됐다", len(rows) == 3 * 3 * 5 * 2, len(rows)))
bad = []
for r in rows:
    tx = ' '.join([r["headline"], r["story"], r["advice"], r["chips"]["mood"], r["chips"]["point"], r["chips"]["caution"], r["meta"]])
    if r["hidden"]:
        bad.append(("hidden", r["deck"], r["spread"], r["qi"], r["mode"]))
    if not r["headline"].startswith("지금 카드 전체 흐름을 한마디로 말씀드리면, "):
        bad.append(("headline", r["headline"][:80]))
    if "먼저 " not in r["story"] or "결국엔" not in r["story"] or "쪽으로 풀릴 가능성이 커요." not in r["story"]:
        bad.append(("story", r["story"][:160]))
    if not r["advice"].startswith("그래서 당장은 ") or not r["advice"].endswith("추천드려요."):
        bad.append(("advice", r["advice"][:160]))
    for p in ["습니다", "ㅂ니다", "이라는 결", "쪽이에요", "보여 줍니다", "의 기운이", "undefined", "null", "NaN", "  "]:
        if p in tx:
            bad.append(("pattern:" + p, tx[:160]))
    jp = josa_problems(tx)
    if jp:
        bad.append(("josa", jp, tx[:200]))
    du = duplicate_sentences(r["headline"] + " " + r["story"] + " " + r["advice"])
    if du:
        bad.append(("dup", du))
    for kk in ("mood", "point", "caution"):
        if not r["chips"].get(kk):
            bad.append(("chip", kk))
    if "① 한 줄 핵심 결론" not in r["html"] or "② 카드 연결해서 풀어 말하기" not in r["html"] or "③ 마무리 조언 한마디" not in r["html"]:
        bad.append(("html", r["html"][:120]))
    if "분위기" not in r["html"] or "핵심 포인트" not in r["html"] or "주의점" not in r["html"]:
        bad.append(("chips html", r["html"][:120]))
checks.append(("매트릭스 90개 대본 모두 3단 규칙·조사·문체·금지 문구를 통과한다", len(rows) == 90 and bad == [], bad[:6]))

# 정·역방향 차이가 문장에 드러나는지 (3장 기준)
dir_rows = [r for r in rows if r["spread"] == 3 and r["qi"] == 0]
up_rows = [r for r in dir_rows if r["mode"] == 0]
rev_rows = [r for r in dir_rows if r["mode"] == 1]
checks.append(("3장 모두 역방향이면 역방향임을 분명히 말하고 정방향 대본과 내용이 다르다",
               all("역방향" in r["story"] for r in rev_rows) and all(r["story"] != u["story"] for r, u in zip(rev_rows, up_rows)), None))

# ── 14. 코드 구조·문구 정적 점검 ────────────────────────────────────────
for s in ["id=\"beginnerScriptPanel\"", "id=\"beginnerScriptBody\"", "🗣️ 초보 상담사용 바로 말하기 종합 해석",
          "상담사·관리자 전용", "카드를 뽑으면 바로 말할 수 있는 종합 대본이 여기에 정리됩니다",
          "📋 말하기 대본 복사", "💬 채팅 입력창에 넣기", "① 한 줄 핵심 결론", "② 카드 연결해서 풀어 말하기", "③ 마무리 조언 한마디",
          "지금 카드 전체 흐름을 한마디로 말씀드리면, ", "그래서 당장은 ",
          "buildBeginnerSpeakingScript", "renderBeginnerScript", "copyBeginnerScript", "fillChatWithBeginnerScript",
          "분위기", "핵심 포인트", "주의점", "상담사·관리자 전용"]:
    checks.append(("앱 코드에 '" + s[:30] + "' 문구·함수가 들어 있다", s in html, None))
checks.append(("renderOverallReading이 초보 말하기 패널을 함께 갱신한다",
               html.find("this.renderBeginnerScript();", html.find("renderOverallReading() {")) > 0
               and html.find("this.renderBeginnerScript();", html.find("renderOverallReading() {")) < html.find("this.renderBeginnerScript();", html.find("renderOverallReading() {")) + 120, None))
rb = html.find("renderBeginnerScript() {")
checks.append(("renderBeginnerScript는 내담자 화면(isClientUser)을 먼저 막아 숨긴다",
               rb > 0 and html.find("if (this.isClientUser())", rb) > 0
               and html.find("if (this.isClientUser())", rb) < html.find("const script = this.buildBeginnerSpeakingScript();", rb), None))
checks.append(("초보 말하기 패널은 기존 종합 해석 패널과 별도 id·영역으로 들어 있다",
               'id="overallReadingPanel"' in html and 'id="beginnerScriptPanel"' in html
               and html.find('id="beginnerScriptPanel"') > html.find('id="overallReadingPanel"'), None))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
