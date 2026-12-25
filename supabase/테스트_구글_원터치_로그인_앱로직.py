# 구글 원터치 로그인(Supabase Auth OAuth) 연결 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_구글_원터치_로그인_앱로직.py
#
# 확인하는 것
#   · 로그인·회원가입 화면에 '구글 계정으로 바로 시작하기' 버튼이 있고, 카카오 한 줄 안내만 남았는지
#   · 버튼을 누르면 supabaseClient.auth.signInWithOAuth({ provider: 'google', options: { redirectTo } }) 를 부르는지
#   · 돌아온 주소(#access_token=... / #error=...)로 세션을 복구하고 주소창 토큰을 지우는지
#   · 구글 첫 로그인(profiles 행 없음)이면 client 역할로 행을 만들고 로비 입장용 회원이 되는지
#   · 기존 관리자(ddakdagury80@gmail.com, role='admin') 행은 건드리지 않는지
#   · 비밀번호 재설정 링크(type=recovery)는 기존 흐름에 맡기고 건드리지 않는지
#   · 가짜 모의 계정(@social.arcanalave.kr) 생성 경로(openSocialModal / confirmSocialLogin)가 계속 막혀 있는지
#   · 테스트 운영 중 실패 안내 문구가 나오는지

import json, re, quickjs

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
  getElementById(id){ return trackedEl(id); },
  querySelector(){ return null; },
  querySelectorAll(){ return []; },
  createElement(){ return fakeEl(); },
  head: { appendChild(){} },
  documentElement: null,
  body: fakeEl(),
  addEventListener(){}
};
// 실제 classList·textContent·스크롤 호출을 기억하는 요소(버튼 문구·카드 강조 확인용)
var _tracked = {};
function trackedEl(id) {
  if (!_tracked[id]) {
    var el = fakeEl();
    var classes = {};
    var attrs = {};
    el.id = id;
    el._classes = classes;
    el._attrs = attrs;
    el._scrolled = 0;
    el.classList = {
      add: function (c) { classes[c] = true; },
      remove: function (c) { delete classes[c]; },
      toggle: function (c, force) {
        if (force === undefined) { if (classes[c]) delete classes[c]; else classes[c] = true; }
        else if (force) classes[c] = true;
        else delete classes[c];
        return !!classes[c];
      },
      contains: function (c) { return !!classes[c]; }
    };
    el.setAttribute = function (k, v) { attrs[k] = String(v); };
    el.getAttribute = function (k) { return attrs[k] || null; };
    el.scrollIntoView = function () { el._scrolled++; };
    _tracked[id] = el;
  }
  return _tracked[id];
}
document.documentElement = fakeEl();
var _store = {};
var localStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_store, k) ? _store[k] : null; },
  setItem(k, v){ _store[k] = String(v); },
  removeItem(k){ delete _store[k]; }
};
var _ss = {};
var sessionStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_ss, k) ? _ss[k] : null; },
  setItem(k, v){ _ss[k] = String(v); },
  removeItem(k){ delete _ss[k]; }
};
var structuredClone = function (v) { return JSON.parse(JSON.stringify(v)); };
var setInterval = function () { return 1; };
var clearInterval = function () {};
var pendingTimers = [];
var setTimeout = function (fn) { pendingTimers.push(fn); return pendingTimers.length; };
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
var historyCalls = [];
window.history = { replaceState: function (state, title, url) { historyCalls.push(url); window.location.hash = ''; window.location.search = ''; } };
window.crypto = {
  randomUUID: function () { return '11111111-1111-4111-8111-111111111111'; },
  getRandomValues: function (arr) { for (var i = 0; i < arr.length; i++) arr[i] = 7; return arr; }
};

// ── 서버(수파베이스) 흉내내기 ──────────────────────────────────────────
var fake = {
  calls: [],
  session: null,
  anonSession: null,
  profilesRows: [],          // from('profiles').select() 가 돌려줄 행 목록
  oauthError: null,          // signInWithOAuth 가 돌려줄 error (없으면 성공: 브라우저 이동)
  setSessionError: null,
  oauthSession: null,        // setSession 이 만들어 줄 세션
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
      then: function (res) {
        var data = [];
        if (this._op === 'select' && table === 'profiles') data = fake.profilesRows || [];
        return Promise.resolve(this._op === 'select' ? { data: data, error: null } : { data: null, error: null }).then(res);
      }
    };
    return q;
  },
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
    if (typeof fake.onRpc === 'function') return Promise.resolve(fake.onRpc(name, args));
    return Promise.resolve(fake.rpcResult || { data: null, error: null });
  },
  auth: {
    getSession: function () { fake.calls.push({ kind: 'auth', name: 'getSession' }); return Promise.resolve({ data: { session: fake.session } }); },
    signInAnonymously: function () {
      fake.calls.push({ kind: 'auth', name: 'signInAnonymously' });
      fake.session = fake.anonSession;
      return Promise.resolve({ data: { user: fake.anonSession ? fake.anonSession.user : null, session: fake.anonSession }, error: null });
    },
    signInWithOAuth: function (opts) {
      fake.calls.push({ kind: 'auth', name: 'signInWithOAuth', opts: opts });
      if (fake.oauthError) return Promise.resolve({ data: null, error: fake.oauthError });
      return Promise.resolve({ data: { provider: 'google', url: 'https://bjtbsvzwlaycudlhtmmx.supabase.co/auth/v1/authorize?provider=google' }, error: null });
    },
    setSession: function (tokens) {
      fake.calls.push({ kind: 'auth', name: 'setSession', tokens: tokens });
      if (fake.setSessionError) return Promise.resolve({ data: null, error: fake.setSessionError });
      fake.session = fake.oauthSession;
      return Promise.resolve({ data: { user: fake.oauthSession ? fake.oauthSession.user : null, session: fake.oauthSession }, error: null });
    },
    exchangeCodeForSession: function (code) {
      fake.calls.push({ kind: 'auth', name: 'exchangeCodeForSession', code: code });
      return Promise.resolve({ data: { session: null }, error: { message: 'not used' } });
    },
    signInWithPassword: function () { return Promise.resolve({ data: null, error: { message: 'no' } }); },
    signUp: function () { return Promise.resolve({ data: null, error: { message: 'no' } }); },
    signOut: function () { fake.calls.push({ kind: 'auth', name: 'signOut' }); fake.session = null; return Promise.resolve({}); },
    onAuthStateChange: function () {}
  }
};
window.supabase = { createClient: function () { return fake; } };
var fetch = function () { return Promise.resolve({ ok: true, json: function(){ return Promise.resolve({}); }, text: function(){ return Promise.resolve(''); } }); };
"""

GOOGLE_SESSION = "{ user: { id: 'cccccccc-1111-4111-8111-cccccccccccc', is_anonymous: false, email: 'newuser@gmail.com', app_metadata: { provider: 'google', providers: ['google'] }, user_metadata: { full_name: '구글내담자', name: '구글내담자', email: 'newuser@gmail.com' } }, access_token: 'google-access', refresh_token: 'google-refresh' }"
ADMIN_SESSION = "{ user: { id: '3ee8d750-9b43-4b54-9097-5a09a1818242', is_anonymous: false, email: 'ddakdagury80@gmail.com', app_metadata: { provider: 'google', providers: ['google', 'email'] }, user_metadata: { full_name: '오건중', name: '오건중', email: 'ddakdagury80@gmail.com' } }, access_token: 'admin-access', refresh_token: 'admin-refresh' }"

BASE = r"""
var results = [];
function check(name, cond, extra) {
  results.push({ name: name, ok: Boolean(cond), extra: extra === undefined ? '' : String(extra) });
}
function reset() {
  fake.calls.length = 0;
  fake.session = null;
  fake.anonSession = null;
  fake.profilesRows = [];
  fake.oauthError = null;
  fake.setSessionError = null;
  fake.oauthSession = null;
  fake.rpcResult = null;
  fake.onRpc = null;
  window.location.hash = '';
  window.location.search = '';
  historyCalls.length = 0;
  pendingTimers.length = 0;
  _store = {};
  _ss = {};
  _tracked = {};
  arcanaSession = null;
  arcanaSessionPromise = null;
  logs.length = 0;
  app._googleLoggingIn = false;
  app._oauthJustSignedIn = false;
  app._oauthPendingRole = '';
  app._oauthSignupWelcomeRole = '';
  app._oauthExistingRoleNotice = '';
  app.authMode = 'login';
  app.registerRole = '';
  app.state.users = [];
  app.state.currentUser = null;
  app.adminUserId = null;
  app.toast = function (m) { logs.push('toast:' + m); };
}
function authCalls(name) { return fake.calls.filter(function (c) { return c.kind === 'auth' && c.name === name; }); }
function rpcCalls(name) { return fake.calls.filter(function (c) { return c.kind === 'rpc' && (!name || c.name === name); }); }
function upsertsOf(table) { return fake.calls.filter(function (c) { return c.kind === 'upsert' && c.table === table; }); }
function runTimers() { var list = pendingTimers.splice(0); for (var i = 0; i < list.length; i++) { try { list[i](); } catch (e) {} } }
app.toast = function (m) { logs.push('toast:' + m); };
"""

SCENARIOS = {
    "구글 버튼을 누르면 signInWithOAuth(google) 호출": r"""
reset();
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  var c = authCalls('signInWithOAuth');
  globalThis.__res = {
    calls: c.length,
    provider: c.length ? c[0].opts.provider : null,
    redirectTo: c.length && c[0].opts.options ? c[0].opts.options.redirectTo : null,
    toasts: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "signInWithOAuth 오류(provider 비활성)": r"""
reset();
fake.oauthError = { message: 'Unsupported provider: provider is not enabled' };
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  globalThis.__res = {
    calls: authCalls('signInWithOAuth').length,
    toasts: logs.slice(),
    locked: app._googleLoggingIn
  };
  globalThis.__done = true;
});
""",
    "돌아온 토큰으로 setSession 세션 복구 + 주소창 정리": r"""
reset();
window.location.hash = '#access_token=google-access&refresh_token=google-refresh&expires_in=3600&token_type=bearer&provider_token=gp';
fake.oauthSession = __GOOGLE__;
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) {
  globalThis.__res = {
    returned: s && s.user ? s.user.email : null,
    setTokens: (authCalls('setSession')[0] || {}).tokens || null,
    remembered: arcanaSession && arcanaSession.user ? arcanaSession.user.email : null,
    just: app._oauthJustSignedIn,
    history: historyCalls.slice(),
    hashLeft: window.location.hash,
    anon: authCalls('signInAnonymously').length
  };
  globalThis.__done = true;
});
""",
    "구글 첫 로그인(행 없음) → client 로 프로필 생성 + 로비 입장 회원": r"""
reset();
window.location.hash = '#access_token=google-access&refresh_token=google-refresh&token_type=bearer';
fake.oauthSession = __GOOGLE__;
fake.profilesRows = [];
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  var up = upsertsOf('profiles');
  globalThis.__res = {
    user: u,
    upserts: up.length,
    row: up.length ? up[0].rows[0] : null,
    currentUser: app.state.currentUser,
    localUser: (app.state.users || []).filter(function (x) { return x.id === 'cccccccc-1111-4111-8111-cccccccccccc'; }).length
  };
  globalThis.__done = true;
});
""",
    "구글 로그인 관리자(role=admin) 행은 그대로 유지": r"""
reset();
window.location.hash = '#access_token=admin-access&refresh_token=admin-refresh&token_type=bearer';
fake.oauthSession = __ADMIN__;
fake.profilesRows = [{ id: '3ee8d750-9b43-4b54-9097-5a09a1818242', email: 'ddakdagury80@gmail.com', nickname: '유진 대표', role: 'admin', coins: 5 }];
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  globalThis.__res = {
    role: u ? u.role : null,
    name: u ? u.name : null,
    upserts: upsertsOf('profiles').length,
    adminUserId: app.adminUserId,
    currentUser: app.state.currentUser
  };
  globalThis.__done = true;
});
""",
    "실패 리디렉션(access_denied) → 테스트 운영 중 안내": r"""
reset();
window.location.hash = '#error=access_denied&error_code=access_denied&error_description=Access+blocked';
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) {
  runTimers();
  globalThis.__res = {
    returned: s,
    set: authCalls('setSession').length,
    history: historyCalls.slice(),
    toasts: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "실패 리디렉션(provider 비활성) → 사용할 수 없음 안내": r"""
reset();
window.location.search = '?error=server_error&error_code=validation_failed&error_description=Unsupported+provider';
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) {
  runTimers();
  globalThis.__res = { returned: s, set: authCalls('setSession').length, toasts: logs.slice() };
  globalThis.__done = true;
});
""",
    "비밀번호 재설정 링크(type=recovery)는 건드리지 않음": r"""
reset();
window.location.hash = '#access_token=rec-access&refresh_token=rec-refresh&type=recovery&expires_in=3600';
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) {
  globalThis.__res = {
    returned: s,
    set: authCalls('setSession').length,
    history: historyCalls.slice(),
    hashLeft: window.location.hash
  };
  globalThis.__done = true;
});
""",
    "토큰 없는 평소 방문은 아무 것도 안 함": r"""
reset();
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) {
  globalThis.__res = { returned: s, authCount: fake.calls.length, history: historyCalls.slice() };
  globalThis.__done = true;
});
""",
    "모의 계정 생성 경로(openSocialModal/confirmSocialLogin)는 계속 차단": r"""
reset();
var r1 = app.openSocialModal('kakao');
var r2 = app.openSocialModal('google');
reset();
globalThis.__done = false;
app.confirmSocialLogin().then(function (r3) {
  globalThis.__res = {
    r1: r1, r2: r2, r3: r3,
    upserts: upsertsOf('profiles').length,
    toasts: logs.slice(),
    hashLeft: window.location.hash
  };
  globalThis.__done = true;
});
""",
    "회원가입 탭 유형 미선택 구글 클릭 차단": r"""
reset();
app.switchAuthMode('register');
app.registerRole = '';
app.updateGoogleAuthButton();
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  globalThis.__res = {
    oauthCalls: authCalls('signInWithOAuth').length,
    toasts: logs.slice(),
    pending: sessionStorage.getItem('arcana_oauth_pending_role'),
    counselorAttention: document.getElementById('roleCounselorBtn').classList.contains('is-need-attention'),
    clientAttention: document.getElementById('roleClientBtn').classList.contains('is-need-attention'),
    scrolled: document.getElementById('roleCounselorBtn')._scrolled,
    btnText: document.getElementById('googleOAuthLabel').textContent,
    awaitClass: document.getElementById('googleOAuthBtn').classList.contains('is-register-await'),
    stepHidden: document.getElementById('googleRoleStepNote').classList.contains('hidden')
  };
  globalThis.__done = true;
});
""",
    "회원가입 탭 타로 상담사 선택 문구·저장": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  var raw = sessionStorage.getItem('arcana_oauth_pending_role');
  var parsed = null;
  try { parsed = JSON.parse(raw); } catch (e) {}
  globalThis.__res = {
    label: document.getElementById('googleOAuthLabel').textContent,
    aria: document.getElementById('googleOAuthBtn').getAttribute('aria-label'),
    counselorClass: document.getElementById('googleOAuthBtn').classList.contains('is-register-counselor'),
    stepHidden: document.getElementById('googleRoleStepNote').classList.contains('hidden'),
    oauthCalls: authCalls('signInWithOAuth').length,
    pending: parsed && parsed.role
  };
  globalThis.__done = true;
});
""",
    "회원가입 탭 일반 내담자 선택 문구·저장": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('client');
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  var raw = sessionStorage.getItem('arcana_oauth_pending_role');
  var parsed = null;
  try { parsed = JSON.parse(raw); } catch (e) {}
  globalThis.__res = {
    label: document.getElementById('googleOAuthLabel').textContent,
    aria: document.getElementById('googleOAuthBtn').getAttribute('aria-label'),
    clientClass: document.getElementById('googleOAuthBtn').classList.contains('is-register-client'),
    stepHidden: document.getElementById('googleRoleStepNote').classList.contains('hidden'),
    oauthCalls: authCalls('signInWithOAuth').length,
    pending: parsed && parsed.role
  };
  globalThis.__done = true;
});
""",
    "로그인 탭 기존 문구 유지·유형 저장 안 함": r"""
reset();
app.switchAuthMode('login');
app.selectRegisterRole('counselor');
sessionStorage.setItem('arcana_oauth_pending_role', JSON.stringify({ role: 'client', at: Date.now() }));
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  globalThis.__res = {
    label: document.getElementById('googleOAuthLabel').textContent,
    stepHidden: document.getElementById('googleRoleStepNote').classList.contains('hidden'),
    oauthCalls: authCalls('signInWithOAuth').length,
    pending: sessionStorage.getItem('arcana_oauth_pending_role'),
    registerClass: document.getElementById('googleOAuthBtn').classList.contains('is-register-counselor')
  };
  globalThis.__done = true;
});
""",
    "신규 구글 가입(타로 상담사) RPC 로 counselor 전환": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var nowIso = new Date().toISOString();
var freshUser = { id: 'eeeeeeee-1111-4111-8111-eeeeeeeeeeee', is_anonymous: false, email: 'newcounselor@gmail.com', created_at: nowIso, app_metadata: { provider: 'google', providers: ['google'] }, user_metadata: { full_name: '구글상담사', name: '구글상담사', email: 'newcounselor@gmail.com' } };
fake.oauthSession = { user: freshUser, access_token: 'a', refresh_token: 'r' };
fake.profilesRows = [{ id: freshUser.id, email: freshUser.email, nickname: '구글상담사', role: 'client', coins: 0, created_at: nowIso }];
fake.onRpc = function (name, args) {
  if (name === 'arcana_set_my_initial_role') { fake.profilesRows[0].role = 'counselor'; return { data: { ok: true, role: 'counselor' }, error: null }; }
  return { data: null, error: null };
};
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  window.location.hash = '#access_token=a&refresh_token=r&token_type=bearer';
  return app.consumeOAuthCallback();
}).then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  var rc = rpcCalls('arcana_set_my_initial_role');
  globalThis.__res = {
    role: u ? u.role : null,
    rpcCount: rc.length,
    rpcRoleArg: rc.length ? rc[0].args.p_role : null,
    welcome: app._oauthSignupWelcomeRole,
    pendingLeft: sessionStorage.getItem('arcana_oauth_pending_role'),
    upserts: upsertsOf('profiles').length
  };
  globalThis.__done = true;
});
""",
    "기존 회원이 회원가입 탭에서 상담사 고르고 구글 로그인 → 역할 유지": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var oldUser = { id: 'ffffffff-1111-4111-8111-ffffffffffff', is_anonymous: false, email: 'oldclient@gmail.com', created_at: '2026-12-19T03:25:23.000Z', app_metadata: { provider: 'google', providers: ['google'] }, user_metadata: { full_name: '기존내담자', name: '기존내담자', email: 'oldclient@gmail.com' } };
fake.oauthSession = { user: oldUser, access_token: 'a', refresh_token: 'r' };
fake.profilesRows = [{ id: oldUser.id, email: oldUser.email, nickname: '기존내담자', role: 'client', coins: 0, created_at: '2026-12-19T03:25:23.000Z' }];
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  window.location.hash = '#access_token=a&refresh_token=r&token_type=bearer';
  return app.consumeOAuthCallback();
}).then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  globalThis.__res = {
    role: u ? u.role : null,
    rpcCount: rpcCalls('arcana_set_my_initial_role').length,
    notice: app._oauthExistingRoleNotice,
    welcome: app._oauthSignupWelcomeRole,
    upserts: upsertsOf('profiles').length
  };
  globalThis.__done = true;
});
""",
    "관리자 계정은 신규여도 역할 유지(RPC 0)": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var nowIso2 = new Date().toISOString();
var adminUser = { id: '3ee8d750-9b43-4b54-9097-5a09a1818242', is_anonymous: false, email: 'ddakdagury80@gmail.com', created_at: nowIso2, app_metadata: { provider: 'google', providers: ['google', 'email'] }, user_metadata: { full_name: '오건중', name: '오건중', email: 'ddakdagury80@gmail.com' } };
fake.oauthSession = { user: adminUser, access_token: 'a', refresh_token: 'r' };
fake.profilesRows = [{ id: adminUser.id, email: adminUser.email, nickname: '유진', role: 'admin', coins: 150, created_at: nowIso2 }];
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  window.location.hash = '#access_token=a&refresh_token=r&token_type=bearer';
  return app.consumeOAuthCallback();
}).then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  globalThis.__res = {
    role: u ? u.role : null,
    rpcCount: rpcCalls('arcana_set_my_initial_role').length,
    notice: app._oauthExistingRoleNotice,
    adminUserId: app.adminUserId,
    upserts: upsertsOf('profiles').length
  };
  globalThis.__done = true;
});
""",
    "신규 여도 RPC 거부면 client 유지": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var nowIso3 = new Date().toISOString();
var freshUser2 = { id: 'abababab-1111-4111-8111-abababababab', is_anonymous: false, email: 'newclient@gmail.com', created_at: nowIso3, app_metadata: { provider: 'google', providers: ['google'] }, user_metadata: { full_name: '구글신규', name: '구글신규', email: 'newclient@gmail.com' } };
fake.oauthSession = { user: freshUser2, access_token: 'a', refresh_token: 'r' };
fake.profilesRows = [{ id: freshUser2.id, email: freshUser2.email, nickname: '구글신규', role: 'client', coins: 0, created_at: nowIso3 }];
fake.rpcResult = { data: { ok: false, reason: 'too_old' }, error: null };
globalThis.__done = false;
app.startGoogleLogin().then(function () {
  window.location.hash = '#access_token=a&refresh_token=r&token_type=bearer';
  return app.consumeOAuthCallback();
}).then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  globalThis.__res = {
    role: u ? u.role : null,
    rpcCount: rpcCalls('arcana_set_my_initial_role').length,
    welcome: app._oauthSignupWelcomeRole
  };
  globalThis.__done = true;
});
""",
}

STATIC_TESTS = r"""
(function () {
  var hasBtn = /id="googleOAuthBtn"[^>]*onclick="app\.startGoogleLogin\(\)"/.test(html) || (html.indexOf('id="googleOAuthBtn"') >= 0 && html.indexOf('app.startGoogleLogin()') >= 0);
  check('로그인·회원가입 화면에 구글 원터치 버튼이 있다', hasBtn);
  check('버튼 문구가 "구글 계정으로 바로 시작하기"', html.indexOf('구글 계정으로 바로 시작하기') >= 0);
  check('버튼 안에 구글 G 로고(인라인 SVG)가 있다', html.indexOf('auth-google-mark') >= 0 && html.indexOf('class="auth-google-btn"') >= 0);
  check('예전 "카카오·구글 원터치 로그인은 준비 중" 박스는 없어졌다', html.split('<script>')[0].indexOf('카카오·구글 원터치 로그인은') === -1);
  check('카카오 원터치 로그인 준비 중 안내는 실제 카카오 버튼으로 바뀌었다', html.split('<script>')[0].indexOf('카카오 원터치 로그인은') === -1 && html.indexOf('id="kakaoOAuthBtn"') >= 0 && html.indexOf('app.startKakaoLogin()') >= 0);
  check('흰색/골드 테두리 버튼 스타일(auth-google-btn)이 있다', html.indexOf('#authScreen .auth-google-btn') >= 0 && html.indexOf('auth-google-btn {') >= 0);

  var start = String(app.startOAuthLogin);
  var startGoogle = String(app.startGoogleLogin);
  var startKakao = String(app.startKakaoLogin);
  check('공통 startOAuthLogin 이 signInWithOAuth 로 provider(인자)를 부른다',
    start.indexOf('signInWithOAuth') >= 0 && start.indexOf('provider: providerKey') >= 0);
  check('startGoogleLogin 은 google, startKakaoLogin 은 kakao 로 공통 로직을 부른다',
    startGoogle.indexOf("startOAuthLogin('google')") >= 0 && startKakao.indexOf("startOAuthLogin('kakao')") >= 0);
  check('redirectTo 는 현재 주소(origin + pathname)다',
    start.indexOf('redirectTo: window.location.origin + window.location.pathname') >= 0);
  check('공통 startOAuthLogin 은 비밀번호·다른 API 로 우회하지 않는다',
    start.indexOf('signInWithPassword') === -1 && start.indexOf('signUp') === -1);

  var consume = String(app.consumeOAuthCallback);
  check('consumeOAuthCallback 이 access_token/refresh_token 을 setSession 으로 복구한다',
    consume.indexOf('setSession') >= 0 && consume.indexOf('access_token') >= 0 && consume.indexOf('refresh_token') >= 0);
  check('consumeOAuthCallback 이 오류(error/error_description)를 처리한다',
    consume.indexOf('error_description') >= 0 && consume.indexOf('googleAuthErrorMessage') >= 0);
  check('consumeOAuthCallback 은 type=recovery 를 건너뛴다', consume.indexOf("type === 'recovery'") >= 0);
  check('돌아온 토큰을 localStorage/sessionStorage 에 직접 쓰지 않는다',
    consume.indexOf('localStorage') === -1 && consume.indexOf('sessionStorage') === -1 && start.indexOf('localStorage') === -1);
  check('주소창의 OAuth 토큰을 지우는 clearOAuthUrlParams 가 있다', html.indexOf('function clearOAuthUrlParams') >= 0 && consume.indexOf('clearOAuthUrlParams()') >= 0);
  check('detectSessionInUrl 은 꺼 둔 채(비밀번호 재설정 흐름 유지) 직접 처리한다',
    html.indexOf('detectSessionInUrl: false') >= 0);
  check('init 이 consumeOAuthCallback 을 ensureArcanaSession 보다 먼저 부른다',
    String(app.init).indexOf('consumeOAuthCallback()') >= 0 && String(app.init).indexOf('consumeOAuthCallback()') < String(app.init).indexOf('ensureArcanaSession()'));
  check('onAuthStateChange 가 실제 계정 SIGNED_IN 도 프로필로 입장시킨다',
    String(app.init).indexOf("event === 'SIGNED_IN'") >= 0 && String(app.init).indexOf('applyAccountSession') >= 0);
  check('applyAccountSession 이 ensureMyProfile 로 profiles 행을 확보한다',
    String(app.applyAccountSession).indexOf('ensureMyProfile') >= 0 && String(app.applyAccountSession).indexOf('buildUserFromProfile') >= 0);
  check('적대적 모의 계정 @social.arcanalave.kr 생성 경로는 막힌 채 유지',
    html.indexOf('@social.arcanalave.kr') === -1 || String(app.confirmSocialLogin).indexOf('toast') >= 0);
  check('confirmSocialLogin 은 여전히 차단(로컬 회원 추가 없음)',
    String(app.confirmSocialLogin).indexOf('준비 중') >= 0 && String(app.confirmSocialLogin).indexOf('save(') === -1);
  check('테스트 운영 중 안내 문구가 들어 있다', html.indexOf('현재 구글 로그인은 테스트 운영 중이에요. 일반 이메일 가입을 이용해 주세요.') >= 0);

  // ── 회원가입 탭 구글 가입 유형 안내 ──
  check('회원가입 탭 3단계 버튼 문구가 모두 있다',
    html.indexOf('위에서 유형 먼저 선택 후 구글 가입') >= 0
    && html.indexOf('구글로 타로 상담사 바로 가입하기') >= 0
    && html.indexOf('구글로 일반 내담자 바로 가입하기') >= 0);
  check('유형 미선택 차단 안내 문구가 있다',
    String(app.startOAuthLogin).indexOf("먼저 위에서 '타로 상담사' 또는 '일반 내담자'를 골라 주세요.") >= 0);
  check('단계 안내 한 줄(① 유형 → ② 구글·카카오)이 마크업에 있다',
    html.indexOf('① 위에서 유형 고르기 → ② 구글·카카오 버튼 누르기 (비밀번호 없이 끝)') >= 0);
  check('임시 가입 유형 키(arcana_oauth_pending_role)를 sessionStorage 에 썼다 지운다',
    html.indexOf("OAUTH_PENDING_ROLE_KEY = 'arcana_oauth_pending_role'") >= 0
    && String(app.consumeOAuthCallback).indexOf('readOAuthPendingRole') >= 0
    && String(app.consumeOAuthCallback).indexOf('clearOAuthPendingRole') >= 0
    && String(app.applyAccountSession).indexOf('takeOAuthPendingRole') >= 0);
  check('신규 상담사 역할 전환은 서버 RPC(arcana_set_my_initial_role)로만 요청한다',
    String(app.applyAccountSession).indexOf("rpc('arcana_set_my_initial_role'") >= 0
    && String(app.applyAccountSession).indexOf('isFreshSignupAccount') >= 0);
  check('구글 버튼 문구에 유형별 CSS 클래스가 있다',
    html.indexOf('.auth-google-btn.is-register-await') >= 0
    && html.indexOf('.auth-google-btn.is-register-counselor') >= 0
    && html.indexOf('.auth-google-btn.is-register-client') >= 0
    && html.indexOf('.reg-role-card.is-need-attention') >= 0);
})();
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval('var html = ' + json.dumps(html) + ';')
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
    code = code.replace('__GOOGLE__', GOOGLE_SESSION).replace('__ADMIN__', ADMIN_SESSION)
    ctx.eval(code)
    ok = drain()
    SAVED[name] = json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None

ctx.eval(STATIC_TESTS)
rows = json.loads(ctx.eval("JSON.stringify(results)"))

r = SAVED
checks = []
s = r['구글 버튼을 누르면 signInWithOAuth(google) 호출']
checks.append(('버튼 클릭 시 signInWithOAuth 를 한 번 부른다', bool(s) and s['calls'] == 1, s))
checks.append(('provider 는 google', bool(s) and s['provider'] == 'google', s))
checks.append(('redirectTo 는 라이브 주소(origin + pathname)', bool(s) and s['redirectTo'] == 'https://ddakdagury80-crypto.github.io/arcana-live/', s))
checks.append(('성공 시 오류 안내 없음', bool(s) and not s['toasts'], s))

s = r['signInWithOAuth 오류(provider 비활성)']
checks.append(('provider 비활성 오류면 사용자 안내 문구', bool(s) and any('구글 로그인을 사용할 수 없어요' in t for t in s['toasts']), s))
checks.append(('오류 뒤 다시 누를 수 있게 잠금이 풀린다', bool(s) and s['locked'] is False, s))

s = r['돌아온 토큰으로 setSession 세션 복구 + 주소창 정리']
checks.append(('돌아온 access_token·refresh_token 으로 setSession 을 부른다', bool(s) and (s['setTokens'] or {}).get('access_token') == 'google-access' and (s['setTokens'] or {}).get('refresh_token') == 'google-refresh', s))
checks.append(('세션이 복구되어 arcanaSession 에 들어간다', bool(s) and s['remembered'] == 'newuser@gmail.com', s))
checks.append(('구글 OAuth 로 돌아온 표시(_oauthJustSignedIn)가 선다', bool(s) and s['just'] is True, s))
checks.append(('주소창에서 OAuth 토큰 해시를 지운다', bool(s) and len(s['history']) == 1 and s['history'][0] == '/arcana-live/' and s['hashLeft'] == '', s))
checks.append(('돌아온 뒤 익명 로그인을 새로 하지 않는다', bool(s) and s['anon'] == 0, s))

s = r['구글 첫 로그인(행 없음) → client 로 프로필 생성 + 로비 입장 회원']
u = (s or {}).get('user') or {}
row = (s or {}).get('row') or {}
checks.append(('profiles 행이 없으면 client 역할로 새로 만든다', bool(s) and s['upserts'] == 1 and row.get('role') == 'client' and row.get('nickname') == '구글내담자', s))
checks.append(('새 구글 회원 id 는 Auth user.id', row.get('id') == 'cccccccc-1111-4111-8111-cccccccccccc', row))
checks.append(('앱 회원은 client 역할로 로비 입장 상태가 된다', u.get('role') == 'client' and (s or {}).get('currentUser') == 'cccccccc-1111-4111-8111-cccccccccccc' and (s or {}).get('localUser') == 1, s))

s = r['구글 로그인 관리자(role=admin) 행은 그대로 유지']
checks.append(('관리자 프로필 행은 고치지 않는다(upsert 0회)', bool(s) and s['upserts'] == 0, s))
checks.append(('관리자는 admin 역할 그대로 입장한다', bool(s) and s['role'] == 'admin' and s['adminUserId'] == '3ee8d750-9b43-4b54-9097-5a09a1818242', s))

s = r['실패 리디렉션(access_denied) → 테스트 운영 중 안내']
checks.append(('access_denied 리디렉션이면 테스트 운영 중 안내', bool(s) and any('현재 구글 로그인은 테스트 운영 중이에요. 일반 이메일 가입을 이용해 주세요.' in t for t in s['toasts']), s))
checks.append(('실패 리디렉션에서는 setSession 을 부르지 않는다', bool(s) and s['set'] == 0 and s['returned'] is None, s))
checks.append(('실패 리디렉션 뒤에도 주소창 흔적을 지운다', bool(s) and s['history'] == ['/arcana-live/'], s))

s = r['실패 리디렉션(provider 비활성) → 사용할 수 없음 안내']
checks.append(('provider 비활성 리디렉션이면 사용할 수 없음 안내', bool(s) and any('지금은 구글 로그인을 사용할 수 없어요' in t for t in s['toasts']), s))

s = r['비밀번호 재설정 링크(type=recovery)는 건드리지 않음']
checks.append(('type=recovery 해시는 소비하지 않는다', bool(s) and s['returned'] is None and s['set'] == 0 and s['history'] == [], s))
checks.append(('type=recovery 해시를 주소창에 그대로 둔다', bool(s) and s['hashLeft'].startswith('#access_token=rec-access'), s))

s = r['토큰 없는 평소 방문은 아무 것도 안 함']
checks.append(('평소 방문에서는 auth 호출·주소 변경이 없다', bool(s) and s['returned'] is None and s['authCount'] == 0 and s['history'] == [], s))

s = r['모의 계정 생성 경로(openSocialModal/confirmSocialLogin)는 계속 차단']
checks.append(('openSocialModal 은 계속 차단(준비 중 안내, false)', bool(s) and s['r1'] is False and s['r2'] is False, s))
checks.append(('confirmSocialLogin 은 계속 차단(false, 프로필 생성 0회)', bool(s) and s['r3'] is False and s['upserts'] == 0, s))
checks.append(('confirmSocialLogin 안내에 준비 중 문구', bool(s) and any('준비 중' in t for t in s['toasts']), s))

s = r['회원가입 탭 유형 미선택 구글 클릭 차단']
checks.append(('유형 없이 구글 버튼을 누르면 signInWithOAuth 를 부르지 않는다', bool(s) and s['oauthCalls'] == 0, s))
checks.append(('유형 먼저 고르라는 안내 토스트가 뜬다', bool(s) and any("먼저 위에서 '타로 상담사' 또는 '일반 내담자'를 골라 주세요." in t for t in s['toasts']), s))
checks.append(('두 유형 카드가 잠깐 강조되고 그 위치로 스크롤한다', bool(s) and s['counselorAttention'] and s['clientAttention'] and s['scrolled'] >= 1, s))
checks.append(('미선택 상태 버튼 문구는 "위에서 유형 먼저 선택 후 구글 가입"', bool(s) and s['btnText'] == '위에서 유형 먼저 선택 후 구글 가입' and s['awaitClass'], s))
checks.append(('회원가입 탭에서 단계 안내가 보인다', bool(s) and s['stepHidden'] is False, s))
checks.append(('차단됐으니 임시 가입 유형을 저장하지 않는다', bool(s) and s['pending'] is None, s))

s = r['회원가입 탭 타로 상담사 선택 문구·저장']
checks.append(('타로 상담사 선택 시 버튼 문구가 바뀐다', bool(s) and s['label'] == '구글로 타로 상담사 바로 가입하기' and s['aria'] == '구글로 타로 상담사 바로 가입하기', s))
checks.append(('타로 상담사 선택 시 금박·보라 강조 클래스가 붙는다', bool(s) and s['counselorClass'], s))
checks.append(('타로 상담사 선택 시 signInWithOAuth 를 부른다', bool(s) and s['oauthCalls'] == 1, s))
checks.append(('타로 상담사를 임시 키에 저장한다', bool(s) and s['pending'] == 'counselor', s))

s = r['회원가입 탭 일반 내담자 선택 문구·저장']
checks.append(('일반 내담자 선택 시 버튼 문구가 바뀐다', bool(s) and s['label'] == '구글로 일반 내담자 바로 가입하기' and s['aria'] == '구글로 일반 내담자 바로 가입하기', s))
checks.append(('일반 내담자 선택 시 흰색·금박 클래스가 붙는다', bool(s) and s['clientClass'], s))
checks.append(('일반 내담자 선택 시 signInWithOAuth 를 부른다', bool(s) and s['oauthCalls'] == 1, s))
checks.append(('일반 내담자를 임시 키에 저장한다', bool(s) and s['pending'] == 'client', s))

s = r['로그인 탭 기존 문구 유지·유형 저장 안 함']
checks.append(('로그인 탭에서는 기존 문구 "구글 계정으로 바로 시작하기" 그대로', bool(s) and s['label'] == '구글 계정으로 바로 시작하기', s))
checks.append(('로그인 탭에서는 유형 없이도 바로 signInWithOAuth 를 부른다', bool(s) and s['oauthCalls'] == 1, s))
checks.append(('로그인 탭에서는 단계 안내를 숨기고 임시 유형도 지운다', bool(s) and s['stepHidden'] is True and s['pending'] is None and s['registerClass'] is False, s))

s = r['신규 구글 가입(타로 상담사) RPC 로 counselor 전환']
checks.append(('신규 가입(5분 이내)이 타로 상담사를 고르면 RPC 로 counselor 가 된다', bool(s) and s['role'] == 'counselor' and s['rpcCount'] == 1 and s['rpcRoleArg'] == 'counselor', s))
checks.append(('전환 뒤 상담사 가입 환영 표시가 서고 임시 키는 비워진다', bool(s) and s['welcome'] == 'counselor' and s['pendingLeft'] is None, s))

s = r['기존 회원이 회원가입 탭에서 상담사 고르고 구글 로그인 → 역할 유지']
checks.append(('기존 회원은 타로 상담사를 골라도 client 역할을 그대로 유지한다', bool(s) and s['role'] == 'client' and s['rpcCount'] == 0, s))
checks.append(('기존 회원 안내 문구에 기존 유형(일반 내담자) 유지가 적힌다', bool(s) and '기존 유형(일반 내담자)' in (s.get('notice') or ''), s))

s = r['관리자 계정은 신규여도 역할 유지(RPC 0)']
checks.append(('관리자는 pending 과 무관하게 admin 유지·RPC 0회', bool(s) and s['role'] == 'admin' and s['rpcCount'] == 0 and s['adminUserId'] == '3ee8d750-9b43-4b54-9097-5a09a1818242', s))
checks.append(('관리자에게는 기존 유형(관리자) 유지 안내가 적힌다', bool(s) and '기존 유형(관리자)' in (s.get('notice') or ''), s))

s = r['신규 여도 RPC 거부면 client 유지']
checks.append(('서버 RPC 가 거부하면 client 로 남는다', bool(s) and s['role'] == 'client' and s['rpcCount'] == 1, s))

for (name, ok, extra) in checks:
    rows.append({"name": name, "ok": bool(ok), "extra": "" if ok else str(extra)})

fails = 0
for row in rows:
    print(("통과  " if row["ok"] else "실패  ") + row["name"] + ("" if row["ok"] else "  ← " + str(row["extra"])))
    if not row["ok"]:
        fails += 1
print(f"\n총 {len(rows)}개 · 실패 {fails}개")
