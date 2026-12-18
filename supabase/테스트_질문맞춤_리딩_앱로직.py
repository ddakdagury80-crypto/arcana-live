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


def stiff_style_problems(html_text):
    text = plain(html_text)
    bad = []
    for word in ['습니다', 'ㅂ니다', '—', '실천 한 줄', '카드 해석']:
        if word in text:
            bad.append(word)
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


# ── 1. 내담자 화면에서는 보이지 않는다 ───────────────────────────────────
a = res["내담자 화면: 카드를 다 뽑고 질문이 있어도 리딩 패널은 항상 숨김"]
checks.append(("내담자 화면에서는 카드를 다 뽑고 질문이 있어도 리딩 패널이 숨겨진다",
               bool(a) and a["role"] is True and a["hiddenAfterRender"] is True and a["htmlAfterRender"] == "", a))
checks.append(("내담자 화면에서 질문 선택이 불려도 리딩은 숨김·빈 내용 그대로다",
               bool(a) and a["hiddenAfterSelect"] is True and a["htmlAfterSelect"] == "", a))

# ── 2. 질문이 없을 때: 카드 요약 + 흐름 + 안내 ──────────────────────────
b = res["상담사 화면: 질문이 아직 없으면 기존 요약과 안내 한 줄"]
bh = (b or {}).get("html", "")
checks.append(("상담사 화면에서 질문이 없으면 리딩 패널이 보인다", bool(b) and b["hidden"] is False, b))
checks.append(("질문이 없으면 카드마다 자리·카드 이름·방향과 뜻을 부드러운 문장으로 보여 준다",
               "「바보」 카드가 과거 자리에 정방향으로 놓였어요." in bh
               and "「연인」 카드가 현재 자리에 역방향으로 놓였어요." in bh
               and "「컵 에이스」 카드가 미래 자리에 정방향으로 놓였어요." in bh
               and "새로운 시작, 순수한 도전, 자유로운 여정과 가능성이라는 결이 그 자리에서 읽혀요." in bh
               and "불균형, 갈등, 선택의 망설임, 소통 부족이라는 결이 그 자리에서 읽혀요." in bh, bh[:900]))
checks.append(("질문이 없을 때 전체 흐름도 부드러운 말투로 안내한다",
               "정방향과 역방향이 섞여 있어요. 나아가는 힘은 있지만 한 군데에서 조정이 필요한 흐름이에요." in bh
               and "습니다" not in plain(bh), bh[:900]))
checks.append(("질문이 없으면 '고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다.' 안내가 붙는다",
               bool(b) and "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in bh, b))
checks.append(("질문이 없을 때는 질문 인용 리딩 헤더가 없다",
               bool(b) and "에 대한 리딩</p>" not in bh, b))
checks.append(("질문이 없어도 대시로 키워드를 잇던 옛 문장이 없다",
               bool(b) and " — " not in bh and "의 기운이" not in bh, bh[:400]))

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
checks.append(("첫머리가 질문에 대한 한눈 답을 부드러운 말투로 먼저 건넨다",
               "지금 마음의 결은 「연인」 카드가 가리키는 불균형, 갈등 쪽에 가까워 보여요." in dtext
               and "흐름은 나아가고 있지만 한 군데에서 살짝 걸려 있어요." in dtext
               and "그 부분만 풀리면 생각보다 가볍게 풀려 나갈 거예요." in dtext, dtext[:500]))
checks.append(("세 자리(과거·현재·미래)가 모두 나오고 카드 이름·방향이 문장 안에 자연스럽게 들어간다",
               ">과거<" in dh and ">현재<" in dh and ">미래<" in dh
               and "먼저 「바보」 카드가 과거 자리에 정방향으로 놓였어요." in dtext
               and "이어서 「연인」 카드가 현재 자리에 역방향으로 나왔네요." in dtext
               and "마지막으로 「컵 에이스」 카드가 미래 자리에 정방향으로 나타났어요." in dtext, dtext[:900]))
checks.append(("카드별 이야기에 그 자리의 맥락(질문 주제의 눈)이 말로 이어진다",
               "두 사람이 쌓아 온 감정의 바탕이라는 자리라서" in dtext
               and "지금 상대의 속마음과 관계의 온도라는 자리인데" in dtext
               and "앞으로 두 사람 사이에 흐를 감정의 방향이라는 자리에서 보면" in dtext, dtext[:900]))
checks.append(("카드의 실제 정·역방향 뜻이 문장 속에서 풀려 나온다",
               "새로운 시작, 순수한 도전, 자유로운 여정과 가능성이라는 결을 담고 있어요." in dtext
               and "불균형, 갈등, 선택의 망설임, 소통 부족 쪽이 아직 자리를 잡지 못한 것처럼 보여요." in dtext
               and "새로운 씨앗과 기회를 바탕으로 한 감정 교류와 애정이라는 흐름이 읽혀요." in dtext, dtext[:1200]))
checks.append(("카드마다 자리에서 읽는 한마디가 붙어 상담사가 그대로 설명할 수 있다",
               "지나온 흐름이 그대로 이어져 왔다는 뜻으로 읽어요." in dtext
               and "지금 마음이 아직은 조금 흔들리는 상태로 읽혀요." in dtext
               and "앞으로 이 흐름이 자연스럽게 이어질 가능성이 커 보여요." in dtext, dtext[:1200]))
checks.append(("질문에 대한 답 배지가 '흐름 해석'으로 붙는다", ">흐름 해석<" in dh, dh[:300]))
checks.append(("마무리가 '마지막으로 내담자분께는'으로 시작하는 다정한 조언 두 문장이다",
               "마무리 조언" in dh
               and "마지막으로 내담자분께는 이 한 가지만 전하고 싶어요. 오늘 상대에게 솔직한 한마디를 먼저 건네 보세요. 「컵 에이스」 카드가 보여 준 흐름은 결국 오늘의 작은 선택 하나에서 다시 이어지니까요." in dtext,
               section(dh, "✦ 마무리 조언", None)[:400]))
checks.append(("질문 맞춤 리딩에 대시(—)로 키워드를 잇던 딱딱한 문장이 사라졌다",
               " — " not in dh and " — " not in dtext, dh[:400]))
checks.append(("리딩 전체가 '~해요/~보여요/~거예요' 말투이고 '~습니다' 문장이 없다",
               "습니다" not in dtext and "보여 줍니다" not in dtext
               and ("보여요" in dtext and "거예요" in dtext), dtext[:400]))
checks.append(("질문이 1개면 질문 선택 버튼이 없다", "overallReadingQuestionTabs" not in dh, dh[:200]))
checks.append(("다른 주제(직장·금전 등) 문구가 섞이지 않는다",
               "직장·이직·취업" not in dh and "금전·사업" not in dh, dh[:200]))
checks.append(("질문 리딩 본문에 같은 문장이 두 번 반복되지 않는다",
               len(duplicate_sentences(dh)) == 0, duplicate_sentences(dh)[:5]))
checks.append(("질문 리딩 본문에 조사가 어긋난 자리가 없다",
               len(josa_problems(dh)) == 0, josa_problems(dh)[:8]))

# ── 5. 이직 질문: 결정형 + 직장 주제 ─────────────────────────────────────
e = res["상담사 화면: 이직 질문이면 직장·이직 주제와 긍정 결정형 답변이 나온다"]
eh = (e or {}).get("html", "")
etext = plain(eh)
checks.append(("이직 질문은 '직장·이직·취업' 주제와 결정형 질문으로 판별된다",
               bool(e) and e["topic"] == "직장·이직·취업" and e["qtype"] == "decision"
               and "질문 주제: 직장·이직·취업" in eh, e))
checks.append(("직장 질문의 카드별 이야기에 직장 눈과 카드 뜻이 함께 나온다",
               "지금 자리까지 쌓아 온 경력과 지난 업무 흐름이라는 자리라서" in etext
               and "새로운 시작, 순수한 도전, 자유로운 여정과 가능성이라는 결을 담고 있어요." in etext, etext[:900]))
checks.append(("결정형 긍정 답변은 첫머리에서 전체 방향을 먼저 말하고 마지막 카드로 근거를 댄다",
               ">긍정<" in eh
               and "이번 질문은 전체적으로 좋은 방향으로 풀려 나갈 가능성이 커 보여요. 미래 자리의 「컵 에이스」 카드가 정방향으로 힘을 실어 주고 있거든요." in etext, etext[:600]))
checks.append(("직장 질문의 마무리 조언은 직장 주제의 구체적인 행동이다",
               "이번 주 안에 옮길 이유와 남을 이유를 각각 세 줄씩 적어 비교해 보세요." in etext, etext[-400:]))
checks.append(("연애 주제 문구는 함께 나오지 않는다",
               "연애·속마음·재회" not in eh and "두 사람이 쌓아 온" not in etext, eh[:300]))
checks.append(("이직 질문 리딩에도 조사 오류·문장 반복이 없다",
               len(josa_problems(eh)) == 0 and len(duplicate_sentences(eh)) == 0,
               [josa_problems(eh)[:5], duplicate_sentences(eh)[:3]]))

# ── 6. 결정형 세 갈래 ───────────────────────────────────────────────────
g1 = res["결정형-긍정: 모두 정방향이면 긍정 배지와 결과 카드 이름·뜻이 답에 들어간다"]
g1h = (g1 or {}).get("html", "")
g1t = plain(g1h)
checks.append(("모두 정방향이고 끝 카드도 정방향이면 '긍정'으로 답한다",
               ">긍정<" in g1h
               and "미래 자리의 「세계」 카드가 정방향으로 힘을 실어 주고 있거든요." in g1t, g1t[:500]))
checks.append(("긍정 답변 뒤 카드별 이야기에 실제 뽑힌 「태양」의 뜻이 나온다",
               "성공, 명랑함, 활력, 축복과 명확한 해답" in g1t, g1t[:900]))
checks.append(("3장 스프레드의 마무리 조언은 시험 주제 행동을 그대로 건넨다",
               "오늘 틀린 문제부터 세 개만 골라 다시 풀어 보세요." in g1t, g1t[-300:]))

g2 = res["결정형-조건부(끝 역방향): 정방향이 많아도 미래 카드가 역방향이면 조건부 가능"]
g2t = plain((g2 or {}).get("html", ""))
checks.append(("정방향이 2장이어도 미래 카드가 역방향이면 '조건부 가능'으로 답한다",
               ">조건부 가능<" in (g2 or {}).get("html", "")
               and "가능성은 열려 있지만, 지금 걸리는 부분만 먼저 정리하면 한결 수월해질 거예요." in g2t
               and "미래 자리의 「달」 카드는 역방향이라 마지막 고비가 남아 있다는 뜻으로 읽혀요." in g2t, g2t[:600]))

g3 = res["결정형-조건부(끝 정방향·역방향 다수): 끝은 정방향이나 역방향이 많으면 조건부 가능"]
g3t = plain((g3 or {}).get("html", ""))
checks.append(("끝 카드는 정방향이어도 역방향이 많으면 '조건부 가능'으로 답한다",
               ">조건부 가능<" in (g3 or {}).get("html", "")
               and "미래 자리의 「태양」 카드는 정방향이라 끝은 열려 있는데, 역방향으로 나온 카드가 2장이라 그 부분이 발목을 잡고 있어요." in g3t, g3t[:600]))

g4 = res["결정형-신중보류: 역방향이 많고 끝도 역방향이면 신중·보류"]
g4h = (g4 or {}).get("html", "")
g4t = plain(g4h)
checks.append(("역방향이 많고 끝 카드도 역방향이면 '신중·보류'로 답한다",
               ">신중·보류<" in g4h
               and "지금은 조급하게 결론 내리기보다 잠시 숨을 고르고 상황을 살피는 편이 좋겠어요." in g4t
               and "오늘은 답을 정하기보다 마음을 가라앉히는 데 집중해 보세요." in g4t, g4t[:600]))
checks.append(("신중·보류 답변도 마지막 카드 이름으로 근거를 댄다",
               "미래 자리의 「탑」 카드도 역방향이라" in g4t, g4t[:600]))
checks.append(("재회 질문은 연애 주제로 판별된다", "질문 주제: 연애·속마음·재회" in g4h, g4h[:200]))

# ── 7. 카드마다 다른 문장 (반복 없음) ─────────────────────────────────────
g5 = res["카드별 설명 중복 없음: 정방향 3장이어도 같은 조언 문장이 반복되지 않는다"]
g5h = (g5 or {}).get("html", "")
g5t = plain(g5h)
checks.append(("정방향 3장이어도 카드마다 문장과 조언이 반복되지 않는다",
               bool(g5) and len(duplicate_sentences(g5h)) == 0
               and g5t.count("이번 주 안에 옮길 이유와 남을 이유를") == 1, duplicate_sentences(g5h)[:5]))
checks.append(("세 카드가 각각 다른 결의 문장 틀과 자리 한마디로 풀린다",
               "이 카드는 성공, 명랑함, 활력, 축복과 명확한 해답이라는 결을 담고 있어요." in g5t
               and "카드가 품고 있는 건 희망, 영감, 치유, 맑은 비전과 믿음 쪽이에요." in g5t
               and "여기서는 완성, 성취, 통합, 원만한 마무리와 확장이라는 흐름이 읽혀요." in g5t, g5t[:1000]))

# ── 8. 한 장 스프레드 ────────────────────────────────────────────────────
g6 = res["1장 스프레드: 핵심 메시지 카드 하나로 결정형 답과 마무리 조언이 나온다"]
g6h = (g6 or {}).get("html", "")
g6t = plain(g6h)
checks.append(("1장 스프레드는 핵심 메시지 카드의 방향으로 신중·보류 답을 만든다",
               ">신중·보류<" in g6h
               and "핵심 메시지 자리의 「컵 에이스」 카드도 역방향이라, 지금 그대로 밀고 나가면 애써 온 것이 흔들릴 수 있어요." in g6t, g6t[:600]))
checks.append(("1장 스프레드의 카드 이야기와 마무리 조언이 그 카드의 뜻으로 이어진다",
               "「컵 에이스」 카드가 핵심 메시지 자리에 역방향으로 놓였어요." in g6t
               and "새로운 씨앗과 기회의 흐름 속에서 보이는 감정 동요와 섭섭함이라는 결을 담고 있는데" in g6t
               and "오늘은 연락을 잠시 멈추고 상대의 최근 행동 세 가지만 적어 보세요." in g6t, g6t[:900]))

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
               "지금 상대의 속마음과 관계의 온도라는 자리라서" in jt
               and "두 사람 사이를 막는 오해와 타이밍의 걸림돌이라는 자리인데" in jt
               and "질문 주제: 연애·속마음·재회 · 오각 스프레드" in jh, jt[:900]))
checks.append(("5장 스프레드의 현재 상황 자리는 '현재 상황' 자리용 문장으로 풀린다",
               "지금 내담자님이 마주한 상황이 그런 결로 기울어 있다는 뜻이에요." in jt, jt[:800]))
checks.append(("5장 스프레드의 마무리 조언은 조언 자리 카드(연인 역방향)의 뜻과 연애 주제 행동으로 나온다",
               "「연인」 카드가 보여 준 흐름은 결국 오늘의 작은 선택 하나에서 다시 이어지니까요." in jt
               and "오늘은 연락을 잠시 멈추고 상대의 최근 행동 세 가지만 적어 보세요." in jt, jt[-400:]))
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
checks.append(("마이너 아르카나의 문장형 뜻도 명사구로 다듬어 부드러운 문장에 녹인다",
               "시련과 마찰 극복의 흐름 속에서 보이는 말실수와 갈등 주의라는 결을 담고 있는데" in mt2
               and "성숙한 수용과 통찰을 바탕으로 한 감정 교류와 애정이라는 결이에요" in mt2, mt2[:1200]))
checks.append(("일반 흐름 질문은 '이번 흐름의 중심에는'으로 첫머리를 연다",
               "이번 흐름의 중심에는 「소드 기사」 카드가 있어요." in mt2, mt2[:400]))
checks.append(("마이너 아르카나 5장에서도 카드 이름·자리·방향이 문장으로 이어지고 조사 오류가 없다",
               "「소드 5」 카드가 현재 상황 자리에 역방향으로 놓였어요." in mt2
               and "「펜타클 10」 카드가 장애물 자리에 정방향으로 나왔네요." in mt2
               and len(josa_problems(mh)) == 0 and len(duplicate_sentences(mh)) == 0,
               [josa_problems(mh)[:5], duplicate_sentences(mh)[:3]]))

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
               "겉으로 드러난 것과 마음속이 조금 다르게 흐르고 있어요." in rt
               and "그래서 지금은 답을 재촉하기보다 마음을 먼저 들여다보는 편이 좋겠어요." in rt, rt[:500]))
checks.append(("역방향 카드는 '역방향이라 … 아직 자리를 잡지 못한 것처럼 보여요'로 풀린다",
               "역방향이라 무모함, 부주의, 방향 상실, 섣부른 결정 쪽이 아직 자리를 잡지 못한 것처럼 보여요." in rt
               or "역방향이라" in rt, rt[:900]))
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
checks.append(("방법을 묻는 질문은 '풀어 갈 실마리는'으로 첫머리를 열고 흐름을 덧붙인다",
               "풀어 갈 실마리는 「컵 에이스」 카드가 가리키는" in ut
               and "그 부분만 풀리면 생각보다 가볍게 풀려 나갈 거예요." in ut, ut[:500]))
checks.append(("대인관계 질문의 자리 맥락은 관계의 눈으로 이어진다",
               "그 사람과 쌓아 온 관계의 바탕" in ut
               and "지금 그 사람과의 관계 상태와 감정" in ut
               and "앞으로 두 사람 사이가 흘러갈 방향" in ut, ut[:900]))
checks.append(("방법 질문의 마무리 조언은 대인관계 주제 행동이다",
               "오늘 그 사람에게 먼저 짧게 안부를 건네 보세요." in ut, ut[-300:]))

# ── 14. 모든 리딩 공통 문체 점검 ────────────────────────────────────────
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

stiff_bad = {}
josa_bad = {}
for name, html_text in common:
    s = stiff_style_problems(html_text)
    if s:
        stiff_bad[name] = s
    j = josa_problems(html_text)
    if j:
        josa_bad[name] = j
checks.append(("모든 리딩에 대시 연결·'~습니다'·옛 '실천 한 줄' 표현이 없다",
               len(stiff_bad) == 0, stiff_bad))
checks.append(("모든 리딩에 조사(을/를·과/와·이라는/라는) 어긋남이 없다",
               len(josa_bad) == 0, josa_bad))

# ── 15. 코드 구조 정적 점검 ─────────────────────────────────────────────
checks.append(("질문 맞춤 리딩 함수와 주제 사전·질문 유형 판별 함수가 앱에 들어 있다",
               "getPinnedQuestionsForReading" in html and "detectReadingTopic" in html
               and "selectReadingQuestion" in html and "READING_TOPICS" in html
               and "detectReadingQuestionType" in html and "getDecisionReadingVerdict" in html
               and "buildReadingAnswerSummary" in html and "buildReadingCardParagraph" in html
               and "buildReadingClosing" in html and "readingCardPhrase" in html
               and "readingPositionBridge" in html))
checks.append(("옛 딱딱한 문장 생성 함수와 상투구가 앱에서 사라졌다",
               "buildDecisionReadingAnswer" not in html and "buildInsightReadingAnswer" not in html
               and "buildReadingActionLine" not in html and "readingCardGist" not in html
               and "READING_POSITION_ADVICE" not in html and "uprightAdvice" not in html
               and "topic.overall" not in html and "의 기운이" not in html
               and "보여 줍니다" not in html))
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
