# 🎙️ 로비 '아르카나 봇' 바로가기 버튼 + 아르카나 봇 전용 페이지(/lunabot/) 자체 점검
#   사용법: python3 supabase/테스트_루나봇_전용페이지_바로가기_앱로직.py
#
# 확인하는 것
#   · 로비 상단(헤더 바로 아래)에 '🎙️ 아르카나 봇' 바로가기 버튼(#lunaBotShortcutRow)이 있고
#     처음엔 숨김이며, 정식 로그인한 모든 회원(내담자·상담사·관리자)에게 보이고 체험 모드·비로그인에게는 숨는지
#   · 바로가기를 누르면 로비는 그대로 두고 ./lunabot/ 전용 리모컨 페이지를 새 화면(_blank·noopener)으로 여는지
#     (체험 모드·비로그인은 열지 않고 안내만)
#   · '상담사 설정 · 정산' 안 #lunaBotPanel(상담사·관리자 전용)과 스크롤·금빛 링 강조(.lunabot-focus-flash)는 그대로 있는지
#   · 아르카나 봇 패널 안에 '📱 전용 화면으로 열기' 링크(./lunabot/)가 있는지
#   · 로비 제목 줄(#roomListHeader)은 손대지 않았는지(바로가기가 제목 줄 밖에 있는지)
#   · lunabot/index.html: PWA(manifest·아이콘·sw) / 미노출(robots·noindex) /
#     미로그인·익명·프로필 없음 → '← 무료 가입 · 로그인하러 가기'(../) 안내 /
#     정식 회원(내담자·상담사·관리자) → 바로 리모컨(상태 배지·연동·미리보기·기본 매니저 6종·직접 멘트 200자·
#     타로 리액션 3단계(1장·3장·켈틱 크로스 10장)·타로 전용 접힘 섹션·방별 말투 저장)
#   · 타로 리액션 300회 반복: 중복 없음 · 200자 이하 · 아르카나 홍보 문구 없음
#   · lunabot/index.html 덱 78장이 index.html FULL_78_DECK 과 같은지
#   · 빌드 번호(index · build.txt · lunabot) 일치

import json, os, re, struct, quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
index_html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
luna_html = open(os.path.join(ROOT, 'lunabot', 'index.html'), encoding='utf-8').read()
build_txt = open(os.path.join(ROOT, 'build.txt'), encoding='utf-8').read().strip()
robots_root = open(os.path.join(ROOT, 'robots.txt'), encoding='utf-8').read()
sitemap = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, 'sitemap.xml')) else ''

luna_src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', luna_html, re.S))
index_src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', index_html, re.S))

# ── lunabot 전용 페이지용 최소 브라우저·서버 흉내내기 ──────────────────────
HARNESS = r"""
var window = globalThis;
function fakeEl() {
  return {
    classList: { add(){}, remove(){}, toggle(){ return false; }, contains(){ return false; } },
    style: { setProperty(){} }, textContent: '', innerHTML: '', value: '', checked: false, dataset: {},
    addEventListener(){}, scrollIntoView(){}, appendChild(){}, focus(){}, querySelectorAll(){ return []; }
  };
}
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
var document = {
  getElementById(id){ return trackedEl(id); },
  querySelector(){ return null; },
  querySelectorAll(){ return []; },
  createElement(){ return fakeEl(); },
  head: { appendChild(){} },
  documentElement: null,
  body: fakeEl(),
  activeElement: null,
  visibilityState: 'visible',
  addEventListener(){}
};
document.documentElement = fakeEl();
var _store = {};
var localStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_store, k) ? _store[k] : null; },
  setItem(k, v){ _store[k] = String(v); }, removeItem(k){ delete _store[k]; }
};
var _ss = {};
var sessionStorage = {
  getItem(k){ return Object.prototype.hasOwnProperty.call(_ss, k) ? _ss[k] : null; },
  setItem(k, v){ _ss[k] = String(v); }, removeItem(k){ delete _ss[k]; }
};
var setInterval = function () { return 1; };
var clearInterval = function () {};
var pendingTimers = [];
var setTimeout = function (fn) { pendingTimers.push(fn); return pendingTimers.length; };
var clearTimeout = function () {};
var logs = [];
var alert = function (m) { logs.push('alert:' + m); };
var confirm = function () { logs.push('confirm:' + m); return true; };
window.addEventListener = function () {};
window.scrollTo = function () {};
window.matchMedia = function () { return { matches: false }; };
window.navigator = { standalone: false };
var PAGE_BASE = 'https://ddakdagury80-crypto.github.io/arcana-live/lunabot/';
window.location = { hash: '', search: '', href: PAGE_BASE, hostname: 'ddakdagury80-crypto.github.io', origin: 'https://ddakdagury80-crypto.github.io', pathname: '/arcana-live/lunabot/' };
window.history = { replaceState: function (s, t, u) { window.location.href = String(u); } };

var fake = {
  calls: [],
  session: null,
  profileRow: null,
  profileError: null,
  spoonRow: null,
  spoonError: null,
  invokeResult: null,
  onInvoke: null,
  onRpc: null,
  rpcResult: null,
  from: function (table) {
    var q = {
      _table: table, _op: null, _single: false,
      select: function (cols) { this._op = 'select'; fake.calls.push({ kind: 'select', table: table, cols: String(cols || '') }); return this; },
      maybeSingle: function () { this._single = true; fake.calls.push({ kind: 'maybeSingle', table: table }); return this; },
      eq: function (col, val) { fake.calls.push({ kind: 'eq', table: table, col: col, val: val }); return this; },
      then: function (res) {
        var out = { data: null, error: null };
        if (this._op === 'select') {
          if (table === 'spoon_connection_status') {
            out = { data: fake.spoonRow === undefined ? null : fake.spoonRow, error: fake.spoonError || null };
          } else if (table === 'profiles') {
            out = { data: this._single ? (fake.profileRow === undefined ? null : fake.profileRow) : [], error: fake.profileError || null };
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
    getSession: function () {
      fake.calls.push({ kind: 'auth', name: 'getSession' });
      return Promise.resolve({ data: { session: fake.session } });
    }
  }
};
window.supabase = { createClient: function () { return fake; } };
var fetch = function () { return Promise.resolve({ ok: true, json: function(){ return Promise.resolve({}); }, text: function(){ return Promise.resolve(''); } }); };
"""

BASE = r"""
function el(id) { return document.getElementById(id); }
function hidden(id) { return document.getElementById(id).classList.contains('hidden'); }
function callsOf(kind) { return fake.calls.filter(function (c) { return c.kind === kind; }); }
function invokes() { return fake.calls.filter(function (c) { return c.kind === 'invoke'; }); }
function lastInvoke() { var iv = invokes(); return iv.length ? iv[iv.length - 1] : null; }
function lastToast() { var t = logs.filter(function (m) { return m.indexOf('toast:') === 0; }); return t.length ? t[t.length - 1] : ''; }
function seededRng(seed) { var s = seed; return function () { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; }; }
function makeSession(id, anonymous) { return { user: { id: id, is_anonymous: !!anonymous, user_metadata: {} }, access_token: 'tok-' + id }; }
function reset() {
  fake.calls.length = 0;
  fake.session = null;
  fake.profileRow = null;
  fake.profileError = null;
  fake.spoonRow = null;
  fake.spoonError = null;
  fake.invokeResult = null;
  fake.onInvoke = null;
  fake.onRpc = null;
  fake.rpcResult = null;
  logs.length = 0;
  pendingTimers.length = 0;
  _tracked = {};
  window.location.href = PAGE_BASE;
  app.role = ''; app.userId = ''; app.status = null; app.data = null; app.statusTask = null;
  app.previewMode = false; app.connecting = false; app.authorizeUrl = ''; app.rng = null; app.lastMini = null;
  app.toast = function (m, ms) { logs.push('toast:' + m); };
  el('loadingView').classList.remove('hidden');
  el('loginGuideView').classList.add('hidden');
  el('botView').classList.add('hidden');
  el('lunaBotControls').classList.add('hidden');
  el('lunaBotConnectBtn').classList.remove('hidden');
  el('lunaBotConnectBtn').disabled = false;
  el('lunaBotStatusBadge').textContent = '확인 중';
  el('lunaBotStatusBadge').className = 'badge';
  el('lunaBotStatusText').textContent = '';
  el('loginGuideText').textContent = '';
  el('lunaBotResultBox').classList.add('hidden');
  el('lunaBotResultTitle').textContent = '';
  el('lunaBotResultText').textContent = '';
  el('lunaBotResultMeta').textContent = '';
  el('lunaBotSpreadBox').classList.add('hidden');
  el('lunaBotSpreadTitle').textContent = '';
  el('lunaBotSpreadList').innerHTML = '';
  el('lunaBotNicknameInput').value = '';
  el('lunaBotCustomInput').value = '';
  el('lunaBotCustomCount').textContent = '0 / 200자';
  el('lunaBotCustomCount').className = 'counter';
  el('lunaBotStyleStatus').textContent = '';
  el('lunaBotToneSelect').value = 'warm';
  el('lunaBotRoomIntroInput').value = '';
  el('lunaBotGreetingsInput').value = '';
  el('lunaBotLikeInput').value = '';
  el('lunaBotThanksInput').value = '';
  el('lunaBotIntroArcanaToggle').checked = true;
}
async function staffReady(role) {
  reset();
  fake.session = makeSession('u-staff', false);
  fake.profileRow = { role: role || 'counselor' };
  fake.spoonRow = {
    user_id: 'u-staff', status: 'connected',
    bot_style: {
      tone: 'warm', roomIntro: '편안한 타로 방송입니다.',
      greetings: ['안녕하세요 {nickname}님! 반가워요 :)'],
      likeReactions: ['하트 감사해요!'],
      thanksReactions: ['{nickname}님, 선물 정말 감사합니다!']
    }
  };
  await app.bootstrap();
  return app.status;
}
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(luna_src)   # lunabot/index.html 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)
ctx.eval("var luna_html_full = " + json.dumps(luna_html) + ";")

# ── index.html 컨텍스트 (기존 아르카나 봇 테스트의 하네스를 그대로 빌려 쓴다) ─────
idx_test_src = open(os.path.join(HERE, '테스트_루나봇_스푼_매니저_앱로직.py'), encoding='utf-8').read()
h_i = re.search(r'HARNESS = r"""(.*?)"""', idx_test_src, re.S)
b_i = re.search(r'BASE = r"""(.*?)"""', idx_test_src, re.S)
ctx_i = quickjs.Context()
ctx_i.eval(h_i.group(1))
ctx_i.eval(index_src)   # index.html 인라인 스크립트 문법 검사 겸함
ctx_i.eval(b_i.group(1))
ctx_i.eval("var html_full = " + json.dumps(index_html) + ";")


def drain(c):
    for _ in range(4000):
        if c.eval("globalThis.__done === true"):
            return True
        c.execute_pending_job()
    return False


def run(c, code):
    c.eval("globalThis.__done = false; globalThis.__res = null;")
    c.eval(code)
    if c.eval("globalThis.__done === true || globalThis.__res !== null"):
        ok = True
    else:
        ok = drain(c)
    return json.loads(c.eval("JSON.stringify(globalThis.__res)")) if ok else None


SCENARIOS = {
    # ── lunabot 정적 구조 ───────────────────────────────────────────────
    "정적: lunabot 전용 페이지에 필요한 요소·문구·API 가 모두 있다": r"""
reset();
var h = luna_html_full;
var tarotStart = h.indexOf('<details id="lunaBotTarotSection"');
var tarotEnd = h.indexOf('</details>', tarotStart);
var tarot = tarotStart >= 0 ? h.slice(tarotStart, tarotEnd) : '';
var beforeTarot = tarotStart >= 0 ? h.slice(0, tarotStart) : h;
function hasKind(part, kind) { return part.indexOf("app.sendLunaBot('" + kind + "')") !== -1; }
globalThis.__res = {
  hasManifest: h.indexOf('<link rel="manifest" href="./manifest.webmanifest"') !== -1,
  hasThemeColor: h.indexOf('<meta name="theme-color" content="#0f1024"') !== -1,
  hasAppleIcon: h.indexOf('rel="apple-touch-icon"') !== -1 && h.indexOf('./icon-192.png') !== -1,
  hasNoindex: /<meta name="robots" content="noindex, nofollow"/.test(h),
  titleLunaBot: /<title>[^<]*아르카나 봇/.test(h),
  backLinkTop: h.indexOf('id="backToArcanaLink" href="../"') !== -1 && h.indexOf('← 아르카나 라이브') !== -1 && h.indexOf('id="backToArcanaLink"') < h.indexOf('id="loadingView"'),
  goLoginBtn: /id="goLoginBtn" href="\.\.\/"/.test(h) && h.indexOf('← 무료 가입 · 로그인하러 가기') !== -1,
  guideTitleMember: h.indexOf('아르카나 라이브 가입 후 바로 사용할 수 있어요') !== -1,
  freeForMembers: h.indexOf('무료로 가입하고 로그인하면 인사 · 리액션 · 퀴즈 · 룰렛 · 추첨 · 타로 리액션까지 바로 쓸 수 있어요') !== -1,
  guideNoJeonyong: (function () { var s = h.indexOf('<section id="loginGuideView"'); var e = h.indexOf('</section>', s); return s >= 0 && e > s && h.slice(s, e).indexOf('전용') === -1; })(),
  metaDescNoJeonyong: /<meta name="description" content="[^"]*리모컨 화면"/.test(h) && /<meta name="description" content="[^"]*전용[^"]*"/.test(h) === false,
  noStaffOnlyGuide: h.indexOf('상담사·관리자 전용') === -1 && h.indexOf('상담사·관리자 계정으로 로그인') === -1 && h.indexOf('상담사·관리자가 아니에요') === -1,
  guideStepLogin: h.indexOf('아르카나 라이브에 로그인 → ‘스푼으로 아르카나 봇 연동하기’') !== -1,
  hasViews: ['loadingView', 'loginGuideView', 'botView'].every(function (id) { return h.indexOf('id="' + id + '"') !== -1; }),
  notice: h.indexOf('앱을 등록한 스푼 계정이 곧 봇 계정으로 채팅해요. 등록한 본인 방송에는 연동되지 않으며, 다른 DJ분이 동의해 주신 방송에서만 작동해요.') !== -1,
  noOfficial: h.indexOf('스푼 공식') === -1 && h.indexOf('제휴') === -1,
  hasBadge: h.indexOf('id="lunaBotStatusBadge"') !== -1,
  hasConnect: h.indexOf('id="lunaBotConnectBtn"') !== -1 && h.indexOf('app.startLunaBotConnect()') !== -1 && h.indexOf('스푼으로 아르카나 봇 연동하기') !== -1,
  hasPreview: h.indexOf('app.setLunaBotPreviewMode(false)') !== -1 && h.indexOf('app.setLunaBotPreviewMode(true)') !== -1 && h.indexOf('📤 실제 보내기') !== -1 && h.indexOf('👁 미리보기') !== -1,
  managerButtons: ['intro', 'welcome', 'like_react', 'thanks_gift', 'break', 'closing'].every(function (k) { return hasKind(beforeTarot, k); }),
  managerLabels: ['👋 첫 자기소개', '🚪 입장 인사', '💖 좋아요 감사', '🥄 스푼·선물 감사', '☕ 잠시 휴식', '🌙 방송 마감', '✍️ 직접 멘트 보내기'].every(function (t) { return h.indexOf(t) !== -1; }),
  introToggle: /id="lunaBotIntroArcanaToggle"[^>]*type="checkbox"[^>]*checked/.test(h) && h.indexOf('‘👋 첫 자기소개’에 ‘아르카나 라이브’ 이름 넣기') !== -1,
  customMax200: /<textarea id="lunaBotCustomInput"[^>]*maxlength="200"/.test(h) && h.indexOf('id="lunaBotCustomCount"') !== -1 && h.indexOf('updateLunaBotCustomCount()') !== -1 && hasKind(h, 'custom'),
  miniTarotBtn: h.indexOf('id="lunaBotMiniTarotBtn"') !== -1 && h.indexOf('app.sendLunaBotMiniTarot()') !== -1 && h.indexOf('🔮 스푼 1장 미니') !== -1,
  flow3Btn: h.indexOf('id="lunaBotFlow3Btn"') !== -1 && h.indexOf('app.sendLunaBotThreeCardFlow()') !== -1 && h.indexOf('🌙 스푼 3장 흐름') !== -1,
  celticBtn: h.indexOf('id="lunaBotCelticBtn"') !== -1 && h.indexOf('app.sendLunaBotCelticCross()') !== -1 && h.indexOf('👑 큰 스푼 켈틱 크로스 요약') !== -1,
  spreadBox: ['lunaBotSpreadBox', 'lunaBotSpreadTitle', 'lunaBotSpreadList'].every(function (id) { return h.indexOf('id="' + id + '"') !== -1; }) && /id="lunaBotSpreadBox" class="card hidden"/.test(h),
  tarotInDetails: tarotStart >= 0 && tarot.indexOf('방장님이 원하실 때만') !== -1 && ['call_next', 'queue_status', 'open'].every(function (k) { return hasKind(tarot, k); }) && ['📣 다음 내담자 부르기', '📋 현재 대기 인원 알리기', '🔮 타로 접수 시작'].every(function (t) { return tarot.indexOf(t) !== -1; }),
  nicknameInput: /id="lunaBotNicknameInput"[^>]*maxlength="20"/.test(h),
  resultBox: ['lunaBotResultBox', 'lunaBotResultTitle', 'lunaBotResultText', 'lunaBotResultMeta'].every(function (id) { return h.indexOf('id="' + id + '"') !== -1; }),
  styleInputs: ['lunaBotToneSelect', 'lunaBotRoomIntroInput', 'lunaBotGreetingsInput', 'lunaBotLikeInput', 'lunaBotThanksInput', 'lunaBotStyleSaveBtn'].every(function (id) { return h.indexOf('id="' + id + '"') !== -1; }) && h.indexOf('app.saveLunaBotStyle()') !== -1,
  tones: h.indexOf('value="warm"') !== -1 && h.indexOf('value="bright"') !== -1 && h.indexOf('value="calm"') !== -1 && h.indexOf('따뜻하게') !== -1 && h.indexOf('밝게') !== -1 && h.indexOf('차분하게') !== -1,
  usesOnlyReadmeApis: luna_html_full.indexOf("from('spoon_connection_status')") !== -1 && luna_html_full.indexOf("rpc('arcana_spoon_oauth_start')") !== -1 && luna_html_full.indexOf("rpc('arcana_spoon_set_bot_style'") !== -1 && luna_html_full.indexOf("invoke('spoon-bot-send'") !== -1 && luna_html_full.indexOf("from('spoon_connections')") === -1,
  supabaseCdn: h.indexOf('cdn.jsdelivr.net/npm/@supabase/supabase-js@2') !== -1,
  lightweight: luna_html_full.indexOf('cdn.tailwindcss.com') === -1 && luna_html_full.length < 150000,
  swRegister: luna_html_full.indexOf("serviceWorker.register('./sw.js')") !== -1,
  deck78: FULL_78_DECK.length === 78
};
""",
    # ── 로그인·역할 처리 ──────────────────────────────────────────────
    "권한: 미로그인·익명 세션은 로그인 안내와 '← 무료 가입 · 로그인하러 가기'(../)를 보여 준다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    var r1 = await app.bootstrap();
    var noSession = {
      ok: r1.ok, reason: r1.reason,
      guideShown: !hidden('loginGuideView'), botHidden: hidden('botView'), loadingHidden: hidden('loadingView'),
      guideText: el('loginGuideText').textContent,
      badge: el('lunaBotStatusBadge').textContent,
      spoonQueries: callsOf('select').filter(function (c) { return c.table === 'spoon_connection_status'; }).length
    };
    reset();
    fake.session = makeSession('anon-1', true);
    var r2 = await app.bootstrap();
    var anon = { ok: r2.ok, reason: r2.reason, guideShown: !hidden('loginGuideView'), botHidden: hidden('botView'), spoonQueries: callsOf('select').filter(function (c) { return c.table === 'spoon_connection_status'; }).length };
    globalThis.__res = { noSession: noSession, anon: anon };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "권한: 내담자(client) 계정도 정식 회원이라 바로 리모컨이 열리고 연동 상태를 조회한다": r"""
reset();
fake.session = makeSession('u-client', false);
fake.profileRow = { role: 'client' };
fake.spoonRow = null;
globalThis.__done = false;
(async function () {
  try {
    var r = await app.bootstrap();
    globalThis.__res = {
      ok: r.ok, reason: r.reason, role: app.role,
      guideShown: !hidden('loginGuideView'), botShown: !hidden('botView'), loadingHidden: hidden('loadingView'),
      badge: el('lunaBotStatusBadge').textContent,
      connectShown: !hidden('lunaBotConnectBtn'), connectLabel: el('lunaBotConnectBtn').textContent,
      controlsHidden: hidden('lunaBotControls'),
      statusText: el('lunaBotStatusText').textContent,
      profileSelect: callsOf('select').filter(function (c) { return c.table === 'profiles'; }).map(function (c) { return c.cols; })[0] || '',
      profileEq: callsOf('eq').filter(function (c) { return c.table === 'profiles'; }).map(function (c) { return c.col + '=' + c.val; })[0] || '',
      queried: callsOf('select').filter(function (c) { return c.table === 'spoon_connection_status'; }).map(function (c) { return c.cols; })[0] || '',
      single: callsOf('maybeSingle').filter(function (c) { return c.table === 'spoon_connection_status'; }).length,
      touchedTokenTable: callsOf('select').some(function (c) { return c.table === 'spoon_connections'; }),
      rpcs: callsOf('rpc').length,
      invokes: invokes().length
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "권한: profiles 행이 없는 로그인(익명 세션 등)은 정식 회원이 아니라 안내만 보여 준다": r"""
reset();
fake.session = makeSession('u-noprofile', false);
fake.profileRow = null;
globalThis.__done = false;
(async function () {
  try {
    var r = await app.bootstrap();
    var missing = {
      ok: r.ok, reason: r.reason, role: app.role,
      guideShown: !hidden('loginGuideView'), botHidden: hidden('botView'),
      guideText: el('loginGuideText').textContent,
      spoonQueries: callsOf('select').filter(function (c) { return c.table === 'spoon_connection_status'; }).length
    };
    reset();
    fake.session = makeSession('u-client', false);
    fake.profileError = { message: 'db down' };
    var r2 = await app.bootstrap();
    var failed = { ok: r2.ok, reason: r2.reason, role: app.role, guideShown: !hidden('loginGuideView'), botHidden: hidden('botView'), guideText: el('loginGuideText').textContent };
    globalThis.__res = { missing: missing, failed: failed };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "권한: 내담자(client)도 연동되면 멘트 보내기와 말투 저장을 할 수 있다": r"""
reset();
fake.session = makeSession('u-client', false);
fake.profileRow = { role: 'client' };
fake.spoonRow = { user_id: 'u-client', status: 'connected', bot_style: { tone: 'warm' } };
globalThis.__done = false;
(async function () {
  try {
    await app.bootstrap();
    var controlsShown = !hidden('lunaBotControls');
    fake.invokeResult = { data: { ok: true, code: 'dry_run', kind: 'welcome', text: '어서 오세요!', length: 6, mentionsArcana: false }, error: null };
    app.setLunaBotPreviewMode(true);
    var out = await app.sendLunaBot('welcome');
    var invokeBody = lastInvoke() ? lastInvoke().body : null;
    fake.rpcResult = { data: { ok: true, bot_style: { tone: 'warm' } }, error: null };
    el('lunaBotToneSelect').value = 'warm';
    var sv = await app.saveLunaBotStyle();
    var rpcCall = callsOf('rpc')[0] || {};
    globalThis.__res = {
      controlsShown: controlsShown, sendOk: out && out.ok, invokeName: lastInvoke() ? lastInvoke().name : '', invokeBody: invokeBody,
      saveOk: sv && sv.ok, rpcName: rpcCall.name || ''
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "권한: 상담사·관리자 계정은 바로 리모컨이 열리고 연동 상태를 조회한다": r"""
reset();
fake.session = makeSession('u-staff', false);
fake.profileRow = { role: 'counselor' };
fake.spoonRow = null;
globalThis.__done = false;
(async function () {
  try {
    var r = await app.bootstrap();
    var counselor = {
      ok: r.ok, role: app.role,
      botShown: !hidden('botView'), guideHidden: hidden('loginGuideView'), loadingHidden: hidden('loadingView'),
      status: app.status,
      badge: el('lunaBotStatusBadge').textContent,
      connectShown: !hidden('lunaBotConnectBtn'),
      connectLabel: el('lunaBotConnectBtn').textContent,
      controlsHidden: hidden('lunaBotControls'),
      statusText: el('lunaBotStatusText').textContent,
      queried: callsOf('select').filter(function (c) { return c.table === 'spoon_connection_status'; }).map(function (c) { return c.cols; })[0] || '',
      single: callsOf('maybeSingle').filter(function (c) { return c.table === 'spoon_connection_status'; }).length,
      touchedTokenTable: callsOf('select').some(function (c) { return c.table === 'spoon_connections'; })
    };
    reset();
    fake.session = makeSession('u-admin', false);
    fake.profileRow = { role: 'admin' };
    fake.spoonRow = null;
    var r2 = await app.bootstrap();
    var admin = { ok: r2.ok, role: app.role, botShown: !hidden('botView') };
    globalThis.__res = { counselor: counselor, admin: admin };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "연동 상태: 연동됨이면 멘트 영역이 열리고 저장된 방별 말투가 입력칸에 채워진다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    var st = await staffReady('counselor');
    globalThis.__res = {
      status: st,
      badge: el('lunaBotStatusBadge').textContent,
      badgeClass: el('lunaBotStatusBadge').className,
      connectHidden: hidden('lunaBotConnectBtn'),
      controlsShown: !hidden('lunaBotControls'),
      statusText: el('lunaBotStatusText').textContent,
      tone: el('lunaBotToneSelect').value,
      roomIntro: el('lunaBotRoomIntroInput').value,
      greetings: el('lunaBotGreetingsInput').value,
      like: el('lunaBotLikeInput').value,
      thanks: el('lunaBotThanksInput').value,
      sendModeOn: el('lunaBotModeSendBtn').className.indexOf('on') !== -1,
      previewModeOff: el('lunaBotModePreviewBtn').className.indexOf('on') === -1
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "연동 상태: reauth_required·revoked·조회 실패면 안내가 바뀌고, 미리보기 토글이 표시를 바꾼다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    reset();
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonRow = { user_id: 'u-staff', status: 'reauth_required', last_error: 'token_expired' };
    await app.bootstrap();
    var reauth = { badge: el('lunaBotStatusBadge').textContent, label: el('lunaBotConnectBtn').textContent, shown: !hidden('lunaBotConnectBtn'), controlsHidden: hidden('lunaBotControls'), text: el('lunaBotStatusText').textContent };

    reset();
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonRow = { user_id: 'u-staff', status: 'revoked' };
    await app.bootstrap();
    var revoked = { badge: el('lunaBotStatusBadge').textContent, label: el('lunaBotConnectBtn').textContent, text: el('lunaBotStatusText').textContent };

    reset();
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonError = { message: 'db down' };
    await app.bootstrap();
    var err = { badge: el('lunaBotStatusBadge').textContent, status: app.status, text: el('lunaBotStatusText').textContent };

    var pv = await staffReady('counselor');
    app.setLunaBotPreviewMode(true);
    var on = { preview: app.previewMode, sendOn: el('lunaBotModeSendBtn').className.indexOf('on') !== -1, prevOn: el('lunaBotModePreviewBtn').className.indexOf('on') !== -1, prevPressed: el('lunaBotModePreviewBtn').getAttribute('aria-pressed') };
    app.setLunaBotPreviewMode(false);
    var off = { preview: app.previewMode, sendOn: el('lunaBotModeSendBtn').className.indexOf('on') !== -1, prevOn: el('lunaBotModePreviewBtn').className.indexOf('on') !== -1 };
    globalThis.__res = { reauth: reauth, revoked: revoked, err: err, on: on, off: off };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "연동 시작: arcana_spoon_oauth_start → data.authorize_url 로 이동하고 실패는 한국어 안내": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    reset();
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonRow = null;
    fake.rpcResult = { data: { ok: true, authorize_url: 'https://developers.spooncast.net/kr/oauth/authorize?client_id=x&state=abc' }, error: null };
    await app.bootstrap();
    var r = await app.startLunaBotConnect();
    var rc = callsOf('rpc')[0] || {};
    var okOut = { ok: r.ok, rpcName: rc.name, href: window.location.href, url: app.authorizeUrl };

    reset();
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonRow = null;
    fake.rpcResult = { data: { ok: false, reason: 'member_only', message: '아르카나 라이브 정식 회원만 스푼 연동을 할 수 있습니다.' }, error: null };
    await app.bootstrap();
    var r2 = await app.startLunaBotConnect();
    var failOut = { ok: r2.ok, reason: r2.reason, href: window.location.href, toast: lastToast() };
    globalThis.__res = { okOut: okOut, failOut: failOut };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    # ── 보내기 ────────────────────────────────────────────────────────
    "보내기: 기본 매니저 6종 + 미리보기(dryRun) + 결과 박스 + 200자 직접 멘트": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'welcome', text: '어서 오세요! 달빛님, 편하게 방송 즐겨 주세요 :)', length: 24, mentionsArcana: false }, error: null };
    el('lunaBotNicknameInput').value = '달빛';
    var rw = await app.sendLunaBot('welcome');
    var welcome = { body: lastInvoke().body, name: lastInvoke().name, resultTitle: el('lunaBotResultTitle').textContent, resultText: el('lunaBotResultText').textContent, resultMeta: el('lunaBotResultMeta').textContent, ok: rw.ok, resultShown: !hidden('lunaBotResultBox'), spreadHidden: hidden('lunaBotSpreadBox') };

    el('lunaBotNicknameInput').value = '';
    var kinds = ['like_react', 'thanks_gift', 'break', 'closing'];
    var bodies = {};
    for (var i = 0; i < kinds.length; i++) {
      fake.invokeResult = { data: { ok: true, code: 'sent', kind: kinds[i], text: '문구-' + kinds[i], length: 10, mentionsArcana: false }, error: null };
      await app.sendLunaBot(kinds[i]);
      bodies[kinds[i]] = lastInvoke().body;
    }

    el('lunaBotNicknameInput').value = '달빛';
    app.setLunaBotPreviewMode(true);
    fake.invokeResult = { data: { ok: true, code: 'dry_run', kind: 'welcome', text: '미리보기 문구', length: 6, mentionsArcana: false }, error: null };
    var rp = await app.sendLunaBot('welcome');
    var preview = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, text: el('lunaBotResultText').textContent, meta: el('lunaBotResultMeta').textContent, toast: lastToast(), ok: rp.ok };
    app.setLunaBotPreviewMode(false);

    // 직접 멘트
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'custom', text: '조금만 기다려 주세요 :)', length: 15, mentionsArcana: false }, error: null };
    el('lunaBotCustomInput').value = '  조금만 기다려 주세요 :)  ';
    var n = app.updateLunaBotCustomCount();
    var countShown = el('lunaBotCustomCount').textContent;
    var rc = await app.sendLunaBot('custom');
    var custom = { body: lastInvoke().body, count: n, countShown: countShown, ok: rc.ok };

    // 빈 멘트 거부
    var callsBefore = invokes().length;
    el('lunaBotCustomInput').value = '   ';
    var re = await app.sendLunaBot('custom');
    var empty = { ok: re.ok, reason: re.reason, noInvoke: invokes().length === callsBefore, toast: lastToast() };

    // 201자 거부 (UTF-16 .length)
    var over = new Array(202).join('가'); // 201자
    el('lunaBotCustomInput').value = over;
    app.updateLunaBotCustomCount();
    var overCount = el('lunaBotCustomCount').textContent;
    var overCountClass = el('lunaBotCustomCount').className;
    var ro = await app.sendLunaBot('custom');
    var tooLong = { ok: ro.ok, reason: ro.reason, noInvoke: invokes().length === callsBefore, toast: lastToast(), len: over.length };

    // 정확히 200자는 통과
    var exact = new Array(201).join('나'); // 200자
    el('lunaBotCustomInput').value = exact;
    await app.sendLunaBot('custom');
    var ok200 = { len: lastInvoke().body.message.length };

    // 알 수 없는 종류
    var rk = await app.sendLunaBot('nope');
    var badKind = { ok: rk.ok, reason: rk.reason, toast: lastToast() };

    globalThis.__res = { welcome: welcome, bodies: bodies, preview: preview, custom: custom, empty: empty, overCount: overCount, overCountClass: overCountClass, tooLong: tooLong, ok200: ok200, badKind: badKind };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "첫 자기소개: includeArcana 체크에 따라 문구가 바뀌고 저장된 방 소개가 200자 안에서 뒤에 붙는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'custom', text: 'x', length: 1, mentionsArcana: true }, error: null };
    el('lunaBotIntroArcanaToggle').checked = true;
    var r1 = await app.sendLunaBot('intro');
    var withArcana = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, ok: r1.ok, spreadHidden: hidden('lunaBotSpreadBox') };
    el('lunaBotIntroArcanaToggle').checked = false;
    var r2 = await app.sendLunaBot('intro');
    var plain = { body: lastInvoke().body };

    // 긴 방 소개(200자) → 200자 안에서 잘림
    app.data.bot_style.roomIntro = new Array(201).join('다');
    el('lunaBotIntroArcanaToggle').checked = true;
    app.previewMode = true;
    await app.sendLunaBot('intro');
    var longIntro = { body: lastInvoke().body, len: lastInvoke().body.message.length, dryRun: lastInvoke().body.dryRun === true };

    globalThis.__res = { withArcana: withArcana, plain: plain, longIntro: longIntro };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "타로 전용 3종: call_next 는 닉네임 필요, queue_status·open 은 바로 보낸다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    fake.invokeResult = { data: { ok: true, code: 'sent', kind: 'call_next', text: 'ok', length: 2, mentionsArcana: true }, error: null };
    el('lunaBotNicknameInput').value = '';
    var callsBefore = invokes().length;
    var r0 = await app.sendLunaBot('call_next');
    var noNick = { ok: r0.ok, reason: r0.reason, noInvoke: invokes().length === callsBefore, toast: lastToast() };

    el('lunaBotNicknameInput').value = '달빛';
    await app.sendLunaBot('call_next');
    var callNext = lastInvoke().body;
    await app.sendLunaBot('queue_status');
    var queue = lastInvoke().body;
    await app.sendLunaBot('open');
    var open = lastInvoke().body;
    globalThis.__res = { noNick: noNick, callNext: callNext, queue: queue, open: open };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    # ── 타로 리액션 3단계 ────────────────────────────────────────────
    "스푼 1장 미니: 78장 중 1장을 뽑아 custom 으로 보내고 3·10장 배열 박스는 숨긴다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotNicknameInput').value = '달빛';
    app.rng = seededRng(12345);
    fake.onInvoke = function (name, opts) { var b = (opts && opts.body) || {}; var msg = String(b.message || ''); return { data: { ok: true, code: b.dryRun ? 'dry_run' : 'sent', kind: b.kind || 'custom', text: msg, length: msg.length, mentionsArcana: false }, error: null }; };
    var out = await app.sendLunaBotMiniTarot();
    var built = app.lastMini;
    globalThis.__res = {
      ok: out.ok, body: lastInvoke().body, message: built.message,
      cardId: built.cardId, cardName: built.cardName, keyword: built.keyword,
      spread: built.spread,
      spreadHidden: hidden('lunaBotSpreadBox'),
      title: el('lunaBotResultTitle').textContent,
      text: el('lunaBotResultText').textContent
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "스푼 3장 흐름: 중복 없는 3장(과거·현재·흐름) + 3장 배열 박스 표시 + 미리보기": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotNicknameInput').value = '달빛';
    app.rng = seededRng(22222);
    fake.onInvoke = function (name, opts) { var b = (opts && opts.body) || {}; var msg = String(b.message || ''); return { data: { ok: true, code: b.dryRun ? 'dry_run' : 'sent', kind: b.kind || 'custom', text: msg, length: msg.length, mentionsArcana: false }, error: null }; };
    await app.sendLunaBotThreeCardFlow();
    var built = app.lastMini;
    var sent = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, spreadShown: !hidden('lunaBotSpreadBox'), spreadTitle: el('lunaBotSpreadTitle').textContent, listHtml: el('lunaBotSpreadList').innerHTML };
    app.setLunaBotPreviewMode(true);
    fake.invokeResult = { data: { ok: true, code: 'dry_run', kind: 'custom', text: built.message, length: built.message.length, mentionsArcana: false }, error: null };
    app.rng = seededRng(22222);
    await app.sendLunaBotThreeCardFlow();
    var prev = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, spreadShown: !hidden('lunaBotSpreadBox'), same: JSON.stringify(app.lastMini.spread) === JSON.stringify(built.spread) };
    globalThis.__res = { built: built, sent: sent, prev: prev };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "큰 스푼 켈틱 크로스: 중복 없는 10장 → 핵심 3곳만 200자 이내 채팅 + 10장 배열 박스 표시": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotNicknameInput').value = '달빛';
    app.rng = seededRng(424242);
    fake.onInvoke = function (name, opts) { var b = (opts && opts.body) || {}; var msg = String(b.message || ''); return { data: { ok: true, code: b.dryRun ? 'dry_run' : 'sent', kind: b.kind || 'custom', text: msg, length: msg.length, mentionsArcana: false }, error: null }; };
    await app.sendLunaBotCelticCross();
    var built = app.lastMini;
    var positions = LUNA_BOT_CELTIC_POSITIONS.slice();
    globalThis.__res = {
      built: built, positions: positions,
      body: lastInvoke().body,
      title: el('lunaBotResultTitle').textContent,
      text: el('lunaBotResultText').textContent,
      spreadShown: !hidden('lunaBotSpreadBox'),
      spreadTitle: el('lunaBotSpreadTitle').textContent,
      listHtml: el('lunaBotSpreadList').innerHTML
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "타로 리액션 안전 점검: 300번 반복해도 3장·10장 모두 중복 없음 · 200자 이하 · 아르카나 홍보 문구 없음": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotNicknameInput').value = '아주아주아주아주긴닉네임스무글자됩니다요'; // 20자
    var badLen = 0, badDup = 0, badArcana = 0, badFormat = 0, maxLen = 0;
    for (var i = 0; i < 300; i++) {
      app.rng = seededRng(1000 + i);
      var b3 = app.buildThreeCardMessage('아주아주아주아주긴닉네임스무글자됩니다요'.slice(0, 20));
      app.rng = seededRng(5000 + i);
      var b10 = app.buildCelticMessage('아주아주아주아주긴닉네임스무글자됩니다요'.slice(0, 20));
      var sets = [[b3, 3, 'spoon'], [b10, 10, 'celtic']];
      for (var s = 0; s < sets.length; s++) {
        var built = sets[s][0], want = sets[s][1];
        maxLen = Math.max(maxLen, built.message.length);
        if (built.message.length > 200) badLen++;
        if (built.spread.length !== want || built.spread.map(function (x) { return x.cardId; }).filter(function (v, idx, a) { return a.indexOf(v) === idx; }).length !== want) badDup++;
        if (built.message.indexOf('아르카나') !== -1) badArcana++;
        if (built.message.indexOf('✨') === -1) badFormat++;
      }
    }
    globalThis.__res = { n: 300, badLen: badLen, badDup: badDup, badArcana: badArcana, badFormat: badFormat, maxLen: maxLen };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    # ── 말투 저장·오류 ───────────────────────────────────────────────
    "말투 저장: arcana_spoon_set_bot_style(p_style) 로 저장하고 서버가 정리한 결과를 되돌려 채운다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotToneSelect').value = 'calm';
    el('lunaBotRoomIntroInput').value = '조용한 타로 방송입니다.';
    el('lunaBotGreetingsInput').value = '안녕하세요 {nickname}님! 반가워요 :)\n\n어서 와요 {nickname}님';
    el('lunaBotLikeInput').value = '하트 감사해요!';
    el('lunaBotThanksInput').value = '{nickname}님, 선물 정말 감사합니다!\n또 와 주세요!';
    fake.rpcResult = { data: { ok: true, bot_style: { tone: 'calm', roomIntro: '조용한 타로 방송입니다.', greetings: ['안녕하세요 {nickname}님! 반가워요 :)', '어서 와요 {nickname}님'], likeReactions: ['하트 감사해요!'], thanksReactions: ['{nickname}님, 선물 정말 감사합니다!', '또 와 주세요!'] } }, error: null };
    var r = await app.saveLunaBotStyle();
    var rc = callsOf('rpc')[0] || {};
    var saved = {
      ok: r.ok, rpcName: rc.name, p_style: (rc.args || {}).p_style,
      statusText: el('lunaBotStyleStatus').textContent, toast: lastToast(),
      toneAfter: el('lunaBotToneSelect').value, introAfter: el('lunaBotRoomIntroInput').value
    };
    fake.rpcResult = { data: { ok: false, reason: 'not_connected' }, error: null };
    var r2 = await app.saveLunaBotStyle();
    var fail = { ok: r2.ok, reason: r2.reason, message: r2.message, status: app.status, connectShown: !hidden('lunaBotConnectBtn'), controlsHidden: hidden('lunaBotControls'), statusText: el('lunaBotStyleStatus').textContent };
    globalThis.__res = { saved: saved, fail: fail };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "오류 처리: 서버 실패 응답(본문 message)을 그대로 보여 주고 not_connected 면 미연동으로 되돌린다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    fake.invokeResult = { data: { ok: false, code: 'not_live', message: '지금 스푼 방송 중이 아니에요. 방송을 켠 뒤 다시 시도해 주세요.' }, error: null };
    var r1 = await app.sendLunaBot('welcome');
    var notLive = { ok: r1.ok, code: r1.code, message: r1.message, title: el('lunaBotResultTitle').textContent, text: el('lunaBotResultText').textContent, meta: el('lunaBotResultMeta').textContent, toast: lastToast() };

    fake.invokeResult = { data: { ok: false, code: 'not_connected', message: '스푼 연동을 먼저 해 주세요.' }, error: null };
    var r2 = await app.sendLunaBot('break');
    var notConnected = { ok: r2.ok, status: app.status, badge: el('lunaBotStatusBadge').textContent, connectShown: !hidden('lunaBotConnectBtn'), controlsHidden: hidden('lunaBotControls') };

    // error.context.json() 으로 본문을 받는 경우
    await staffReady('counselor');
    fake.invokeResult = { data: null, error: { context: { json: function () { return Promise.resolve({ ok: false, code: 'rate_limited', message: '잠시 너무 많은 요청이 있었어요. 잠깐 뒤에 다시 시도해 주세요.' }); } } } };
    var r3 = await app.sendLunaBot('welcome');
    var ctxErr = { ok: r3.ok, code: r3.code, message: r3.message, toast: lastToast() };

    // 본문 없는 오류 → 코드별 한국어 안내
    await staffReady('counselor');
    fake.invokeResult = { data: { ok: false, code: 'chat_frozen' }, error: null };
    var r4 = await app.sendLunaBot('welcome');
    var fallback = { ok: r4.ok, message: r4.message };
    globalThis.__res = { notLive: notLive, notConnected: notConnected, ctxErr: ctxErr, fallback: fallback };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
}


res = {}
for name, code in SCENARIOS.items():
    res[name] = run(ctx, code)

checks = []


def add(name, ok, detail=None):
    checks.append((name, bool(ok), detail))


# ── lunabot 정적 구조 ─────────────────────────────────────────────────────
a = res["정적: lunabot 전용 페이지에 필요한 요소·문구·API 가 모두 있다"]
add("lunabot/index.html: manifest·theme-color·apple-touch-icon·noindex·제목(아르카나 봇) 메타가 있다",
    a and a["hasManifest"] and a["hasThemeColor"] and a["hasAppleIcon"] and a["hasNoindex"] and a["titleLunaBot"], a)
add("상단에 '← 아르카나 라이브' 돌아가기 링크(../)가 있고, 미로그인 안내 버튼 '← 무료 가입 · 로그인하러 가기'(../)도 있다",
    a and a["backLinkTop"] and a["goLoginBtn"], a)
add("안내 화면은 '아르카나 라이브 가입 후 바로 사용할 수 있어요'와 '무료로 가입하고 로그인하면 … 바로 쓸 수 있어요'를 쓰고, 안내 섹션·메타 설명에는 '전용' 표현이 없으며 '상담사·관리자 전용' 문구도 없고, 연동 안내도 '아르카나 라이브에 로그인'으로 바뀌었다",
    a and a["guideTitleMember"] and a["freeForMembers"] and a["guideNoJeonyong"] and a["metaDescNoJeonyong"] and a["noStaffOnlyGuide"] and a["guideStepLogin"], a)
add("확인 중·로그인 안내·리모컨 3개 화면(#loadingView · #loginGuideView · #botView)이 있다",
    a and a["hasViews"], a)
add("스푼 주의 문구가 공식 문장 그대로 있고 '스푼 공식/제휴' 표현·안내 문구 누락이 없다",
    a and a["notice"] and a["noOfficial"], a)
add("연동 상태 배지·'스푼으로 아르카나 봇 연동하기'·실제 보내기/미리보기 토글이 있다",
    a and a["hasBadge"] and a["hasConnect"] and a["hasPreview"], a)
add("기본 매니저 6종(첫 자기소개·입장 인사·좋아요 감사·스푼·선물 감사·잠시 휴식·방송 마감)과 라벨, includeArcana 체크박스(기본 체크)가 있다",
    a and a["managerButtons"] and a["managerLabels"] and a["introToggle"], a)
add("직접 멘트는 maxlength=200 과 글자 수 표시(updateLunaBotCustomCount)가 있다",
    a and a["customMax200"], a)
add("스푼 타로 리액션 3단계(1장 미니·3장 흐름·큰 스푼 켈틱 크로스 요약) 버튼과 3장·10장 배열 박스가 있다",
    a and a["miniTarotBtn"] and a["flow3Btn"] and a["celticBtn"] and a["spreadBox"], a)
add("타로 전용 3종(다음 내담자 부르기·현재 대기 인원 알리기·타로 접수 시작)은 접히는 <details> 안에 따로 있다",
    a and a["tarotInDetails"], a)
add("닉네임(선택) 입력칸·결과 박스·방별 말투/인사 저장 입력칸(따뜻하게·밝게·차분하게)이 있다",
    a and a["nicknameInput"] and a["resultBox"] and a["styleInputs"] and a["tones"], a)
add("프런트는 README 규격의 상태 보기·두 RPC·spoon-bot-send 만 쓰고 토큰 표(spoon_connections)는 읽지 않는다",
    a and a["usesOnlyReadmeApis"], a)
add("Supabase JS CDN만 쓰고 Tailwind CDN 없이 경량(150KB 미만)이며, 전용 sw.js 등록 코드가 있다",
    a and a["supabaseCdn"] and a["lightweight"] and a["swRegister"], a)
add("페이지 안에 78장 덱(FULL_78_DECK)이 들어 있다", a and a["deck78"], a)

# ── 권한 ────────────────────────────────────────────────────────────────
p1 = res["권한: 미로그인·익명 세션은 로그인 안내와 '← 무료 가입 · 로그인하러 가기'(../)를 보여 준다"]
ns, an = (p1 or {}).get("noSession") or {}, (p1 or {}).get("anon") or {}
add("세션이 없으면 로그인 안내 화면만 보이고(리모컨 숨김) 스푼 상태는 조회하지 않는다",
    p1 and ns.get("ok") is False and ns.get("reason") == "not_logged_in" and ns.get("guideShown") and ns.get("botHidden") and ns.get("loadingHidden")
    and ns.get("guideText") == "무료로 가입하고 로그인하면 인사 · 리액션 · 퀴즈 · 룰렛 · 추첨 · 타로 리액션까지 바로 쓸 수 있어요. 같은 기기에서 로그인하면 이 화면이 바로 리모컨으로 열려요."
    and ns.get("badge") == "로그인 필요" and ns.get("spoonQueries") == 0, p1)
add("익명(자동) 세션도 로그인 안내만 보여 주고 리모컨을 열지 않는다",
    p1 and an.get("ok") is False and an.get("guideShown") and an.get("botHidden") and an.get("spoonQueries") == 0, p1)

p2 = res["권한: 내담자(client) 계정도 정식 회원이라 바로 리모컨이 열리고 연동 상태를 조회한다"]
add("내담자(client) 계정은 role='client' 로 판정돼 리모컨(#botView)이 열리고, 미연동 상태 조회·배지 '미연동'·연동 버튼이 나온다",
    p2 and p2.get("ok") is True and p2.get("reason") is None and p2.get("role") == "client" and p2.get("botShown") and p2.get("guideShown") is False
    and p2.get("loadingHidden") and p2.get("badge") == "미연동" and p2.get("connectShown") and p2.get("connectLabel") == "스푼으로 아르카나 봇 연동하기"
    and p2.get("controlsHidden") and "연결되지 않았" in p2.get("statusText", "")
    and p2.get("rpcs") == 0 and p2.get("invokes") == 0, p2)
add("내담자도 연동 상태는 spoon_connection_status 를 select('*').maybeSingle() 로만 읽는다 (토큰 표 접근 없음)",
    p2 and p2.get("queried") == "*" and p2.get("single") == 1 and p2.get("touchedTokenTable") is False, p2)
add("프로필은 profiles 를 select('role').eq('id', 내 id) 로만 확인한다",
    p2 and p2.get("profileSelect") == "role" and p2.get("profileEq") == "id=u-client", p2)

p2b = res["권한: profiles 행이 없는 로그인(익명 세션 등)은 정식 회원이 아니라 안내만 보여 준다"]
ms, fl = (p2b or {}).get("missing") or {}, (p2b or {}).get("failed") or {}
add("profiles 행이 없으면(익명 세션·가입 안 된 계정) member_only 로 막고 role 을 비우며 리모컨·스푸 상태 조회를 열지 않는다",
    p2b and ms.get("ok") is False and ms.get("reason") == "member_only" and ms.get("role") == "" and ms.get("guideShown") and ms.get("botHidden")
    and "가입한 계정으로 다시 로그인" in ms.get("guideText", "") and "전용" not in ms.get("guideText", "") and ms.get("spoonQueries") == 0, p2b)
add("프로필 조회가 실패하면 profile_error 로 막고 리모컨을 열지 않는다",
    p2b and fl.get("ok") is False and fl.get("reason") == "profile_error" and fl.get("role") == "" and fl.get("guideShown") and fl.get("botHidden")
    and "불러오지 못했" in fl.get("guideText", ""), p2b)

p2c = res["권한: 내담자(client)도 연동되면 멘트 보내기와 말투 저장을 할 수 있다"]
add("연동된 내담자 계정도 멘트 영역이 열리고 spoon-bot-send(welcome) 와 arcana_spoon_set_bot_style 저장을 호출한다",
    p2c and p2c.get("controlsShown") and p2c.get("sendOk") and p2c.get("invokeName") == "spoon-bot-send"
    and p2c.get("invokeBody") == {"kind": "welcome", "dryRun": True} and p2c.get("saveOk") and p2c.get("rpcName") == "arcana_spoon_set_bot_style", p2c)

p3 = res["권한: 상담사·관리자 계정은 바로 리모컨이 열리고 연동 상태를 조회한다"]
cs, ad = (p3 or {}).get("counselor") or {}, (p3 or {}).get("admin") or {}
add("상담사 세션이면 리모컨(#botView)이 열리고, 미연동이면 배지 '미연동'·연동 버튼·안내 문구·멘트 영역 숨김이 맞다",
    p3 and cs.get("ok") and cs.get("role") == "counselor" and cs.get("botShown") and cs.get("guideHidden") and cs.get("loadingHidden")
    and cs.get("status") == "none" and cs.get("badge") == "미연동" and cs.get("connectShown") and cs.get("connectLabel") == "스푼으로 아르카나 봇 연동하기"
    and cs.get("controlsHidden") and "연결되지 않았" in cs.get("statusText", ""), p3)
add("연동 상태는 spoon_connection_status 를 select('*').maybeSingle() 로만 읽는다 (토큰 표 접근 없음)",
    p3 and cs.get("queried") == "*" and cs.get("single") == 1 and cs.get("touchedTokenTable") is False, p3)
add("관리자 계정도 바로 리모컨이 열린다", p3 and ad.get("ok") and ad.get("role") == "admin" and ad.get("botShown"), p3)

p4 = res["연동 상태: 연동됨이면 멘트 영역이 열리고 저장된 방별 말투가 입력칸에 채워진다"]
add("연동됨이면 배지 '연동됨'(금박 강조), 연동 버튼 숨김, 멘트 영역이 열린다",
    p4 and p4.get("status") == "connected" and p4.get("badge") == "연동됨" and "badge-on" in p4.get("badgeClass", "")
    and p4.get("connectHidden") and p4.get("controlsShown") and "연동이 완료됐어요" in p4.get("statusText", ""), p4)
add("저장된 bot_style(말투·방 소개·인사말·좋아요·감사 예시)이 입력칸에 채워지고 실제 보내기 모드가 켜져 있다",
    p4 and p4.get("tone") == "warm" and p4.get("roomIntro") == "편안한 타로 방송입니다." and p4.get("greetings") == "안녕하세요 {nickname}님! 반가워요 :)"
    and p4.get("like") == "하트 감사해요!" and p4.get("thanks") == "{nickname}님, 선물 정말 감사합니다!" and p4.get("sendModeOn") and p4.get("previewModeOff"), p4)

p5 = res["연동 상태: reauth_required·revoked·조회 실패면 안내가 바뀌고, 미리보기 토글이 표시를 바꾼다"]
ra, rv, er, pn, pf = (p5 or {}).get("reauth") or {}, (p5 or {}).get("revoked") or {}, (p5 or {}).get("err") or {}, (p5 or {}).get("on") or {}, (p5 or {}).get("off") or {}
add("reauth_required 면 배지 '재연동 필요'·'스푼으로 아르카나 봇 다시 연동하기' 버튼이 보이고 멘트 영역은 닫힌다",
    p5 and ra.get("badge") == "재연동 필요" and ra.get("label") == "스푼으로 아르카나 봇 다시 연동하기" and ra.get("shown") and ra.get("controlsHidden") and "만료" in ra.get("text", ""), p5)
add("revoked 면 '연동 해제됨' 안내, 조회 실패면 '확인 실패' 안내가 나온다",
    p5 and rv.get("badge") == "연동 해제됨" and "해제됐어요" in rv.get("text", "") and er.get("badge") == "확인 실패" and er.get("status") == "error" and "불러오지 못했어요" in er.get("text", ""), p5)
add("'👁 미리보기'를 켜면 미리보기 버튼이 강조되고 aria-pressed 가 바뀌며, 끄면 실제 보내기로 돌아온다",
    p5 and pn.get("preview") and pn.get("prevOn") and not pn.get("sendOn") and pn.get("prevPressed") == "true" and pf.get("preview") is False and pf.get("sendOn") and not pf.get("prevOn"), p5)

p6 = res["연동 시작: arcana_spoon_oauth_start → data.authorize_url 로 이동하고 실패는 한국어 안내"]
ok6, fail6 = (p6 or {}).get("okOut") or {}, (p6 or {}).get("failOut") or {}
add("연동 시작 버튼은 arcana_spoon_oauth_start 를 부르고 성공하면 data.authorize_url 로 이동한다",
    p6 and ok6.get("ok") and ok6.get("rpcName") == "arcana_spoon_oauth_start" and ok6.get("href") == "https://developers.spooncast.net/kr/oauth/authorize?client_id=x&state=abc", p6)
add("연동 시작이 거절되면 이동하지 않고 한국어 안내를 띄운다",
    p6 and fail6.get("ok") is False and fail6.get("reason") == "member_only" and fail6.get("href", "").endswith("/arcana-live/lunabot/") and "정식 회원만" in fail6.get("toast", ""), p6)

# ── 보내기 ──────────────────────────────────────────────────────────────
b1 = res["보내기: 기본 매니저 6종 + 미리보기(dryRun) + 결과 박스 + 200자 직접 멘트"]
wc, bodies, pv = (b1 or {}).get("welcome") or {}, (b1 or {}).get("bodies") or {}, (b1 or {}).get("preview") or {}
add("'🚪 입장 인사'는 {kind:'welcome', nickname:'달빛'} 로 spoon-bot-send 를 부르고 결과 박스에 받은 문구를 보여 준다",
    b1 and wc.get("ok") and wc.get("name") == "spoon-bot-send" and wc.get("body") == {"kind": "welcome", "nickname": "달빛"}
    and wc.get("resultShown") and "입장 인사" in wc.get("resultTitle", "") and wc.get("resultText") == "어서 오세요! 달빛님, 편하게 방송 즐겨 주세요 :)"
    and "글자 수 24 / 200자" in wc.get("resultMeta", "") and wc.get("spreadHidden"), b1)
add("좋아요 감사·스푼·선물 감사·잠시 휴식·방송 마감은 닉네임 없이 kind 만 보낸다",
    b1 and bodies.get("like_react") == {"kind": "like_react"} and bodies.get("thanks_gift") == {"kind": "thanks_gift"}
    and bodies.get("break") == {"kind": "break"} and bodies.get("closing") == {"kind": "closing"}, b1)
add("미리보기 모드에서는 dryRun:true 가 붙고 결과 제목이 '👁 미리보기'로 시작한다",
    b1 and pv.get("body") == {"kind": "welcome", "nickname": "달빛", "dryRun": True} and "미리보기" in pv.get("title", "") and pv.get("text") == "미리보기 문구", b1)
add("직접 멘트는 앞뒤 공백을 정리해 {kind:'custom', message} 로 보내고 글자 수 표시가 맞다",
    b1 and (b1.get("custom") or {}).get("body") == {"kind": "custom", "message": "조금만 기다려 주세요 :)"}
    and (b1.get("custom") or {}).get("count") == 18 and (b1.get("custom") or {}).get("countShown") == "18 / 200자", b1)
add("빈 멘트는 보내지 않고 안내하고, 201자는 거부하며(200자 초과 표시), 정확히 200자는 통과한다",
    b1 and (b1.get("empty") or {}).get("ok") is False and (b1.get("empty") or {}).get("reason") == "invalid_message" and (b1.get("empty") or {}).get("noInvoke")
    and (b1.get("tooLong") or {}).get("ok") is False and (b1.get("tooLong") or {}).get("reason") == "message_too_long" and (b1.get("tooLong") or {}).get("noInvoke")
    and (b1.get("tooLong") or {}).get("len") == 201 and "200자" in (b1.get("tooLong") or {}).get("toast", "")
    and b1.get("overCount") == "201 / 200자" and "over" in b1.get("overCountClass", "")
    and (b1.get("ok200") or {}).get("len") == 200, b1)
add("알 수 없는 멘트 종류는 거부한다", b1 and (b1.get("badKind") or {}).get("ok") is False and (b1.get("badKind") or {}).get("reason") == "invalid_kind", b1)

b2 = res["첫 자기소개: includeArcana 체크에 따라 문구가 바뀌고 저장된 방 소개가 200자 안에서 뒤에 붙는다"]
wa, pl, li = (b2 or {}).get("withArcana") or {}, (b2 or {}).get("plain") or {}, (b2 or {}).get("longIntro") or {}
INTRO_ARCANA = "안녕하세요! 아르카나 라이브 AI타로봇 아르카나 봇이에요. 방장님 방송 진행과 타로 리액션을 도와드릴게요 :)"
INTRO_PLAIN = "안녕하세요! 방장님 방송 진행을 도와드리는 AI타로봇 아르카나 봇이에요. 편하게 즐겨 주세요 :)"
add("체크(기본)면 '아르카나 라이브' 이름이 든 자기소개 + 저장된 방 소개가 custom 으로 나가고 첫 자기소개 결과로 표시된다",
    b2 and wa.get("body") == {"kind": "custom", "message": INTRO_ARCANA + " 편안한 타로 방송입니다."} and "첫 자기소개" in wa.get("title", "") and wa.get("spreadHidden"), b2)
add("체크를 끄면 '아르카나 라이브' 이름 없이 '아르카나 봇' 방송 매니저 소개만 나간다",
    b2 and pl.get("body") == {"kind": "custom", "message": INTRO_PLAIN} and "아르카나 라이브" not in pl.get("body", {}).get("message", "")
    and "아르카나 봇이에요" in pl.get("body", {}).get("message", ""), b2)
add("방 소개가 길어도 자기소개는 200자를 넘지 않고 미리보기(dryRun)가 붙는다",
    b2 and li.get("len") == 200 and li.get("dryRun") and li.get("body", {}).get("message", "").startswith(INTRO_ARCANA), b2)

b3 = res["타로 전용 3종: call_next 는 닉네임 필요, queue_status·open 은 바로 보낸다"]
add("'다음 내담자 부르기'는 닉네임이 없으면 거부하고, 있으면 {kind:'call_next', nickname} 로 보낸다",
    b3 and (b3.get("noNick") or {}).get("ok") is False and (b3.get("noNick") or {}).get("reason") == "invalid_nickname" and (b3.get("noNick") or {}).get("noInvoke")
    and b3.get("callNext") == {"kind": "call_next", "nickname": "달빛"}, b3)
add("'현재 대기 인원 알리기'는 {kind:'queue_status'}, '타로 접수 시작'은 {kind:'open'} 로 보낸다",
    b3 and b3.get("queue") == {"kind": "queue_status"} and b3.get("open") == {"kind": "open"}, b3)

# ── 타로 리액션 ─────────────────────────────────────────────────────────
t1 = res["스푼 1장 미니: 78장 중 1장을 뽑아 custom 으로 보내고 3·10장 배열 박스는 숨긴다"]
add("1장 미니는 카드 1장(오늘의 카드)을 뽑아 [카드명 · 키워드] 형식의 30~200자 문구를 {kind:'custom', message} 로 보낸다",
    t1 and t1.get("ok") and t1.get("body", {}).get("kind") == "custom" and t1.get("body", {}).get("message") == t1.get("message")
    and 20 <= len(t1.get("message", "")) <= 200 and "오늘의 카드: [" + t1.get("cardName", "") + " · " + t1.get("keyword", "") + "]" in t1.get("message", "")
    and "아르카나" not in t1.get("message", "") and len(t1.get("spread") or []) == 1 and t1.get("spread", [{}])[0].get("position") == "오늘의 카드"
    and "스푼 1장 미니" in t1.get("title", "") and t1.get("text") == t1.get("message") and t1.get("spreadHidden"), t1)

t2 = res["스푼 3장 흐름: 중복 없는 3장(과거·현재·흐름) + 3장 배열 박스 표시 + 미리보기"]
b3b, s3, p3b = (t2 or {}).get("built") or {}, (t2 or {}).get("sent") or {}, (t2 or {}).get("prev") or {}
sp3 = b3b.get("spread") or []
add("3장 흐름은 중복 없는 3장을 과거·현재·흐름에 놓고 200자 이하 · 아르카나 홍보 문구 없는 문구로 보낸다",
    t2 and len(sp3) == 3 and len({x["cardId"] for x in sp3}) == 3 and [x["position"] for x in sp3] == ["과거", "현재", "흐름"]
    and len(b3b.get("message", "")) <= 200 and "아르카나" not in b3b.get("message", "") and s3.get("body") == {"kind": "custom", "message": b3b.get("message")}
    and "스푼 3장 흐름" in s3.get("title", ""), t2)
add("3장 배열 박스가 '🌙 스푼 3장 흐름 · 3장 배열'로 열리고 위치명·카드명·키워드 3줄이 보이며 미리보기(dryRun)에서도 같다",
    t2 and s3.get("spreadShown") and "3장 배열" in s3.get("spreadTitle", "")
    and all(("%d. %s" % (i + 1, x["position"])) in s3.get("listHtml", "") and x["name"] in s3.get("listHtml", "") and x["keyword"] in s3.get("listHtml", "") for i, x in enumerate(sp3))
    and p3b.get("spreadShown") and p3b.get("same") and p3b.get("body") == {"kind": "custom", "message": b3b.get("message"), "dryRun": True} and "미리보기" in p3b.get("title", ""), t2)

t3 = res["큰 스푼 켈틱 크로스: 중복 없는 10장 → 핵심 3곳만 200자 이내 채팅 + 10장 배열 박스 표시"]
cb, positions = (t3 or {}).get("built") or {}, (t3 or {}).get("positions") or []
sp10 = cb.get("spread") or []
cm = cb.get("message", "")
add("중복 없는 10장을 켈틱 크로스 위치 10곳에 차례로 놓는다",
    t3 and len(sp10) == 10 and len({x["cardId"] for x in sp10}) == 10 and [x["position"] for x in sp10] == positions and len(positions) == 10, t3)
add("채팅 요약은 핵심 3곳(현재·걸림돌·최종 결과) 카드만 담고 다른 위치·홍보 문구는 없으며 200자 이하·총평으로 끝난다",
    t3 and len(sp10) == 10 and cm.startswith("달빛님 큰 스푼 감사합니다! [현재] " + sp10[0]["name"] + " · " + sp10[0]["keyword"] + " · [걸림돌] " + sp10[1]["name"] + " · " + sp10[1]["keyword"] + " · [최종 결과] " + sp10[9]["name"] + " · " + sp10[9]["keyword"] + " — ")
    and len(cm) <= 200 and "아르카나" not in cm and "[바탕]" not in cm and "[과거]" not in cm and "[목표]" not in cm and "[가까운 미래]" not in cm and "✨" in cm, t3)
add("보내면 {kind:'custom', message} 로 나가고 결과 제목은 '큰 스푼 켈틱 크로스 요약', 배열 박스에 10장 전체(위치명·카드명·키워드)가 10줄로 보인다",
    t3 and (t3.get("body") == {"kind": "custom", "message": cm}) and "큰 스푼 켈틱 크로스 요약" in (t3.get("title") or "") and t3.get("text") == cm
    and t3.get("spreadShown") and "10장 배열" in t3.get("spreadTitle", "")
    and all(("%d. %s" % (i + 1, x["position"])) in t3.get("listHtml", "") and x["name"] in t3.get("listHtml", "") and x["keyword"] in t3.get("listHtml", "") for i, x in enumerate(sp10)), t3)

rf = res["타로 리액션 안전 점검: 300번 반복해도 3장·10장 모두 중복 없음 · 200자 이하 · 아르카나 홍보 문구 없음"]
add("300번 반복해도 3장·10장 모두 중복 없는 카드, 200자 이하, 아르카나 홍보 문구 없음, 요약 형식이 유지된다 (닉네임 20자)",
    rf and rf.get("n") == 300 and rf.get("badLen") == 0 and rf.get("badDup") == 0 and rf.get("badArcana") == 0 and rf.get("badFormat") == 0 and rf.get("maxLen", 999) <= 200, rf)

# ── 말투 저장·오류 ──────────────────────────────────────────────────────
ts = res["말투 저장: arcana_spoon_set_bot_style(p_style) 로 저장하고 서버가 정리한 결과를 되돌려 채운다"]
sv, fl = (ts or {}).get("saved") or {}, (ts or {}).get("fail") or {}
ps = sv.get("p_style") or {}
add("arcana_spoon_set_bot_style 를 p_style {tone, roomIntro, greetings, likeReactions, thanksReactions} 로 부른다 (빈 줄은 빼고 줄 단위 배열)",
    ts and sv.get("ok") and sv.get("rpcName") == "arcana_spoon_set_bot_style" and ps.get("tone") == "calm" and ps.get("roomIntro") == "조용한 타로 방송입니다."
    and ps.get("greetings") == ["안녕하세요 {nickname}님! 반가워요 :)", "어서 와요 {nickname}님"] and ps.get("likeReactions") == ["하트 감사해요!"]
    and ps.get("thanksReactions") == ["{nickname}님, 선물 정말 감사합니다!", "또 와 주세요!"], ts)
add("저장이 끝나면 서버가 돌려준 bot_style 을 입력칸에 다시 채우고 상태 문구·토스트를 보여 준다",
    ts and "저장했어요" in sv.get("statusText", "") and "말투·인사를 저장했어요" in sv.get("toast", "") and sv.get("toneAfter") == "calm" and sv.get("introAfter") == "조용한 타로 방송입니다.", ts)
add("not_connected 로 거절되면 '스푼 연동을 먼저 해 주세요.' 안내와 함께 미연동 상태(연동 버튼)로 바꾼다",
    ts and fl.get("ok") is False and fl.get("reason") == "not_connected" and "스푼 연동을 먼저" in fl.get("message", "") and fl.get("status") == "none"
    and fl.get("connectShown") and fl.get("controlsHidden"), ts)

oe = res["오류 처리: 서버 실패 응답(본문 message)을 그대로 보여 주고 not_connected 면 미연동으로 되돌린다"]
nl, nc, ce, fb = (oe or {}).get("notLive") or {}, (oe or {}).get("notConnected") or {}, (oe or {}).get("ctxErr") or {}, (oe or {}).get("fallback") or {}
add("실패 응답의 message 를 결과 박스와 토스트에 그대로 보여 준다 (방송 중 아님 등)",
    oe and nl.get("ok") is False and nl.get("code") == "not_live" and "스푼 방송 중이 아니에요" in nl.get("message", "")
    and "보내지 못했어요" in nl.get("title", "") and nl.get("text") == nl.get("message") and nl.get("meta") == "코드: not_live" and "스푼 방송 중이 아니에요" in nl.get("toast", ""), oe)
add("not_connected 응답이면 상태를 미연동으로 되돌려 연동 버튼이 다시 보인다",
    oe and nc.get("ok") is False and nc.get("status") == "none" and nc.get("badge") == "미연동" and nc.get("connectShown") and nc.get("controlsHidden"), oe)
add("error.context.json() 본문의 message 도 읽어서 보여 주고, 본문이 없으면 코드별 한국어 안내를 쓴다",
    oe and ce.get("ok") is False and ce.get("code") == "rate_limited" and "너무 많은 요청" in ce.get("message", "")
    and fb.get("ok") is False and "얼려져" in fb.get("message", ""), oe)


# ── index.html: 바로가기 버튼 + 패널 링크 (정적) ─────────────────────────
lobby_at = index_html.index('id="lobbyView"')
header_end_at = index_html.index('</header>', lobby_at)
queue_at = index_html.index('id="speakerQueueCard"')
row_at = index_html.index('id="lunaBotShortcutRow"')
row_close = index_html.index('</div>', row_at) + 6
row_block = index_html[row_at - 5: row_close]
panel_at = index_html.index('id="lunaBotPanel"')
panel_block = index_html[panel_at: index_html.index('id="counselorRoomCreator"', panel_at)]

add("로비 상단(헤더 바로 아래·내담자 줄 위)에 숨김 상태의 #lunaBotShortcutRow 바로가기가 있고 onclick 은 app.openLunaBotPage() 이다",
    row_at > header_end_at and row_at < queue_at and 'class="hidden mb-3"' in row_block and 'onclick="app.openLunaBotPage()"' in row_block
    and 'id="lunaBotShortcutBtn"' in row_block, row_block[:300])
add("바로가기 동작 app.openLunaBotPage 는 './lunabot/' 를 window.open(url, '_blank', 'noopener') 로 새 화면에 열고, 로비는 그대로 둔다",
    'openLunaBotPage()' in index_html and "const url = './lunabot/';" in index_html and "window.open(url, '_blank', 'noopener')" in index_html
    and "openLunaBotPage() {" in index_html and index_html.index('openLunaBotPage() {') > 0, None)
add("바로가기 버튼에 '🎙️ 아르카나 봇' 이름과 '스푼 방송 매니저 · 한 번 눌러 바로 열기' 안내, '바로 열기 →' 표시가 있다",
    '🎙️ 아르카나 봇' in row_block and '스푼 방송 매니저' in row_block and '바로 열기' in row_block, row_block[:400])
add("바로가기는 로비 제목 줄(#roomListHeader) 밖(위)에 있어 제목 줄 두 줄 정돈 구조를 건드리지 않는다",
    row_at < index_html.index('id="roomListHeader"'), None)
add("아르카나 봇 패널 안에 '📱 전용 화면으로 열기' 링크(href=\"./lunabot/\", 새 창)가 있다",
    'id="lunaBotOpenPageLink" href="./lunabot/" target="_blank" rel="noopener"' in panel_block and '📱 전용 화면으로 열기' in panel_block, None)
add("상담사 설정 패널 강조용 CSS(#lunaBotPanel.lunabot-focus-flash · @keyframes lunabotPanelFlash)와 패널 이동 메서드 openLunaBotPanel 이 그대로 있다",
    '@keyframes lunabotPanelFlash' in index_html and '#lunaBotPanel.lunabot-focus-flash' in index_html and 'openLunaBotPanel()' in index_html
    and "panel.scrollIntoView({ behavior: 'smooth', block: 'center' })" in index_html, None)

# ── index.html: 바로가기 동작 (quickjs) ──────────────────────────────────
S_I = {
    "바로가기 보임/숨김: 로비 렌더에서 정식 로그인한 모든 회원(상담사·관리자·내담자)에게 보이고 체험 모드·비로그인에게는 숨는다": r"""
reset();
app.state.rooms = [];
fake.spoonRow = null;
app.state.currentUser = 'u-counselor';
app.renderLobby();
var staffShown = !hidden('lunaBotShortcutRow');
app.state.currentUser = 'u-admin';
app.renderLobby();
var adminShown = !hidden('lunaBotShortcutRow');
app.state.currentUser = 'u-client';
app.renderLobby();
var clientShown = !hidden('lunaBotShortcutRow');
app.state.currentUser = '00000000-0000-4000-8000-000000000003';
app.renderLobby();
var demoHidden = hidden('lunaBotShortcutRow');
app.state.currentUser = null;
app.renderLunaBotPanel();
var noUserHidden = hidden('lunaBotShortcutRow');
globalThis.__res = { staffShown: staffShown, adminShown: adminShown, clientShown: clientShown, demoHidden: demoHidden, noUserHidden: noUserHidden };
""",
    "바로가기 클릭: 상담사·관리자·내담자 모두 로비는 그대로 두고 ./lunabot/ 를 새 화면(_blank·noopener)으로 연다": r"""
reset();
app.state.rooms = [];
fake.spoonRow = null;
var out = {};
var roles = ['u-counselor', 'u-admin', 'u-client'];
for (var i = 0; i < roles.length; i++) {
  app.state.currentUser = roles[i];
  app.renderLobby();
  document.getElementById('lobbyView').classList.remove('hidden');
  openCalls.length = 0;
  var r = app.openLunaBotPage();
  out[roles[i]] = {
    ok: r && r.ok, url: r && r.url, target: r && r.target,
    opens: openCalls.length, open: openCalls[0] || null,
    lobbyShown: !hidden('lobbyView'),
    settingsStillHidden: hidden('counselorSettingsBody')
  };
}
globalThis.__res = out;
""",
    "바로가기 클릭: 체험 모드·비로그인은 열지 않고 안내만 띄운다": r"""
reset();
app.state.rooms = [];
fake.spoonRow = null;
app.state.currentUser = '00000000-0000-4000-8000-000000000003';
app.renderLobby();
openCalls.length = 0;
var r1 = app.openLunaBotPage();
var demo = { ok: r1.ok, reason: r1.reason, opens: openCalls.length, toast: lastToast() };
app.state.currentUser = null;
app.renderLunaBotPanel();
openCalls.length = 0;
var r2 = app.openLunaBotPage();
var noUser = { ok: r2.ok, reason: r2.reason, opens: openCalls.length, toast: lastToast() };
globalThis.__res = { demo: demo, noUser: noUser };
""",
    "상담사 설정 패널: 상담사가 openLunaBotPanel 을 부르면 설정을 열고 #lunaBotPanel 로 스크롤 + 금빛 링 강조(잠깐) 후 해제, 상태도 새로 조회": r"""
reset();
app.state.rooms = [];
fake.spoonRow = null;
app.state.currentUser = 'u-counselor';
app.renderLobby();
document.getElementById('counselorSettingsBody').classList.add('hidden');
document.getElementById('counselorSettingsToggle').textContent = '상담사 설정 · 정산';
document.getElementById('lunaBotShortcutRow').classList.remove('hidden');
document.getElementById('lunaBotPanel').classList.add('hidden');
var panel = document.getElementById('lunaBotPanel');
panel._scrolled = 0;
pendingTimers.length = 0;
fake.calls.length = 0;
globalThis.__done = false;
(async function () {
  try {
    var r = app.openLunaBotPanel();
    var opened = !hidden('counselorSettingsBody');
    var panelShown = !hidden('lunaBotPanel');
    var flashSync = panel.classList.contains('lunabot-focus-flash');
    var scrolled1 = panel._scrolled;
    var toggleLabel = document.getElementById('counselorSettingsToggle').textContent;
    if (app._lunaBotStatusTask) { try { await app._lunaBotStatusTask; } catch (e) {} }
    await Promise.resolve();
    for (var i = 0; i < pendingTimers.length; i++) { try { pendingTimers[i](); } catch (e) {} }
    var flashAfterTimer = panel.classList.contains('lunabot-focus-flash');
    var r2 = app.openLunaBotPanel();
    globalThis.__res = {
      ok: r && r.ok, opened: opened, panelShown: panelShown, flashSync: flashSync, scrolled1: scrolled1,
      toggleLabel: toggleLabel,
      statusQueried: callsOf('select').some(function (c) { return c.table === 'spoon_connection_status'; }),
      statusAfter: app._lunaBotStatus,
      flashAfterTimer: flashAfterTimer,
      scrolled2: panel._scrolled,
      flashAgain: panel.classList.contains('lunabot-focus-flash')
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",
    "상담사 설정 패널: 내담자가 openLunaBotPanel 을 불러도 열리지 않고 스크롤·강조도 하지 않으며 안내만 띄운다": r"""
reset();
app.state.rooms = [];
fake.spoonRow = null;
app.state.currentUser = 'u-client';
app.renderLobby();
document.getElementById('counselorSettingsBody').classList.add('hidden');
var panel = document.getElementById('lunaBotPanel');
panel._scrolled = 0;
pendingTimers.length = 0;
var r = app.openLunaBotPanel();
globalThis.__res = {
  ok: r.ok, reason: r.reason,
  stillHidden: hidden('counselorSettingsBody'),
  panelStillHidden: hidden('lunaBotPanel'),
  notScrolled: panel._scrolled === 0,
  noFlash: !panel.classList.contains('lunabot-focus-flash'),
  toast: lastToast()
};
""",
}
res_i = {}
for name, code in S_I.items():
    res_i[name] = run(ctx_i, code)

sv1 = res_i["바로가기 보임/숨김: 로비 렌더에서 정식 로그인한 모든 회원(상담사·관리자·내담자)에게 보이고 체험 모드·비로그인에게는 숨는다"]
add("로비를 그리면 상담사·관리자·내담자에게 바로가기가 보이고, 체험 모드·비로그인에게는 숨는다",
    sv1 and sv1.get("staffShown") and sv1.get("adminShown") and sv1.get("clientShown") and sv1.get("demoHidden") and sv1.get("noUserHidden"), sv1)

svl = res_i["바로가기 클릭: 상담사·관리자·내담자 모두 로비는 그대로 두고 ./lunabot/ 를 새 화면(_blank·noopener)으로 연다"]
add("상담사·관리자·내담자 모두 openLunaBotPage 가 ok:true 를 돌려주고 window.open('./lunabot/', '_blank', 'noopener') 를 한 번씩 부른다",
    all(svl and (svl.get(k) or {}).get("ok") is True and (svl.get(k) or {}).get("url") == "./lunabot/" and (svl.get(k) or {}).get("target") == "_blank"
        and (svl.get(k) or {}).get("opens") == 1 and (svl.get(k) or {}).get("open") == {"url": "./lunabot/", "target": "_blank", "features": "noopener"}
        for k in ["u-counselor", "u-admin", "u-client"]), svl)
add("바로가기를 눌러도 로비 화면은 그대로 남아 있고 상담사 설정 패널도 열지 않는다",
    all((svl.get(k) or {}).get("lobbyShown") and (svl.get(k) or {}).get("settingsStillHidden") for k in ["u-counselor", "u-admin", "u-client"]), svl)

svc = res_i["바로가기 클릭: 체험 모드·비로그인은 열지 않고 안내만 띄운다"]
add("체험 모드·비로그인은 openLunaBotPage 가 member_only 로 거부하고 창을 열지 않으며 안내 토스트만 띄운다",
    svc and (svc.get("demo") or {}).get("ok") is False and (svc.get("demo") or {}).get("reason") == "member_only" and (svc.get("demo") or {}).get("opens") == 0
    and "회원만" in (svc.get("demo") or {}).get("toast", "")
    and (svc.get("noUser") or {}).get("ok") is False and (svc.get("noUser") or {}).get("reason") == "member_only" and (svc.get("noUser") or {}).get("opens") == 0
    and "회원만" in (svc.get("noUser") or {}).get("toast", ""), svc)

sv2 = res_i["상담사 설정 패널: 상담사가 openLunaBotPanel 을 부르면 설정을 열고 #lunaBotPanel 로 스크롤 + 금빛 링 강조(잠깐) 후 해제, 상태도 새로 조회"]
add("상담사가 openLunaBotPanel 을 부르면 상담사 설정이 열고(버튼 '닫기') 아르카나 봇 패널이 보이며, 상태 조회를 새로 한다",
    sv2 and sv2.get("ok") and sv2.get("opened") and sv2.get("panelShown") and sv2.get("toggleLabel") == "닫기"
    and sv2.get("statusQueried") and sv2.get("statusAfter") == "none", sv2)
add("패널이 부드럽게 스크롤되고(panel.scrollIntoView) 금빛 링 강조가 붙었다가 타이머(2.4초) 뒤 풀리며, 다시 눌러도 또 스크롤·강조된다",
    sv2 and sv2.get("scrolled1") == 1 and sv2.get("flashSync") and sv2.get("flashAfterTimer") is False
    and sv2.get("scrolled2") == 2 and sv2.get("flashAgain"), sv2)

sv3 = res_i["상담사 설정 패널: 내담자가 openLunaBotPanel 을 불러도 열리지 않고 스크롤·강조도 하지 않으며 안내만 띄운다"]
add("내담자가 openLunaBotPanel 을 불러도 열리지 않고(counselor_only) 스크롤·강조 없이 안내 토스트만 나온다",
    sv3 and sv3.get("ok") is False and sv3.get("reason") == "counselor_only" and sv3.get("stillHidden") and sv3.get("panelStillHidden")
    and sv3.get("notScrolled") and sv3.get("noFlash") and "상담사·관리자만" in sv3.get("toast", ""), sv3)

# ── 덱 78장이 index.html FULL_78_DECK 과 같은지 ──────────────────────────
m = re.search(r'const FULL_78_DECK = (\[.*?\]);\n', luna_html, re.S)
luna_deck = json.loads(m.group(1)) if m else []
idx_deck = json.loads(ctx_i.eval("JSON.stringify(FULL_78_DECK.map(function(c){return {id:c.id, arcana:c.arcana, nameKo:c.nameKo, keywords:c.keywords};}))"))
add("lunabot 덱 78장이 index.html FULL_78_DECK 과 id·arcana·nameKo·keywords 가 모두 같다 (78장 · 중복 없음)",
    len(luna_deck) == 78 and luna_deck == idx_deck and len({c["id"] for c in luna_deck}) == 78, {"luna": len(luna_deck), "idx": len(idx_deck)})

# ── PWA·노출 설정 ────────────────────────────────────────────────────────
manifest_path = os.path.join(ROOT, 'lunabot', 'manifest.webmanifest')
manifest = json.load(open(manifest_path, encoding='utf-8')) if os.path.exists(manifest_path) else {}
add("lunabot/manifest.webmanifest 가 name·short_name(아르카나 봇)·start_url('./')·scope('./')·display(standalone)·테마/배경색을 갖췄다",
    manifest.get("short_name") == "아르카나 봇" and "아르카나 봇" in manifest.get("name", "") and manifest.get("start_url") == "./" and manifest.get("scope") == "./"
    and manifest.get("display") == "standalone" and manifest.get("theme_color") == "#0f1024" and manifest.get("background_color") == "#0f1024" and manifest.get("lang") == "ko", manifest)

icon_ok = True
icon_detail = []
for ic in manifest.get("icons", []):
    src = ic.get("src", "./").lstrip("./")
    pth = os.path.join(ROOT, 'lunabot', src)
    if not os.path.exists(pth):
        icon_ok = False
        icon_detail.append("missing " + src)
        continue
    with open(pth, 'rb') as fh:
        head = fh.read(24)
    w, h = struct.unpack('>II', head[16:24]) if head[:8] == b'\x89PNG\r\n\x1a\n' else (0, 0)
    icon_detail.append((src, w, h, ic.get("sizes")))
    if ("%dx%d" % (w, h)) != ic.get("sizes"):
        icon_ok = False
add("manifest 아이콘(192·512 PNG)이 실제로 있고 크기가 sizes 와 맞으며 maskable 도 있다",
    icon_ok and len(manifest.get("icons", [])) >= 3 and any(ic.get("purpose") == "maskable" for ic in manifest.get("icons", [])), icon_detail)

sw_ok = os.path.exists(os.path.join(ROOT, 'lunabot', 'sw.js')) and all(k in open(os.path.join(ROOT, 'lunabot', 'sw.js'), encoding='utf-8').read() for k in ["'install'", "'activate'", "'fetch'"])
add("lunabot/sw.js 가 있고 install·activate·fetch 핸들러만 있는 최소 서비스 워커다", sw_ok, None)

luna_robots = os.path.join(ROOT, 'lunabot', 'robots.txt')
add("검색 미노출: 루트 robots.txt 에 Disallow: /arcana-live/lunabot/, lunabot/robots.txt 는 Disallow: /, 페이지에는 noindex 메타가 있고 sitemap 에는 없다",
    'Disallow: /arcana-live/lunabot/' in robots_root and os.path.exists(luna_robots) and 'Disallow: /' in open(luna_robots, encoding='utf-8').read()
    and 'content="noindex, nofollow"' in luna_html and 'lunabot' not in sitemap, None)

idx_token = re.search(r'name="arcana-build" content="([^"]+)"', index_html).group(1)
luna_token = re.search(r'name="arcana-build" content="([^"]+)"', luna_html).group(1)
add("빌드 번호가 index.html · build.txt · lunabot/index.html 세 곳에서 같고 14자리 숫자다",
    idx_token == build_txt == luna_token and re.match(r'^\d{14}$', idx_token) is not None, {"index": idx_token, "build_txt": build_txt, "lunabot": luna_token})

# ── 출력 ────────────────────────────────────────────────────────────────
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
