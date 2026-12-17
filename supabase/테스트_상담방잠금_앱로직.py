import json, re, quickjs

html = open('/workspace/work/arcana-live/index.html', encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ──────────────────────────────────────────────
var window = globalThis;
function fakeEl() {
  return {
    classList: { add(){}, remove(){}, toggle(){ return false; }, contains(){ return true; } },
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
var fetch = function () { return Promise.resolve({ ok: true, json: function(){ return Promise.resolve({}); }, text: function(){ return Promise.resolve(''); } }); };
var logs = [];
var alert = function (m) { logs.push('alert:' + m); };
var confirmAnswer = true;
var confirm = function (m) { logs.push('confirm:' + m); return confirmAnswer; };
var Blob = function () {};
var URL = { createObjectURL: function () { return 'blob:x'; } };
window.addEventListener = function () {};
window.scrollTo = function () {};
window.matchMedia = function () { return { matches: false }; };
window.navigator = { standalone: false };
window.location = { hash: '', search: '', href: 'https://ddakdagury80-crypto.github.io/arcana-live/', hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/' };
var _rng = 0;
window.crypto = {
  randomUUID: function () { return '00000000-0000-4000-8000-0000000000aa'; },
  getRandomValues: function (arr) { for (var i = 0; i < arr.length; i++) { arr[i] = (_rng++ * 37 + 11) % 256; } return arr; }
};

// ── 서버(수파베이스) 흉내내기 ──────────────────────────────────────────
var fake = {
  calls: [],
  rpcReplies: {},
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    var r = fake.rpcReplies[name];
    if (typeof r === 'function') r = r(args);
    return Promise.resolve(r || { data: null, error: null });
  },
  channel: function () { return { on: function () { return this; }, subscribe: function () { return this; }, send: function () { return Promise.resolve(); } }; },
  from: function (table) {
    var q = {
      _table: table, _op: null,
      select: function () { this._op = 'select'; return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows) { fake.calls.push({ kind: 'upsert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      update: function () { this._op = 'update'; return this; },
      delete: function () { this._op = 'delete'; return this; },
      eq: function (col, val) { if (this._op === 'delete') fake.calls.push({ kind: 'delete', table: table, col: col, val: val }); return this; },
      then: function (res) { return Promise.resolve(this._op === 'select' ? { data: [], error: null } : { data: null, error: null }).then(res); }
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
function reset() { fake.calls.length = 0; fake.rpcReplies = {}; _store = {}; }
function callsOf(name) { return fake.calls.filter(function (c) { return c.kind === 'rpc' && c.name === name; }); }
// 화면 문구(toast)를 잡아 두려고 바꿔건다.
app.toast = function (m) { logs.push('toast:' + m); };
"""

SYNC_TESTS = r"""
// [1] 체험 계정의 평문 비밀번호가 코드 기본값에서 사라졌는지
(function () {
  var raw = JSON.stringify(DEFAULT_STATE.users);
  check('기본 상태에 비밀번호 없음', raw.indexOf('password') === -1, raw);
  check('기본 계정은 체험 2개만(가짜 관리자 제거)', DEFAULT_STATE.users.length === 2, raw);
  check('체험 계정 표시(demo:true)', DEFAULT_STATE.users.every(function (u) { return u.demo === true; }), raw);
})();

// [2] 예전 브라우저 저장소에 남은 체험 계정 비밀번호 제거
(function () {
  var merged = applyDemoFlags([
    { id: DEMO_ACCOUNT_IDS[0], name: '루나 타로', password: '1234', role: 'counselor' },
    { id: 'someone-real', name: '실제회원', password: 'abcd', role: 'client' }
  ]);
  check('체험 계정 password 삭제', merged[0].password === undefined, JSON.stringify(merged[0]));
  check('체험 계정 demo 표시', merged[0].demo === true);
  check('일반 회원은 그대로', merged[1].password === 'abcd' && !merged[1].demo);
})();

// [3] 방 열쇠 생성/보관
(function () {
  reset();
  var k1 = makeRoomOwnerKey();
  var k2 = makeRoomOwnerKey();
  check('열쇠 16바이트(32자) 생성', k1.length === 32, k1);
  check('열쇠는 매번 다름', k1 !== k2, k1 + ' / ' + k2);
  setRoomOwnerKey('room-A', k1);
  check('열쇠는 이 기기에만 보관', getRoomOwnerKey('room-A') === k1);
  forgetRoomOwnerKey('room-A');
  check('닫은 뒤 열쇠 삭제', getRoomOwnerKey('room-A') === '');
  reset();
})();

// [9] 체험 모드 판별
(function () {
  app.state.users = structuredClone(DEFAULT_STATE.users);
  app.state.currentUser = DEMO_ACCOUNT_IDS[0];
  check('체험 계정은 isDemoUser=true', app.isDemoUser() === true);
  app.state.users.push({ id: 'someone-real', name: '실제회원', role: 'counselor', coins: 0 });
  app.state.currentUser = 'someone-real';
  check('일반 회원은 isDemoUser=false', app.isDemoUser() === false);
  app.state.currentUser = null;
})();
"""

SAVED = {}
SCENARIOS = {
    "남의 방 닫기": r"""
reset();
setRoomOwnerKey('room-foreign', 'my-key-0001');
fake.rpcReplies['arcana_close_room'] = { data: { ok: false, reason: 'forbidden' }, error: null };
globalThis.__done = false;
app.closeRoomInCloud('room-foreign').then(function (r) { globalThis.__res = r; globalThis.__done = true; });
""",
    "주인 방 닫기": r"""
reset();
setRoomOwnerKey('room-mine', 'owner-key-0001');
fake.rpcReplies['arcana_close_room'] = { data: { ok: true, removed_chats: 3 }, error: null };
globalThis.__done = false;
app.closeRoomInCloud('room-mine').then(function (r) { globalThis.__res = r; globalThis.__done = true; });
""",
    "잠금 SQL 전 fallback": r"""
reset();
setRoomOwnerKey('room-legacy', 'owner-key-0002');
fake.rpcReplies['arcana_close_room'] = { data: null, error: { message: 'Could not find the function public.arcana_close_room(p_owner_key, p_room_id) in the schema cache' } };
globalThis.__done = false;
app.closeRoomInCloud('room-legacy').then(function (r) { globalThis.__res = r; globalThis.__done = true; });
""",
    "방 만들기 성공": r"""
reset();
fake.rpcReplies['arcana_create_room'] = { data: { ok: true, id: 'room-new' }, error: null };
globalThis.__done = false;
app.saveRoomToCloud({ id: 'room-new', title: '테스트 방', hostName: '상담사', hostId: 'user-1', category: '연애', price: 50, uprightOnly: false, spreads: [3], bgStyle: '#fff', bgImage: '' }, 'owner-key-0003').then(function (r) { globalThis.__res = r; globalThis.__done = true; });
""",
    "방 5개 초과": r"""
reset();
fake.rpcReplies['arcana_create_room'] = { data: { ok: false, reason: 'too_many_rooms' }, error: null };
globalThis.__done = false;
app.saveRoomToCloud({ id: 'room-9', title: 'x', hostName: 'y', hostId: 'z', category: 'c', price: 10, uprightOnly: false, spreads: [3], bgStyle: '#fff', bgImage: '' }, 'owner-key-0004').then(function (r) { globalThis.__res = r; globalThis.__done = true; });
""",
    "주인이 나가면 방 닫기": r"""
reset();
app.state.users = [{ id: 'c-host', name: '상담사A', role: 'counselor', coins: 0, email: 'a@x' }];
app.state.currentUser = 'c-host';
app.state.rooms = [{ id: 'room-host', title: '내 방', hostId: 'c-host', hostName: '상담사A', category: '연애', price: 50, spreads: [3], status: 'counseling', statusAt: '' }];
app.state.chats = { 'room-host': [] };
app.currentRoomId = 'room-host';
setRoomOwnerKey('room-host', 'host-key-1234567890');
fake.rpcReplies['arcana_close_room'] = { data: { ok: true, removed_chats: 1 }, error: null };
globalThis.__done = false;
app.exitRoomToLobby(true).then(function () {
  globalThis.__res = { rooms: app.state.rooms.length, key: getRoomOwnerKey('room-host'), closeCalls: callsOf('arcana_close_room') };
  globalThis.__done = true;
});
""",
    "체험 모드 방 닫기": r"""
reset();
app.state.users = structuredClone(DEFAULT_STATE.users);
app.state.currentUser = DEMO_ACCOUNT_IDS[0];
app.state.rooms = [{ id: 'room-demo', title: '체험방', hostId: DEMO_ACCOUNT_IDS[0], hostName: '루나 타로', category: '연애', price: 50, spreads: [3], status: 'counseling', statusAt: '' }];
app.state.chats = { 'room-demo': [] };
app.currentRoomId = 'room-demo';
globalThis.__done = false;
app.exitRoomToLobby(true).then(function () {
  globalThis.__res = { rooms: app.state.rooms.length, closeCalls: callsOf('arcana_close_room').length };
  globalThis.__done = true;
});
""",
    "내담자가 나가기": r"""
reset();
app.state.users = [{ id: 'c-client', name: '내담자B', role: 'client', coins: 0, email: 'b@x' }];
app.state.currentUser = 'c-client';
app.state.rooms = [{ id: 'room-other', title: '남의 방', hostId: 'c-host', hostName: '상담사A', category: '연애', price: 50, spreads: [3], status: 'counseling', statusAt: '' }];
app.state.chats = { 'room-other': [] };
app.currentRoomId = 'room-other';
globalThis.__done = false;
app.exitRoomToLobby(true).then(function () {
  globalThis.__res = {
    closeCalls: callsOf('arcana_close_room').length,
    tableDeletes: fake.calls.filter(function (c) { return c.kind === 'delete'; }).length,
    chatKept: !!(app.state.chats && app.state.chats['room-other'])
  };
  globalThis.__done = true;
});
""",
    "레거시 방(열쇠 없음) 닫기": r"""
reset();
app.state.users = [{ id: 'c-host2', name: '상담사C', role: 'counselor', coins: 0, email: 'c@x' }];
app.state.currentUser = 'c-host2';
app.state.rooms = [{ id: 'room-no-key', title: '옛 방', hostId: 'c-host2', hostName: '상담사C', category: '연애', price: 50, spreads: [3], status: 'waiting', statusAt: '' }];
app.state.chats = { 'room-no-key': [] };
app.currentRoomId = 'room-no-key';
fake.rpcReplies['arcana_close_room'] = { data: { ok: false, reason: 'forbidden' }, error: null };
globalThis.__logStart = logs.length;
globalThis.__done = false;
app.exitRoomToLobby(true).then(function () {
  globalThis.__res = { rooms: app.state.rooms.length, closeCalls: callsOf('arcana_close_room').length, toasts: logs.slice(globalThis.__logStart) };
  globalThis.__done = true;
});
""",
}

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)
ctx.eval(BASE)
ctx.eval(SYNC_TESTS)


def drain():
    for _ in range(500):
        if ctx.eval("globalThis.__done === true"):
            return True
        ctx.execute_pending_job()
    return False


for name, code in SCENARIOS.items():
    ctx.eval(code)
    ok = drain()
    SAVED[name] = json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None

r = SAVED
check = []
check.append(("남의 방 닫기 → 서버가 거부", r["남의 방 닫기"] and r["남의 방 닫기"]["ok"] is False and r["남의 방 닫기"]["reason"] == "forbidden"))
check.append(("주인 방 닫기 → 서버가 승인", r["주인 방 닫기"] and r["주인 방 닫기"]["ok"] is True))
check.append(("잠금 SQL 전에는 예전 방식으로 처리", r["잠금 SQL 전 fallback"] and r["잠금 SQL 전 fallback"]["ok"] is True and r["잠금 SQL 전 fallback"].get("legacy") is True))
check.append(("방 만들기 함수 호출 성공", r["방 만들기 성공"] and r["방 만들기 성공"]["ok"] is True))
check.append(("방 5개 초과 시 안내 문구", r["방 5개 초과"] and r["방 5개 초과"]["ok"] is False and "5개" in (r["방 5개 초과"].get("message") or "")))
t = r["주인이 나가면 방 닫기"]
check.append(("주인이 나가면 열쇠와 함께 서버 함수 호출", bool(t) and t["rooms"] == 0 and len(t["closeCalls"]) == 1
              and t["closeCalls"][0]["args"]["p_room_id"] == "room-host"
              and t["closeCalls"][0]["args"]["p_owner_key"] == "host-key-1234567890", ))
check.append(("닫은 방의 열쇠도 기기에서 삭제", bool(t) and t["key"] == ""))
d = r["체험 모드 방 닫기"]
check.append(("체험 모드 방은 서버를 건드리지 않음", bool(d) and d["rooms"] == 0 and d["closeCalls"] == 0))
c = r["내담자가 나가기"]
check.append(("내담자가 나가도 방은 지우지 않음", bool(c) and c["closeCalls"] == 0 and c["tableDeletes"] == 0 and c["chatKept"] is True))
lg = r["레거시 방(열쇠 없음) 닫기"]
legacy_msg = bool(lg) and any("열쇠가 없습니다" in m for m in lg["toasts"])
check.append(("열쇠 없는 옛 방은 안내 문구로 막힘", legacy_msg))

sync_rows = json.loads(ctx.eval("JSON.stringify(results)"))
rows = [{"name": x["name"], "ok": x["ok"], "extra": x["extra"]} for x in sync_rows]
rows += [{"name": n, "ok": o, "extra": ""} for (n, o) in check]

fails = 0
for row in rows:
    print(("통과  " if row["ok"] else "실패  ") + row["name"] + ("" if row["ok"] else "  ← " + str(row["extra"])))
    if not row["ok"]:
        fails += 1
print(f"\n총 {len(rows)}개 · 실패 {fails}개")
print("\n서버로 나간 호출 예시:", json.dumps(r["주인이 나가면 방 닫기"]["closeCalls"][0]["args"], ensure_ascii=False))
