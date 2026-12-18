# -*- coding: utf-8 -*-
# 방 꾸미기 — 상담사 카드 일러스트(로비 상담방 카드) 앱 로직 자체 점검
#   사용법: python3 supabase/테스트_상담사_카드_일러스트_앱로직.py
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
    if (fake.rpcResult && typeof fake.rpcResult === 'function') return Promise.resolve(fake.rpcResult(name, args));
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
function findRpcs(name) {
  var out = [];
  for (var i = 0; i < fake.calls.length; i++) {
    var c = fake.calls[i];
    if (c.kind === 'rpc' && c.name === name) out.push(c);
  }
  return out;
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
// ── 파일 읽기·그림(canvas) 압축 흉내내기 ────────────────────────────────
var FileReader = function () {
  var self = this;
  self.result = '';
  self.onload = null;
  self.onerror = null;
  self.readAsDataURL = function (file) {
    Promise.resolve().then(function () {
      if (!file || file.__fail) { if (self.onerror) self.onerror(); return; }
      self.result = file.__dataUrl || '';
      if (self.onload) self.onload();
    });
  };
};

var fakeImage = { w: 1600, h: 1200, fail: false };
var fakeCanvasLog = { toDataURL: [], drawImage: [] };
var fakeCanvasState = { forceType: '', fail: false, maxLen: 0, k: 0 };
var FakeImage = function () {
  var self = this;
  self.width = 0; self.height = 0; self.naturalWidth = 0; self.naturalHeight = 0;
  self.onload = null; self.onerror = null; self._src = '';
  Object.defineProperty(self, 'src', {
    set: function (v) {
      self._src = v;
      Promise.resolve().then(function () {
        if (fakeImage.fail) { if (self.onerror) self.onerror(); return; }
        self.width = self.naturalWidth = fakeImage.w;
        self.height = self.naturalHeight = fakeImage.h;
        if (self.onload) self.onload();
      });
    },
    get: function () { return self._src; }
  });
};
window.Image = FakeImage;

function makeFakeCanvas() {
  var canvas = {
    width: 0, height: 0,
    getContext: function () {
      return {
        drawImage: function (img, x, y, w, h) { fakeCanvasLog.drawImage.push({ w: w, h: h }); }
      };
    },
    toDataURL: function (type, q) {
      fakeCanvasLog.toDataURL.push({ type: type, q: q === undefined ? null : q, w: canvas.width, h: canvas.height });
      if (fakeCanvasState.forceType) type = fakeCanvasState.forceType;
      if (fakeCanvasState.fail) throw new Error('toDataURL fail');
      var k = fakeCanvasState.k || (type === 'image/webp' ? 0.5 : 0.4);
      var len = Math.max(32, Math.round(canvas.width * canvas.height * (q || 0.92) * k));
      if (fakeCanvasState.maxLen && len > fakeCanvasState.maxLen) len = fakeCanvasState.maxLen;
      var prefix = 'data:' + type + ';base64,';
      return prefix + 'A'.repeat(len);
    }
  };
  return canvas;
}
var _origCreateElement = document.createElement;
document.createElement = function (tag) {
  return String(tag || '').toLowerCase() === 'canvas' ? makeFakeCanvas() : _origCreateElement(tag);
};

var SMALL_ART = 'data:image/png;base64,' + 'A'.repeat(200);
function artFile(dataUrl, type) {
  return { name: 'face.png', type: type || 'image/png', size: 1234, __dataUrl: dataUrl };
}
function resetCardArt() {
  try { localStorage.removeItem('arcana_counselor_card_art'); } catch (e) {}
  app.counselorCardArt = '';
  app.selectedBgImage = '';
  app.selectedBgStyle = 'linear-gradient(135deg, #FDFBF7 0%, #F7F3FC 55%, #FDF4F7 100%)';
  fakeImage.w = 1600; fakeImage.h = 1200; fakeImage.fail = false;
  fakeCanvasState.forceType = ''; fakeCanvasState.fail = false; fakeCanvasState.maxLen = 0; fakeCanvasState.k = 0;
  fakeCanvasLog.toDataURL.length = 0; fakeCanvasLog.drawImage.length = 0;
  window.Image = FakeImage;
  document.createElement = function (tag) {
    return String(tag || '').toLowerCase() === 'canvas' ? makeFakeCanvas() : _origCreateElement(tag);
  };
}
function setupCounselorLobby() {
  app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0 }];
  app.state.currentUser = 'u-host';
  app.state.rooms = [
    { id: 'room-mine', title: '내 상담방', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' },
    { id: 'room-other', title: '남의 상담방', hostName: '다른상담사', hostId: 'u-other', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
  ];
  app.currentRoomId = null;
  setRoomOwnerKey('room-mine', 'owner-key-mine-0123456789');
  setRoomOwnerKey('room-other', 'owner-key-other-0123456789');
}
function setupClientLobby() {
  app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 10 }];
  app.state.currentUser = 'u-client';
  app.state.rooms = [
    { id: 'room-art-on', title: '유진 대표의 연애 리딩', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: 'data:image/jpeg;base64,BBB', cardArt: SMALL_ART, status: 'counseling', statusAt: new Date().toISOString() },
    { id: 'room-plain', title: '기본 카드 방', hostName: '다른상담사', hostId: 'u-other', category: '종합 타로', price: 30, uprightOnly: true, bgStyle: 'linear-gradient(135deg, #FDFBF7 0%, #F7F3FC 55%, #FDF4F7 100%)', bgImage: 'data:image/jpeg;base64,CCC', cardArt: '', status: 'waiting', statusAt: '' }
  ];
  app.currentRoomId = null;
}
"""

SCENARIOS = {
    "카드 일러스트를 올리면 압축 저장되고 미리보기·설정 요약에 반영된다": r"""
reset(); resetCardArt(); setupCounselorLobby();
app.applyCounselorSettings();
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [artFile(SMALL_ART)] } }).then(function (ok) {
  var art = localStorage.getItem('arcana_counselor_card_art');
  var cfg = app.getCounselorSettings();
  var preview = el('cardArtPreview');
  var summary = el('counselorSettingsSummary').textContent;
  globalThis.__res = {
    ok: ok,
    artIsWebp: String(art || '').indexOf('data:image/webp;base64,') === 0,
    artLen: String(art || '').length,
    artFits: String(art || '').length <= CARD_ART_TARGET_CHARS,
    cfgArt: cfg.cardArt === art,
    previewHasArt: String(preview.style.backgroundImage || '').indexOf(art || 'NONE') !== -1,
    previewCover: preview.style.backgroundSize === 'cover',
    previewCenter: preview.style.backgroundPosition === 'center',
    shadeShown: !el('cardArtPreviewShade').classList.contains('hidden'),
    statusText: el('cardArtStatus').textContent,
    summaryHasArt: summary.indexOf('일러스트') !== -1,
    saveStored: true,
    toasts: logs.slice(),
    rpcNames: fake.calls.filter(function (c) { return c.kind === 'rpc'; }).map(function (c) { return c.name + ':' + c.args.p_room_id + ':' + (c.args.p_card_art === art); })
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "업로드 즉시 내 상담방 카드에 반영되고 서버 함수 arcana_set_room_card_art 를 부른다": r"""
reset(); resetCardArt(); setupCounselorLobby();
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [artFile(SMALL_ART)] } }).then(function (ok) {
  var art = localStorage.getItem('arcana_counselor_card_art');
  var mine = app.state.rooms[0];
  var other = app.state.rooms[1];
  var rpcs = findRpcs('arcana_set_room_card_art');
  var html = el('roomListGrid').innerHTML;
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY)); } catch (e) {}
  var savedMine = saved && saved.rooms ? saved.rooms.filter(function (r) { return r.id === 'room-mine'; })[0] : null;
  globalThis.__res = {
    ok: ok,
    mineArt: mine.cardArt === art,
    otherArt: other.cardArt === '',
    rpcCount: rpcs.length,
    rpcRoom: rpcs.length ? rpcs[0].args.p_room_id : '',
    rpcKey: rpcs.length ? rpcs[0].args.p_owner_key : '',
    rpcArtSame: rpcs.length ? rpcs[0].args.p_card_art === art : false,
    savedMineArt: !!(savedMine && savedMine.cardArt === art),
    lobbyHasArtUrl: html.indexOf('url(\'' + art + '\')') !== -1,
    lobbyHasClass: html.indexOf('card-art-card') !== -1,
    lobbyFogPresent: html.indexOf('linear-gradient(rgba(255,255,255,0.78), rgba(255,255,255,0.88))') !== -1,
    lobbyHasTitle: html.indexOf('내 상담방') !== -1,
    lobbyHasLeader: html.indexOf('리더:') !== -1,
    lobbyHasEnterBtn: html.indexOf('1:1 타로 상담방 입장하기') !== -1,
    lobbyHasBadge: html.indexOf('대기중') !== -1,
    lobbyCover: html.indexOf('background-size: cover; background-position: center;') !== -1,
    lobbyShade: html.indexOf('rgba(16,10,22,0.44)') !== -1,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "지우기를 누르면 저장이 비워지고 열린 방도 기본 카드로 돌아가며 서버에 빈 값이 간다": r"""
reset(); resetCardArt(); setupCounselorLobby();
localStorage.setItem('arcana_counselor_card_art', SMALL_ART);
app.state.rooms[0].cardArt = SMALL_ART;
app.counselorCardArt = SMALL_ART;
app.applyCounselorSettings();
var beforeShown = !el('cardArtPreviewShade').classList.contains('hidden');
globalThis.__done = false;
app.clearCardArt().then(function (ok) {
  var rpcs = findRpcs('arcana_set_room_card_art');
  var html = el('roomListGrid').innerHTML;
  globalThis.__res = {
    ok: ok,
    beforeShown: beforeShown,
    storedAfter: localStorage.getItem('arcana_counselor_card_art'),
    cfgArt: app.getCounselorSettings().cardArt,
    mineArt: app.state.rooms[0].cardArt,
    rpcCount: rpcs.length,
    rpcArt: rpcs.length ? rpcs[0].args.p_card_art : null,
    lobbyHasClass: html.indexOf('card-art-card') !== -1,
    lobbyHasArt: html.indexOf('url(\'' + SMALL_ART + '\')') !== -1,
    previewBg: el('cardArtPreview').style.backgroundImage,
    shadeHidden: el('cardArtPreviewShade').classList.contains('hidden'),
    statusText: el('cardArtStatus').textContent,
    summaryHasArt: el('counselorSettingsSummary').textContent.indexOf('일러스트') !== -1,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "방을 새로 개설하면 저장해 둔 카드 일러스트가 함께 서버에 저장된다": r"""
reset(); resetCardArt(); setupCounselorLobby();
localStorage.setItem('arcana_counselor_card_art', SMALL_ART);
app.enterRoom = function () { app._entered = true; };
el('roomTitleInput').value = '새 상담방';
el('roomCategoryInput').value = '연애·재회';
el('roomPriceInput').value = '40';
globalThis.__done = false;
app.createCounselorRoom({ preventDefault: function () {} }).then(function () {
  var rpcs = findRpcs('arcana_create_room');
  var payload = rpcs.length ? rpcs[0].args.p_room : null;
  var newRoom = app.state.rooms[0];
  globalThis.__res = {
    rpcCount: rpcs.length,
    payloadArtSame: !!(payload && payload.card_art === SMALL_ART),
    roomArtSame: !!(newRoom && newRoom.cardArt === SMALL_ART),
    roomIdPrefix: newRoom && newRoom.id ? newRoom.id.indexOf('room-') : -1,
    keyLen: rpcs.length ? String(rpcs[0].args.p_owner_key || '').length : 0,
    entered: !!app._entered,
    ownerKeySaved: newRoom ? !!getRoomOwnerKey(newRoom.id) : false
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "내담자 로비에서 일러스트 카드·상태 배지·상태 알림 버튼이 정상 동작한다": r"""
reset(); resetCardArt(); setupClientLobby();
app.renderLobby();
var html = el('roomListGrid').innerHTML;
var artCount = html.split('card-art-card').length - 1;
app.notifyRoomStatus('room-art-on');
var toastOn = logs[logs.length - 1] || '';
app.notifyRoomStatus('room-plain');
var toastOff = logs[logs.length - 1] || '';
globalThis.__res = {
  artCount: artCount,
  artUrlInHtml: html.indexOf('url(\'' + SMALL_ART + '\')') !== -1,
  artCover: html.indexOf('background-size: cover; background-position: center;') !== -1,
  artTitleWhite: html.indexOf('font-bold text-white mb-1 keep-all') !== -1,
  artLeaderWhite: html.indexOf('<strong class="text-white">유진</strong>') !== -1,
  artShade: html.indexOf('rgba(16,10,22,0.72)') !== -1,
  statusBadgeOn: html.indexOf('● 상담 중') !== -1,
  statusBadgeOff: html.indexOf('대기중') !== -1,
  clientNotifyOnBtn: html.indexOf('● 현재 상담 중 (상태 알림)') !== -1 && html.indexOf("app.notifyRoomStatus('room-art-on')") !== -1,
  clientNotifyOffBtn: html.indexOf('○ 현재 대기 중 (상태 알림)') !== -1 && html.indexOf("app.notifyRoomStatus('room-plain')") !== -1,
  clientNoDirectEnter: html.indexOf("app.enterRoom('room-art-on')") === -1,
  plainFogStill: html.indexOf('linear-gradient(rgba(255,255,255,0.78), rgba(255,255,255,0.88))') !== -1,
  plainTitleDark: html.indexOf('text-[#2D2430]') !== -1,
  toastOn: toastOn,
  toastOff: toastOff
};
""",
    "서버에서 받은 card_art 가 로비에 반영되고 이상한 값은 버린다": r"""
reset(); resetCardArt();
app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 10 }];
app.state.currentUser = 'u-client';
fake.selectRows = [
  { id: 'room-cloud', title: '서버 방', host_name: '유진', host_id: 'u-host', category: '연애·재회', price: 50, upright_only: false, spreads: '3', bg_style: '#fff', bg_image: '', card_art: SMALL_ART, status: 'waiting', status_at: null, created_at: '' },
  { id: 'room-plain', title: '기본 방', host_name: '다른상담사', host_id: 'u-other', category: '종합 타로', price: 30, upright_only: false, spreads: '3', bg_style: '#eee', bg_image: '', card_art: '', status: 'waiting', status_at: null, created_at: '' },
  { id: 'room-evil', title: '이상한 방', host_name: '누군가', host_id: 'u-evil', category: '종합 타로', price: 10, upright_only: false, spreads: '3', bg_style: '#ddd', bg_image: '', card_art: "data:image/png;base64,AAA'); background:url(evil", status: 'waiting', status_at: null, created_at: '' }
];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  var cloud = app.state.rooms.filter(function (r) { return r.id === 'room-cloud'; })[0] || {};
  var evil = app.state.rooms.filter(function (r) { return r.id === 'room-evil'; })[0] || {};
  var html = el('roomListGrid').innerHTML;
  globalThis.__res = {
    cloudArt: cloud.cardArt === SMALL_ART,
    evilArt: evil.cardArt,
    htmlHasArt: html.indexOf('url(\'' + SMALL_ART + '\')') !== -1,
    htmlHasEvil: html.indexOf('url(evil') !== -1 || html.indexOf('background:url(') !== -1,
    artCards: html.split('card-art-card').length - 1,
    roomCount: app.state.rooms.length,
    saved: localStorage.getItem(STORAGE_KEY).indexOf(SMALL_ART) !== -1
  };
  globalThis.__done = true;
});
""",
    "내담자·남의 기기는 카드 일러스트를 올리거나 지우거나 방에 반영하지 못한다": r"""
reset(); resetCardArt();
app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 10 }];
app.state.currentUser = 'u-client';
app.state.rooms = [
  { id: 'room-art-on', title: '유진 대표의 연애 리딩', hostName: '유진', hostId: 'u-host', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
];
app.counselorCardArt = '';
globalThis.__done = false;
Promise.all([
  app.handleCardArtUpload({ target: { files: [artFile(SMALL_ART)] } }),
  app.clearCardArt(),
  app.setCounselorCardArt(SMALL_ART, 'upload'),
  app.applyCardArtToOpenRooms(SMALL_ART)
]).then(function (r) {
  globalThis.__res = {
    upload: r[0],
    clear: r[1],
    set: r[2],
    apply: r[3],
    stored: localStorage.getItem('arcana_counselor_card_art'),
    rpcCount: findRpcs('arcana_set_room_card_art').length,
    roomArt: app.state.rooms[0].cardArt,
    compressed: false,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담사는 남의 방 카드를 건드리지 않고 자기 방만 바꾼다": r"""
reset(); resetCardArt(); setupCounselorLobby();
globalThis.__done = false;
app.setCounselorCardArt(SMALL_ART, 'upload').then(function (ok) {
  var rpcs = findRpcs('arcana_set_room_card_art');
  var html = el('roomListGrid').innerHTML;
  globalThis.__res = {
    ok: ok,
    rpcCount: rpcs.length,
    rpcRoom: rpcs.length ? rpcs[0].args.p_room_id : '',
    mineArt: app.state.rooms[0].cardArt === SMALL_ART,
    otherArt: app.state.rooms[1].cardArt,
    htmlArtCards: html.split('card-art-card').length - 1,
    toasts: logs.slice()
  };
  globalThis.__done = true;
});
""",
    "관리자는 어느 방이든 카드 일러스트를 바꾸고 이상한 그림 값은 저장하지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby();
app.state.users = [{ id: 'u-admin', name: '대표 관리자', role: 'admin', coins: 0 }];
app.state.currentUser = 'u-admin';
globalThis.__done = false;
app.setCounselorCardArt(SMALL_ART, 'upload').then(function (ok) {
  var rpcs = findRpcs('arcana_set_room_card_art');
  var rooms = rpcs.map(function (c) { return c.args.p_room_id; }).sort().join(',');
  var bothLocal = app.state.rooms.every(function (r) { return r.cardArt === SMALL_ART; });
  return app.setCounselorCardArt("data:image/png;base64,AAA'); background:url(evil", 'upload').then(function (ok2) {
    var rpcs2 = findRpcs('arcana_set_room_card_art');
    var last = rpcs2[rpcs2.length - 1];
    globalThis.__res = {
      ok: ok,
      rpcCount: rpcs.length,
      rooms: rooms,
      bothLocal: bothLocal,
      ok2: ok2,
      storedAfterBad: localStorage.getItem('arcana_counselor_card_art'),
      badSentAsEmpty: !!(last && last.args.p_card_art === ''),
      localCleared: app.state.rooms.every(function (r) { return r.cardArt === ''; }),
      isSafeCheck: isSafeCardArt(SMALL_ART) === true && isSafeCardArt('javascript:alert(1)') === false
    };
    globalThis.__done = true;
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "큰 사진은 가로 720px 로 줄이고 약 120KB(17만 자) 이하가 될 때까지 품질을 낮춘다": r"""
reset(); resetCardArt();
fakeImage.w = 1600; fakeImage.h = 1200; fakeCanvasState.k = 0.6;
globalThis.__done = false;
app.compressCardArtImage(artFile(SMALL_ART)).then(function (url) {
  var calls = fakeCanvasLog.toDataURL.slice();
  var draw = fakeCanvasLog.drawImage.slice();
  globalThis.__res = {
    isWebp: String(url).indexOf('data:image/webp;base64,') === 0,
    len: String(url).length,
    fits: String(url).length <= CARD_ART_TARGET_CHARS,
    safe: isSafeCardArt(url),
    drawnW: draw.length ? draw[0].w : 0,
    drawnH: draw.length ? draw[0].h : 0,
    firstType: calls.length ? calls[0].type : '',
    firstW: calls.length ? calls[0].w : 0,
    firstH: calls.length ? calls[0].h : 0,
    qualities: calls.map(function (c) { return c.q; }),
    tries: calls.length
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "canvas 를 쓸 수 없으면 원본을 한도 안에서만 쓰고 큰 파일은 안내한다": r"""
reset(); resetCardArt();
window.Image = undefined;
var bigArt = 'data:image/png;base64,' + 'A'.repeat(180000);
globalThis.__done = false;
app.compressCardArtImage(artFile(SMALL_ART)).then(function (smallUrl) {
  return app.compressCardArtImage(artFile(bigArt)).then(function () {
    return { smallOk: smallUrl === SMALL_ART, bigBlocked: false, bigMsg: '' };
  }, function (e) {
    return { smallOk: smallUrl === SMALL_ART, bigBlocked: true, bigMsg: String(e && e.message ? e.message : e) };
  });
}).then(function (o) {
  globalThis.__res = o;
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "그림이 아닌 파일은 올리지 않고 안내한다": r"""
reset(); resetCardArt(); setupCounselorLobby();
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [artFile('data:text/plain;base64,AAAA', 'text/plain')] } }).then(function (ok) {
  globalThis.__res = {
    ok: ok,
    stored: localStorage.getItem('arcana_counselor_card_art'),
    rpcCount: findRpcs('arcana_set_room_card_art').length,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "저장된 카드 일러스트는 페이지를 다시 열어도 설정 미리보기에 그대로 뜬다": r"""
reset(); resetCardArt();
app.state.users = [{ id: 'u-host', name: '유진', role: 'counselor', coins: 0 }];
app.state.currentUser = 'u-host';
app.state.rooms = [];
localStorage.setItem('arcana_counselor_card_art', SMALL_ART);
app.applyCounselorSettings();
var preview = el('cardArtPreview');
globalThis.__res = {
  cfgArt: app.getCounselorSettings().cardArt === SMALL_ART,
  previewHasArt: String(preview.style.backgroundImage || '').indexOf(SMALL_ART) !== -1,
  shadeShown: !el('cardArtPreviewShade').classList.contains('hidden'),
  statusText: el('cardArtStatus').textContent,
  titleWhite: el('cardArtPreviewTitle').classList.contains('text-white'),
  summaryHasArt: el('counselorSettingsSummary').textContent.indexOf('일러스트') !== -1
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


a = res["카드 일러스트를 올리면 압축 저장되고 미리보기·설정 요약에 반영된다"]
add("상담사가 올린 카드 일러스트가 압축되어 저장된다",
    a and a["ok"] is True and a["artIsWebp"] is True and a["artLen"] <= 170000 and a["artFits"] is True, a)
add("설정 읽기(getCounselorSettings)에 cardArt 로 돌아온다", a and a["cfgArt"] is True, a)
add("미리보기 박스에 일러스트가 꽉 차게(cover·center) 들어간다",
    a and a["previewHasArt"] is True and a["previewCover"] is True and a["previewCenter"] is True, a)
add("미리보기 위에 어둠 그라데이션과 안내 문구가 바뀐다",
    a and a["shadeShown"] is True and "일러스트" in a["statusText"], a)
add("설정 요약줄에 일러스트가 표시된다", a and a["summaryHasArt"] is True, a)
add("업로드하면 열린 내 상담방에 바로 반영한다는 한국어 안내가 뜬다",
    a and any("상담사 카드 일러스트를 저장했습니다" in t for t in a["toasts"]), a)

b = res["업로드 즉시 내 상담방 카드에 반영되고 서버 함수 arcana_set_room_card_art 를 부른다"]
add("업로드 즉시 내 상담방의 cardArt 가 바뀐다", b and b["ok"] is True and b["mineArt"] is True, b)
add("남의 방 카드 일러스트는 그대로 둔다", b and b["otherArt"] is True, b)
add("서버 함수 arcana_set_room_card_art 를 내 방에만 1번 부른다",
    b and b["rpcCount"] == 1 and b["rpcRoom"] == "room-mine", b)
add("서버 함수에 이 기기의 방 열쇠와 같은 일러스트를 보낸다",
    b and b["rpcKey"] == "owner-key-mine-0123456789" and b["rpcArtSame"] is True, b)
add("바뀐 cardArt 가 로컬 상태에도 저장된다", b and b["savedMineArt"] is True, b)
add("로비 카드에 일러스트가 꽉 차게(cover) 들어가고 흰 안개로 덮지 않는다",
    b and b["lobbyHasArtUrl"] is True and b["lobbyHasClass"] is True and b["lobbyFogPresent"] is False
    and b["lobbyCover"] is True, b)
add("로비 카드에 가독성용 어둠 그라데이션이 깔린다", b and b["lobbyShade"] is True, b)
add("로비 카드의 방 제목·리더·상태 배지·입장 버튼이 그대로 보인다",
    b and b["lobbyHasTitle"] is True and b["lobbyHasLeader"] is True and b["lobbyHasBadge"] is True
    and b["lobbyHasEnterBtn"] is True, b)

c = res["지우기를 누르면 저장이 비워지고 열린 방도 기본 카드로 돌아가며 서버에 빈 값이 간다"]
add("지우기 전에는 미리보기에 일러스트가 보인다", c and c["beforeShown"] is True, c)
add("지우면 localStorage 의 카드 일러스트가 사라진다", c and c["ok"] is True and c["storedAfter"] is None, c)
add("설정 읽기에도 cardArt 가 빈 값이다", c and c["cfgArt"] == "", c)
add("열린 내 상담방 cardArt 도 비워진다", c and c["mineArt"] == "", c)
add("서버 함수에 빈 값('')을 보내 지우기를 알린다", c and c["rpcCount"] == 1 and c["rpcArt"] == "", c)
add("로비 카드에서 일러스트 레이어가 빠지고 기본 카드로 돌아간다",
    c and c["lobbyHasClass"] is False and c["lobbyHasArt"] is False, c)
add("미리보기·상태 문구·요약이 기본 상태로 돌아간다",
    c and c["previewBg"] == "none" and c["shadeHidden"] is True and "기본 카드" in c["statusText"]
    and c["summaryHasArt"] is False, c)

d = res["방을 새로 개설하면 저장해 둔 카드 일러스트가 함께 서버에 저장된다"]
add("방 개설 서버 함수 arcana_create_room 을 부른다", d and d["rpcCount"] == 1, d)
add("방 개설 payload 에 card_art 가 함께 실린다", d and d["payloadArtSame"] is True, d)
add("로컬 새 방에도 cardArt 가 들어간다", d and d["roomArtSame"] is True, d)
add("방 열쇠를 만들어 기기에 저장하고 방으로 들어간다",
    d and d["keyLen"] >= 16 and d["ownerKeySaved"] is True and d["entered"] is True, d)

e = res["내담자 로비에서 일러스트 카드·상태 배지·상태 알림 버튼이 정상 동작한다"]
add("일러스트가 있는 방 카드 하나에만 일러스트 레이어가 들어간다", e and e["artCount"] == 1, e)
add("내담자 로비 카드에도 일러스트가 꽉 차게(cover) 보인다",
    e and e["artUrlInHtml"] is True and e["artCover"] is True, e)
add("일러스트 카드 위 글씨는 흰색·그림자로 또렷하게 읽힌다",
    e and e["artTitleWhite"] is True and e["artLeaderWhite"] is True, e)
add("일러스트 카드 위·아래 가독성 어둠 그라데이션이 깔린다", e and e["artShade"] is True, e)
add("상태 배지(● 상담 중 / 대기중)가 그대로 나온다",
    e and e["statusBadgeOn"] is True and e["statusBadgeOff"] is True, e)
add("내담자 카드에는 직접 입장 버튼 대신 상태 알림 버튼이 놓인다",
    e and e["clientNotifyOnBtn"] is True and e["clientNotifyOffBtn"] is True and e["clientNoDirectEnter"] is True, e)
add("일러스트가 없는 방은 예전처럼 흰 안개 배경 사진·어두운 글씨 그대로다",
    e and e["plainFogStill"] is True and e["plainTitleDark"] is True, e)
add("상태 알림 버튼을 누르면 상담 중/대기 중 안내가 나온다",
    e and "상담 중" in e["toastOn"] and "대기 중" in e["toastOff"], e)

f = res["서버에서 받은 card_art 가 로비에 반영되고 이상한 값은 버린다"]
add("서버 rows 의 card_art 가 cardArt 로 살아난다", f and f["cloudArt"] is True, f)
add("모양이 이상한 card_art 는 버린다(빈 값)", f and f["evilArt"] == "", f)
add("로비에는 정상 일러스트만 그려지고 이상한 값은 HTML 에 들어가지 않는다",
    f and f["htmlHasArt"] is True and f["htmlHasEvil"] is False and f["artCards"] == 1 and f["roomCount"] == 3, f)
add("불러온 방 상태가 로컬에도 저장된다", f and f["saved"] is True, f)

g = res["내담자·남의 기기는 카드 일러스트를 올리거나 지우거나 방에 반영하지 못한다"]
add("내담자의 업로드·지우기·저장·방 반영을 모두 막는다",
    g and g["upload"] is False and g["clear"] is False and g["set"] is False
    and g["apply"] and g["apply"]["updated"] == 0, g)
add("내담자는 저장소·서버·방 카드를 하나도 바꾸지 못한다",
    g and g["stored"] is None and g["rpcCount"] == 0 and g["roomArt"] == "", g)
add("내담자에게는 상담사·관리자만 할 수 있다는 안내가 나온다",
    g and any("상담사·관리자만" in t for t in g["toasts"]), g)

h = res["상담사는 남의 방 카드를 건드리지 않고 자기 방만 바꾼다"]
add("상담사는 자기 방 하나만 서버로 바꾼다", h and h["ok"] is True and h["rpcCount"] == 1 and h["rpcRoom"] == "room-mine", h)
add("남의 방 cardArt 는 비어 있고 로비에도 일러스트 카드는 내 방 하나뿐이다",
    h and h["mineArt"] is True and h["otherArt"] == "" and h["htmlArtCards"] == 1, h)

i = res["관리자는 어느 방이든 카드 일러스트를 바꾸고 이상한 그림 값은 저장하지 않는다"]
add("관리자는 열린 모든 방의 카드를 바꾼다", i and i["ok"] is True and i["bothLocal"] is True, i)
add("서버에도 모든 방에 대해 함수를 부른다",
    i and i["rpcCount"] == 2 and i["rooms"] == "room-mine,room-other", i)
add("모양이 이상한 그림 값은 저장하지 않고 빈 값으로 바꾼다",
    i and i["ok2"] is True and i["storedAfterBad"] is None and i["badSentAsEmpty"] is True and i["localCleared"] is True, i)
add("그림 data URL 모양 점검(isSafeCardArt)이 동작한다", i and i["isSafeCheck"] is True, i)

j = res["큰 사진은 가로 720px 로 줄이고 약 120KB(17만 자) 이하가 될 때까지 품질을 낮춘다"]
add("큰 사진을 가로 720px·세로 540px 로 줄여 그린다", j and j["drawnW"] == 720 and j["drawnH"] == 540, j)
add("WebP 로 품질을 낮춰 가며 목표 크기 이하를 찾는다",
    j and j["isWebp"] is True and j["fits"] is True and j["safe"] is True and j["tries"] >= 3
    and len(j["qualities"]) == j["tries"] and j["qualities"][0] == 0.82
    and j["qualities"][-1] < 0.82, j)

k = res["canvas 를 쓸 수 없으면 원본을 한도 안에서만 쓰고 큰 파일은 안내한다"]
add("canvas 미지원이면 한도 안의 원본은 그대로 쓴다", k and k["smallOk"] is True, k)
add("한도보다 큰 파일은 거절하고 한국어로 안내한다",
    k and k["bigBlocked"] is True and "사진이 너무" in k["bigMsg"], k)

l = res["그림이 아닌 파일은 올리지 않고 안내한다"]
add("그림 파일이 아니면 저장하지 않고 안내한다",
    l and l["ok"] is False and l["stored"] is None and l["rpcCount"] == 0
    and any("그림 파일" in t for t in l["toasts"]), l)

m = res["저장된 카드 일러스트는 페이지를 다시 열어도 설정 미리보기에 그대로 뜬다"]
add("다시 열어도 설정의 cardArt 와 미리보기가 살아난다",
    m and m["cfgArt"] is True and m["previewHasArt"] is True and m["shadeShown"] is True, m)
add("다시 열어도 미리보기 문구·요약이 일러스트 상태로 맞춰진다",
    m and "일러스트" in m["statusText"] and m["titleWhite"] is True and m["summaryHasArt"] is True, m)

# ── HTML 구조 정적 점검 ────────────────────────────────────────────────
body_start = html.find('id="counselorSettingsBody"')
creator_start = html.find('id="counselorRoomCreator"')
sec_start = html.find('id="cardArtSection"')
add("상담사·관리자 전용 방 꾸미기(#counselorSettingsBody) 안에 카드 일러스트 구역이 있다",
    body_start > 0 and sec_start > body_start and sec_start < creator_start and 'id="counselorSettingsBody"' in html)
sec_end = html.find('id="counselorRoomCreator"', sec_start)
sec_html = html[sec_start:sec_end] if sec_start > 0 else ''
add("구역 제목이 '🖼️ 상담사 카드 일러스트 (로비 상담방 카드)'다",
    "🖼️ 상담사 카드 일러스트 (로비 상담방 카드)" in sec_html)
add("사진·일러스트 파일 올리기 입력이 있고 app.handleCardArtUpload 를 부른다",
    'id="cardArtFileInput"' in sec_html and 'type="file"' in sec_html and 'accept="image/*"' in sec_html
    and 'onchange="app.handleCardArtUpload(event)"' in sec_html)
add("기본으로 되돌리기(지우기) 버튼이 app.clearCardArt 를 부른다",
    'id="cardArtClearBtn"' in sec_html and 'onclick="app.clearCardArt()"' in sec_html
    and "기본으로 되돌리기(지우기)" in sec_html)
add("로비 상담방 카드 비율(aspect-ratio)의 실시간 미리보기 박스가 있다",
    'id="cardArtPreview"' in sec_html and 'aspect-ratio' in sec_html and 'cardArtPreviewShade' in sec_html)

add("카드 일러스트 압축 함수가 가로 720px·WebP/JPEG 품질 조절을 쓴다",
    "async compressCardArtImage(file)" in html and "MAX_SIDE = 720" in html
    and "canvas.toDataURL('image/webp'" in html and "canvas.toDataURL('image/jpeg'" in html
    and "ctx.drawImage" in html and "CARD_ART_TARGET_CHARS" in html)
add("canvas 미지원 시 원본을 한도 안에서만 쓰는 폴백이 있다",
    "if (!canCanvas)" in html and "raw.length <= CARD_ART_TARGET_CHARS" in html)
add("올리면 localStorage('arcana_counselor_card_art')에 저장한다",
    "const COUNSELOR_CARD_ART_KEY = 'arcana_counselor_card_art'" in html
    and "localStorage.setItem(COUNSELOR_CARD_ART_KEY, value)" in html
    and "localStorage.removeItem(COUNSELOR_CARD_ART_KEY)" in html)
add("열린 방 즉시 반영은 수파베이스 arcana_set_room_card_art 로 부른다",
    "supabaseClient.rpc('arcana_set_room_card_art'" in html
    and "p_room_id: room.id" in html and "p_owner_key: getRoomOwnerKey(room.id) || ''" in html
    and "p_card_art: value" in html)
add("방 만들기 payload 와 서버 저장에 card_art 가 들어간다",
    "card_art: isSafeCardArt(room.cardArt) ? room.cardArt : ''" in html
    and "cardArt: savedCardArt" in html)
add("로비 카드가 cardArt 를 꽉 차게(cover) 넣고 흰 안개 대신 어둠 그라데이션·정보 패널을 쓴다",
    "const hasCardArt = isSafeCardArt(room.cardArt)" in html
    and "background-image: url(\\'' + room.cardArt + '\\'); background-size: cover; background-position: center;" in html
    and "rgba(16,10,22,0.44)" in html and "card-art-card" in html
    and "rgba(18,12,24,0.36)" in html)
add("일러스트가 없는 방은 예전 bgImage/bgStyle 그대로 그린다",
    "linear-gradient(rgba(255,255,255,0.78), rgba(255,255,255,0.88))" in html
    and ": 'background: ' + room.bgStyle + ';'" in html)
add("내담자 호출을 막는 권한 점검이 업로드·지우기·저장·방 반영 함수에 있다",
    all("isClientUser()" in html[html.find(sig):html.find(sig) + 500]
        for sig in ["async handleCardArtUpload(e) {", "async clearCardArt() {",
                    "async setCounselorCardArt(art, mode) {", "async applyCardArtToOpenRooms(art) {"]))
add("normalizeRoomRow 가 서버 card_art 를 안전한 값만 받는다",
    "cardArt: (function () {" in html and "const art = row.card_art || row.cardArt || '';" in html
    and "return isSafeCardArt(art) ? art : '';" in html)

# ── 마이그레이션 SQL 정적 점검 ─────────────────────────────────────────
mig_path = os.path.join(ROOT, 'supabase', 'migrations', '20261218000006_상담사_카드_일러스트.sql')
mig = open(mig_path, encoding='utf-8').read() if os.path.isfile(mig_path) else ''
add("마이그레이션 파일이 있고 rooms.card_art 칸을 만든다",
    'add column if not exists card_art text not null default' in mig)
add("arcana_set_room_card_art 함수가 주인 열쇠·관리자만 허용하고 길이·모양을 제한한다",
    'create or replace function public.arcana_set_room_card_art(' in mig
    and 'public.arcana_is_admin()' in mig and 'public.arcana_hash_key(p_owner_key)' in mig
    and '280000' in mig and "data:image/(png|jpeg|jpg|webp|gif|avif|bmp);base64" in mig
    and "'reason', 'forbidden'" in mig)
add("arcana_set_room_card_art 를 anon·authenticated 에게 실행 허용한다",
    'grant execute on function public.arcana_set_room_card_art(text, text, text) to anon, authenticated;' in mig)
add("arcana_create_room 이 card_art 를 함께 저장하도록 갱신됐다",
    'create or replace function public.arcana_create_room(p_room jsonb, p_owner_key text)' in mig
    and 'bg_image, owner_key_hash, card_art' in mig
    and "p_room->>'card_art'" in mig)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest and rest[0] is not None:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print("\n총 %d개 · 실패 %d개" % (len(checks), fails))
sys.exit(1 if fails else 0)
