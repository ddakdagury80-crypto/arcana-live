# 카카오 원터치 로그인(실제 버튼·처음 가입 유형 연동·이메일 없는 카카오 계정) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_카카오_원터치_로그인_앱로직.py
#
# 확인하는 것
#   · 로그인·회원가입 화면에 카카오 노란색(#FEE500) 버튼(#kakaoOAuthBtn)이 있고, 말풍선 아이콘·#191919 글자가 들어 있는지
#   · 예전 '카카오 원터치 로그인은 준비 중이에요.' 안내가 실제 버튼으로 바뀌었는지
#   · 카카오 버튼을 누르면 supabaseClient.auth.signInWithOAuth({ provider: 'kakao', options: { redirectTo } }) 를 부르는지
#   · 회원가입 탭에서 유형 미선택이면 이동을 막고(토스트·카드 강조·스크롤) 유형별로 문구가 실시간 바뀌는지
#   · 고른 가입 유형을 구글과 같은 sessionStorage 키에 저장하고 돌아와 RPC(arcana_set_my_initial_role)로 1회 반영하는지
#   · 카카오 계정에 이메일이 없어도(null/undefined/'') 콜백·프로필 생성·닉네임 표시가 오류 없이 되는지
#   · 이메일·이름이 모두 없으면 '카카오회원'으로 안전하게 대신하는지
#   · 카카오 오류 리디렉션(취소·거부)이 카카오 전용 한국어 안내로 바뀌는지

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
    el.disabled = false;
    el.classList = {
      add: function (c) { classes[c] = true; },
      remove: function () { for (var ci = 0; ci < arguments.length; ci++) delete classes[arguments[ci]]; },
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
  profilesRows: [],
  oauthError: null,
  setSessionError: null,
  oauthSession: null,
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
      var prov = opts && opts.provider ? opts.provider : 'google';
      return Promise.resolve({ data: { provider: prov, url: 'https://bjtbsvzwlaycudlhtmmx.supabase.co/auth/v1/authorize?provider=' + prov }, error: null });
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
  app._oauthProvider = '';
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
    "로그인 탭 카카오 버튼 클릭 → signInWithOAuth(kakao)": r"""
reset();
app.switchAuthMode('login');
globalThis.__done = false;
var labelBefore = document.getElementById('kakaoOAuthLabel').textContent;
var ariaBefore = document.getElementById('kakaoOAuthBtn').getAttribute('aria-label');
app.startKakaoLogin().then(function () {
  var c = authCalls('signInWithOAuth');
  globalThis.__res = {
    calls: c.length,
    provider: c.length ? c[0].opts.provider : null,
    redirectTo: c.length && c[0].opts.options ? c[0].opts.options.redirectTo : null,
    toasts: logs.slice(),
    label: labelBefore,
    aria: ariaBefore,
    pending: sessionStorage.getItem('arcana_oauth_pending_role'),
    hint: sessionStorage.getItem('arcana_oauth_last_provider'),
    disabled: document.getElementById('kakaoOAuthBtn').disabled
  };
  globalThis.__done = true;
});
""",
    "회원가입 탭 유형 미선택 카카오 클릭 차단": r"""
reset();
app.switchAuthMode('register');
app.registerRole = '';
app.updateGoogleAuthButton();
var labelBefore = document.getElementById('kakaoOAuthLabel').textContent;
globalThis.__done = false;
app.startKakaoLogin().then(function () {
  globalThis.__res = {
    oauthCalls: authCalls('signInWithOAuth').length,
    toasts: logs.slice(),
    pending: sessionStorage.getItem('arcana_oauth_pending_role'),
    hint: sessionStorage.getItem('arcana_oauth_last_provider'),
    counselorAttention: document.getElementById('roleCounselorBtn').classList.contains('is-need-attention'),
    clientAttention: document.getElementById('roleClientBtn').classList.contains('is-need-attention'),
    scrolled: document.getElementById('roleCounselorBtn')._scrolled,
    label: labelBefore,
    awaitClass: document.getElementById('kakaoOAuthBtn').classList.contains('is-register-await')
  };
  globalThis.__done = true;
});
""",
    "회원가입 탭 타로 상담사 선택 카카오 문구·저장": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var labelBefore = document.getElementById('kakaoOAuthLabel').textContent;
var ariaBefore = document.getElementById('kakaoOAuthBtn').getAttribute('aria-label');
globalThis.__done = false;
app.startKakaoLogin().then(function () {
  var raw = sessionStorage.getItem('arcana_oauth_pending_role');
  var parsed = null;
  try { parsed = JSON.parse(raw); } catch (e) {}
  var c = authCalls('signInWithOAuth');
  globalThis.__res = {
    label: labelBefore,
    aria: ariaBefore,
    counselorClass: document.getElementById('kakaoOAuthBtn').classList.contains('is-register-counselor'),
    awaitClass: document.getElementById('kakaoOAuthBtn').classList.contains('is-register-await'),
    oauthCalls: c.length,
    provider: c.length ? c[0].opts.provider : null,
    pending: parsed && parsed.role,
    hint: sessionStorage.getItem('arcana_oauth_last_provider')
  };
  globalThis.__done = true;
});
""",
    "회원가입 탭 일반 내담자 선택 카카오 문구·저장": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('client');
var labelBefore = document.getElementById('kakaoOAuthLabel').textContent;
var ariaBefore = document.getElementById('kakaoOAuthBtn').getAttribute('aria-label');
globalThis.__done = false;
app.startKakaoLogin().then(function () {
  var raw = sessionStorage.getItem('arcana_oauth_pending_role');
  var parsed = null;
  try { parsed = JSON.parse(raw); } catch (e) {}
  var c = authCalls('signInWithOAuth');
  globalThis.__res = {
    label: labelBefore,
    aria: ariaBefore,
    clientClass: document.getElementById('kakaoOAuthBtn').classList.contains('is-register-client'),
    oauthCalls: c.length,
    provider: c.length ? c[0].opts.provider : null,
    pending: parsed && parsed.role
  };
  globalThis.__done = true;
});
""",
    "탭·유형에 따른 카카오 버튼 문구 실시간 변경": r"""
reset();
app.switchAuthMode('login');
var loginLabel = document.getElementById('kakaoOAuthLabel').textContent;
app.switchAuthMode('register');
var regAwaitLabel = document.getElementById('kakaoOAuthLabel').textContent;
var regAwaitClass = document.getElementById('kakaoOAuthBtn').classList.contains('is-register-await');
app.selectRegisterRole('counselor');
var counselorLabel = document.getElementById('kakaoOAuthLabel').textContent;
app.selectRegisterRole('client');
var clientLabel = document.getElementById('kakaoOAuthLabel').textContent;
app.selectRegisterRole('');
var backAwaitLabel = document.getElementById('kakaoOAuthLabel').textContent;
app.switchAuthMode('login');
globalThis.__res = {
  loginLabel: loginLabel, regAwaitLabel: regAwaitLabel, regAwaitClass: regAwaitClass,
  counselorLabel: counselorLabel, clientLabel: clientLabel, backAwaitLabel: backAwaitLabel,
  loginCleared: !document.getElementById('kakaoOAuthBtn').classList.contains('is-register-await') && !document.getElementById('kakaoOAuthBtn').classList.contains('is-register-counselor') && !document.getElementById('kakaoOAuthBtn').classList.contains('is-register-client')
};
globalThis.__done = true;
""",
    "이메일 없는 카카오 콜백(닉네임 있음) → 프로필 생성·입장 안전": r"""
reset();
window.location.hash = '#access_token=kakao-access&refresh_token=kakao-refresh&token_type=bearer';
fake.oauthSession = { user: { id: 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa', is_anonymous: false, email: null, app_metadata: { provider: 'kakao', providers: ['kakao'] }, user_metadata: { nickname: '달빛여우', provider: 'kakao' } }, access_token: 'kakao-access', refresh_token: 'kakao-refresh' };
fake.profilesRows = [];
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  var up = upsertsOf('profiles');
  globalThis.__res = {
    user: u,
    upserts: up.length,
    row: up.length ? up[0].rows[0] : null,
    currentUser: app.state.currentUser,
    localUser: (app.state.users || []).filter(function (x) { return x.id === 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa'; }).length,
    provider: app._oauthProvider,
    summary: app.lobbyUserSummary(u),
    tokenSet: (authCalls('setSession')[0] || {}).tokens || null
  };
  globalThis.__done = true;
});
""",
    "이메일·이름 모두 없는 카카오 콜백 → '카카오회원' 대체": r"""
reset();
window.location.hash = '#access_token=kakao-access&refresh_token=kakao-refresh&token_type=bearer';
fake.oauthSession = { user: { id: 'bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb', is_anonymous: false, app_metadata: { provider: 'kakao', providers: ['kakao'] }, user_metadata: {} }, access_token: 'kakao-access', refresh_token: 'kakao-refresh' };
fake.profilesRows = [];
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  var up = upsertsOf('profiles');
  globalThis.__res = {
    user: u,
    upserts: up.length,
    row: up.length ? up[0].rows[0] : null,
    summary: app.lobbyUserSummary(u),
    currentUser: app.state.currentUser
  };
  globalThis.__done = true;
});
""",
    "카카오 메타데이터 이름 3종·이메일 없음 표시": r"""
reset();
function mk(meta) {
  return app.buildUserFromProfile({}, { id: 'x', email: null, app_metadata: { provider: 'kakao' }, user_metadata: meta });
}
var byNick = mk({ nickname: '닉네임값', provider: 'kakao' });
var byFull = mk({ full_name: '풀네임값', provider: 'kakao' });
var byName = mk({ name: '이름값', provider: 'kakao' });
var none = mk({});
var undefEmail = app.buildUserFromProfile({}, { id: 'x', app_metadata: { provider: 'kakao' }, user_metadata: { name: '이름값' } });
globalThis.__res = {
  nick: byNick.name, full: byFull.name, name: byName.name, none: none.name,
  email: byName.email, undefEmail: undefEmail.email,
  summary: app.lobbyUserSummary(byName), summaryNone: app.lobbyUserSummary(none)
};
globalThis.__done = true;
""",
    "이메일 없는 카카오 신규 가입(타로 상담사) → RPC 1회 counselor": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var nowIso = new Date().toISOString();
var fresh = { id: 'cccccccc-2222-4222-8222-cccccccccccc', is_anonymous: false, email: null, created_at: nowIso, app_metadata: { provider: 'kakao', providers: ['kakao'] }, user_metadata: { nickname: '카카오상담사', provider: 'kakao' } };
fake.oauthSession = { user: fresh, access_token: 'a', refresh_token: 'r' };
fake.profilesRows = [{ id: fresh.id, email: null, nickname: '카카오상담사', role: 'client', coins: 0, created_at: nowIso }];
fake.onRpc = function (name, args) {
  if (name === 'arcana_set_my_initial_role') { fake.profilesRows[0].role = 'counselor'; return { data: { ok: true, role: 'counselor' }, error: null }; }
  return { data: null, error: null };
};
globalThis.__done = false;
app.startKakaoLogin().then(function () {
  window.location.hash = '#access_token=a&refresh_token=r&token_type=bearer';
  return app.consumeOAuthCallback();
}).then(function (s) { return app.applyAccountSession(s); }).then(function (u) {
  var rc = rpcCalls('arcana_set_my_initial_role');
  globalThis.__res = {
    role: u ? u.role : null,
    name: u ? u.name : null,
    email: u ? u.email : null,
    rpcCount: rc.length,
    rpcRoleArg: rc.length ? rc[0].args.p_role : null,
    welcome: app._oauthSignupWelcomeRole,
    pendingLeft: sessionStorage.getItem('arcana_oauth_pending_role'),
    hintLeft: sessionStorage.getItem('arcana_oauth_last_provider'),
    provider: app._oauthProvider,
    upserts: upsertsOf('profiles').length
  };
  globalThis.__done = true;
});
""",
    "이메일 없는 카카오 기존 회원(5분 지난 계정) → 상담사 선택해도 역할 유지": r"""
reset();
app.switchAuthMode('register');
app.selectRegisterRole('counselor');
var oldIso = '2026-12-19T03:25:23.000Z';
var oldUser = { id: 'dddddddd-2222-4222-8222-dddddddddddd', is_anonymous: false, email: null, created_at: oldIso, app_metadata: { provider: 'kakao', providers: ['kakao'] }, user_metadata: { nickname: '옛카카오회원', provider: 'kakao' } };
fake.oauthSession = { user: oldUser, access_token: 'a', refresh_token: 'r' };
fake.profilesRows = [{ id: oldUser.id, email: null, nickname: '옛카카오회원', role: 'client', coins: 0, created_at: oldIso }];
globalThis.__done = false;
app.startKakaoLogin().then(function () {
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
    "카카오 오류 콜백(취소·거부) → 카카오 전용 한국어 안내": r"""
reset();
sessionStorage.setItem('arcana_oauth_last_provider', 'kakao');
window.location.hash = '#error=access_denied&error_code=access_denied&error_description=Access+denied';
globalThis.__done = false;
app.consumeOAuthCallback().then(function (s) {
  runTimers();
  globalThis.__res = {
    returned: s,
    set: authCalls('setSession').length,
    history: historyCalls.slice(),
    toasts: logs.slice(),
    hintLeft: sessionStorage.getItem('arcana_oauth_last_provider')
  };
  globalThis.__done = true;
});
""",
    "카카오 로그인 화면에서 뒤로 가기 복귀 → 버튼 잠금 해제": r"""
reset();
app._googleLoggingIn = true;
document.getElementById('kakaoOAuthBtn').disabled = true;
document.getElementById('googleOAuthBtn').disabled = true;
app.resetOAuthButtonLocksOnReturn();
globalThis.__res = {
  locked: app._googleLoggingIn,
  kakaoDisabled: document.getElementById('kakaoOAuthBtn').disabled,
  googleDisabled: document.getElementById('googleOAuthBtn').disabled
};
globalThis.__done = true;
""",
    "카카오 signInWithOAuth 오류(provider 비활성) 안내·잠금 해제": r"""
reset();
fake.oauthError = { message: 'Unsupported provider: provider is not enabled' };
globalThis.__done = false;
app.startKakaoLogin().then(function () {
  globalThis.__res = {
    toasts: logs.slice(),
    locked: app._googleLoggingIn,
    disabled: document.getElementById('kakaoOAuthBtn').disabled,
    calls: authCalls('signInWithOAuth').length
  };
  globalThis.__done = true;
});
""",
}

STATIC_TESTS = r"""
(function () {
  var ui = html.split('<script>')[0];
  var hasBtn = /id="kakaoOAuthBtn"[^>]*onclick="app\.startKakaoLogin\(\)"/.test(html);
  check('카카오 원터치 버튼(#kakaoOAuthBtn)이 startKakaoLogin 으로 연결돼 있다', hasBtn);
  check('카카오 버튼에 auth-kakao-btn 클래스가 있다', html.indexOf('class="auth-kakao-btn"') >= 0);
  check('카카오 말풍선 아이콘(인라인 SVG, #191919)이 버튼 안에 있다',
    html.indexOf('auth-kakao-mark') >= 0 && html.indexOf('fill="#191919"') >= 0 && /auth-kakao-mark[\s\S]{0,400}<svg/.test(html));
  check('카카오 노란색(#FEE500)과 글자색(#191919) 스타일이 있다',
    html.indexOf('#authScreen .auth-kakao-btn') >= 0 && html.indexOf('background: #FEE500') >= 0 && html.indexOf('color: #191919') >= 0);
  check('예전 "카카오 원터치 로그인은 준비 중" 안내는 화면에서 없어졌다', ui.indexOf('카카오 원터치 로그인은') === -1 && ui.indexOf('auth-social-note') === -1);
  check('구글 버튼 아래(또는 같은 auth-social 안)에 카카오 버튼이 있다',
    ui.indexOf('id="googleOAuthBtn"') >= 0 && ui.indexOf('id="kakaoOAuthBtn"') > ui.indexOf('id="googleOAuthBtn"')
    && ui.indexOf('id="kakaoOAuthBtn"') < ui.indexOf('id="authDemoBox"'));
  check('로그인·회원가입 문구 3종이 코드에 있다',
    html.indexOf('카카오로 바로 시작하기') >= 0
    && html.indexOf('타로 상담사로 카카오 바로 가입하기') >= 0
    && html.indexOf('일반 내담자로 카카오 바로 가입하기') >= 0);
  check('회원가입 단계 안내가 구글·카카오 두 버튼을 안내한다',
    html.indexOf('① 위에서 유형 고르기 → ② 구글·카카오 버튼 누르기 (비밀번호 없이 끝)') >= 0);
  check('유형별 카카오 버튼 CSS 클래스(is-register-await/counselor/client)가 있다',
    html.indexOf('#authScreen .auth-kakao-btn.is-register-await') >= 0
    && html.indexOf('#authScreen .auth-kakao-btn.is-register-counselor') >= 0
    && html.indexOf('#authScreen .auth-kakao-btn.is-register-client') >= 0);

  var start = String(app.startOAuthLogin);
  var startKakao = String(app.startKakaoLogin);
  var startGoogle = String(app.startGoogleLogin);
  check('startKakaoLogin 은 공통 startOAuthLogin(kakao) 을 부른다', startKakao.indexOf("startOAuthLogin('kakao')") >= 0);
  check('구글도 같은 공통 로직(startOAuthLogin)을 쓴다', startGoogle.indexOf("startOAuthLogin('google')") >= 0);
  check('공통 로직이 signInWithOAuth 로 provider 를 넘긴다',
    start.indexOf('signInWithOAuth') >= 0 && start.indexOf('provider: providerKey') >= 0 && start.indexOf("provider === 'kakao'") >= 0);
  check('redirectTo 는 현재 주소(origin + pathname)다', start.indexOf('redirectTo: window.location.origin + window.location.pathname') >= 0);
  check('공통 로직은 비밀번호·다른 API 로 우회하지 않는다',
    start.indexOf('signInWithPassword') === -1 && start.indexOf('signUp') === -1 && start.indexOf('localStorage') === -1);
  check('유형 미선택 차단 안내 문구·카드 강조가 공통 로직에 있다',
    start.indexOf("먼저 위에서 '타로 상담사' 또는 '일반 내담자'를 골라 주세요.") >= 0 && start.indexOf('highlightRegisterRoleCards()') >= 0);
  check('고른 가입 유형은 구글·카카오 공통 키(arcana_oauth_pending_role)에 저장한다',
    html.indexOf("OAUTH_PENDING_ROLE_KEY = 'arcana_oauth_pending_role'") >= 0 && start.indexOf('saveOAuthPendingRole(chosenRole)') >= 0);
  check('돌아오면 같은 RPC(arcana_set_my_initial_role)로 1회 반영한다',
    String(app.consumeOAuthCallback).indexOf('readOAuthPendingRole') >= 0
    && String(app.applyAccountSession).indexOf('takeOAuthPendingRole') >= 0
    && String(app.applyAccountSession).indexOf("rpc('arcana_set_my_initial_role'") >= 0
    && String(app.applyAccountSession).indexOf('isFreshSignupAccount') >= 0);
  check('카카오 오류·입장 안내용 제공자 힌트가 비밀이 아닌 키로만 저장된다',
    html.indexOf("OAUTH_LAST_PROVIDER_KEY = 'arcana_oauth_last_provider'") >= 0
    && start.indexOf('saveOAuthProviderHint(providerKey)') >= 0
    && String(app.consumeOAuthCallback).indexOf('readOAuthProviderHint') >= 0);
  check('consumeOAuthCallback 이 해시 토큰과 ?code 교환을 모두 처리한다',
    String(app.consumeOAuthCallback).indexOf('setSession') >= 0 && String(app.consumeOAuthCallback).indexOf('exchangeCodeForSession') >= 0);
  check('consumeOAuthCallback 이 토큰을 localStorage/sessionStorage 에 직접 쓰지 않는다',
    String(app.consumeOAuthCallback).indexOf('localStorage') === -1 && String(app.consumeOAuthCallback).indexOf('sessionStorage') === -1);
  check('카카오 전용 한국어 오류 문구가 있다',
    html.indexOf('카카오 로그인이 취소됐거나 허용되지 않았어요. 다시 시도하거나 일반 이메일 가입을 이용해 주세요.') >= 0
    && String(app.socialAuthErrorMessage).indexOf("isKakao ? '카카오' : '구글'") >= 0);
  check('이메일이 없을 때 이름 대신 "카카오회원"을 쓰는 처리(buildUserFromProfile·ensureMyProfile)가 있다',
    String(app.buildUserFromProfile).indexOf("provider === 'kakao' ? '카카오회원' : '회원'") >= 0
    && String(app.ensureMyProfile).indexOf("provider === 'kakao' ? '카카오회원' : '회원'") >= 0
    && String(app.buildUserFromProfile).indexOf('meta.nickname || meta.full_name || meta.name') >= 0);
  check('로비 회원 요약은 이메일이 없으면 이름만 보여 준다',
    String(app.lobbyUserSummary).indexOf("user.email ? (user.name + ' · ' + user.email) : String(user.name || '')") >= 0
    && String(app.renderLobby).indexOf('lobbyUserSummary(user)') >= 0
    && String(app.renderLobby).indexOf("user.email") === -1);
  check('입장 안내가 구글/카카오 제공자에 맞춰 나온다',
    String(app.init).indexOf("this._oauthProvider === 'kakao' ? '카카오' : '구글'") >= 0);
  check('updateGoogleAuthButton 이 카카오 버튼 문구도 함께 바꾼다',
    String(app.updateGoogleAuthButton).indexOf('kakaoOAuthLabel') >= 0 && String(app.updateGoogleAuthButton).indexOf('kakaoOAuthBtn') >= 0);
  check('뒤로 가기 복귀(pageshow) 때 구글·카카오 버튼 잠금을 풀어 준다',
    html.indexOf("window.addEventListener('pageshow'") >= 0 && html.indexOf('resetOAuthButtonLocksOnReturn()') >= 0
    && String(app.resetOAuthButtonLocksOnReturn).indexOf('kakaoOAuthBtn') >= 0);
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
    ctx.eval(code)
    ok = drain()
    SAVED[name] = json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None

ctx.eval(STATIC_TESTS)
rows = json.loads(ctx.eval("JSON.stringify(results)"))

r = SAVED
checks = []
s = r['로그인 탭 카카오 버튼 클릭 → signInWithOAuth(kakao)']
checks.append(('로그인 탭 카카오 버튼이 signInWithOAuth 를 한 번 부른다', bool(s) and s['calls'] == 1, s))
checks.append(('provider 는 kakao', bool(s) and s['provider'] == 'kakao', s))
checks.append(('redirectTo 는 라이브 주소(origin + pathname)', bool(s) and s['redirectTo'] == 'https://ddakdagury80-crypto.github.io/arcana-live/', s))
checks.append(('성공 시 오류 안내 없음', bool(s) and not s['toasts'], s))
checks.append(('로그인 탭 카카오 문구는 "카카오로 바로 시작하기"', bool(s) and s['label'] == '카카오로 바로 시작하기' and s['aria'] == '카카오 계정으로 바로 시작하기', s))
checks.append(('로그인 탭에서는 가입 유형을 저장하지 않는다', bool(s) and s['pending'] is None, s))
checks.append(('누른 제공자(kakao)를 잠시 기억한다', bool(s) and s['hint'] == 'kakao', s))
checks.append(('이동 중에는 카카오 버튼을 잠근다', bool(s) and s['disabled'] is True, s))

s = r['회원가입 탭 유형 미선택 카카오 클릭 차단']
checks.append(('유형 없이 카카오 버튼을 누르면 signInWithOAuth 를 부르지 않는다', bool(s) and s['oauthCalls'] == 0, s))
checks.append(('유형 먼저 고르라는 안내 토스트가 뜬다', bool(s) and any("먼저 위에서 '타로 상담사' 또는 '일반 내담자'를 골라 주세요." in t for t in s['toasts']), s))
checks.append(('두 유형 카드가 잠깐 강조되고 그 위치로 스크롤한다', bool(s) and s['counselorAttention'] and s['clientAttention'] and s['scrolled'] >= 1, s))
checks.append(('미선택 상태 카카오 문구는 "카카오로 바로 시작하기"', bool(s) and s['label'] == '카카오로 바로 시작하기' and s['awaitClass'], s))
checks.append(('차단됐으니 임시 가입 유형·제공자 힌트를 저장하지 않는다', bool(s) and s['pending'] is None and s['hint'] is None, s))

s = r['회원가입 탭 타로 상담사 선택 카카오 문구·저장']
checks.append(('타로 상담사 선택 시 카카오 문구가 바뀐다', bool(s) and s['label'] == '타로 상담사로 카카오 바로 가입하기' and s['aria'] == '카카오로 타로 상담사 바로 가입하기', s))
checks.append(('타로 상담사 선택 시 강조 클래스가 붙는다', bool(s) and s['counselorClass'] and not s['awaitClass'], s))
checks.append(('타로 상담사 선택 시 signInWithOAuth(kakao) 를 부른다', bool(s) and s['oauthCalls'] == 1 and s['provider'] == 'kakao', s))
checks.append(('타로 상담사를 구글과 같은 임시 키에 저장한다', bool(s) and s['pending'] == 'counselor', s))
checks.append(('제공자 힌트도 kakao 로 저장한다', bool(s) and s['hint'] == 'kakao', s))

s = r['회원가입 탭 일반 내담자 선택 카카오 문구·저장']
checks.append(('일반 내담자 선택 시 카카오 문구가 바뀐다', bool(s) and s['label'] == '일반 내담자로 카카오 바로 가입하기' and s['aria'] == '카카오로 일반 내담자 바로 가입하기', s))
checks.append(('일반 내담자 선택 시 강조 클래스가 붙는다', bool(s) and s['clientClass'], s))
checks.append(('일반 내담자 선택 시 signInWithOAuth(kakao) 를 부른다', bool(s) and s['oauthCalls'] == 1 and s['provider'] == 'kakao', s))
checks.append(('일반 내담자를 임시 키에 저장한다', bool(s) and s['pending'] == 'client', s))

s = r['탭·유형에 따른 카카오 버튼 문구 실시간 변경']
checks.append(('로그인 탭과 회원가입 미선택은 "카카오로 바로 시작하기"', bool(s) and s['loginLabel'] == '카카오로 바로 시작하기' and s['regAwaitLabel'] == '카카오로 바로 시작하기' and s['regAwaitClass'], s))
checks.append(('상담사 선택 → "타로 상담사로 카카오 바로 가입하기"', bool(s) and s['counselorLabel'] == '타로 상담사로 카카오 바로 가입하기', s))
checks.append(('내담자 선택 → "일반 내담자로 카카오 바로 가입하기"', bool(s) and s['clientLabel'] == '일반 내담자로 카카오 바로 가입하기', s))
checks.append(('선택을 지우면 미선택 문구로 돌아간다', bool(s) and s['backAwaitLabel'] == '카카오로 바로 시작하기', s))
checks.append(('로그인 탭으로 돌아오면 선택 강조 클래스가 모두 빠진다', bool(s) and s['loginCleared'], s))

s = r['이메일 없는 카카오 콜백(닉네임 있음) → 프로필 생성·입장 안전']
u = (s or {}).get('user') or {}
row = (s or {}).get('row') or {}
checks.append(('이메일이 null 인 카카오 세션도 오류 없이 세션을 복구한다', bool(s) and (s['tokenSet'] or {}).get('access_token') == 'kakao-access' and (s['tokenSet'] or {}).get('refresh_token') == 'kakao-refresh', s))
checks.append(('profiles 행이 없으면 이메일 빈 값·닉네임으로 client 행을 만든다', bool(s) and s['upserts'] == 1 and row.get('role') == 'client' and row.get('nickname') == '달빛여우' and row.get('email') == '', s))
checks.append(('앱 회원 이름은 user_metadata.nickname("달빛여우") 이고 이메일은 빈 값이다', u.get('name') == '달빛여우' and u.get('email') == '' and u.get('role') == 'client', s))
checks.append(('로비에 입장 상태가 되고 로컬 회원으로도 기억한다', bool(s) and s['currentUser'] == 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa' and s['localUser'] == 1, s))
checks.append(('로비 요약은 이메일이 없으면 이름만 보여 준다("달빛여우")', bool(s) and s['summary'] == '달빛여우' and ' · ' not in s['summary'], s))
checks.append(('돌아온 제공자를 kakao 로 기억한다', bool(s) and s['provider'] == 'kakao', s))

s = r['이메일·이름 모두 없는 카카오 콜백 → \'카카오회원\' 대체']
u = (s or {}).get('user') or {}
row = (s or {}).get('row') or {}
checks.append(('이메일 필드 자체가 없어도 프로필을 만든다', bool(s) and s['upserts'] == 1 and row.get('email') == '', s))
checks.append(('닉네임이 없으면 "카카오회원"으로 대신한다', u.get('name') == '카카오회원' and row.get('nickname') == '카카오회원', s))
checks.append(('로비 요약도 "카카오회원"만 보여 준다', bool(s) and s['summary'] == '카카오회원', s))
checks.append(('입장 상태가 된다', bool(s) and s['currentUser'] == 'bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb', s))

s = r['카카오 메타데이터 이름 3종·이메일 없음 표시']
checks.append(('user_metadata.nickname 을 닉네임으로 쓴다', bool(s) and s['nick'] == '닉네임값', s))
checks.append(('user_metadata.full_name 을 닉네임으로 쓴다', bool(s) and s['full'] == '풀네임값', s))
checks.append(('user_metadata.name 을 닉네임으로 쓴다', bool(s) and s['name'] == '이름값', s))
checks.append(('이름이 하나도 없으면 "카카오회원"을 쓴다', bool(s) and s['none'] == '카카오회원', s))
checks.append(('email 이 null/undefined 여도 빈 문자열로 안전하게 다룬다', bool(s) and s['email'] == '' and s['undefEmail'] == '', s))
checks.append(('이메일 없는 회원의 로비 요약에 " · "가 남지 않는다', bool(s) and s['summary'] == '이름값' and s['summaryNone'] == '카카오회원', s))

s = r['이메일 없는 카카오 신규 가입(타로 상담사) → RPC 1회 counselor']
checks.append(('신규 카카오 가입(5분 이내)이 타로 상담사를 고르면 RPC 로 counselor 가 된다', bool(s) and s['role'] == 'counselor' and s['rpcCount'] == 1 and s['rpcRoleArg'] == 'counselor', s))
checks.append(('카카오 신규 회원 이름·이메일이 안전하게 들어간다', bool(s) and s['name'] == '카카오상담사' and s['email'] == '', s))
checks.append(('전환 뒤 상담사 가입 환영 표시가 서고 임시 키·제공자 힌트는 비워진다', bool(s) and s['welcome'] == 'counselor' and s['pendingLeft'] is None and s['hintLeft'] is None, s))
checks.append(('돌아온 제공자는 kakao 로 남는다', bool(s) and s['provider'] == 'kakao', s))
checks.append(('기존 프로필 행은 upsert 로 덮어쓰지 않는다', bool(s) and s['upserts'] == 0, s))

s = r['이메일 없는 카카오 기존 회원(5분 지난 계정) → 상담사 선택해도 역할 유지']
checks.append(('기존 카카오 회원은 타로 상담사를 골라도 client 역할을 그대로 유지한다', bool(s) and s['role'] == 'client' and s['rpcCount'] == 0, s))
checks.append(('기존 회원 안내 문구에 기존 유형(일반 내담자) 유지가 적힌다', bool(s) and '기존 유형(일반 내담자)' in (s.get('notice') or ''), s))
checks.append(('기존 행은 upsert 로 덮어쓰지 않는다', bool(s) and s['upserts'] == 0, s))

s = r['카카오 오류 콜백(취소·거부) → 카카오 전용 한국어 안내']
checks.append(('카카오 취소·거부 리디렉션이면 카카오 전용 한국어 안내가 뜬다', bool(s) and any('카카오 로그인이 취소됐거나 허용되지 않았어요. 다시 시도하거나 일반 이메일 가입을 이용해 주세요.' in t for t in s['toasts']), s))
checks.append(('카카오 오류 리디렉션에서는 setSession 을 부르지 않는다', bool(s) and s['set'] == 0 and s['returned'] is None, s))
checks.append(('오류 뒤에도 주소창 흔적을 지우고 제공자 힌트를 비운다', bool(s) and s['history'] == ['/arcana-live/'] and s['hintLeft'] is None, s))

s = r['카카오 로그인 화면에서 뒤로 가기 복귀 → 버튼 잠금 해제']
checks.append(('뒤로 가기로 돌아오면 OAuth 잠금과 두 버튼이 모두 풀린다', bool(s) and s['locked'] is False and s['kakaoDisabled'] is False and s['googleDisabled'] is False, s))

s = r['카카오 signInWithOAuth 오류(provider 비활성) 안내·잠금 해제']
checks.append(('카카오 provider 비활성 오류면 카카오 로그인 사용 불가 안내', bool(s) and any('지금은 카카오 로그인을 사용할 수 없어요. 일반 이메일 가입을 이용해 주세요.' in t for t in s['toasts']), s))
checks.append(('오류 뒤 다시 누를 수 있게 잠금·버튼이 풀린다', bool(s) and s['locked'] is False and s['disabled'] is False, s))

for (name, ok, extra) in checks:
    rows.append({"name": name, "ok": bool(ok), "extra": "" if ok else str(extra)})

fails = 0
for row in rows:
    print(("통과  " if row["ok"] else "실패  ") + row["name"] + ("" if row["ok"] else "  ← " + str(row["extra"])))
    if not row["ok"]:
        fails += 1
print(f"\n총 {len(rows)}개 · 실패 {fails}개")
