# ⏱️ 루나봇 전용 화면 — 자동 멘트(오늘 날씨 · 인사 · 퀴즈 · 출첵) 자체 점검
#   사용법: python3 supabase/테스트_루나봇_자동멘트_앱로직.py
#
# 확인하는 것
#   · lunabot/index.html: '⏱️ 자동 멘트' 카드가 기본 매니저 버튼 아래에 있고,
#     기본 꺼짐 배지 · 안내 한 줄(화면을 켜 둔 동안에만) · 간격 선택(10·15·20·30·45·60·90·180·300·600초, 기본 60초, 최소 10초·10~20초 주의 안내) ·
#     도시 7곳 · 체크박스 4종(날씨·인사·퀴즈·출첵, 모두 기본 체크) · 시작/멈춤/지금 한 번 보내기 ·
#     카운트다운 · 마지막 전송 시간 · 출첵 자동 집계는 2단계 듣기 필요 안내
#   · 기본은 항상 꺼짐(자동 시작 없음) · localStorage 에는 설정만 저장하고 실행 여부는 저장하지 않음
#   · 시작해야만 setInterval 로 돌고 멈춤 즉시 중단 · 카운트다운 MM:SS
#   · 체크된 내용을 순서대로 순환: ☀️ 실제 Open-Meteo 날씨 → 💌 인사말 → 🎲 퀴즈(문제를 보낸 뒤 정한 간격·기본 15초가 지나면 정답 자동 공개) → ✅ 출첵 안내
#   · WMO 날씨 코드 변환 · 영하/0도/반올림 · 도시 조사(은/는) · 조회 실패 시 거짓 기온 없이 계절 인사로 대체
#   · 미리보기(dryRun) 모드 존중 · 실패 응답(not_live·not_connected·reauth_required·chat_frozen·bot_blocked·rate_limited 등) 시 즉시 자동 정지
#   · 모든 문구 UTF-16 200자 이하 · 아르카나 홍보 문구 없음

import json, os, re, quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
luna_html = open(os.path.join(ROOT, 'lunabot', 'index.html'), encoding='utf-8').read()
luna_src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', luna_html, re.S))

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
// 타이머 도구: setInterval 등록 id 와 clearInterval 호출을 기록한다. (콜백은 테스트가 tick 으로 직접 돌린다)
var intervalSeq = 0;
var intervals = {};
var clearedIntervals = [];
var setInterval = function (fn, ms) { intervalSeq++; intervals[intervalSeq] = { fn: fn, ms: ms }; return intervalSeq; };
var clearInterval = function (id) { clearedIntervals.push(id); delete intervals[id]; };
function activeIntervalIds() { return Object.keys(intervals).map(Number); }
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

// Open-Meteo 응답 흉내 — fetchImpl(url, opts) 를 바꿔 끼운다. 기본은 실패 응답.
var fetchCalls = [];
var fetchImpl = null;
var fetch = function (url, opts) {
  fetchCalls.push({ url: String(url), opts: opts || null });
  if (typeof fetchImpl === 'function') {
    try { return Promise.resolve(fetchImpl(String(url), opts || null)); }
    catch (e) { return Promise.reject(e); }
  }
  return Promise.resolve({ ok: false, status: 503, json: function(){ return Promise.resolve({}); } });
};
function weatherFetch(temp, code) {
  return function () {
    return { ok: true, status: 200, json: function () { return Promise.resolve({ current: { temperature_2m: temp, weather_code: code } }); } };
  };
}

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
"""

BASE = r"""
function el(id) { return document.getElementById(id); }
function hidden(id) { return document.getElementById(id).classList.contains('hidden'); }
function callsOf(kind) { return fake.calls.filter(function (c) { return c.kind === kind; }); }
function invokes() { return fake.calls.filter(function (c) { return c.kind === 'invoke'; }); }
function lastInvoke() { var iv = invokes(); return iv.length ? iv[iv.length - 1] : null; }
function toasts() { return logs.filter(function (m) { return m.indexOf('toast:') === 0; }).map(function (m) { return m.slice(6); }); }
function lastToast() { var t = toasts(); return t.length ? t[t.length - 1] : ''; }
function makeSession(id, anonymous) { return { user: { id: id, is_anonymous: !!anonymous, user_metadata: {} }, access_token: 'tok-' + id }; }
function clearStore() { for (var k in _store) { if (Object.prototype.hasOwnProperty.call(_store, k)) delete _store[k]; } }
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
  intervalSeq = 0; intervals = {}; clearedIntervals.length = 0;
  fetchCalls.length = 0; fetchImpl = null;
  clearStore();
  _tracked = {};
  window.location.href = PAGE_BASE;
  app.role = ''; app.userId = ''; app.status = null; app.data = null; app.statusTask = null;
  app.previewMode = false; app.connecting = false; app.authorizeUrl = ''; app.rng = null; app.lastMini = null;
  app.autoRunning = false; app.autoTimer = null; app.autoNextAt = 0; app.autoBusy = false;
  app.autoSeq = 0; app.autoGreetingIdx = 0; app.autoCheckinIdx = 0; app.autoQuizIdx = 0; app.autoQuizPendingIdx = -1;
  app.autoLast = null; app.autoNotice = '';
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
  // ⏱️ 자동 멘트 기본값: 항상 꺼짐 · 간격 60초 · 서울 · 4종 모두 체크
  el('lunaBotAutoBadge').textContent = '꺼짐'; el('lunaBotAutoBadge').className = 'badge';
  el('lunaBotAutoStartBtn').disabled = false;
  el('lunaBotAutoStopBtn').disabled = true;
  el('lunaBotAutoCountdown').classList.add('hidden');
  el('lunaBotAutoCountdown').textContent = '다음 자동 멘트까지 01:00';
  el('lunaBotAutoLast').textContent = '마지막 전송 시간: 아직 없음';
  el('lunaBotAutoNotice').textContent = ''; el('lunaBotAutoNotice').classList.add('hidden');
  el('lunaBotAutoInterval').value = '60';
  el('lunaBotAutoCity').value = 'seoul';
  el('lunaBotAutoWeatherToggle').checked = true;
  el('lunaBotAutoGreetingToggle').checked = true;
  el('lunaBotAutoQuizToggle').checked = true;
  el('lunaBotAutoCheckinToggle').checked = true;
  // 🎲 퀴즈 정답 공개 간격 기본값 15초
  el('lunaBotQuizAnswerInterval').value = '15';
  el('lunaBotQuizAnswerHint').textContent = '퀴즈 문제 후 15초 뒤 정답 자동 공개';
}
async function staffReady(role) {
  reset();
  fake.session = makeSession('u-staff', false);
  fake.profileRow = { role: role || 'counselor' };
  fake.spoonRow = { user_id: 'u-staff', status: 'connected', bot_style: { tone: 'warm', roomIntro: '', greetings: [], likeReactions: [], thanksReactions: [] } };
  await app.bootstrap();
  return app.status;
}
// 보내기 성공 흉내 — 본문을 그대로 돌려준다 (dryRun 이면 code:'dry_run')
function echoInvoke() {
  fake.onInvoke = function (name, opts) {
    var b = (opts && opts.body) || {};
    var msg = String(b.message || '');
    return { data: { ok: true, code: b.dryRun ? 'dry_run' : 'sent', kind: b.kind || 'custom', text: msg, length: msg.length, mentionsArcana: false }, error: null };
  };
}
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(luna_src)
ctx.eval(BASE)
ctx.eval("var luna_html_full = " + json.dumps(luna_html) + ";")


def drain(c):
    for _ in range(8000):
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
    # ── 정적 구조 ────────────────────────────────────────────────────────
    "정적: 자동 멘트 카드 구조·문구·안전 장치가 모두 있다": r"""
reset();
var h = luna_html_full;
var autoStart = h.indexOf('id="lunaBotAutoBlock"');
var autoEnd = h.indexOf('</section>', autoStart);
var auto = autoStart >= 0 ? h.slice(autoStart, autoEnd) : '';
var mgrStart = h.indexOf('id="lunaBotManagerBlock"');
var mgrEnd = h.indexOf('</section>', mgrStart);
var customAt = h.indexOf('✍️ 직접 멘트 보내기');
var controlsAt = h.indexOf('id="lunaBotControls"');
var tarotAt = h.indexOf('<details id="lunaBotTarotSection"');
function optVals(html, id) {
  var s = html.indexOf('id="' + id + '"');
  var e = html.indexOf('</select>', s);
  var block = s >= 0 ? html.slice(s, e) : '';
  var out = [];
  var re = /<option value="([^"]+)"([^>]*)>([^<]*)<\/option>/g, m;
  while ((m = re.exec(block))) out.push({ value: m[1], text: m[3], selected: m[2].indexOf('selected') !== -1 });
  return out;
}
globalThis.__res = {
  inControls: controlsAt >= 0 && autoStart > controlsAt && autoStart < tarotAt,
  afterManager: autoStart > mgrEnd && autoStart < customAt,
  isCard: /<section class="card" id="lunaBotAutoBlock">/.test(h),
  title: auto.indexOf('⏱️ 자동 멘트 (오늘 날씨 · 인사 · 퀴즈 · 출첵)') !== -1,
  badgeOffDefault: auto.indexOf('id="lunaBotAutoBadge"') !== -1 && auto.indexOf('>꺼짐</span>') !== -1,
  screenNotice: auto.indexOf('이 화면을 켜 두신 동안에만 자동 전송돼요. 멈춤을 누르거나 창을 닫으면 바로 꺼집니다.') !== -1,
  minNotice: auto.indexOf('너무 짧은 간격(10~20초)은 스푼 제한에 걸릴 수 있어요. 제한이 걸리면 자동으로 멈추니, 실전은 30~60초를 추천해요.') !== -1,
  intervals: optVals(auto, 'lunaBotAutoInterval'),
  quizAnswerIntervals: optVals(auto, 'lunaBotQuizAnswerInterval'),
  quizAnswerHint: auto.indexOf('id="lunaBotQuizAnswerHint"') !== -1 && auto.indexOf('퀴즈 문제 후 15초 뒤 정답 자동 공개') !== -1,
  quizAnswerLabel: auto.indexOf('퀴즈 정답 공개') !== -1,
  cities: optVals(auto, 'lunaBotAutoCity'),
  toggles: ['lunaBotAutoWeatherToggle', 'lunaBotAutoGreetingToggle', 'lunaBotAutoQuizToggle', 'lunaBotAutoCheckinToggle'].map(function (id) {
    var i = auto.indexOf('id="' + id + '"');
    return i >= 0 ? /type="checkbox" checked/.test(auto.slice(i, i + 120)) : false;
  }),
  toggleLabels: ['☀️ 오늘 날씨', '💌 따뜻한 인사말', '🎲 소소한 퀴즈', '✅ 출석 체크(출첵) 안내'].every(function (t) { return auto.indexOf(t) !== -1; }),
  checkinNote: auto.indexOf('채팅') !== -1 && auto.indexOf('2단계') !== -1 && auto.indexOf('자동 집계') !== -1,
  startBtn: auto.indexOf('id="lunaBotAutoStartBtn"') !== -1 && auto.indexOf('app.startLunaBotAuto()') !== -1 && auto.indexOf('자동 멘트 시작') !== -1,
  stopBtn: auto.indexOf('id="lunaBotAutoStopBtn"') !== -1 && auto.indexOf("app.stopLunaBotAuto('user')") !== -1 && auto.indexOf('멈춤') !== -1 && /id="lunaBotAutoStopBtn"[^>]*disabled/.test(auto),
  nowBtn: auto.indexOf('id="lunaBotAutoNowBtn"') !== -1 && auto.indexOf('app.sendLunaBotAutoNow()') !== -1 && auto.indexOf('지금 한 번 보내기') !== -1,
  countdownDefaultHidden: /id="lunaBotAutoCountdown" class="auto-countdown hidden"/.test(auto) && auto.indexOf('다음 자동 멘트까지') !== -1,
  lastDefault: auto.indexOf('id="lunaBotAutoLast"') !== -1 && auto.indexOf('마지막 전송 시간: 아직 없음') !== -1,
  noticeHidden: /id="lunaBotAutoNotice" class="notice keep-all hidden"/.test(auto),
  startCallsInMarkup: (h.match(/app\.startLunaBotAuto\(/g) || []).length === 1,
  initLoadsSettingsOnly: /async init\(\) \{\s*try \{ this\.loadLunaBotAutoSettings\(\); \}/.test(luna_html_full),
  defaultOffField: /autoRunning: false,/.test(luna_html_full)
};
""",

    # ── 기본 꺼짐 ────────────────────────────────────────────────────────
    "기본: 연동돼 리모컨이 열려도 자동 멘트는 꺼짐이고 스스로 시작하지 않는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    globalThis.__res = {
      running: app.autoRunning === true,
      timer: app.autoTimer,
      intervals: activeIntervalIds().length,
      badge: el('lunaBotAutoBadge').textContent,
      badgeClass: el('lunaBotAutoBadge').className,
      startDisabled: el('lunaBotAutoStartBtn').disabled,
      stopDisabled: el('lunaBotAutoStopBtn').disabled,
      cdHidden: hidden('lunaBotAutoCountdown'),
      last: el('lunaBotAutoLast').textContent,
      noticeHidden: hidden('lunaBotAutoNotice'),
      invokes: invokes().length,
      fetchCalls: fetchCalls.length,
      intervalSec: app.lunaBotAutoIntervalSec(),
      city: app.lunaBotAutoCityKey(),
      kinds: app.lunaBotAutoEnabledKinds()
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "설정 저장: localStorage 에는 간격·도시·체크 상태만 저장하고 실행 여부는 저장하지 않는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    app.startLunaBotAuto(1700000000000);
    var storedRunning = _store[LUNA_BOT_AUTO_SETTINGS_KEY];
    app.stopLunaBotAuto('user');
    var afterStop = _store[LUNA_BOT_AUTO_SETTINGS_KEY];
    el('lunaBotAutoInterval').value = '180';
    el('lunaBotAutoCity').value = 'busan';
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotQuizAnswerInterval').value = '20';
    app.onLunaBotAutoSettingChange();
    var s = JSON.parse(_store[LUNA_BOT_AUTO_SETTINGS_KEY]);
    var hintAfter20 = el('lunaBotQuizAnswerHint').textContent;
    // 복원: 새 화면처럼 앱 상태·요소를 비운 뒤 설정만 읽어 온다
    reset();
    _store[LUNA_BOT_AUTO_SETTINGS_KEY] = JSON.stringify({ intervalSec: 45, city: 'jeju', weather: false, greeting: true, quiz: false, checkin: true, quizAnswerSec: 20 });
    var loaded = app.loadLunaBotAutoSettings();
    var restored = {
      interval: el('lunaBotAutoInterval').value, city: el('lunaBotAutoCity').value,
      weather: el('lunaBotAutoWeatherToggle').checked, greeting: el('lunaBotAutoGreetingToggle').checked,
      quiz: el('lunaBotAutoQuizToggle').checked, checkin: el('lunaBotAutoCheckinToggle').checked,
      quizAnswer: el('lunaBotQuizAnswerInterval').value, quizAnswerSec: app.lunaBotQuizAnswerIntervalSec(),
      quizAnswerHint: el('lunaBotQuizAnswerHint').textContent,
      running: app.autoRunning === true, intervals: activeIntervalIds().length
    };
    // 이상한 저장값은 안전한 기본값으로
    reset();
    _store[LUNA_BOT_AUTO_SETTINGS_KEY] = JSON.stringify({ intervalSec: 5, city: 'mars', weather: 'yes', quizAnswerSec: 7 });
    app.loadLunaBotAutoSettings();
    var bad = { interval: el('lunaBotAutoInterval').value, city: el('lunaBotAutoCity').value, sec: app.lunaBotAutoIntervalSec(), weather: el('lunaBotAutoWeatherToggle').checked, quizAnswer: el('lunaBotQuizAnswerInterval').value, quizAnswerSec: app.lunaBotQuizAnswerIntervalSec() };
    // 깨진 JSON
    _store[LUNA_BOT_AUTO_SETTINGS_KEY] = '{broken';
    var broken = app.loadLunaBotAutoSettings();
    globalThis.__res = {
      runningSaved: storedRunning, afterStop: afterStop,
      keys: Object.keys(s).sort(), s: s, loaded: loaded, restored: restored, bad: bad, broken: broken === null,
      hintAfter20: hintAfter20
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 시작 · 카운트다운 ────────────────────────────────────────────────
    "시작: '자동 멘트 시작'을 눌러야만 setInterval 로 돌고 카운트다운(MM:SS)이 보인다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    var T0 = 1700000000000;
    var r60 = app.startLunaBotAuto(T0);
    var after60 = {
      ok: r60.ok, running: app.autoRunning, nextAt: app.autoNextAt, intervalSec: r60.intervalSec,
      badge: el('lunaBotAutoBadge').textContent, badgeClass: el('lunaBotAutoBadge').className,
      startDisabled: el('lunaBotAutoStartBtn').disabled, stopDisabled: el('lunaBotAutoStopBtn').disabled,
      cdShown: !hidden('lunaBotAutoCountdown'), cd: el('lunaBotAutoCountdown').textContent,
      timerIds: activeIntervalIds(), timerMs: intervals[app.autoTimer] ? intervals[app.autoTimer].ms : null,
      toast: lastToast()
    };
    var again = app.startLunaBotAuto(T0 + 1000);
    var waiting = app.lunaBotAutoTick(T0 + 59999);
    var cdBefore = el('lunaBotAutoCountdown').textContent;
    var atDue = await app.lunaBotAutoTick(T0 + 60000);
    var waitingAtDue = atDue ? atDue.code : '';
    var invokesAtDue = invokes().length;
    app.stopLunaBotAuto('user');

    // 간격별 카운트다운 (10초 · 15초 · 20초 · 30초 · 45초 · 90초 · 180초 · 300초 · 600초)
    var cds = {};
    var secs = [10, 15, 20, 30, 45, 90, 180, 300, 600];
    for (var i = 0; i < secs.length; i++) {
      reset();
      await staffReady('counselor');
      el('lunaBotAutoInterval').value = String(secs[i]);
      var rs = app.startLunaBotAuto(T0);
      cds[secs[i]] = { sec: rs.intervalSec, cd: el('lunaBotAutoCountdown').textContent, nextAt: rs.nextAt - T0, toast: lastToast(), ms: app.lunaBotAutoIntervalMs() };
      app.stopLunaBotAuto('user');
    }
    globalThis.__res = { r60: r60, after60: after60, again: { ok: again.ok, reason: again.reason }, waiting: waiting, cdBefore: cdBefore, waitingAtDue: waitingAtDue, invokesAtDue: invokesAtDue, cds: cds };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "시작 거부: 미연동 · 체크 없음 · 권한 없음이면 시작하지 않는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    app.status = 'none'; app.render();
    var r1 = app.startLunaBotAuto(1700000000000);
    var notConn = { ok: r1.ok, reason: r1.reason, running: app.autoRunning, intervals: activeIntervalIds().length, toast: lastToast() };
    app.status = 'connected';
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    var r2 = app.startLunaBotAuto(1700000000000);
    var noContent = { ok: r2.ok, reason: r2.reason, running: app.autoRunning, intervals: activeIntervalIds().length, toast: lastToast() };
    reset();
    app.role = '';
    var r3 = app.startLunaBotAuto(1700000000000);
    var client = { ok: r3.ok, reason: r3.reason, running: app.autoRunning };
    // 내담자(client)는 정식 회원이라 자동 멘트를 시작할 수 있다
    await staffReady('client');
    var r4 = app.startLunaBotAuto(1700000000000);
    var clientOk = { ok: r4.ok, running: app.autoRunning };
    app.stopLunaBotAuto('user');
    globalThis.__res = { notConn: notConn, noContent: noContent, client: client, clientOk: clientOk };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 날씨 ─────────────────────────────────────────────────────────────
    "날씨: 실제 Open-Meteo 응답으로 문구를 만들고(영하·반올림·조사) 요청 주소가 맞다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    var seoulUrl = lunaBotWeatherUrl('seoul');
    var busanUrl = lunaBotWeatherUrl('busan');
    var info = {
      c0: lunaBotWeatherInfo(0), c1: lunaBotWeatherInfo(1), c2: lunaBotWeatherInfo(2), c3: lunaBotWeatherInfo(3),
      c45: lunaBotWeatherInfo(45), c48: lunaBotWeatherInfo(48), c51: lunaBotWeatherInfo(51), c55: lunaBotWeatherInfo(55),
      c61: lunaBotWeatherInfo(61), c63: lunaBotWeatherInfo(63), c65: lunaBotWeatherInfo(65), c66: lunaBotWeatherInfo(66),
      c71: lunaBotWeatherInfo(71), c73: lunaBotWeatherInfo(73), c75: lunaBotWeatherInfo(75), c77: lunaBotWeatherInfo(77),
      c80: lunaBotWeatherInfo(80), c81: lunaBotWeatherInfo(81), c82: lunaBotWeatherInfo(82), c85: lunaBotWeatherInfo(85),
      c86: lunaBotWeatherInfo(86), c95: lunaBotWeatherInfo(95), c96: lunaBotWeatherInfo(96), c99: lunaBotWeatherInfo(99),
      unknown: lunaBotWeatherInfo(999), nul: lunaBotWeatherInfo(null), nan: lunaBotWeatherInfo('abc'),
      codeCount: Object.keys(LUNA_BOT_WEATHER_CODES).length,
      kindsOk: Object.keys(LUNA_BOT_WEATHER_CODES).every(function (k) {
        var v = LUNA_BOT_WEATHER_CODES[k];
        return typeof v.adj === 'string' && v.adj.length > 0 && ['clear', 'cloud', 'fog', 'rain', 'snow', 'storm'].indexOf(v.kind) !== -1 && !!LUNA_BOT_WEATHER_TAILS[v.kind];
      })
    };
    var temps = {
      neg14: lunaBotFormatTemp(-14.3), neg2: lunaBotFormatTemp(-2), neg02: lunaBotFormatTemp(-0.2), zero: lunaBotFormatTemp(0),
      p3: lunaBotFormatTemp(3.6), p10: lunaBotFormatTemp(10), nan: lunaBotFormatTemp('x'), neg50: lunaBotFormatTemp(-50)
    };
    var particles = ['서울', '부산', '대구', '대전', '광주', '인천', '제주'].map(lunaBotCityWithParticle);
    // 예시 문구: 서울 영하 2도 맑음
    var ex = app.buildWeatherMessage({ city: '서울', temp: -2, code: 0 }, 0);
    var rain = app.buildWeatherMessage({ city: '부산', temp: 12.4, code: 61 }, 0);
    var snow = app.buildWeatherMessage({ city: '대구', temp: -3, code: 73 }, 0);
    var hot = app.buildWeatherMessage({ city: '대전', temp: 30.2, code: 0 }, 0);
    var unknownAdj = app.buildWeatherMessage({ city: '제주', temp: 15, code: 999 }, 0);
    var zero = app.buildWeatherMessage({ city: '광주', temp: 0, code: 1 }, 0);
    // 실제 fetch 경로
    await staffReady('counselor');
    fetchImpl = weatherFetch(-14.3, 0);
    echoInvoke();
    var w = await app.fetchLunaBotWeather('seoul');
    globalThis.__res = {
      seoulUrl: seoulUrl, busanUrl: busanUrl, info: info, temps: temps, particles: particles,
      ex: ex, rain: rain, snow: snow, hot: hot, unknownAdj: unknownAdj, zero: zero,
      fetched: w, fetchUrl: fetchCalls.length ? fetchCalls[0].url : '',
      cities: LUNA_BOT_AUTO_CITIES
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "날씨 실패: 기온을 지어내지 않고 계절 인사로 대체한다 (0도는 정상 값으로 처리)": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    var T0 = 1700000000000;
    var seasonKey = lunaBotSeasonKey(new Date());
    var pool = LUNA_BOT_SEASON_GREETINGS[seasonKey];
    var cases = {};
    var impls = {
      http500: function () { return { ok: false, status: 500, json: function () { return Promise.resolve({}); } }; },
      thrown: function () { throw new Error('offline'); },
      noCurrent: function () { return { ok: true, status: 200, json: function () { return Promise.resolve({}); } }; },
      nullTemp: function () { return { ok: true, status: 200, json: function () { return Promise.resolve({ current: { temperature_2m: null, weather_code: 0 } }); } }; },
      nonJson: function () { return { ok: true, status: 200, json: function () { return Promise.reject(new Error('bad json')); } }; }
    };
    var names = Object.keys(impls);
    for (var i = 0; i < names.length; i++) {
      reset();
      await staffReady('counselor');
      el('lunaBotAutoGreetingToggle').checked = false;
      el('lunaBotAutoQuizToggle').checked = false;
      el('lunaBotAutoCheckinToggle').checked = false;
      fetchImpl = impls[names[i]];
      echoInvoke();
      app.startLunaBotAuto(T0);
      var out = await app.lunaBotAutoTick(T0 + 60000);
      var body = lastInvoke() ? lastInvoke().body : null;
      cases[names[i]] = { msg: body ? body.message : '', inPool: body ? pool.indexOf(body.message) !== -1 : false, running: app.autoRunning, ok: out ? out.ok : null };
      app.stopLunaBotAuto('user');
    }
    // 0도는 버리지 않는다
    reset();
    await staffReady('counselor');
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    el('lunaBotAutoCity').value = 'gwangju';
    fetchImpl = weatherFetch(0, 1);
    echoInvoke();
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var zeroCase = { msg: lastInvoke().body.message, running: app.autoRunning };
    globalThis.__res = { seasonKey: seasonKey, pool: pool, cases: cases, zeroCase: zeroCase };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 순환 보내기 ──────────────────────────────────────────────────────
    "순환: 날씨 → 인사 → 퀴즈 문제 → (15초 뒤) 정답 → 출첵 → 날씨 … 순서로 custom 전송, 마지막 전송 시간 표시": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    fetchImpl = weatherFetch(-14.3, 0);
    echoInvoke();
    var T0 = 1700000000000;
    el('lunaBotAutoInterval').value = '60';
    app.startLunaBotAuto(T0);
    var sent = [];
    for (var i = 1; i <= 9; i++) {
      var out = await app.lunaBotAutoTick(T0 + i * 60000);
      var iv = lastInvoke();
      sent.push({ ok: out && out.ok, body: iv.body, title: el('lunaBotResultTitle').textContent, len: iv.body.message.length });
    }
    var lastText = el('lunaBotAutoLast').textContent;
    var runningAfter = app.autoRunning;
    var cdAfter = el('lunaBotAutoCountdown').textContent;
    var nextAt = app.autoNextAt - (T0 + 9 * 60000);
    var bodyKeys = Object.keys(sent[0].body).sort();
    var sentTitles = sent.map(function (s) { return s.title; });
    globalThis.__res = {
      sent: sent, sentTitles: sentTitles, lastText: lastText, runningAfter: runningAfter, cdAfter: cdAfter, nextAt: nextAt,
      bodyKeys: bodyKeys, weatherUrl: fetchCalls.length ? fetchCalls[0].url : '',
      greetings: LUNA_BOT_AUTO_GREETINGS, checkins: LUNA_BOT_AUTO_CHECKINS, quizzes: LUNA_BOT_AUTO_QUIZZES
    };
    app.stopLunaBotAuto('user');
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "미리보기 존중: 미리보기 모드에서는 dryRun:true 로만 보내고 자동 멘트는 계속 돈다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    app.setLunaBotPreviewMode(true);
    var T0 = 1700000000000;
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var pv = {
      body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, text: el('lunaBotResultText').textContent,
      running: app.autoRunning, last: el('lunaBotAutoLast').textContent, preview: app.autoLast ? app.autoLast.preview : null
    };
    app.stopLunaBotAuto('user');

    reset();
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var real = { body: lastInvoke().body, running: app.autoRunning, last: el('lunaBotAutoLast').textContent };
    globalThis.__res = { pv: pv, real: real };
    app.stopLunaBotAuto('user');
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "오류 시 자동 정지: 실패 응답이 오면 무한 재시도 없이 즉시 멈추고 한국어로 안내한다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    var codes = [
      ['not_live', '지금 스푼 방송 중이 아니에요. 방송을 켠 뒤 다시 시도해 주세요.'],
      ['not_connected', '스푼 연동을 먼저 해 주세요.'],
      ['reauth_required', '스푼 연동이 만료됐어요. 다시 연동해 주세요.'],
      ['chat_frozen', '방송 채팅이 얼려져 있어 보낼 수 없어요. 방송에서 채팅을 풀어 주세요.'],
      ['bot_blocked', '봇이 차단되어 있어 보낼 수 없어요. 스푼 방송에서 봇 차단을 풀어 주세요.'],
      ['rate_limited', '잠시 너무 많은 요청이 있었어요. 잠깐 뒤에 다시 시도해 주세요.']
    ];
    var T0 = 1700000000000;
    var out = {};
    for (var i = 0; i < codes.length; i++) {
      reset();
      await staffReady('counselor');
      el('lunaBotAutoWeatherToggle').checked = false;
      el('lunaBotAutoQuizToggle').checked = false;
      el('lunaBotAutoCheckinToggle').checked = false;
      fake.invokeResult = { data: { ok: false, code: codes[i][0], message: codes[i][1] }, error: null };
      var rs = app.startLunaBotAuto(T0);
      var timerId = app.autoTimer;
      var res = await app.lunaBotAutoTick(T0 + 60000);
      var after = {
        resOk: res && res.ok, running: app.autoRunning, timer: app.autoTimer, intervals: activeIntervalIds().length,
        cleared: clearedIntervals.indexOf(timerId) !== -1,
        badge: el('lunaBotAutoBadge').textContent, cdHidden: hidden('lunaBotAutoCountdown'),
        startDisabled: el('lunaBotAutoStartBtn').disabled, stopDisabled: el('lunaBotAutoStopBtn').disabled,
        noticeShown: !hidden('lunaBotAutoNotice'), notice: el('lunaBotAutoNotice').textContent,
        invokes: invokes().length
      };
      var again = app.lunaBotAutoTick(T0 + 120000);
      after.afterTickReason = again ? again.reason : '';
      after.invokesAfter = invokes().length;
      out[codes[i][0]] = after;
    }
    // 본문 없는 실패도 코드별 한국어 안내로 멈춘다
    reset();
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false; el('lunaBotAutoQuizToggle').checked = false; el('lunaBotAutoCheckinToggle').checked = false;
    fake.invokeResult = { data: { ok: false, code: 'chat_frozen' }, error: null };
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var noMsg = { running: app.autoRunning, notice: el('lunaBotAutoNotice').textContent };
    // 네트워크 오류(예외)도 멈춘다
    reset();
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false; el('lunaBotAutoQuizToggle').checked = false; el('lunaBotAutoCheckinToggle').checked = false;
    fake.onInvoke = function () { return { data: null, error: {} }; };
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var httpErr = { running: app.autoRunning, noticeShown: !hidden('lunaBotAutoNotice'), notice: el('lunaBotAutoNotice').textContent };
    globalThis.__res = { out: out, noMsg: noMsg, httpErr: httpErr, stopCodes: LUNA_BOT_AUTO_STOP_CODES };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "즉시 멈춤: '멈춤'을 누르면 타이머를 지우고 바로 꺼지며 그 뒤에는 아무것도 보내지 않는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    echoInvoke();
    var T0 = 1700000000000;
    app.startLunaBotAuto(T0);
    var timerId = app.autoTimer;
    var mid = await app.lunaBotAutoTick(T0 + 60000);
    var rStop = app.stopLunaBotAuto('user');
    var after = {
      ok: rStop.ok, stopped: rStop.stopped, running: app.autoRunning, timer: app.autoTimer,
      intervals: activeIntervalIds().length, cleared: clearedIntervals.indexOf(timerId) !== -1,
      badge: el('lunaBotAutoBadge').textContent, badgeClass: el('lunaBotAutoBadge').className,
      startDisabled: el('lunaBotAutoStartBtn').disabled, stopDisabled: el('lunaBotAutoStopBtn').disabled,
      cdHidden: hidden('lunaBotAutoCountdown'), toast: lastToast()
    };
    var invokesBefore = invokes().length;
    var idle = app.lunaBotAutoTick(T0 + 600000);
    var afterTick = { reason: idle.reason, invokes: invokes().length === invokesBefore };
    // 연동이 풀리면(render) 돌던 자동 멘트도 멈춘다
    reset();
    await staffReady('counselor');
    app.startLunaBotAuto(T0);
    app.status = 'none';
    app.render();
    var onDisconnect = { running: app.autoRunning, intervals: activeIntervalIds().length };
    globalThis.__res = { midOk: mid.ok, after: after, afterTick: afterTick, onDisconnect: onDisconnect };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 내용 풀 ──────────────────────────────────────────────────────────
    "인사말·출첵·퀴즈 풀: 개수와 순환(중복 없음), 홍보 문구 없음, 200자 이하": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    // 인사말: 10개 순환, 11번째는 처음으로
    var g = [];
    for (var i = 0; i < 12; i++) g.push(app.nextAutoGreeting());
    // 출첵: 5개 순환
    var c = [];
    for (var j = 0; j < 7; j++) c.push(app.nextAutoCheckin());
    // 퀴즈: 문제 → (15초 뒤) 정답 → 다음 문제 … (문제와 정답이 따로 돈다)
    var q = [];
    for (var k = 0; k < 12; k++) { q.push({ question: app.buildAutoQuizQuestion(), answer: app.buildAutoQuizAnswer() }); }
    globalThis.__res = {
      greetings: LUNA_BOT_AUTO_GREETINGS, g: g,
      checkins: LUNA_BOT_AUTO_CHECKINS, c: c,
      quizzes: LUNA_BOT_AUTO_QUIZZES, q: q,
      reactions: LUNA_BOT_AUTO_QUIZ_REACTIONS
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "UTF-16 200자: 모든 문구가 200자 이하이고 빈 문구 · 아르카나 홍보 문구가 없다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    var all = [];
    var i;
    for (i = 0; i < LUNA_BOT_AUTO_GREETINGS.length; i++) all.push(LUNA_BOT_AUTO_GREETINGS[i]);
    for (i = 0; i < LUNA_BOT_AUTO_CHECKINS.length; i++) all.push(LUNA_BOT_AUTO_CHECKINS[i]);
    var seasons = Object.keys(LUNA_BOT_SEASON_GREETINGS);
    for (i = 0; i < seasons.length; i++) {
      var pool = LUNA_BOT_SEASON_GREETINGS[seasons[i]];
      for (var j = 0; j < pool.length; j++) all.push(pool[j]);
    }
    var codes = Object.keys(LUNA_BOT_WEATHER_CODES).map(Number).concat([999]);
    var temps = [-40, -14.3, -0.2, 0, 0.4, 15, 28, 35, 45];
    var cityKeys = Object.keys(LUNA_BOT_AUTO_CITIES);
    var weatherCount = 0;
    for (i = 0; i < codes.length; i++) {
      for (var t = 0; t < temps.length; t++) {
        for (var x = 0; x < cityKeys.length; x++) {
          var city = LUNA_BOT_AUTO_CITIES[cityKeys[x]];
          for (var s = 0; s < 3; s++) {
            var m = app.buildWeatherMessage({ city: city.name, temp: temps[t], code: codes[i] }, s);
            all.push(m); weatherCount++;
          }
        }
      }
    }
    var quizMsgs = [];
    app.autoQuizIdx = 0; app.autoQuizPendingIdx = -1;
    for (i = 0; i < 20; i++) {
      var qm = app.buildAutoQuizQuestion(); quizMsgs.push(qm); all.push(qm);
      var am = app.buildAutoQuizAnswer(); quizMsgs.push(am); all.push(am);
    }
    var emptyAnswer = app.buildAutoQuizAnswer();
    var badLen = 0, badEmpty = 0, badArcana = 0, maxLen = 0;
    for (i = 0; i < all.length; i++) {
      var str = String(all[i]);
      maxLen = Math.max(maxLen, str.length);
      if (str.length > 200) badLen++;
      if (!str.trim()) badEmpty++;
      if (str.indexOf('아르카나') !== -1) badArcana++;
    }
    var longStr = '';
    for (i = 0; i < 150; i++) longStr += '😀'; // UTF-16 300
    var clamped = lunaBotClampMessage(longStr);
    var emojiStr = new Array(201).join('✨'); // 200
    var exact = lunaBotClampMessage(emojiStr);
    globalThis.__res = {
      total: all.length, weatherCount: weatherCount, badLen: badLen, badEmpty: badEmpty, badArcana: badArcana, maxLen: maxLen,
      clampedLen: clamped.length, clampedUtf16: clamped.length, exactLen: exact.length,
      emptyAnswer: emptyAnswer,
      trailOk: lunaBotClampMessage('  조금만 기다려 주세요 :)  ')
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 퀴즈 정답 15초 자동 공개 ────────────────────────────────────────────
    "퀴즈 정답 자동 공개: 문제를 보낸 뒤 기본 15초가 지나면 정답을 따로 보내고, 다음 멘트 시각은 그대로다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    var T0 = 1700000000000;
    el('lunaBotAutoInterval').value = '60';
    var started = app.startLunaBotAuto(T0);
    var beforeAny = { pending: app.autoQuizPendingIdx, at: app.autoQuizAnswerAt, sec: app.lunaBotQuizAnswerIntervalSec(), ms: app.lunaBotQuizAnswerIntervalMs(), label: app.lunaBotQuizAnswerLabel(), hint: el('lunaBotQuizAnswerHint').textContent };
    var t1 = await app.lunaBotAutoTick(T0 + 60000);
    var afterQ = {
      ok: t1 && t1.ok, msg: lastInvoke().body.message, kind: lastInvoke().body.kind,
      invokes: invokes().length, pending: app.autoQuizPendingIdx, answerAt: app.autoQuizAnswerAt, nextAt: app.autoNextAt,
      title: el('lunaBotResultTitle').textContent, quizIdx: app.autoQuizIdx
    };
    var w1 = app.lunaBotAutoTick(T0 + 74999);
    var beforeDue = { reason: w1 && w1.reason, invokes: invokes().length };
    var t2 = await app.lunaBotAutoTick(T0 + 75000);
    var afterA = {
      ok: t2 && t2.ok, msg: lastInvoke().body.message, kind: lastInvoke().body.kind,
      invokes: invokes().length, pending: app.autoQuizPendingIdx, answerAt: app.autoQuizAnswerAt, nextAt: app.autoNextAt,
      title: el('lunaBotResultTitle').textContent, last: el('lunaBotAutoLast').textContent, running: app.autoRunning
    };
    var t2b = await app.lunaBotAutoTick(T0 + 75000);
    var dup = { reason: t2b && t2b.reason, invokes: invokes().length };
    // 정답 공개 간격을 10초로 바꾸고 다음 문제를 보낸다 → 10초 뒤에 정답
    el('lunaBotQuizAnswerInterval').value = '10';
    app.onLunaBotAutoSettingChange();
    var hintAfter10 = el('lunaBotQuizAnswerHint').textContent;
    var t3 = await app.lunaBotAutoTick(T0 + 120000);
    var q2 = { msg: lastInvoke().body.message, pending: app.autoQuizPendingIdx, answerAt: app.autoQuizAnswerAt, quizIdx: app.autoQuizIdx, nextAt: app.autoNextAt };
    var w2 = app.lunaBotAutoTick(T0 + 129999);
    var t4 = await app.lunaBotAutoTick(T0 + 130000);
    var ten = { msg: lastInvoke().body.message, before: w2 && w2.reason, pending: app.autoQuizPendingIdx, answerAt: app.autoQuizAnswerAt, title: el('lunaBotResultTitle').textContent };
    // 정답 공개 시각 전에 다음 퀴즈 차례가 먼저 돌아오면, 대기 중인 정답을 그 차례에 먼저 공개한다 (예약 30초·간격 10초)
    reset();
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    el('lunaBotAutoInterval').value = '10';
    el('lunaBotQuizAnswerInterval').value = '30';
    app.onLunaBotAutoSettingChange();
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 10000);
    var earlyQ = lastInvoke().body.message;
    var early1 = await app.lunaBotAutoTick(T0 + 20000);
    var early = { msg: lastInvoke().body.message, title: el('lunaBotResultTitle').textContent, pending: app.autoQuizPendingIdx, answerAt: app.autoQuizAnswerAt };
    globalThis.__res = {
      started: started, beforeAny: beforeAny, afterQ: afterQ, beforeDue: beforeDue, afterA: afterA, dup: dup,
      hintAfter10: hintAfter10, q2: q2, ten: ten, earlyQ: earlyQ, early: early, earlyOk: early1 && early1.ok,
      quizzes: LUNA_BOT_AUTO_QUIZZES, reactions: LUNA_BOT_AUTO_QUIZ_REACTIONS
    };
    app.stopLunaBotAuto('user');
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "퀴즈 정답 취소·오류·미리보기: 멈춤·실패 때 대기 중 정답 공개를 함께 취소하고, 미리보기는 dryRun 으로 똑같이 15초 뒤 보낸다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    var T0 = 1700000000000;
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var pendingBefore = { pending: app.autoQuizPendingIdx, at: app.autoQuizAnswerAt };
    app.stopLunaBotAuto('user');
    var afterStop = { pending: app.autoQuizPendingIdx, at: app.autoQuizAnswerAt, running: app.autoRunning, intervals: activeIntervalIds().length };
    // 다시 시작해도 예전 정답 예약은 되살아나지 않는다
    app.startLunaBotAuto(T0 + 100000);
    var invokesBefore = invokes().length;
    var w = await app.lunaBotAutoTick(T0 + 115000);
    var afterRestart = { reason: w && w.reason, pending: app.autoQuizPendingIdx, at: app.autoQuizAnswerAt, invokes: invokes().length - invokesBefore };
    app.stopLunaBotAuto('user');

    // 정답 전송이 실패하면(not_live) 대기 중 정답 예약까지 지우고 자동 정지
    reset();
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    var callCount = 0;
    fake.onInvoke = function (name, opts) {
      callCount++;
      var b = (opts && opts.body) || {};
      if (callCount === 1) return { data: { ok: true, code: 'sent', kind: b.kind || 'custom', text: b.message, length: b.message.length, mentionsArcana: false }, error: null };
      return { data: { ok: false, code: 'not_live', message: '지금 스푼 방송 중이 아니에요. 방송을 켠 뒤 다시 시도해 주세요.' }, error: null };
    };
    app.startLunaBotAuto(T0);
    var timerId = app.autoTimer;
    await app.lunaBotAutoTick(T0 + 60000);
    var beforeFail = { pending: app.autoQuizPendingIdx, at: app.autoQuizAnswerAt };
    await app.lunaBotAutoTick(T0 + 75000);
    var afterFail = { running: app.autoRunning, timer: app.autoTimer, intervals: activeIntervalIds().length, cleared: clearedIntervals.indexOf(timerId) !== -1,
      pending: app.autoQuizPendingIdx, at: app.autoQuizAnswerAt, notice: el('lunaBotAutoNotice').textContent, noticeShown: !hidden('lunaBotAutoNotice'), invokes: invokes().length };

    // 미리보기: 같은 15초 뒤 dryRun 으로 정답 공개 (실제 전송 없음)
    reset();
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoGreetingToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    app.setLunaBotPreviewMode(true);
    app.startLunaBotAuto(T0);
    await app.lunaBotAutoTick(T0 + 60000);
    var pvQ = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent };
    await app.lunaBotAutoTick(T0 + 75000);
    var pvA = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, running: app.autoRunning, last: el('lunaBotAutoLast').textContent, invokes: invokes().length, pending: app.autoQuizPendingIdx };
    globalThis.__res = { pendingBefore: pendingBefore, afterStop: afterStop, afterRestart: afterRestart, beforeFail: beforeFail, afterFail: afterFail, pvQ: pvQ, pvA: pvA };
    app.stopLunaBotAuto('user');
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "지금 한 번 보내기: 꺼져 있어도 한 번 보내고, 실행 중이면 다음 시각을 다시 잡는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotAutoWeatherToggle').checked = false;
    el('lunaBotAutoQuizToggle').checked = false;
    el('lunaBotAutoCheckinToggle').checked = false;
    echoInvoke();
    var r1 = await app.sendLunaBotAutoNow();
    var oneShot = { ok: r1.ok, body: lastInvoke().body, running: app.autoRunning, last: el('lunaBotAutoLast').textContent };

    var T0 = 1700000000000;
    app.startLunaBotAuto(T0);
    var realNow = Date.now();
    var r2 = await app.sendLunaBotAutoNow();
    var whileRunning = { ok: r2.ok, running: app.autoRunning, nextDelta: app.autoNextAt - realNow, msg: lastInvoke().body.message };

    // 미리보기면 지금 한 번 보내기도 dryRun
    app.setLunaBotPreviewMode(true);
    await app.sendLunaBotAutoNow();
    var prevNow = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent };
    app.setLunaBotPreviewMode(false);
    app.stopLunaBotAuto('user');

    globalThis.__res = { oneShot: oneShot, whileRunning: whileRunning, prevNow: prevNow, intervalMs: app.lunaBotAutoIntervalMs() };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "init: 다시 열면 저장된 설정만 되살리고 자동 멘트는 꺼진 채로 시작한다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    _store[LUNA_BOT_AUTO_SETTINGS_KEY] = JSON.stringify({ intervalSec: 90, city: 'jeju', weather: true, greeting: false, quiz: true, checkin: false });
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonRow = { user_id: 'u-staff', status: 'connected', bot_style: {} };
    await app.init();
    globalThis.__res = {
      interval: el('lunaBotAutoInterval').value, city: el('lunaBotAutoCity').value,
      weather: el('lunaBotAutoWeatherToggle').checked, greeting: el('lunaBotAutoGreetingToggle').checked,
      quiz: el('lunaBotAutoQuizToggle').checked, checkin: el('lunaBotAutoCheckinToggle').checked,
      running: app.autoRunning, intervals: activeIntervalIds().length,
      badge: el('lunaBotAutoBadge').textContent, cdHidden: hidden('lunaBotAutoCountdown'),
      kinds: app.lunaBotAutoEnabledKinds()
    };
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


# ── 정적 구조 ────────────────────────────────────────────────────────────
a = res["정적: 자동 멘트 카드 구조·문구·안전 장치가 모두 있다"]
add("⏱️ 자동 멘트 카드(#lunaBotAutoBlock)가 리모컨(#lunaBotControls) 안·기본 매니저 버튼 아래·직접 멘트 위에 있다",
    a and a["inControls"] and a["afterManager"] and a["isCard"], a)
add("카드 제목은 '⏱️ 자동 멘트 (오늘 날씨 · 인사 · 퀴즈 · 출첵)' 이고 기본 배지는 '꺼짐'이다",
    a and a["title"] and a["badgeOffDefault"], a)
add("'이 화면을 켜 두신 동안에만 자동 전송돼요. 멈춤을 누르거나 창을 닫으면 바로 꺼집니다.' 안내가 그대로 있다",
    a and a["screenNotice"], a)
add("간격 선택지가 10초·15초·20초·30초·45초·60초·90초·3분(180초)·5분(300초)·10분(600초) 10개이고 기본은 60초, 10초 미만 선택지는 없다",
    a and [o["value"] for o in a["intervals"]] == ["10", "15", "20", "30", "45", "60", "90", "180", "300", "600"]
    and "60초" in [o["text"] for o in a["intervals"]] and [o["text"] for o in a["intervals"]][5] == "60초"
    and all(o["text"].startswith(("10초", "15초", "20초", "30초", "45초", "60초", "90초", "3분", "5분", "10분")) for o in a["intervals"])
    and sum(1 for o in a["intervals"] if o["selected"]) == 1 and a["intervals"][5]["selected"]
    and not any(o["value"].isdigit() and int(o["value"]) < 10 for o in a["intervals"]), a)
add("퀴즈 정답 공개 간격 선택지가 10초·15초·20초·30초 4개이고 기본은 15초이며 '퀴즈 문제 후 15초 뒤 정답 자동 공개' 안내가 있다",
    a and [o["value"] for o in a["quizAnswerIntervals"]] == ["10", "15", "20", "30"]
    and [o["text"] for o in a["quizAnswerIntervals"]] == ["10초", "15초", "20초", "30초"]
    and sum(1 for o in a["quizAnswerIntervals"] if o["selected"]) == 1 and a["quizAnswerIntervals"][1]["selected"]
    and a["quizAnswerHint"] and a["quizAnswerLabel"], a)
add("짧은 간격 주의 안내 한 줄('너무 짧은 간격(10~20초)은 스푼 제한에 걸릴 수 있어요. 제한이 걸리면 자동으로 멈추니, 실전은 30~60초를 추천해요.')이 있다",
    a and a["minNotice"], a)
add("날씨 도시 선택지가 서울·부산·대구·대전·광주·인천·제주 7곳이고 기본은 서울이다",
    a and [o["text"] for o in a["cities"]] == ["서울", "부산", "대구", "대전", "광주", "인천", "제주"]
    and [o["value"] for o in a["cities"]] == ["seoul", "busan", "daegu", "daejeon", "gwangju", "incheon", "jeju"]
    and a["cities"][0]["selected"], a)
add("체크박스 4종(☀️ 오늘 날씨·💌 따뜻한 인사말·🎲 소소한 퀴즈·✅ 출석 체크(출첵) 안내)이 모두 존재하고 기본 체크다",
    a and all(a["toggles"]) and a["toggleLabels"], a)
add("출첵 채팅 자동 집계는 2단계 듣기가 필요하다는 안내 1줄이 있다",
    a and a["checkinNote"], a)
add("'▶ 자동 멘트 시작' · '■ 멈춤'(기본 비활성·disabled) · '지금 한 번 보내기' 버튼과 카운트다운(기본 숨김)·마지막 전송 시간·오류 안내 영역이 있다",
    a and a["startBtn"] and a["stopBtn"] and a["nowBtn"] and a["countdownDefaultHidden"] and a["lastDefault"] and a["noticeHidden"], a)
add("자동 시작 호출은 시작 버튼 onclick 한 곳뿐이고, init 은 설정 복원만 하며 autoRunning 기본값은 false 다",
    a and a["startCallsInMarkup"] and a["initLoadsSettingsOnly"] and a["defaultOffField"], a)

# ── 기본 꺼짐 ────────────────────────────────────────────────────────────
b = res["기본: 연동돼 리모컨이 열려도 자동 멘트는 꺼짐이고 스스로 시작하지 않는다"]
add("연동돼 리모컨이 열려도 자동 멘트는 꺼짐(배지 '꺼짐')이고 타이머·전송·날씨 조회가 하나도 없으며 시작 버튼만 활성이다",
    b and b.get("running") is False and b.get("timer") is None and b.get("intervals") == 0 and b.get("badge") == "꺼짐"
    and b.get("badgeClass") == "badge" and b.get("startDisabled") is False and b.get("stopDisabled") is True
    and b.get("cdHidden") and b.get("last") == "마지막 전송 시간: 아직 없음" and b.get("noticeHidden")
    and b.get("invokes") == 0 and b.get("fetchCalls") == 0, b)
add("기본 간격은 60초·도시는 서울이고 체크박스 4종이 모두 켜져 순환 순서는 weather·greeting·quiz·checkin 이다",
    b and b.get("intervalSec") == 60 and b.get("city") == "seoul"
    and b.get("kinds") == ["weather", "greeting", "quiz", "checkin"], b)

c = res["설정 저장: localStorage 에는 간격·도시·체크 상태만 저장하고 실행 여부는 저장하지 않는다"]
add("실행 중에도 저장 내용에는 설정 7개(간격·도시·날씨·인사·퀴즈·출첵·퀴즈 정답 공개 간격)만 있고 실행 여부·다음 시각은 없다",
    c and [k for k in c.get("keys", [])] == ["checkin", "city", "greeting", "intervalSec", "quiz", "quizAnswerSec", "weather"]
    and "autoRunning" not in c.get("runningSaved", "") and "autoNextAt" not in c.get("runningSaved", "")
    and c.get("runningSaved") == c.get("afterStop"), c)
add("간격·도시·체크·퀴즈 정답 간격을 바꾸면 localStorage 에 바로 저장된다(180초·busan·날씨/퀴즈 해제·정답 20초)",
    c and c.get("s") == {"intervalSec": 180, "city": "busan", "weather": False, "greeting": True, "quiz": False, "checkin": True, "quizAnswerSec": 20}
    and c.get("hintAfter20") == "퀴즈 문제 후 20초 뒤 정답 자동 공개", c)
add("다시 열어 설정을 읽으면 간격·도시·체크 상태·퀴즈 정답 간격(20초)만 되살아나고 자동 멘트는 꺼진 채로 남아 있다",
    c and c.get("restored") == {"interval": "45", "city": "jeju", "weather": False, "greeting": True, "quiz": False, "checkin": True, "quizAnswer": "20", "quizAnswerSec": 20, "quizAnswerHint": "퀴즈 문제 후 20초 뒤 정답 자동 공개", "running": False, "intervals": 0}, c)
add("이상한 저장값(5초·없는 도시·문자열 체크·정답 7초)은 안전한 기본값(60초·서울·정답 15초)으로 돌아가고, 깨진 JSON 은 무시한다",
    c and c.get("bad") == {"interval": "60", "city": "seoul", "sec": 60, "weather": True, "quizAnswer": "15", "quizAnswerSec": 15} and c.get("broken") is True, c)

# ── 시작 · 카운트다운 ────────────────────────────────────────────────────
s1 = res["시작: '자동 멘트 시작'을 눌러야만 setInterval 로 돌고 카운트다운(MM:SS)이 보인다"]
a60 = (s1 or {}).get("after60") or {}
add("시작하면 실행 중(배지 '실행 중' 금박 강조)으로 바뀌고 500ms setInterval 이 하나 등록되며 다음 시각은 지금+60초, 카운트다운 '다음 자동 멘트까지 01:00'이 보인다",
    s1 and a60.get("ok") and a60.get("running") and a60.get("intervalSec") == 60 and a60.get("nextAt") == 1700000000000 + 60000
    and a60.get("badge") == "실행 중" and "badge-on" in a60.get("badgeClass", "")
    and a60.get("startDisabled") and not a60.get("stopDisabled") and a60.get("cdShown")
    and a60.get("cd") == "다음 자동 멘트까지 01:00" and a60.get("timerIds") == [1] and a60.get("timerMs") == 500
    and "자동 멘트를 시작했어요" in a60.get("toast", "") and "60초마다" in a60.get("toast", ""), s1)
add("이미 실행 중이면 다시 시작하지 않고(already_running), 다음 시각 전에는 아무것도 보내지 않으며 카운트다운이 줄어든다",
    s1 and (s1.get("again") or {}).get("ok") is False and (s1.get("again") or {}).get("reason") == "already_running"
    and (s1.get("waiting") or {}).get("reason") == "waiting" and (s1.get("waiting") or {}).get("remainingMs") == 1
    and s1.get("cdBefore") == "다음 자동 멘트까지 00:01" and s1.get("invokesAtDue") == 1, s1)
cds = (s1 or {}).get("cds") or {}
add("간격별 카운트다운이 00:10 · 00:15 · 00:20 · 00:30 · 00:45 · 01:30 · 03:00 · 05:00 · 10:00 로 맞고 nextAt 이 간격만큼이다",
    cds.get("10", {}).get("cd") == "다음 자동 멘트까지 00:10" and cds.get("10", {}).get("nextAt") == 10000 and cds.get("10", {}).get("ms") == 10000
    and cds.get("10", {}).get("toast", "").find("10초마다") != -1
    and cds.get("15", {}).get("cd") == "다음 자동 멘트까지 00:15" and cds.get("15", {}).get("nextAt") == 15000
    and cds.get("20", {}).get("cd") == "다음 자동 멘트까지 00:20" and cds.get("20", {}).get("nextAt") == 20000
    and cds.get("20", {}).get("toast", "").find("20초마다") != -1
    and cds.get("30", {}).get("cd") == "다음 자동 멘트까지 00:30" and cds.get("30", {}).get("nextAt") == 30000 and cds.get("30", {}).get("ms") == 30000
    and cds.get("45", {}).get("cd") == "다음 자동 멘트까지 00:45" and cds.get("90", {}).get("cd") == "다음 자동 멘트까지 01:30"
    and cds.get("180", {}).get("cd") == "다음 자동 멘트까지 03:00" and cds.get("180", {}).get("toast", "").find("3분마다") != -1
    and cds.get("300", {}).get("cd") == "다음 자동 멘트까지 05:00" and cds.get("600", {}).get("cd") == "다음 자동 멘트까지 10:00"
    and cds.get("600", {}).get("toast", "").find("10분마다") != -1, cds)

s2 = res["시작 거부: 미연동 · 체크 없음 · 권한 없음이면 시작하지 않는다"]
add("미연동 상태면 not_connected 로 거부하고 타이머를 만들지 않으며 '스푼 연동을 먼저' 안내를 띄운다",
    s2 and (s2.get("notConn") or {}).get("ok") is False and (s2.get("notConn") or {}).get("reason") == "not_connected"
    and (s2.get("notConn") or {}).get("running") is False and (s2.get("notConn") or {}).get("intervals") == 0
    and "스푼 연동을 먼저" in (s2.get("notConn") or {}).get("toast", ""), s2)
add("내용을 하나도 체크하지 않으면 no_content 로 거부하고, 로그인 전(비회원)이면 member_only 로 거부한다",
    s2 and (s2.get("noContent") or {}).get("ok") is False and (s2.get("noContent") or {}).get("reason") == "no_content"
    and (s2.get("noContent") or {}).get("intervals") == 0 and "하나 이상 체크" in (s2.get("noContent") or {}).get("toast", "")
    and (s2.get("client") or {}).get("ok") is False and (s2.get("client") or {}).get("reason") == "member_only"
    and (s2.get("clientOk") or {}).get("ok") is True and (s2.get("clientOk") or {}).get("running") is True, s2)

# ── 날씨 ─────────────────────────────────────────────────────────────────
w1 = res["날씨: 실제 Open-Meteo 응답으로 문구를 만들고(영하·반올림·조사) 요청 주소가 맞다"]
info = (w1 or {}).get("info") or {}
add("Open-Meteo 주소는 서울 위도·경도(37.5665, 126.978) · current=temperature_2m,weather_code · timezone=Asia/Seoul 로 만든다",
    w1 and w1.get("seoulUrl") == "https://api.open-meteo.com/v1/forecast?latitude=37.5665&longitude=126.978&current=temperature_2m,weather_code&timezone=Asia%2FSeoul"
    and w1.get("busanUrl") == "https://api.open-meteo.com/v1/forecast?latitude=35.1796&longitude=129.0756&current=temperature_2m,weather_code&timezone=Asia%2FSeoul"
    and w1.get("fetchUrl") == w1.get("seoulUrl"), w1)
add("WMO 날씨 코드 28종이 형용사·종류(맑음·구름·안개·비·눈·천둥)로 바뀌고, 모르는 코드·빈 값은 null 이다",
    info.get("codeCount") == 28 and info.get("kindsOk") and info.get("c0") == {"adj": "맑은", "kind": "clear"}
    and info.get("c1", {}).get("adj") == "대체로 맑은" and info.get("c3", {}).get("kind") == "cloud"
    and info.get("c45", {}).get("kind") == "fog" and info.get("c61", {}).get("kind") == "rain"
    and info.get("c63", {}).get("kind") == "rain" and info.get("c65", {}).get("kind") == "rain"
    and info.get("c71", {}).get("kind") == "snow" and info.get("c73", {}).get("kind") == "snow"
    and info.get("c75", {}).get("kind") == "snow" and info.get("c95", {}).get("kind") == "storm"
    and info.get("c99", {}).get("kind") == "storm" and info.get("unknown") is None and info.get("nul") is None and info.get("nan") is None, info)
add("기온은 '영하 14도 · 영하 2도 · 0도 · 4도 · 10도' 로 반올림되고 -0.2도는 0도, 숫자가 아니면 빈 문자열이다",
    w1 and w1.get("temps") == {"neg14": "영하 14도", "neg2": "영하 2도", "neg02": "0도", "zero": "0도", "p3": "4도", "p10": "10도", "nan": "", "neg50": "영하 50도"}, w1)
add("도시 조사는 서울은·부산은·대구는·대전은·광주는·인천은·제주는 로 붙는다",
    w1 and w1.get("particles") == ["서울은", "부산은", "대구는", "대전은", "광주는", "인천은", "제주는"], w1)
add("예시 그대로: 서울 영하 2도 맑음이면 '지금 서울은 영하 2도, 맑은 날씨예요. 감기 조심하시고 따뜻한 시간 보내세요 :)'",
    w1 and w1.get("ex") == "지금 서울은 영하 2도, 맑은 날씨예요. 감기 조심하시고 따뜻한 시간 보내세요 :)", w1)
add("비·눈·더위·모르는 코드·영하 0도 쪽도 날씨 종류에 맞는 문구가 된다(비 오면 우산, 눈 오면 미끄럼, 더우면 시원한 물)",
    w1 and w1.get("rain") == "지금 부산은 12도, 약한 비 내리는 날씨예요. 우산 챙기시고 길 미끄럼 조심하세요 :)"
    and w1.get("snow") == "지금 대구는 영하 3도, 눈 내리는 날씨예요. 길 미끄러우니 천천히 다녀오세요 :)"
    and "시원한 물 자주 드시고 더위 조심하세요" in w1.get("hot", "") and w1.get("hot", "").startswith("지금 대전은 30도, 맑은 날씨예요.")
    and w1.get("unknownAdj", "").startswith("지금 제주는 15도예요. ") and w1.get("zero") == "지금 광주는 0도, 대체로 맑은 날씨예요. 감기 조심하시고 따뜻한 시간 보내세요 :)", w1)
add("fetchLunaBotWeather 는 실제 응답의 current.temperature_2m·weather_code 를 숫자로 읽는다",
    w1 and (w1.get("fetched") or {}).get("ok") and (w1.get("fetched") or {}).get("temp") == -14.3
    and (w1.get("fetched") or {}).get("code") == 0 and (w1.get("fetched") or {}).get("city") == "서울", w1)

w2 = res["날씨 실패: 기온을 지어내지 않고 계절 인사로 대체한다 (0도는 정상 값으로 처리)"]
cases = (w2 or {}).get("cases") or {}
pool = (w2 or {}).get("pool") or []
add("날씨 조회가 HTTP 오류·예외·빈 응답·기온 없음·JSON 오류여도 거짓 기온 없이 계절 인사말 그대로만 보낸다",
    w2 and len(pool) == 3 and all(cases.get(k, {}).get("inPool") and cases.get(k, {}).get("msg") != "" and cases.get(k, {}).get("running")
                                  for k in ["http500", "thrown", "noCurrent", "nullTemp", "nonJson"])
    and all(cases.get(k, {}).get("msg") in pool for k in ["http500", "thrown", "noCurrent", "nullTemp", "nonJson"])
    and all(not re.search(r"\d+\s*도|영하", cases.get(k, {}).get("msg", "")) for k in ["http500", "thrown", "noCurrent", "nullTemp", "nonJson"]), w2)
add("기온 0도는 실패가 아니라 정상 값으로 '지금 광주는 0도…' 처럼 실제 값대로 보낸다",
    w2 and (w2.get("zeroCase") or {}).get("msg") == "지금 광주는 0도, 대체로 맑은 날씨예요. 감기 조심하시고 따뜻한 시간 보내세요 :)"
    and (w2.get("zeroCase") or {}).get("running") is True, w2)

# ── 순환 ─────────────────────────────────────────────────────────────────
cy = res["순환: 날씨 → 인사 → 퀴즈 문제 → (15초 뒤) 정답 → 출첵 → 날씨 … 순서로 custom 전송, 마지막 전송 시간 표시"]
sent = (cy or {}).get("sent") or []
g_pool = (cy or {}).get("greetings") or []
c_pool = (cy or {}).get("checkins") or []
q_pool = (cy or {}).get("quizzes") or []
add("9번 보내면 날씨 → 인사말 → 퀴즈 문제 → (15초 뒤) 정답 → 출첵 → 날씨 → 인사말 → 새 퀴즈 문제 → 정답 순서로 모두 {kind:'custom', message} 로 나간다",
    cy and len(sent) == 9 and all(s.get("ok") and s.get("body", {}).get("kind") == "custom" and set(s.get("body", {}).keys()) == {"kind", "message"} for s in sent)
    and sent[0].get("body", {}).get("message") == "지금 서울은 영하 14도, 맑은 날씨예요. 감기 조심하시고 따뜻한 시간 보내세요 :)"
    and sent[1].get("body", {}).get("message") == g_pool[0]
    and sent[2].get("body", {}).get("message") == "🎲 소소한 퀴즈! " + q_pool[0]["q"] + " 정답은 잠시 뒤에 알려 드릴게요 :)"
    and sent[3].get("body", {}).get("message", "").find('정답은 "' + q_pool[0]["a"] + '"였어요') != -1
    and sent[4].get("body", {}).get("message") == c_pool[0]
    and sent[5].get("body", {}).get("message", "").startswith("지금 서울은 영하 14도, 맑은 날씨예요.")
    and sent[6].get("body", {}).get("message") == g_pool[1]
    and sent[7].get("body", {}).get("message") == "🎲 소소한 퀴즈! " + q_pool[1]["q"] + " 정답은 잠시 뒤에 알려 드릴게요 :)"
    and sent[8].get("body", {}).get("message", "").find('정답은 "' + q_pool[1]["a"] + '"였어요') != -1, cy)
add("자동 멘트 차례에는 문제만 보내고 정답은 15초 뒤 정답 공개 차례로 따로 나가며, 다음 시각(간격 60초)은 문제를 보낸 시각 + 간격으로 잡히고 마지막 전송 시간에 시각·종류가 찍힌다",
    cy and cy.get("nextAt") == 0 and cy.get("runningAfter") is True and re.match(r"^다음 자동 멘트까지 \d\d:\d\d$", cy.get("cdAfter", ""))
    and cy.get("lastText", "").startswith("마지막 전송 시간: ") and "아직 없음" not in cy.get("lastText", "")
    and "🎲 소소한 퀴즈 정답 (자동)" in cy.get("lastText", "")
    and re.search(r"\d\d:\d\d:\d\d", cy.get("lastText", "")), cy)
add("결과 제목은 차례에 따라 '전송 완료 · ☀️ 오늘 날씨 (자동)' · '🎲 소소한 퀴즈 (자동)' · '🎲 소소한 퀴즈 정답 (자동)' · '✅ 출첵 안내 (자동)' 로 보여 준다",
    cy and (cy.get("sentTitles") or [])[:5] == [
        "✅ 전송 완료 · ☀️ 오늘 날씨 (자동)",
        "✅ 전송 완료 · 💌 인사말 (자동)",
        "✅ 전송 완료 · 🎲 소소한 퀴즈 (자동)",
        "✅ 전송 완료 · 🎲 소소한 퀴즈 정답 (자동)",
        "✅ 전송 완료 · ✅ 출첵 안내 (자동)",
    ], (cy or {}).get("sentTitles"))
add("날씨 차례에는 실제 Open-Meteo 주소를 부르고 결과 제목은 '전송 완료 · ☀️ 오늘 날씨 (자동)' 처럼 종류를 보여 준다",
    cy and cy.get("weatherUrl") == "https://api.open-meteo.com/v1/forecast?latitude=37.5665&longitude=126.978&current=temperature_2m,weather_code&timezone=Asia%2FSeoul"
    and "오늘 날씨 (자동)" in sent[0].get("title", ""), cy)

# ── 퀴즈 정답 15초 자동 공개 ──────────────────────────────────────────────
qa = res["퀴즈 정답 자동 공개: 문제를 보낸 뒤 기본 15초가 지나면 정답을 따로 보내고, 다음 멘트 시각은 그대로다"]
aq = (qa or {}).get("afterQ") or {}
aa = (qa or {}).get("afterA") or {}
ba = (qa or {}).get("beforeAny") or {}
qzs = (qa or {}).get("quizzes") or []
qrs = (qa or {}).get("reactions") or []
add("퀴즈 정답 공개 간격 기본값은 15초이고 '퀴즈 문제 후 15초 뒤 정답 자동 공개' 안내가 보인다",
    qa and ba.get("sec") == 15 and ba.get("ms") == 15000 and ba.get("label") == "15초"
    and ba.get("hint") == "퀴즈 문제 후 15초 뒤 정답 자동 공개"
    and ba.get("pending") == -1 and ba.get("at") == 0, ba)
add("퀴즈 문제를 보내면 정답은 그 차례에 내지 않고, 문제를 보낸 시각 + 15초에 정답 공개를 예약한다(다음 멘트 시각은 +60초 그대로)",
    qa and aq.get("ok") and aq.get("kind") == "custom" and aq.get("invokes") == 1
    and aq.get("msg") == "🎲 소소한 퀴즈! " + qzs[0]["q"] + " 정답은 잠시 뒤에 알려 드릴게요 :)"
    and aq.get("pending") == 0 and aq.get("answerAt") == 1700000000000 + 60000 + 15000
    and aq.get("nextAt") == 1700000000000 + 120000 and aq.get("quizIdx") == 1
    and "🎲 소소한 퀴즈 (자동)" in aq.get("title", ""), aq)
add("15초가 되기 1ms 전에는 아무것도 보내지 않고, 정확히 15초 뒤에 정답을 한 번 보낸다(정답·반응, 실제 전송)",
    qa and (qa.get("beforeDue") or {}).get("reason") == "waiting" and (qa.get("beforeDue") or {}).get("invokes") == 1
    and aa.get("ok") and aa.get("kind") == "custom" and aa.get("invokes") == 2
    and aa.get("msg") == '🎲 아까 그 퀴즈, 정답은 "' + qzs[0]["a"] + '"였어요! ' + qrs[0]
    and aa.get("pending") == -1 and aa.get("answerAt") == 0 and aa.get("nextAt") == 1700000000000 + 120000
    and "🎲 소소한 퀴즈 정답 (자동)" in aa.get("title", "") and "🎲 소소한 퀴즈 정답 (자동)" in aa.get("last", "")
    and aa.get("running") is True, aa)
add("같은 시각에 다시 tick 해도 정답을 두 번 보내지 않고, 다음 차례에는 새 문제를 낸다",
    qa and (qa.get("dup") or {}).get("reason") == "waiting" and (qa.get("dup") or {}).get("invokes") == 2
    and (qa.get("q2") or {}).get("msg") == "🎲 소소한 퀴즈! " + qzs[1]["q"] + " 정답은 잠시 뒤에 알려 드릴게요 :)"
    and (qa.get("q2") or {}).get("pending") == 1 and (qa.get("q2") or {}).get("quizIdx") == 2, qa)
add("퀴즈 정답 공개 간격을 10초로 바꾸면 안내가 '퀴즈 문제 후 10초 뒤 정답 자동 공개'로 바뀌고 문제 뒤 10초 만에 정답이 나간다",
    qa and qa.get("hintAfter10") == "퀴즈 문제 후 10초 뒤 정답 자동 공개"
    and (qa.get("q2") or {}).get("answerAt") == 1700000000000 + 120000 + 10000
    and (qa.get("ten") or {}).get("before") == "waiting"
    and (qa.get("ten") or {}).get("msg") == '🎲 아까 그 퀴즈, 정답은 "' + qzs[1]["a"] + '"였어요! ' + qrs[1]
    and (qa.get("ten") or {}).get("pending") == -1 and (qa.get("ten") or {}).get("answerAt") == 0, qa)
add("정답 공개 시각 전에 다음 퀴즈 차례가 돌아오면(예약 30초·간격 10초) 그 차례에 대기 중인 정답을 먼저 공개한다",
    qa and qa.get("earlyQ") == "🎲 소소한 퀴즈! " + qzs[0]["q"] + " 정답은 잠시 뒤에 알려 드릴게요 :)"
    and qa.get("earlyOk") and (qa.get("early") or {}).get("msg") == '🎲 아까 그 퀴즈, 정답은 "' + qzs[0]["a"] + '"였어요! ' + qrs[0]
    and (qa.get("early") or {}).get("pending") == -1 and (qa.get("early") or {}).get("answerAt") == 0, qa)

qc = res["퀴즈 정답 취소·오류·미리보기: 멈춤·실패 때 대기 중 정답 공개를 함께 취소하고, 미리보기는 dryRun 으로 똑같이 15초 뒤 보낸다"]
add("멈춤을 누르면 대기 중인 정답 공개 예약(예약 시각·대기 문제)을 함께 취소하고, 다시 시작해도 예전 정답 예약은 되살아나지 않는다",
    qc and (qc.get("pendingBefore") or {}).get("pending") == 0 and (qc.get("pendingBefore") or {}).get("at") == 1700000000000 + 75000
    and (qc.get("afterStop") or {}).get("pending") == -1 and (qc.get("afterStop") or {}).get("at") == 0
    and (qc.get("afterStop") or {}).get("running") is False and (qc.get("afterStop") or {}).get("intervals") == 0
    and (qc.get("afterRestart") or {}).get("reason") == "waiting" and (qc.get("afterRestart") or {}).get("invokes") == 0
    and (qc.get("afterRestart") or {}).get("pending") == -1, qc)
add("정답 전송이 not_live 등으로 실패하면 대기 중 정답 예약까지 지우고 타이머 해제·'자동 멘트를 멈췄어요' 안내로 즉시 멈춘다",
    qc and (qc.get("beforeFail") or {}).get("pending") == 0 and (qc.get("beforeFail") or {}).get("at") == 1700000000000 + 75000
    and (qc.get("afterFail") or {}).get("running") is False and (qc.get("afterFail") or {}).get("timer") is None
    and (qc.get("afterFail") or {}).get("intervals") == 0 and (qc.get("afterFail") or {}).get("cleared") is True
    and (qc.get("afterFail") or {}).get("pending") == -1 and (qc.get("afterFail") or {}).get("at") == 0
    and (qc.get("afterFail") or {}).get("noticeShown")
    and "자동 멘트를 멈췄어요" in (qc.get("afterFail") or {}).get("notice", "")
    and "방송 중이 아니에요" in (qc.get("afterFail") or {}).get("notice", "")
    and (qc.get("afterFail") or {}).get("invokes") == 2, qc)
add("미리보기 모드에서도 문제 15초 뒤 정답이 dryRun:true 로 나가고(실제 전송 없음) 자동 멘트는 계속 돈다",
    qc and (qc.get("pvQ") or {}).get("body", {}).get("dryRun") is True and "미리보기" in (qc.get("pvQ") or {}).get("title", "")
    and (qc.get("pvA") or {}).get("body", {}).get("dryRun") is True and (qc.get("pvA") or {}).get("body", {}).get("kind") == "custom"
    and "🎲 소소한 퀴즈 정답 (자동)" in (qc.get("pvA") or {}).get("title", "")
    and "(미리보기)" in (qc.get("pvA") or {}).get("last", "")
    and (qc.get("pvA") or {}).get("running") is True and (qc.get("pvA") or {}).get("invokes") == 2
    and (qc.get("pvA") or {}).get("pending") == -1, qc)

pv = res["미리보기 존중: 미리보기 모드에서는 dryRun:true 로만 보내고 자동 멘트는 계속 돈다"]
add("미리보기 모드에서 자동 멘트는 {kind:'custom', message, dryRun:true} 로 보내고 결과 제목은 '👁 미리보기'며 자동 멘트는 계속 돈다",
    pv and (pv.get("pv") or {}).get("body", {}).get("dryRun") is True and (pv.get("pv") or {}).get("body", {}).get("kind") == "custom"
    and "미리보기" in (pv.get("pv") or {}).get("title", "") and (pv.get("pv") or {}).get("running") is True
    and (pv.get("pv") or {}).get("preview") is True and "(미리보기)" in (pv.get("pv") or {}).get("last", ""), pv)
add("실제 보내기 모드에서는 dryRun 없이 보내고 마지막 전송 시간에 '(미리보기)'가 붙지 않는다",
    pv and "dryRun" not in (pv.get("real") or {}).get("body", {}) and (pv.get("real") or {}).get("running") is True
    and "(미리보기)" not in (pv.get("real") or {}).get("last", ""), pv)

er = res["오류 시 자동 정지: 실패 응답이 오면 무한 재시도 없이 즉시 멈추고 한국어로 안내한다"]
eo = (er or {}).get("out") or {}
msgs = {
    "not_live": "지금 스푼 방송 중이 아니에요",
    "not_connected": "스푼 연동을 먼저 해 주세요.",
    "reauth_required": "스푼 연동이 만료됐어요",
    "chat_frozen": "얼려져",
    "bot_blocked": "차단되어",
    "rate_limited": "너무 많은 요청",
}
for code, kw in msgs.items():
    d = eo.get(code) or {}
    add("%s 실패 응답이면 즉시 멈춘다: 타이머 해제 · 배지 '꺼짐' · 카운트다운 숨김 · 안내 표시 · 다시 tick 해도 재시도 없음" % code,
        d.get("resOk") is False and d.get("running") is False and d.get("timer") is None and d.get("intervals") == 0 and d.get("cleared") is True
        and d.get("badge") == "꺼짐" and d.get("cdHidden") and d.get("startDisabled") is False and d.get("stopDisabled") is True
        and d.get("noticeShown") and "자동 멘트를 멈췄어요" in d.get("notice", "") and kw in d.get("notice", "")
        and d.get("invokes") == 1 and d.get("afterTickReason") == "idle" and d.get("invokesAfter") == 1, d)
add("안내 문구가 목록에 있는 실패 코드(not_live · not_connected · reauth_required · chat_frozen · bot_blocked · rate_limited 포함)를 모두 다룬다",
    er and all(c in (er.get("stopCodes") or []) for c in ["not_live", "not_connected", "reauth_required", "chat_frozen", "bot_blocked", "rate_limited", "missing_scope", "upstream_error"]), (er or {}).get("stopCodes"))
add("본문 없는 실패 응답과 HTTP 오류 응답도 즉시 멈추고 한국어 안내를 띄운다",
    er and (er.get("noMsg") or {}).get("running") is False and "얼려져" in (er.get("noMsg") or {}).get("notice", "")
    and (er.get("httpErr") or {}).get("running") is False and (er.get("httpErr") or {}).get("noticeShown")
    and "자동 멘트를 멈췄어요" in (er.get("httpErr") or {}).get("notice", ""), er)

st = res["즉시 멈춤: '멈춤'을 누르면 타이머를 지우고 바로 꺼지며 그 뒤에는 아무것도 보내지 않는다"]
sa = (st or {}).get("after") or {}
add("멈춤을 누르면 clearInterval 로 타이머를 지우고 배지 '꺼짐' · 시작 버튼 활성 · 카운트다운 숨김 · '자동 멘트를 멈췄어요' 안내로 바로 멈춘다",
    st and st.get("midOk") and sa.get("ok") and sa.get("stopped") and sa.get("running") is False and sa.get("timer") is None
    and sa.get("intervals") == 0 and sa.get("cleared") is True and sa.get("badge") == "꺼짐" and sa.get("badgeClass") == "badge"
    and sa.get("startDisabled") is False and sa.get("stopDisabled") is True and sa.get("cdHidden") and "멈췄어요" in sa.get("toast", ""), st)
add("멈춘 뒤에는 시간이 지나도(tick) 보내지 않고, 연동이 풀려 render 될 때도 돌던 자동 멘트가 멈춘다",
    st and (st.get("afterTick") or {}).get("reason") == "idle" and (st.get("afterTick") or {}).get("invokes") is True
    and (st.get("onDisconnect") or {}).get("running") is False and (st.get("onDisconnect") or {}).get("intervals") == 0, st)

# ── 내용 풀 ──────────────────────────────────────────────────────────────
pools = res["인사말·출첵·퀴즈 풀: 개수와 순환(중복 없음), 홍보 문구 없음, 200자 이하"]
gp, cp, qp = (pools or {}).get("greetings") or [], (pools or {}).get("checkins") or [], (pools or {}).get("quizzes") or []
g12, c7, q12 = (pools or {}).get("g") or [], (pools or {}).get("c") or [], (pools or {}).get("q") or []
add("따뜻한 인사말은 10개이고 순서대로 중복 없이 돌다가 11번째에 처음으로 돌아오며, 물 마시기·스트레칭 멘트가 들어 있다",
    pools and len(gp) == 10 and len(set(gp)) == 10 and g12[:10] == gp and g12[10] == gp[0] and g12[11] == gp[1]
    and any("물" in x for x in gp) and any("스트레칭" in x for x in gp) and all("아르카나" not in x and len(x) <= 200 for x in gp), gp)
add("출첵 안내는 5개이고 순서대로 중복 없이 순환하며, 첫 멘트는 \"출첵 시간이에요! 지금 계신 분들 채팅에 '출석!' 한 마디 남겨 주세요 :)\" 이다",
    pools and len(cp) == 5 and len(set(cp)) == 5 and c7[:5] == cp and c7[5] == cp[0] and c7[6] == cp[1]
    and cp[0] == "출첵 시간이에요! 지금 계신 분들 채팅에 '출석!' 한 마디 남겨 주세요 :)"
    and all("출석" in x or "출첵" in x for x in cp) and all("아르카나" not in x and len(x) <= 200 for x in cp), cp)
add("소소한 퀴즈는 10개이고 문제를 낸 뒤 그 문제의 정답을 따로 공개하며(예: 문제 → 정답 → 다음 문제), 10개를 돌면 처음으로 돌아온다",
    pools and len(qp) == 10 and len({x["q"] for x in qp}) == 10 and len({x["a"] for x in qp}) == 10
    and all(len(x["q"]) > 3 and len(x["a"]) > 0 for x in qp)
    and len(q12) == 12
    and all(q12[i]["question"] == "🎲 소소한 퀴즈! " + qp[i % 10]["q"] + " 정답은 잠시 뒤에 알려 드릴게요 :)"
            and ('정답은 "' + qp[i % 10]["a"] + '"였어요!') in q12[i]["answer"] for i in range(12))
    and q12[10]["question"] == q12[0]["question"] and q12[11]["answer"] == q12[1]["answer"], q12[:4])
add("퀴즈 정답 공개는 문제 문구를 다시 싣지 않고 정답·반응만 짧게 말하며 아르카나 홍보 문구가 없다",
    pools and all("아르카나" not in x["question"] and "아르카나" not in x["answer"] and len(x["question"]) <= 200 and len(x["answer"]) <= 200 for x in q12)
    and all("🎲 소소한 퀴즈!" not in x["answer"] for x in q12)
    and all(any(r in x["answer"] for r in pools.get("reactions", [])) for x in q12), q12[:4])

u = res["UTF-16 200자: 모든 문구가 200자 이하이고 빈 문구 · 아르카나 홍보 문구가 없다"]
add("인사·출첵·계절·퀴즈(40통)·모든 날씨 코드×기온×도시×순번 문구(1,890통)가 전부 1~200자이고 아르카나 홍보 문구가 없다",
    u and u.get("total") == 10 + 5 + 12 + 29 * 9 * 7 * 3 + 40 and u.get("badLen") == 0 and u.get("badEmpty") == 0 and u.get("badArcana") == 0
    and 0 < u.get("maxLen", 999) <= 200, u)
add("UTF-16 기준으로 300칸짜리 이모지 문자열은 200칸으로 잘리고, 정확히 200칸은 그대로 두며 앞뒤 공백은 정리한다",
    u and u.get("clampedLen") == 200 and u.get("exactLen") == 200 and u.get("trailOk") == "조금만 기다려 주세요 :)", u)
add("대기 중인 퀴즈가 없을 때 정답 공개 문구는 빈 문자열이다",
    u and u.get("emptyAnswer") == "", u)

nw = res["지금 한 번 보내기: 꺼져 있어도 한 번 보내고, 실행 중이면 다음 시각을 다시 잡는다"]
add("꺼져 있어도 '지금 한 번 보내기'는 {kind:'custom', message} 로 체크된 다음 내용 한 통을 바로 보내고 자동 멘트는 켜지 않는다",
    nw and (nw.get("oneShot") or {}).get("ok") and (nw.get("oneShot") or {}).get("body", {}).get("kind") == "custom"
    and (nw.get("oneShot") or {}).get("running") is False and (nw.get("oneShot") or {}).get("last", "").startswith("마지막 전송 시간: ")
    and "아직 없음" not in (nw.get("oneShot") or {}).get("last", ""), nw)
add("실행 중 '지금 한 번 보내기'를 누르면 한 번 보내고 다음 시각을 지금+간격으로 다시 잡으며, 미리보기면 dryRun 이 붙는다",
    nw and (nw.get("whileRunning") or {}).get("ok") and (nw.get("whileRunning") or {}).get("running") is True
    and 55000 <= (nw.get("whileRunning") or {}).get("nextDelta", 0) <= 60000 and nw.get("intervalMs") == 60000
    and (nw.get("prevNow") or {}).get("body", {}).get("dryRun") is True and "미리보기" in (nw.get("prevNow") or {}).get("title", ""), nw)

ini = res["init: 다시 열면 저장된 설정만 되살리고 자동 멘트는 꺼진 채로 시작한다"]
add("다시 열면 저장된 간격(90초)·도시(제주)·체크 상태만 되살아나고 자동 멘트는 꺼짐·타이머 없음·배지 '꺼짐'으로 시작한다",
    ini and ini.get("interval") == "90" and ini.get("city") == "jeju" and ini.get("weather") is True and ini.get("greeting") is False
    and ini.get("quiz") is True and ini.get("checkin") is False and ini.get("kinds") == ["weather", "quiz"]
    and ini.get("running") is False and ini.get("intervals") == 0 and ini.get("badge") == "꺼짐" and ini.get("cdHidden"), ini)

# ── 출력 ────────────────────────────────────────────────────────────────
fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:6000])
print()
print("총 %d개 · 실패 %d개" % (len(checks), fails))
raise SystemExit(1 if fails else 0)
