# -*- coding: utf-8 -*-
# 상담사·관리자 화면의 스프레드 초기화 버튼(표시·동작·다른 기기 동기화) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_스프레드초기화_상담사_앱로직.py
import json, re, sys, os
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
src = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S))

HARNESS = r"""
// ── 최소 브라우저 흉내내기 ────────────────────────────────────────────────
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
  channelObj: null,
  rpc: function (name, args) {
    fake.calls.push({ kind: 'rpc', name: name, args: args });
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
  fake.channelObj = null;
  _store = {};
  _els = {};
  logs.length = 0;
  app.state.chats = {};
  app.state.currentUser = null;
  app.state.users = [];
  app.state.rooms = [];
  app.currentRoomId = null;
  app.chatChannel = null;
  app.roomsChannel = null;
  app.spreadCount = 3;
  app.drawnCards = [];
  app.availableDeck = [];
  app.activeDetailIndex = null;
  app._lastTableTs = 0;
  app.adminUserId = null;
  app._deletedQuestionIds = null;
  app._lastChatHtml = null;
  app._lastPinnedHtml = null;
}
app.toast = function (m) { logs.push('toast:' + m); };
function el(id) { return document.getElementById(id); }
function waitUntil(pred, tries) {
  return new Promise(function (resolve) {
    function step(n) {
      if (pred() || n <= 0) { resolve(); return; }
      Promise.resolve().then(function () { step(n - 1); });
    }
    step(tries);
  });
}
function makeCards(n) {
  var out = [];
  for (var i = 0; i < n; i++) {
    var c = Object.assign({}, FULL_78_DECK[i]);
    c.isReversed = false;
    out.push(c);
  }
  return out;
}
function setupClientRoom() {
  app.state.users = [{ id: 'u-client', name: '내담자', role: 'client', coins: 10 }];
  app.state.currentUser = 'u-client';
  app.state.rooms = [{
    id: 'room-1', title: '테스트 상담방', hostName: '상담사', hostId: 'u-host', category: '연애', price: '10',
    spreads: [1, 3, 5], spreadCount: 3
  }];
  app.currentRoomId = 'room-1';
}
function setupCounselorRoom() {
  app.state.users = [{ id: 'u-host', name: '상담사', role: 'counselor', coins: 0 }];
  app.state.currentUser = 'u-host';
  app.state.rooms = [{
    id: 'room-1', title: '테스트 상담방', hostName: '상담사', hostId: 'u-host', category: '연애', price: '10',
    spreads: [1, 3, 5], spreadCount: 3
  }];
  app.currentRoomId = 'room-1';
}
function setupAdminRoom() {
  app.state.users = [{ id: 'u-admin', name: '대표 관리자', role: 'admin', coins: 0 }];
  app.state.currentUser = 'u-admin';
  app.state.rooms = [{
    id: 'room-1', title: '테스트 상담방', hostName: '상담사', hostId: 'u-host', category: '연애', price: '10',
    spreads: [1, 3, 5], spreadCount: 3
  }];
  app.currentRoomId = 'room-1';
}
function fillBoard(cardCount) {
  app.drawnCards = makeCards(cardCount);
  app.availableDeck = FULL_78_DECK.slice(cardCount);
  app.activeDetailIndex = 0;
  app.renderBoard();
  if (app.isClientUser()) app.renderFanDeck();
}
function nextTicks(n) {
  var p = Promise.resolve();
  for (var i = 0; i < n; i++) p = p.then(function () {});
  return p;
}
function findCall(kind, eventOrTable) {
  for (var i = 0; i < fake.calls.length; i++) {
    var c = fake.calls[i];
    if (c.kind !== kind) continue;
    if (kind === 'broadcast' && c.payload && c.payload.event === eventOrTable) return c;
    if (kind === 'insert' && c.table === eventOrTable) return c;
  }
  return null;
}
"""

SCENARIOS = {
    "상담사 화면: 스프레드 초기화 버튼이 보인다": r"""
reset();
setupCounselorRoom();
app.applyRoomRoleLayout();
globalThis.__res = {
  clearHidden: el('clientClearBoardBtn').classList.contains('hidden'),
  deckBtnHidden: el('clientSpreadDeckBtn').classList.contains('hidden'),
  fanHidden: el('clientFanDeckSection').classList.contains('hidden'),
  spreadControlsHidden: el('clientSpreadControls').classList.contains('hidden')
};
""",
    "관리자 화면: 스프레드 초기화 버튼이 보인다": r"""
reset();
setupAdminRoom();
app.applyRoomRoleLayout();
globalThis.__res = {
  clearHidden: el('clientClearBoardBtn').classList.contains('hidden'),
  deckBtnHidden: el('clientSpreadDeckBtn').classList.contains('hidden'),
  spreadControlsHidden: el('clientSpreadControls').classList.contains('hidden')
};
""",
    "내담자 화면: 기존 초기화 버튼과 부채꼴 덱 버튼이 그대로 보인다": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
globalThis.__res = {
  clearHidden: el('clientClearBoardBtn').classList.contains('hidden'),
  deckBtnHidden: el('clientSpreadDeckBtn').classList.contains('hidden'),
  fanHidden: el('clientFanDeckSection').classList.contains('hidden'),
  spreadControlsHidden: el('clientSpreadControls').classList.contains('hidden')
};
""",
    "상담사가 초기화를 누르면 이 기기 카드가 비워지고 방 전체에 알린다": r"""
reset();
setupCounselorRoom();
app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
var beforeDrawn = app.drawnCards.length;
globalThis.__done = false;
app.clearBoard();
waitUntil(function () { return !!findCall('insert', 'room_chats'); }, 60).then(function () {
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem('arcana_room_table_cast_v1_room-1')); } catch (e) {}
  var bc = findCall('broadcast', 'table_cast');
  var ins = findCall('insert', 'room_chats');
  var row = ins && ins.rows && ins.rows[0] ? ins.rows[0] : {};
  var parsed = null;
  try { parsed = JSON.parse(row.text || ''); } catch (e) {}
  globalThis.__res = {
    beforeDrawn: beforeDrawn,
    drawnAfter: app.drawnCards.length,
    deckAfter: app.availableDeck.length,
    boardHtml: el('drawnCardsBoard').innerHTML,
    remaining: el('remainingDeckCount').textContent,
    modalHidden: el('cardDetailModal').classList.contains('hidden'),
    activeDetailIndex: app.activeDetailIndex,
    savedCardsLen: saved && Array.isArray(saved.cards) ? saved.cards.length : -1,
    savedSpread: saved ? saved.spreadCount : null,
    broadcastCardsLen: bc && bc.payload && bc.payload.payload && Array.isArray(bc.payload.payload.cards) ? bc.payload.payload.cards.length : -1,
    insertMsgType: row.msg_type,
    insertNotice: (parsed && parsed.noticeText) || '',
    insertSnapCardsLen: parsed && parsed.tableSnap && Array.isArray(parsed.tableSnap.cards) ? parsed.tableSnap.cards.length : -1
  };
  globalThis.__done = true;
});
""",
    "상담사가 초기화하면 다른 기기(내담자)의 카드와 부채꼴 덱도 비워진다": r"""
reset();
setupCounselorRoom();
app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
var snapCaptured = null;
globalThis.__done = false;
app.clearBoard();
waitUntil(function () { return !!findCall('broadcast', 'table_cast') && !!findCall('insert', 'room_chats'); }, 80).then(function () {
  var bc = findCall('broadcast', 'table_cast');
  snapCaptured = bc ? bc.payload.payload : null;
  return nextTicks(6);
}).then(function () {
  // 내담자 기기로 전환: 카드 3장이 뽑혀 있고 덱은 75장인 상태
  reset();
  setupClientRoom();
  app.applyRoomRoleLayout();
  app.subscribeChatRealtime('room-1');
  fillBoard(3);
  app._lastTableTs = (snapCaptured && snapCaptured.ts ? snapCaptured.ts : Date.now()) - 1000;
  var beforeDrawn = app.drawnCards.length;
  var beforeDeck = app.availableDeck.length;
  var handler = fake.broadcastHandlers['table_cast'];
  if (handler && snapCaptured) handler({ payload: snapCaptured });
  waitUntil(function () { return app.drawnCards.length === 0; }, 10).then(function () {
    globalThis.__res = {
      handlerReady: typeof handler === 'function',
      snapCardsLen: snapCaptured && Array.isArray(snapCaptured.cards) ? snapCaptured.cards.length : -1,
      beforeDrawn: beforeDrawn,
      beforeDeck: beforeDeck,
      drawnAfter: app.drawnCards.length,
      deckAfter: app.availableDeck.length,
      boardHtml: el('drawnCardsBoard').innerHTML,
      remaining: el('remainingDeckCount').textContent,
      fanPickCount: (el('fanDeckContainer').innerHTML.match(/pickCardFromFan/g) || []).length,
      modalHidden: el('cardDetailModal').classList.contains('hidden')
    };
    globalThis.__done = true;
  });
});
""",
    "관리자도 초기화를 누르면 카드가 비워지고 동기화된다": r"""
reset();
setupAdminRoom();
app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(5);
app.spreadCount = 5;
globalThis.__done = false;
app.clearBoard();
waitUntil(function () { return !!findCall('insert', 'room_chats'); }, 60).then(function () {
  var ins = findCall('insert', 'room_chats');
  var row = ins && ins.rows && ins.rows[0] ? ins.rows[0] : {};
  var parsed = null;
  try { parsed = JSON.parse(row.text || ''); } catch (e) {}
  globalThis.__res = {
    drawnAfter: app.drawnCards.length,
    deckAfter: app.availableDeck.length,
    savedSpread: parsed && parsed.tableSnap ? parsed.tableSnap.spreadCount : null,
    savedCardsLen: parsed && parsed.tableSnap && Array.isArray(parsed.tableSnap.cards) ? parsed.tableSnap.cards.length : -1,
    insertMsgType: row.msg_type,
    insertNotice: (parsed && parsed.noticeText) || ''
  };
  globalThis.__done = true;
});
""",
    "내담자 화면의 기존 초기화 버튼도 그대로 동작한다": r"""
reset();
setupClientRoom();
app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(2);
globalThis.__done = false;
app.clearBoard();
waitUntil(function () { return !!findCall('insert', 'room_chats'); }, 60).then(function () {
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem('arcana_room_table_cast_v1_room-1')); } catch (e) {}
  var ins = findCall('insert', 'room_chats');
  var row = ins && ins.rows && ins.rows[0] ? ins.rows[0] : {};
  globalThis.__res = {
    clearHidden: el('clientClearBoardBtn').classList.contains('hidden'),
    drawnAfter: app.drawnCards.length,
    deckAfter: app.availableDeck.length,
    fanPickCount: (el('fanDeckContainer').innerHTML.match(/pickCardFromFan/g) || []).length,
    boardHtml: el('drawnCardsBoard').innerHTML,
    remaining: el('remainingDeckCount').textContent,
    savedCardsLen: saved && Array.isArray(saved.cards) ? saved.cards.length : -1,
    insertMsgType: row.msg_type,
    notice: row.text && row.text.indexOf('초기화') >= 0
  };
  globalThis.__done = true;
});
""",
    "방이 없을 때 초기화는 이 기기 카드만 비운다": r"""
reset();
setupCounselorRoom();
app.currentRoomId = null;
fillBoard(2);
app.clearBoard();
globalThis.__res = {
  drawnAfter: app.drawnCards.length,
  deckAfter: app.availableDeck.length,
  noServerCall: fake.calls.length === 0
};
""",
}

ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)


def drain():
    for _ in range(800):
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

c = res["상담사 화면: 스프레드 초기화 버튼이 보인다"]
checks.append(("상담사 화면에서 스프레드 초기화 버튼이 보인다", bool(c) and c["clearHidden"] is False, c))
checks.append(("상담사 화면에서 내담자 전용 부채꼴 덱 버튼·영역은 숨겨진다",
               bool(c) and c["deckBtnHidden"] is True and c["fanHidden"] is True, c))
checks.append(("상담사 화면의 스프레드 장수 선택은 그대로 보인다",
               bool(c) and c["spreadControlsHidden"] is False, c))

c2 = res["관리자 화면: 스프레드 초기화 버튼이 보인다"]
checks.append(("관리자 화면에서 스프레드 초기화 버튼이 보인다", bool(c2) and c2["clearHidden"] is False, c2))
checks.append(("관리자 화면에서 내담자 전용 덱 버튼은 숨겨진다", bool(c2) and c2["deckBtnHidden"] is True, c2))

c3 = res["내담자 화면: 기존 초기화 버튼과 부채꼴 덱 버튼이 그대로 보인다"]
checks.append(("내담자 화면의 기존 초기화 버튼이 그대로 보인다", bool(c3) and c3["clearHidden"] is False, c3))
checks.append(("내담자 화면의 부채꼴 덱 버튼·영역이 그대로 보인다",
               bool(c3) and c3["deckBtnHidden"] is False and c3["fanHidden"] is False, c3))
checks.append(("내담자 화면에서 스프레드 장수 선택은 그대로 숨겨진다",
               bool(c3) and c3["spreadControlsHidden"] is True, c3))

d = res["상담사가 초기화를 누르면 이 기기 카드가 비워지고 방 전체에 알린다"]
checks.append(("초기화 전에는 상담사 화면에 카드 3장이 있다", bool(d) and d["beforeDrawn"] == 3, d))
checks.append(("상담사가 초기화를 누르면 그린 카드가 0장이 된다", bool(d) and d["drawnAfter"] == 0, d))
checks.append(("상담사 화면의 남은 카드가 78장으로 돌아온다", bool(d) and d["deckAfter"] == 78 and d["remaining"] == "남은 카드: 78장", d))
checks.append(("상담사 화면에 빈 보드 안내가 다시 보인다",
               bool(d) and "내담자가 부채꼴 덱에서 카드를 선택하면" in d["boardHtml"], d.get("boardHtml") if d else None))
checks.append(("상세 카드 창이 닫히고 선택 위치가 지워진다",
               bool(d) and d["modalHidden"] is True and d["activeDetailIndex"] is None, d))
checks.append(("브라우저 저장소의 방 전체 상태가 카드 0장으로 저장된다",
               bool(d) and d["savedCardsLen"] == 0 and d["savedSpread"] == 3, d))
checks.append(("실시간 broadcast로 다른 기기에 카드 0장 상태를 보낸다",
               bool(d) and d["broadcastCardsLen"] == 0, d))
checks.append(("room_chats에 table_cast로 저장된다",
               bool(d) and d["insertMsgType"] == "table_cast" and d["insertSnapCardsLen"] == 0, d))
checks.append(("초기화 안내 문구가 한국어로 남는다",
               bool(d) and "초기화" in d["insertNotice"], d.get("insertNotice") if d else None))

e = res["상담사가 초기화하면 다른 기기(내담자)의 카드와 부채꼴 덱도 비워진다"]
checks.append(("상담사가 보낸 상태에 카드 0장이 담겨 있다", bool(e) and e["snapCardsLen"] == 0, e))
checks.append(("내담자 기기의 실시간 수신 핸들러가 등록된다", bool(e) and e["handlerReady"] is True, e))
checks.append(("동기화 전 내담자 기기에는 카드 3장·덱 75장이 있다",
               bool(e) and e["beforeDrawn"] == 3 and e["beforeDeck"] == 75, e))
checks.append(("상담사가 초기화하면 내담자 기기의 그린 카드도 0장이 된다", bool(e) and e["drawnAfter"] == 0, e))
checks.append(("내담자 기기의 덱도 78장으로 되돌아온다", bool(e) and e["deckAfter"] == 78 and e["remaining"] == "남은 카드: 78장", e))
checks.append(("내담자 화면에 빈 보드 안내가 다시 보인다",
               bool(e) and "아래 78장 라이더-웨이트 부채꼴 덱에서" in e["boardHtml"], e.get("boardHtml") if e else None))
checks.append(("내담자 부채꼴 덱에 78장이 다시 그려진다", bool(e) and e["fanPickCount"] == 78, e))
checks.append(("내담자의 상세 카드 창도 닫힌다", bool(e) and e["modalHidden"] is True, e))

f = res["관리자도 초기화를 누르면 카드가 비워지고 동기화된다"]
checks.append(("관리자가 초기화하면 카드가 0장·덱 78장이 된다",
               bool(f) and f["drawnAfter"] == 0 and f["deckAfter"] == 78, f))
checks.append(("관리자의 초기화도 스프레드 장수를 지키며 방 전체에 저장된다",
               bool(f) and f["savedSpread"] == 5 and f["savedCardsLen"] == 0 and f["insertMsgType"] == "table_cast", f))

g = res["내담자 화면의 기존 초기화 버튼도 그대로 동작한다"]
checks.append(("내담자 화면의 초기화 버튼이 그대로 보인다", bool(g) and g["clearHidden"] is False, g))
checks.append(("내담자가 초기화하면 카드 0장·덱 78장·부채꼴 덱 78장이 된다",
               bool(g) and g["drawnAfter"] == 0 and g["deckAfter"] == 78 and g["fanPickCount"] == 78, g))
checks.append(("내담자 화면에 빈 보드 안내가 다시 보인다",
               bool(g) and "아래 78장 라이더-웨이트 부채꼴 덱에서" in g["boardHtml"], g.get("boardHtml") if g else None))
checks.append(("내담자의 초기화도 방 전체에 table_cast로 동기화된다",
               bool(g) and g["savedCardsLen"] == 0 and g["insertMsgType"] == "table_cast" and g["notice"] is True, g))

h = res["방이 없을 때 초기화는 이 기기 카드만 비운다"]
checks.append(("방이 없으면 서버 호출 없이 이 기기 카드만 비운다",
               bool(h) and h["drawnAfter"] == 0 and h["deckAfter"] == 78 and h["noServerCall"] is True, h))

# HTML 구조 정적 점검
checks.append(("기존 초기화 버튼(#clientClearBoardBtn)이 clearBoard를 부른다",
               'id="clientClearBoardBtn"' in html and 'onclick="app.clearBoard()"' in html and "초기화" in html))
apply_start = html.find("applyRoomRoleLayout()")
apply_end = html.find("setRoomStatus", apply_start)
apply_html = html[apply_start:apply_end]
checks.append(("역할 배치에서 초기화 버튼을 숨기지 않는다",
               "clearBtn.classList.remove('hidden')" in apply_html
               and "clearBtn.classList.toggle('hidden', !isClient)" not in apply_html))
clear_start = html.find("clearBoard() {")
clear_end = html.find("pickCardFromFan", clear_start)
clear_html = html[clear_start:clear_end]
checks.append(("clearBoard가 내담자 전용 조기 반환을 하지 않는다",
               clear_start > 0 and "if (!this.isClientUser()) return;" not in clear_html))
checks.append(("clearBoard가 카드·덱을 비우고 방 전체에 publishWholeTable로 보낸다",
               "this.drawnCards = [];" in clear_html and "publishWholeTable" in clear_html))

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print(f"\n총 {len(checks)}개 · 실패 {fails}개")
sys.exit(1 if fails else 0)
