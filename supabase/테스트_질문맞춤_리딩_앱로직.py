# -*- coding: utf-8 -*-
# 고정 질문 맞춤 카드 리딩(상담사·관리자 화면 전용) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_질문맞춤_리딩_앱로직.py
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

SCENARIOS = {
    "내담자 화면: 카드를 다 뽑고 질문이 있어도 리딩 패널은 항상 숨김": r"""
reset();
setupRoom('client');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
app.renderBoard();
var hiddenAfterRender = readingHidden();
var htmlAfterRender = readingHtml();
app.selectReadingQuestion(Q_L);
globalThis.__res = {
  role: app.isClientUser(),
  hiddenAfterRender: hiddenAfterRender,
  htmlAfterRender: htmlAfterRender,
  hiddenAfterSelect: readingHidden(),
  htmlAfterSelect: readingHtml()
};
""",
    "상담사 화면: 질문이 아직 없으면 기존 요약과 안내 한 줄": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [{ sender: '상담사', senderRole: 'counselor', msgType: 'chat', text: '안녕하세요', time: '10:00' }];
app.renderChat();
globalThis.__res = {
  hidden: readingHidden(),
  html: readingHtml()
};
""",
    "상담사 화면: 카드가 아직 다 안 뽑히면 숨김": r"""
reset();
setupRoom('counselor');
app.spreadCount = 3;
app.drawnCards = [Object.assign({}, DECK_MAP_BY_ID.get('maj-0'), { isReversed: false })];
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "상담사 화면: 연애 질문이 있으면 질문 인용·주제·카드별 리딩·질문 답변": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
globalThis.__res = {
  hidden: readingHidden(),
  html: readingHtml()
};
""",
    "상담사 화면: 이직 질문이면 직장·이직 주제와 긍정 결정형 답변이 나온다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [workQ()];
app.renderChat();
globalThis.__res = {
  hidden: readingHidden(),
  html: readingHtml(),
  topic: app.detectReadingTopic('지금 회사에서 이직하는 게 좋을까요?').label,
  qtype: app.detectReadingQuestionType('지금 회사에서 이직하는 게 좋을까요?')
};
""",
    "결정형-긍정: 모두 정방향이면 긍정 배지와 결과 카드 이름·뜻이 답에 들어간다": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-19', false], ['maj-17', false], ['maj-21', false]]);
app.state.chats['room-1'] = [askQ('이번 시험에 합격할 수 있을까요?', Q_W)];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "결정형-조건부(끝 역방향): 정방향이 많아도 미래 카드가 역방향이면 조건부 가능": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-19', false], ['maj-17', false], ['maj-18', true]]);
app.state.chats['room-1'] = [workQ()];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "결정형-조건부(끝 정방향·역방향 다수): 끝은 정방향이나 역방향이 많으면 조건부 가능": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-18', true], ['maj-15', true], ['maj-19', false]]);
app.state.chats['room-1'] = [workQ()];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "결정형-신중보류: 역방향이 많고 끝도 역방향이면 신중·보류": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-18', true], ['maj-15', true], ['maj-16', true]]);
app.state.chats['room-1'] = [askQ('그 사람과 재회할 수 있을까요?', Q_W)];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "카드별 설명 중복 없음: 정방향 3장이어도 같은 조언 문장이 반복되지 않는다": r"""
reset();
setupRoom('counselor');
drawCustom([['maj-19', false], ['maj-17', false], ['maj-21', false]]);
app.state.chats['room-1'] = [workQ()];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "1장 스프레드: 핵심 메시지 카드 하나로 결정형 답과 마무리 조언이 나온다": r"""
reset();
setupRoom('counselor');
drawCustom([['min-cups-01', true]]);
app.state.chats['room-1'] = [askQ('그 사람이 다시 올까요?', Q_W)];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "질문 2개: 1번 기본 선택, 2번을 누르면 리딩이 즉시 바뀐다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ(), workQ()];
app.renderChat();
var first = { hidden: readingHidden(), html: readingHtml() };
app.selectReadingQuestion(Q_W);
var second = { html: readingHtml() };
app.selectReadingQuestion(Q_L);
var back = { html: readingHtml() };
globalThis.__res = { first: first, second: second, back: back };
""",
    "질문 2개: 1번 질문을 지우면 다음 질문 리딩으로 즉시 바뀐다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ(), workQ()];
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(app.state.chats['room-1']));
app.renderChat();
var beforeHtml = readingHtml();
fake.rpcResult = { data: { ok: true, removed: 1 }, error: null };
globalThis.__done = false;
app.deletePinnedQuestion(Q_L).then(function () {
  globalThis.__res = {
    beforeHtml: beforeHtml,
    hidden: readingHidden(),
    html: readingHtml(),
    pinnedHtml: el('pinnedQuestionList').innerHTML
  };
  globalThis.__done = true;
});
""",
    "질문이 모두 지워지면 안내 한 줄 상태로 돌아간다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [loveQ()];
localStorage.setItem('arcana_room_chat_sync_v1_room-1', JSON.stringify(app.state.chats['room-1']));
app.renderChat();
var beforeHtml = readingHtml();
fake.rpcResult = { data: { ok: true, removed: 1 }, error: null };
globalThis.__done = false;
app.deletePinnedQuestion(Q_L).then(function () {
  globalThis.__res = { beforeHtml: beforeHtml, hidden: readingHidden(), html: readingHtml() };
  globalThis.__done = true;
});
""",
    "실시간 연동: 카드가 다 뽑힌 뒤 새 질문이 들어오면 updatePinnedQuestion만으로 리딩이 바뀐다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [];
app.renderChat();
var beforeHtml = readingHtml();
app.state.chats['room-1'].push(workQ());
app.updatePinnedQuestion();
var afterHtml = readingHtml();
app.state.chats['room-1'].push(loveQ());
app.updatePinnedQuestion();
var afterSecond = readingHtml();
app.selectReadingQuestion(Q_L);
var switched = readingHtml();
globalThis.__res = { beforeHtml: beforeHtml, afterHtml: afterHtml, afterSecond: afterSecond, switched: switched };
""",
    "5장 스프레드: 다섯 자리와 조언 카드 기반 마무리 조언이 질문에 맞춰 나온다": r"""
reset();
setupRoom('counselor');
drawFive();
app.state.chats['room-1'] = [loveQ()];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "질문 문장의 HTML은 그대로 실행되지 않고 글자로만 표시된다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [{ id: Q_L, sender: '내담자', senderRole: 'client', msgType: 'question', text: '그 사람 마음이 <img src=x onerror=alert(1)> 일까요?', time: '10:01' }];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""",
    "질문 주제 판별: 한국어 키워드별 주제": r"""
var samples = {
  love: '그 사람은 지금 나를 어떻게 생각하고 있을까요?',
  love2: '그 사람 속마음이 뭔가요?',
  work: '지금 회사에서 이직하는 게 좋을까요?',
  work2: '이직해도 될까요?',
  money: '올해 사업 투자를 늘려도 될까요?',
  study: '이번 시험에 합격할 수 있을까요?',
  relation: '친구와의 갈등을 어떻게 풀면 좋을까요?',
  choice: '두 가지 중 어떤 길을 고를까요?',
  health: '요즘 몸이 아프고 컨디션이 안 좋은데 회복될까요?',
  general: '앞으로의 흐름이 궁금합니다'
};
var out = {};
for (var k in samples) out[k] = app.detectReadingTopic(samples[k]).label;
globalThis.__res = { topics: out };
""",
    "질문 유형 판별: 가부·결정형과 속마음·흐름·방법형": r"""
var samples = {
  work_dec: '지금 회사에서 이직하는 게 좋을까요?',
  short_dec: '이직해도 될까요?',
  reunion_dec: '그 사람과 재회할 수 있을까요?',
  study_dec: '이번 시험에 합격할 수 있을까요?',
  health_dec: '요즘 몸이 아프고 컨디션이 안 좋은데 회복될까요?',
  mind_ins: '그 사람 속마음이 뭔가요?',
  how_ins: '그 사람은 지금 나를 어떻게 생각하고 있을까요?',
  how2_ins: '친구와의 갈등을 어떻게 풀면 좋을까요?',
  flow_ins: '앞으로의 흐름이 궁금합니다'
};
var out = {};
for (var k in samples) out[k] = app.detectReadingQuestionType(samples[k]);
globalThis.__res = { types: out };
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
Q_L = '11111111-1111-4111-8111-111111111201'
Q_W = '11111111-1111-4111-8111-111111111202'

# 목적격·접속·인용 조사만 본다. (이/가·은/는은 '있는·막는·뭔가' 같은
# 보통 용언 활용과 겹쳐 오탐이 나므로 문장 틀을 눈으로 직접 확인한다.)
JOSA_BATCHIM = {
    '을': True, '를': False,
    '과': True, '와': False,
    '이라는': True, '라는': False
}

# 예전 키워드 나열 틀에서 반복되던 상투적 연결어.
CLICHE_PATTERNS = [
    '이라는 결', '라는 결', '결을 담', '결이 ', '쪽이에요', '쪽에 가까',
    '자리라서', '자리인데', '자리에서 보면', '자리인 만큼'
]


def plain(html_text):
    t = re.sub(r'<[^>]+>', ' ', html_text or '')
    t = (t.replace('&lt;', '<').replace('&gt;', '>')
          .replace('&quot;', '"').replace('&#39;', "'").replace('&amp;', '&'))
    return re.sub(r'\s+', ' ', t).strip()


def sentences_of(html_text):
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+', plain(html_text)) if len(x.strip()) >= 10]


def duplicate_sentences(html_text):
    seen = {}
    for s in sentences_of(html_text):
        seen[s] = seen.get(s, 0) + 1
    return [s for s, n in seen.items() if n > 1]


def josa_problems(html_text):
    text = plain(html_text)
    bad = []
    for m in re.finditer(r'(.)(이라는|라는|을|를|과|와)(?![가-힣])', text):
        prev, j = m.group(1), m.group(2)
        code = ord(prev)
        if not (0xAC00 <= code <= 0xD7A3):
            continue
        has_batchim = ((code - 0xAC00) % 28) != 0
        if has_batchim != JOSA_BATCHIM[j]:
            bad.append(prev + j)
    return bad


def cliche_problems(html_text):
    text = plain(html_text)
    return [w for w in CLICHE_PATTERNS if w in text]


def stiff_style_problems(html_text):
    text = plain(html_text)
    bad = []
    for word in ['습니다', 'ㅂ니다', '—', '실천 한 줄', '카드 해석']:
        if word in text:
            bad.append(word)
    bad.extend(cliche_problems(html_text))
    return bad


def section(html_text, start_marker, end_marker=None):
    i = html_text.find(start_marker)
    if i < 0:
        return ''
    if end_marker is None:
        return html_text[i:]
    j = html_text.find(end_marker, i)
    return html_text[i:] if j < 0 else html_text[i:j]


def run_scenario(code):
    ctx.eval("globalThis.__done = false; globalThis.__res = null;")
    ctx.eval(code)
    if ctx.eval("globalThis.__done === true || globalThis.__res !== null"):
        ok = True
    else:
        ok = drain()
    return json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None


def all_readings(res_dict, names):
    """지정한 시나리오들의 리딩 HTML을 모은다. (조사·문체 일괄 점검용)"""
    out = []
    for name in names:
        r = res_dict.get(name)
        if isinstance(r, dict) and r.get('html'):
            out.append((name, r['html']))
    return out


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
WORK_ACTIONS_UP = [
    '이번 주 안에 옮길 이유와 남을 이유를 각각 세 줄씩 적어 비교해 보세요.',
    '지금 회사에서 내가 잘하는 일 하나를 골라, 윗사람에게 눈에 띄게 정리해 보고하세요.',
    '관심 있는 자리 하나를 정해 지원 조건과 내가 가진 것을 오늘 맞춰 보세요.'
]
WORK_ACTIONS_REV = [
    '지원하려는 곳의 계약 조건·연봉·상사를 오늘 하나씩 확인해 보세요.',
    '이직을 서두르기 전에 지금 회사에서 불만인 것 세 가지와 해결 가능한지부터 적어 보세요.',
    '면접이나 지원을 미루고 있다면, 오늘 이력서 한 줄이라도 먼저 고쳐 보세요.'
]
STUDY_ACTIONS_UP = [
    '오늘 틀린 문제부터 세 개만 골라 다시 풀어 보세요.',
    '오늘 배운 것 중 기억에 남는 것 하나를 소리 내어 설명해 보세요.',
    '시험 범위를 반으로 나눠, 오늘은 앞쪽 한 토막만 끝내 보세요.'
]
RELATION_ACTIONS_UP = [
    '오늘 그 사람에게 먼저 짧게 안부를 건네 보세요.',
    '서운했던 일이 있다면 그 사람의 입장에서 한 번만 다시 생각해 보고 말을 꺼내 보세요.',
    '오해를 풀고 싶다면, 사실만 담아 짧게 물어보세요.'
]
GENERAL_ACTIONS_UP = [
    '지금 바꿀 수 있는 일 하나를 오늘 정해 시작해 보세요.',
    '머릿속이 복잡하면 오늘 할 일 세 개만 골라 적어 보세요.',
    '잘 풀리는 일 하나에도 작게 감사하며 오늘을 마무리해 보세요.'
]
GENERAL_ACTIONS_REV = [
    '서두르는 일을 하나 멈추고 어긋난 부분을 적어 보세요.',
    '결정을 미루고 있는 일이 있다면, 오늘은 정보만 모아 보세요.',
    '오늘은 나를 탓하기보다 지쳐 있는 곳 하나를 찾아 쉬어 주세요.'
]


def count_hits(text, phrases):
    return sum(1 for p in phrases if p in text)


# ── 1. 내담자 화면에서는 보이지 않는다 ───────────────────────────────────
a = res["내담자 화면: 카드를 다 뽑고 질문이 있어도 리딩 패널은 항상 숨김"]
checks.append(("내담자 화면에서는 카드를 다 뽑고 질문이 있어도 리딩 패널이 숨겨진다",
               bool(a) and a["role"] is True and a["hiddenAfterRender"] is True and a["htmlAfterRender"] == "", a))
checks.append(("내담자 화면에서 질문 선택이 불려도 리딩은 숨김·빈 내용 그대로다",
               bool(a) and a["hiddenAfterSelect"] is True and a["htmlAfterSelect"] == "", a))

# ── 2. 질문이 없을 때: 카드 요약 + 흐름 + 안내 ──────────────────────────
b = res["상담사 화면: 질문이 아직 없으면 기존 요약과 안내 한 줄"]
bh = (b or {}).get("html", "")
bt = plain(bh)
checks.append(("상담사 화면에서 질문이 없으면 리딩 패널이 보인다", bool(b) and b["hidden"] is False, b))
checks.append(("질문이 없으면 카드마다 자리·카드 이름·방향과 일상어 풀이를 보여 준다",
               "「바보」 카드가 과거 자리에 정방향으로 놓였어요." in bt
               and "「연인」 카드가 현재 자리에 역방향으로 놓였어요." in bt
               and "「컵 에이스」 카드가 미래 자리에 정방향으로 놓였어요." in bt
               and "아직 계산이 다 안 서더라도 일단 부딪혀 보자는 가벼운 마음이에요." in bt
               and "한 박자 쉬어 가라는 뜻이에요." in bt
               and "마음이 새로 열리며 좋은 감정이 차오르는 상태예요." in bt, bt[:900]))
checks.append(("질문이 없을 때 전체 흐름도 부드러운 말투로 안내한다",
               "정방향과 역방향이 섞여 있어요. 나아가는 힘은 있지만 한 군데에서 조정이 필요한 흐름이에요." in bh
               and "습니다" not in plain(bh), bh[:900]))
checks.append(("질문이 없으면 '고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다.' 안내가 붙는다",
               bool(b) and "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in bh, b))
checks.append(("질문이 없을 때는 질문 인용 리딩 헤더가 없다",
               bool(b) and "에 대한 리딩</p>" not in bh, b))
checks.append(("질문이 없어도 대시로 키워드를 잇던 옛 문장이 없다",
               bool(b) and " — " not in bh and "의 기운이" not in bh and not cliche_problems(bh), bh[:400]))

# ── 3. 카드를 다 뽑지 않으면 숨김 ────────────────────────────────────────
c = res["상담사 화면: 카드가 아직 다 안 뽑히면 숨김"]
checks.append(("카드가 아직 다 뽑히지 않으면 상담사 화면에서도 리딩 패널이 숨겨진다",
               bool(c) and c["hidden"] is True and c["html"] == "", c))

# ── 4. 연애·속마음 질문 3장: 첫머리 + 카드별 이야기 + 마무리 조언 ─────────
d = res["상담사 화면: 연애 질문이 있으면 질문 인용·주제·카드별 리딩·질문 답변"]
dh = (d or {}).get("html", "")
dtext = plain(dh)
checks.append(("상담사 화면에서 카드를 다 뽑고 질문이 있으면 리딩 패널이 보인다", bool(d) and d["hidden"] is False, d))
checks.append(("선택 질문이 『「질문 내용」에 대한 리딩』으로 상단에 인용된다",
               "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in dh, dh[:300]))
checks.append(("질문 주제가 '연애·속마음·재회'로 판별·표시된다",
               "질문 주제: 연애·속마음·재회" in dh, dh[:300]))
checks.append(("리딩이 '질문에 대한 답 → 카드별 이야기 → 마무리 조언' 순서로 놓인다",
               -1 < dh.find("✦ 질문에 대한 답") < dh.find("✦ 카드별 이야기") < dh.find("✦ 마무리 조언"), dh[:200]))
checks.append(("첫머리가 '지금 딱 결론부터 말씀드리면'으로 결론부터 시원하게 건넨다",
               "지금 딱 결론부터 말씀드리면, 나아가는 힘은 있는데 한 군데가 살짝 걸려 있어요." in dtext
               and "상대가 겉으로 말하지 않는 진짜 속마음을 보면, 현재의 「연인」 카드가 ‘마음은 있는데 괜히 타이밍만 재며 망설이는 상태’예요." in dtext
               and "마지막을 보여 주는 미래의 「컵 에이스」 카드는 정방향이라, ‘마음이 새로 열리며 좋은 감정이 차오르는 상태’ 이런 모습으로 이어져요." in dtext
               and "그 부분만 풀리면 생각보다 가볍게 풀려 나갈 거예요." in dtext, dtext[:600]))
checks.append(("세 자리(과거·현재·미래)가 모두 나오고 카드 이름·방향이 문장 안에 자연스럽게 들어간다",
               ">과거<" in dh and ">현재<" in dh and ">미래<" in dh
               and "먼저 「바보」 카드가 과거 자리에 정방향으로 나왔어요." in dtext
               and "이어서 「연인」 카드가 현재 자리에 역방향으로 놓였어요." in dtext
               and "마지막으로 「컵 에이스」 카드가 미래 자리에 정방향으로 나타났어요." in dtext, dtext[:900]))
checks.append(("카드별 이야기가 질문 주제의 눈(자리 맥락)으로 이어진다",
               "돌아보면, 두 사람이 쌓아 온 감정의 바탕에는 바로 이런 바탕이 깔려 있었어요." in dtext
               and "지금 상대의 속마음과 관계의 온도를 보면, 바로 이런 부분이 걸려서 한 박자 늦게 움직이고 있어요." in dtext
               and "앞으로 두 사람 사이에 흘러갈 마음의 방향은 바로 이런 방향으로 열릴 가능성이 커요." in dtext, dtext[:1200]))
checks.append(("카드의 실제 정·역방향 뜻이 키워드 나열이 아니라 일상어 문장으로 풀려 나온다",
               "아직 계산이 다 안 서더라도 일단 부딪혀 보자는 가벼운 마음이에요." in dtext
               and "완전히 안 된다는 뜻은 아니고요, 지금은 마음은 있는데 괜히 서로 눈치만 보며 타이밍을 재거나, 온도가 조금 다르게 흘러서 한 박자 쉬어 가라는 뜻이에요." in dtext
               and "마음이 새로 열리며 좋은 감정이 차오르는 상태예요." in dtext, dtext[:1200]))
checks.append(("역방향 카드는 '완전히 안 된다는 뜻은 아니고요 … 한 박자 쉬어 가라는 뜻'으로 풀린다",
               "완전히 안 된다는 뜻은 아니고요" in dtext and "한 박자 쉬어 가라는 뜻이에요." in dtext, dtext[:900]))
checks.append(("질문에 대한 답 배지가 '흐름 해석'으로 붙는다", ">흐름 해석<" in dh, dh[:300]))
checks.append(("마무리가 뽑힌 조언 카드와 연애 주제의 현실적인 실행 조언으로 끝맺는다",
               "마무리 조언" in dh
               and "「컵 에이스」 카드가 말하는 ‘마음이 새로 열리며 좋은 감정이 차오르는 상태’는 결국 오늘의 작은 선택 하나에서 시작되니까요." in dtext
               and count_hits(dtext, LOVE_ACTIONS_UP) == 1
               and "두 사람의 마음이 한 뼘 더 가까워지기를 바랄게요." in dtext,
               section(dh, "✦ 마무리 조언", None)[:400]))
checks.append(("질문 맞춤 리딩에 대시(—)로 키워드를 잇던 딱딱한 문장이 사라졌다",
               " — " not in dh and " — " not in dtext, dh[:400]))
checks.append(("리딩 전체가 부드러운 존댓말(~어요/~예요)이고 '~습니다' 문장이 없다",
               "습니다" not in dtext and "보여 줍니다" not in dtext
               and ("어요" in dtext and "예요" in dtext and "거예요" in dtext and "보여" in dtext), dtext[:400]))
checks.append(("질문이 1개면 질문 선택 버튼이 없다", "overallReadingQuestionTabs" not in dh, dh[:200]))
checks.append(("다른 주제(직장·금전 등) 문구가 섞이지 않는다",
               "직장·이직·취업" not in dh and "금전·사업" not in dh, dh[:200]))
checks.append(("질문 리딩 본문에 같은 문장이 두 번 반복되지 않는다",
               len(duplicate_sentences(dh)) == 0, duplicate_sentences(dh)[:5]))
checks.append(("질문 리딩 본문에 조사가 어긋난 자리가 없다",
               len(josa_problems(dh)) == 0, josa_problems(dh)[:8]))
checks.append(("질문 리딩 본문에 예전 상투적 연결어(이라는 결·쪽이에요·자리라서 등)가 없다",
               len(cliche_problems(dh)) == 0, cliche_problems(dh)))

# ── 5. 이직 질문: 결정형 + 직장 주제 ─────────────────────────────────────
e = res["상담사 화면: 이직 질문이면 직장·이직 주제와 긍정 결정형 답변이 나온다"]
eh = (e or {}).get("html", "")
etext = plain(eh)
checks.append(("이직 질문은 '직장·이직·취업' 주제와 결정형 질문으로 판별된다",
               bool(e) and e["topic"] == "직장·이직·취업" and e["qtype"] == "decision"
               and "질문 주제: 직장·이직·취업" in eh, e))
checks.append(("직장 질문의 카드별 이야기에 직장 눈과 카드의 일상어 풀이가 함께 나온다",
               "돌아보면, 지금 자리까지 쌓아 온 경력과 지난 업무 흐름에는 바로 이런 바탕이 깔려 있었어요." in etext
               and "아직 계산이 다 안 서더라도 일단 부딪혀 보자는 가벼운 마음이에요." in etext, etext[:900]))
checks.append(("결정형 긍정 답변은 결론부터 말하고 질문의 진짜 궁금증(이직)과 마지막 카드로 근거를 댄다",
               ">긍정<" in eh
               and "지금 딱 결론부터 말씀드리면, 해볼 만해요. 지금 자리를 옮기는 게 좋을지, 옮긴다면 어디가 좋을지에 대한 답은 긍정적인 방향으로 열려 있어요." in etext
               and "미래에 나온 「컵 에이스」 카드가 정방향으로 힘을 실어 주고, 카드 3장 중 2장이 정방향이라 흐름이 앞으로 잘 열려 있거든요." in etext
               and "그 카드가 말하는 건 바로 ‘마음이 새로 열리며 좋은 감정이 차오르는 상태’예요." in etext, etext[:700]))
checks.append(("직장 질문의 마무리 조언은 직장 주제의 구체적인 실행 행동이다",
               count_hits(etext, WORK_ACTIONS_UP) == 1
               and "일하는 자리에서 내담자님의 실력이 제대로 빛나기를 바랄게요." in etext, etext[-400:]))
checks.append(("연애 주제 문구는 함께 나오지 않는다",
               "연애·속마음·재회" not in eh and "두 사람이 쌓아 온" not in etext, eh[:300]))
checks.append(("이직 질문 리딩에도 조사 오류·문장 반복·상투적 연결어가 없다",
               len(josa_problems(eh)) == 0 and len(duplicate_sentences(eh)) == 0 and len(cliche_problems(eh)) == 0,
               [josa_problems(eh)[:5], duplicate_sentences(eh)[:3], cliche_problems(eh)]))

# ── 6. 결정형 세 갈래 ───────────────────────────────────────────────────
g1 = res["결정형-긍정: 모두 정방향이면 긍정 배지와 결과 카드 이름·뜻이 답에 들어간다"]
g1h = (g1 or {}).get("html", "")
g1t = plain(g1h)
checks.append(("모두 정방향이고 끝 카드도 정방향이면 '긍정'으로 답한다",
               ">긍정<" in g1h
               and "카드 3장이 모두 정방향이라 흐름이 한 방향으로 곧게 뻗어 있거든요." in g1t
               and "미래에 나온 「세계」 카드가 정방향으로 힘을 실어 주고" in g1t
               and "이번 시험에 합격할 수 있을지, 성적이 오를지에 대한 답은 긍정적인 방향으로 열려 있어요." in g1t, g1t[:600]))
checks.append(("긍정 답변 뒤 카드별 이야기에 실제 뽑힌 「태양」의 일상어 풀이가 나온다",
               "가려진 것 없이 환하게 드러나서, 누가 봐도 밝고 좋은 결과가 나오는 상태예요." in g1t, g1t[:900]))
checks.append(("3장 스프레드의 마무리 조언은 시험 주제 실행 행동을 건넨다",
               count_hits(g1t, STUDY_ACTIONS_UP) == 1
               and "그동안 공부한 만큼 좋은 결과가 따라오기를 바랄게요." in g1t, g1t[-300:]))

g2 = res["결정형-조건부(끝 역방향): 정방향이 많아도 미래 카드가 역방향이면 조건부 가능"]
g2t = plain((g2 or {}).get("html", ""))
checks.append(("정방향이 2장이어도 미래 카드가 역방향이면 '조건부 가능'으로 답한다",
               ">조건부 가능<" in (g2 or {}).get("html", "")
               and "지금 딱 결론부터 말씀드리면, 가능성은 열려 있어요. 다만 마지막 고비가 하나 남아 있어요." in g2t
               and "미래에 나온 「달」 카드가 역방향이라, 바로 ‘오해와 불안의 안개가 걷히기 시작하는 상태’예요." in g2t, g2t[:600]))

g3 = res["결정형-조건부(끝 정방향·역방향 다수): 끝은 정방향이나 역방향이 많으면 조건부 가능"]
g3t = plain((g3 or {}).get("html", ""))
checks.append(("끝 카드는 정방향이어도 역방향이 많으면 '조건부 가능'으로 답한다",
               ">조건부 가능<" in (g3 or {}).get("html", "")
               and "지금 딱 결론부터 말씀드리면, 가능성은 열려 있어요. 다만 걸리는 부분이 하나 있어요." in g3t
               and "미래의 「태양」 카드는 정방향이라 끝은 밝게 열려 있는데, 「달」 카드가 역방향으로 나와서 흐름을 한 번 끊어 줘요." in g3t, g3t[:600]))

g4 = res["결정형-신중보류: 역방향이 많고 끝도 역방향이면 신중·보류"]
g4h = (g4 or {}).get("html", "")
g4t = plain(g4h)
checks.append(("역방향이 많고 끝 카드도 역방향이면 '신중·보류'로 답한다",
               ">신중·보류<" in g4h
               and "지금 딱 결론부터 말씀드리면, 서두르지 않는 게 좋아요." in g4t
               and "카드 3장이 모두 뒤집혀 있거든요." in g4t
               and "오늘은 답을 정하기보다 마음을 가라앉히고 상황을 한 번 더 살펴보세요." in g4t, g4t[:600]))
checks.append(("신중·보류 답변도 마지막 카드 이름과 일상어 풀이로 근거를 댄다",
               "미래에 나온 「탑」 카드까지 역방향이고" in g4t
               and "그 카드가 말하는 건 바로 ‘큰 충격을 피하려고 이미 흔들리는 것을 억지로 붙잡는 상태’예요." in g4t, g4t[:600]))
checks.append(("재회 질문은 연애 주제로 판별되고 진짜 궁금증(다시 이어질지)을 짚는다",
               "질문 주제: 연애·속마음·재회" in g4h
               and "두 사람이 다시 이어질 수 있을지, 상대 마음이 지금 어디에 있는지에 대한 답은 아직 신중하게 볼 필요가 있어요." in g4t, g4t[:400]))
checks.append(("재회 질문의 마무리 조언은 연애 역방향 실행 행동이다",
               count_hits(g4t, LOVE_ACTIONS_REV) == 1
               and "「탑」 카드가 ‘큰 충격을 피하려고 이미 흔들리는 것을 억지로 붙잡는 상태’를 가리키고 있으니, 그 부분부터 차분히 풀어 가면 좋겠어요." in g4t, g4t[-400:]))

# ── 7. 카드마다 다른 문장 (반복 없음) ─────────────────────────────────────
g5 = res["카드별 설명 중복 없음: 정방향 3장이어도 같은 조언 문장이 반복되지 않는다"]
g5h = (g5 or {}).get("html", "")
g5t = plain(g5h)
checks.append(("정방향 3장이어도 카드마다 문장과 조언이 반복되지 않는다",
               bool(g5) and len(duplicate_sentences(g5h)) == 0
               and count_hits(g5t, WORK_ACTIONS_UP) == 1, duplicate_sentences(g5h)[:5]))
checks.append(("세 카드가 각각 다른 일상어 풀이와 자리 맺음말로 풀린다",
               "가려진 것 없이 환하게 드러나서, 누가 봐도 밝고 좋은 결과가 나오는 상태예요." in g5t
               and "어둡고 힘든 시간을 지나고 나서도 다시 떠오르는 맑은 희망이에요." in g5t
               and "오래 준비해 온 일이 원만하게 매듭지어지고, 하나로 잘 어우러지는 완성의 상태예요." in g5t
               and "현재 직장에서의 처지와 일의 분위기를 보면, 바로 이런 느낌이 또렷하게 드러나요." in g5t, g5t[:1000]))

# ── 8. 한 장 스프레드 ────────────────────────────────────────────────────
g6 = res["1장 스프레드: 핵심 메시지 카드 하나로 결정형 답과 마무리 조언이 나온다"]
g6h = (g6 or {}).get("html", "")
g6t = plain(g6h)
checks.append(("1장 스프레드는 핵심 메시지 카드의 방향으로 신중·보류 답을 만든다",
               ">신중·보류<" in g6h
               and "핵심 메시지에 나온 「컵 에이스」 카드가 역방향이라, 이 한 장이 지금 흐름을 그대로 보여 주고 있거든요." in g6t
               and "그 카드가 말하는 건 바로 ‘마음을 닫아 두고 감정을 제대로 표현하지 못하는 상태’예요." in g6t, g6t[:600]))
checks.append(("1장 스프레드의 카드 이야기와 마무리 조언이 그 카드의 뜻으로 이어진다",
               "「컵 에이스」 카드가 핵심 메시지 자리에 역방향으로 나왔어요." in g6t
               and "완전히 안 된다는 뜻은 아니고요, 지금은 좋은 감정이 있어도 마음을 닫아 두고 표현하지 못하거나, 지쳐서 감정이 잘 안 움직이는 부분 때문에 한 박자 쉬어 가라는 뜻이에요." in g6t
               and "그래서 상대의 속마음과 두 사람 사이의 앞날에 대한 답은 아직 한 박자 늦어지고 있다고 보면 돼요." in g6t
               and count_hits(g6t, LOVE_ACTIONS_REV) == 1, g6t[:900]))

# ── 9. 질문 선택·삭제·실시간 연동 ────────────────────────────────────────
f = res["질문 2개: 1번 기본 선택, 2번을 누르면 리딩이 즉시 바뀐다"]
fh = ((f or {}).get("first") or {}).get("html", "")
sh = (f or {}).get("second", {}).get("html", "")
bh2 = (f or {}).get("back", {}).get("html", "")
checks.append(("질문이 2개면 1번·2번 선택 버튼이 그려진다",
               "overallReadingQuestionTabs" in fh and ">1번</button>" in fh and ">2번</button>" in fh
               and 'onclick="app.selectReadingQuestion(\'' + Q_L + '\')"' in fh
               and 'onclick="app.selectReadingQuestion(\'' + Q_W + '\')"' in fh, fh[:600]))
checks.append(("기본은 맨 앞(1번) 질문으로 선택되어 연애 리딩이 나온다",
               "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in fh
               and "질문 주제: 연애·속마음·재회" in fh
               and 'data-reading-question="1" aria-pressed="true"' in fh, fh[:500]))
checks.append(("2번 질문을 선택하면 직장·이직 리딩으로 즉시 바뀐다",
               "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in sh
               and "질문 주제: 직장·이직·취업" in sh
               and ">긍정<" in sh
               and 'data-reading-question="2" aria-pressed="true"' in sh
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" not in sh, sh[:500]))
checks.append(("다시 1번 질문을 선택하면 연애 리딩으로 돌아온다",
               "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in bh2
               and "질문 주제: 연애·속마음·재회" in bh2, bh2[:400]))
checks.append(("질문을 바꿔도 조사·문장 반복 문제가 없다",
               len(josa_problems(sh)) == 0 and len(duplicate_sentences(sh)) == 0
               and len(josa_problems(fh)) == 0 and len(duplicate_sentences(fh)) == 0,
               [josa_problems(sh)[:5], duplicate_sentences(sh)[:3]]))

g = res["질문 2개: 1번 질문을 지우면 다음 질문 리딩으로 즉시 바뀐다"]
gh = (g or {}).get("html", "")
checks.append(("지우기 전에는 1번 연애 질문 리딩이 보인다",
               bool(g) and "질문 주제: 연애·속마음·재회" in g["beforeHtml"], (g or {}).get("beforeHtml", "")[:300]))
checks.append(("1번 질문을 지우면 남은 다음 질문(2번)의 직장·이직 리딩으로 즉시 바뀐다",
               bool(g) and g["hidden"] is False
               and "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in gh
               and "질문 주제: 직장·이직·취업" in gh
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" not in gh, g))
checks.append(("질문이 하나 남았으므로 선택 버튼은 사라진다",
               bool(g) and "overallReadingQuestionTabs" not in gh, gh[:300]))
checks.append(("고정 패널에서도 1번 질문이 빠진다",
               bool(g) and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" not in g["pinnedHtml"]
               and "지금 회사에서 이직하는 게 좋을까요?" in g["pinnedHtml"], (g or {}).get("pinnedHtml", "")))

h = res["질문이 모두 지워지면 안내 한 줄 상태로 돌아간다"]
hh = (h or {}).get("html", "")
checks.append(("질문이 모두 지워지면 질문 리딩이 사라지고 안내 한 줄 상태로 돌아간다",
               bool(h) and "질문 주제:" not in hh and "에 대한 리딩</p>" not in hh
               and "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in hh
               and h["hidden"] is False, h))

i2 = res["실시간 연동: 카드가 다 뽑힌 뒤 새 질문이 들어오면 updatePinnedQuestion만으로 리딩이 바뀐다"]
checks.append(("질문이 없을 때는 안내 한 줄 상태다",
               bool(i2) and "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in i2["beforeHtml"], i2))
checks.append(("질문이 새로 추가되면 updatePinnedQuestion만으로 직장 리딩이 바로 뜬다",
               bool(i2) and "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in i2["afterHtml"]
               and "질문 주제: 직장·이직·취업" in i2["afterHtml"]
               and ">긍정<" in i2["afterHtml"], (i2 or {}).get("afterHtml", "")[:400]))
checks.append(("질문이 더 추가되면 선택 버튼(1번·2번)이 바로 생긴다",
               bool(i2) and "overallReadingQuestionTabs" in i2["afterSecond"]
               and "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in i2["afterSecond"]
               and 'onclick="app.selectReadingQuestion(\'' + Q_W + '\')"' in i2["afterSecond"], (i2 or {}).get("afterSecond", "")[:500]))
checks.append(("새로 붙은 2번 질문을 선택하면 연애 리딩으로 바로 바뀐다",
               bool(i2) and "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in i2["switched"]
               and "질문 주제: 연애·속마음·재회" in i2["switched"], (i2 or {}).get("switched", "")[:400]))

# ── 10. 다섯 장 스프레드 ────────────────────────────────────────────────
j = res["5장 스프레드: 다섯 자리와 조언 카드 기반 마무리 조언이 질문에 맞춰 나온다"]
jh = (j or {}).get("html", "")
jt = plain(jh)
checks.append(("5장 스프레드의 다섯 자리(현재 상황·장애물·조언·주변 환경·결과)가 모두 나온다",
               bool(j) and ">현재 상황<" in jh and ">장애물<" in jh and ">조언<" in jh
               and ">주변 환경<" in jh and ">결과<" in jh, jh[:600]))
checks.append(("5장 스프레드에서도 질문 주제의 눈과 자리 맥락이 문장으로 이어진다",
               "지금 두 사람이 마주한 상황과 관계의 온도는 바로 이런 모습이라고 보면 돼요." in jt
               and "두 사람 사이를 막는 오해와 타이밍의 걸림돌이 자리하고 있는데, 알고 보면 이런 바탕이 오히려 나를 밀어 주고 있어요." in jt
               and "질문 주제: 연애·속마음·재회 · 오각 스프레드" in jh, jt[:900]))
checks.append(("5장 스프레드의 조언 자리는 '조언의 핵심은 …' 문장으로 풀린다",
               "그래서 지금 드리는 조언의 핵심은 마음을 전하고 관계를 풀어 갈 태도예요. 서두르지 말고 바로 이런 부분부터 정리해 보세요." in jt
               and "그렇게 이어 가면 「세계」 카드가 결과 자리에 정방향으로 놓였어요." in jt, jt[:1200]))
checks.append(("5장 스프레드의 마무리 조언은 조언 자리 카드(연인 역방향)의 뜻과 연애 주제 행동으로 나온다",
               "「연인」 카드가 ‘마음은 있는데 괜히 타이밍만 재며 망설이는 상태’를 가리키고 있으니, 그 부분부터 차분히 풀어 가면 좋겠어요." in jt
               and count_hits(jt, LOVE_ACTIONS_REV) == 1, jt[-400:]))
checks.append(("5장 스프레드에서도 같은 문장이 두 번 반복되지 않고 조사가 어긋나지 않는다",
               len(duplicate_sentences(jh)) == 0 and len(josa_problems(jh)) == 0,
               [duplicate_sentences(jh)[:3], josa_problems(jh)[:5]]))

# ── 11. HTML 이스케이프 ─────────────────────────────────────────────────
k = res["질문 문장의 HTML은 그대로 실행되지 않고 글자로만 표시된다"]
kh = (k or {}).get("html", "")
checks.append(("질문 속 태그는 이스케이프되어 글자로만 보인다",
               bool(k) and "&lt;img src=x onerror=alert(1)&gt;" in kh
               and "<img src=x" not in kh, kh[:400]))

# ── 12. 주제·유형 판별 (그대로 유지) ────────────────────────────────────
l = res["질문 주제 판별: 한국어 키워드별 주제"]
lt = (l or {}).get("topics", {})
checks.append(("연애 질문 → 연애·속마음·재회", lt.get("love") == "연애·속마음·재회" and lt.get("love2") == "연애·속마음·재회", lt))
checks.append(("이직 질문 → 직장·이직·취업 (짧은 '이직해도 될까요?' 포함)", lt.get("work") == "직장·이직·취업" and lt.get("work2") == "직장·이직·취업", lt))
checks.append(("사업 투자 질문 → 금전·사업", lt.get("money") == "금전·사업", lt))
checks.append(("시험 질문 → 학업·시험", lt.get("study") == "학업·시험", lt))
checks.append(("친구 갈등 질문 → 대인관계", lt.get("relation") == "대인관계", lt))
checks.append(("두 길 선택 질문 → 선택·결정", lt.get("choice") == "선택·결정", lt))
checks.append(("몸·컨디션 질문 → 건강", lt.get("health") == "건강", lt))
checks.append(("키워드가 없는 질문 → 일반 흐름", lt.get("general") == "일반 흐름", lt))

m = res["질문 유형 판별: 가부·결정형과 속마음·흐름·방법형"]
mt = (m or {}).get("types", {})
checks.append(("될까·할까·좋을까·합격·재회 같은 가부 질문은 결정형으로 가른다",
               mt.get("work_dec") == "decision" and mt.get("short_dec") == "decision"
               and mt.get("reunion_dec") == "decision" and mt.get("study_dec") == "decision"
               and mt.get("health_dec") == "decision", mt))
checks.append(("속마음·어떻게·흐름 질문은 흐름 해석형으로 가른다",
               mt.get("mind_ins") == "insight" and mt.get("how_ins") == "insight"
               and mt.get("how2_ins") == "insight" and mt.get("flow_ins") == "insight", mt))

# ── 13. 추가 시나리오: 마이너 아르카나·흐름 해석 갈래 ─────────────────────
minor = run_scenario(r"""
reset();
setupRoom('counselor');
drawCustom([['min-swords-05', true], ['min-pentacles-10', false], ['min-wands-02', true], ['min-cups-13', false], ['min-swords-12', true]]);
app.state.chats['room-1'] = [askQ('앞으로의 흐름이 궁금합니다', Q_W)];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""")
mh = (minor or {}).get('html', '')
mt2 = plain(mh)
checks.append(("마이너 아르카나도 수트×숫자·코트별 일상어 정·역 풀이로 풀린다",
               "완전히 안 된다는 뜻은 아니고요, 이건 다툼이 조금씩 마무리되고 화해할 실마리가 보이는 신호예요." in mt2
               and "오랜 노력으로 한 가정과 재산이 단단하게 자리 잡고 다음 세대까지 이어지는 넉넉한 상태예요." in mt2
               and "완전히 안 된다는 뜻은 아니고요, 지금은 어느 쪽이 괜찮을지 고민만 하다가 결정을 못 내리고 서 있는 부분 때문에 한 박자 쉬어 가라는 뜻이에요." in mt2, mt2[:1200]))
checks.append(("일반 흐름 질문은 진짜 궁금증(앞으로의 흐름)을 짚어 현재 상황·결과 카드로 답한다",
               "지금 딱 결론부터 말씀드리면, 겉으로 보이는 것과 속내가 조금 다르게 흐르고 있어요." in mt2
               and "앞으로의 흐름과 지금 해야 할 일을 보면, 현재 상황의 「소드 5」 카드가 ‘다툼이 마무리되고 화해할 실마리가 보이는 상태’예요." in mt2
               and "마지막을 보여 주는 결과의 「소드 기사」 카드는 역방향이라, ‘성급한 말과 행동으로 일을 그르치기 쉬운 상태’ 이런 부분이 걸려 있어요." in mt2, mt2[:700]))
checks.append(("마이너 아르카나 5장에서도 카드 이름·자리·방향이 문장으로 이어지고 조사 오류가 없다",
               "「소드 5」 카드가 현재 상황 자리에 역방향으로 나왔어요." in mt2
               and "「펜타클 10」 카드가 장애물 자리에 정방향으로 놓였어요." in mt2
               and "「소드 기사」 카드가 결과 자리에 역방향으로 놓였어요." in mt2
               and len(josa_problems(mh)) == 0 and len(duplicate_sentences(mh)) == 0,
               [josa_problems(mh)[:5], duplicate_sentences(mh)[:3]]))
checks.append(("마이너 아르카나 5장의 마무리 조언은 일반 주제 실행 행동이다",
               count_hits(mt2, GENERAL_ACTIONS_REV) == 1
               and "내담자님의 앞날에 좋은 흐름이 이어지기를 바랄게요." in mt2, mt2[-300:]))

rev3 = run_scenario(r"""
reset();
setupRoom('counselor');
drawCustom([['maj-18', true], ['maj-15', true], ['maj-19', true]]);
app.state.chats['room-1'] = [askQ('그 사람 속마음이 뭔가요?', Q_W)];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""")
rh = (rev3 or {}).get('html', '')
rt = plain(rh)
checks.append(("역방향이 많은 속마음 질문은 '겉과 속이 다르게 흐른다'는 첫머리로 답한다",
               "지금 딱 결론부터 말씀드리면, 겉으로 보이는 것과 속내가 조금 다르게 흐르고 있어요." in rt
               and "상대가 겉으로 말하지 않는 진짜 속마음을 보면, 현재의 「악마」 카드가 ‘나를 묶던 집착에서 한 발짝 벗어나는 상태’예요." in rt
               and "그래서 지금은 답을 재촉하기보다 마음을 먼저 들여다보는 편이 좋겠어요." in rt, rt[:600]))
checks.append(("역방향 카드는 완전히 안 된다는 뜻이 아니라 한 박자 쉬어 가라는 신호로 풀린다",
               "완전히 안 된다는 뜻은 아니고요" in rt
               and "한 박자 쉬어 가라는 뜻이에요." in rt
               and "완전히 안 된다는 뜻은 아니고요, 지금은 좋은 흐름인데도 몸과 마음이 잠시 처지거나, 잘될 거라 믿고 지나치게 자신만만해지는 부분 때문에 한 박자 쉬어 가라는 뜻이에요." in rt, rt[:900]))
checks.append(("역방향 세 장에서도 조사 오류·문장 반복이 없다",
               len(josa_problems(rh)) == 0 and len(duplicate_sentences(rh)) == 0,
               [josa_problems(rh)[:5], duplicate_sentences(rh)[:3]]))

up3 = run_scenario(r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [askQ('친구와의 갈등을 어떻게 풀면 좋을까요?', Q_W)];
app.renderChat();
globalThis.__res = { hidden: readingHidden(), html: readingHtml() };
""")
uh = (up3 or {}).get('html', '')
ut = plain(uh)
checks.append(("방법을 묻는 질문은 '그 사람과의 갈등이 풀릴 수 있을지'처럼 진짜 궁금증을 짚어 답한다",
               "지금 딱 결론부터 말씀드리면, 나아가는 힘은 있는데 한 군데가 살짝 걸려 있어요." in ut
               and "그 사람과의 갈등이 풀릴 수 있을지를 보면, 현재의 「연인」 카드가 ‘마음은 있는데 괜히 타이밍만 재며 망설이는 상태’예요." in ut
               and "그 부분만 풀리면 생각보다 가볍게 풀려 나갈 거예요." in ut, ut[:600]))
checks.append(("대인관계 질문의 자리 맥락은 관계의 눈으로 이어진다",
               "돌아보면, 그 사람과 쌓아 온 관계의 바탕에는 바로 이런 바탕이 깔려 있었어요." in ut
               and "지금 그 사람과의 관계 상태와 감정을 보면, 바로 이런 부분이 걸려서 한 박자 늦게 움직이고 있어요." in ut
               and "앞으로 두 사람 사이가 흘러갈 방향은 바로 이런 방향으로 열릴 가능성이 커요." in ut, ut[:900]))
checks.append(("방법 질문의 마무리 조언은 대인관계 주제 행동이다",
               count_hits(ut, RELATION_ACTIONS_UP) == 1
               and "그 사람과의 관계가 한결 편안해지기를 바랄게요." in ut, ut[-300:]))

# ── 14. 질문 주제·궁금증 맞춤 확인 ──────────────────────────────────────
focus = run_scenario(r"""
reset();
setupRoom('counselor');
drawThree();
var qs = [
  ['그 사람이 나에게 연락을 할까요?', '연락'],
  ['올해 사업 투자를 늘려도 될까요?', '투자'],
  ['이번 시험에 합격할 수 있을까요?', '시험'],
  ['그 사람과 재회할 수 있을까요?', '재회']
];
var out = [];
for (var i = 0; i < qs.length; i++) {
  app.state.chats['room-1'] = [askQ(qs[i][0], Q_W)];
  app.renderChat();
  out.push({ label: qs[i][1], topic: app.detectReadingTopic(qs[i][0]).label, text: readingHtml() });
}
globalThis.__res = { items: out };
""")
fi = (focus or {}).get('items', [])
checks.append(("질문마다 주제가 다르게 잡히고 진짜 궁금한 점을 콕 집어 첫머리에 반영한다",
               len(fi) == 4
               and fi[0]['topic'] == '연애·속마음·재회' and '상대가 먼저 연락을 할지, 요즘 움직임이 어떤지' in plain(fi[0]['text'])
               and fi[1]['topic'] == '금전·사업' and '지금 투자해도 될지, 돈을 불릴 시기인지' in plain(fi[1]['text'])
               and fi[2]['topic'] == '학업·시험' and '이번 시험에 합격할 수 있을지, 성적이 오를지' in plain(fi[2]['text'])
               and fi[3]['topic'] == '연애·속마음·재회' and '두 사람이 다시 이어질 수 있을지, 상대 마음이 지금 어디에 있는지' in plain(fi[3]['text']),
               [(x['label'], x['topic'], plain(x['text'])[:160]) for x in fi]))
checks.append(("같은 카드 조합이라도 질문 주제가 다르면 카드별 이야기와 마무리가 달라진다",
               fi[0]['text'] != fi[1]['text'] and fi[1]['text'] != fi[2]['text']
               and '연애·속마음·재회' not in fi[1]['text'] and '금전·사업' not in fi[0]['text'], [fi[0]['text'][:120], fi[1]['text'][:120]]))

# ── 15. 모든 리딩 공통 문체 점검 ────────────────────────────────────────
common = all_readings(res, [
    "상담사 화면: 질문이 아직 없으면 기존 요약과 안내 한 줄",
    "상담사 화면: 연애 질문이 있으면 질문 인용·주제·카드별 리딩·질문 답변",
    "상담사 화면: 이직 질문이면 직장·이직 주제와 긍정 결정형 답변이 나온다",
    "결정형-긍정: 모두 정방향이면 긍정 배지와 결과 카드 이름·뜻이 답에 들어간다",
    "결정형-조건부(끝 역방향): 정방향이 많아도 미래 카드가 역방향이면 조건부 가능",
    "결정형-조건부(끝 정방향·역방향 다수): 끝은 정방향이나 역방향이 많으면 조건부 가능",
    "결정형-신중보류: 역방향이 많고 끝도 역방향이면 신중·보류",
    "카드별 설명 중복 없음: 정방향 3장이어도 같은 조언 문장이 반복되지 않는다",
    "1장 스프레드: 핵심 메시지 카드 하나로 결정형 답과 마무리 조언이 나온다",
    "5장 스프레드: 다섯 자리와 조언 카드 기반 마무리 조언이 질문에 맞춰 나온다",
    "질문 문장의 HTML은 그대로 실행되지 않고 글자로만 표시된다",
])
common += [("추가: 마이너 아르카나 5장", (minor or {}).get('html', '')),
           ("추가: 역방향 3장", (rev3 or {}).get('html', '')),
           ("추가: 방법 질문", (up3 or {}).get('html', ''))]
for item in fi:
    common.append(("추가: 질문 맞춤 " + item['label'], item['text']))

stiff_bad = {}
josa_bad = {}
cliche_bad = {}
for name, html_text in common:
    s = stiff_style_problems(html_text)
    if s:
        stiff_bad[name] = s
    j = josa_problems(html_text)
    if j:
        josa_bad[name] = j
    cl = cliche_problems(html_text)
    if cl:
        cliche_bad[name] = cl
checks.append(("모든 리딩에 대시 연결·'~습니다'·옛 '실천 한 줄' 표현이 없다",
               len(stiff_bad) == 0, stiff_bad))
checks.append(("모든 리딩에 조사(을/를·과/와·이라는/라는) 어긋남이 없다",
               len(josa_bad) == 0, josa_bad))
checks.append(("모든 리딩에 옛 상투적 연결어(이라는 결·쪽이에요·자리라서 등)가 남아 있지 않다",
               len(cliche_bad) == 0, cliche_bad))

# ── 16. 78장 전수 생성 검사 (정·역 × 1·3·5장 × 질문 10종) ────────────────
EXHAUSTIVE = r"""
reset();
var qs = [
  '그 사람은 지금 나를 어떻게 생각하고 있을까요?',
  '그 사람과 재회할 수 있을까요?',
  '그 사람이 나에게 연락을 할까요?',
  '지금 회사에서 이직하는 게 좋을까요?',
  '올해 사업 투자를 늘려도 될까요?',
  '이번 시험에 합격할 수 있을까요?',
  '친구와의 갈등을 어떻게 풀면 좋을까요?',
  '두 가지 중 어떤 길을 고를까요?',
  '요즘 몸이 아프고 컨디션이 안 좋은데 회복될까요?',
  '앞으로의 흐름이 궁금합니다'
];
var posMap = {1:['핵심 메시지'],3:['과거','현재','미래'],5:['현재 상황','장애물','조언','주변 환경','결과']};
function fixedOther(id, rev) { return Object.assign({}, DECK_MAP_BY_ID.get(id), { isReversed: rev }); }
var out = [];
for (var ci = 0; ci < FULL_78_DECK.length; ci++) {
  for (var d = 0; d < 2; d++) {
    var rev = d === 1;
    var card = Object.assign({}, FULL_78_DECK[ci], { isReversed: rev });
    for (var sp = 0; sp < 3; sp++) {
      var spread = sp === 0 ? 1 : (sp === 1 ? 3 : 5);
      var cards;
      if (spread === 1) cards = [card];
      else {
        var pool = [['maj-19', false], ['maj-6', true], ['maj-17', false], ['maj-18', true], ['maj-21', false], ['maj-15', true]].filter(function (x) { return x[0] !== card.id; });
        var ciPos = ci % spread;
        cards = [];
        for (var z = 0; z < spread; z++) cards.push(null);
        cards[ciPos] = card;
        var pi = 0;
        for (var z2 = 0; z2 < spread; z2++) {
          if (cards[z2] === null) { cards[z2] = fixedOther(pool[pi][0], pool[pi][1]); pi++; }
        }
      }
      for (var qi = 0; qi < qs.length; qi++) {
        var q = qs[qi];
        var topic = app.detectReadingTopic(q);
        var positions = posMap[spread];
        var parts = [];
        for (var k = 0; k < cards.length; k++) parts.push(app.buildReadingCardParagraph(cards[k], k, cards.length, positions, topic));
        var sum = app.buildReadingAnswerSummary(cards, spread, q, topic);
        var closing = app.buildReadingClosing(cards, topic, spread, q);
        out.push({ card: card.id, rev: rev, spread: spread, q: qi, text: parts.join(' ') + ' ' + sum.opener + ' ' + closing });
      }
    }
  }
}
globalThis.__res = { items: out };
"""
ex = run_scenario(EXHAUSTIVE)
items = (ex or {}).get('items', [])
ex_card_missing = []
ex_josa = []
ex_dup = []
ex_cliche = []
ex_stiff = []
ex_rev_hint = []
ex_conclusion = []
ex_empty_closing = []
ex_josa_map = {'을': True, '를': False, '과': True, '와': False, '이라는': True, '라는': False}
for it in items:
    t = it['text']
    if '습니다' in t or '—' in t or 'undefined' in t or 'null' in t or 'NaN' in t or '[object' in t:
        ex_stiff.append((it['card'], it['rev'], it['spread'], it['q'], t[:80]))
    for w in CLICHE_PATTERNS:
        if w in t:
            ex_cliche.append((it['card'], it['rev'], it['spread'], it['q'], w))
            break
    for m2 in re.finditer(r'(.)(이라는|라는|을|를|과|와)(?![가-힣])', t):
        prev, j2 = m2.group(1), m2.group(2)
        code = ord(prev)
        if not (0xAC00 <= code <= 0xD7A3):
            continue
        if (((code - 0xAC00) % 28) != 0) != ex_josa_map[j2]:
            ex_josa.append((it['card'], it['rev'], it['spread'], it['q'], prev + j2))
            break
    ss = [x.strip() for x in re.split(r'(?<=[.!?])\s+', t) if len(x.strip()) >= 10]
    seen = {}
    for s2 in ss:
        seen[s2] = seen.get(s2, 0) + 1
    if any(n > 1 for n in seen.values()):
        ex_dup.append((it['card'], it['rev'], it['spread'], it['q'], [s2 for s2, n in seen.items() if n > 1][:1]))
    if it['rev'] and ('한 박자 쉬어' not in t and '완전히 안 된다는 뜻' not in t):
        ex_rev_hint.append((it['card'], it['spread'], it['q']))
    if '지금 딱 결론부터 말씀드리면' not in t:
        ex_conclusion.append((it['card'], it['spread'], it['q']))

# 78장 모두 일상어 풀이가 실제 표에서 나온다 (빈 값·대체 문구 아님)
PLAIN_CHECK = r"""
reset();
var bad = [];
for (var i = 0; i < FULL_78_DECK.length; i++) {
  for (var d = 0; d < 2; d++) {
    var card = Object.assign({}, FULL_78_DECK[i], { isReversed: d === 1 });
    var m = app.readingCardPlainMeaning(card, READING_TOPICS[0]);
    if (!m || !m.short || !m.text || m.short.length < 6 || m.text.length < 15
        || m.text.indexOf('카드에 이런 느낌이 담겨 있어요') !== -1
        || m.text.indexOf('카드의 뜻') !== -1) {
      bad.push(card.id + (d === 1 ? ':rev' : ':up'));
    }
  }
}
var counts = { majors: Object.keys(READING_MAJOR_PLAIN).length, minors: 0 };
for (var s in READING_MINOR_PLAIN) counts.minors += Object.keys(READING_MINOR_PLAIN[s]).length;
globalThis.__res = { bad: bad, counts: counts };
"""
pc = run_scenario(PLAIN_CHECK)
bad_plain = (pc or {}).get('bad', [])
checks.append(("78장×정·역 156가지 일상어 풀이가 모두 실제 표에서 나온다",
               len(bad_plain) == 0 and (pc or {}).get('counts', {}).get('majors') == 22
               and (pc or {}).get('counts', {}).get('minors') == 56,
               [(pc or {}).get('counts'), bad_plain[:5]]))
checks.append(("78장×정·역×1·3·5장×질문 10종 4,680개 리딩이 모두 생성된다",
               len(items) == 4680, len(items)))
checks.append(("전수 리딩에서 조사 어긋남이 하나도 없다",
               len(ex_josa) == 0, ex_josa[:5]))
checks.append(("전수 리딩에서 같은 문장이 두 번 반복되지 않는다",
               len(ex_dup) == 0, ex_dup[:5]))
checks.append(("전수 리딩에서 옛 상투적 연결어(이라는 결·쪽이에요·자리라서 등)가 하나도 없다",
               len(ex_cliche) == 0, ex_cliche[:5]))
checks.append(("전수 리딩에서 '~습니다'·대시·깨진 값(undefined/null/NaN)이 하나도 없다",
               len(ex_stiff) == 0, ex_stiff[:5]))
checks.append(("역방향 카드가 나온 모든 리딩에 '완전히 안 된다는 뜻은 아니고…한 박자 쉬어' 식의 쉬운 설명이 들어간다",
               len(ex_rev_hint) == 0, ex_rev_hint[:5]))
checks.append(("모든 질문 리딩 첫머리가 '지금 딱 결론부터 말씀드리면'으로 시작한다",
               len(ex_conclusion) == 0, ex_conclusion[:5]))


# ── 17. 덱별 고유 해석 기준 (유니버셜·마르세유·본심 카드) ─────────────────
DECK_SCEN = r"""
reset();
setupRoom('counselor');
var out = {};
['universal', 'marseille', 'decameron'].forEach(function (deck) {
  app.applyDeckStyle(deck);
  app.spreadCount = 3;
  app.drawnCards = [['maj-0', false], ['min-swords-05', true], ['min-cups-01', false]].map(function (x) {
    return Object.assign({}, DECK_MAP_BY_ID.get(x[0]), { isReversed: x[1] });
  });
  app.availableDeck = FULL_78_DECK.slice(3);
  app.state.chats['room-1'] = [askQ('그 사람은 지금 나를 어떻게 생각하고 있을까요?', Q_W)];
  app.renderChat();
  app.renderDetailModalOnly(0);
  out[deck] = {
    html: readingHtml(),
    modal: el('detailCardMeaning').textContent,
    keywords: el('detailCardKeywords').textContent,
    reversedModal: app.cardMeaningForDeck(app.drawnCards[1], true)
  };
});
app.applyDeckStyle('universal');
globalThis.__res = out;
"""
DECK_EXHAUSTIVE = r"""
reset();
var qs = [
  '그 사람은 지금 나를 어떻게 생각하고 있을까요?',
  '지금 회사에서 이직하는 게 좋을까요?',
  '이번 시험에 합격할 수 있을까요?',
  '앞으로의 흐름이 궁금합니다'
];
var posMap = {1:['핵심 메시지'],3:['과거','현재','미래'],5:['현재 상황','장애물','조언','주변 환경','결과']};
function fixedOther(id, rev) { return Object.assign({}, DECK_MAP_BY_ID.get(id), { isReversed: rev }); }
var out = {};
['marseille', 'decameron'].forEach(function (deck) {
  app.applyDeckStyle(deck);
  var items = [];
  for (var ci = 0; ci < FULL_78_DECK.length; ci++) {
    for (var d = 0; d < 2; d++) {
      var rev = d === 1;
      var card = Object.assign({}, FULL_78_DECK[ci], { isReversed: rev });
      for (var sp = 0; sp < 3; sp++) {
        var spread = sp === 0 ? 1 : (sp === 1 ? 3 : 5);
        var cards;
        if (spread === 1) cards = [card];
        else {
          var pool = [['maj-19', false], ['maj-6', true], ['maj-17', false], ['maj-18', true], ['maj-21', false], ['maj-15', true]].filter(function (x) { return x[0] !== card.id; });
          var ciPos = ci % spread;
          cards = [];
          for (var z = 0; z < spread; z++) cards.push(null);
          cards[ciPos] = card;
          var pi = 0;
          for (var z2 = 0; z2 < spread; z2++) {
            if (cards[z2] === null) { cards[z2] = fixedOther(pool[pi][0], pool[pi][1]); pi++; }
          }
        }
        for (var qi = 0; qi < qs.length; qi++) {
          var q = qs[qi];
          var topic = app.detectReadingTopic(q);
          var positions = posMap[spread];
          var parts = [];
          for (var k = 0; k < cards.length; k++) parts.push(app.buildReadingCardParagraph(cards[k], k, cards.length, positions, topic));
          var sum = app.buildReadingAnswerSummary(cards, spread, q, topic);
          var closing = app.buildReadingClosing(cards, topic, spread, q);
          var cardPlain = app.readingCardPlainMeaning(card, topic);
          items.push({ card: card.id, rev: rev, spread: spread, q: qi, ptext: cardPlain.text, text: parts.join(' ') + ' ' + sum.opener + ' ' + closing });
        }
      }
    }
  }
  out[deck] = items;
});
app.applyDeckStyle('universal');
globalThis.__res = out;
"""

DECK_PLAIN = r"""
reset();
var decks = ['universal', 'marseille', 'decameron'];
var texts = {};
var empty = [];
var placeholder = [];
var uniqShort = {};
var uniqText = {};
var sayMissing = [];
var sayStray = [];
var saySet = {};
var sayBrace = [];
decks.forEach(function (deck) {
  texts[deck] = [];
  for (var i = 0; i < FULL_78_DECK.length; i++) {
    for (var d = 0; d < 2; d++) {
      var card = Object.assign({}, FULL_78_DECK[i], { isReversed: d === 1 });
      var m = app.readingCardPlainMeaning(card, READING_TOPICS[0], deck);
      if (!m || !m.short || !m.text || m.short.length < 5 || m.text.length < 20) empty.push(deck + ':' + card.id + (d ? ':rev' : ':up'));
      if (String(m.text).indexOf('{') >= 0 || String(m.short).indexOf('{') >= 0) placeholder.push(deck + ':' + card.id);
      if (deck === 'decameron') {
        if (!m.say || m.say.length < 20) sayMissing.push(card.id + (d ? ':rev' : ':up'));
        else saySet[m.say] = (saySet[m.say] || 0) + 1;
        if (String(m.say || '').indexOf('{') >= 0 || String(m.say || '').indexOf('습니다') >= 0) sayBrace.push(card.id);
      } else if (m.say) {
        sayStray.push(deck + ':' + card.id);
      }
      texts[deck].push({ id: card.id + (d ? ':rev' : ':up'), short: m.short, text: m.text, say: m.say || '' });
    }
  }
  var sSet = {};
  var tSet = {};
  texts[deck].forEach(function (x) { sSet[x.short] = 1; tSet[x.text] = 1; });
  uniqShort[deck] = Object.keys(sSet).length;
  uniqText[deck] = Object.keys(tSet).length;
});
var sayUniq = Object.keys(saySet).filter(function (k) { return saySet[k] === 1; }).length;
var crossSame = [];
for (var j = 0; j < texts.universal.length; j++) {
  if (texts.universal[j].text === texts.marseille[j].text) crossSame.push('universal=marseille:' + texts.universal[j].id);
  if (texts.universal[j].text === texts.decameron[j].text) crossSame.push('universal=decameron:' + texts.universal[j].id);
  if (texts.marseille[j].text === texts.decameron[j].text) crossSame.push('marseille=decameron:' + texts.marseille[j].id);
}
var counts = {
  marseilleMajors: Object.keys(MARSEILLE_MAJOR_PLAIN).length,
  marseilleMinors: 0,
  decameronMajors: Object.keys(DECAMERON_MAJOR_PLAIN).length,
  decameronMinors: 0
};
for (var s in MARSEILLE_MINOR_PLAIN) counts.marseilleMinors += Object.keys(MARSEILLE_MINOR_PLAIN[s]).length;
for (var s2 in DECAMERON_MINOR_PLAIN) counts.decameronMinors += Object.keys(DECAMERON_MINOR_PLAIN[s2]).length;
globalThis.__res = {
  empty: empty, placeholder: placeholder, crossSame: crossSame,
  uniqShort: uniqShort, uniqText: uniqText, counts: counts,
  sayMissing: sayMissing, sayStray: sayStray, sayBrace: sayBrace, sayUniq: sayUniq
};
"""


def reading_plain():
    return ''


deck_scen = run_scenario(DECK_SCEN.replace('<div class="deck-scen-helper"></div>', ''))
d_uni = (deck_scen or {}).get('universal', {})
d_mar = (deck_scen or {}).get('marseille', {})
d_dec = (deck_scen or {}).get('decameron', {})
uni_plain = plain(d_uni.get('html', ''))
mar_plain = plain(d_mar.get('html', ''))
dec_plain = plain(d_dec.get('html', ''))

checks.append(("같은 카드·같은 질문이라도 덱이 다르면 리딩 문장이 서로 다르다",
               bool(deck_scen) and d_uni.get('html') and d_uni.get('html') != d_mar.get('html')
               and d_mar.get('html') != d_dec.get('html') and d_uni.get('html') != d_dec.get('html'),
               [len(d_uni.get('html', '')), len(d_mar.get('html', '')), len(d_dec.get('html', ''))]))
checks.append(("유니버설 리딩은 지금까지의 인물·심리 기준 문장을 그대로 지킨다",
               "지금 딱 결론부터 말씀드리면" in uni_plain
               and "상대가 겉으로 말하지 않는 진짜 속마음을 보면" in uni_plain
               and "과거·현재·미래 스프레드 · 유니버셜 기준" in uni_plain, uni_plain[:400]))
checks.append(("마르세유 리딩은 원소 균형과 수의 흐름을 먼저 짚는다",
               "마르세유 기준으로 결론부터 말씀드리면" in mar_plain
               and "원소로 나눠 보면" not in mar_plain
               and "3장 가운데" in mar_plain and "장이 섞여 있어요" in mar_plain
               and "수로 보면" in mar_plain and ("올라가는 흐름이에요" in mar_plain or "내려오는 흐름이에요" in mar_plain)
               and "과거·현재·미래 스프레드 · 마르세유 기준" in mar_plain, mar_plain[:600]))
checks.append(("마르세유 카드별 이야기에 원소·수 기준 풀이가 들어간다",
               "마르세유의 바보는 번호도 자리도 없이" in mar_plain
               and "공기 기운이 그 자리에서" in mar_plain
               and "물 기운이 그 자리에서 마음의 온도로 번져요" in mar_plain
               and "수라," in mar_plain, mar_plain[:1200]))
checks.append(("본심 카드 리딩은 사람 사이의 본심·온도로 읽는다",
               "이야기로 결론부터 말씀드리면" in dec_plain
               and "본심 읽기" in dec_plain
               and "장 가운데" in dec_plain and "이 섞여 있어요" in dec_plain
               and "사람 마음은 결국 오늘 건넨 한마디에서 갈려요" in dec_plain
               and "과거·현재·미래 스프레드 · 본심 카드 기준" in dec_plain, dec_plain[:600]))
checks.append(("본심 카드 카드별 이야기에 본심·자존심 기준 풀이가 들어간다",
               "이야기의 첫날처럼 규칙도 계산도 없이 마음이 먼저" in dec_plain
               and "하고 싶은 말을 삼켜 속으로만 앓는 장면이라" in dec_plain
               and "마음의 온도가 그 자리에서 한 뼘 올라가요" in dec_plain, dec_plain[:1200]))
checks.append(("카드 확대 모달의 정·역방향 해설도 덱 기준 문장으로 나온다",
               (d_uni.get('modal') or '').startswith("바보 (The Fool) 정방향:")
               and "정방향 · 마르세유 기준: 마르세유의 바보는" in (d_mar.get('modal') or '')
               and "정방향 · 본심 카드 기준: 이야기의 첫날처럼" in (d_dec.get('modal') or '')
               and "역방향 · 마르세유 기준" in (d_mar.get('reversedModal') or '')
               and "역방향 · 본심 카드 기준" in (d_dec.get('reversedModal') or ''),
               [d_mar.get('modal'), d_dec.get('modal')]))
checks.append(("카드 확대 모달의 키워드 줄에도 지금 덱 기준임이 붙는다",
               "마르세유 기준" in (d_mar.get('keywords') or '')
               and "본심 카드 기준" in (d_dec.get('keywords') or '')
               and "유니버셜 기준" in (d_uni.get('keywords') or ''), [d_mar.get('keywords'), d_dec.get('keywords')]))

dp = run_scenario(DECK_PLAIN) or {}
checks.append(("마르세유·본심 카드도 78장×정·역 156가지 풀이가 모두 표에서 나온다",
               dp.get('empty') == [] and dp.get('placeholder') == []
               and dp.get('counts', {}).get('marseilleMajors') == 22 and dp.get('counts', {}).get('marseilleMinors') == 56
               and dp.get('counts', {}).get('decameronMajors') == 22 and dp.get('counts', {}).get('decameronMinors') == 56,
               [dp.get('counts'), (dp.get('empty') or [])[:5], (dp.get('placeholder') or [])[:5]]))
checks.append(("세 덱의 카드 풀이가 서로 겹치지 않는다(같은 카드라도 덱마다 다른 문장)",
               dp.get('crossSame') == [], (dp.get('crossSame') or [])[:5]))
checks.append(("본심 카드 156가지 정·역 모두 '이렇게 말해 보세요' 한 줄 코멘트가 서로 다르게 붙는다",
               dp.get('sayMissing') == [] and dp.get('sayStray') == [] and dp.get('sayBrace') == [] and dp.get('sayUniq') == 156,
               [len(dp.get('sayMissing') or []), (dp.get('sayMissing') or [])[:5], dp.get('sayUniq'), (dp.get('sayStray') or [])[:3]]))
checks.append(("덱마다 156가지 풀이 문장이 서로 다르고 한 줄 요약도 겹치지 않는다",
               dp.get('uniqText', {}).get('marseille') == 156 and dp.get('uniqText', {}).get('decameron') == 156
               and dp.get('uniqShort', {}).get('marseille') == 156 and dp.get('uniqShort', {}).get('decameron') == 156,
               [dp.get('uniqText'), dp.get('uniqShort')]))

dex = run_scenario(DECK_EXHAUSTIVE) or {}
for deck_key, deck_label in [('marseille', '마르세유'), ('decameron', '본심 카드')]:
    d_items = dex.get(deck_key, [])
    d_josa, d_dup, d_cliche, d_stiff, d_rev, d_empty = [], [], [], [], [], []
    for it in d_items:
        t = it['text']
        if (not t) or len(t) < 40:
            d_empty.append((it['card'], it['rev'], it['spread'], it['q']))
            continue
        if '습니다' in t or '—' in t or 'undefined' in t or 'null' in t or 'NaN' in t or '[object' in t or '{' in t:
            d_stiff.append((it['card'], it['rev'], it['spread'], it['q'], t[:80]))
        for w in CLICHE_PATTERNS:
            if w in t:
                d_cliche.append((it['card'], it['rev'], it['spread'], it['q'], w))
                break
        for m3 in re.finditer(r'(.)(이라는|라는|을|를|과|와)(?![가-힣])', t):
            prev, j3 = m3.group(1), m3.group(2)
            code = ord(prev)
            if not (0xAC00 <= code <= 0xD7A3):
                continue
            if (((code - 0xAC00) % 28) != 0) != ex_josa_map[j3]:
                d_josa.append((it['card'], it['rev'], it['spread'], it['q'], prev + j3))
                break
        ss = [x.strip() for x in re.split(r'(?<=[.!?])\s+', t) if len(x.strip()) >= 10]
        seen2 = {}
        for s3 in ss:
            seen2[s3] = seen2.get(s3, 0) + 1
        if any(n > 1 for n in seen2.values()):
            d_dup.append((it['card'], it['rev'], it['spread'], it['q'], [s3 for s3, n in seen2.items() if n > 1][:1]))
        if it['rev'] and ('역방향' not in t or it.get('ptext') not in t):
            d_rev.append((it['card'], it['spread'], it['q'], (it.get('ptext') or '')[:40]))
    checks.append((deck_label + " 78장×정·역×1·3·5장×질문 4종 리딩이 모두 채워져 나온다",
                   len(d_items) == 1872 and d_empty == [], [len(d_items), d_empty[:5]]))
    checks.append((deck_label + " 리딩에 조사 어긋남이 하나도 없다", d_josa == [], d_josa[:5]))
    checks.append((deck_label + " 리딩에 같은 문장이 두 번 반복되지 않는다", d_dup == [], d_dup[:5]))
    checks.append((deck_label + " 리딩에 옛 상투적 연결어(이라는 결·쪽이에요·자리라서 등)가 없다", d_cliche == [], d_cliche[:5]))
    checks.append((deck_label + " 리딩에 '~습니다'·대시·깨진 값(빈 값·중괄호)이 없다", d_stiff == [], d_stiff[:5]))
    checks.append((deck_label + " 역방향 카드가 나온 리딩은 역방향임을 분명히 밝힌다", d_rev == [], d_rev[:5]))

# ── 18. 코드 구조 정적 점검 ─────────────────────────────────────────────
checks.append(("질문 맞춤 리딩 함수와 주제 사전·질문 유형 판별 함수가 앱에 들어 있다",
               "getPinnedQuestionsForReading" in html and "detectReadingTopic" in html
               and "selectReadingQuestion" in html and "READING_TOPICS" in html
               and "detectReadingQuestionType" in html and "getDecisionReadingVerdict" in html
               and "buildReadingAnswerSummary" in html and "buildReadingCardParagraph" in html
               and "buildReadingClosing" in html
               and "readingCardPlainMeaning" in html and "detectReadingAspect" in html
               and "readingPositionSentence" in html and "readingFlowOpener" in html))
checks.append(("78장 일상어 풀이 표(메이저 22장·마이너 56장)가 앱에 들어 있다",
               "READING_MAJOR_PLAIN" in html and "READING_MINOR_PLAIN" in html
               and "'maj-0':" in html and "'maj-21':" in html
               and "Wands:" in html and "Cups:" in html and "Swords:" in html and "Pentacles:" in html))
checks.append(("옛 딱딱한 문장 생성 함수와 상투구가 앱에서 사라졌다",
               "buildDecisionReadingAnswer" not in html and "buildInsightReadingAnswer" not in html
               and "buildReadingActionLine" not in html and "readingCardGist" not in html
               and "READING_POSITION_ADVICE" not in html and "uprightAdvice" not in html
               and "topic.overall" not in html and "의 기운이" not in html
               and "보여 줍니다" not in html
               and "readingCardPhrase" not in html and "readingPositionBridge" not in html
               and "이라는 결" not in html and "결을 담고" not in html and "쪽이에요" not in html))
checks.append(("리딩 패널 문구가 모두 한국어로 들어 있다",
               "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in html
               and "질문 선택" in html and "✦ 질문에 대한 답" in html
               and "✦ 카드별 이야기" in html and "✦ 마무리 조언" in html
               and "에 대한 리딩" in html))
checks.append(("리딩 패널은 상담사 전용 표시 그대로다",
               'id="overallReadingPanel"' in html and "종합 해석 · 상담사 전용" in html))
checks.append(("updatePinnedQuestion이 질문 변화 때 renderOverallReading을 부른다",
               html.find("renderOverallReading();", html.find("updatePinnedQuestion() {")) > 0
               and html.find("renderOverallReading();", html.find("updatePinnedQuestion() {")) < html.find("escapeChatText(value) {")))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
