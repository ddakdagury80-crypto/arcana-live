import json, re, quickjs

# 3단계 보안 잠금 — '익명 세션(자동 로그인)을 먼저 잡고 쓰는가' 앱 로직 검사
# 실행: python3 supabase/테스트_익명세션_쓰기잠금_앱로직.py
html = open('/workspace/work/arcana-live/index.html', encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ──────────────────────────────────────────────
var window = globalThis;
function fakeEl() {
  return {
    classList: { add(){}, remove(){}, toggle(){ return false; }, contains(){ return false; } },
    style: { setProperty(){} }, textContent: '', innerHTML: '', value: '', checked: false, dataset: {},
    addEventListener(){}, scrollIntoView(){}, appendChild(){}, focus(){},
    querySelectorAll(){ return []; }
  };
}
var document = {
  getElementById(){ return fakeEl(); },
  querySelector(){ return null; },
  querySelectorAll(){ return []; },
  createElement(){ return fakeEl(); },
  head: { appendChild(){} },
  documentElement: null,
  body: fakeEl(),
  addEventListener(){}
};
document.documentElement = fakeEl();
var _store = {};
var localStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_store, k) ? _store[k] : null; },
  setItem(k, v){ _store[k] = String(v); },
  removeItem(k){ delete _store[k]; }
};
var sessionStorage = { getItem(){ return null; }, setItem(){}, removeItem(){} };
var structuredClone = function (v) { return JSON.parse(JSON.stringify(v)); };
var setInterval = function () { return 1; };
var clearInterval = function () {};
var setTimeout = function () { return 1; };
var clearTimeout = function () {};
var logs = [];
var alert = function (m) { logs.push('alert:' + m); };
var confirm = function (m) { logs.push('confirm:' + m); return true; };
var Blob = function () {};
var URL = { createObjectURL: function () { return 'blob:x'; } };
window.addEventListener = function () {};
window.scrollTo = function () {};
window.matchMedia = function () { return { matches: false }; };
window.navigator = { standalone: false };
window.location = { hash: '', search: '', href: 'https://ddakdagury80-crypto.github.io/arcana-live/', hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/' };
window.crypto = {
  randomUUID: function () { return '11111111-1111-4111-8111-111111111111'; },
  getRandomValues: function (arr) { for (var i = 0; i < arr.length; i++) arr[i] = 7; return arr; }
};

// ── 서버(수파베이스) 흉내내기 ──────────────────────────────────────────
// session       : getSession() 이 돌려줄 세션 (없으면 null)
// anonSession   : signInAnonymously() 가 만들어 줄 세션 (null 이면 실패)
// rpcErrors     : { 함수이름: '오류문구' } — 그 함수가 없는 상황을 흉내낼 때
var fake = {
  calls: [],
  session: null,
  anonSession: null,
  anonError: null,
  rpcErrors: {},
  rpcReplies: {},
  fetchCalls: [],
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    if (fake.rpcErrors[name]) return Promise.resolve({ data: null, error: { message: fake.rpcErrors[name] } });
    var r = fake.rpcReplies[name];
    if (typeof r === 'function') r = r(args);
    return Promise.resolve(r || { data: null, error: null });
  },
  channel: function () { return { on: function () { return this; }, subscribe: function () { return this; }, send: function () { return Promise.resolve(); } }; },
  removeChannel: function () {},
  from: function (table) {
    var q = {
      _table: table, _op: null,
      select: function () { this._op = 'select'; return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows) { fake.calls.push({ kind: 'upsert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      update: function (patch) { this._op = 'update'; this._patch = patch; return this; },
      delete: function () { this._op = 'delete'; return this; },
      eq: function (col, val) {
        if (this._op === 'update') fake.calls.push({ kind: 'update', table: table, patch: this._patch, col: col, val: val });
        if (this._op === 'delete') fake.calls.push({ kind: 'delete', table: table, col: col, val: val });
        return this;
      },
      then: function (res) { return Promise.resolve(this._op === 'select' ? { data: [], error: null } : { data: null, error: null }).then(res); }
    };
    return q;
  },
  auth: {
    getSession: function () { fake.calls.push({ kind: 'auth', name: 'getSession' }); return Promise.resolve({ data: { session: fake.session } }); },
    signInAnonymously: function () {
      fake.calls.push({ kind: 'auth', name: 'signInAnonymously' });
      if (fake.anonError) return Promise.resolve({ data: null, error: fake.anonError });
      fake.session = fake.anonSession;
      return Promise.resolve({
        data: { user: fake.anonSession ? fake.anonSession.user : null, session: fake.anonSession },
        error: null
      });
    },
    signInWithPassword: function () { fake.calls.push({ kind: 'auth', name: 'signInWithPassword' }); return Promise.resolve({ data: null, error: { message: 'no' } }); },
    signUp: function (opts) {
      fake.calls.push({ kind: 'auth', name: 'signUp', opts: opts });
      if (fake.signUpError) return Promise.resolve({ data: null, error: fake.signUpError });
      var user = { id: 'bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb', email: opts && opts.email, is_anonymous: false, app_metadata: { provider: 'email' }, user_metadata: (opts && opts.options && opts.options.data) || {} };
      var session = { access_token: 'signed-up-token', user: user };
      fake.session = session;
      return Promise.resolve({ data: { user: user, session: session }, error: null });
    },
    signOut: function () { fake.calls.push({ kind: 'auth', name: 'signOut' }); fake.session = null; return Promise.resolve({}); },
    onAuthStateChange: function () {}
  }
};
window.supabase = { createClient: function () { return fake; } };

// fetch 는 '폰을 닫을 때 상태 바꾸기' 확인용
var fetch = function (url, opt) {
  fake.fetchCalls.push({ url: url, body: opt && opt.body ? JSON.parse(opt.body) : null });
  return Promise.resolve({ ok: true, json: function(){ return Promise.resolve({}); }, text: function(){ return Promise.resolve(''); } });
};
"""

ANON = "{ user: { id: 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', is_anonymous: true, email: null, app_metadata: { provider: 'anonymous' } }, access_token: 'anon-token' }"
ADMIN = "{ user: { id: '3ee8d750-9b43-4b54-9097-5a09a1818242', is_anonymous: false, email: 'ddakdagury80@gmail.com', app_metadata: { provider: 'email' } }, access_token: 'admin-token' }"

BASE = r"""
var results = [];
function check(name, cond, extra) {
  results.push({ name: name, ok: Boolean(cond), extra: extra === undefined ? '' : String(extra) });
}
function reset() {
  fake.calls.length = 0;
  fake.fetchCalls.length = 0;
  fake.rpcErrors = {};
  fake.rpcReplies = {};
  fake.session = null;
  fake.anonSession = null;
  fake.anonError = null;
  fake.signUpError = null;
  _store = {};
  arcanaSession = null;
  arcanaSessionPromise = null;
  logs.length = 0;
  app.toast = function (m) { logs.push('toast:' + m); };
}
function callsOf(name) { return fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === name; }); }
function insertsOf(table) { return fake.calls.filter(function (c) { return c.kind === 'insert' && c.table === table; }); }
function indexOfCall(pred) { for (var i = 0; i < fake.calls.length; i++) if (pred(fake.calls[i])) return i; return -1; }
app.toast = function (m) { logs.push('toast:' + m); };
"""

SCENARIOS = {
    "처음 방문에 익명 세션 자동 확보": r"""
reset();
fake.anonSession = __ANON__;
globalThis.__done = false;
ensureArcanaSession().then(function (s) { globalThis.__res = { id: s && s.user ? s.user.id : null, signIn: fake.calls.filter(function(c){ return c.name === 'signInAnonymously'; }).length }; globalThis.__done = true; });
""",
    "두 번째부터는 다시 로그인하지 않음": r"""
reset();
fake.anonSession = __ANON__;
globalThis.__done = false;
ensureArcanaSession().then(function () { return ensureArcanaSession(); }).then(function (s) {
  globalThis.__res = { signIn: fake.calls.filter(function(c){ return c.name === 'signInAnonymously'; }).length, id: s && s.user ? s.user.id : null };
  globalThis.__done = true;
});
""",
    "세션 없이 채팅 쓰면 서버로 안 보냄": r"""
reset();
fake.anonSession = null;
fake.anonError = { message: 'anonymous sign-ins are disabled' };
app.state.users = [{ id: 'c1', name: '내담자', role: 'client', coins: 0, email: 'c@x' }];
app.state.currentUser = 'c1';
app.state.chats = { 'room-t': [] };
app.currentRoomId = 'room-t';
globalThis.__done = false;
app.pushChatMessage({ sender: '내담자', senderRole: 'client', msgType: 'chat', text: '안녕하세요', time: '오후 8:20' }).then(function () {
  globalThis.__res = { inserts: insertsOf('room_chats').length, local: (app.state.chats['room-t'] || []).length, toasts: logs.slice() };
  globalThis.__done = true;
});
""",
    "세션 있으면 채팅이 서버에 저장": r"""
reset();
fake.anonSession = __ANON__;
app.state.users = [{ id: 'c1', name: '내담자', role: 'client', coins: 0, email: 'c@x' }];
app.state.currentUser = 'c1';
app.state.chats = { 'room-t': [] };
app.currentRoomId = 'room-t';
globalThis.__done = false;
app.pushChatMessage({ sender: '내담자', senderRole: 'client', msgType: 'chat', text: '질문 있어요', time: '오후 8:21' }).then(function () {
  var rows = insertsOf('room_chats');
  globalThis.__res = {
    inserts: rows.length,
    row: rows.length ? rows[0].rows[0] : null,
    order: [indexOfCall(function(c){ return c.name === 'signInAnonymously'; }), indexOfCall(function(c){ return c.kind === 'insert'; })]
  };
  globalThis.__done = true;
});
""",
    "내담자 줄 신청 — 세션 없으면 막힘": r"""
reset();
fake.anonSession = null;
fake.anonError = { message: 'anonymous sign-ins are disabled' };
document.getElementById = function (id) { var el = fakeEl(); if (id === 'speakerNicknameInput') el.value = '테스터'; return el; };
globalThis.__done = false;
app.applySpeakerQueue().then(function () {
  globalThis.__res = { inserts: insertsOf('speaker_queue').length, alerts: logs.filter(function(m){ return m.indexOf('alert:') === 0; }) };
  globalThis.__done = true;
});
""",
    "내담자 줄 신청 — 세션 있으면 올라감": r"""
reset();
fake.anonSession = __ANON__;
document.getElementById = function (id) { var el = fakeEl(); if (id === 'speakerNicknameInput') el.value = '테스터'; return el; };
globalThis.__done = false;
app.applySpeakerQueue().then(function () {
  var rows = insertsOf('speaker_queue');
  globalThis.__res = { inserts: rows.length, row: rows.length ? rows[0].rows[0] : null };
  globalThis.__done = true;
});
""",
    "방 상태 — 방 주인 열쇠 함께 전송": r"""
reset();
fake.anonSession = __ANON__;
setRoomOwnerKey('room-mine', 'owner-key-1234567890');
globalThis.__done = false;
app.setRoomStatus('room-mine', 'counseling').then(function () {
  var c = callsOf('arcana_set_room_status');
  globalThis.__res = { calls: c.length, args: c.length ? c[0].args : null };
  globalThis.__done = true;
});
""",
    "내담자 기기에서는 열쇠 없이(null) 전송": r"""
reset();
fake.anonSession = __ANON__;
globalThis.__done = false;
app.setRoomStatus('room-other', 'waiting').then(function () {
  var c = callsOf('arcana_set_room_status');
  globalThis.__res = { args: c.length ? c[0].args : null };
  globalThis.__done = true;
});
""",
    "폰 닫을 때 — 주인 기기만 상태 전환 요청": r"""
reset();
app.currentRoomId = 'room-mine';
app.markRoomWaitingOnExit();
var withoutKey = fake.fetchCalls.length;
setRoomOwnerKey('room-mine', 'owner-key-abcdefghij');
app.markRoomWaitingOnExit();
globalThis.__res = { withoutKey: withoutKey, withKey: fake.fetchCalls.length, body: fake.fetchCalls.length ? fake.fetchCalls[fake.fetchCalls.length - 1].body : null };
""",
    "가입하면 서버 Auth 계정 id와 역할로 프로필 저장": r"""
reset();
fake.anonSession = __ANON__;
app.state.users = structuredClone(DEFAULT_STATE.users);
document.getElementById = function (id) {
  var el = fakeEl();
  if (id === 'regNickname') el.value = '새상담사';
  if (id === 'regEmail') el.value = 'new@arcanalave.kr';
  if (id === 'regPassword') el.value = 'secret123';
  if (id === 'regSpecialty') el.value = '연애';
  if (id === 'regBank') el.value = '카카오뱅크 1234';
  return el;
};
app.registerRole = 'counselor';
globalThis.__done = false;
app.handleRegister({ preventDefault: function () {} }).then(function () {
  var me = app.getCurrentUser();
  var up = fake.calls.filter(function (c) { return c.kind === 'upsert' && c.table === 'profiles'; });
  var su = fake.calls.filter(function (c) { return c.kind === 'auth' && c.name === 'signUp'; });
  globalThis.__res = {
    id: me ? me.id : null,
    role: me ? me.role : null,
    upsert: up.length ? up[0].rows[0] : null,
    signUp: su.length > 0,
    meta: su.length ? (su[0].opts.options || {}).data || null : null,
    hasPassword: JSON.stringify(app.state).indexOf('secret123') !== -1
  };
  globalThis.__done = true;
});
""",
    "관리자 세션이면 익명 id 를 쓰지 않음": r"""
reset();
fake.session = __ADMIN__;
globalThis.__done = false;
app.myAnonymousSessionId().then(function (id) {
  globalThis.__res = { id: id, signIn: fake.calls.filter(function(c){ return c.name === 'signInAnonymously'; }).length };
  globalThis.__done = true;
});
""",
    "상담하기 — 서버 함수, 준비 전이면 예전 방식": r"""
reset();
fake.anonSession = __ANON__;
fake.rpcErrors['arcana_queue_set_status'] = 'Could not find the function public.arcana_queue_set_status in the schema cache';
app.state.users = [{ id: 'c-host', name: '상담사A', role: 'counselor', coins: 0, email: 'a@x' }];
app.state.currentUser = 'c-host';
app.state.rooms = [{ id: 'room-mine', title: '내 방', hostId: 'c-host', hostName: '상담사A', category: '연애', price: 50, spreads: [3] }];
app.currentRoomId = 'room-mine';
setRoomOwnerKey('room-mine', 'host-key-abcdefghij');
globalThis.__done = false;
app.setSpeakerStatus('q-1', 'called').then(function () {
  var c = callsOf('arcana_queue_set_status');
  globalThis.__res = {
    rpc: c.length,
    args: c.length ? c[0].args : null,
    update: fake.calls.filter(function (x) { return x.kind === 'update' && x.table === 'speaker_queue'; }).length
  };
  globalThis.__done = true;
});
""",
    "줄 비우기는 예전처럼 표에서 지운다": r"""
reset();
fake.anonSession = __ANON__;
globalThis.__done = false;
app.clearSpeakerQueue().then(function () {
  var del = fake.calls.filter(function (x) { return x.kind === 'delete' && x.table === 'speaker_queue'; });
  globalThis.__res = { deletes: del.length, col: del.length ? del[0].col : null };
  globalThis.__done = true;
});
""",
}

STATIC_TESTS = r"""
// [정적] init 에서 익명 세션을 지우지 않고 살려 두는 분기가 있는지
(function () {
  var body = String(app.init);
  check('init 이 세션을 먼저 확보한다', body.indexOf('ensureArcanaSession()') >= 0);
  check('init 이 익명 세션은 signOut 하지 않는다', body.indexOf('isAnonymousSession(session)') >= 0);
  check('로그아웃 뒤 익명 세션을 다시 받는다', String(app.logout).indexOf('ensureArcanaSession()') >= 0);
  var push = String(app.pushChatMessage);
  check('채팅 저장 전에 세션 확인', push.indexOf('ensureArcanaSession()') >= 0 && push.indexOf('from(\'room_chats\')') > push.indexOf('ensureArcanaSession()'));
  var queue = String(app.applySpeakerQueue);
  check('줄 신청 전에 세션 확인', queue.indexOf('ensureArcanaSession()') >= 0 && queue.indexOf('from(\'speaker_queue\')') > queue.indexOf('ensureArcanaSession()'));
  var status = String(app.setRoomStatus);
  check('방 상태에 방 주인 열쇠를 함께 보낸다', status.indexOf('p_owner_key') >= 0 && status.indexOf('getRoomOwnerKey') >= 0);
})();
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)
ctx.eval(BASE)


def drain():
    for _ in range(800):
        if ctx.eval("globalThis.__done === true"):
            return True
        ctx.execute_pending_job()
    return False


SAVED = {}
for name, code in SCENARIOS.items():
    code = code.replace('__ANON__', ANON).replace('__ADMIN__', ADMIN)
    ctx.eval(code)
    ok = drain()
    SAVED[name] = json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None

ctx.eval(STATIC_TESTS)
sync_rows = json.loads(ctx.eval("JSON.stringify(results)"))

r = SAVED
check = []
s = r["처음 방문에 익명 세션 자동 확보"]
check.append(("처음 방문에 익명 세션 자동 확보", bool(s) and s["signIn"] == 1 and s["id"] == "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa", s))
s = r["두 번째부터는 다시 로그인하지 않음"]
check.append(("두 번째부터는 다시 로그인하지 않음(익명 로그인 1회)", bool(s) and s["signIn"] == 1, s))
s = r["세션 없이 채팅 쓰면 서버로 안 보냄"]
check.append(("세션 없이 채팅 쓰면 서버로 안 보냄", bool(s) and s["inserts"] == 0, s))
check.append(("세션이 없어도 이 기기 화면에는 남는다", bool(s) and s["local"] == 1, s))
check.append(("세션이 없으면 새로고침 안내를 한 번 보여 준다", bool(s) and any("새로고침" in t for t in s["toasts"]), s))
s = r["세션 있으면 채팅이 서버에 저장"]
row = (s or {}).get("row") or {}
check.append(("세션 있으면 채팅이 서버에 저장", bool(s) and s["inserts"] == 1 and row.get("room_id") == "room-t" and row.get("sender") == "내담자" and row.get("text") == "질문 있어요", s))
check.append(("익명 로그인이 저장보다 먼저 실행", bool(s) and s["order"][0] >= 0 and s["order"][0] < s["order"][1], s))
s = r["내담자 줄 신청 — 세션 없으면 막힘"]
check.append(("세션 없이 줄 신청하면 서버로 안 보냄", bool(s) and s["inserts"] == 0, s))
check.append(("세션 없이 줄 신청하면 안내 문구", bool(s) and any("잠시" in a for a in s["alerts"]), s))
s = r["내담자 줄 신청 — 세션 있으면 올라감"]
row = (s or {}).get("row") or {}
check.append(("세션 있으면 줄 신청이 올라감", bool(s) and s["inserts"] == 1 and row.get("nickname") == "테스터" and row.get("status") == "waiting", s))
s = r["방 상태 — 방 주인 열쇠 함께 전송"]
args = (s or {}).get("args") or {}
check.append(("방 상태를 바꿀 때 방 주인 열쇠를 함께 보냄", bool(s) and args.get("p_owner_key") == "owner-key-1234567890" and args.get("p_status") == "counseling", s))
s = r["내담자 기기에서는 열쇠 없이(null) 전송"]
check.append(("열쇠 없는 기기는 null 로 보냄(서버가 거절)", bool(s) and s["args"].get("p_owner_key") is None, s))
s = r["폰 닫을 때 — 주인 기기만 상태 전환 요청"]
check.append(("폰을 닫을 때 열쇠 없는 기기는 요청하지 않음", bool(s) and s["withoutKey"] == 0, s))
check.append(("폰을 닫을 때 주인 기기는 열쇠와 함께 요청", bool(s) and s["withKey"] == 1 and (s["body"] or {}).get("p_owner_key") == "owner-key-abcdefghij", s))
s = r["가입하면 서버 Auth 계정 id와 역할로 프로필 저장"]
check.append(("가입은 Supabase Auth signUp 으로 함", bool(s) and s["signUp"], s))
check.append(("가입 프로필 id = Supabase Auth user.id", bool(s) and s["id"] == "bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb", s))
check.append(("가입한 상담사 역할이 그대로 저장", bool(s) and s["role"] == "counselor" and (s["upsert"] or {}).get("role") == "counselor", s))
check.append(("signUp 메타데이터에 역할을 보냄", bool(s) and (s["meta"] or {}).get("role") == "counselor", s))
check.append(("비밀번호는 기기에 저장하지 않음", bool(s) and s["hasPassword"] is False, s))
s = r["관리자 세션이면 익명 id 를 쓰지 않음"]
check.append(("관리자 세션이면 익명 id 를 쓰지 않음", bool(s) and s["id"] == "" and s["signIn"] == 0, s))
s = r["상담하기 — 서버 함수, 준비 전이면 예전 방식"]
check.append(("상담하기는 서버 함수를 먼저 부른다", bool(s) and s["rpc"] == 1, s))
check.append(("상담하기에 이 기기의 방 주인 열쇠를 함께 보낸다", bool(s) and (s["args"] or {}).get("p_owner_key") == "host-key-abcdefghij", s))
check.append(("서버 함수가 없으면 예전 방식으로 넘어감", bool(s) and s["update"] == 1, s))
s = r["줄 비우기는 예전처럼 표에서 지운다"]
check.append(("줄 비우기는 예전처럼 표에서 지운다(관리자만)", bool(s) and s["deletes"] == 1 and s["col"] == "session_key", s))

rows = [{"name": x["name"], "ok": x["ok"], "extra": x["extra"]} for x in sync_rows]
rows += [{"name": n, "ok": o, "extra": "" if o else str(e)} for (n, o, e) in check]

fails = 0
for row in rows:
    print(("통과  " if row["ok"] else "실패  ") + row["name"] + ("" if row["ok"] else "  ← " + str(row["extra"])))
    if not row["ok"]:
        fails += 1
print(f"\n총 {len(rows)}개 · 실패 {fails}개")
