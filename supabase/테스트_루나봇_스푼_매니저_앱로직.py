# 🎙️ 아르카나 봇 · 스푼 방송 매니저 프런트 화면 자체 점검
#   사용법: python3 supabase/테스트_루나봇_스푼_매니저_앱로직.py
#
# 확인하는 것
#   · 상담사 설정(#counselorSettingsBody) 안에 '🎙️ 아르카나 봇 · 스푼 방송 매니저' 패널이 있고,
#     일반 내담자에게는 숨겨지며 상담사·관리자에게만 보이고 동작하는지
#   · 연동 상태 조회: spoon_connection_status 를 select('*').maybeSingle() 로만 읽고(토큰 표 접근 없음),
#     미연동 / 재연동 필요 / 연동됨 상태에 따라 '스푼으로 아르카나 봇 연동하기' 버튼과 멘트 버튼들이 알맞게 바뀌는지
#   · 연동 시작 버튼 → arcana_spoon_oauth_start RPC → 성공 시 location.href = data.authorize_url
#   · 콜백 쿼리 처리: ?spoon=connected → 완료 토스트 + 상태 새로고침 + 쿼리 정리,
#     ?spoon=error&spoon_msg=... → 한국어 안내 토스트 + 쿼리 정리
#   · 버튼 규격: 기본 매니저 7종(intro/welcome/like_react/thanks_gift/break/closing/custom)과
#     타로 전용 3종(call_next/queue_status/open)이 spoon-bot-send 의 kind·nickname·message·dryRun 을
#     README 규격대로 보내는지, 미리보기(dryRun) 모드·200자 글자 수·실패 응답 처리가 맞는지
#   · 👋 첫 자기소개: includeArcana 체크박스(기본 체크)에 따라 지정 문구가 custom 으로 나가고
#     저장된 roomIntro 가 200자 안에서 뒤에 붙는지
#   · 스푼·선물 타로 리액션 3단계:
#       🔮 스푼 1장 미니(랜덤 1장) · 🌙 스푼 3장 흐름(중복 없는 3장: 과거·현재·흐름) ·
#       👑 큰 스푼 켈틱 크로스 요약(중복 없는 10장 → 현재·걸림돌·최종 결과 3곳만 200자 이내 채팅 + 10장 배열 화면 표시)
#     모두 kind:'custom' · 200자 이하 · 아르카나 홍보 문구 없음 · dryRun 미리보기에서도 같은 문구/배열 표시
#   · 방별 말투·인사 저장 → arcana_spoon_set_bot_style RPC(p_style) 규격과 저장 결과 반영
#   · 패널 안내 문구('앱을 등록한 스푼 계정이 곧 봇 계정으로 채팅해요. 등록한 본인 방송에는 연동되지 않으며, 다른 DJ분이 동의해 주신 방송에서만 작동해요.')와
#     로비 상단 제목 줄의 모바일 두 줄 정돈(flex-wrap · basis-full) 마크업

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
    el.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; };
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
var APP_BASE = 'https://ddakdagury80-crypto.github.io/arcana-live/';
var openCalls = [];
window.open = function (url, target, features) { openCalls.push({ url: String(url), target: String(target || ''), features: String(features || '') }); return {}; };
window.location = { hash: '', search: '', href: APP_BASE, hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/' };
var historyCalls = [];
window.history = {
  replaceState: function (state, title, url) {
    var u = String(url);
    historyCalls.push(u);
    var hashAt = u.indexOf('#');
    var h = hashAt >= 0 ? u.slice(hashAt) : '';
    var base = hashAt >= 0 ? u.slice(0, hashAt) : u;
    var qAt = base.indexOf('?');
    window.location.href = base + h;
    window.location.search = qAt >= 0 ? base.slice(qAt) : '';
    window.location.hash = h;
  }
};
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
  spoonRow: null,
  spoonError: null,
  invokeResult: null,
  onInvoke: null,
  onRpc: null,
  rpcResult: null,
  channel: function () { return { on: function () { return this; }, subscribe: function () { return this; }, send: function () { return Promise.resolve(); } }; },
  removeChannel: function () {},
  from: function (table) {
    var q = {
      _table: table, _op: null, _single: false,
      select: function (cols) { this._op = 'select'; fake.calls.push({ kind: 'select', table: table, cols: String(cols || '') }); return this; },
      maybeSingle: function () { this._single = true; fake.calls.push({ kind: 'maybeSingle', table: table }); return this; },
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
        var out = { data: null, error: null };
        if (this._op === 'select') {
          if (table === 'spoon_connection_status') {
            out = { data: fake.spoonRow === undefined ? null : fake.spoonRow, error: fake.spoonError || null };
          } else if (table === 'profiles') {
            out = { data: fake.profilesRows || [], error: null };
          } else {
            out = { data: [], error: null };
          }
        }
        return Promise.resolve(out).then(res);
      }
    };
    return q;
  },
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args === undefined ? null : args });
    if (typeof fake.onRpc === 'function') return Promise.resolve(fake.onRpc(name, args));
    return Promise.resolve(fake.rpcResult || { data: null, error: null });
  },
  functions: {
    invoke: function (name, opts) {
      fake.calls.push({ kind: 'invoke', name: name, body: (opts && opts.body) ? opts.body : null });
      if (typeof fake.onInvoke === 'function') return Promise.resolve(fake.onInvoke(name, opts));
      return Promise.resolve(fake.invokeResult || { data: { ok: true, code: 'sent' }, error: null });
    }
  },
  auth: {
    getSession: function () { fake.calls.push({ kind: 'auth', name: 'getSession' }); return Promise.resolve({ data: { session: fake.session } }); },
    signInAnonymously: function () {
      fake.calls.push({ kind: 'auth', name: 'signInAnonymously' });
      fake.session = fake.anonSession;
      return Promise.resolve({ data: { user: fake.anonSession ? fake.anonSession.user : null, session: fake.anonSession }, error: null });
    },
    signInWithOAuth: function (opts) { fake.calls.push({ kind: 'auth', name: 'signInWithOAuth', opts: opts }); return Promise.resolve({ data: { provider: opts && opts.provider, url: 'https://example.test/authorize' }, error: null }); },
    setSession: function (tokens) { return Promise.resolve({ data: { user: null, session: null }, error: null }); },
    exchangeCodeForSession: function (code) { return Promise.resolve({ data: { session: null }, error: { message: 'not used' } }); },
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
function reset() {
  fake.calls.length = 0;
  fake.session = null;
  fake.anonSession = null;
  fake.profilesRows = [];
  fake.spoonRow = null;
  fake.spoonError = null;
  fake.invokeResult = null;
  fake.onInvoke = null;
  fake.onRpc = null;
  fake.rpcResult = null;
  _store = {};
  _ss = {};
  _tracked = {};
  logs.length = 0;
  pendingTimers.length = 0;
  historyCalls.length = 0;
  if (typeof openCalls !== 'undefined') openCalls.length = 0;
  window.location.href = APP_BASE;
  window.location.search = '';
  window.location.hash = '';
  app._lunaBotStatus = null;
  app._lunaBotData = null;
  app._lunaBotStatusTask = null;
  app._lunaBotPreviewMode = false;
  app._lunaBotConnecting = false;
  app._lunaBotAuthorizeUrl = '';
  app._lunaBotRng = null;
  app._lunaBotLastMini = null;
  app.state.users = [
    { id: 'u-client', name: '건중', email: 'me@example.com', role: 'client', coins: 7, specialty: '', bank: '' },
    { id: 'u-counselor', name: '화람타로', email: 'h@example.com', role: 'counselor', coins: 0, specialty: '종합 타로', bank: '계좌' },
    { id: 'u-admin', name: '유진', email: 'ddakdagury80@gmail.com', role: 'admin', coins: 0, specialty: '종합 타로', bank: '계좌' },
    { id: '00000000-0000-4000-8000-000000000003', name: '체험 상담사', email: '', role: 'counselor', coins: 0, specialty: '', bank: '', demo: true }
  ];
  app.state.rooms = [];
  app.state.chats = {};
  app.state.currentUser = null;
  app.adminUserId = null;
  app.currentRoomId = null;
  app._authCounselors = [];
  app.toast = function (m, ms) { logs.push('toast:' + m); };
  document.getElementById('lunaBotPanel').classList.add('hidden');
  document.getElementById('lunaBotControls').classList.add('hidden');
  document.getElementById('lunaBotConnectBtn').classList.remove('hidden');
  document.getElementById('lunaBotResultBox').classList.add('hidden');
  document.getElementById('lunaBotResultTitle').textContent = '';
  document.getElementById('lunaBotResultText').textContent = '';
  document.getElementById('lunaBotResultMeta').textContent = '';
  document.getElementById('lunaBotSpreadBox').classList.add('hidden');
  document.getElementById('lunaBotSpreadTitle').textContent = '';
  document.getElementById('lunaBotSpreadList').innerHTML = '';
  document.getElementById('lunaBotStatusText').textContent = '';
  document.getElementById('lunaBotStatusBadge').textContent = '';
  document.getElementById('lunaBotNicknameInput').value = '';
  document.getElementById('lunaBotCustomInput').value = '';
  document.getElementById('lunaBotCustomCount').textContent = '0 / 200자';
  document.getElementById('lunaBotStyleStatus').textContent = '';
  document.getElementById('lunaBotToneSelect').value = 'warm';
  document.getElementById('lunaBotRoomIntroInput').value = '';
  document.getElementById('lunaBotGreetingsInput').value = '';
  document.getElementById('lunaBotLikeInput').value = '';
  document.getElementById('lunaBotThanksInput').value = '';
  document.getElementById('lunaBotIntroArcanaToggle').checked = true;
  document.getElementById('counselorSettingsBody').classList.add('hidden');
  document.getElementById('counselorSettingsCard').classList.remove('hidden');
  document.getElementById('lobbyView').classList.add('hidden');
  document.getElementById('authScreen').classList.remove('hidden');
}
function allCalls() { return fake.calls.slice(); }
function callsOf(kind) { return fake.calls.filter(function (c) { return c.kind === kind; }); }
function invokes() { return fake.calls.filter(function (c) { return c.kind === 'invoke'; }); }
function lastToast() { var t = logs.filter(function (m) { return m.indexOf('toast:') === 0; }); return t.length ? t[t.length - 1] : ''; }
function toasts() { return logs.filter(function (m) { return m.indexOf('toast:') === 0; }); }
function lastBody() { var iv = invokes(); return iv.length ? iv[iv.length - 1].body : null; }
function btnText(id) { return document.getElementById(id).textContent; }
function hidden(id) { return document.getElementById(id).classList.contains('hidden'); }
function seededRng(seed) {
  var s = seed;
  return function () { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
}
app.toast = function (m, ms) { logs.push('toast:' + m); };
"""

SCENARIOS = {
    # ── 정적 구조 ────────────────────────────────────────────────────────
    "정적: 패널이 상담사 설정 안에 있고 모든 버튼·입력칸·안내 문구가 있다": r"""
reset();
var bodyStart = html_full.indexOf('id="counselorSettingsBody"');
var panelAt = html_full.indexOf('id="lunaBotPanel"');
var creatorAt = html_full.indexOf('id="counselorRoomCreator"');
var panelStart = html_full.indexOf('<div class="p-3 rounded-2xl bg-[#FDFBF7] border border-[#B76E79]/20 min-w-0 hidden" id="lunaBotPanel">');
var panelEnd = html_full.indexOf('id="counselorRoomCreator"', panelAt);
var panel = panelAt >= 0 ? html_full.slice(html_full.lastIndexOf('<!--', panelAt), panelEnd > 0 ? panelEnd : panelAt + 40000) : '';
var tarotStart = panel.indexOf('<details id="lunaBotTarotSection"');
var tarotEnd = panel.indexOf('</details>', tarotStart);
var tarot = tarotStart >= 0 ? panel.slice(tarotStart, tarotEnd) : '';
var managerPart = tarotStart >= 0 ? panel.slice(0, tarotStart) : panel;
function hasKind(part, kind) { return part.indexOf("app.sendLunaBot('" + kind + "')") !== -1; }
globalThis.__res = {
  inSettingsBody: bodyStart >= 0 && panelAt > bodyStart && panelAt < creatorAt,
  panelBlockFound: panelStart >= 0,
  title: panel.indexOf('🎙️ 아르카나 봇 · 스푼 방송 매니저') !== -1,
  hasBadge: panel.indexOf('id="lunaBotStatusBadge"') !== -1,
  hasConnect: panel.indexOf('id="lunaBotConnectBtn"') !== -1 && panel.indexOf('app.startLunaBotConnect()') !== -1 && panel.indexOf('스푼으로 아르카나 봇 연동하기') !== -1,
  hasNotice: panel.indexOf('앱을 등록한 스푼 계정이 곧 봇 계정으로 채팅해요. 등록한 본인 방송에는 연동되지 않으며, 다른 DJ분이 동의해 주신 방송에서만 작동해요.') !== -1 && panel.indexOf('최종 심사 승인 전') === -1,
  hasPreview: panel.indexOf('app.setLunaBotPreviewMode(false)') !== -1 && panel.indexOf('app.setLunaBotPreviewMode(true)') !== -1 && panel.indexOf('📤 실제 보내기') !== -1 && panel.indexOf('👁 미리보기') !== -1,
  managerButtons: ['intro','welcome','like_react','thanks_gift','break','closing','custom'].every(function (k) { return hasKind(managerPart, k); }),
  managerLabels: ['👋 첫 자기소개','🚪 입장 인사','💖 좋아요 감사','🥄 스푼·선물 감사','☕ 잠시 휴식','🌙 방송 마감','✍️ 직접 멘트 보내기'].every(function (t) { return panel.indexOf(t) !== -1; }),
  introToggle: /id="lunaBotIntroArcanaToggle"[^>]*type="checkbox"[^>]*checked/.test(panel) && panel.indexOf('‘👋 첫 자기소개’에 ‘아르카나 라이브’ 이름 넣기') !== -1,
  customMax200: panel.indexOf('id="lunaBotCustomInput"') !== -1 && /id="lunaBotCustomInput"[^>]*maxlength="200"/.test(panel) && panel.indexOf('id="lunaBotCustomCount"') !== -1 && panel.indexOf('updateLunaBotCustomCount()') !== -1,
  miniTarotBtn: panel.indexOf('id="lunaBotMiniTarotBtn"') !== -1 && panel.indexOf('app.sendLunaBotMiniTarot()') !== -1 && panel.indexOf('🔮 스푼 1장 미니') !== -1,
  flow3Btn: panel.indexOf('id="lunaBotFlow3Btn"') !== -1 && panel.indexOf('app.sendLunaBotThreeCardFlow()') !== -1 && panel.indexOf('🌙 스푼 3장 흐름') !== -1,
  celticBtn: panel.indexOf('id="lunaBotCelticBtn"') !== -1 && panel.indexOf('app.sendLunaBotCelticCross()') !== -1 && panel.indexOf('👑 큰 스푼 켈틱 크로스 요약') !== -1,
  spreadBox: ['lunaBotSpreadBox','lunaBotSpreadTitle','lunaBotSpreadList'].every(function (id) { return panel.indexOf('id="' + id + '"') !== -1; }) && panel.indexOf('id="lunaBotSpreadBox" class="hidden') !== -1,
  thanksGiftKept: hasKind(managerPart, 'thanks_gift') && managerPart.indexOf('🥄 스푼·선물 감사') !== -1,
  tarotInDetails: tarotStart >= 0 && tarot.length > 0 && tarot.indexOf('방장님이 원하실 때만') !== -1,
  tarotButtons: ['call_next','queue_status','open'].every(function (k) { return hasKind(tarot, k); }),
  tarotLabels: ['📣 다음 내담자 부르기','📋 현재 대기 인원 알리기','🔮 타로 접수 시작'].every(function (t) { return tarot.indexOf(t) !== -1; }),
  nicknameInput: panel.indexOf('id="lunaBotNicknameInput"') !== -1,
  resultBox: ['lunaBotResultBox','lunaBotResultTitle','lunaBotResultText','lunaBotResultMeta'].every(function (id) { return panel.indexOf('id="' + id + '"') !== -1; }),
  styleInputs: ['lunaBotToneSelect','lunaBotRoomIntroInput','lunaBotGreetingsInput','lunaBotLikeInput','lunaBotThanksInput','lunaBotStyleSaveBtn'].every(function (id) { return panel.indexOf('id="' + id + '"') !== -1; }) && panel.indexOf('app.saveLunaBotStyle()') !== -1 && panel.indexOf('arcana_spoon_set_bot_style') === -1,
  tones: panel.indexOf('value="warm"') !== -1 && panel.indexOf('value="bright"') !== -1 && panel.indexOf('value="calm"') !== -1 && panel.indexOf('따뜻하게') !== -1 && panel.indexOf('밝게') !== -1 && panel.indexOf('차분하게') !== -1,
  panelStartsHidden: /class="[^"]*\bhidden\b[^"]*" id="lunaBotPanel"|id="lunaBotPanel" class="[^"]*\bhidden\b/.test(panel),
  noOfficialClaim: panel.indexOf('스푼 공식') === -1 && panel.indexOf('제휴') === -1,
  usesOnlyReadmeApis: html_full.indexOf("from('spoon_connection_status')") !== -1 && html_full.indexOf("rpc('arcana_spoon_oauth_start')") !== -1 && html_full.indexOf("rpc('arcana_spoon_set_bot_style'") !== -1 && html_full.indexOf("invoke('spoon-bot-send'") !== -1 && html_full.indexOf("from('spoon_connections')") === -1
};
""",
    "정적: 로비 상단 제목 줄이 모바일에서 두 줄로 정돈된다 (flex-wrap · 배지 전체 너비)": r"""
reset();
var start = html_full.indexOf('id="roomListHeader"');
var end = html_full.indexOf('id="roomListGrid"', start);
var header = start >= 0 ? html_full.slice(html_full.lastIndexOf('<div', start), end) : '';
globalThis.__res = {
  hasHeader: start >= 0,
  flexWrap: header.indexOf('flex-wrap') !== -1,
  titleKeepsWords: /<h2[^>]*keep-all/.test(header),
  badgeFullRow: /id="roomCountBadge"[^>]*basis-full/.test(header) && /id="roomCountBadge"[^>]*sm:basis-auto/.test(header),
  refreshShrink0: /onclick="app\.refreshRoomsFromCloud\(true\)"[^>]*shrink-0/.test(header),
  titleFlex1: /min-w-0 flex-1/.test(header),
  badgeId: header.indexOf('id="roomCountBadge"') !== -1,
  textsKept: ['✨ 실시간 1:1 타로 리딩룸', '새 상담실 실시간 반영 · 화면을 아래로 당겨 새로고침', '입장 무료 · 상담 중 후원(MC)으로 상담사에게 정산돼요', '새로고침'].every(function (t) { return header.indexOf(t) !== -1; }),
  noShrink0Wrapper: header.indexOf('<div class="flex items-center gap-2 shrink-0">') === -1
};
""",

    # ── 상태 조회 ───────────────────────────────────────────────────────
    "상태 조회: 미연동이면 '스푼으로 아르카나 봇 연동하기' 버튼만 보이고 상태 보기 뷰만 읽는다": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.spoonRow = null;
globalThis.__done = false;
(async function () {
  try {
    var r = await app.loadLunaBotStatus();
    var sel = callsOf('select');
    globalThis.__res = {
      status: app._lunaBotStatus,
      ok: r.ok,
      badge: btnText('lunaBotStatusBadge'),
      connectShown: !hidden('lunaBotConnectBtn'),
      connectLabel: btnText('lunaBotConnectBtn'),
      connectDisabled: document.getElementById('lunaBotConnectBtn').disabled,
      controlsHidden: hidden('lunaBotControls'),
      statusText: btnText('lunaBotStatusText'),
      panelShown: !hidden('lunaBotPanel'),
      table: sel.length ? sel[sel.length - 1].table : '',
      cols: sel.length ? sel[sel.length - 1].cols : '',
      maybeSingle: callsOf('maybeSingle').length,
      touchedTokenTable: callsOf('select').some(function (c) { return c.table === 'spoon_connections'; }) || callsOf('select').some(function (c) { return c.table === 'spoon_oauth_states'; }),
      rpcCalls: callsOf('rpc').length
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "상태 조회: 연동됨이면 멘트 버튼과 저장된 방별 말투가 채워진다": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.spoonRow = {
  user_id: 'u-counselor', spoon_user_id: 'dj-1', status: 'connected', scope: 'me.read live.read chat.send',
  token_expires_at: '2026-12-26T12:00:00Z', connected_at: '2026-12-26T01:00:00Z', updated_at: '2026-12-26T01:00:00Z', last_used_at: null, last_error: null,
  bot_style: { tone: 'bright', greetings: ['안녕하세요 {nickname}님! 반가워요 :)'], likeReactions: ['하트 감사해요!'], thanksReactions: ['{nickname}님, 선물 정말 감사합니다!'], roomIntro: '편안한 타로 방송입니다.' }
};
globalThis.__done = false;
(async function () {
  try {
    await app.loadLunaBotStatus();
    globalThis.__res = {
      status: app._lunaBotStatus,
      badge: btnText('lunaBotStatusBadge'),
      connectHidden: hidden('lunaBotConnectBtn'),
      controlsShown: !hidden('lunaBotControls'),
      statusText: btnText('lunaBotStatusText'),
      tone: document.getElementById('lunaBotToneSelect').value,
      roomIntro: document.getElementById('lunaBotRoomIntroInput').value,
      greetings: document.getElementById('lunaBotGreetingsInput').value,
      like: document.getElementById('lunaBotLikeInput').value,
      thanks: document.getElementById('lunaBotThanksInput').value
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "상태 조회: reauth_required 면 재연동 버튼이 보이고, 조회 실패면 확인 실패 안내": r"""
reset();
app.state.currentUser = 'u-admin';
fake.spoonRow = { status: 'reauth_required', last_error: '토큰 갱신 실패' };
globalThis.__done = false;
(async function () {
  try {
    await app.loadLunaBotStatus();
    var first = {
      status: app._lunaBotStatus,
      badge: btnText('lunaBotStatusBadge'),
      connectShown: !hidden('lunaBotConnectBtn'),
      connectLabel: btnText('lunaBotConnectBtn'),
      controlsHidden: hidden('lunaBotControls'),
      statusText: btnText('lunaBotStatusText')
    };
    fake.spoonError = { message: 'db down' };
    await app.loadLunaBotStatus(true);
    globalThis.__res = {
      first: first,
      errStatus: app._lunaBotStatus,
      errBadge: btnText('lunaBotStatusBadge'),
      errText: btnText('lunaBotStatusText')
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "권한: 일반 내담자에게는 패널이 숨겨지고 버튼·연동 호출이 거부된다": r"""
reset();
app.state.currentUser = 'u-client';
globalThis.__done = false;
(async function () {
  try {
    var r1 = await app.loadLunaBotStatus();
    var r2 = await app.startLunaBotConnect();
    var r3 = await app.sendLunaBot('intro');
    var r4 = await app.saveLunaBotStyle();
    var r5 = await app.sendLunaBotCelticCross();
    globalThis.__res = {
      panelHidden: hidden('lunaBotPanel'),
      r1: r1.reason, r2: r2.reason, r3: r3.reason, r4: r4.reason, r5: r5.reason,
      noServerCall: allCalls().length === 0,
      toasts: toasts().length
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "권한: 체험 모드 상담사는 연동 버튼 대신 체험 모드 안내만 보인다": r"""
reset();
app.state.currentUser = '00000000-0000-4000-8000-000000000003';
globalThis.__done = false;
(async function () {
  try {
    var r = await app.loadLunaBotStatus();
    var r2 = await app.sendLunaBot('intro');
    globalThis.__res = {
      status: app._lunaBotStatus, reason: r.reason,
      badge: btnText('lunaBotStatusBadge'),
      connectHidden: hidden('lunaBotConnectBtn'),
      controlsHidden: hidden('lunaBotControls'),
      statusText: btnText('lunaBotStatusText'),
      sendReason: r2.reason,
      noServerCall: allCalls().length === 0
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 연동 시작 · 콜백 ────────────────────────────────────────────────
    "연동 시작: arcana_spoon_oauth_start RPC 성공 시 authorize_url 로 이동한다": r"""
reset();
app.state.currentUser = 'u-counselor';
var AUTH_URL = 'https://developers.spooncast.net/kr/oauth/authorize?response_type=code&client_id=abc&redirect_uri=x&scope=me.read%20live.read%20chat.send&state=deadbeef';
fake.rpcResult = { data: { ok: true, state: 'deadbeef', expires_at: '2026-12-26T01:10:00Z', authorize_url: AUTH_URL }, error: null };
globalThis.__done = false;
(async function () {
  try {
    var r = await app.startLunaBotConnect();
    var ok = {
      ok: r.ok, href: window.location.href, authorize_url: r.authorize_url,
      rpcName: callsOf('rpc').length ? callsOf('rpc')[0].name : '',
      rpcArgs: callsOf('rpc').length ? callsOf('rpc')[0].args : 'x'
    };
    window.location.href = APP_BASE;
    logs.length = 0; fake.calls.length = 0;
    fake.rpcResult = { data: { ok: false, reason: 'member_only', message: '아르카나 라이브 정식 회원만 스푼 연동을 할 수 있습니다.' }, error: null };
    var r2 = await app.startLunaBotConnect();
    var fail = { ok: r2.ok, reason: r2.reason, href: window.location.href, toast: lastToast() };
    fake.rpcResult = { data: null, error: { message: 'boom' } };
    var r3 = await app.startLunaBotConnect();
    var err = { ok: r3.ok, reason: r3.reason, toast: lastToast() };
    globalThis.__res = { ok: ok, fail: fail, err: err };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "콜백: ?spoon=connected → 완료 토스트 · 상태 새로고침 · 주소에서 spoon 쿼리만 정리": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.spoonRow = { status: 'connected', bot_style: { tone: 'warm' } };
window.location.search = '?v=20261226&spoon=connected';
window.location.href = APP_BASE + '?v=20261226&spoon=connected';
globalThis.__done = false;
(async function () {
  try {
    var r = app.consumeSpoonCallback();
    await app._lunaBotStatusTask;
    var afterSearch = window.location.search;
    var afterHref = window.location.href;
    var t1 = toasts().join(' | ');
    var cleaned1 = historyCalls[0] || '';
    historyCalls.length = 0; logs.length = 0;
    var none = app.consumeSpoonCallback();
    globalThis.__res = {
      ok: r.ok, status: r.status,
      toast: t1,
      cleaned: cleaned1,
      afterSearch: afterSearch, afterHref: afterHref,
      statusAfter: app._lunaBotStatus,
      badge: btnText('lunaBotStatusBadge'),
      controlsShown: !hidden('lunaBotControls'),
      noneResult: none === null && historyCalls.length === 0 && logs.length === 0
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "콜백: ?spoon=error&spoon_msg=... → 한국어 안내 토스트 · 주소 정리 · 상태 새로고침": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.spoonRow = null;
window.location.search = '?spoon=error&spoon_code=denied&spoon_msg=' + encodeURIComponent('스푼 연동 동의가 취소되었어요. 다시 시도해 주세요.');
window.location.href = APP_BASE + window.location.search;
globalThis.__done = false;
(async function () {
  try {
    var r = app.consumeSpoonCallback();
    await app._lunaBotStatusTask;
    var t1 = toasts().join(' | ');
    var cleaned1 = historyCalls[0] || '';
    var search1 = window.location.search;
    logs.length = 0; historyCalls.length = 0;
    window.location.search = '?spoon=error&spoon_code=invalid_state';
    window.location.href = APP_BASE + window.location.search;
    var r2 = app.consumeSpoonCallback();
    await app._lunaBotStatusTask;
    globalThis.__res = {
      ok: r.ok, code: r.code, msg: r.message,
      toast: t1,
      cleaned: cleaned1, searchAfter: search1,
      statusRefreshed: app._lunaBotStatus,
      second: { ok: r2.ok, code: r2.code, toast: lastToast(), cleaned: historyCalls[0] || '', msgHasKorean: r2.message.indexOf('스푼') !== -1 }
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "콜백: 주소에 spoon 파라미터가 없으면 아무 것도 하지 않는다": r"""
reset();
window.location.search = '?v=20261226120000';
window.location.href = APP_BASE + '?v=20261226120000';
var r = app.consumeSpoonCallback();
globalThis.__res = {
  none: r === null,
  noHistory: historyCalls.length === 0,
  noToast: logs.length === 0,
  hrefKept: window.location.href === APP_BASE + '?v=20261226120000',
  parseNull: app.readSpoonCallbackParams('?v=1&a=2') === null && app.readSpoonCallbackParams('') === null
};
""",

    # ── 기본 매니저 버튼 규격 ────────────────────────────────────────────
    "기본 매니저: 7종 버튼이 spoon-bot-send 규격(kind·nickname·message)대로 보내고 결과를 보여 준다": r"""
reset();
app.state.currentUser = 'u-counselor';
function okResp(kind, text) {
  return { data: { ok: true, code: 'sent', message: '방송 채팅으로 보냈습니다.', kind: kind, arcanaKind: false, mentionsArcana: false, text: text, length: text.length, live: { liveId: 1, title: '달빛 타로 방송', listenerCount: 12 } }, error: null };
}
globalThis.__done = false;
(async function () {
  try {
    var out = {};
    var kinds = ['welcome', 'like_react', 'thanks_gift', 'break', 'closing'];
    var bodies = {};
    var titles = {};
    for (var i = 0; i < kinds.length; i++) {
      var k = kinds[i];
      fake.onInvoke = (function (kk) { return function () { return okResp(kk, kk + ' 문구입니다 :)'); }; })(k) ;
      var r = await app.sendLunaBot(k);
      bodies[k] = lastBody();
      titles[k] = btnText('lunaBotResultTitle');
      out[k] = r.ok;
    }
    // 첫 자기소개: 체크박스 기본 체크 → custom + 지정 문구
    fake.onInvoke = function (name, opts) { return okResp('custom', opts.body.message); };
    var introR = await app.sendLunaBot('intro');
    bodies.intro = lastBody();
    titles.intro = btnText('lunaBotResultTitle');
    out.intro = introR.ok;

    // 닉네임을 적으면 welcome/like_react/thanks_gift 에만 nickname 이 붙는다
    document.getElementById('lunaBotNicknameInput').value = '  달빛  ';
    fake.onInvoke = function () { return okResp('welcome', '달빛님, 어서 오세요!'); };
    await app.sendLunaBot('welcome');
    var withNick = lastBody();
    await app.sendLunaBot('like_react');
    var withNickLike = lastBody();
    await app.sendLunaBot('thanks_gift');
    var withNickThanks = lastBody();
    await app.sendLunaBot('break');
    var breakNoNick = lastBody();
    // 직접 멘트
    fake.onInvoke = function () { return okResp('custom', 'custom 문구입니다 :)'); };
    document.getElementById('lunaBotCustomInput').value = '오늘 방송 시작합니다!';
    await app.sendLunaBot('custom');
    var customBody = lastBody();
    var customText = btnText('lunaBotResultText');
    var customMeta = btnText('lunaBotResultMeta');
    var lastTitle = btnText('lunaBotResultTitle');
    // 빈 멘트 · 200자 초과는 서버로 보내지 않는다
    var before = invokes().length;
    document.getElementById('lunaBotCustomInput').value = '   ';
    var emptyRes = await app.sendLunaBot('custom');
    document.getElementById('lunaBotCustomInput').value = new Array(202).join('가');
    var longRes = await app.sendLunaBot('custom');
    var after = invokes().length;
    // 글자 수 표시
    document.getElementById('lunaBotCustomInput').value = '다섯글자야';
    var counted = app.updateLunaBotCustomCount();
    var countText = btnText('lunaBotCustomCount');
    globalThis.__res = {
      out: out, bodies: bodies, titles: titles,
      withNick: withNick, withNickLike: withNickLike, withNickThanks: withNickThanks,
      introNoNickSeen: breakNoNick,
      customBody: customBody, customText: customText, customMeta: customMeta, lastTitle: lastTitle,
      emptyRes: emptyRes.reason, longRes: longRes.reason, noExtraInvoke: before === after,
      counted: counted, countText: countText,
      allFnName: invokes().every(function (c) { return c.name === 'spoon-bot-send'; }),
      resultShown: !hidden('lunaBotResultBox'),
      toasts: toasts().length
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "첫 자기소개: 체크박스(기본 체크)에 따라 아르카나 라이브 이름이 들어가고 저장된 방 소개가 200자 안에서 붙는다": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.onInvoke = function (name, opts) {
  var dry = opts.body.dryRun === true;
  var m = String(opts.body.message || '');
  return { data: { ok: true, code: dry ? 'dry_run' : 'sent', kind: 'custom', text: m, length: m.length, mentionsArcana: false }, error: null };
};
globalThis.__done = false;
(async function () {
  try {
    var toggle = document.getElementById('lunaBotIntroArcanaToggle');
    toggle.checked = true;
    app._lunaBotData = { status: 'connected', bot_style: { roomIntro: '  편안한 타로 방송입니다.  ' } };
    await app.sendLunaBot('intro');
    var b1 = lastBody();
    var t1 = btnText('lunaBotResultTitle');
    // 체크 해제 → 방송 매니저 소개만 (아르카나 라이브 없음)
    toggle.checked = false;
    await app.sendLunaBot('intro');
    var b2 = lastBody();
    // 방 소개가 아주 길면 200자에서 자른다
    toggle.checked = true;
    app._lunaBotData = { status: 'connected', bot_style: { roomIntro: new Array(260).join('가') } };
    await app.sendLunaBot('intro');
    var b3 = lastBody();
    // 저장된 방 소개가 없으면 지정 문구 그대로
    app._lunaBotData = { status: 'connected', bot_style: {} };
    await app.sendLunaBot('intro');
    var b4 = lastBody();
    // 미리보기(dryRun)에서도 같은 문구
    app.setLunaBotPreviewMode(true);
    toggle.checked = true;
    app._lunaBotData = { status: 'connected', bot_style: { roomIntro: '편안한 타로 방송입니다.' } };
    await app.sendLunaBot('intro');
    var b5 = lastBody();
    var t5 = btnText('lunaBotResultTitle');
    // 방 소개가 있어도 체크 해제면 지정 문구만
    app.setLunaBotPreviewMode(false);
    toggle.checked = false;
    await app.sendLunaBot('intro');
    var b6 = lastBody();
    globalThis.__res = {
      b1: b1, t1: t1, b2: b2, b3: b3, len3: b3.message.length, b4: b4, b5: b5, t5: t5, b6: b6,
      arcana: LUNA_BOT_INTRO_ARCANA, plain: LUNA_BOT_INTRO_PLAIN
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "미리보기: dryRun 모드를 켜면 같은 버튼이 dryRun:true 로 보내고 '미리보기' 결과를 보여 준다": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.onInvoke = function (name, opts) {
  var b = opts.body;
  return { data: { ok: true, code: 'dry_run', kind: b.kind, text: '[미리보기] ' + b.kind, length: 14, mentionsArcana: false }, error: null };
};
globalThis.__done = false;
(async function () {
  try {
    app.setLunaBotPreviewMode(true);
    var previewPressed = document.getElementById('lunaBotModePreviewBtn').getAttribute('aria-pressed');
    await app.sendLunaBot('welcome');
    var b1 = lastBody();
    var previewTitle = btnText('lunaBotResultTitle');
    var previewText = btnText('lunaBotResultText');
    var previewMeta = btnText('lunaBotResultMeta');
    var previewToast = lastToast();
    app.setLunaBotPreviewMode(false);
    var sendPressed = document.getElementById('lunaBotModeSendBtn').getAttribute('aria-pressed');
    await app.sendLunaBot('welcome');
    var b2 = lastBody();
    globalThis.__res = {
      previewPressed: previewPressed, sendPressed: sendPressed,
      b1: b1, previewTitle: previewTitle, previewText: previewText, previewMeta: previewMeta, previewToast: previewToast,
      b2: b2, hasDryOnB2: Object.prototype.hasOwnProperty.call(b2, 'dryRun')
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "타로 전용: call_next 는 닉네임 필수, queue_status·open 은 규격대로 보낸다": r"""
reset();
app.state.currentUser = 'u-counselor';
fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'call_next', text: '[아르카나 라이브] 다음 내담자: 하늘님!', length: 28, mentionsArcana: true }, error: null };
globalThis.__done = false;
(async function () {
  try {
    var before = invokes().length;
    var noNick = await app.sendLunaBot('call_next');
    var afterNoNick = invokes().length;
    document.getElementById('lunaBotNicknameInput').value = '하늘';
    await app.sendLunaBot('call_next');
    var callNext = lastBody();
    await app.sendLunaBot('queue_status');
    var queueBody = lastBody();
    await app.sendLunaBot('open');
    var openBody = lastBody();
    var openTitle = btnText('lunaBotResultTitle');
    var openMeta = btnText('lunaBotResultMeta');
    globalThis.__res = {
      noNickReason: noNick.reason, noInvokeWhenNoNick: before === afterNoNick && afterNoNick === before,
      callNext: callNext, queueBody: queueBody, openBody: openBody,
      openTitle: openTitle, openMeta: openMeta,
      unknown: (await app.sendLunaBot('nope')).reason,
      noDryRunByDefault: Object.prototype.hasOwnProperty.call(openBody, 'dryRun') === false
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "실패 응답: 서버 오류 코드·안내를 그대로 보여 주고 reauth_required 면 패널을 재연동 상태로 바꾼다": r"""
reset();
app.state.currentUser = 'u-counselor';
globalThis.__done = false;
(async function () {
  try {
    fake.onInvoke = function () {
      return { data: null, error: { message: 'Edge Function returned a non-2xx status code', context: { json: function () { return Promise.resolve({ ok: false, code: 'not_live', message: '지금 스푼 방송 중이 아니에요. 방송을 켠 뒤 다시 시도해 주세요.' }); } } } };
    };
    var r1 = await app.sendLunaBot('welcome');
    var fail1 = { ok: r1.ok, code: r1.code, message: r1.message, title: btnText('lunaBotResultTitle'), text: btnText('lunaBotResultText'), meta: btnText('lunaBotResultMeta'), toast: lastToast() };
    fake.onInvoke = function () {
      return { data: { ok: false, code: 'reauth_required', message: '스푼 연동이 만료돼요. 다시 연동해 주세요.' }, error: null };
    };
    app._lunaBotStatus = 'connected';
    var r2 = await app.sendLunaBot('welcome');
    var afterReauth = { status: app._lunaBotStatus, connectShown: !hidden('lunaBotConnectBtn'), controlsHidden: hidden('lunaBotControls'), badge: btnText('lunaBotStatusBadge') };
    fake.onInvoke = function () { return { data: null, error: { message: 'non-2xx', context: { json: function () { return Promise.reject(new Error('no body')); } } } }; };
    var r3 = await app.sendLunaBot('break');
    fake.onInvoke = function () { throw new Error('offline'); };
    var r4 = await app.sendLunaBot('closing');
    globalThis.__res = {
      fail1: fail1, afterReauth: afterReauth,
      r3: { ok: r3.ok, code: r3.code, message: r3.message },
      r4: { ok: r4.ok, code: r4.code, message: r4.message }
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 타로 리액션 3단계 ────────────────────────────────────────────────
    "미니 타로: 78장 중 1장을 랜덤으로 뽑아 [카드 · 키워드] 문구를 만들고 custom 으로 보낸다": r"""
reset();
app.state.currentUser = 'u-counselor';
var deck = FULL_78_DECK;
var starIdx = -1;
for (var i = 0; i < deck.length; i++) { if (deck[i].id === 'maj-17') starIdx = i; }
var seq = [(starIdx + 0.5) / deck.length, 0];
app._lunaBotRng = function () { return seq.length ? seq.shift() : 0; };
var built = app.buildLunaBotMiniTarotMessage('달빛');
var exact = built.message;
var len = built.message.length;
seq = [(starIdx + 0.5) / deck.length, 0];
app._lunaBotRng = function () { return seq.length ? seq.shift() : 0; };
var noNick = app.buildLunaBotMiniTarotMessage('').message;
document.getElementById('lunaBotNicknameInput').value = '달빛';
seq = [(starIdx + 0.5) / deck.length, 0];
app._lunaBotRng = function () { return seq.length ? seq.shift() : 0; };
globalThis.__done = false;
(async function () {
  try {
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'custom', mentionsArcana: false, text: exact, length: len, live: { liveId: 5, title: '달빛 타로' } }, error: null };
    var out = await app.sendLunaBotMiniTarot();
    var sent = { body: lastBody(), title: btnText('lunaBotResultTitle'), text: btnText('lunaBotResultText'), ok: out.ok, cardName: out.cardName, keyword: out.keyword, spreadHidden: hidden('lunaBotSpreadBox') };
    app.setLunaBotPreviewMode(true);
    seq = [(starIdx + 0.5) / deck.length, 0];
    app._lunaBotRng = function () { return seq.length ? seq.shift() : 0; };
    fake.invokeResult = { data: { ok: true, code: 'dry_run', kind: 'custom', text: exact, length: len, mentionsArcana: false }, error: null };
    await app.sendLunaBotMiniTarot();
    var preview = { body: lastBody(), title: btnText('lunaBotResultTitle') };
    globalThis.__res = {
      specsFound: starIdx >= 0,
      exact: exact, len: len, noNick: noNick, built: built,
      sent: sent, preview: preview
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "미니 타로: 78장 모두 200자 이하 문구가 되고 메이저·마이너 이름이 알맞다": r"""
reset();
app.state.currentUser = 'u-counselor';
var deck = FULL_78_DECK;
var worst = 0, anyOver = false, anyArcana = false, anyEmptyBracket = false;
var samples = {};
for (var i = 0; i < deck.length; i++) {
  var idx = i, hookIdx = i % 7;
  var rs = [(idx + 0.5) / deck.length, (hookIdx + 0.5) / 7];
  app._lunaBotRng = (function (arr) { return function () { return arr.length ? arr.shift() : 0; }; })(rs);
  var m = app.buildLunaBotMiniTarotMessage('가나다라마바사아자차카타파하가나다라마바');
  if (m.message.length > 200) anyOver = true;
  if (m.message.length > worst) worst = m.message.length;
  if (m.message.indexOf('아르카나') !== -1) anyArcana = true;
  if (m.message.indexOf('[]') !== -1 || m.message.indexOf('[ · ') !== -1) anyEmptyBracket = true;
  if (i === 0) samples.maj0 = m.message;
  if (i === 17) samples.maj17 = m.message;
  if (i === 22) samples.min1 = m.message;
  if (i === 77) samples.last = m.message;
}
globalThis.__res = {
  deckLen: deck.length, anyOver: anyOver, worst: worst, anyArcana: anyArcana, anyEmptyBracket: anyEmptyBracket, samples: samples
};
""",
    "3장 흐름: 중복 없는 3장(과거·현재·흐름)을 뽑아 [과거] · [현재] · [흐름] 문구로 보내고 3장 배열을 보여 준다": r"""
reset();
app.state.currentUser = 'u-counselor';
document.getElementById('lunaBotNicknameInput').value = '달빛';
// 별(17) · 태양(19) · 세계(21) 가 차례로 뽑히도록 난수 고정. (뽑은 카드는 풀에서 빠지므로 인덱스가 줄어든다)
var seq3 = [17.5 / 78, 18.5 / 77, 19.5 / 76, 0.01];
app._lunaBotRng = function () { return seq3.length ? seq3.shift() : 0.01; };
var built = app.buildLunaBotThreeCardMessage('달빛');
seq3 = [17.5 / 78, 18.5 / 77, 19.5 / 76, 0.01];
app._lunaBotRng = function () { return seq3.length ? seq3.shift() : 0.01; };
globalThis.__done = false;
(async function () {
  try {
    var msg = built.message;
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'custom', text: msg, length: msg.length, mentionsArcana: false, live: { liveId: 7, title: '달빛 타로' } }, error: null };
    var out = await app.sendLunaBotThreeCardFlow();
    var sent = {
      body: lastBody(), title: btnText('lunaBotResultTitle'), text: btnText('lunaBotResultText'), ok: out.ok,
      spreadBoxShown: !hidden('lunaBotSpreadBox'), spreadTitle: btnText('lunaBotSpreadTitle'), listHtml: document.getElementById('lunaBotSpreadList').innerHTML,
      rows: (document.getElementById('lunaBotSpreadList').innerHTML.match(/<li /g) || []).length
    };
    // 미리보기(dryRun)에서도 같은 문구 + 3장 배열
    app.setLunaBotPreviewMode(true);
    seq3 = [17.5 / 78, 18.5 / 77, 19.5 / 76, 0.01];
    app._lunaBotRng = function () { return seq3.length ? seq3.shift() : 0.01; };
    fake.invokeResult = { data: { ok: true, code: 'dry_run', kind: 'custom', text: msg, length: msg.length, mentionsArcana: false }, error: null };
    await app.sendLunaBotThreeCardFlow();
    var preview = { body: lastBody(), title: btnText('lunaBotResultTitle'), spreadBoxShown: !hidden('lunaBotSpreadBox'), rows: (document.getElementById('lunaBotSpreadList').innerHTML.match(/<li /g) || []).length };
    // 일반 버튼을 누르면 배열 박스는 숨는다
    app.setLunaBotPreviewMode(false);
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'welcome', text: '어서 오세요 :)', length: 9, mentionsArcana: false }, error: null };
    await app.sendLunaBot('welcome');
    var hiddenAfterNormal = hidden('lunaBotSpreadBox');
    globalThis.__res = { built: built, sent: sent, preview: preview, hiddenAfterNormal: hiddenAfterNormal, flowLines: LUNA_BOT_FLOW_SUMMARY_LINES.length };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "켈틱 크로스: 중복 없는 10장을 뽑아 핵심 3곳(현재·걸림돌·최종 결과)만 요약 전송하고 10장 배열을 화면에 보여 준다": r"""
reset();
app.state.currentUser = 'u-counselor';
document.getElementById('lunaBotNicknameInput').value = '달빛';
app._lunaBotRng = seededRng(424242);
var built = app.buildLunaBotCelticMessage('달빛');
app._lunaBotRng = seededRng(424242);
globalThis.__done = false;
(async function () {
  try {
    var msg = built.message;
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'custom', text: msg, length: msg.length, mentionsArcana: false, live: { liveId: 8, title: '달빛 타로' } }, error: null };
    var out = await app.sendLunaBotCelticCross();
    var listHtml = document.getElementById('lunaBotSpreadList').innerHTML;
    var sent = {
      body: lastBody(), title: btnText('lunaBotResultTitle'), text: btnText('lunaBotResultText'), ok: out.ok,
      spreadBoxShown: !hidden('lunaBotSpreadBox'), spreadTitle: btnText('lunaBotSpreadTitle'), listHtml: listHtml,
      rows: (listHtml.match(/<li /g) || []).length
    };
    // 미리보기(dryRun): 같은 방식으로 뽑아 문구 + 10장 전체 배열을 보여 준다
    app.setLunaBotPreviewMode(true);
    app._lunaBotRng = seededRng(424242);
    fake.invokeResult = { data: { ok: true, code: 'dry_run', kind: 'custom', text: msg, length: msg.length, mentionsArcana: false }, error: null };
    await app.sendLunaBotCelticCross();
    var preview = { body: lastBody(), title: btnText('lunaBotResultTitle'), spreadBoxShown: !hidden('lunaBotSpreadBox'), rows: (document.getElementById('lunaBotSpreadList').innerHTML.match(/<li /g) || []).length, text: btnText('lunaBotResultText') };
    globalThis.__res = { built: built, sent: sent, preview: preview, positions: LUNA_BOT_CELTIC_POSITIONS, keyPositions: LUNA_BOT_CELTIC_KEY_POSITIONS };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "타로 리액션 안전 점검: 3장·10장 모두 중복 없음 · 200자 이하 · 아르카나 홍보 문구 없음 (난수 300번 반복)": r"""
reset();
app.state.currentUser = 'u-counselor';
var longNick = new Array(21).join('가');
app._lunaBotRng = seededRng(987654);
var badLen = 0, badDup = 0, badArcana = 0, maxLen = 0, badFormat = 0;
var n = 300;
for (var i = 0; i < n; i++) {
  var a = app.buildLunaBotThreeCardMessage(longNick);
  var b = app.buildLunaBotCelticMessage(longNick);
  var m = app.buildLunaBotMiniTarotMessage(longNick);
  if (a.message.length > 200 || b.message.length > 200 || m.message.length > 200) badLen++;
  maxLen = Math.max(maxLen, a.message.length, b.message.length, m.message.length);
  if ([a, b, m].some(function (x) { return x.message.indexOf('아르카나') !== -1; })) badArcana++;
  var ids3 = a.spread.map(function (r) { return r.cardId; });
  var ids10 = b.spread.map(function (r) { return r.cardId; });
  if (ids3.length !== 3 || ids3.indexOf(ids3[0], 1) !== -1 || ids3.indexOf(ids3[1], 2) !== -1) badDup++;
  if (ids10.length !== 10) badDup++;
  var seen = {};
  for (var k = 0; k < ids10.length; k++) { if (seen[ids10[k]]) badDup++; seen[ids10[k]] = true; }
  if (a.message.indexOf('[과거] ') === -1 || a.message.indexOf('[현재] ') === -1 || a.message.indexOf('[흐름] ') === -1) badFormat++;
  if (b.message.indexOf('[현재] ') === -1 || b.message.indexOf('[걸림돌] ') === -1 || b.message.indexOf('[최종 결과] ') === -1) badFormat++;
  if (b.message.indexOf('[바탕]') !== -1 || b.message.indexOf('[목표]') !== -1 || b.message.indexOf('[과거]') !== -1) badFormat++;
  if (a.message.indexOf(a.spread[0].name + ' · ' + a.spread[0].keyword) === -1) badFormat++;
  if (b.message.indexOf(b.spread[9].name + ' · ' + b.spread[9].keyword) === -1) badFormat++;
}
globalThis.__res = { n: n, badLen: badLen, badDup: badDup, badArcana: badArcana, badFormat: badFormat, maxLen: maxLen, longNickLen: longNick.length };
""",
    "타로 리액션 버튼: 감사 영역에 3단계 버튼이 함께 있고 thanks_gift 는 순수 감사 그대로다": r"""
reset();
app.state.currentUser = 'u-counselor';
var panelStart = html_full.indexOf('id="lunaBotControls"');
var tarotStart = html_full.indexOf('<details id="lunaBotTarotSection"');
var block = panelStart >= 0 && tarotStart > panelStart ? html_full.slice(panelStart, tarotStart) : '';
globalThis.__res = {
  miniNearThanks: block.indexOf("app.sendLunaBot('thanks_gift')") !== -1 && block.indexOf('app.sendLunaBotMiniTarot()') !== -1,
  threeTierInOrder: block.indexOf('app.sendLunaBotMiniTarot()') > block.indexOf("app.sendLunaBot('thanks_gift')")
    && block.indexOf('app.sendLunaBotThreeCardFlow()') > block.indexOf('app.sendLunaBotMiniTarot()')
    && block.indexOf('app.sendLunaBotCelticCross()') > block.indexOf('app.sendLunaBotThreeCardFlow()'),
  thanksText: block.indexOf('🥄 스푼·선물 감사') !== -1,
  labels: ['🔮 스푼 1장 미니', '🌙 스푼 3장 흐름', '👑 큰 스푼 켈틱 크로스 요약'].every(function (t) { return block.indexOf(t) !== -1; }),
  promoNote: block.indexOf('아르카나 홍보 문구는 넣지 않아요') !== -1
};
""",

    # ── 방별 말투 저장 ─────────────────────────────────────────────────
    "말투 저장: arcana_spoon_set_bot_style(p_style) 규격으로 저장하고 서버가 정리한 결과를 되돌려 채운다": r"""
reset();
app.state.currentUser = 'u-counselor';
document.getElementById('lunaBotToneSelect').value = 'calm';
document.getElementById('lunaBotRoomIntroInput').value = '  조용한 타로 방송입니다.  ';
document.getElementById('lunaBotGreetingsInput').value = '안녕하세요 {nickname}님! 반가워요 :)\n\n  어서 와요 {nickname}님  ';
document.getElementById('lunaBotLikeInput').value = '하트 감사해요!';
document.getElementById('lunaBotThanksInput').value = '{nickname}님, 선물 정말 감사합니다!\n또 와 주세요!';
fake.rpcResult = { data: { ok: true, bot_style: { tone: 'calm', roomIntro: '조용한 타로 방송입니다.', greetings: ['안녕하세요 {nickname}님! 반가워요 :)', '어서 와요 {nickname}님'], likeReactions: ['하트 감사해요!'], thanksReactions: ['{nickname}님, 선물 정말 감사합니다!', '또 와 주세요!'] } }, error: null };
globalThis.__done = false;
(async function () {
  try {
    var r = await app.saveLunaBotStyle();
    var rc = callsOf('rpc')[0] || {};
    var saved = {
      ok: r.ok,
      rpcName: rc.name, args: rc.args,
      statusText: btnText('lunaBotStyleStatus'),
      toast: lastToast(),
      toneAfter: document.getElementById('lunaBotToneSelect').value,
      introAfter: document.getElementById('lunaBotRoomIntroInput').value
    };
    fake.rpcResult = { data: { ok: false, reason: 'not_connected' }, error: null };
    var r2 = await app.saveLunaBotStyle();
    var fail = { ok: r2.ok, reason: r2.reason, message: r2.message, status: app._lunaBotStatus, connectShown: !hidden('lunaBotConnectBtn'), controlsHidden: hidden('lunaBotControls'), statusText: btnText('lunaBotStyleStatus') };
    globalThis.__res = { saved: saved, fail: fail };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 화면 연결 ──────────────────────────────────────────────────────
    "화면 연결: 로비 렌더와 상담사 설정 열기에서 패널이 상담사에게만 보이고 상태를 조회한다": r"""
reset();
app.state.currentUser = 'u-counselor';
app.state.rooms = [];
fake.spoonRow = null;
app.renderLobby();
var shownForStaff = !hidden('lunaBotPanel');
var shownForStaffConnectBtn = !hidden('lunaBotConnectBtn');
app.state.currentUser = 'u-client';
app.renderLobby();
var hiddenForClient = hidden('lunaBotPanel');
app.state.currentUser = 'u-counselor';
fake.calls.length = 0;
app.toggleCounselorSettings();
globalThis.__done = false;
(async function () {
  try {
    if (app._lunaBotStatusTask) { try { await app._lunaBotStatusTask; } catch (e) {} }
    await Promise.resolve();
    globalThis.__res = {
      shownForStaff: shownForStaff,
      shownForStaffConnectBtn: shownForStaffConnectBtn,
      hiddenForClient: hiddenForClient,
      settingsOpened: !hidden('counselorSettingsBody'),
      statusQueried: callsOf('select').some(function (c) { return c.table === 'spoon_connection_status'; }),
      statusAfterOpen: app._lunaBotStatus,
      badge: btnText('lunaBotStatusBadge')
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
}


ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)
ctx.eval("var html_full = " + json.dumps(html) + ";")


def drain():
    for _ in range(4000):
        if ctx.eval("globalThis.__done === true"):
            return True
        ctx.execute_pending_job()
    return False


res = {}


def run(name, code):
    ctx.eval("globalThis.__done = false; globalThis.__res = null;")
    ctx.eval(code)
    if ctx.eval("globalThis.__done === true || globalThis.__res !== null"):
        ok = True
    else:
        ok = drain()
    return json.loads(ctx.eval("JSON.stringify(globalThis.__res)")) if ok else None


for name, code in SCENARIOS.items():
    res[name] = run(name, code)

checks = []


def add(name, ok, detail=None):
    checks.append((name, bool(ok), detail))


# ── 정적 구조 ─────────────────────────────────────────────────────────────
a = res["정적: 패널이 상담사 설정 안에 있고 모든 버튼·입력칸·안내 문구가 있다"]
add("아르카나 봇 패널이 #counselorSettingsBody 안(상담사 설정 · 정산)에 들어가고 처음엔 숨김 상태다",
    a and a["inSettingsBody"] and a["panelBlockFound"] and a["panelStartsHidden"], a)
add("패널 제목 '🎙️ 아르카나 봇 · 스푼 방송 매니저'와 상태 배지, '스푼으로 아르카나 봇 연동하기' 버튼(app.startLunaBotConnect)이 있다",
    a and a["title"] and a["hasBadge"] and a["hasConnect"], a)
add("안내 한 줄 '앱을 등록한 스푼 계정이 곧 봇 계정으로 채팅해요. 등록한 본인 방송에는 연동되지 않으며, 다른 DJ분이 동의해 주신 방송에서만 작동해요.'가 있고 '최종 심사 승인 전' 문구는 없다",
    a and a["hasNotice"], a)
add("기본 매니저 7종 버튼(intro·welcome·like_react·thanks_gift·break·closing·custom)과 라벨이 모두 있다",
    a and a["managerButtons"] and a["managerLabels"], a)
add("'👋 첫 자기소개' 옆에 includeArcana 체크박스(lunaBotIntroArcanaToggle, 기본 체크)가 있다",
    a and a["introToggle"], a)
add("직접 멘트는 200자 제한(maxlength=200)과 글자 수 표시(updateLunaBotCustomCount)가 있다",
    a and a["customMax200"], a)
add("'🔮 스푼 1장 미니'·'🌙 스푼 3장 흐름'·'👑 큰 스푼 켈틱 크로스 요약' 3단계 버튼과 3장·10장 배열 박스(lunaBotSpreadBox)가 있고 '🥄 스푼·선물 감사' 버튼도 그대로다",
    a and a["miniTarotBtn"] and a["flow3Btn"] and a["celticBtn"] and a["spreadBox"] and a["thanksGiftKept"], a)
add("타로 전용 3종(call_next·queue_status·open)은 접히는 <details id='lunaBotTarotSection'> 섹션에 분리돼 있다",
    a and a["tarotInDetails"] and a["tarotButtons"] and a["tarotLabels"], a)
add("미리보기(dryRun) 모드 버튼(📤 실제 보내기 / 👁 미리보기)과 결과·미리보기 영역, 닉네임 입력칸이 있다",
    a and a["hasPreview"] and a["resultBox"] and a["nicknameInput"], a)
add("방별 말투(따뜻하게·밝게·차분하게)·방 소개 한 줄·인사말·좋아요·감사 예시 입력칸과 저장 버튼이 있다",
    a and a["styleInputs"] and a["tones"], a)
add("프런트는 README 규격의 상태 보기·세 RPC·spoon-bot-send 만 쓰고 토큰 표(spoon_connections)는 읽지 않으며 '스푼 공식/제휴' 표기가 없다",
    a and a["usesOnlyReadmeApis"] and a["noOfficialClaim"], a)

hh = res["정적: 로비 상단 제목 줄이 모바일에서 두 줄로 정돈된다 (flex-wrap · 배지 전체 너비)"]
add("로비 상단 헤더(#roomListHeader)가 flex-wrap 두 줄 구조로 바뀌고 제목은 keep-all, 제목 칸은 flex-1 min-w-0 이다",
    hh and hh["hasHeader"] and hh["flexWrap"] and hh["titleKeepsWords"] and hh["titleFlex1"], hh)
add("방 개수 배지(#roomCountBadge)는 모바일에서 basis-full 전체 너비 줄, 넓은 화면에서는 sm:basis-auto 로 돌아오고 새로고침 버튼은 shrink-0 이다",
    hh and hh["badgeFullRow"] and hh["badgeId"] and hh["refreshShrink0"], hh)
add("기존 제목·안내 문구와 새로고침 버튼은 그대로이고, 배지를 가두던 shrink-0 래퍼(좁은 칸 원인)는 없어졌다",
    hh and hh["textsKept"] and hh["noShrink0Wrapper"], hh)

# ── 상태 조회 ─────────────────────────────────────────────────────────────
b = res["상태 조회: 미연동이면 '스푼으로 아르카나 봇 연동하기' 버튼만 보이고 상태 보기 뷰만 읽는다"]
add("미연동이면 상태 'none'·배지 '미연동', '스푼으로 아르카나 봇 연동하기' 버튼이 보이고 멘트 버튼 영역은 숨겨진다",
    b and b["status"] == "none" and b["badge"] == "미연동" and b["connectShown"] and b["connectLabel"] == "스푼으로 아르카나 봇 연동하기" and b["controlsHidden"] and b["statusText"].count("연결되지 않았") == 1, b)
add("연동 상태는 spoon_connection_status 를 select('*').maybeSingle() 로만 읽고 토큰 표·rpc 는 건드리지 않는다",
    b and b["table"] == "spoon_connection_status" and b["cols"] == "*" and b["maybeSingle"] == 1 and not b["touchedTokenTable"] and b["rpcCalls"] == 0, b)

c = res["상태 조회: 연동됨이면 멘트 버튼과 저장된 방별 말투가 채워진다"]
add("연동됨이면 상태 'connected'·배지 '연동됨', 연동 버튼은 숨고 멘트 버튼 영역이 보인다",
    c and c["status"] == "connected" and c["badge"] == "연동됨" and c["connectHidden"] and c["controlsShown"], c)
add("저장된 bot_style(말투·방 소개·인사말·좋아요·감사 예시)이 입력칸에 그대로 채워진다",
    c and c["tone"] == "bright" and c["roomIntro"] == "편안한 타로 방송입니다." and c["greetings"] == "안녕하세요 {nickname}님! 반가워요 :)" and c["like"] == "하트 감사해요!" and c["thanks"] == "{nickname}님, 선물 정말 감사합니다!", c)

d = res["상태 조회: reauth_required 면 재연동 버튼이 보이고, 조회 실패면 확인 실패 안내"]
f1 = (d or {}).get("first") or {}
add("reauth_required 면 배지 '재연동 필요', '스푼으로 아르카나 봇 다시 연동하기' 버튼이 보이고 멘트 버튼은 숨겨진다",
    d and f1.get("status") == "reauth_required" and f1.get("badge") == "재연동 필요" and f1.get("connectShown") and f1.get("connectLabel") == "스푼으로 아르카나 봇 다시 연동하기" and f1.get("controlsHidden") and "토큰 갱신 실패" in f1.get("statusText", ""), d)
add("조회가 실패하면 상태 'error'·배지 '확인 실패'로 안내한다",
    d and d.get("errStatus") == "error" and d.get("errBadge") == "확인 실패" and "불러오지 못했어요" in d.get("errText", ""), d)

e = res["권한: 일반 내담자에게는 패널이 숨겨지고 버튼·연동 호출이 거부된다"]
add("일반 내담자는 아르카나 봇 패널이 숨겨지고 상태 조회·연동 시작·멘트 전송·말투 저장·타로 리액션이 모두 counselor_only 로 거부된다",
    e and e["panelHidden"] and e["r1"] == "counselor_only" and e["r2"] == "counselor_only" and e["r3"] == "counselor_only" and e["r4"] == "counselor_only" and e["r5"] == "counselor_only" and e["noServerCall"], e)

f = res["권한: 체험 모드 상담사는 연동 버튼 대신 체험 모드 안내만 보인다"]
add("체험 모드 상담사는 배지 '체험 모드'·연동 버튼 숨김·체험 모드 안내만 보이고 서버를 건드리지 않는다",
    f and f["status"] == "demo" and f["badge"] == "체험 모드" and f["connectHidden"] and f["controlsHidden"] and "체험 모드" in f["statusText"] and f["sendReason"] == "demo" and f["noServerCall"], f)

# ── 연동 시작 · 콜백 ──────────────────────────────────────────────────────
g = res["연동 시작: arcana_spoon_oauth_start RPC 성공 시 authorize_url 로 이동한다"]
gok = (g or {}).get("ok") or {}
gfail = (g or {}).get("fail") or {}
gerr = (g or {}).get("err") or {}
add("연동 시작 버튼은 arcana_spoon_oauth_start 를 인자 없이 부르고 성공하면 location.href = data.authorize_url 로 이동한다",
    g and gok.get("ok") and gok.get("rpcName") == "arcana_spoon_oauth_start" and gok.get("rpcArgs") is None and gok.get("href", "").startswith("https://developers.spooncast.net/kr/oauth/authorize?") and gok.get("authorize_url") == gok.get("href"), g)
add("RPC 가 거절하거나 오류면 이동하지 않고 한국어 안내 토스트만 띄운다",
    g and gfail.get("ok") is False and gfail.get("href") == "https://ddakdagury80-crypto.github.io/arcana-live/" and "정식 회원만" in gfail.get("toast", "") and gerr.get("ok") is False and "스푼 연동을 시작하지 못했어요" in gerr.get("toast", ""), g)

h = res["콜백: ?spoon=connected → 완료 토스트 · 상태 새로고침 · 주소에서 spoon 쿼리만 정리"]
add("?spoon=connected 로 돌아오면 연동 완료 토스트를 띄우고 주소에서 spoon 만 지워 다른 쿼리(v=20261226)는 남긴다",
    h and h["ok"] and "연동이 완료됐어요" in h["toast"] and h["cleaned"] == "https://ddakdagury80-crypto.github.io/arcana-live/?v=20261226" and h["afterSearch"] == "?v=20261226", h)
add("콜백 뒤 연동 상태를 새로고침해 '연동됨' 배지와 멘트 버튼 영역으로 바뀐다",
    h and h["statusAfter"] == "connected" and h["badge"] == "연동됨" and h["controlsShown"], h)
add("spoon 파라미터가 없는 주소에서는 아무 것도 하지 않는다", h and h["noneResult"], h)

i = res["콜백: ?spoon=error&spoon_msg=... → 한국어 안내 토스트 · 주소 정리 · 상태 새로고침"]
add("?spoon=error&spoon_msg=... 면 spoon_msg 한국어 안내를 토스트로 띄우고 주소를 정리하며 상태를 새로고침한다",
    i and i.get("ok") is False and i.get("code") == "denied" and "스푼 연동 동의가 취소되었어요" in i.get("toast", "") and i.get("cleaned") == "https://ddakdagury80-crypto.github.io/arcana-live/" and i.get("searchAfter") == "" and i.get("statusRefreshed") == "none", i)
add("spoon_msg 가 없으면 코드별 한국어 안내(invalid_state)로 대신한다",
    i and i.get("second", {}).get("ok") is False and i["second"].get("code") == "invalid_state" and "스푼" in i["second"].get("toast", "") and i["second"].get("msgHasKorean") and i["second"].get("cleaned") == "https://ddakdagury80-crypto.github.io/arcana-live/", i)

j = res["콜백: 주소에 spoon 파라미터가 없으면 아무 것도 하지 않는다"]
add("spoon 파라미터가 없으면 토스트·주소 변경 없이 그대로 두고 파서도 null 을 돌려준다",
    j and j["none"] and j["noHistory"] and j["noToast"] and j["hrefKept"] and j["parseNull"], j)

# ── 기본 매니저 버튼 규격 ─────────────────────────────────────────────────
k = res["기본 매니저: 7종 버튼이 spoon-bot-send 규격(kind·nickname·message)대로 보내고 결과를 보여 준다"]
bodies = (k or {}).get("bodies") or {}
add("5종 버튼이 각각 {kind} 만 담아 spoon-bot-send 로 보낸다 (welcome·like_react·thanks_gift·break·closing)",
    k and all(bodies.get(x) == {"kind": x} for x in ["welcome", "like_react", "thanks_gift", "break", "closing"]) and k["out"]["intro"], k)
add("'👋 첫 자기소개'는 kind:'custom' + 지정 소개 문구로 보내고 결과 제목은 '전송 완료 · 👋 첫 자기소개'다",
    k and bodies.get("intro", {}).get("kind") == "custom" and bodies["intro"]["message"].startswith("안녕하세요! 아르카나 라이브 AI타로봇 아르카나 봇이에요. 방장님 방송 진행과 타로 리액션을 도와드릴게요 :)") and "전송 완료" in k["titles"]["intro"] and "첫 자기소개" in k["titles"]["intro"], k)
add("닉네임을 적으면 welcome·like_react·thanks_gift 에 nickname 이 붙고, break 에는 붙지 않는다",
    k and k["withNick"].get("nickname") == "달빛" and k["withNick"].get("kind") == "welcome"
    and k["withNickLike"].get("nickname") == "달빛" and k["withNickThanks"].get("nickname") == "달빛"
    and "nickname" not in k["introNoNickSeen"], k)
add("직접 멘트는 {kind:'custom', message} 로 보내고 결과 영역에 문구·글자 수·방송 제목이 뜬다",
    k and k["customBody"] == {"kind": "custom", "message": "오늘 방송 시작합니다!"} and k["customText"] == "custom 문구입니다 :)" and "글자 수 15 / 200자" in k["customMeta"] and "방송: 달빛 타로 방송" in k["customMeta"] and "전송 완료" in k["lastTitle"], k)
add("빈 멘트·200자 초과 멘트는 서버로 보내지 않고 막으며, 글자 수 표시가 '5 / 200자'로 갱신된다",
    k and k["emptyRes"] == "invalid_message" and k["longRes"] == "message_too_long" and k["noExtraInvoke"] and k["counted"] == 5 and k["countText"] == "5 / 200자", k)
add("모든 호출이 'spoon-bot-send' 함수 하나로 나가고 결과 영역이 보인다",
    k and k["allFnName"] and k["resultShown"], k)

t = res["첫 자기소개: 체크박스(기본 체크)에 따라 아르카나 라이브 이름이 들어가고 저장된 방 소개가 200자 안에서 붙는다"]
arcana_intro = "안녕하세요! 아르카나 라이브 AI타로봇 아르카나 봇이에요. 방장님 방송 진행과 타로 리액션을 도와드릴게요 :)"
plain_intro = "안녕하세요! 방장님 방송 진행을 도와드리는 AI타로봇 아르카나 봇이에요. 편하게 즐겨 주세요 :)"
add("체크(기본)면 \"안녕하세요! 아르카나 라이브 AI타로봇 아르카나 봇이에요. ...\" 문구 뒤에 저장된 roomIntro 가 붙어 custom 으로 나간다 (200자 이하)",
    t and t["b1"] == {"kind": "custom", "message": arcana_intro + " 편안한 타로 방송입니다."} and len(t["b1"]["message"]) <= 200 and t["arcana"] == arcana_intro and "첫 자기소개" in t["t1"], t)
add("체크 해제 면 \"안녕하세요! 방장님 방송 진행을 도와드리는 AI타로봇 아르카나 봇이에요. 편하게 즐겨 주세요 :)\" 만 custom 으로 나간다 (아르카나 라이브 없음 · roomIntro 도 안 붙임)",
    t and t["b2"] == {"kind": "custom", "message": plain_intro} and t["plain"] == plain_intro and "아르카나 라이브" not in t["b2"]["message"] and "아르카나 봇이에요" in t["b2"]["message"] and t["b6"] == {"kind": "custom", "message": plain_intro}, t)
add("저장된 roomIntro 가 길면 200자에서 잘라 넘지 않고, roomIntro 가 없으면 지정 문구 그대로 보낸다",
    t and t["len3"] == 200 and t["b3"]["message"].startswith(arcana_intro) and t["b4"] == {"kind": "custom", "message": arcana_intro}, t)
add("첫 자기소개 미리보기(dryRun)도 같은 문구로 나가고 결과 제목에 '미리보기'가 뜬다",
    t and t["b5"] == {"kind": "custom", "message": arcana_intro + " 편안한 타로 방송입니다.", "dryRun": True} and "미리보기" in t["t5"] and "첫 자기소개" in t["t5"], t)

m = res["미리보기: dryRun 모드를 켜면 같은 버튼이 dryRun:true 로 보내고 '미리보기' 결과를 보여 준다"]
add("👁 미리보기 모드를 켜면 보내는 본문에 dryRun:true 가 붙고 결과 제목이 '미리보기'로 바뀐다 (kind 는 그대로 welcome)",
    m and m["previewPressed"] == "true" and m["b1"] == {"kind": "welcome", "dryRun": True} and "미리보기" in m["previewTitle"] and m["previewText"] == "[미리보기] welcome" and "미리보기예요" in m["previewToast"], m)
add("📤 실제 보내기로 되돌리면 dryRun 없이 보낸다",
    m and m["sendPressed"] == "true" and m["b2"] == {"kind": "welcome"} and not m["hasDryOnB2"], m)

n = res["타로 전용: call_next 는 닉네임 필수, queue_status·open 은 규격대로 보낸다"]
add("닉네임 없이 '다음 내담자 부르기'를 누르면 보내지 않고 닉네임을 요청한다",
    n and n["noNickReason"] == "invalid_nickname" and n["noInvokeWhenNoNick"], n)
add("닉네임을 적으면 call_next 는 {kind:'call_next', nickname}, queue_status·open 은 {kind} 만 보낸다 (count 는 서버 자동 집계)",
    n and n["callNext"] == {"kind": "call_next", "nickname": "하늘"} and n["queueBody"] == {"kind": "queue_status"} and n["openBody"] == {"kind": "open"} and n["noDryRunByDefault"], n)
add("아르카나 안내가 포함된 응답이면 결과 영역에 '아르카나 라이브 안내 포함'을 표시하고, 알 수 없는 kind 는 거부한다",
    n and "아르카나 라이브 안내 포함" in n["openMeta"] and "전송 완료" in n["openTitle"] and n["unknown"] == "invalid_kind", n)

o = res["실패 응답: 서버 오류 코드·안내를 그대로 보여 주고 reauth_required 면 패널을 재연동 상태로 바꾼다"]
add("409 not_live 응답(error.context.json)이면 서버 message 를 결과 영역·토스트에 그대로 보여 준다",
    o and o["fail1"]["ok"] is False and o["fail1"]["code"] == "not_live" and "지금 스푼 방송 중이 아니에요" in o["fail1"]["text"] and "보내지 못했어요" in o["fail1"]["title"] and "not_live" in o["fail1"]["meta"] and "지금 스푼 방송 중이 아니에요" in o["fail1"]["toast"], o)
add("reauth_required 응답이면 상태를 재연동 필요로 바꿔 연동 버튼을 다시 보여 준다",
    o and o["afterReauth"]["status"] == "reauth_required" and o["afterReauth"]["connectShown"] and o["afterReauth"]["controlsHidden"] and o["afterReauth"]["badge"] == "재연동 필요", o)
add("본문 없는 HTTP 오류·네트워크 예외도 한국어 안내로 바꿔 보여 준다",
    o and o["r3"]["ok"] is False and o["r3"]["code"] == "http_error" and "처리하지 못했어요" in o["r3"]["message"] and o["r4"]["ok"] is False and o["r4"]["code"] == "network" and "서버에 연결하지 못했어요" in o["r4"]["message"], o)

# ── 타로 리액션 3단계 ─────────────────────────────────────────────────────
p = res["미니 타로: 78장 중 1장을 랜덤으로 뽑아 [카드 · 키워드] 문구를 만들고 custom 으로 보낸다"]
add("달빛 + 더 스타(maj-17) → \"달빛님 스푼 감사합니다! 오늘의 카드: [별 · 희망] — 기다리던 좋은 흐름이 슬쩍 열리는 날이에요 ✨\" 문구가 나온다",
    p and p["exact"] == "달빛님 스푼 감사합니다! 오늘의 카드: [별 · 희망] — 기다리던 좋은 흐름이 슬쩍 열리는 날이에요 ✨" and p["len"] <= 200 and "아르카나" not in p["exact"], p)
add("닉네임이 없으면 '스푼 감사합니다!'로 시작하고, 있으면 '○○님 스푼 감사합니다!'로 시작한다",
    p and p["noNick"].startswith("스푼 감사합니다! 오늘의 카드: [별 · 희망] — ") and p["exact"].startswith("달빛님 스푼 감사합니다!"), p)
add("보내면 spoon-bot-send 를 {kind:'custom', message} 로 부르고 결과 제목에 '스푼 1장 미니'가 뜬다 (아르카나 홍보 문구 없음 · 1장은 배열 박스 숨김)",
    p and p["sent"]["ok"] and p["sent"]["body"] == {"kind": "custom", "message": p["exact"]} and "스푼 1장 미니" in p["sent"]["title"] and p["sent"]["text"] == p["exact"] and "아르카나" not in p["sent"]["body"]["message"] and p["sent"]["spreadHidden"], p)
add("미리보기 모드에서는 같은 미니 타로 문구를 dryRun:true 로 보낸다",
    p and p["preview"]["body"] == {"kind": "custom", "message": p["exact"], "dryRun": True} and "미리보기" in p["preview"]["title"], p)

q = res["미니 타로: 78장 모두 200자 이하 문구가 되고 메이저·마이너 이름이 알맞다"]
s = (q or {}).get("samples") or {}
add("78장 전체가 200자 이하 문구가 되고 '아르카나' 언급·빈 카드 이름이 없다",
    q and q["deckLen"] == 78 and not q["anyOver"] and q["worst"] <= 200 and not q["anyArcana"] and not q["anyEmptyBracket"], q)
add("메이저는 번호를 뗀 이름(바보·별), 마이너는 수트+수 이름(완드 에이스)과 첫 키워드로 [카드 · 키워드]가 만들어진다",
    q and s.get("maj0", "").find("[바보 · ") != -1 and s.get("maj17", "").find("[별 · 희망]") != -1 and s.get("min1", "").find("[완드 에이스 · ") != -1, q)

r3 = res["3장 흐름: 중복 없는 3장(과거·현재·흐름)을 뽑아 [과거] · [현재] · [흐름] 문구로 보내고 3장 배열을 보여 준다"]
rb = (r3 or {}).get("built") or {}
rs = (r3 or {}).get("sent") or {}
rp = (r3 or {}).get("preview") or {}
flow_expected = "달빛님 스푼 감사해요! [과거] 별 · 희망 · [현재] 태양 · 성공 · [흐름] 세계 · 완성 — 과거의 흐름이 현재를 거쳐 새 방향으로 이어지는 중이에요 ✨"
add("\"○○님 스푼 감사해요! [과거] ○○ · [현재] ○○ · [흐름] ○○ — 짧은 총평\" 형식이고 3장은 서로 다른 카드다",
    r3 and rb.get("message") == flow_expected and len(rb.get("spread") or []) == 3 and len({x["cardId"] for x in rb.get("spread") or []}) == 3 and [x["position"] for x in rb.get("spread") or []] == ["과거", "현재", "흐름"], r3)
add("보내면 {kind:'custom', message} 로 나가고 결과 제목에 '스푼 3장 흐름'이 뜬다",
    r3 and rs.get("ok") and rs.get("body") == {"kind": "custom", "message": flow_expected} and "스푼 3장 흐름" in rs.get("title", "") and rs.get("text") == flow_expected and len(flow_expected) <= 200 and "아르카나" not in flow_expected, r3)
add("결과 박스 아래에 '🌙 스푼 3장 흐름 · 3장 배열'(위치명·카드명·키워드 3줄)이 보이고, 미리보기(dryRun)에서도 같은 배열이 보인다",
    r3 and rs.get("spreadBoxShown") and "3장 배열" in rs.get("spreadTitle", "") and rs.get("rows") == 3 and all(x in rs.get("listHtml", "") for x in ["1. 과거", "2. 현재", "3. 흐름", "별", "태양", "세계", "희망", "성공", "완성"])
    and rp.get("spreadBoxShown") and rp.get("rows") == 3 and rp.get("body") == {"kind": "custom", "message": flow_expected, "dryRun": True} and "미리보기" in rp.get("title", ""), r3)
add("일반 멘트 버튼을 누르면 3장 배열 박스는 숨는다", r3 and r3.get("hiddenAfterNormal"), r3)

r10 = res["켈틱 크로스: 중복 없는 10장을 뽑아 핵심 3곳(현재·걸림돌·최종 결과)만 요약 전송하고 10장 배열을 화면에 보여 준다"]
cb = (r10 or {}).get("built") or {}
cs = (r10 or {}).get("sent") or {}
cp = (r10 or {}).get("preview") or {}
positions = ["현재", "걸림돌", "바탕", "과거", "목표", "가까운 미래", "나의 태도", "주변 환경", "바람과 두려움", "최종 결과"]
spread10 = cb.get("spread") or []
cm = cb.get("message", "")
add("중복 없는 10장을 켈틱 크로스 위치 10곳에 차례로 놓는다",
    r10 and len(spread10) == 10 and len({x["cardId"] for x in spread10}) == 10 and [x["position"] for x in spread10] == positions and r10.get("positions") == positions, r10)
add("채팅 요약은 핵심 3곳(현재·걸림돌·최종 결과) 카드만 담고 다른 위치·홍보 문구는 없으며 200자 이하·총평으로 끝난다",
    r10 and cm.startswith("달빛님 큰 스푼 감사합니다! [현재] " + spread10[0]["name"] + " · " + spread10[0]["keyword"] + " · [걸림돌] " + spread10[1]["name"] + " · " + spread10[1]["keyword"] + " · [최종 결과] " + spread10[9]["name"] + " · " + spread10[9]["keyword"] + " — ")
    and len(cm) <= 200 and "아르카나" not in cm and "[바탕]" not in cm and "[과거]" not in cm and "[목표]" not in cm and "[가까운 미래]" not in cm and "✨" in cm, r10)
add("보내면 {kind:'custom', message} 로 나가고 결과 제목에 '큰 스푼 켈틱 크로스 요약'이 뜬다",
    r10 and cs.get("ok") and cs.get("body") == {"kind": "custom", "message": cm} and "큰 스푼 켈틱 크로스 요약" in cs.get("title", "") and cs.get("text") == cm, r10)
add("결과 박스 아래에 '👑 큰 스푼 켈틱 크로스 · 10장 배열'이 10줄(위치명+카드명+키워드)로 보이고 미리보기(dryRun)에서도 10장 전체가 보인다",
    r10 and cs.get("spreadBoxShown") and "10장 배열" in cs.get("spreadTitle", "") and cs.get("rows") == 10
    and all(("%d. %s" % (i + 1, x["position"])) in cs.get("listHtml", "") and x["name"] in cs.get("listHtml", "") and x["keyword"] in cs.get("listHtml", "") for i, x in enumerate(spread10))
    and cp.get("spreadBoxShown") and cp.get("rows") == 10 and cp.get("body") == {"kind": "custom", "message": cm, "dryRun": True} and "미리보기" in cp.get("title", "") and cp.get("text") == cm, r10)

rf = res["타로 리액션 안전 점검: 3장·10장 모두 중복 없음 · 200자 이하 · 아르카나 홍보 문구 없음 (난수 300번 반복)"]
add("300번 반복해도 3장·10장 모두 중복 없는 카드, 200자 이하, 아르카나 홍보 문구 없음, 요약 형식이 유지된다 (닉네임 20자)",
    rf and rf["n"] == 300 and rf["badLen"] == 0 and rf["badDup"] == 0 and rf["badArcana"] == 0 and rf["badFormat"] == 0 and rf["maxLen"] <= 200 and rf["longNickLen"] == 20, rf)
add("가장 긴 문구도 200자에 여유가 있다", rf and rf["maxLen"] <= 200, rf)

rt = res["타로 리액션 버튼: 감사 영역에 3단계 버튼이 함께 있고 thanks_gift 는 순수 감사 그대로다"]
add("'🔮 스푼 1장 미니' → '🌙 스푼 3장 흐름' → '👑 큰 스푼 켈틱 크로스 요약' 이 '🥄 스푼·선물 감사' 아래 감사 영역에 차례로 있고, 아르카나 홍보 문구 없음을 적었다",
    rt and rt["miniNearThanks"] and rt["threeTierInOrder"] and rt["thanksText"] and rt["labels"] and rt["promoNote"], rt)

# ── 말투 저장 ────────────────────────────────────────────────────────────
t2 = res["말투 저장: arcana_spoon_set_bot_style(p_style) 규격으로 저장하고 서버가 정리한 결과를 되돌려 채운다"]
tsaved = (t2 or {}).get("saved") or {}
targs = (tsaved.get("args") or {})
tp = targs.get("p_style") or {}
add("arcana_spoon_set_bot_style 를 p_style {tone, roomIntro, greetings, likeReactions, thanksReactions} 로 부른다 (빈 줄은 빼고 줄 단위 배열)",
    t2 and tsaved.get("ok") and tsaved.get("rpcName") == "arcana_spoon_set_bot_style" and tp.get("tone") == "calm" and tp.get("roomIntro") == "조용한 타로 방송입니다."
    and tp.get("greetings") == ["안녕하세요 {nickname}님! 반가워요 :)", "어서 와요 {nickname}님"] and tp.get("likeReactions") == ["하트 감사해요!"]
    and tp.get("thanksReactions") == ["{nickname}님, 선물 정말 감사합니다!", "또 와 주세요!"], t2)
add("저장이 끝나면 서버가 돌려준 bot_style 을 입력칸에 다시 채우고 상태 문구·토스트를 보여 준다",
    t2 and "저장했어요" in tsaved.get("statusText", "") and "말투·인사를 저장했어요" in tsaved.get("toast", "") and tsaved.get("toneAfter") == "calm" and tsaved.get("introAfter") == "조용한 타로 방송입니다.", t2)
tf = (t2 or {}).get("fail") or {}
add("not_connected 로 거절되면 '스푼 연동을 먼저 해 주세요.' 안내와 함께 미연동 상태(연동 버튼)로 바꾼다",
    t2 and tf.get("ok") is False and tf.get("reason") == "not_connected" and "스푼 연동을 먼저" in tf.get("message", "") and tf.get("status") == "none" and tf.get("connectShown") and tf.get("controlsHidden"), t2)

# ── 화면 연결 ────────────────────────────────────────────────────────────
u = res["화면 연결: 로비 렌더와 상담사 설정 열기에서 패널이 상담사에게만 보이고 상태를 조회한다"]
add("로비를 그리면 상담사에게는 아르카나 봇 패널(연동 버튼 포함)이 보이고, 일반 내담자에게는 숨겨진다",
    u and u["shownForStaff"] and u["shownForStaffConnectBtn"] and u["hiddenForClient"], u)
add("'상담사 설정 · 정산'을 열면 아르카나 봇 상태를 조회해 배지·연동 버튼을 갱신한다",
    u and u["settingsOpened"] and u["statusQueried"] and u["statusAfterOpen"] == "none" and u["badge"] == "미연동", u)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:900])
print()
print("총 %d개 · 실패 %d개" % (len(checks), fails))
raise SystemExit(1 if fails else 0)
