# -*- coding: utf-8 -*-
# 입금 계좌 서버 저장(app_settings) 앱 로직 자체 점검 — python3 로 실행
#   사용법: python3 supabase/테스트_입금계좌_서버저장_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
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
var _els = {};
var document = {
  getElementById(id){ if (!_els[id]) _els[id] = fakeEl(); return _els[id]; },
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
var confirm = function () { return true; };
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
  settingsRow: null,          // maybeSingle 이 돌려줄 값 { data, error }
  upsertReply: { data: null, error: null },
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    var r = fake.rpcReplies[name];
    if (typeof r === 'function') r = r(args);
    return Promise.resolve(r || { data: null, error: null });
  },
  channel: function () { return { on: function () { return this; }, subscribe: function () { return this; }, send: function () { return Promise.resolve(); } }; },
  from: function (table) {
    var q = {
      _table: table, _op: null, _eq: [],
      select: function (cols) { this._op = 'select'; this._cols = cols; return this; },
      order: function () { return this; },
      limit: function () { return this; },
      insert: function (rows) { fake.calls.push({ kind: 'insert', table: table, rows: rows }); return Promise.resolve({ data: null, error: null }); },
      upsert: function (rows, opts) { fake.calls.push({ kind: 'upsert', table: table, rows: rows, opts: opts }); return Promise.resolve(fake.upsertReply || { data: null, error: null }); },
      update: function () { this._op = 'update'; return this; },
      delete: function () { this._op = 'delete'; return this; },
      eq: function (col, val) { this._eq.push([col, val]); if (this._op === 'delete') fake.calls.push({ kind: 'delete', table: table, col: col, val: val }); return this; },
      maybeSingle: function () {
        fake.calls.push({ kind: 'maybeSingle', table: table, cols: this._cols, eq: this._eq });
        return Promise.resolve(fake.settingsRow || { data: null, error: null });
      },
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
function reset() {
  fake.calls.length = 0;
  fake.rpcReplies = {};
  fake.settingsRow = null;
  fake.upsertReply = { data: null, error: null };
  _store = {};
  logs.length = 0;
}
app.toast = function (m) { logs.push('toast:' + m); };
"""

SCENARIOS = {
    "서버 값 불러오기 성공": r"""
reset();
app.state.depositAccountInfo = '옛 로컬 계좌';
fake.settingsRow = { data: { value: '카카오뱅크 3333-01-111111 (예금주: 오건중)' }, error: null };
globalThis.__done = false;
app.loadDepositAccountFromCloud().then(function (r) { globalThis.__res = { ok: r, value: app.state.depositAccountInfo, calls: fake.calls }; globalThis.__done = true; });
""",
    "서버 표 없음(에러)이면 로컬 유지": r"""
reset();
app.state.depositAccountInfo = '로컬 계좌 그대로';
fake.settingsRow = { data: null, error: { message: "relation \"public.app_settings\" does not exist" } };
globalThis.__done = false;
app.loadDepositAccountFromCloud().then(function (r) { globalThis.__res = { ok: r, value: app.state.depositAccountInfo }; globalThis.__done = true; });
""",
    "서버에 행이 아직 없으면 로컬 유지": r"""
reset();
app.state.depositAccountInfo = '로컬 계좌 유지';
fake.settingsRow = { data: null, error: null };
globalThis.__done = false;
app.loadDepositAccountFromCloud().then(function (r) { globalThis.__res = { ok: r, value: app.state.depositAccountInfo }; globalThis.__done = true; });
""",
    "서버 값 빈 문자열이면 초기화": r"""
reset();
app.state.depositAccountInfo = '지워야 할 계좌';
fake.settingsRow = { data: { value: '' }, error: null };
globalThis.__done = false;
app.loadDepositAccountFromCloud().then(function (r) { globalThis.__res = { ok: r, value: app.state.depositAccountInfo }; globalThis.__done = true; });
""",
    "저장 성공(서버 upsert)": r"""
reset();
document.getElementById('adminDepositAccountInput').value = '  카카오뱅크 3333-01-222222 (예금주: 오건중)  ';
globalThis.__done = false;
app.saveDepositAccount().then(function () { globalThis.__res = { toasts: logs.slice(), calls: fake.calls, value: app.state.depositAccountInfo, stored: localStorage.getItem(STORAGE_KEY) }; globalThis.__done = true; });
""",
    "저장 실패(서버 에러) 안내": r"""
reset();
document.getElementById('adminDepositAccountInput').value = '국민은행 123456-01-234567 (예금주: 오건중)';
fake.upsertReply = { data: null, error: { message: "relation \"public.app_settings\" does not exist" } };
globalThis.__done = false;
app.saveDepositAccount().then(function () { globalThis.__res = { toasts: logs.slice(), calls: fake.calls, value: app.state.depositAccountInfo }; globalThis.__done = true; });
""",
    "충전 창 열면 서버 최신 값 확인": r"""
reset();
app.state.users = [{ id: 'c-client', name: '내담자B', role: 'client', coins: 0, email: 'b@x' }];
app.state.currentUser = 'c-client';
app.state.depositAccountInfo = '이 기기에 있던 계좌';
fake.settingsRow = { data: { value: '새 계좌 (다른 기기에서 저장)' }, error: null };
globalThis.__done = false;
app.openCoinChargeModal().then(function () {
  globalThis.__res = { value: app.state.depositAccountInfo, display: document.getElementById('chargeDepositAccountDisplay').textContent, calls: fake.calls };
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
    ok = drain()
    res[name] = json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None

checks = []
a = res["서버 값 불러오기 성공"]
checks.append(("서버 값을 상태에 반영", bool(a) and a["ok"] is True and a.get("value") == '카카오뱅크 3333-01-111111 (예금주: 오건중)'))
ms = [c for c in (a or {}).get("calls", []) if c["kind"] == "maybeSingle"]
checks.append(("app_settings 에서 key=deposit_account_info 조회", len(ms) == 1 and ms[0]["table"] == "app_settings" and ms[0]["eq"] == [["key", "deposit_account_info"]]))

b = res["서버 표 없음(에러)이면 로컬 유지"]
checks.append(("표 없음 에러에도 로컬 유지·예외 없음", bool(b) and b["ok"] is False and b["value"] == "로컬 계좌 그대로"))

c = res["서버에 행이 아직 없으면 로컬 유지"]
checks.append(("서버 행 없으면 로컬 유지", bool(c) and c["ok"] is False and c["value"] == "로컬 계좌 유지"))

d = res["서버 값 빈 문자열이면 초기화"]
checks.append(("서버 빈 값이면 안내 초기화", bool(d) and d["ok"] is True and d["value"] == ""))

e = res["저장 성공(서버 upsert)"]
ups = [x for x in (e or {}).get("calls", []) if x["kind"] == "upsert"]
ups_row = ups[0]["rows"][0] if ups and isinstance(ups[0].get("rows"), list) and ups[0]["rows"] else {}
checks.append(("로컬에도 저장(공백 제거)", bool(e) and e["value"] == "카카오뱅크 3333-01-222222 (예금주: 오건중)" and "카카오뱅크 3333-01-222222" in (e.get("stored") or "")))
checks.append(("app_settings 로 upsert(key/value/updated_at)", len(ups) == 1 and ups[0]["table"] == "app_settings"
              and ups_row.get("key") == "deposit_account_info"
              and ups_row.get("value") == "카카오뱅크 3333-01-222222 (예금주: 오건중)"
              and isinstance(ups_row.get("updated_at"), str) and len(ups_row.get("updated_at")) > 10))
checks.append(("성공 토스트 문구 정확", bool(e) and any(t == "toast:🏦 입금 계좌 안내가 모든 기기에 저장되었습니다." for t in e["toasts"])))

f = res["저장 실패(서버 에러) 안내"]
checks.append(("서버 실패 시 로컬 저장 유지", bool(f) and f["value"] == "국민은행 123456-01-234567 (예금주: 오건중)"))
checks.append(("서버 실패 토스트 문구 정확", bool(f) and any(t == "toast:이 기기에만 저장되었습니다. (서버 설정 확인 필요)" for t in f["toasts"])))

g = res["충전 창 열면 서버 최신 값 확인"]
checks.append(("충전 창 열면 서버 최신 계좌로 갱신·표시", bool(g) and g["value"] == "새 계좌 (다른 기기에서 저장)" and g["display"] == "새 계좌 (다른 기기에서 저장)"))

fails = 0
for name, ok in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        print("      ", json.dumps(res, ensure_ascii=False)[:1200])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
