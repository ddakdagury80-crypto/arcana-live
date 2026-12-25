# 🎰 🎯 📒 루나봇 전용 화면 — 사용법 안내 + 놀이 도구 3종(간단 룰렛 · 랜덤 추첨 · 킵·실드 메모장) 자체 점검
#   사용법: python3 supabase/테스트_루나봇_놀이도구_앱로직.py
#
# 확인하는 것
#   · lunabot/index.html: 📖 사용법 안내 <details> 카드가 연동 상태 카드 바로 아래·리모컨 앞·#botView 안에 있어 미연동/연동 모두 접어 두고 펼쳐 볼 수 있다
#     (4단계: 처음 한 번 연동 / 방송 중 리모컨 쓰기 / 자동 멘트 / 놀이 도구 + 2단계 예정 안내)
#   · 🎰 간단 룰렛(#lunaBotRouletteBlock): 항목 한 줄에 하나(기본 5개) · localStorage 저장 · 돌리면 결과만 크게 표시(자동 전송 없음) · '채팅으로 보내기'(미리보기 존중)
#   · 🎯 랜덤 추첨(#lunaBotRaffleBlock): 줄바꿈·쉼표·빈 줄·중복 자동 정리 · 참여 인원 수 · '🎯 1명 뽑기' · '당첨자 목록에서 빼기' 체크박스(기본 꺼짐) · '당첨 발표 보내기'
#   · 📒 킵 · 실드 메모장(#lunaBotMemoBlock): 실드 +1/+10/-1/초기화(0 아래로 안 내려감) · '실드 수 채팅 알리기' · 킵 닉네임/내용 추가 · 목록의 '완료(삭제)'·'채팅 알리기' · localStorage 저장
#   · 모든 채팅 문구 UTF-16 200자 이하 · 아르카나 홍보 문구 없음 · 미리보기(dryRun) 존중 · 정식 회원(내담자·상담사·관리자)만 사용 · HTML 이스케이프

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
function reset(keepStore) {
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
  if (!keepStore) clearStore();
  _tracked = {};
  window.location.href = PAGE_BASE;
  app.role = ''; app.userId = ''; app.status = null; app.data = null; app.statusTask = null;
  app.previewMode = false; app.connecting = false; app.authorizeUrl = ''; app.rng = null; app.lastMini = null;
  app.autoRunning = false; app.autoTimer = null; app.autoNextAt = 0; app.autoBusy = false;
  app.autoSeq = 0; app.autoGreetingIdx = 0; app.autoCheckinIdx = 0; app.autoQuizIdx = 0; app.autoQuizPendingIdx = -1;
  app.autoLast = null; app.autoNotice = '';
  app.autoQuizAnswerAt = 0;
  app.lastRoulette = null; app.lastRaffle = null; app.memoShield = 0; app.memoKeeps = []; app.memoKeepSeq = 0;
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
  // 🎰 🎯 📒 놀이 도구 기본값
  el('lunaBotGuideDetails').classList.remove('hidden');
  el('lunaBotRouletteItems').value = LUNA_BOT_ROULETTE_DEFAULTS.join('\n');
  el('lunaBotRouletteResultBox').classList.add('hidden');
  el('lunaBotRouletteResult').textContent = '';
  el('lunaBotRouletteResultSub').textContent = '';
  el('lunaBotRouletteSendBtn').disabled = true;
  el('lunaBotRaffleEntries').value = '';
  el('lunaBotRaffleCount').textContent = '참여자 0명';
  el('lunaBotRaffleRemoveWinner').checked = false;
  el('lunaBotRaffleResultBox').classList.add('hidden');
  el('lunaBotRaffleResult').textContent = '';
  el('lunaBotRaffleResultSub').textContent = '';
  el('lunaBotRaffleSendBtn').disabled = true;
  el('lunaBotShieldCount').textContent = '0';
  el('lunaBotKeepNicknameInput').value = '';
  el('lunaBotKeepContentInput').value = '';
  el('lunaBotKeepList').innerHTML = '';
  el('lunaBotKeepEmpty').classList.remove('hidden');
}
async function staffReady(role, keepStore) {
  reset(keepStore);
  fake.session = makeSession('u-staff', false);
  fake.profileRow = { role: role || 'counselor' };
  fake.spoonRow = { user_id: 'u-staff', status: 'connected', bot_style: { tone: 'warm', roomIntro: '', greetings: [], likeReactions: [], thanksReactions: [] } };
  await app.init();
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
    "정적: 사용법 안내·놀이 도구 3종 카드가 구조와 문구를 갖추고 있다": r"""
reset();
var h = luna_html_full;
var botStart = h.indexOf('<main id="botView"');
var controlsAt = h.indexOf('id="lunaBotControls"');
var guideAt = h.indexOf('<details id="lunaBotGuideDetails"');
var statusAt = h.indexOf('id="lunaBotConnectBtn"');
var statusCardEnd = h.indexOf('</section>', statusAt);
var guideEnd = h.indexOf('</details>', guideAt);
var guide = guideAt >= 0 ? h.slice(guideAt, guideEnd) : '';
var tarotAt = h.indexOf('<details id="lunaBotTarotSection"');
var customAt = h.indexOf('✍️ 직접 멘트 보내기');
var rAt = h.indexOf('<section class="card" id="lunaBotRouletteBlock">');
var fAt = h.indexOf('<section class="card" id="lunaBotRaffleBlock">');
var mAt = h.indexOf('<section class="card" id="lunaBotMemoBlock">');
function partOf(id) { var s = h.indexOf('id="' + id + '"'); var e = h.indexOf('</section>', s); return s >= 0 ? h.slice(s, e) : ''; }
var rou = partOf('lunaBotRouletteBlock');
var raf = partOf('lunaBotRaffleBlock');
var mem = partOf('lunaBotMemoBlock');
var taStart = rou.indexOf('id="lunaBotRouletteItems"');
var taOpenEnd = rou.indexOf('>', taStart);
var taClose = rou.indexOf('</textarea>', taOpenEnd);
var rouDefaults = rou.slice(taOpenEnd + 1, taClose).trim().split('\n').map(function (s) { return s.trim(); });
globalThis.__res = {
  // 사용법 안내
  guideIsDetailsCard: /^<details id="lunaBotGuideDetails" class="card">/.test(guide),
  guideAfterStatusBeforeControls: statusAt > 0 && statusCardEnd > 0 && guideAt > statusCardEnd && guideAt < controlsAt && controlsAt < botStart + h.length,
  guideInBotView: guideAt > botStart && guideAt < h.indexOf('</main>'),
  guideOutsideControls: guideAt > 0 && guideAt < controlsAt,
  guideCollapsedByDefault: guideAt >= 0 && !/<details id="lunaBotGuideDetails"[^>]*\bopen\b/.test(h),
  guideSummary: guide.indexOf('<summary>📖 사용법 안내') !== -1,
  guideListCount: (guide.match(/<li>/g) || []).length,
  guideOrdered: guide.indexOf('<ol class="guide-steps">') !== -1,
  guideTexts: ['처음 한 번 연동', '아르카나 라이브에 로그인', '스푼으로 아르카나 봇 연동하기', '동의', '본인 방송', '다른 DJ분',
               '방송 중 리모컨 쓰기', '스푼 방송을 켠 상태', '실제 보내기', '미리보기',
               '자동 멘트', '도시', '날씨·인사·퀴즈·출첵', '▶ 자동 멘트 시작', '화면을 켜 둔 동안만', '제한에 걸리면 자동으로 멈춰요',
               '놀이 도구', '룰렛', '랜덤 추첨', '킵·실드 메모장', '이 기기에 자동 저장', '방송 채팅에 올려요',
               '채팅 자동 감지', '!명령어', '출석 자동 집계', '2단계에서 지원 예정'].every(function (t) { return guide.indexOf(t) !== -1; }),
  // 카드 위치
  rouletteInControls: rAt > controlsAt && rAt < tarotAt && rAt < customAt,
  raffleInControls: fAt > controlsAt && fAt < tarotAt && fAt < customAt,
  memoInControls: mAt > controlsAt && mAt < tarotAt && mAt < customAt,
  cardOrder: rAt < fAt && fAt < mAt,
  // 룰렛
  rouletteTitle: rou.indexOf('🎰 간단 룰렛') !== -1,
  rouletteDefaults: rouDefaults,
  rouletteSavedNote: rou.indexOf('이 기기에 자동 저장') !== -1,
  rouletteOninput: rou.indexOf('oninput="app.onLunaBotRouletteItemsChange()"') !== -1,
  rouletteSpinBtn: rou.indexOf('id="lunaBotRouletteSpinBtn"') !== -1 && rou.indexOf('app.spinLunaBotRoulette()') !== -1 && rou.indexOf('🎰 룰렛 돌리기') !== -1,
  rouletteResultHidden: /id="lunaBotRouletteResultBox" class="spin-box hidden"/.test(rou) && rou.indexOf('id="lunaBotRouletteResult"') !== -1,
  rouletteSendBtn: rou.indexOf('id="lunaBotRouletteSendBtn"') !== -1 && rou.indexOf('app.sendLunaBotRoulette()') !== -1 && rou.indexOf('채팅으로 보내기') !== -1 && /id="lunaBotRouletteSendBtn"[^>]*disabled/.test(rou),
  rouletteNoAutoSendNote: rou.indexOf('돌리기만 하면 자동으로 보내지 않아요') !== -1,
  // 추첨
  raffleTitle: raf.indexOf('🎯 랜덤 추첨') !== -1,
  raffleTextarea: raf.indexOf('id="lunaBotRaffleEntries"') !== -1 && raf.indexOf('oninput="app.onLunaBotRaffleInput()"') !== -1,
  raffleCountDefault: raf.indexOf('id="lunaBotRaffleCount"') !== -1 && raf.indexOf('참여자 0명') !== -1,
  raffleDrawBtn: raf.indexOf('id="lunaBotRaffleDrawBtn"') !== -1 && raf.indexOf('app.drawLunaBotRaffle()') !== -1 && raf.indexOf('🎯 1명 뽑기') !== -1,
  raffleRemoveBoxUnchecked: /<input id="lunaBotRaffleRemoveWinner" type="checkbox" \/>/.test(raf) && raf.indexOf('당첨자 목록에서 빼기') !== -1,
  raffleResultHidden: /id="lunaBotRaffleResultBox" class="spin-box hidden"/.test(raf) && raf.indexOf('id="lunaBotRaffleResult"') !== -1,
  raffleSendBtn: raf.indexOf('id="lunaBotRaffleSendBtn"') !== -1 && raf.indexOf('app.sendLunaBotRaffle()') !== -1 && raf.indexOf('당첨 발표 보내기') !== -1 && /id="lunaBotRaffleSendBtn"[^>]*disabled/.test(raf),
  // 메모장
  memoTitle: mem.indexOf('📒 킵 · 실드 메모장') !== -1,
  shieldDefault: mem.indexOf('id="lunaBotShieldCount"') !== -1 && mem.indexOf('>0</span>') !== -1,
  shieldButtons: mem.indexOf('app.adjustLunaBotShield(1)') !== -1 && mem.indexOf('app.adjustLunaBotShield(10)') !== -1 && mem.indexOf('app.adjustLunaBotShield(-1)') !== -1 && mem.indexOf('app.resetLunaBotShield()') !== -1
    && ['+1', '+10', '-1', '초기화'].every(function (t) { return mem.indexOf('>' + t + '</button>') !== -1; }),
  shieldSendBtn: mem.indexOf('id="lunaBotShieldSendBtn"') !== -1 && mem.indexOf('app.sendLunaBotShield()') !== -1 && mem.indexOf('실드 수 채팅 알리기') !== -1,
  keepInputs: mem.indexOf('id="lunaBotKeepNicknameInput"') !== -1 && mem.indexOf('id="lunaBotKeepContentInput"') !== -1 && mem.indexOf('노래 1곡 킵') !== -1,
  keepAddBtn: mem.indexOf('id="lunaBotKeepAddBtn"') !== -1 && mem.indexOf('app.addLunaBotKeep()') !== -1 && mem.indexOf('추가') !== -1,
  keepList: mem.indexOf('id="lunaBotKeepList"') !== -1 && mem.indexOf('id="lunaBotKeepEmpty"') !== -1 && mem.indexOf('아직 저장된 킵이 없어요.') !== -1,
  keepRowButtonsInJs: luna_html_full.indexOf('app.completeLunaBotKeep(') !== -1 && luna_html_full.indexOf('app.sendLunaBotKeep(') !== -1
    && luna_html_full.indexOf('완료(삭제)') !== -1 && luna_html_full.indexOf('채팅 알리기') !== -1,
  // 서버 규격 유지 (기존 forbid 패턴)
  noDirectToken: luna_html_full.indexOf("from('spoon_connections')") === -1,
  noOfficialClaim: luna_html_full.indexOf('스푼 공식') === -1 && luna_html_full.indexOf('제휴') === -1
};
""",

    "화면: 사용법 안내는 미연동·연동 상태 모두에서 보이고, 놀이 도구 3종은 연동 후 리모컨 안에서 보인다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    // 미연동 상태
    fake.session = makeSession('u-staff', false);
    fake.profileRow = { role: 'counselor' };
    fake.spoonRow = null;
    await app.init();
    var none = {
      status: app.status, botHidden: hidden('botView'), controlsHidden: hidden('lunaBotControls'),
      guideHidden: hidden('lunaBotGuideDetails'),
      rouletteHidden: hidden('lunaBotRouletteBlock'), raffleHidden: hidden('lunaBotRaffleBlock'), memoHidden: hidden('lunaBotMemoBlock')
    };
    // 연동 상태
    reset();
    await staffReady('counselor');
    var conn = {
      status: app.status, botHidden: hidden('botView'), controlsHidden: hidden('lunaBotControls'),
      guideHidden: hidden('lunaBotGuideDetails'),
      rouletteHidden: hidden('lunaBotRouletteBlock'), raffleHidden: hidden('lunaBotRaffleBlock'), memoHidden: hidden('lunaBotMemoBlock')
    };
    globalThis.__res = { none: none, conn: conn };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "기본값: 룰렛 항목 5개·참여자 0명·실드 0·킵 없음으로 시작하고 아무것도 보내지 않는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    globalThis.__res = {
      roulette: app.rouletteItems(),
      rouletteText: el('lunaBotRouletteItems').value,
      rouletteResultHidden: hidden('lunaBotRouletteResultBox'),
      rouletteSendDisabled: el('lunaBotRouletteSendBtn').disabled === true,
      raffle: app.raffleEntries(),
      raffleText: el('lunaBotRaffleEntries').value,
      raffleCount: el('lunaBotRaffleCount').textContent,
      removeChecked: el('lunaBotRaffleRemoveWinner').checked === true,
      raffleResultHidden: hidden('lunaBotRaffleResultBox'),
      raffleSendDisabled: el('lunaBotRaffleSendBtn').disabled === true,
      shieldText: el('lunaBotShieldCount').textContent,
      shieldVal: app.memoShield,
      keeps: app.memoKeeps.length,
      keepList: el('lunaBotKeepList').innerHTML,
      keepEmptyShown: !hidden('lunaBotKeepEmpty'),
      invokes: invokes().length,
      defaults: LUNA_BOT_ROULETTE_DEFAULTS
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 룰렛 ─────────────────────────────────────────────────────────────
    "룰렛: 돌리면 결과만 크게 보여 주고 자동으로 보내지 않으며, '채팅으로 보내기'로 custom 전송·미리보기 존중": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotNicknameInput').value = '달빛';
    app.rng = function () { return 0; };
    var r1 = app.spinLunaBotRoulette();
    var afterSpin = {
      ok: r1.ok, item: r1.item, message: r1.message,
      invokes: invokes().length,
      boxShown: !hidden('lunaBotRouletteResultBox'),
      big: el('lunaBotRouletteResult').textContent,
      sub: el('lunaBotRouletteResultSub').textContent,
      sendDisabled: el('lunaBotRouletteSendBtn').disabled === true,
      toast: lastToast()
    };
    echoInvoke();
    var s1 = await app.sendLunaBotRoulette();
    var afterSend = {
      ok: s1 && s1.ok, body: lastInvoke().body, title: el('lunaBotResultTitle').textContent,
      text: el('lunaBotResultText').textContent, meta: el('lunaBotResultMeta').textContent
    };
    app.rng = function () { return 0.999; };
    var r2 = app.spinLunaBotRoulette();
    el('lunaBotNicknameInput').value = '';
    app.rng = function () { return 0.5; };
    var r3 = app.spinLunaBotRoulette();
    app.setLunaBotPreviewMode(true);
    app.rng = function () { return 0; };
    var r4 = app.spinLunaBotRoulette();
    var p1 = await app.sendLunaBotRoulette();
    var afterPreview = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, ok: p1 && p1.ok };
    app.setLunaBotPreviewMode(false);
    globalThis.__res = { afterSpin: afterSpin, afterSend: afterSend, r2: r2, r3: r3, r4: r4, afterPreview: afterPreview, invokes: invokes().length };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "룰렛 항목 편집: 빈 줄을 버리고 localStorage 에 저장·복원하며, 빈 목록은 거부하고 긴 항목은 200자 안으로 줄인다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotRouletteItems').value = '  노래 한 곡  \n\n칭찬 3가지\n   \n하트 폭탄\n';
    var saved = app.onLunaBotRouletteItemsChange();
    var stored = JSON.parse(_store[LUNA_BOT_ROULETTE_ITEMS_KEY]);
    var parsed = app.rouletteItems();
    // 빈 목록 → 거부 (전송 없음)
    el('lunaBotRouletteItems').value = '   \n\n ';
    app.onLunaBotRouletteItemsChange();
    var spinEmpty = app.spinLunaBotRoulette();
    var emptyToast = lastToast();
    var invokesAfterEmpty = invokes().length;
    var emptyBoxHidden = hidden('lunaBotRouletteResultBox');

    // 새 화면처럼 다시 열기 → 저장된 항목 복원
    reset();
    _store[LUNA_BOT_ROULETTE_ITEMS_KEY] = JSON.stringify(['A 항목', '  ', 'B 항목']);
    await staffReady('counselor', true);
    var restoredText = el('lunaBotRouletteItems').value;
    var restoredItems = app.rouletteItems();

    // 긴 항목 + 긴 닉네임 → UTF-16 200자 이하
    el('lunaBotRouletteItems').value = new Array(400).join('가');
    app.onLunaBotRouletteItemsChange();
    el('lunaBotNicknameInput').value = new Array(40).join('길');
    app.rng = function () { return 0; };
    var spinLong = app.spinLunaBotRoulette();

    // 빈 배열 저장값 → 기본 5개
    reset();
    _store[LUNA_BOT_ROULETTE_ITEMS_KEY] = '[]';
    await staffReady('counselor', true);
    var emptyStoredItems = app.rouletteItems();

    // 깨진 JSON → 기본 5개
    reset();
    _store[LUNA_BOT_ROULETTE_ITEMS_KEY] = '{broken';
    await staffReady('counselor', true);
    var brokenItems = app.rouletteItems();

    globalThis.__res = {
      saved: saved, stored: stored, parsed: parsed,
      spinEmpty: spinEmpty, emptyToast: emptyToast, invokesAfterEmpty: invokesAfterEmpty, emptyBoxHidden: emptyBoxHidden,
      restoredText: restoredText, restoredItems: restoredItems,
      spinLong: spinLong, emptyStoredItems: emptyStoredItems, brokenItems: brokenItems,
      defaults: LUNA_BOT_ROULETTE_DEFAULTS
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 랜덤 추첨 ─────────────────────────────────────────────────────────
    "추첨: 줄바꿈·쉼표·빈 줄·중복을 정리해 인원 수를 보여 주고, 1명을 뽑아 발표 문구를 보낸다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotRaffleEntries').value = '달빛\n별빛, 햇살\n\n  달빛  \n별빛 ,\n 햇살,빈칸님 ';
    var cleaned = app.onLunaBotRaffleInput();
    var countAfterInput = el('lunaBotRaffleCount').textContent;
    var storedAfterInput = JSON.parse(_store[LUNA_BOT_RAFFLE_ENTRIES_KEY]);
    var textBeforeDraw = el('lunaBotRaffleEntries').value;
    app.rng = function () { return 0; };
    var d1 = app.drawLunaBotRaffle();
    var afterDraw = {
      ok: d1.ok, winner: d1.winner, message: d1.message, removed: d1.removed, remaining: d1.remaining,
      invokes: invokes().length,
      boxShown: !hidden('lunaBotRaffleResultBox'),
      big: el('lunaBotRaffleResult').textContent,
      sub: el('lunaBotRaffleResultSub').textContent,
      sendDisabled: el('lunaBotRaffleSendBtn').disabled === true,
      textarea: el('lunaBotRaffleEntries').value,
      count: el('lunaBotRaffleCount').textContent,
      stored: JSON.parse(_store[LUNA_BOT_RAFFLE_ENTRIES_KEY])
    };
    echoInvoke();
    var s1 = await app.sendLunaBotRaffle();
    var afterSend = { ok: s1 && s1.ok, body: lastInvoke().body, title: el('lunaBotResultTitle').textContent };
    // 빈 목록 → 거부
    el('lunaBotRaffleEntries').value = ' , \n ';
    app.onLunaBotRaffleInput();
    var dEmpty = app.drawLunaBotRaffle();
    var emptyCount = el('lunaBotRaffleCount').textContent;
    var emptyToast = lastToast();
    // '님'으로 끝나는 이름
    el('lunaBotRaffleEntries').value = '달빛님';
    app.onLunaBotRaffleInput();
    app.rng = function () { return 0; };
    var dNim = app.drawLunaBotRaffle();
    var nimBig = el('lunaBotRaffleResult').textContent;
    // 긴 참여자 이름 → 200자 이하
    el('lunaBotRaffleEntries').value = new Array(320).join('나');
    app.onLunaBotRaffleInput();
    var dLong = app.drawLunaBotRaffle();
    // 미리보기
    app.setLunaBotPreviewMode(true);
    el('lunaBotRaffleEntries').value = '달빛, 별빛';
    app.onLunaBotRaffleInput();
    var dPv = app.drawLunaBotRaffle();
    var pv = await app.sendLunaBotRaffle();
    var afterPreview = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, ok: pv && pv.ok };
    app.setLunaBotPreviewMode(false);
    globalThis.__res = {
      cleaned: cleaned, countAfterInput: countAfterInput, storedAfterInput: storedAfterInput, textBeforeDraw: textBeforeDraw,
      afterDraw: afterDraw, afterSend: afterSend, dEmpty: dEmpty, emptyCount: emptyCount, emptyToast: emptyToast,
      dNim: dNim, nimBig: nimBig, dLong: dLong, dPv: dPv, afterPreview: afterPreview, invokes: invokes().length
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "추첨: '당첨자 목록에서 빼기'를 켜면 뽑힌 사람이 목록에서 빠져 다음 추첨에서 다시 뽑히지 않는다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotRaffleEntries').value = '달빛\n별빛\n햇살';
    app.onLunaBotRaffleInput();
    el('lunaBotRaffleRemoveWinner').checked = true;
    app.rng = function () { return 0; };
    var d1 = app.drawLunaBotRaffle();
    var after1 = { winner: d1.winner, removed: d1.removed, remaining: d1.remaining, textarea: el('lunaBotRaffleEntries').value, count: el('lunaBotRaffleCount').textContent, stored: JSON.parse(_store[LUNA_BOT_RAFFLE_ENTRIES_KEY]) };
    app.rng = function () { return 0; };
    var d2 = app.drawLunaBotRaffle();
    var after2 = { winner: d2.winner, textarea: el('lunaBotRaffleEntries').value, count: el('lunaBotRaffleCount').textContent };
    app.rng = function () { return 0.99; };
    var d3 = app.drawLunaBotRaffle();
    var after3 = { winner: d3.winner, textarea: el('lunaBotRaffleEntries').value, count: el('lunaBotRaffleCount').textContent };
    // 다 뽑은 뒤에는 빈 목록 (거부)
    var d4 = app.drawLunaBotRaffle();
    var after4 = { ok: d4.ok, reason: d4.reason };
    // 새로 열어도 뺀 목록이 유지된다
    reset();
    _store[LUNA_BOT_RAFFLE_ENTRIES_KEY] = JSON.stringify(['별빛', '햇살']);
    await staffReady('counselor', true);
    var restored = { textarea: el('lunaBotRaffleEntries').value, count: el('lunaBotRaffleCount').textContent, entries: app.raffleEntries() };
    globalThis.__res = { after1: after1, after2: after2, after3: after3, after4: after4, restored: restored };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 킵 · 실드 메모장 ────────────────────────────────────────────────
    "실드: +1·+10·-1·초기화가 0 아래로 내려가지 않고 저장되며, '현재 실드: N개입니다 :)' 로 알린다(미리보기 존중)": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    var s0 = el('lunaBotShieldCount').textContent;
    app.adjustLunaBotShield(1);
    app.adjustLunaBotShield(10);
    app.adjustLunaBotShield(1);
    var s12 = el('lunaBotShieldCount').textContent;
    var stored12 = JSON.parse(_store[LUNA_BOT_MEMO_KEY]);
    app.adjustLunaBotShield(-1);
    var s11 = el('lunaBotShieldCount').textContent;
    app.adjustLunaBotShield(-100);
    var sFloor = el('lunaBotShieldCount').textContent;
    var floorVal = app.memoShield;
    app.adjustLunaBotShield(12);
    echoInvoke();
    var send1 = await app.sendLunaBotShield();
    var afterSend = { ok: send1 && send1.ok, body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, text: el('lunaBotResultText').textContent };
    app.setLunaBotPreviewMode(true);
    var sendPv = await app.sendLunaBotShield();
    var afterPv = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, ok: sendPv && sendPv.ok };
    app.setLunaBotPreviewMode(false);
    var resetRes = app.resetLunaBotShield();
    var afterReset = { text: el('lunaBotShieldCount').textContent, val: app.memoShield, stored: JSON.parse(_store[LUNA_BOT_MEMO_KEY]).shield, toast: lastToast(), ok: resetRes.ok };
    globalThis.__res = { s0: s0, s12: s12, stored12: stored12, s11: s11, sFloor: sFloor, floorVal: floorVal, afterSend: afterSend, afterPv: afterPv, afterReset: afterReset, invokes: invokes().length };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "킵: 닉네임·내용을 추가하면 목록에 뜨고, 완료(삭제)·채팅 알리기가 되며 HTML 은 이스케이프된다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    var invalid1 = app.addLunaBotKeep();
    el('lunaBotKeepNicknameInput').value = '달빛';
    var invalid2 = app.addLunaBotKeep();
    el('lunaBotKeepNicknameInput').value = '  달빛  ';
    el('lunaBotKeepContentInput').value = '  노래 1곡 킵  ';
    var add1 = app.addLunaBotKeep();
    var afterAdd = {
      ok: add1.ok, keep: add1.keep, count: add1.count,
      nickCleared: el('lunaBotKeepNicknameInput').value === '', contentCleared: el('lunaBotKeepContentInput').value === '',
      listHtml: el('lunaBotKeepList').innerHTML,
      emptyHidden: hidden('lunaBotKeepEmpty'),
      stored: JSON.parse(_store[LUNA_BOT_MEMO_KEY])
    };
    el('lunaBotKeepNicknameInput').value = '별빛 <b>';
    el('lunaBotKeepContentInput').value = '<img src=x onerror=alert(1)>';
    var add2 = app.addLunaBotKeep();
    var xssHtml = el('lunaBotKeepList').innerHTML;
    echoInvoke();
    var k1 = app.memoKeeps[0];
    var send1 = await app.sendLunaBotKeep(k1.id);
    var afterSend = { ok: send1 && send1.ok, body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, text: el('lunaBotResultText').textContent };
    app.setLunaBotPreviewMode(true);
    var sendPv = await app.sendLunaBotKeep(k1.id);
    var afterPv = { body: lastInvoke().body, title: el('lunaBotResultTitle').textContent, ok: sendPv && sendPv.ok };
    app.setLunaBotPreviewMode(false);
    var done1 = app.completeLunaBotKeep(k1.id);
    var afterDone = { ok: done1.ok, count: done1.count, keeps: app.memoKeeps.length, storedKeeps: JSON.parse(_store[LUNA_BOT_MEMO_KEY]).keeps.length, listHtml: el('lunaBotKeepList').innerHTML, toast: lastToast() };
    var doneAgain = app.completeLunaBotKeep(k1.id);
    var sendMissing = await app.sendLunaBotKeep(k1.id);
    var k2 = app.memoKeeps[0];
    app.completeLunaBotKeep(k2.id);
    var afterEmpty = { keeps: app.memoKeeps.length, emptyShown: !hidden('lunaBotKeepEmpty'), listHtml: el('lunaBotKeepList').innerHTML, stored: JSON.parse(_store[LUNA_BOT_MEMO_KEY]) };
    var longMsg = app.buildKeepMessage({ nickname: new Array(40).join('길'), content: new Array(200).join('내') });
    var specialMsg = app.buildKeepMessage({ nickname: '달빛님', content: '노래 1곡 킵' });
    globalThis.__res = {
      invalid1: invalid1, invalid2: invalid2, afterAdd: afterAdd, add2: { ok: add2.ok, count: add2.count }, xssHtml: xssHtml,
      afterSend: afterSend, afterPv: afterPv, afterDone: afterDone, doneAgain: doneAgain, sendMissing: sendMissing, afterEmpty: afterEmpty,
      longMsg: longMsg, specialMsg: specialMsg, invokes: invokes().length
    };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    # ── 저장 · 권한 ──────────────────────────────────────────────────────
    "저장 복원: 새로 열면 룰렛 항목·참여자·실드·킵이 그대로 되살아나고, 이상한 저장값은 안전한 기본값으로 돌아간다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    await staffReady('counselor');
    el('lunaBotRouletteItems').value = '첫째\n둘째';
    app.onLunaBotRouletteItemsChange();
    el('lunaBotRaffleEntries').value = '달빛, 별빛';
    app.onLunaBotRaffleInput();
    app.adjustLunaBotShield(10);
    app.adjustLunaBotShield(2);
    el('lunaBotKeepNicknameInput').value = '달빛';
    el('lunaBotKeepContentInput').value = '노래 1곡 킵';
    app.addLunaBotKeep();
    var savedR = _store[LUNA_BOT_ROULETTE_ITEMS_KEY];
    var savedF = _store[LUNA_BOT_RAFFLE_ENTRIES_KEY];
    var savedM = _store[LUNA_BOT_MEMO_KEY];
    reset();
    _store[LUNA_BOT_ROULETTE_ITEMS_KEY] = savedR;
    _store[LUNA_BOT_RAFFLE_ENTRIES_KEY] = savedF;
    _store[LUNA_BOT_MEMO_KEY] = savedM;
    await staffReady('counselor', true);
    var restored = {
      roulette: app.rouletteItems(), rouletteText: el('lunaBotRouletteItems').value,
      raffle: app.raffleEntries(), count: el('lunaBotRaffleCount').textContent,
      shield: el('lunaBotShieldCount').textContent, keeps: app.memoKeeps.length,
      listHtml: el('lunaBotKeepList').innerHTML, emptyHidden: hidden('lunaBotKeepEmpty')
    };
    // 이상한 저장값 → 안전한 기본값
    reset();
    _store[LUNA_BOT_ROULETTE_ITEMS_KEY] = JSON.stringify('문자열');
    _store[LUNA_BOT_RAFFLE_ENTRIES_KEY] = '{broken';
    _store[LUNA_BOT_MEMO_KEY] = JSON.stringify({ shield: -7, keeps: 'nope' });
    await staffReady('counselor', true);
    var weird = {
      roulette: app.rouletteItems(), raffle: app.raffleEntries(), count: el('lunaBotRaffleCount').textContent,
      shield: el('lunaBotShieldCount').textContent, keeps: app.memoKeeps.length, emptyShown: !hidden('lunaBotKeepEmpty')
    };
    // 킵 항목 정리: 빈 항목은 버리고 id 는 안전한 문자만 남긴다
    reset();
    _store[LUNA_BOT_MEMO_KEY] = JSON.stringify({ shield: 'abc', keeps: [null, { nickname: '', content: '' }, { id: 'bad id!', nickname: '달빛', content: '노래 1곡' }] });
    await staffReady('counselor', true);
    var sanitized = { shield: app.memoShield, keeps: app.memoKeeps };
    globalThis.__res = { restored: restored, weird: weird, sanitized: sanitized, defaults: LUNA_BOT_ROULETTE_DEFAULTS };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
""",

    "권한과 미리보기: 정식 회원(내담자 포함)만 쓸 수 있고, 결과 없이 보내면 거부하며, 미리보기면 dryRun 만 나간다": r"""
reset();
globalThis.__done = false;
(async function () {
  try {
    // 상담사: 결과 없이 보내기 거부 (전송 0)
    await staffReady('counselor');
    var nr1 = await app.sendLunaBotRoulette();
    var nr2 = await app.sendLunaBotRaffle();
    var nrToast = lastToast();
    var invokesAfterNoResult = invokes().length;

    // 로그인 전(role ''): 비회원 — 전부 member_only, 서버 호출 없음
    reset();
    app.role = '';
    var c1 = app.spinLunaBotRoulette();
    var c2 = app.drawLunaBotRaffle();
    var c3 = app.adjustLunaBotShield(1);
    var c4 = app.resetLunaBotShield();
    var c5 = app.addLunaBotKeep();
    var c6 = app.completeLunaBotKeep('k1');
    var c7 = await app.sendLunaBotRoulette();
    var c8 = await app.sendLunaBotRaffle();
    var c9 = await app.sendLunaBotShield();
    var c10 = await app.sendLunaBotKeep('k1');
    var clientRes = { c1: c1.reason, c2: c2.reason, c3: c3.reason, c4: c4.reason, c5: c5.reason, c6: c6.reason, c7: c7.reason, c8: c8.reason, c9: c9.reason, c10: c10.reason, invokes: invokes().length };

    // 내담자(client): 아르카나 라이브 정식 회원이므로 도구를 쓸 수 있다 (서버 전송 dryRun 미리보기)
    reset();
    app.role = 'client';
    el('lunaBotRouletteItems').value = '노래';
    app.rng = function () { return 0; };
    var d1 = app.spinLunaBotRoulette();
    el('lunaBotRaffleEntries').value = '달빛, 별빛';
    app.onLunaBotRaffleInput();
    var d2 = app.drawLunaBotRaffle();
    var d3 = app.adjustLunaBotShield(1);
    el('lunaBotKeepNicknameInput').value = '달빛';
    el('lunaBotKeepContentInput').value = '노래 1곡';
    var d4 = app.addLunaBotKeep();
    echoInvoke();
    app.setLunaBotPreviewMode(true);
    var d5 = await app.sendLunaBotRoulette();
    var d6 = await app.sendLunaBotRaffle();
    var d7 = await app.sendLunaBotShield();
    var d8 = await app.sendLunaBotKeep(app.memoKeeps[0].id);
    var clientAllowed = { role: app.role, d1: d1.ok, d2: d2.ok, d3: d3.ok, d4: d4.ok, d5: d5 && d5.ok, d6: d6 && d6.ok, d7: d7 && d7.ok, d8: d8 && d8.ok, invokes: invokes().length };

    // 관리자(admin): 사용 가능
    reset();
    await staffReady('admin');
    el('lunaBotRouletteItems').value = '노래';
    el('lunaBotRaffleEntries').value = '달빛, 별빛';
    app.onLunaBotRaffleInput();
    app.rng = function () { return 0; };
    var aR = app.spinLunaBotRoulette();
    var aF = app.drawLunaBotRaffle();
    var aS = app.adjustLunaBotShield(1);
    el('lunaBotKeepNicknameInput').value = '달빛';
    el('lunaBotKeepContentInput').value = '노래 1곡';
    var aK = app.addLunaBotKeep();
    echoInvoke();
    app.setLunaBotPreviewMode(true);
    var pR = await app.sendLunaBotRoulette();
    var pF = await app.sendLunaBotRaffle();
    var pS = await app.sendLunaBotShield();
    var pK = await app.sendLunaBotKeep(app.memoKeeps[0].id);
    var pvBodies = invokes().map(function (c) { return c.body; });
    var pvTitles = [el('lunaBotResultTitle').textContent];
    app.setLunaBotPreviewMode(false);
    var adminRes = { role: app.role, aR: aR.ok, aF: aF.ok, aS: aS.ok, aK: aK.ok, pR: pR && pR.ok, pF: pF && pF.ok, pS: pS && pS.ok, pK: pK && pK.ok, pvBodies: pvBodies, pvTitles: pvTitles };

    globalThis.__res = { nr1: nr1, nr2: nr2, nrToast: nrToast, invokesAfterNoResult: invokesAfterNoResult, clientRes: clientRes, clientAllowed: clientAllowed, adminRes: adminRes };
  } catch (e) { globalThis.__res = { error: String(e) }; }
  globalThis.__done = true;
})();
"""
}


res = {}
for name, code in SCENARIOS.items():
    res[name] = run(ctx, code)

checks = []


def add(name, ok, detail=None):
    checks.append((name, bool(ok), detail))


# ── 정적 구조 ────────────────────────────────────────────────────────────
st = res["정적: 사용법 안내·놀이 도구 3종 카드가 구조와 문구를 갖추고 있다"]
add("📖 사용법 안내는 <details class='card'> 접힌 카드로, 연동 상태 카드 바로 아래·#lunaBotControls 앞·#botView 안에 있다(미연동·연동 모두 보임)",
    st and st["guideIsDetailsCard"] and st["guideAfterStatusBeforeControls"] and st["guideInBotView"] and st["guideOutsideControls"] and st["guideCollapsedByDefault"], st)
add("사용법 안내 제목은 '📖 사용법 안내'이고 순서 있는 4단계(<li> 4개)로 짧은 한국어 안내와 핵심 문구(연동·다른 DJ분·실제 보내기·미리보기·자동 멘트·놀이 도구·2단계 지원 예정)가 들어 있다",
    st and st["guideSummary"] and st["guideListCount"] == 4 and st["guideOrdered"] and st["guideTexts"], st)
add("🎰 간단 룰렛·🎯 랜덤 추첨·📒 킵·실드 메모장 카드가 리모컨(#lunaBotControls) 안에 이 순서대로 있고 직접 멘트·타로 전용 섹션보다 앞에 있다",
    st and st["rouletteInControls"] and st["raffleInControls"] and st["memoInControls"] and st["cardOrder"], st)
add("룰렛 카드: 제목 '🎰 간단 룰렛', 기본 5개 항목(노래 한 소절·칭찬 3종·하트 리액션·타로 1장 서비스·다음 기회에!) textarea, '🎰 룰렛 돌리기' 버튼, 숨긴 결과 상자, 기본 비활성 '채팅으로 보내기' 버튼, 자동 전송 안 함 안내가 있다",
    st and st["rouletteTitle"] and st["rouletteDefaults"] == ["노래 한 소절", "칭찬 3종", "하트 리액션", "타로 1장 서비스", "다음 기회에!"]
    and st["rouletteSavedNote"] and st["rouletteOninput"] and st["rouletteSpinBtn"] and st["rouletteResultHidden"]
    and st["rouletteSendBtn"] and st["rouletteNoAutoSendNote"], st)
add("추첨 카드: 제목 '🎯 랜덤 추첨', 참여자 textarea·'참여자 0명' 표시, '🎯 1명 뽑기' 버튼, 기본 체크 안 된 '당첨자 목록에서 빼기' 체크박스, 숨긴 결과 상자, 기본 비활성 '당첨 발표 보내기' 버튼이 있다",
    st and st["raffleTitle"] and st["raffleTextarea"] and st["raffleCountDefault"] and st["raffleDrawBtn"]
    and st["raffleRemoveBoxUnchecked"] and st["raffleResultHidden"] and st["raffleSendBtn"], st)
add("메모장 카드: 제목 '📒 킵 · 실드 메모장', 실드 큰 숫자(기본 0)·+1/+10/-1/초기화 버튼·'실드 수 채팅 알리기' 버튼, 킵 닉네임·내용 입력칸·'추가' 버튼·목록·빈 안내 말이 있고 목록 항목에 '완료(삭제)'·'채팅 알리기' 버튼이 렌더링된다",
    st and st["memoTitle"] and st["shieldDefault"] and st["shieldButtons"] and st["shieldSendBtn"]
    and st["keepInputs"] and st["keepAddBtn"] and st["keepList"] and st["keepRowButtonsInJs"], st)
add("기존 원칙 유지: 토큰 표를 직접 읽지 않고 스푼 공식·제휴 같은 표현을 쓰지 않는다",
    st and st["noDirectToken"] and st["noOfficialClaim"], st)

# ── 화면 표시 ────────────────────────────────────────────────────────────
sc = res["화면: 사용법 안내는 미연동·연동 상태 모두에서 보이고, 놀이 도구 3종은 연동 후 리모컨 안에서 보인다"]
nn, cn = (sc or {}).get("none") or {}, (sc or {}).get("conn") or {}
add("미연동 상태에서도 리모컨 화면(#botView)과 📖 사용법 안내는 보이고 리모컨(#lunaBotControls, 놀이 도구 3종 포함)은 숨겨져 있다",
    sc and nn.get("status") == "none" and nn.get("botHidden") is False and nn.get("guideHidden") is False
    and nn.get("controlsHidden") is True, nn)
add("연동 상태에서는 사용법 안내와 함께 놀이 도구 3종 카드도 모두 보인다",
    sc and cn.get("status") == "connected" and cn.get("guideHidden") is False and cn.get("controlsHidden") is False
    and cn.get("rouletteHidden") is False and cn.get("raffleHidden") is False and cn.get("memoHidden") is False, cn)

# ── 기본값 ───────────────────────────────────────────────────────────────
df = res["기본값: 룰렛 항목 5개·참여자 0명·실드 0·킵 없음으로 시작하고 아무것도 보내지 않는다"]
add("처음 열면 룰렛은 기본 5개, 추첨은 참여자 0명·'당첨자 목록에서 빼기' 꺼짐, 실드 0, 킵 없음(빈 안내 표시)이고 아무것도 전송되지 않는다",
    df and df.get("roulette") == ["노래 한 소절", "칭찬 3종", "하트 리액션", "타로 1장 서비스", "다음 기회에!"]
    and df.get("rouletteText") == "\n".join(df.get("defaults") or [])
    and df.get("rouletteResultHidden") and df.get("rouletteSendDisabled")
    and df.get("raffle") == [] and df.get("raffleText") == "" and df.get("raffleCount") == "참여자 0명"
    and df.get("removeChecked") is False and df.get("raffleResultHidden") and df.get("raffleSendDisabled")
    and df.get("shieldText") == "0" and df.get("shieldVal") == 0 and df.get("keeps") == 0
    and df.get("keepList") == "" and df.get("keepEmptyShown") and df.get("invokes") == 0, df)

# ── 룰렛 ─────────────────────────────────────────────────────────────────
rl = res["룰렛: 돌리면 결과만 크게 보여 주고 자동으로 보내지 않으며, '채팅으로 보내기'로 custom 전송·미리보기 존중"]
as_ = (rl or {}).get("afterSpin") or {}
ad = (rl or {}).get("afterSend") or {}
ap = (rl or {}).get("afterPreview") or {}
add("'🎰 룰렛 돌리기'는 닉네임 '달빛'으로 '🎰 룰렛 결과! 달빛님 → [노래 한 소절] 축하해요 :)' 를 만들고 결과를 크게 보여 주며, 이때 서버로 보내지 않는다(자동 전송 없음)",
    rl and as_.get("ok") and as_.get("item") == "노래 한 소절"
    and as_.get("message") == "🎰 룰렛 결과! 달빛님 → [노래 한 소절] 축하해요 :)"
    and as_.get("invokes") == 0 and as_.get("boxShown") and as_.get("big") == "[노래 한 소절]"
    and as_.get("sub") == "달빛님 → 노래 한 소절" and as_.get("sendDisabled") is False
    and "룰렛이 멈췄어요" in as_.get("toast", ""), as_)
add("'채팅으로 보내기'를 누르면 {kind:'custom', message} 하나만 보내고 결과 영역 제목은 '✅ 전송 완료 · 🎰 간단 룰렛'이다",
    rl and ad.get("ok") and ad.get("body") == {"kind": "custom", "message": "🎰 룰렛 결과! 달빛님 → [노래 한 소절] 축하해요 :)"}
    and ad.get("title") == "✅ 전송 완료 · 🎰 간단 룰렛" and ad.get("text") == "🎰 룰렛 결과! 달빛님 → [노래 한 소절] 축하해요 :)", ad)
add("rng 0.999 면 마지막 항목 '다음 기회에!', 닉네임이 비면 '🎰 룰렛 결과! [하트 리액션] 축하해요 :)' 처럼 닉네임 없이도 자연스럽다",
    rl and (rl.get("r2") or {}).get("item") == "다음 기회에!" and (rl.get("r2") or {}).get("message") == "🎰 룰렛 결과! 달빛님 → [다음 기회에!] 축하해요 :)"
    and (rl.get("r3") or {}).get("item") == "하트 리액션" and (rl.get("r3") or {}).get("message") == "🎰 룰렛 결과! [하트 리액션] 축하해요 :)", rl)
add("미리보기 모드에서는 dryRun:true 로만 보내고 결과 제목은 '👁 미리보기 · 🎰 간단 룰렛'이며 모든 문구에 '아르카나' 홍보 문구가 없다(총 전송 2회)",
    rl and ap.get("body") == {"kind": "custom", "message": "🎰 룰렛 결과! [노래 한 소절] 축하해요 :)", "dryRun": True}
    and ap.get("title") == "👁 미리보기 · 🎰 간단 룰렛" and ap.get("ok") is True and rl.get("invokes") == 2
    and "아르카나" not in (as_.get("message") or "") and "아르카나" not in (rl.get("r2") or {}).get("message", ""), ap)

rle = res["룰렛 항목 편집: 빈 줄을 버리고 localStorage 에 저장·복원하며, 빈 목록은 거부하고 긴 항목은 200자 안으로 줄인다"]
add("항목 편집은 빈 줄·앞뒤 공백을 정리해 localStorage(arcana.lunabot.roulette.items.v1)에 저장하고, 새로 열면 저장값을 되살린다",
    rle and rle.get("parsed") == ["노래 한 곡", "칭찬 3가지", "하트 폭탄"]
    and rle.get("stored") == ["노래 한 곡", "칭찬 3가지", "하트 폭탄"]
    and rle.get("restoredItems") == ["A 항목", "B 항목"] and rle.get("restoredText") == "A 항목\nB 항목", rle)
add("빈 목록이면 돌리기를 거부하고(no_items, 전송 0, 결과 상자 숨김) '한 줄에 하나씩 적어 주세요' 안내를 띄운다",
    rle and (rle.get("spinEmpty") or {}).get("ok") is False and (rle.get("spinEmpty") or {}).get("reason") == "no_items"
    and rle.get("invokesAfterEmpty") == 0 and rle.get("emptyBoxHidden") is True and "한 줄에 하나씩" in rle.get("emptyToast", ""), rle)
add("긴 항목(399자)·긴 닉네임(39자)도 UTF-16 200자 이하로 줄여 보내고, 빈 배열·깨진 저장값은 기본 5개로 돌아간다",
    rle and (rle.get("spinLong") or {}).get("ok") and 0 < len((rle.get("spinLong") or {}).get("message", "")) <= 200
    and (rle.get("spinLong") or {}).get("message", "").startswith("🎰 룰렛 결과! ") and (rle.get("spinLong") or {}).get("message", "").endswith(" 축하해요 :)")
    and "…" in (rle.get("spinLong") or {}).get("message", "")
    and rle.get("emptyStoredItems") == rle.get("defaults") and rle.get("brokenItems") == rle.get("defaults"), rle)

# ── 추첨 ─────────────────────────────────────────────────────────────────
rf = res["추첨: 줄바꿈·쉼표·빈 줄·중복을 정리해 인원 수를 보여 주고, 1명을 뽑아 발표 문구를 보낸다"]
addw = (rf or {}).get("afterDraw") or {}
afs = (rf or {}).get("afterSend") or {}
apv = (rf or {}).get("afterPreview") or {}
add("'달빛\\n별빛, 햇살\\n\\n  달빛  \\n별빛 ,\\n 햇살,빈칸님 ' 는 ['달빛','별빛','햇살','빈칸님'] 4명으로 정리되고 '참여자 4명'을 보여 주며 localStorage 에 저장된다",
    rf and rf.get("cleaned") == ["달빛", "별빛", "햇살", "빈칸님"] and rf.get("countAfterInput") == "참여자 4명"
    and rf.get("storedAfterInput") == ["달빛", "별빛", "햇살", "빈칸님"], rf)
add("'🎯 1명 뽑기'는 '🎯 추첨 결과! 오늘의 당첨자는 달빛님이에요! 축하드려요 :)' 를 만들고 결과를 크게 보여 주며 자동 전송하지 않는다. 뽑을 때 목록이 줄바꿈으로 정리된다",
    rf and addw.get("ok") and addw.get("winner") == "달빛" and addw.get("removed") is False and addw.get("remaining") == 4
    and addw.get("message") == "🎯 추첨 결과! 오늘의 당첨자는 달빛님이에요! 축하드려요 :)"
    and addw.get("invokes") == 0 and addw.get("boxShown") and addw.get("big") == "달빛님" and addw.get("sub") == "참여자 4명 중 1명"
    and addw.get("sendDisabled") is False and addw.get("textarea") == "달빛\n별빛\n햇살\n빈칸님"
    and addw.get("count") == "참여자 4명" and addw.get("stored") == ["달빛", "별빛", "햇살", "빈칸님"], addw)
add("'당첨 발표 보내기'는 {kind:'custom', message} 로 보내고 제목은 '✅ 전송 완료 · 🎯 랜덤 추첨'이며, 미리보기면 dryRun:true 와 '👁 미리보기 · 🎯 랜덤 추첨'",
    rf and afs.get("ok") and afs.get("body") == {"kind": "custom", "message": "🎯 추첨 결과! 오늘의 당첨자는 달빛님이에요! 축하드려요 :)"}
    and afs.get("title") == "✅ 전송 완료 · 🎯 랜덤 추첨"
    and apv.get("body", {}).get("dryRun") is True and apv.get("body", {}).get("kind") == "custom"
    and apv.get("title") == "👁 미리보기 · 🎯 랜덤 추첨" and apv.get("ok") is True and rf.get("invokes") == 2, (afs, apv))
add("빈 목록이면 뽑기를 거부하고(no_entries, '참여자 0명'), '님'으로 끝나는 이름은 '님님'이 되지 않으며, 319자 이름도 200자 이하로 줄인다",
    rf and (rf.get("dEmpty") or {}).get("ok") is False and (rf.get("dEmpty") or {}).get("reason") == "no_entries"
    and rf.get("emptyCount") == "참여자 0명" and "먼저 적어 주세요" in rf.get("emptyToast", "")
    and (rf.get("dNim") or {}).get("message") == "🎯 추첨 결과! 오늘의 당첨자는 달빛님이에요! 축하드려요 :)" and rf.get("nimBig") == "달빛님"
    and 0 < len((rf.get("dLong") or {}).get("message", "")) <= 200 and (rf.get("dLong") or {}).get("message", "").endswith(" 축하드려요 :)")
    and "…" in (rf.get("dLong") or {}).get("message", ""), rf)

rf2 = res["추첨: '당첨자 목록에서 빼기'를 켜면 뽑힌 사람이 목록에서 빠져 다음 추첨에서 다시 뽑히지 않는다"]
a1, a2, a3 = (rf2 or {}).get("after1") or {}, (rf2 or {}).get("after2") or {}, (rf2 or {}).get("after3") or {}
add("'당첨자 목록에서 빼기'를 켜고 뽑으면 당첨자 '달빛'이 목록·저장값에서 빠지고 인원 수가 4→…아니라 3명에서 2명으로 줄어든다",
    rf2 and a1.get("winner") == "달빛" and a1.get("removed") is True and a1.get("remaining") == 2
    and a1.get("textarea") == "별빛\n햇살" and a1.get("count") == "참여자 2명" and a1.get("stored") == ["별빛", "햇살"], a1)
add("다음 추첨들은 남은 사람(별빛 → 햇살)만 뽑고, 다 뽑은 뒤에는 빈 목록으로 거부하며, 새로 열어도 뺀 목록이 유지된다",
    rf2 and a2.get("winner") == "별빛" and a2.get("textarea") == "햇살" and a2.get("count") == "참여자 1명"
    and a3.get("winner") == "햇살" and a3.get("textarea") == "" and a3.get("count") == "참여자 0명"
    and (rf2.get("after4") or {}).get("ok") is False and (rf2.get("after4") or {}).get("reason") == "no_entries"
    and (rf2.get("restored") or {}).get("textarea") == "별빛\n햇살" and (rf2.get("restored") or {}).get("count") == "참여자 2명", rf2)

# ── 실드 ─────────────────────────────────────────────────────────────────
sd = res["실드: +1·+10·-1·초기화가 0 아래로 내려가지 않고 저장되며, '현재 실드: N개입니다 :)' 로 알린다(미리보기 존중)"]
sd_send, sd_pv, sd_reset = (sd or {}).get("afterSend") or {}, (sd or {}).get("afterPv") or {}, (sd or {}).get("afterReset") or {}
add("실드 카운터는 0에서 +1·+10·+1 → 12, -1 → 11, -100 → 0(음수 없음)으로 움직이고 매번 저장된다",
    sd and sd.get("s0") == "0" and sd.get("s12") == "12" and (sd.get("stored12") or {}).get("shield") == 12
    and sd.get("s11") == "11" and sd.get("sFloor") == "0" and sd.get("floorVal") == 0, sd)
add("'실드 수 채팅 알리기'는 '현재 실드: 12개입니다 :)' 를 {kind:'custom', message} 로 보내고 제목은 '✅ 전송 완료 · 🛡️ 실드 수 알림', 미리보기면 dryRun:true",
    sd and sd_send.get("ok") and sd_send.get("body") == {"kind": "custom", "message": "현재 실드: 12개입니다 :)"}
    and sd_send.get("title") == "✅ 전송 완료 · 🛡️ 실드 수 알림" and sd_send.get("text") == "현재 실드: 12개입니다 :)"
    and sd_pv.get("body") == {"kind": "custom", "message": "현재 실드: 12개입니다 :)", "dryRun": True}
    and sd_pv.get("title") == "👁 미리보기 · 🛡️ 실드 수 알림" and sd.get("invokes") == 2, (sd_send, sd_pv))
add("'초기화'는 실드를 0으로 되돌려 저장하고 '실드 수를 0으로 초기화했어요' 안내를 띄운다",
    sd and sd_reset.get("text") == "0" and sd_reset.get("val") == 0 and sd_reset.get("stored") == 0
    and sd_reset.get("ok") is True and "초기화" in sd_reset.get("toast", ""), sd_reset)

# ── 킵 ───────────────────────────────────────────────────────────────────
kp = res["킵: 닉네임·내용을 추가하면 목록에 뜨고, 완료(삭제)·채팅 알리기가 되며 HTML 은 이스케이프된다"]
ka = (kp or {}).get("afterAdd") or {}
ks, kp_, kd = (kp or {}).get("afterSend") or {}, (kp or {}).get("afterPv") or {}, (kp or {}).get("afterDone") or {}
add("닉네임·내용 중 비면 추가를 거부하고, '  달빛  '·'  노래 1곡 킵  ' 은 앞뒤 공백을 정리해 추가·저장하며 입력칸을 비우고 '완료(삭제)'·'채팅 알리기' 버튼이 있는 목록을 그린다",
    kp and (kp.get("invalid1") or {}).get("reason") == "invalid_keep" and (kp.get("invalid2") or {}).get("reason") == "invalid_keep"
    and ka.get("ok") and (ka.get("keep") or {}).get("nickname") == "달빛" and (ka.get("keep") or {}).get("content") == "노래 1곡 킵"
    and ka.get("count") == 1 and ka.get("nickCleared") and ka.get("contentCleared") and ka.get("emptyHidden")
    and (ka.get("stored") or {}).get("keeps", [{}])[0].get("content") == "노래 1곡 킵"
    and "달빛" in ka.get("listHtml", "") and "노래 1곡 킵" in ka.get("listHtml", "")
    and "완료(삭제)" in ka.get("listHtml", "") and "채팅 알리기" in ka.get("listHtml", "")
    and "app.completeLunaBotKeep" in ka.get("listHtml", "") and "app.sendLunaBotKeep" in ka.get("listHtml", ""), ka)
add("닉네임·내용의 HTML(<b>, <img onerror>)은 이스케이프되어 목록에 그대로 들어가지 않는다",
    kp and "<img" not in (kp.get("xssHtml") or "") and "&lt;img src=x onerror=alert(1)&gt;" in (kp.get("xssHtml") or "")
    and "별빛 &lt;b&gt;" in (kp.get("xssHtml") or ""), (kp or {}).get("xssHtml"))
add("'채팅 알리기'는 '📒 킵 안내! 달빛님 — 노래 1곡 킵 · 잊지 않고 챙겨 드릴게요 :)' 를 custom 으로 보내고 제목은 '✅ 전송 완료 · 📒 킵 알림', 미리보기면 dryRun:true",
    kp and ks.get("ok") and ks.get("body") == {"kind": "custom", "message": "📒 킵 안내! 달빛님 — 노래 1곡 킵 · 잊지 않고 챙겨 드릴게요 :)"}
    and ks.get("title") == "✅ 전송 완료 · 📒 킵 알림"
    and kp_.get("body", {}).get("dryRun") is True and kp_.get("body", {}).get("kind") == "custom"
    and kp_.get("title") == "👁 미리보기 · 📒 킵 알림" and kp.get("invokes") == 2, (ks, kp_))
add("'완료(삭제)'는 항목을 목록·저장값에서 지우고, 이미 지운 항목은 다시 삭제·전송이 거부(not_found)되며, 다 지우면 빈 안내가 다시 보인다",
    kp and kd.get("ok") and kd.get("count") == 1 and kd.get("keeps") == 1 and kd.get("storedKeeps") == 1
    and "달빛" not in kd.get("listHtml", "") and "✅" in kd.get("toast", "")
    and (kp.get("doneAgain") or {}).get("ok") is False and (kp.get("doneAgain") or {}).get("reason") == "not_found"
    and (kp.get("sendMissing") or {}).get("ok") is False and (kp.get("sendMissing") or {}).get("reason") == "not_found"
    and (kp.get("afterEmpty") or {}).get("keeps") == 0 and (kp.get("afterEmpty") or {}).get("emptyShown") is True
    and (kp.get("afterEmpty") or {}).get("listHtml") == "", kp)
add("킵 알림 문구는 긴 내용도 UTF-16 200자 이하로 줄고, 닉네임이 '님'으로 끝나면 '님님'이 되지 않는다",
    kp and 0 < len(kp.get("longMsg", "")) <= 200 and "…" in kp.get("longMsg", "")
    and kp.get("specialMsg") == "📒 킵 안내! 달빛님 — 노래 1곡 킵 · 잊지 않고 챙겨 드릴게요 :)", kp)

# ── 저장 복원 ────────────────────────────────────────────────────────────
sv = res["저장 복원: 새로 열면 룰렛 항목·참여자·실드·킵이 그대로 되살아나고, 이상한 저장값은 안전한 기본값으로 돌아간다"]
rs, wd, sz = (sv or {}).get("restored") or {}, (sv or {}).get("weird") or {}, (sv or {}).get("sanitized") or {}
add("새로 열면 룰렛 항목(첫째·둘째)·참여자(달빛·별빛, 참여자 2명)·실드 12·킵 1개(목록 다시 그림)가 그대로 되살아난다",
    sv and rs.get("roulette") == ["첫째", "둘째"] and rs.get("rouletteText") == "첫째\n둘째"
    and rs.get("raffle") == ["달빛", "별빛"] and rs.get("count") == "참여자 2명"
    and rs.get("shield") == "12" and rs.get("keeps") == 1 and rs.get("emptyHidden") is True
    and "달빛" in rs.get("listHtml", "") and "노래 1곡 킵" in rs.get("listHtml", ""), rs)
add("이상한 저장값(문자열 룰렛·깨진 참여자 JSON·음수 실드·문자열 킵)은 안전한 기본값(기본 5개·참여자 0명·실드 0·킵 0)으로 돌아가고, 빈 킵·위험한 id 는 걸러 정리한다",
    sv and wd.get("roulette") == sv.get("defaults") and wd.get("raffle") == [] and wd.get("count") == "참여자 0명"
    and wd.get("shield") == "0" and wd.get("keeps") == 0 and wd.get("emptyShown") is True
    and sz.get("shield") == 0 and sz.get("keeps") == [{"id": "badid", "nickname": "달빛", "content": "노래 1곡"}], (wd, sz))

# ── 권한 · 미리보기 ───────────────────────────────────────────────────────
pm = res["권한과 미리보기: 정식 회원(내담자 포함)만 쓸 수 있고, 결과 없이 보내면 거부하며, 미리보기면 dryRun 만 나간다"]
cr, ar, cl = (pm or {}).get("clientRes") or {}, (pm or {}).get("adminRes") or {}, (pm or {}).get("clientAllowed") or {}
add("결과 없이 보내기를 누르면 no_result 로 거부하고 서버를 부르지 않는다('먼저 … 눌러 주세요' 안내)",
    pm and (pm.get("nr1") or {}).get("ok") is False and (pm.get("nr1") or {}).get("reason") == "no_result"
    and (pm.get("nr2") or {}).get("ok") is False and (pm.get("nr2") or {}).get("reason") == "no_result"
    and pm.get("invokesAfterNoResult") == 0 and "먼저" in pm.get("nrToast", ""), pm)
add("로그인 전(비회원)이면 돌리기·뽑기·실드·킵·보내기 10가지가 모두 member_only 로 거부되고 서버 호출이 없다",
    pm and all(cr.get(k) == "member_only" for k in ["c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8", "c9", "c10"]) and cr.get("invokes") == 0, cr)
add("내담자(client)도 정식 회원이라 룰렛·추첨·실드·킵 4가지와 미리보기 보내기 4가지가 모두 되고 실제로 4번 전송된다",
    pm and cl.get("role") == "client" and cl.get("d1") and cl.get("d2") and cl.get("d3") and cl.get("d4")
    and cl.get("d5") and cl.get("d6") and cl.get("d7") and cl.get("d8") and cl.get("invokes") == 4, cl)
add("관리자(admin)는 모두 쓸 수 있고, 미리보기 모드에서는 네 가지 보내기가 전부 dryRun:true 로만 나간다",
    pm and ar.get("role") == "admin" and ar.get("aR") and ar.get("aF") and ar.get("aS") and ar.get("aK")
    and ar.get("pR") and ar.get("pF") and ar.get("pS") and ar.get("pK")
    and len(ar.get("pvBodies") or []) == 4
    and all(b.get("dryRun") is True and b.get("kind") == "custom" for b in (ar.get("pvBodies") or []))
    and all(0 < len(b.get("message", "")) <= 200 for b in (ar.get("pvBodies") or []))
    and all("아르카나" not in b.get("message", "") for b in (ar.get("pvBodies") or [])), ar)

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
