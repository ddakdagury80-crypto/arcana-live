# -*- coding: utf-8 -*-
# 상담 중 카드 덱(유니버설/마르세유/본심 카드) 전환 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_덱_전환_앱로직.py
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
EXTRA = r"""
function resetDeck() {
  app.deckStyle = 'universal';
  setActiveDeckStyle('universal');
  try { localStorage.removeItem('arcana_deck_style'); } catch (e) {}
}
function boardHas(text) {
  return el('drawnCardsBoard').innerHTML.indexOf(text) !== -1;
}
function modalHas(text) {
  return el('detailCardArtFrame').innerHTML.indexOf(text) !== -1;
}
function lastTableRow() {
  var ins = findCall('insert', 'room_chats');
  var row = ins && ins.rows && ins.rows[0] ? ins.rows[0] : {};
  var parsed = null;
  try { parsed = JSON.parse(row.text || ''); } catch (e) {}
  return { raw: row, parsed: parsed };
}
"""

SCENARIOS = {
    "덱 78장 그림 주소 매핑(유니버설·마르세유·본심 카드)": r"""
reset(); resetDeck();
var expected = [];
for (var i = 0; i < 22; i++) expected.push('Jean Dodal M' + (i < 10 ? '0' + i : String(i)) + '.jpg');
var order = 'BCDE';
for (var s = 0; s < 4; s++) {
  for (var r = 1; r <= 14; r++) expected.push('Jean Dodal ' + order.charAt(s) + (r < 10 ? '0' + r : String(r)) + '.jpg');
}
var got = FULL_78_DECK.map(function (c) {
  var tail = String(c.imgMarseille || '').split('Special:FilePath/')[1] || '';
  return decodeURIComponent(tail.split('?')[0]);
});
var miss = FULL_78_DECK.filter(function (c) { return !c.imgUniversal || !c.imgMarseille || !c.imgDecameron; }).map(function (c) { return c.id; });
var seen = {};
got.forEach(function (f) { seen[f] = (seen[f] || 0) + 1; });
var dup = Object.keys(seen).filter(function (k) { return seen[k] > 1; });
var decPaths = FULL_78_DECK.map(function (c) { return String(c.imgDecameron || ''); });
var decSeen = {};
decPaths.forEach(function (f) { decSeen[f] = (decSeen[f] || 0) + 1; });
var decDup = Object.keys(decSeen).filter(function (k) { return decSeen[k] > 1; });
var decAllMatchId = FULL_78_DECK.every(function (c) {
  return c.imgDecameron === 'assets/decameron/' + c.id + '.webp';
});
var decMajIds = [];
for (var mi = 0; mi < 22; mi++) decMajIds.push('maj-' + mi + '.webp');
var decSuitIds = [];
['wands', 'cups', 'swords', 'pentacles'].forEach(function (suit) {
  for (var rr = 1; rr <= 14; rr++) decSuitIds.push('min-' + suit + '-' + (rr < 10 ? '0' + rr : String(rr)) + '.webp');
});
globalThis.__res = {
  deckLen: FULL_78_DECK.length,
  idLen: DECK_MAP_BY_ID.size,
  miss: miss,
  dup: dup,
  unmatched: expected.filter(function (f) { return got.indexOf(f) === -1; }),
  extra: got.filter(function (f) { return expected.indexOf(f) === -1; }),
  uniqIds: DECK_MAP_BY_ID.size,
  all78: FULL_78_DECK.length === 78,
  majFirst: got[0], majLast: got[21],
  wandsFirst: got[22], cupsFirst: got[36], swordsFirst: got[50], pentsFirst: got[64],
  allCommons: FULL_78_DECK.every(function (c) {
    return String(c.imgMarseille).indexOf('https://commons.wikimedia.org/wiki/Special:FilePath/') === 0
      && String(c.imgUniversal).indexOf('https://commons.wikimedia.org/wiki/Special:FilePath/') === 0;
  }),
  decPaths: decPaths,
  decIds: FULL_78_DECK.map(function (c) { return c.id; }),
  decDup: decDup,
  decMiss: FULL_78_DECK.filter(function (c) { return !c.imgDecameron; }).map(function (c) { return c.id; }),
  decAllMatchId: decAllMatchId,
  decMajIds: decMajIds,
  decSuitIds: decSuitIds,
  decMajFirst: decPaths[0], decMajLast: decPaths[21],
  decWandsFirst: decPaths[22], decCupsFirst: decPaths[36], decSwordsFirst: decPaths[50], decPentsFirst: decPaths[64],
  decCustomPaths: decPaths.map(function (p) { return p.split('/').slice(-1)[0]; }),
  deckKeys: DECK_STYLE_KEYS.join(','),
  decLabel: deckStyleLabel('decameron'),
  decDesc: (DECK_STYLES.filter(function (d) { return d.key === 'decameron'; })[0] || {}).desc,
  universalStillRws: FULL_78_DECK[0].imgUniversal.indexOf('RWS_Tarot_00_Fool.jpg') !== -1,
  marseilleMeaningSame: DECK_MAP_BY_ID.get('maj-6').uprightMeaning === '연인 (The Lovers) 정방향: ' + '조화, 깊은 애정, 가치관 일치, 중요한 선택' + '.',
  decMeaning: DECK_MAP_BY_ID.get('min-cups-02').uprightMeaning,
  decImageForDeck: cardImageForDeck(DECK_MAP_BY_ID.get('maj-0'), 'decameron'),
  decImageForDeckCard2: cardImageForDeck(DECK_MAP_BY_ID.get('min-cups-02'), 'decameron')
};
""",
    "유니버설 덱에서는 기존 라이더-웨이트 그림이 그대로 나온다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
fillBoard(3);
app.renderDetailModalOnly(0);
globalThis.__res = {
  deck: app.deckStyle,
  boardRws: boardHas('RWS_Tarot_00_Fool.jpg'),
  boardMarseille: boardHas('Jean%20Dodal'),
  modalRws: modalHas('RWS_Tarot_00_Fool.jpg'),
  hint: el('deckStyleHint').textContent
};
""",
    "상담 중 덱을 바꾸면 뽑힌 카드·확대 모달 그림이 즉시 마르세유로 바뀐다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
app.renderDetailModalOnly(0);
var beforeBoard = boardHas('RWS_Tarot_00_Fool.jpg');
var beforeModal = modalHas('RWS_Tarot_00_Fool.jpg');
var meaningsBefore = app.drawnCards.map(function (c) { return c.uprightMeaning; }).join('|');
var idsBefore = app.drawnCards.map(function (c) { return c.id; }).join('|');
globalThis.__done = false;
app.setLiveDeckStyle('marseille');
waitUntil(function () { return !!findCall('insert', 'room_chats'); }, 200).then(function () {
  var bc = findCall('broadcast', 'table_cast');
  var row = lastTableRow();
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem('arcana_room_table_cast_v1_room-1')); } catch (e) {}
  var meaningsAfter = app.drawnCards.map(function (c) { return c.uprightMeaning; }).join('|');
  var idsAfter = app.drawnCards.map(function (c) { return c.id; }).join('|');
  globalThis.__res = {
    deck: app.deckStyle,
    activeDeckVar: ACTIVE_DECK_STYLE,
    stored: localStorage.getItem('arcana_deck_style'),
    beforeBoard: beforeBoard,
    beforeModal: beforeModal,
    afterBoardMarseille: boardHas('Jean%20Dodal%20M00.jpg'),
    afterBoardRws: boardHas('RWS_Tarot_00_Fool.jpg'),
    afterModalMarseille: modalHas('Jean%20Dodal%20M00.jpg'),
    afterModalRws: modalHas('RWS_Tarot_00_Fool.jpg'),
    meaningsSame: meaningsBefore === meaningsAfter,
    idsSame: idsBefore === idsAfter,
    drawnLen: app.drawnCards.length,
    savedDeck: saved ? saved.deck : null,
    savedCardsLen: saved && Array.isArray(saved.cards) ? saved.cards.length : -1,
    bcDeck: bc && bc.payload && bc.payload.payload ? bc.payload.payload.deck : null,
    bcCardsLen: bc && bc.payload && bc.payload.payload && Array.isArray(bc.payload.payload.cards) ? bc.payload.payload.cards.length : -1,
    insertMsgType: row.raw.msg_type,
    insertDeck: row.parsed && row.parsed.tableSnap ? row.parsed.tableSnap.deck : null,
    insertCardsLen: row.parsed && row.parsed.tableSnap && Array.isArray(row.parsed.tableSnap.cards) ? row.parsed.tableSnap.cards.length : -1,
    insertNotice: row.parsed ? row.parsed.noticeText : '',
    hint: el('deckStyleHint').textContent
  };
  globalThis.__done = true;
});
""",
    "내담자는 덱을 바꿀 수 없다(함수를 직접 불러도 막힌다)": r"""
reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
fillBoard(3);
app.renderDetailModalOnly(0);
var beforeBoard = el('drawnCardsBoard').innerHTML;
var beforeModal = el('detailCardArtFrame').innerHTML;
var ret = null;
var retDefault = null;
globalThis.__done = false;
app.setLiveDeckStyle('marseille').then(function (v) { ret = v; });
waitUntil(function () { return ret !== null; }, 40).then(function () {
  retDefault = app.setDefaultDeck('marseille');
  globalThis.__res = {
    ret: ret,
    retDefault: retDefault,
    deck: app.deckStyle,
    activeDeckVar: ACTIVE_DECK_STYLE,
    boardSame: el('drawnCardsBoard').innerHTML === beforeBoard,
    modalSame: el('detailCardArtFrame').innerHTML === beforeModal,
    boardMarseille: boardHas('Jean%20Dodal'),
    stored: localStorage.getItem('arcana_deck_style'),
    serverCalls: fake.calls.length,
    broadcast: findCall('broadcast', 'table_cast') ? 'yes' : 'no',
    insert: findCall('insert', 'room_chats') ? 'yes' : 'no',
    toasts: logs.join('|')
  };
  globalThis.__done = true;
});
""",
    "상담사가 바꾼 덱이 실시간 broadcast로 내담자 기기에 즉시 반영된다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
app.renderDetailModalOnly(0);
var snap = null;
globalThis.__done = false;
app.setLiveDeckStyle('marseille');
waitUntil(function () { return !!findCall('broadcast', 'table_cast'); }, 200).then(function () {
  var bc = findCall('broadcast', 'table_cast');
  snap = bc ? bc.payload.payload : null;
  return nextTicks(4);
}).then(function () {
  reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
  app.subscribeChatRealtime('room-1');
  fillBoard(3);
  app.renderDetailModalOnly(0);
  app._lastTableTs = (snap && snap.ts ? snap.ts : Date.now()) - 1000;
  var beforeDeck = app.deckStyle;
  var beforeBoard = boardHas('RWS_Tarot_00_Fool.jpg');
  var handler = fake.broadcastHandlers['table_cast'];
  if (handler && snap) handler({ payload: snap });
  waitUntil(function () { return app.deckStyle === 'marseille'; }, 20).then(function () {
    globalThis.__res = {
      snapDeck: snap ? snap.deck : null,
      snapCardsLen: snap && Array.isArray(snap.cards) ? snap.cards.length : -1,
      handlerReady: typeof handler === 'function',
      beforeDeck: beforeDeck,
      beforeBoardRws: beforeBoard,
      deckAfter: app.deckStyle,
      activeDeckVar: ACTIVE_DECK_STYLE,
      boardMarseille: boardHas('Jean%20Dodal%20M00.jpg'),
      boardRws: boardHas('RWS_Tarot_00_Fool.jpg'),
      modalMarseille: modalHas('Jean%20Dodal%20M00.jpg'),
      drawnLen: app.drawnCards.length,
      meaningsKept: app.drawnCards[0] && app.drawnCards[0].uprightMeaning === DECK_MAP_BY_ID.get('maj-0').uprightMeaning
    };
    globalThis.__done = true;
  });
});
""",
    "서버에 남은 방 상태(덱 포함)로 다시 들어와도 덱이 이어진다": r"""
reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
var ts = Date.now() + 50000;
app._lastTableTs = 0;
app.applyWholeTableState({ ts: ts, spreadCount: 3, deck: 'marseille', cards: [{ id: 'maj-0', isReversed: false }, { id: 'min-cups-02', isReversed: true }, { id: 'maj-21', isReversed: false }], detailIndex: null });
globalThis.__res = {
  deck: app.deckStyle,
  activeDeckVar: ACTIVE_DECK_STYLE,
  boardM00: boardHas('Jean%20Dodal%20M00.jpg'),
  boardC02: boardHas('Jean%20Dodal%20C02.jpg'),
  boardM21: boardHas('Jean%20Dodal%20M21.jpg'),
  boardRws: boardHas('RWS_Tarot'),
  drawnLen: app.drawnCards.length,
  spreadCount: app.spreadCount,
  reversals: app.drawnCards.map(function (c) { return c.isReversed ? 1 : 0; }).join('')
};
""",
    "덱 정보가 없는 예전 방 상태에서는 지금 덱을 그대로 지킨다": r"""
reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
app.applyDeckStyle('marseille');
app._lastTableTs = 0;
app.applyWholeTableState({ ts: Date.now() + 1000, spreadCount: 3, cards: [{ id: 'maj-3', isReversed: false }], detailIndex: null });
globalThis.__res = {
  deck: app.deckStyle,
  boardM03: boardHas('Jean%20Dodal%20M03.jpg'),
  boardRws03: boardHas('RWS_Tarot_03_Empress.jpg'),
  drawnLen: app.drawnCards.length
};
""",
    "로비 기본 덱 설정이 저장되고 방을 열 때 이어진다": r"""
reset(); resetDeck(); setupCounselorRoom();
var saved = app.setDefaultDeck('marseille');
var cfg = app.getCounselorSettings();
globalThis.__res = {
  saved: saved,
  stored: localStorage.getItem('arcana_deck_style'),
  cfgDeck: cfg.deck,
  deck: app.deckStyle,
  activeDeckVar: ACTIVE_DECK_STYLE,
  serverCalls: fake.calls.length
};
""",
    "알 수 없는 덱 이름은 무시하고 유니버설로 둔다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
var ret = null;
globalThis.__done = false;
app.setLiveDeckStyle('textura').then(function (v) { ret = v; });
waitUntil(function () { return ret !== null; }, 40).then(function () {
  var fallback = app.applyDeckStyle('textura');
  globalThis.__res = {
    ret: ret,
    fallback: fallback,
    deck: app.deckStyle,
    stored: localStorage.getItem('arcana_deck_style'),
    serverCalls: fake.calls.length
  };
  globalThis.__done = true;
});
""",
    "덱을 바꾸면 뽑힌 카드는 그대로 두고 해석 기준만 그 덱으로 바뀐다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.spreadCount = 3;
app.drawnCards = makeCards(3);
app.availableDeck = FULL_78_DECK.slice(3);
app.renderBoard();
var readingBefore = el('overallReadingBody').innerHTML;
var namesBefore = app.drawnCards.map(function (c) { return c.nameKo + '/' + c.keywords + '/' + c.arcana; }).join('|');
var meaningsBefore = app.drawnCards.map(function (c) { return c.uprightMeaning + '|' + c.reversedMeaning; }).join('|');
app.renderDetailModalOnly(0);
var modalUniFirst = el('detailCardMeaning').textContent;
app.applyDeckStyle('marseille');
var readingMar = el('overallReadingBody').innerHTML;
app.renderDetailModalOnly(0);
var modalMar = el('detailCardMeaning').textContent;
app.applyDeckStyle('decameron');
var readingDec = el('overallReadingBody').innerHTML;
app.renderDetailModalOnly(0);
var modalDec = el('detailCardMeaning').textContent;
app.applyDeckStyle('universal');
var readingUni = el('overallReadingBody').innerHTML;
app.renderDetailModalOnly(0);
var modalUni = el('detailCardMeaning').textContent;
globalThis.__res = {
  readingBefore: readingBefore,
  readingMar: readingMar,
  readingDec: readingDec,
  readingUni: readingUni,
  readingSameUni: readingUni === readingBefore,
  modalUniFirst: modalUniFirst,
  modalMar: modalMar,
  modalDec: modalDec,
  modalUni: modalUni,
  namesSame: app.drawnCards.map(function (c) { return c.nameKo + '/' + c.keywords + '/' + c.arcana; }).join('|') === namesBefore,
  meaningsSame: app.drawnCards.map(function (c) { return c.uprightMeaning + '|' + c.reversedMeaning; }).join('|') === meaningsBefore,
  boardMarseille: boardHas('Jean%20Dodal'),
  deck: app.deckStyle
};
""",
    "본심 카드 확대 모달·질문 리딩에 안내 한 줄·핵심 한 줄·말하기 예시가 붙는다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.spreadCount = 3;
app.drawnCards = [
  Object.assign({}, DECK_MAP_BY_ID.get('maj-15'), { isReversed: false }),
  Object.assign({}, DECK_MAP_BY_ID.get('min-swords-05'), { isReversed: true }),
  Object.assign({}, DECK_MAP_BY_ID.get('min-cups-01'), { isReversed: false })
];
app.availableDeck = FULL_78_DECK.filter(function (c) { return ['maj-15', 'min-swords-05', 'min-cups-01'].indexOf(c.id) === -1; });
app.state.chats['room-1'] = [{ id: 'q1', msgType: 'question', text: '그 사람은 지금 나를 어떻게 생각하고 있을까요?', sender: '내담자', senderRole: 'client', time: '10:01' }];
app.renderBoard();
app.renderDetailModalOnly(0);
var uniGuideHidden = el('detailCardGuide').classList.contains('hidden');
var uniCoreHidden = el('detailCardCoreBox').classList.contains('hidden');
var uniSayHidden = el('detailCardSayBox').classList.contains('hidden');
var readUni = el('overallReadingBody').innerHTML;
app.applyDeckStyle('decameron');
var readDec = el('overallReadingBody').innerHTML;
app.renderDetailModalOnly(0);
var m0 = {
  guide: el('detailCardGuide').textContent, guideHidden: el('detailCardGuide').classList.contains('hidden'),
  core: el('detailCardCore').textContent, coreHidden: el('detailCardCoreBox').classList.contains('hidden'),
  say: el('detailCardSay').textContent, sayHidden: el('detailCardSayBox').classList.contains('hidden'),
  meaning: el('detailCardMeaning').textContent, keywords: el('detailCardKeywords').textContent
};
app.renderDetailModalOnly(1);
var m1 = {
  core: el('detailCardCore').textContent, say: el('detailCardSay').textContent,
  meaning: el('detailCardMeaning').textContent, keywords: el('detailCardKeywords').textContent
};
app.activeDetailIndex = 0;
app.applyDeckStyle('universal');
var uniGuideAfter = el('detailCardGuide').classList.contains('hidden');
var uniCoreAfter = el('detailCardCoreBox').classList.contains('hidden');
var uniSayAfter = el('detailCardSayBox').classList.contains('hidden');
globalThis.__res = {
  uniGuideHidden: uniGuideHidden, uniCoreHidden: uniCoreHidden, uniSayHidden: uniSayHidden,
  uniGuideAfter: uniGuideAfter, uniCoreAfter: uniCoreAfter, uniSayAfter: uniSayAfter,
  readDec: readDec, readUni: readUni, m0: m0, m1: m1
};
""",
    "상담 중 덱을 본심 카드로 바꾸면 뽑힌 카드·확대 모달 그림이 즉시 바뀐다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
app.renderDetailModalOnly(0);
var beforeBoard = boardHas('RWS_Tarot_00_Fool.jpg');
var beforeModal = modalHas('RWS_Tarot_00_Fool.jpg');
var meaningsBefore = app.drawnCards.map(function (c) { return c.uprightMeaning; }).join('|');
var idsBefore = app.drawnCards.map(function (c) { return c.id; }).join('|');
globalThis.__done = false;
app.setLiveDeckStyle('decameron');
waitUntil(function () { return !!findCall('insert', 'room_chats'); }, 200).then(function () {
  var bc = findCall('broadcast', 'table_cast');
  var row = lastTableRow();
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem('arcana_room_table_cast_v1_room-1')); } catch (e) {}
  var meaningsAfter = app.drawnCards.map(function (c) { return c.uprightMeaning; }).join('|');
  var idsAfter = app.drawnCards.map(function (c) { return c.id; }).join('|');
  globalThis.__res = {
    deck: app.deckStyle,
    activeDeckVar: ACTIVE_DECK_STYLE,
    stored: localStorage.getItem('arcana_deck_style'),
    beforeBoard: beforeBoard,
    beforeModal: beforeModal,
    afterBoardDecameron: boardHas('assets/decameron/maj-0.webp'),
    afterBoardCards: [1, 2].every(function (i) { return boardHas('assets/decameron/maj-' + i + '.webp'); }),
    afterBoardRws: boardHas('RWS_Tarot_00_Fool.jpg'),
    afterBoardMarseille: boardHas('Jean%20Dodal'),
    afterModalDecameron: modalHas('assets/decameron/maj-0.webp'),
    afterModalRws: modalHas('RWS_Tarot_00_Fool.jpg'),
    meaningsSame: meaningsBefore === meaningsAfter,
    idsSame: idsBefore === idsAfter,
    drawnLen: app.drawnCards.length,
    savedDeck: saved ? saved.deck : null,
    savedCardsLen: saved && Array.isArray(saved.cards) ? saved.cards.length : -1,
    bcDeck: bc && bc.payload && bc.payload.payload ? bc.payload.payload.deck : null,
    bcCardsLen: bc && bc.payload && bc.payload.payload && Array.isArray(bc.payload.payload.cards) ? bc.payload.payload.cards.length : -1,
    insertMsgType: row.raw.msg_type,
    insertDeck: row.parsed && row.parsed.tableSnap ? row.parsed.tableSnap.deck : null,
    insertCardsLen: row.parsed && row.parsed.tableSnap && Array.isArray(row.parsed.tableSnap.cards) ? row.parsed.tableSnap.cards.length : -1,
    insertNotice: row.parsed ? row.parsed.noticeText : '',
    hint: el('deckStyleHint').textContent,
    toasts: logs.join('|')
  };
  globalThis.__done = true;
});
""",
    "상담 중 유니버셜·본심 카드·마르세유를 오가며 자유롭게 전환한다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
var out = {};
globalThis.__done = false;
app.setLiveDeckStyle('decameron').then(function () {
  out.decDeck = app.deckStyle;
  out.decBoard = boardHas('assets/decameron/maj-0.webp');
  out.decNoRws = !boardHas('RWS_Tarot_00_Fool.jpg');
  return app.setLiveDeckStyle('marseille');
}).then(function () {
  out.marDeck = app.deckStyle;
  out.marBoard = boardHas('Jean%20Dodal%20M00.jpg');
  out.marNoDec = !boardHas('assets/decameron/maj-0.webp');
  return app.setLiveDeckStyle('universal');
}).then(function () {
  out.uniDeck = app.deckStyle;
  out.uniBoard = boardHas('RWS_Tarot_00_Fool.jpg');
  out.uniNoDec = !boardHas('assets/decameron/maj-0.webp');
  out.uniNoMar = !boardHas('Jean%20Dodal');
  out.stored = localStorage.getItem('arcana_deck_style');
  out.drawnLen = app.drawnCards.length;
  out.idsOk = app.drawnCards.map(function (c) { return c.id; }).join('|') === 'maj-0|maj-1|maj-2';
  out.insertCount = fake.calls.filter(function (c) { return c.kind === 'insert' && c.table === 'room_chats'; }).length;
  globalThis.__res = out;
  globalThis.__done = true;
});
""",
    "내담자는 본심 카드 덱으로 바꿀 수 없다(함수를 직접 불러도 막힌다)": r"""
reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
fillBoard(3);
app.renderDetailModalOnly(0);
var beforeBoard = el('drawnCardsBoard').innerHTML;
var beforeModal = el('detailCardArtFrame').innerHTML;
var ret = null;
var retDefault = null;
globalThis.__done = false;
app.setLiveDeckStyle('decameron').then(function (v) {
  ret = v;
  retDefault = app.setDefaultDeck('decameron');
  globalThis.__res = {
    ret: ret,
    retDefault: retDefault,
    deck: app.deckStyle,
    activeDeckVar: ACTIVE_DECK_STYLE,
    boardSame: el('drawnCardsBoard').innerHTML === beforeBoard,
    modalSame: el('detailCardArtFrame').innerHTML === beforeModal,
    boardDecameron: boardHas('assets/decameron'),
    stored: localStorage.getItem('arcana_deck_style'),
    serverCalls: fake.calls.length,
    broadcast: findCall('broadcast', 'table_cast') ? 'yes' : 'no',
    insert: findCall('insert', 'room_chats') ? 'yes' : 'no',
    toasts: logs.join('|')
  };
  globalThis.__done = true;
});
""",
    "상담사가 바꾼 본심 카드 덱이 실시간 broadcast로 내담자 기기에 즉시 반영된다": r"""
reset(); resetDeck(); setupCounselorRoom(); app.applyRoomRoleLayout();
app.subscribeChatRealtime('room-1');
fillBoard(3);
app.renderDetailModalOnly(0);
var snap = null;
globalThis.__done = false;
app.setLiveDeckStyle('decameron');
waitUntil(function () { return !!findCall('broadcast', 'table_cast'); }, 200).then(function () {
  var bc = findCall('broadcast', 'table_cast');
  snap = bc ? bc.payload.payload : null;
  return nextTicks(4);
}).then(function () {
  reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
  app.subscribeChatRealtime('room-1');
  fillBoard(3);
  app.renderDetailModalOnly(0);
  app._lastTableTs = (snap && snap.ts ? snap.ts : Date.now()) - 1000;
  var beforeDeck = app.deckStyle;
  var beforeBoard = boardHas('RWS_Tarot_00_Fool.jpg');
  var handler = fake.broadcastHandlers['table_cast'];
  if (handler && snap) handler({ payload: snap });
  waitUntil(function () { return app.deckStyle === 'decameron'; }, 20).then(function () {
    globalThis.__res = {
      snapDeck: snap ? snap.deck : null,
      snapCardsLen: snap && Array.isArray(snap.cards) ? snap.cards.length : -1,
      handlerReady: typeof handler === 'function',
      beforeDeck: beforeDeck,
      beforeBoardRws: beforeBoard,
      deckAfter: app.deckStyle,
      activeDeckVar: ACTIVE_DECK_STYLE,
      boardDecameron: boardHas('assets/decameron/maj-0.webp'),
      boardCards: [1, 2].every(function (i) { return boardHas('assets/decameron/maj-' + i + '.webp'); }),
      boardRws: boardHas('RWS_Tarot_00_Fool.jpg'),
      modalDecameron: modalHas('assets/decameron/maj-0.webp'),
      drawnLen: app.drawnCards.length,
      meaningsKept: app.drawnCards[0] && app.drawnCards[0].uprightMeaning === DECK_MAP_BY_ID.get('maj-0').uprightMeaning
    };
    globalThis.__done = true;
  });
});
""",
    "서버에 남은 방 상태(본심 카드 덱 포함)로 다시 들어와도 덱이 이어진다": r"""
reset(); resetDeck(); setupClientRoom(); app.applyRoomRoleLayout();
app._lastTableTs = 0;
app.applyWholeTableState({ ts: Date.now() + 50000, spreadCount: 3, deck: 'decameron', cards: [{ id: 'maj-0', isReversed: false }, { id: 'min-cups-02', isReversed: true }, { id: 'min-pentacles-14', isReversed: false }], detailIndex: null });
globalThis.__res = {
  deck: app.deckStyle,
  activeDeckVar: ACTIVE_DECK_STYLE,
  boardMaj0: boardHas('assets/decameron/maj-0.webp'),
  boardCups02: boardHas('assets/decameron/min-cups-02.webp'),
  boardPents14: boardHas('assets/decameron/min-pentacles-14.webp'),
  boardRws: boardHas('RWS_Tarot'),
  boardMarseille: boardHas('Jean%20Dodal'),
  drawnLen: app.drawnCards.length,
  spreadCount: app.spreadCount,
  reversals: app.drawnCards.map(function (c) { return c.isReversed ? 1 : 0; }).join('')
};
""",
    "로비 기본 덱 설정으로 본심 카드를 고르면 저장되고 방을 열 때 이어진다": r"""
reset(); resetDeck(); setupCounselorRoom();
var saved = app.setDefaultDeck('decameron');
var cfg = app.getCounselorSettings();
var summary = el('counselorSettingsSummary').textContent;
globalThis.__res = {
  saved: saved,
  stored: localStorage.getItem('arcana_deck_style'),
  cfgDeck: cfg.deck,
  deck: app.deckStyle,
  activeDeckVar: ACTIVE_DECK_STYLE,
  label: deckStyleLabel('decameron'),
  summaryHas: summary.indexOf('본심 카드') !== -1,
  summary: summary,
  serverCalls: fake.calls.length
};
""",
}


ctx = quickjs.Context()
ctx.eval(HARNESS)
ctx.eval(src)      # 인라인 스크립트 전체 문법 검사(실행) 겸함
ctx.eval(BASE)
ctx.eval(EXTRA)


def drain():
    for _ in range(1500):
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


a = res["덱 78장 그림 주소 매핑(유니버설·마르세유·본심 카드)"]
add("덱은 78장이고 카드 id도 78개다", a and a["deckLen"] == 78 and a["idLen"] == 78, a)
add("모든 카드에 유니버설·마르세유·본심 카드 그림 주소가 있다", a and a["miss"] == [], a)
add("마르세유 그림 주소 78개가 서로 겹치지 않는다", a and a["dup"] == [], a)
add("마르세유 78장 파일 이름이 장 도달 M00~M21·B·C·D·E01~14 규칙과 정확히 맞는다",
    a and a["unmatched"] == [] and a["extra"] == [], a)
add("마르세유 메이저는 M00~M21, 마이너는 완드 B·컵 C·소드 E·펜타클 D로 연결된다",
    a and a["majFirst"] == "Jean Dodal M00.jpg" and a["majLast"] == "Jean Dodal M21.jpg"
    and a["wandsFirst"] == "Jean Dodal B01.jpg" and a["cupsFirst"] == "Jean Dodal C01.jpg"
    and a["swordsFirst"] == "Jean Dodal E01.jpg" and a["pentsFirst"] == "Jean Dodal D01.jpg", a)
add("그림 주소는 모두 위키미디어 공용 파일 주소다", a and a["allCommons"] is True, a)
add("유니버설 덱 그림은 기존 라이더-웨이트-스미스 그대로다", a and a["universalStillRws"] is True, a)
add("덱 종류는 유니버셜·마르세유·본심 카드 세 가지다", a and a["deckKeys"] == "universal,marseille,decameron", a)
add("본심 카드 덱 표시 이름은 '본심 카드'다", a and a["decLabel"] == "본심 카드", a)
add("본심 카드 덱 설명은 자체 78장 카드임을 밝힌다", a and a["decDesc"] == "본심 카드 · 직설 본심 리딩 (자체 78장)", a)
add("덱을 바꿔도 카드 뜻(해석 문장)은 78장 체계 그대로다", a and a["marseilleMeaningSame"] is True, a)
add("본심 카드 카드도 의미 문장은 기존 78장 체계 그대로다",
    a and "컵 2" in (a["decMeaning"] or "") and "정방향" in (a["decMeaning"] or ""), a)

# 본심 카드 78장 그림 주소·파일 점검
dec_expected_files = ['maj-%d.webp' % i for i in range(22)] + [
    'min-%s-%02d.webp' % (suit, rank)
    for suit in ['wands', 'cups', 'swords', 'pentacles'] for rank in range(1, 15)
]
decam_dir = os.path.join(ROOT, 'assets', 'decameron')
decam_files = sorted(os.listdir(decam_dir)) if os.path.isdir(decam_dir) else []
decam_missing_disk = [p for p in (a["decPaths"] if a else []) if not os.path.isfile(os.path.join(ROOT, p))]
decam_empty = [f for f in decam_files if os.path.getsize(os.path.join(decam_dir, f)) == 0]
add("모든 카드에 본심 카드 그림 주소(imgDecameron)가 있다", a and a["decMiss"] == [], a)
add("본심 카드 그림 주소 78개가 서로 겹치지 않는다", a and a["decDup"] == [] and len(set(a["decPaths"])) == 78, a)
add("본심 카드 그림 주소가 assets/decameron/<카드 id>.webp 규칙과 정확히 맞는다",
    a and a["decAllMatchId"] is True and a["decCustomPaths"] == dec_expected_files, a)
add("본심 카드 메이저는 maj-0~maj-21, 마이너는 완드·컵·소드·펜타클 01~14로 연결된다",
    a and a["decMajFirst"] == "assets/decameron/maj-0.webp" and a["decMajLast"] == "assets/decameron/maj-21.webp"
    and a["decWandsFirst"] == "assets/decameron/min-wands-01.webp" and a["decCupsFirst"] == "assets/decameron/min-cups-01.webp"
    and a["decSwordsFirst"] == "assets/decameron/min-swords-01.webp" and a["decPentsFirst"] == "assets/decameron/min-pentacles-01.webp", a)
add("본심 카드 78장 이미지 파일이 assets/decameron/에 모두 실존한다(빈 파일 없음)",
    len(decam_files) == 78 and sorted(dec_expected_files) == decam_files and decam_missing_disk == [] and decam_empty == [],
    {"count": len(decam_files), "missing": decam_missing_disk, "empty": decam_empty})
add("cardImageForDeck(card, 'decameron')가 본심 카드 그림 주소를 돌려준다",
    a and a["decImageForDeck"] == "assets/decameron/maj-0.webp"
    and a["decImageForDeckCard2"] == "assets/decameron/min-cups-02.webp", a)

b = res["유니버설 덱에서는 기존 라이더-웨이트 그림이 그대로 나온다"]
add("기본 덱은 유니버셜이다", b and b["deck"] == "universal", b)
add("유니버설에서는 카드 보드에 라이더-웨이트 그림이 나온다", b and b["boardRws"] is True, b)
add("유니버설에서는 마르세유 그림이 섞이지 않는다", b and b["boardMarseille"] is False, b)
add("유니버설에서는 확대 보기에도 라이더-웨이트 그림이 나온다", b and b["modalRws"] is True, b)

c = res["상담 중 덱을 바꾸면 뽑힌 카드·확대 모달 그림이 즉시 마르세유로 바뀐다"]
add("바꾸기 전 보드·모달은 라이더-웨이트 그림이다", c and c["beforeBoard"] is True and c["beforeModal"] is True, c)
add("상담사가 덱을 바꾸면 덱 상태가 마르세유가 된다", c and c["deck"] == "marseille" and c["activeDeckVar"] == "marseille", c)
add("이미 뽑혀 놓인 카드 보드가 마르세유 그림으로 다시 그려진다",
    c and c["afterBoardMarseille"] is True and c["afterBoardRws"] is False, c)
add("확대 보기 모달도 마르세유 그림으로 다시 그려진다",
    c and c["afterModalMarseille"] is True and c["afterModalRws"] is False, c)
add("덱을 바꿔도 뽑힌 카드 장수·카드 id·뜻은 그대로다",
    c and c["drawnLen"] == 3 and c["idsSame"] is True and c["meaningsSame"] is True, c)
add("바꾼 덱이 기본 덱으로도 저장된다(방을 다시 열 때 이어짐)", c and c["stored"] == "marseille", c)
add("바꾼 덱이 브라우저 저장소의 방 상태에 담긴다", c and c["savedDeck"] == "marseille" and c["savedCardsLen"] == 3, c)
add("실시간 broadcast로 덱 변경이 함께 나간다", c and c["bcDeck"] == "marseille" and c["bcCardsLen"] == 3, c)
add("서버 room_chats에 table_cast로 덱이 함께 저장된다",
    c and c["insertMsgType"] == "table_cast" and c["insertDeck"] == "marseille" and c["insertCardsLen"] == 3, c)
add("덱 변경 안내가 한국어로 남는다", c and "마르세유" in (c["insertNotice"] or "") and "바꿨" in (c["insertNotice"] or ""), c)
add("방 안 덱 안내 문구가 지금 덱을 알려 준다", c and "마르세유" in (c["hint"] or ""), c)

d = res["내담자는 덱을 바꿀 수 없다(함수를 직접 불러도 막힌다)"]
add("내담자 기기에서 덱 변경 함수는 거절된다", d and d["ret"] is False, d)
add("내담자 기기에서 기본 덱 저장도 거절된다", d and d["retDefault"] is False, d)
add("내담자 기기의 덱은 유니버설 그대로다", d and d["deck"] == "universal" and d["activeDeckVar"] == "universal", d)
add("내담자 화면의 카드 보드·확대 모달 그림이 바뀌지 않는다",
    d and d["boardSame"] is True and d["modalSame"] is True and d["boardMarseille"] is False, d)
add("내담자 기기에는 덱 설정이 저장되지 않는다", d and d["stored"] is None, d)
add("내담자가 덱을 바꾸려 해도 방송·서버 기록이 나가지 않는다",
    d and d["broadcast"] == "no" and d["insert"] == "no" and d["serverCalls"] == 0, d)
add("내담자에게는 상담사·관리자 전용이라는 한국어 안내가 뜬다", d and "상담사" in (d["toasts"] or ""), d)

e = res["상담사가 바꾼 덱이 실시간 broadcast로 내담자 기기에 즉시 반영된다"]
add("상담사가 보낸 방 상태에 마르세유 덱이 담겨 있다", e and e["snapDeck"] == "marseille" and e["snapCardsLen"] == 3, e)
add("내담자 기기의 실시간 수신 핸들러가 등록된다", e and e["handlerReady"] is True, e)
add("동기화 전 내담자 기기는 유니버설 그림이다", e and e["beforeDeck"] == "universal" and e["beforeBoardRws"] is True, e)
add("방송을 받으면 내담자 기기 덱도 마르세유가 된다", e and e["deckAfter"] == "marseille" and e["activeDeckVar"] == "marseille", e)
add("내담자 카드 보드가 마르세유 그림으로 다시 그려진다",
    e and e["boardMarseille"] is True and e["boardRws"] is False, e)
add("내담자의 확대 보기도 마르세유 그림이 된다", e and e["modalMarseille"] is True, e)
add("동기화 뒤에도 카드 장수·뜻은 그대로다", e and e["drawnLen"] == 3 and e["meaningsKept"] is True, e)

f = res["서버에 남은 방 상태(덱 포함)로 다시 들어와도 덱이 이어진다"]
add("서버 방 상태의 덱을 받아들인다", f and f["deck"] == "marseille" and f["activeDeckVar"] == "marseille", f)
add("서버 방 상태로 그린 카드가 마르세유 그림이다",
    f and f["boardM00"] is True and f["boardC02"] is True and f["boardM21"] is True and f["boardRws"] is False, f)
add("서버 방 상태의 카드 장수·방향이 그대로 살아난다",
    f and f["drawnLen"] == 3 and f["spreadCount"] == 3 and f["reversals"] == "010", f)

g = res["덱 정보가 없는 예전 방 상태에서는 지금 덱을 그대로 지킨다"]
add("덱 정보가 없는 예전 상태는 지금 덱을 바꾸지 않는다", g and g["deck"] == "marseille", g)
add("예전 상태로 그린 카드도 지금 덱 그림으로 나온다",
    g and g["boardM03"] is True and g["boardRws03"] is False, g)

h = res["로비 기본 덱 설정이 저장되고 방을 열 때 이어진다"]
add("상담사가 고른 기본 덱이 저장된다", h and h["saved"] is True and h["stored"] == "marseille", h)
add("설정 읽기에서도 기본 덱이 마르세유로 나온다", h and h["cfgDeck"] == "marseille", h)
add("기본 덱을 고르면 화면 덱도 바로 마르세유가 된다", h and h["deck"] == "marseille" and h["activeDeckVar"] == "marseille", h)
add("로비에서 기본 덱을 고르는 것만으로는 방에 알리지 않는다", h and h["serverCalls"] == 0, h)

i = res["알 수 없는 덱 이름은 무시하고 유니버설로 둔다"]
add("없는 덱 이름으로 바꾸려 하면 거절된다", i and i["ret"] is False, i)
add("알 수 없는 값은 유니버설로 되돌아간다", i and i["fallback"] == "universal" and i["deck"] == "universal", i)
add("없는 덱 이름은 저장·방송되지 않는다", i and i["serverCalls"] == 0, i)

j = res["덱을 바꾸면 뽑힌 카드는 그대로 두고 해석 기준만 그 덱으로 바뀐다"]
add("덱을 바꿔도 카드 이름·키워드·분류가 그대로다", j and j["namesSame"] is True, j)
add("덱을 바꿔도 카드의 기본 뜻 데이터는 그대로다", j and j["meaningsSame"] is True, j)
add("덱을 바꾸면 상담사 종합 해석이 그 덱 기준으로 다시 그려진다",
    j and j["readingMar"] != j["readingBefore"] and j["readingDec"] != j["readingMar"], j)
add("마르세유 기준 리딩에는 원소·수 해석이, 본심 카드에는 사람 마음 해석이 담긴다",
    j and "마르세유 기준" in j["readingMar"] and "본심 카드 기준" in j["readingDec"]
    and "유니버셜 기준" in j["readingBefore"], j)
add("상담 중 덱을 되돌리면 종합 해석도 유니버설 기준으로 돌아온다",
    j and j["readingSameUni"] is True and "유니버셜 기준" in j["readingUni"], j)
add("카드 확대 해설도 덱 기준 문장으로 바뀐다",
    j and "정방향 · 마르세유 기준" in j["modalMar"] and "정방향 · 본심 카드 기준" in j["modalDec"]
    and j["modalUni"] == j["modalUniFirst"] and "정방향:" in j["modalUni"], j)
add("세 덱을 오간 뒤에는 화면 덱이 마지막에 고른 덱으로 남는다", j and j["deck"] == "universal", j)

k = res["상담 중 덱을 본심 카드로 바꾸면 뽑힌 카드·확대 모달 그림이 즉시 바뀐다"]
add("본심 카드는 바꾸기 전 보드·모달이 라이더-웨이트 그림이다", k and k["beforeBoard"] is True and k["beforeModal"] is True, k)
add("상담사가 덱을 바꾸면 덱 상태가 본심 카드가 된다", k and k["deck"] == "decameron" and k["activeDeckVar"] == "decameron", k)
add("이미 뽑혀 놓은 카드 보드가 본심 카드 자체 일러스트로 다시 그려진다",
    k and k["afterBoardDecameron"] is True and k["afterBoardCards"] is True and k["afterBoardRws"] is False and k["afterBoardMarseille"] is False, k)
add("확대 보기 모달도 본심 카드 그림으로 다시 그려진다",
    k and k["afterModalDecameron"] is True and k["afterModalRws"] is False, k)
add("본심 카드로 바꿔도 뽑힌 카드 장수·카드 id·뜻은 그대로다",
    k and k["drawnLen"] == 3 and k["idsSame"] is True and k["meaningsSame"] is True, k)
add("본심 카드 덱이 기본 덱으로도 저장된다", k and k["stored"] == "decameron", k)
add("본심 카드 덱이 브라우저 저장소의 방 상태에 담긴다",
    k and k["savedDeck"] == "decameron" and k["savedCardsLen"] == 3, k)
add("실시간 broadcast로 본심 카드 덱 변경이 함께 나간다",
    k and k["bcDeck"] == "decameron" and k["bcCardsLen"] == 3, k)
add("서버 room_chats에 table_cast로 본심 카드 덱이 함께 저장된다",
    k and k["insertMsgType"] == "table_cast" and k["insertDeck"] == "decameron" and k["insertCardsLen"] == 3, k)
add("본심 카드 덱 변경 안내가 한국어로 남는다",
    k and "본심 카드" in (k["insertNotice"] or "") and "바꿨" in (k["insertNotice"] or ""), k)
add("방 안 덱 안내 문구가 본심 카드를 알려 준다", k and "본심 카드" in (k["hint"] or "") and "자체 78장" in (k["hint"] or ""), k)

x = res["본심 카드 확대 모달·질문 리딩에 안내 한 줄·핵심 한 줄·말하기 예시가 붙는다"]
GUIDE = "본심 카드는 자체 78장이라 그림을 외우지 않아도 돼요. 아래 핵심 한 줄과 말하기 예시를 그대로 읽으시면 자연스러워요."
add("유니버셜 덱에서는 확대 모달의 본심 카드 안내·핵심·말하기 예시 칸이 숨겨진다",
    x and x["uniGuideHidden"] is True and x["uniCoreHidden"] is True and x["uniSayHidden"] is True, x)
add("유니버셜 덱 리딩에는 본심 카드 안내·핵심·말하기 예시가 붙지 않는다",
    x and GUIDE not in (x["readUni"] or "") and "핵심: " not in (x["readUni"] or "") and "이렇게 말해 보세요" not in (x["readUni"] or ""), (x or {}).get("readUni", "")[:300])
add("본심 카드 확대 모달 맨 위에 안내 한 줄이 보인다",
    x and x["m0"]["guideHidden"] is False and x["m0"]["guide"] == GUIDE, x and x["m0"])
add("본심 카드 확대 모달에 핵심 한 줄이 '핵심: …'로 눈에 띄게 붙는다",
    x and x["m0"]["coreHidden"] is False and x["m0"]["core"] == "핵심: 놓기 싫어서 붙잡고 있는 쪽", x and x["m0"])
add("본심 카드 확대 모달에 '이렇게 말해 보세요' 한 줄 코멘트가 붙는다",
    x and x["m0"]["sayHidden"] is False and "「" in x["m0"]["say"] and "좋아서가 아니라 놓기 싫어서 붙잡고 있는 자리예요" in x["m0"]["say"], x and x["m0"])
add("본심 카드 확대 모달 해설·키워드 줄은 '본심 카드 기준'으로 나온다",
    x and x["m0"]["meaning"].startswith("정방향 · 본심 카드 기준: ") and x["m0"]["keywords"].endswith(" · 본심 카드 기준"), x and x["m0"])
add("역방향 마이너 카드에도 핵심 한 줄과 말하기 예시가 나온다",
    x and x["m1"]["core"] == "핵심: 자존심을 삼키고 속으로 앓는 장면"
    and "하고 싶은 말을 삼켜 속으로만 앓는 장면이에요" in x["m1"]["say"]
    and x["m1"]["meaning"].startswith("역방향 · 본심 카드 기준: "), x and x["m1"])
add("질문 리딩 패널 맨 위에 본심 카드 안내 한 줄이 보인다",
    x and GUIDE in (x["readDec"] or ""), (x or {}).get("readDec", "")[:400])
add("질문 리딩 카드별 이야기에 핵심 한 줄이 '핵심: …'로 눈에 띄게 붙는다",
    x and "핵심: 놓기 싫어서 붙잡고 있는 쪽" in (x["readDec"] or "") and "핵심: 자존심을 삼키고 속으로 앓는 장면" in (x["readDec"] or ""), (x or {}).get("readDec", "")[:600])
add("질문 리딩 카드별 이야기에 '이렇게 말해 보세요' 한 줄 코멘트가 붙는다",
    x and "이렇게 말해 보세요" in (x["readDec"] or "")
    and "「좋아서가 아니라 놓기 싫어서 붙잡고 있는 자리예요." in (x["readDec"] or "")
    and "「하고 싶은 말을 삼켜 속으로만 앓는 장면이에요." in (x["readDec"] or "")
    and "「아직 규칙도 순서도 없이 마음이 먼저 튀어나온 첫 장면이에요." in (x["readDec"] or ""), (x or {}).get("readDec", "")[:900])
add("본심 카드를 벗어나면 확대 모달의 본심 카드 안내·핵심·말하기 예시 칸이 다시 숨겨진다",
    x and x["uniGuideAfter"] is True and x["uniCoreAfter"] is True and x["uniSayAfter"] is True, x)

l = res["상담 중 유니버셜·본심 카드·마르세유를 오가며 자유롭게 전환한다"]
add("본심 카드로 바꾸면 보드·모달이 본심 카드 그림이 된다",
    l and l["decDeck"] == "decameron" and l["decBoard"] is True and l["decNoRws"] is True, l)
add("이어서 마르세유로 바꾸면 본심 카드 그림이 남지 않고 마르세유로 바뀐다",
    l and l["marDeck"] == "marseille" and l["marBoard"] is True and l["marNoDec"] is True, l)
add("다시 유니버셜로 바꾸면 라이더-웨이트 그림으로 돌아온다",
    l and l["uniDeck"] == "universal" and l["uniBoard"] is True and l["uniNoDec"] is True and l["uniNoMar"] is True, l)
add("세 덱을 오가도 뽑힌 카드와 서버 기록이 그대로 유지된다",
    l and l["drawnLen"] == 3 and l["idsOk"] is True and l["insertCount"] == 3 and l["stored"] == "universal", l)

m = res["내담자는 본심 카드 덱으로 바꿀 수 없다(함수를 직접 불러도 막힌다)"]
add("내담자 기기에서 본심 카드 덱 변경 함수는 거절된다", m and m["ret"] is False, m)
add("내담자 기기에서 본심 카드 기본 덱 저장도 거절된다", m and m["retDefault"] is False, m)
add("내담자 기기의 덱은 유니버설 그대로다", m and m["deck"] == "universal" and m["activeDeckVar"] == "universal", m)
add("내담자 화면의 카드 보드·확대 모달 그림이 바뀌지 않는다",
    m and m["boardSame"] is True and m["modalSame"] is True and m["boardDecameron"] is False, m)
add("내담자 기기에는 본심 카드 덱 설정이 저장되지 않는다", m and m["stored"] is None, m)
add("내담자가 본심 카드 덱을 바꾸려 해도 방송·서버 기록이 나가지 않는다",
    m and m["broadcast"] == "no" and m["insert"] == "no" and m["serverCalls"] == 0, m)
add("내담자에게는 상담사·관리자 전용이라는 한국어 안내가 뜬다", m and "상담사" in (m["toasts"] or ""), m)

n = res["상담사가 바꾼 본심 카드 덱이 실시간 broadcast로 내담자 기기에 즉시 반영된다"]
add("상담사가 보낸 방 상태에 본심 카드 덱이 담겨 있다", n and n["snapDeck"] == "decameron" and n["snapCardsLen"] == 3, n)
add("내담자 기기의 실시간 수신 핸들러가 등록된다", n and n["handlerReady"] is True, n)
add("동기화 전 내담자 기기는 유니버설 그림이다", n and n["beforeDeck"] == "universal" and n["beforeBoardRws"] is True, n)
add("방송을 받으면 내담자 기기 덱도 본심 카드가 된다", n and n["deckAfter"] == "decameron" and n["activeDeckVar"] == "decameron", n)
add("내담자 카드 보드가 본심 카드 그림으로 다시 그려진다",
    n and n["boardDecameron"] is True and n["boardCards"] is True and n["boardRws"] is False, n)
add("내담자의 확대 보기도 본심 카드 그림이 된다", n and n["modalDecameron"] is True, n)
add("동기화 뒤에도 카드 장수·뜻은 그대로다", n and n["drawnLen"] == 3 and n["meaningsKept"] is True, n)

o = res["서버에 남은 방 상태(본심 카드 덱 포함)로 다시 들어와도 덱이 이어진다"]
add("서버 방 상태의 본심 카드 덱을 받아들인다", o and o["deck"] == "decameron" and o["activeDeckVar"] == "decameron", o)
add("서버 방 상태로 그린 카드가 본심 카드 그림이다",
    o and o["boardMaj0"] is True and o["boardCups02"] is True and o["boardPents14"] is True
    and o["boardRws"] is False and o["boardMarseille"] is False, o)
add("서버 방 상태의 카드 장수·방향이 그대로 살아난다",
    o and o["drawnLen"] == 3 and o["spreadCount"] == 3 and o["reversals"] == "010", o)

p = res["로비 기본 덱 설정으로 본심 카드를 고르면 저장되고 방을 열 때 이어진다"]
add("상담사가 고른 기본 덱 본심 카드가 저장된다", p and p["saved"] is True and p["stored"] == "decameron", p)
add("설정 읽기에서도 기본 덱이 본심 카드로 나온다", p and p["cfgDeck"] == "decameron", p)
add("기본 덱을 고르면 화면 덱도 바로 본심 카드가 된다", p and p["deck"] == "decameron" and p["activeDeckVar"] == "decameron", p)
add("설정 요약줄에도 본심 카드가 표시된다", p and p["label"] == "본심 카드" and p["summaryHas"] is True, p)
add("로비에서 기본 덱을 고르는 것만으로는 방에 알리지 않는다", p and p["serverCalls"] == 0, p)

# ── HTML 구조 정적 점검 ────────────────────────────────────────────────
add("상담방에 덱 선택 줄(#roomDeckStyleBar)이 있다", 'id="roomDeckStyleBar"' in html)
bar_start = html.find('id="roomDeckStyleBar"')
bar_end = html.find('roomQueuePanel', bar_start)
bar_html = html[bar_start:bar_end] if bar_start > 0 else ''
add("상담방 덱 버튼 세 개가 유니버셜·마르세유·본심 카드를 부른다",
    "app.setLiveDeckStyle('universal')" in bar_html and "app.setLiveDeckStyle('marseille')" in bar_html
    and "app.setLiveDeckStyle('decameron')" in bar_html and bar_html.count('deck-style-btn') == 3, bar_html[:600])
add("상담방 덱 버튼 세 개가 한 줄(inline-flex flex-nowrap)로 깔끔하게 묶여 있다",
    bar_html.find('inline-flex flex-nowrap items-center') > 0
    and bar_html.find('inline-flex flex-nowrap items-center') < bar_html.find("setLiveDeckStyle('universal')")
    and bar_html.find("setLiveDeckStyle('decameron')") < bar_html.find('상담사·관리자 전용')
    and 'whitespace-nowrap' in bar_html, bar_html[:600])
add("상담방 덱 줄에 상담사·관리자 전용 표시가 있다", "상담사·관리자 전용" in bar_html)

apply_start = html.find("applyRoomRoleLayout() {")
apply_end = html.find("applyLocalRoomStatus", apply_start)
apply_html = html[apply_start:apply_end]
add("역할 배치에서 덱 선택 줄을 내담자에게 숨긴다",
    apply_start > 0 and "deckBar.classList.toggle('hidden', isClient)" in apply_html)

live_start = html.find("setLiveDeckStyle(key) {")
live_end = html.find("renderDeckStyleButtons", live_start)
live_html = html[live_start:live_end]
add("덱 변경 함수가 내담자 호출을 막는다",
    live_start > 0 and "if (this.isClientUser())" in live_html and "return false;" in live_html)
add("덱 변경 함수가 방 전체에 publishWholeTable로 알린다", live_start > 0 and "publishWholeTable" in live_html)
add("덱 변경 함수가 방송 전에 한국어 안내 문구를 만든다", live_start > 0 and "카드 덱" in live_html and "바꿨습니다" in live_html and "deckStyleLabel" in live_html)

snap_start = html.find("makeTableSnapshot(detailIdx")
snap_end = html.find("applyWholeTableState", snap_start)
add("방 상태 스냅숏에 덱 종류가 담긴다",
    snap_start > 0 and "deck: normalizeDeckStyle(this.deckStyle)" in html[snap_start:snap_end])

apply_state_start = html.find("applyWholeTableState(tableObj) {")
apply_state_end = html.find("pullSavedTableCast", apply_state_start)
apply_state_html = html[apply_state_start:apply_state_end]
add("받은 방 상태로 덱도 함께 적용한다", "applyDeckStyle(tableObj.deck)" in apply_state_html)
add("덱 적용이 카드 다시 그리기보다 먼저다",
    apply_state_html.find("applyDeckStyle(tableObj.deck)") < apply_state_html.find("Array.isArray(tableObj.cards)"))

add("카드 그림 HTML이 지금 덱 그림을 골라 쓴다", "cardImageForDeck(card, deckKey" in html and "buildCardArtworkHtml" in html)
add("cardImageForDeck이 본심 카드일 때 card.imgDecameron을 돌려준다",
    "card.imgDecameron || card.imgUniversal" in html
    and "imgDecameron: DECAMERON_ART_BASE + m.id + '.webp'" in html
    and "imgDecameron: DECAMERON_ART_BASE + id + '.webp'" in html)
add("로비 설정에 기본 덱 선택 세 가지가 있다",
    "app.setDefaultDeck('universal')" in html and "app.setDefaultDeck('marseille')" in html
    and "app.setDefaultDeck('decameron')" in html
    and html.count('data-deck="decameron"') >= 2 and html.count('data-deck="universal"') >= 2
    and html.count('data-deck="marseille"') >= 2)
add("로비 기본 덱이 본심 카드 선택지를 포함해 세 개 grid로 배치된다",
    'grid grid-cols-3 gap-2' in html and html.find("setDefaultDeck('decameron')") < html.find('방을 열 때 이 덱 그림으로 시작하고'))
add("로비 설정 안내 문구에 본심 카드가 반영된다",
    '유니버셜·마르세유·본심 카드 중 골라 바꿀 수 있어요' in html)
add("로비 설정 기본 덱 저장은 localStorage에 남는다",
    "localStorage.setItem('arcana_deck_style', style)" in html)
add("방을 열 때 저장한 기본 덱을 적용한다", "this.applyDeckStyle(this.getCounselorSettings().deck)" in html)
add("마르세유 그림은 장 도달 1701년 덱 파일 규칙을 쓴다", "Jean Dodal M" in html and "Jean Dodal ' + suit.marseillePrefix" in html)
add("본심 카드 덱 정의는 자체 78장 카드임을 밝히고 asset 경로를 쓴다",
    "{ key: 'decameron', label: '본심 카드', desc: '본심 카드 · 직설 본심 리딩 (자체 78장)'" in html
    and "assets/decameron/" in html and ".webp" in html)
add("화면 표시 문자열에 '데카메론'·'본심 타로'가 남아 있지 않다",
    "데카메론" not in html and "본심 타로" not in html)
add("본심 카드 안내 한 줄이 앱에 들어 있다",
    "본심 카드는 자체 78장이라 그림을 외우지 않아도 돼요. 아래 핵심 한 줄과 말하기 예시를 그대로 읽으시면 자연스러워요." in html)
add("확대 모달에 안내 한 줄·핵심 한 줄·말하기 예시 칸이 있다",
    'id="detailCardGuide"' in html and 'id="detailCardCoreBox"' in html and 'id="detailCardSayBox"' in html
    and 'id="detailCardCore"' in html and 'id="detailCardSay"' in html)
add("본심 카드 말하기 예시 표(메이저 카드별·마이너 수×결)가 앱에 들어 있다",
    "DECAMERON_MAJOR_SAY" in html and "DECAMERON_RANK_SAY" in html and "DECAMERON_SUIT_SAY" in html)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest and rest[0] is not None:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print("\n총 %d개 · 실패 %d개" % (len(checks), fails))
sys.exit(1 if fails else 0)
