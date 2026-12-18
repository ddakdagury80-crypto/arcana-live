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
    "상담사 화면: 연애 질문이 있으면 질문 인용·주제·카드별 리딩·종합 조언": r"""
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
    "상담사 화면: 이직 질문이면 직장·이직 주제로 리딩이 바뀐다": r"""
reset();
setupRoom('counselor');
drawThree();
app.state.chats['room-1'] = [workQ()];
app.renderChat();
globalThis.__res = {
  hidden: readingHidden(),
  html: readingHtml(),
  topic: app.detectReadingTopic('지금 회사에서 이직하는 게 좋을까요?').label
};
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
    "5장 스프레드: 다섯 자리와 조언(주변 환경·결과)까지 질문에 맞춰 나온다": r"""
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
  work: '지금 회사에서 이직하는 게 좋을까요?',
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

a = res["내담자 화면: 카드를 다 뽑고 질문이 있어도 리딩 패널은 항상 숨김"]
checks.append(("내담자 화면에서는 카드를 다 뽑고 질문이 있어도 리딩 패널이 숨겨진다",
               bool(a) and a["role"] is True and a["hiddenAfterRender"] is True and a["htmlAfterRender"] == "", a))
checks.append(("내담자 화면에서 질문 선택이 불려도 리딩은 숨김·빈 내용 그대로다",
               bool(a) and a["hiddenAfterSelect"] is True and a["htmlAfterSelect"] == "", a))

b = res["상담사 화면: 질문이 아직 없으면 기존 요약과 안내 한 줄"]
checks.append(("상담사 화면에서 질문이 없으면 리딩 패널이 보인다", bool(b) and b["hidden"] is False, b))
checks.append(("질문이 없으면 카드별 요약과 전체 흐름이 보인다",
               bool(b) and "원 카드" not in (b or {}).get("html", "")
               and "과거·현재·미래 스프레드" in b["html"]
               and "바보" in b["html"] and "연인" in b["html"] and "컵 에이스" in b["html"]
               and "역방향이 많아" in b["html"] or ("정방향과 역방향이 섞였습니다" in b["html"]),
               b.get("html") if b else None))
checks.append(("질문이 없으면 '고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다.' 안내가 붙는다",
               bool(b) and "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in b["html"], b))
checks.append(("질문이 없을 때는 질문 인용 리딩 헤더가 없다",
               bool(b) and "에 대한 리딩</p>" not in b["html"], b))

c = res["상담사 화면: 카드가 아직 다 안 뽑히면 숨김"]
checks.append(("카드가 아직 다 뽑히지 않으면 상담사 화면에서도 리딩 패널이 숨겨진다",
               bool(c) and c["hidden"] is True and c["html"] == "", c))

d = res["상담사 화면: 연애 질문이 있으면 질문 인용·주제·카드별 리딩·종합 조언"]
dh = (d or {}).get("html", "")
checks.append(("상담사 화면에서 카드를 다 뽑고 질문이 있으면 리딩 패널이 보인다", bool(d) and d["hidden"] is False, d))
checks.append(("선택 질문이 『「질문 내용」에 대한 리딩』으로 상단에 인용된다",
               "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in dh, dh[:400]))
checks.append(("질문 주제가 '연애·속마음·재회'로 판별·표시된다",
               "질문 주제: 연애·속마음·재회" in dh, dh[:400]))
checks.append(("세 자리(과거·현재·미래)와 카드 이름·방향이 모두 나온다",
               ">과거<" in dh and ">현재<" in dh and ">미래<" in dh
               and "바보" in dh and "연인" in dh and "컵 에이스" in dh
               and "정방향" in dh and "역방향" in dh, dh[:600]))
checks.append(("카드별 리딩에 질문 주제의 눈(과거 감정의 바탕·현재 속마음·미래 감정의 방향)이 연결된다",
               "두 사람이 쌓아 온 감정의 바탕" in dh and "지금 상대의 속마음과 관계의 온도" in dh
               and "앞으로 두 사람 사이에 흐를 감정의 방향" in dh, dh[:800]))
checks.append(("카드별 리딩에 카드 키워드와 정·역방향 뜻이 들어간다",
               "새로운 시작 · 순수한 도전 · 자유로운 여정" in dh
               and "불균형, 갈등, 선택의 망설임, 소통 부족" in dh, dh[:900]))
checks.append(("질문 맞춤 종합 조언이 붙는다",
               "질문 맞춤 종합 조언" in dh and "반복되는 연락과 행동의 리듬" in dh, dh[-500:]))
checks.append(("질문이 1개면 질문 선택 버튼이 없다", "overallReadingQuestionTabs" not in dh, dh[:300]))
checks.append(("다른 주제(직장·금전 등) 문구가 섞이지 않는다",
               "직장·이직·취업" not in dh and "금전·사업" not in dh, dh[:400]))

e = res["상담사 화면: 이직 질문이면 직장·이직 주제로 리딩이 바뀐다"]
eh = (e or {}).get("html", "")
checks.append(("이직 질문은 '직장·이직·취업' 주제로 판별된다",
               bool(e) and e["topic"] == "직장·이직·취업" and "질문 주제: 직장·이직·취업" in eh, e))
checks.append(("직장 질문의 인용과 직장 눈의 리딩·조언이 나온다",
               "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in eh
               and "지금 자리까지 쌓아 온 경력과 지난 업무 흐름" in eh
               and "이직·취업은 감정보다 조건표를 먼저 그려 보세요" in eh, eh[:700]))
checks.append(("연애 주제 문구는 함께 나오지 않는다",
               "연애·속마음·재회" not in eh and "두 사람이 쌓아 온" not in eh, eh[:500]))

f = res["질문 2개: 1번 기본 선택, 2번을 누르면 리딩이 즉시 바뀐다"]
fh = ((f or {}).get("first") or {}).get("html", "")
sh = (f or {}).get("second", {}).get("html", "")
bh = (f or {}).get("back", {}).get("html", "")
checks.append(("질문이 2개면 1번·2번 선택 버튼이 그려진다",
               "overallReadingQuestionTabs" in fh and ">1번</button>" in fh and ">2번</button>" in fh
               and 'onclick="app.selectReadingQuestion(\'' + Q_L + '\')"' in fh
               and 'onclick="app.selectReadingQuestion(\'' + Q_W + '\')"' in fh, fh[:700]))
checks.append(("기본은 맨 앞(1번) 질문으로 선택되어 연애 리딩이 나온다",
               "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in fh
               and "질문 주제: 연애·속마음·재회" in fh
               and 'data-reading-question="1" aria-pressed="true"' in fh, fh[:700]))
checks.append(("2번 질문을 선택하면 직장·이직 리딩으로 즉시 바뀐다",
               "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in sh
               and "질문 주제: 직장·이직·취업" in sh
               and 'data-reading-question="2" aria-pressed="true"' in sh
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" not in sh, sh[:700]))
checks.append(("다시 1번 질문을 선택하면 연애 리딩으로 돌아온다",
               "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in bh
               and "질문 주제: 연애·속마음·재회" in bh, bh[:500]))

g = res["질문 2개: 1번 질문을 지우면 다음 질문 리딩으로 즉시 바뀐다"]
gh = (g or {}).get("html", "")
checks.append(("지우기 전에는 1번 연애 질문 리딩이 보인다",
               bool(g) and "질문 주제: 연애·속마음·재회" in g["beforeHtml"], (g or {}).get("beforeHtml", "")[:400]))
checks.append(("1번 질문을 지우면 남은 다음 질문(2번)의 직장·이직 리딩으로 즉시 바뀐다",
               bool(g) and g["hidden"] is False
               and "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in gh
               and "질문 주제: 직장·이직·취업" in gh
               and "그 사람은 지금 나를 어떻게 생각하고 있을까요?" not in gh, g))
checks.append(("질문이 하나 남았으므로 선택 버튼은 사라진다",
               bool(g) and "overallReadingQuestionTabs" not in gh, gh[:400]))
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
               and "질문 주제: 직장·이직·취업" in i2["afterHtml"], (i2 or {}).get("afterHtml", "")[:500]))
checks.append(("질문이 더 추가되면 선택 버튼(1번·2번)이 바로 생긴다",
               bool(i2) and "overallReadingQuestionTabs" in i2["afterSecond"]
               and "「지금 회사에서 이직하는 게 좋을까요?」에 대한 리딩" in i2["afterSecond"]
               and 'onclick="app.selectReadingQuestion(\'' + Q_L + '\')"' in i2["afterSecond"]
               and 'onclick="app.selectReadingQuestion(\'' + Q_W + '\')"' in i2["afterSecond"], (i2 or {}).get("afterSecond", "")[:700]))
checks.append(("새로 붙은 2번 질문을 선택하면 연애 리딩으로 바로 바뀐다",
               bool(i2) and "「그 사람은 지금 나를 어떻게 생각하고 있을까요?」에 대한 리딩" in i2["switched"]
               and "질문 주제: 연애·속마음·재회" in i2["switched"], (i2 or {}).get("switched", "")[:500]))

j = res["5장 스프레드: 다섯 자리와 조언(주변 환경·결과)까지 질문에 맞춰 나온다"]
jh = (j or {}).get("html", "")
checks.append(("5장 스프레드의 다섯 자리(현재 상황·장애물·조언·주변 환경·결과)가 모두 나온다",
               bool(j) and ">현재 상황<" in jh and ">장애물<" in jh and ">조언<" in jh
               and ">주변 환경<" in jh and ">결과<" in jh, jh[:900]))
checks.append(("5장 스프레드에서도 연애 질문 눈의 자리 설명과 조언이 붙는다",
               "두 사람 사이를 막는 오해와 타이밍의 걸림돌" in jh
               and "이 카드가 말하는 태도를 오늘 한 가지 행동으로 옮겨 보세요." in jh
               and "질문 주제: 연애·속마음·재회 · 오각 스프레드" in jh, jh[:900]))

k = res["질문 문장의 HTML은 그대로 실행되지 않고 글자로만 표시된다"]
kh = (k or {}).get("html", "")
checks.append(("질문 속 태그는 이스케이프되어 글자로만 보인다",
               bool(k) and "&lt;img src=x onerror=alert(1)&gt;" in kh
               and "<img src=x" not in kh, kh[:500]))

l = res["질문 주제 판별: 한국어 키워드별 주제"]
lt = (l or {}).get("topics", {})
checks.append(("연애 질문 → 연애·속마음·재회", lt.get("love") == "연애·속마음·재회", lt))
checks.append(("이직 질문 → 직장·이직·취업", lt.get("work") == "직장·이직·취업", lt))
checks.append(("사업 투자 질문 → 금전·사업", lt.get("money") == "금전·사업", lt))
checks.append(("시험 질문 → 학업·시험", lt.get("study") == "학업·시험", lt))
checks.append(("친구 갈등 질문 → 대인관계", lt.get("relation") == "대인관계", lt))
checks.append(("두 길 선택 질문 → 선택·결정", lt.get("choice") == "선택·결정", lt))
checks.append(("몸·컨디션 질문 → 건강", lt.get("health") == "건강", lt))
checks.append(("키워드가 없는 질문 → 일반 흐름", lt.get("general") == "일반 흐름", lt))

# HTML 구조·문구 정적 점검
checks.append(("질문 맞춤 리딩 함수와 주제 사전이 앱에 들어 있다",
               "getPinnedQuestionsForReading" in html and "detectReadingTopic" in html
               and "selectReadingQuestion" in html and "READING_TOPICS" in html
               and "READING_POSITION_ADVICE" in html))
checks.append(("안내 한 줄·질문 선택·종합 조언 문구가 모두 한국어로 들어 있다",
               "고정된 질문이 등록되면 질문에 맞춘 리딩이 함께 표시됩니다." in html
               and "질문 선택" in html and "질문 맞춤 종합 조언" in html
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
