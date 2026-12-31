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
  maybeSingleResult: null,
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
      maybeSingle: function () { return Promise.resolve(fake.maybeSingleResult || { data: null, error: null }); },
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
  fake.maybeSingleResult = null;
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

// ── Supabase Storage(card-art 버킷) 흉내내기 ──────────────────────────
var fakeStorageLog = { uploads: [], removes: [] };
var fakeStorageState = { fail: false, removeFail: false, base: 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/' };
function installFakeStorage() {
  fake.storage = {
    from: function (bucket) {
      return {
        upload: function (path, file, opts) {
          fakeStorageLog.uploads.push({ bucket: bucket, path: path, file: file, opts: opts || {} });
          if (fakeStorageState.fail) return Promise.resolve({ data: null, error: { message: 'storage fail' } });
          return Promise.resolve({ data: { path: path }, error: null });
        },
        remove: function (paths) {
          fakeStorageLog.removes.push({ bucket: bucket, paths: (paths || []).slice() });
          if (fakeStorageState.removeFail) return Promise.resolve({ data: null, error: { message: 'remove fail' } });
          return Promise.resolve({ data: (paths || []).map(function (p) { return { name: p }; }), error: null });
        },
        getPublicUrl: function (path) {
          return { data: { publicUrl: fakeStorageState.base + bucket + '/' + path } };
        }
      };
    }
  };
}
function resetFakeStorage() {
  try { delete fake.storage; } catch (e) { fake.storage = undefined; }
  fakeStorageLog.uploads.length = 0;
  fakeStorageLog.removes.length = 0;
  fakeStorageState.fail = false;
  fakeStorageState.removeFail = false;
}
function mediaFile(name, type, dataUrl, size) {
  return { name: name, type: type, size: size === undefined ? 1234 : size, __dataUrl: dataUrl };
}

// 옛 파일 삭제 확인 RPC(arcana_delete_unused_card_art) 흉내내기
var OLD_BG_URL = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/old-bg-001.mp4';
var OLD_ART_URL = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/old-art-002.png';
function installDeleteRpc(mode) {
  fake.rpcResult = function (name, args) {
    if (name === 'arcana_delete_unused_card_art') {
      var p = String((args && args.p_url) || '');
      var fileName = p.split('/').pop();
      if (mode === 'in_use') return { data: { ok: false, reason: 'in_use' }, error: null };
      if (mode === 'error') return { data: null, error: { message: 'rpc fail' } };
      if (mode === 'missing') return { data: { ok: true, path: 'lobby/' + fileName, exists: false }, error: null };
      return { data: { ok: true, path: 'lobby/' + fileName, exists: true }, error: null };
    }
    return { data: { ok: true }, error: null };
  };
}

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
  resetFakeStorage();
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
    lobbyShade: html.indexOf('rgba(16,10,22,0.34)') !== -1,
    lobbyNoBlur: html.indexOf('backdrop-filter') === -1 && html.indexOf('rgba(18,12,24,0.36)') === -1,
    lobbyTitleShadow: html.indexOf('text-shadow: 0 1px 6px rgba(0,0,0,0.92), 0 0 14px rgba(0,0,0,0.75)') !== -1,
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
  artShade: html.indexOf('rgba(16,10,22,0.62)') !== -1,
  artMiddleClear: html.indexOf('rgba(16,10,22,0) 22%') !== -1 && html.indexOf('rgba(16,10,22,0) 66%') !== -1,
  artNoBlur: html.indexOf('backdrop-filter') === -1,
  artTitleShadow: html.indexOf('text-shadow: 0 1px 6px rgba(0,0,0,0.92), 0 0 14px rgba(0,0,0,0.75)') !== -1,
  statusBadgeOn: html.indexOf('● 상담 중') !== -1,
  statusBadgeOff: html.indexOf('대기중') !== -1,
  clientNotifyOnBtn: html.indexOf('● 상담 중 · 안내 보기') !== -1 && html.indexOf("app.notifyRoomStatus('room-art-on')") !== -1,
  clientNotifyOffBtn: html.indexOf('○ 대기 중 · 안내 보기') !== -1 && html.indexOf("app.notifyRoomStatus('room-plain')") !== -1,
  clientNoDirectEnter: html.indexOf("app.enterRoom('room-art-on')") === -1,
  plainNoBgImage: html.indexOf('CCC') === -1,
  plainDefaultBg: html.indexOf('radial-gradient(circle at 50% 0%, rgba(231,199,122,0.10), transparent 55%)') !== -1,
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
    "관리자도 본인 상담방만 바꾸고 다른 상담사 방은 절대 건드리지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var OTHER_ART = 'data:image/png;base64,' + 'B'.repeat(200);
app.state.users = [{ id: 'u-admin', name: '유진', role: 'admin', coins: 0 }];
app.state.currentUser = 'u-admin';
app.state.rooms = [
  { id: 'room-mine', title: '관리자 본인 방', hostName: '유진', hostId: 'u-admin', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' },
  { id: 'room-mine-name', title: '이름만 같은 내 방', hostName: '유진', hostId: '', category: '연애·재회', price: 50, uprightOnly: false, bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' },
  { id: 'room-other', title: '다른 상담사 방', hostName: '다른상담사', hostId: 'u-other', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: OTHER_ART, status: 'waiting', statusAt: '' },
  { id: 'room-other-samename', title: '이름만 같은 남의 방', hostName: '유진', hostId: 'u-other2', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
];
app.currentRoomId = null;
setRoomOwnerKey('room-mine', 'owner-key-mine-0123456789');
globalThis.__done = false;
app.setCounselorCardArt(SMALL_ART, 'upload').then(function (ok) {
  var rpcs = findRpcs('arcana_set_room_card_art');
  var rooms = rpcs.map(function (c) { return c.args.p_room_id; }).sort().join(',');
  var byId = {};
  app.state.rooms.forEach(function (r) { byId[r.id] = r; });
  var mineArt = byId['room-mine'].cardArt === SMALL_ART;
  var mineNameArt = byId['room-mine-name'].cardArt === SMALL_ART;
  var otherUnchanged = byId['room-other'].cardArt === OTHER_ART;
  var otherSameNameUnchanged = byId['room-other-samename'].cardArt === '';
  var ownCount = rpcs.length;
  return app.setCounselorCardArt("data:image/png;base64,AAA'); background:url(evil", 'upload').then(function (ok2) {
    var rpcs2 = findRpcs('arcana_set_room_card_art');
    var last = rpcs2[rpcs2.length - 1];
    globalThis.__res = {
      ok: ok,
      rpcCount: ownCount,
      rooms: rooms,
      mineArt: mineArt,
      mineNameArt: mineNameArt,
      otherUnchanged: otherUnchanged,
      otherSameNameUnchanged: otherSameNameUnchanged,
      otherNotCalled: rooms.indexOf('room-other') === -1 && rooms.indexOf('room-other-samename') === -1,
      ok2: ok2,
      storedAfterBad: localStorage.getItem('arcana_counselor_card_art'),
      badSentAsEmpty: !!(last && last.args.p_card_art === ''),
      ownCleared: byId['room-mine'].cardArt === '' && byId['room-mine-name'].cardArt === '',
      otherStillThere: byId['room-other'].cardArt === OTHER_ART && byId['room-other-samename'].cardArt === '',
      isSafeCheck: isSafeCardArt(SMALL_ART) === true && isSafeCardArt('javascript:alert(1)') === false
    };
    globalThis.__done = true;
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "내 상담방이 열려 있지 않으면 설정만 저장하고 다른 상담사 방은 그대로 두며 안내한다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var OTHER_ART = 'data:image/png;base64,' + 'B'.repeat(200);
app.state.users = [{ id: 'u-admin', name: '유진', role: 'admin', coins: 0 }];
app.state.currentUser = 'u-admin';
app.state.rooms = [
  { id: 'room-other', title: '다른 상담사 방', hostName: '다른상담사', hostId: 'u-other', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: OTHER_ART, status: 'waiting', statusAt: '' },
  { id: 'room-other2', title: '또 다른 상담사 방', hostName: '다른상담사2', hostId: 'u-other2', category: '종합 타로', price: 30, uprightOnly: false, bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting', statusAt: '' }
];
app.currentRoomId = null;
globalThis.__done = false;
app.setCounselorCardArt(SMALL_ART, 'upload').then(function (ok) {
  app.renderLobby();
  var html = el('roomListGrid').innerHTML;
  globalThis.__res = {
    ok: ok,
    rpcCount: findRpcs('arcana_set_room_card_art').length,
    stored: localStorage.getItem('arcana_counselor_card_art') === SMALL_ART,
    otherArt: app.state.rooms[0].cardArt === OTHER_ART,
    otherEmpty: app.state.rooms[1].cardArt === '',
    htmlOtherCount: html.split('card-art-card').length - 1,
    toastHasFutureNote: logs.some(function (t) { return t.indexOf('앞으로 내 상담방을 열면 적용됩니다') !== -1; }),
    toastNoApplied: logs.every(function (t) { return t.indexOf('바로 반영됐어요') === -1; }),
    toasts: logs.slice()
  };
  globalThis.__done = true;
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
    "파일 종류 판별: GIF·WebP·SVG·HEIC·MP4·WebM·MOV 확장자와 MIME 을 알아본다": r"""
reset(); resetCardArt();
var infoCases = [
  ['a.gif', 'image/gif'], ['a.webp', ''], ['a.apng', ''], ['a.svg', 'image/svg+xml'],
  ['a.heic', ''], ['a.heif', ''], ['a.avif', 'image/avif'], ['a.bmp', 'image/bmp'],
  ['a.jpg', 'image/jpeg'], ['a.jpeg', ''], ['a.png', 'image/png'],
  ['a.mp4', 'video/mp4'], ['a.webm', ''], ['a.mov', 'video/quicktime'], ['a.m4v', 'video/x-m4v'], ['a.ogg', ''],
  ['a.txt', 'text/plain'], ['a.xyz', '']
];
var infoMap = {};
infoCases.forEach(function (c) {
  var info = resolveCardArtFileInfo({ name: c[0], type: c[1], size: 100 });
  infoMap[c[0]] = info.kind + '|' + info.mime + '|' + info.ext;
});
globalThis.__res = {
  infoMap: infoMap,
  videoData: isVideoCardArt('data:video/mp4;base64,AAAA') === true,
  videoUrlMp4: isVideoCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.mp4') === true,
  videoUrlWebm: isVideoCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.webm?v=1') === true,
  videoUrlMov: isVideoCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.mov') === true,
  videoUrlM4v: isVideoCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.m4v') === true,
  videoUrlOgg: isVideoCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.ogg') === true,
  gifNotVideo: isVideoCardArt('data:image/gif;base64,AAAA') === false,
  pngNotVideo: isVideoCardArt(SMALL_ART) === false,
  webmNotVideo: isVideoCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.webp') === false
};
""",
    "GIF·WebP·SVG·HEIC 는 canvas 로 굽지 않고 원본을 살려 저장한다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var files = [
  ['dance.gif', 'image/gif', 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw=='],
  ['anim.webp', '', 'data:image/webp;base64,UklGRhIAAABXRUJQVlA4TAYAAAAvAAAAAAfQ//73v/+BiOh/AAA='],
  ['vector.svg', 'image/svg+xml', 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciPjwvc3ZnPg=='],
  ['photo.heic', '', 'data:image/heic;base64,AAAA']
];
var out = [];
globalThis.__done = false;
(function next(i) {
  if (i >= files.length) {
    globalThis.__res = {
      results: out,
      canvasCalls: fakeCanvasLog.toDataURL.length,
      canvasDraws: fakeCanvasLog.drawImage.length
    };
    globalThis.__done = true;
    return;
  }
  var f = files[i];
  app.handleCardArtUpload({ target: { files: [mediaFile(f[0], f[1], f[2], 1024)] } }).then(function (ok) {
    var stored = localStorage.getItem('arcana_counselor_card_art');
    out.push({ name: f[0], ok: ok, preserved: stored === f[2], stored: stored });
    next(i + 1);
  }).catch(function (e) {
    out.push({ name: f[0], error: String(e && e.message ? e.message : e) });
    next(i + 1);
  });
})(0);
""",
    "영상(MP4)과 GIF 는 Storage card-art 버킷에 올려 공개 URL 을 저장·표시한다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
var mp4Data = 'data:video/mp4;base64,AAAA';
var gifData = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw==';
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [mediaFile('intro.mp4', 'video/mp4', mp4Data, 5000)] } }).then(function (ok) {
  var up = fakeStorageLog.uploads[0] || {};
  var art = localStorage.getItem('arcana_counselor_card_art');
  var rpcs = findRpcs('arcana_set_room_card_art');
  var html = el('roomListGrid').innerHTML;
  var pv = el('cardArtPreviewVideo');
  var videoRes = {
    ok: ok,
    uploadCount: fakeStorageLog.uploads.length,
    bucket: up.bucket || '',
    pathOk: /^lobby\/[a-z0-9-]+\.mp4$/.test(String(up.path || '')),
    contentType: up.opts ? up.opts.contentType : '',
    upsert: up.opts ? up.opts.upsert : null,
    artIsStorageUrl: String(art || '').indexOf('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/') === 0 && String(art || '').indexOf('.mp4') !== -1,
    artSafe: isSafeCardArt(art),
    rpcArtSame: rpcs.length === 1 && rpcs[0].args.p_card_art === art,
    mineArt: app.state.rooms[0].cardArt === art,
    lobbyVideoTag: html.indexOf('<video src="' + art + '" autoplay loop muted playsinline') !== -1 && html.indexOf('object-cover pointer-events-none') !== -1,
    lobbyBgDark: html.indexOf('background: #120c18;') !== -1,
    lobbyNoBgUrl: html.indexOf('background-image: url') === -1,
    lobbyShade: html.indexOf('rgba(16,10,22,0.34)') !== -1,
    lobbyShadeAfterVideo: html.indexOf('rgba(16,10,22,0.34)') > html.indexOf('</video>'),
    lobbyTitle: html.indexOf('내 상담방') !== -1,
    lobbyBadge: html.indexOf('대기중') !== -1,
    lobbyEnterBtn: html.indexOf('1:1 타로 상담방 입장하기') !== -1,
    previewVideoShown: !pv.classList.contains('hidden'),
    previewVideoSrc: pv.src === art,
    previewVideoMuted: pv.muted === true,
    previewBgNone: el('cardArtPreview').style.backgroundImage === 'none',
    previewShadeShown: !el('cardArtPreviewShade').classList.contains('hidden'),
    previewTitleWhite: el('cardArtPreviewTitle').classList.contains('text-white'),
    statusHasVideo: el('cardArtStatus').textContent.indexOf('영상') !== -1,
    summaryHasVideo: el('counselorSettingsSummary').textContent.indexOf('영상') !== -1,
    toasts: logs.slice()
  };
  logs.length = 0;
  return app.handleCardArtUpload({ target: { files: [mediaFile('dance.gif', 'image/gif', gifData, 900)] } }).then(function (ok2) {
    var up2 = fakeStorageLog.uploads[1] || {};
    var art2 = localStorage.getItem('arcana_counselor_card_art');
    videoRes.gifOk = ok2;
    videoRes.gifUploadCount = fakeStorageLog.uploads.length;
    videoRes.gifBucket = up2.bucket || '';
    videoRes.gifPathOk = /^lobby\/[a-z0-9-]+\.gif$/.test(String(up2.path || ''));
    videoRes.gifContentType = up2.opts ? up2.opts.contentType : '';
    videoRes.gifArtIsUrl = String(art2 || '').indexOf('card-art/lobby/') !== -1 && String(art2 || '').indexOf('.gif') !== -1;
    videoRes.gifPreviewNotVideo = el('cardArtPreviewVideo').classList.contains('hidden') && el('cardArtPreviewVideo').src === '';
    videoRes.gifPreviewBgHasUrl = String(el('cardArtPreview').style.backgroundImage || '').indexOf(art2) !== -1;
    globalThis.__res = videoRes;
  });
}).then(function () {
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "내담자 로비에서도 영상 카드가 자동 반복 재생 <video> 로 그려지고 이상한 값은 버린다": r"""
reset(); resetCardArt(); setupClientLobby();
var videoUrl = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/20261218-demo.webm';
app.state.rooms[0].cardArt = videoUrl;
app.renderLobby();
var html = el('roomListGrid').innerHTML;
var videoTag = html.indexOf('<video src="' + videoUrl + '" autoplay loop muted playsinline') !== -1;
var videoClass = html.indexOf('absolute inset-0 w-full h-full object-cover pointer-events-none') !== -1;
var shadeAfter = html.indexOf('rgba(16,10,22,0.34)') > html.indexOf('</video>');
app.state.rooms[0].cardArt = 'https://evil.example.com/x.mp4';
app.renderLobby();
var html2 = el('roomListGrid').innerHTML;
globalThis.__res = {
  videoTag: videoTag,
  videoClass: videoClass,
  shadeAfterVideo: shadeAfter,
  titleWhite: html.indexOf('font-bold text-white mb-1 keep-all') !== -1,
  leaderWhite: html.indexOf('<strong class="text-white">유진</strong>') !== -1,
  badge: html.indexOf('● 상담 중') !== -1,
  noBgImageUrl: html.indexOf('background-image: url') === -1,
  darkBg: html.indexOf('background: #120c18;') !== -1,
  clientNotifyBtn: html.indexOf('● 상담 중 · 안내 보기') !== -1,
  evilNoVideo: (html2.match(/<video/g) || []).length === (html2.match(/class="luna-lobby-media"/g) || []).length,
  evilNotInHtml: html2.indexOf('evil.example.com') === -1
};
""",
    "Storage URL 형식은 통과하고 위험한 URL·값은 거부한다": r"""
reset(); resetCardArt();
var prefix = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/';
var huge = 'data:image/png;base64,' + 'A'.repeat(2500001);
globalThis.__res = {
  okUrlMp4: isSafeCardArt(prefix + 'lobby/20261218-ab12cd34.mp4') === true,
  okUrlGif: isSafeCardArt(prefix + 'lobby/a_b-c.gif') === true,
  okGifData: isSafeCardArt('data:image/gif;base64,AAAA') === true,
  okWebpData: isSafeCardArt('data:image/webp;base64,AAAA') === true,
  okSvgData: isSafeCardArt('data:image/svg+xml;base64,AAAA') === true,
  okHeicData: isSafeCardArt('data:image/heic;base64,AAAA') === true,
  okHeifData: isSafeCardArt('data:image/heif;base64,AAAA') === true,
  okMovData: isSafeCardArt('data:video/quicktime;base64,AAAA') === true,
  okM4vData: isSafeCardArt('data:video/x-m4v;base64,AAAA') === true,
  okWebmData: isSafeCardArt('data:video/webm;base64,AAAA') === true,
  okOggData: isSafeCardArt('data:video/ogg;base64,AAAA') === true,
  okMp4Data: isSafeCardArt('data:video/mp4;base64,AAAA') === true,
  badEvilHost: isSafeCardArt('https://evil.example.com/card-art/a.mp4') === false,
  badOtherBucket: isSafeCardArt('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/other/a.mp4') === false,
  badHttp: isSafeCardArt('http://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/a.mp4') === false,
  badQuote: isSafeCardArt(prefix + 'a.mp4" onerror="alert(1)') === false,
  badAngle: isSafeCardArt(prefix + 'a.mp4><script>alert(1)</script>') === false,
  badSpace: isSafeCardArt(prefix + 'a b.mp4') === false,
  badDotDot: isSafeCardArt(prefix + '../a.mp4') === false,
  badJavascript: isSafeCardArt('javascript:alert(1)') === false,
  badHtml: isSafeCardArt('data:text/html;base64,AAAA') === false,
  badTooLong: isSafeCardArt(huge) === false,
  escapeAttr: escapeAttr('"<&\'>') === '&quot;&lt;&amp;&#39;&gt;'
};
""",
    "영상 Storage 업로드가 실패하면 작은 영상은 data URL 로 폴백하고 큰 영상·50MB 초과는 한국어로 안내한다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage(); fakeStorageState.fail = true;
var smallMp4 = 'data:video/mp4;base64,AAAA';
var bigMp4 = 'data:video/mp4;base64,' + 'A'.repeat(180000);
var out = {};
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [mediaFile('small.mp4', 'video/mp4', smallMp4, 1000)] } }).then(function (ok1) {
  out.smallOk = ok1;
  out.smallStored = localStorage.getItem('arcana_counselor_card_art') === smallMp4;
  out.uploadTried = fakeStorageLog.uploads.length;
  logs.length = 0;
  return app.handleCardArtUpload({ target: { files: [mediaFile('big.mp4', 'video/mp4', bigMp4, 140000)] } });
}).then(function (ok2) {
  out.bigOk = ok2;
  out.bigStoredUnchanged = localStorage.getItem('arcana_counselor_card_art') === smallMp4;
  out.bigToast = logs.slice();
  logs.length = 0;
  return app.handleCardArtUpload({ target: { files: [mediaFile('huge.mp4', 'video/mp4', smallMp4, 52428801)] } });
}).then(function (ok3) {
  out.hugeOk = ok3;
  out.hugeToast = logs.slice();
  out.hugeUploadNotCalled = fakeStorageLog.uploads.length === 2;
  globalThis.__res = out;
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "50MB 이하 영상(16MB·정확히 50MB)은 Storage 업로드로 받고 50MB를 넘으면 올리지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
var mp4Data = 'data:video/mp4;base64,AAAA';
var out = {};
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [mediaFile('mid.mp4', 'video/mp4', mp4Data, 16 * 1024 * 1024)] } }).then(function (ok1) {
  out.midOk = ok1;
  out.midUploadCount = fakeStorageLog.uploads.length;
  out.midGotUrl = String(localStorage.getItem('arcana_counselor_card_art') || '').indexOf('card-art/lobby/') !== -1;
  return app.handleCardArtUpload({ target: { files: [mediaFile('edge.mp4', 'video/mp4', mp4Data, 52428800)] } });
}).then(function (ok2) {
  out.edgeOk = ok2;
  out.edgeUploadCount = fakeStorageLog.uploads.length;
  logs.length = 0;
  return app.handleCardArtUpload({ target: { files: [mediaFile('over.mp4', 'video/mp4', mp4Data, 52428801)] } });
}).then(function (ok3) {
  out.overOk = ok3;
  out.overUploadCount = fakeStorageLog.uploads.length;
  out.overToast = logs.slice();
  globalThis.__res = out;
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "localStorage 용량 초과가 나도 앱이 멈추지 않고 카드 등록을 마친다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var origSetItem = localStorage.setItem;
localStorage.setItem = function () { throw new Error('QuotaExceededError'); };
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [artFile(SMALL_ART)] } }).then(function (ok) {
  localStorage.setItem = origSetItem;
  globalThis.__res = {
    ok: ok,
    roomArtSet: !!app.state.rooms[0].cardArt,
    rpcCount: findRpcs('arcana_set_room_card_art').length,
    statusText: el('cardArtStatus').textContent
  };
  globalThis.__done = true;
}).catch(function (e) {
  localStorage.setItem = origSetItem;
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담방 배경으로 영상을 올리면 Storage URL 로 저장되고 내 열린 방 배경·미리보기에 반영된다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
app.selectedBgImage = '';
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('room-bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var bg = localStorage.getItem('arcana_default_bg_image') || '';
  var rpcs = findRpcs('arcana_set_room_bg_image');
  var pv = el('roomBgPreviewVideo');
  globalThis.__res = {
    ok: ok,
    uploadCount: fakeStorageLog.uploads.length,
    bucket: fakeStorageLog.uploads[0] ? fakeStorageLog.uploads[0].bucket : '',
    contentType: fakeStorageLog.uploads[0] && fakeStorageLog.uploads[0].opts ? fakeStorageLog.uploads[0].opts.contentType : '',
    bgIsStorageUrl: bg.indexOf('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/') === 0 && bg.indexOf('.mp4') !== -1,
    isVideo: isVideoCardArt(bg) === true,
    selected: app.selectedBgImage === bg,
    rpcCount: rpcs.length,
    rpcRoom: rpcs.length ? rpcs[0].args.p_room_id : '',
    rpcBgSame: rpcs.length ? rpcs[0].args.p_bg_image === bg : false,
    rpcKeySame: rpcs.length ? rpcs[0].args.p_owner_key === 'owner-key-mine-0123456789' : false,
    ownBg: app.state.rooms[0].bgImage === bg,
    otherBg: app.state.rooms[1].bgImage,
    previewVideoShown: !pv.classList.contains('hidden'),
    previewVideoSrc: pv.src === bg,
    previewVideoMuted: pv.muted === true,
    previewBgDark: el('roomBgPreviewBox').style.background === '#120c18',
    previewLabelHidden: el('roomBgPreviewLabel').style.display === 'none',
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담방 배경으로 움직이는 그림(GIF)은 Storage 업로드·미리보기 background-image 로 받는다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
app.selectedBgImage = '';
var gifData = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('room-bg.gif', 'image/gif', gifData, 2 * 1024 * 1024)] } }).then(function (ok) {
  var bg = localStorage.getItem('arcana_default_bg_image') || '';
  globalThis.__res = {
    ok: ok,
    uploadCount: fakeStorageLog.uploads.length,
    pathGif: fakeStorageLog.uploads[0] ? /\.gif$/.test(String(fakeStorageLog.uploads[0].path || '')) : false,
    bgIsStorageUrl: bg.indexOf('card-art/lobby/') !== -1 && bg.indexOf('.gif') !== -1,
    notVideo: isVideoCardArt(bg) === false,
    previewVideoHidden: el('roomBgPreviewVideo').classList.contains('hidden'),
    previewVideoCleared: el('roomBgPreviewVideo').src === '',
    previewBgHasUrl: String(el('roomBgPreviewBox').style.backgroundImage || '').indexOf(bg) !== -1,
    rpcBgSame: (findRpcs('arcana_set_room_bg_image')[0] || { args: {} }).args.p_bg_image === bg
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "실제 상담방 안 배경이 영상이면 맨 밑바닥 <video> 레이어로 자동 반복 재생하고 정지 그림은 background-image 로 그린다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var url = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/room-bg-demo.mp4';
var room = { id: 'room-mine', bgImage: url, bgStyle: '#fff' };
app.applyRoomViewBackground(room);
var out = {
  layerShown: !el('roomBgVideoLayer').classList.contains('hidden'),
  videoSrc: el('roomBgVideo').src === url,
  muted: el('roomBgVideo').muted === true,
  loop: el('roomBgVideo').loop === true,
  playsInline: el('roomBgVideo').playsInline === true,
  surfaceDark: el('activeRoomSurface').style.background === '#120c18'
};
room.bgImage = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/room-bg-demo.webp';
app.applyRoomViewBackground(room);
out.staticLayerHidden = el('roomBgVideoLayer').classList.contains('hidden');
out.staticVideoCleared = el('roomBgVideo').src === '';
out.staticSurfaceHasUrl = String(el('activeRoomSurface').style.background || '').indexOf(room.bgImage) !== -1;
room.bgImage = '';
app.applyRoomViewBackground(room);
out.presetBg = el('activeRoomSurface').style.background === '#fff';
room.bgImage = 'https://evil.example.com/x.mp4';
app.applyRoomViewBackground(room);
out.evilTreatedAsNoBg = el('activeRoomSurface').style.background === '#fff' && el('roomBgVideoLayer').classList.contains('hidden');
globalThis.__res = out;
""",
    "서버에서 받은 bg_image Storage URL 은 상담방 안쪽 배경에만 반영되고 로비·로그인 카드에는 새지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var videoBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/bg-demo.mp4';
var legacy = 'data:image/png;base64,PPP';
var r1 = normalizeRoomRow({ id: 'r1', title: '영상 배경 방', host_name: '유진', host_id: 'u-host', bg_style: '#fff', bg_image: videoBg, card_art: '' });
var r2 = normalizeRoomRow({ id: 'r2', title: '예전 배경 방', host_name: '유진', host_id: 'u-host', bg_style: '#fff', bg_image: legacy, card_art: '' });
var r3 = normalizeRoomRow({ id: 'r3', title: '따옴표 방', host_name: '유진', host_id: 'u-host', bg_style: '#fff', bg_image: videoBg + '" onerror="x', card_art: '' });
var r4 = normalizeRoomRow({ id: 'r4', title: '스크립트 방', host_name: '유진', host_id: 'u-host', bg_style: '#fff', bg_image: 'javascript:alert(1)', card_art: '' });
var r5 = normalizeRoomRow({ id: 'r5', title: '너무 긴 배경', host_name: '유진', host_id: 'u-host', bg_style: '#fff', bg_image: 'data:image/png;base64,' + 'A'.repeat(2500000), card_art: '' });
var r6 = normalizeRoomRow({ id: 'r6', title: '카드 일러스트 방', host_name: '카드상담사', host_id: 'u-art-host', bg_style: '#fff', bg_image: videoBg, card_art: SMALL_ART });
var r7 = { id: 'r7', title: '카드만 있는 방', bgImage: '', bgStyle: '#fff', cardArt: SMALL_ART };
app.state.rooms = [r2, r1, r4, r6];
app.renderLobby();
var html = el('roomListGrid').innerHTML;
var showcase = app.loginShowcaseCounselors([r1, r6]);
var byName = {};
showcase.forEach(function (c) { byName[c.name] = c; });
app.applyRoomViewBackground(r6);
var roomUsesBgOnly = !el('roomBgVideoLayer').classList.contains('hidden') && el('roomBgVideo').src === videoBg && String(el('activeRoomSurface').style.background || '').indexOf(SMALL_ART) === -1;
app.applyRoomViewBackground(r7);
var cardArtNotLeaking = el('roomBgVideoLayer').classList.contains('hidden') && el('roomBgVideo').src === '' && el('activeRoomSurface').style.background === '#fff' && String(el('activeRoomSurface').style.background || '').indexOf(SMALL_ART) === -1;
globalThis.__res = {
  videoOk: r1.bgImage === videoBg,
  legacyOk: r2.bgImage === legacy,
  quoteDropped: r3.bgImage === '',
  evilDropped: r4.bgImage === '',
  tooLongDropped: r5.bgImage === '',
  lobbyNoBgVideo: (html.match(/<video/g) || []).length === (html.match(/class="luna-lobby-media"/g) || []).length,
  lobbyNoBgUrl: html.indexOf(videoBg) === -1,
  lobbyNoLegacyBg: html.indexOf(legacy) === -1,
  lobbyArtCards: html.split('card-art-card').length - 1,
  lobbyCardArtShown: html.indexOf("url('" + SMALL_ART + "')") !== -1,
  showcaseBgExcluded: !!(byName['유진'] && byName['유진'].media === '' && byName['카드상담사'] && byName['카드상담사'].media === SMALL_ART),
  roomUsesBgOnly: roomUsesBgOnly,
  cardArtNotLeaking: cardArtNotLeaking,
  evilNotInHtml: html.indexOf('javascript:alert') === -1
};
""",
    "상담방 배경 50MB 초과는 올리지 않고, 내담자·남의 방은 바꾸지 못한다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
var videoBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/bg-demo.mp4';
var out = {};
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('too-big.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 52428801)] } }).then(function (okBig) {
  out.bigOk = okBig;
  out.bigUploads = fakeStorageLog.uploads.length;
  out.bigToast = logs.slice();
  app.state.users = [{ id: 'u-client', name: '별빛', role: 'client', coins: 0 }];
  app.state.currentUser = 'u-client';
  app.state.rooms = [{ id: 'room-other', title: '남의 방', hostName: '유진', hostId: 'u-host', bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting' }];
  return app.handleRoomBgUpload({ target: { files: [mediaFile('bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 5000)] } }).then(function (okClient) {
    out.clientOk = okClient;
    return app.applyBgImageToOpenRooms(videoBg).then(function (res) {
      out.clientApply = res;
      app.state.users = [{ id: 'u-admin', name: '유진', role: 'admin', coins: 0 }];
      app.state.currentUser = 'u-admin';
      app.state.rooms = [
        { id: 'room-mine', title: '관리자 본인 방', hostName: '유진', hostId: 'u-admin', bgStyle: '#fff', bgImage: '', cardArt: '', status: 'waiting' },
        { id: 'room-other', title: '다른 상담사 방', hostName: '다른상담사', hostId: 'u-other', bgStyle: '#eee', bgImage: '', cardArt: '', status: 'waiting' }
      ];
      setRoomOwnerKey('room-mine', 'owner-key-mine-0123456789');
      return app.applyBgImageToOpenRooms(videoBg).then(function (res2) {
        var rpcs = findRpcs('arcana_set_room_bg_image');
        out.adminApply = res2;
        out.adminRpcs = rpcs.map(function (c) { return c.args.p_room_id; }).join(',');
        out.adminMineBg = app.state.rooms[0].bgImage === videoBg;
        out.adminOtherBg = app.state.rooms[1].bgImage;
        out.toasts = logs.slice();
        globalThis.__res = out;
        globalThis.__done = true;
      });
    });
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "방 개설 payload 의 bg_image 에 영상 Storage URL 을 싣고 위험한 값은 빈 값으로 보낸다": r"""
reset(); resetCardArt(); setupCounselorLobby();
fake.rpcResult = function () { return { data: { ok: true }, error: null }; };
var videoBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/bg-demo.mp4';
var base = { title: '배경 방', hostName: '유진', hostId: 'u-host', category: '연애', price: 50, uprightOnly: false, spreads: [3], bgStyle: '#fff', cardArt: '' };
var r1 = Object.assign({ id: 'room-bg-cloud' }, base, { bgImage: videoBg });
var r2 = Object.assign({ id: 'room-bg-evil' }, base, { bgImage: videoBg + '"); background:url(evil' });
globalThis.__done = false;
app.saveRoomToCloud(r1, 'owner-key-0000-000000000000').then(function () {
  return app.saveRoomToCloud(r2, 'owner-key-0000-000000000000');
}).then(function () {
  var rpcs = findRpcs('arcana_create_room');
  var sent1 = rpcs[0] && rpcs[0].args && rpcs[0].args.p_room ? rpcs[0].args.p_room.bg_image : 'X';
  var sent2 = rpcs[1] && rpcs[1].args && rpcs[1].args.p_room ? rpcs[1].args.p_room.bg_image : 'X';
  globalThis.__res = { sentVideoBg: sent1 === videoBg, sentEvilBg: sent2 };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담방 안쪽 배경 영상을 올려도 로비·로그인 상담방 카드(card_art)는 그대로다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_counselor_card_art', SMALL_ART);
app.state.rooms[0].cardArt = SMALL_ART;
app.counselorCardArt = SMALL_ART;
app.applyCounselorSettings();
app.selectedBgImage = '';
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('room-bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var bg = localStorage.getItem('arcana_default_bg_image') || '';
  var art = localStorage.getItem('arcana_counselor_card_art') || '';
  var cardRpcs = findRpcs('arcana_set_room_card_art');
  var bgRpcs = findRpcs('arcana_set_room_bg_image');
  var html = el('roomListGrid').innerHTML;
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY)); } catch (e) {}
  var savedMine = saved && saved.rooms ? saved.rooms.filter(function (r) { return r.id === 'room-mine'; })[0] : null;
  var pv = el('cardArtPreviewVideo');
  var summary = el('counselorSettingsSummary').textContent;
  globalThis.__res = {
    ok: ok,
    bgIsStorageUrl: bg.indexOf('card-art/lobby/') !== -1 && bg.indexOf('.mp4') !== -1,
    artKept: art === SMALL_ART,
    ownBgSame: app.state.rooms[0].bgImage === bg,
    ownArtKept: app.state.rooms[0].cardArt === SMALL_ART,
    otherBgEmpty: app.state.rooms[1].bgImage === '',
    otherArtEmpty: app.state.rooms[1].cardArt === '',
    bgRpcCount: bgRpcs.length,
    bgRpcRoom: bgRpcs.length ? bgRpcs[0].args.p_room_id : '',
    cardRpcCount: cardRpcs.length,
    savedMineArtKept: !!(savedMine && savedMine.cardArt === SMALL_ART),
    savedMineBgSame: !!(savedMine && savedMine.bgImage === bg),
    lobbyStillOldArt: html.indexOf("url('" + SMALL_ART + "')") !== -1,
    lobbyNoVideo: html.indexOf('<video src="' + bg + '"') === -1,
    cardPreviewStillArt: String(el('cardArtPreview').style.backgroundImage || '').indexOf(SMALL_ART) !== -1 && pv.classList.contains('hidden'),
    cardStatusStillIllust: el('cardArtStatus').textContent.indexOf('일러스트') !== -1,
    bgPreviewVideoShown: !el('roomBgPreviewVideo').classList.contains('hidden') && el('roomBgPreviewVideo').src === bg,
    bgStatusHasVideo: el('roomBgStatus').textContent.indexOf('영상') !== -1,
    summarySeparate: summary.indexOf('방 안쪽') !== -1 && summary.indexOf('로비 카드') !== -1
      && summary.indexOf('영상') !== -1 && summary.indexOf('일러스트') !== -1,
    toastCombined: logs.some(function (t) { return t.indexOf('함께 적용') !== -1; }),
    toastBgOnly: logs.some(function (t) { return t.indexOf('로비 상담방 카드는 그대로') !== -1; }),
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "로비·로그인 상담방 카드에 영상을 올려도 상담방 안쪽 배경(bg_image)은 그대로이고 방 안에 새지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
var oldBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/room-bg-old.mp4';
localStorage.setItem('arcana_default_bg_image', oldBg);
app.selectedBgImage = oldBg;
app.state.rooms[0].bgImage = oldBg;
app.applyCounselorSettings();
app.currentRoomId = 'room-mine';
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [mediaFile('lobby-card.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var art = localStorage.getItem('arcana_counselor_card_art') || '';
  var bgAfter = localStorage.getItem('arcana_default_bg_image') || '';
  var bgRpcs = findRpcs('arcana_set_room_bg_image');
  var html = el('roomListGrid').innerHTML;
  var summary = el('counselorSettingsSummary').textContent;
  app.applyRoomViewBackground(app.state.rooms[0]);
  var roomUsesBgOnly = !el('roomBgVideoLayer').classList.contains('hidden') && el('roomBgVideo').src === oldBg
    && String(el('activeRoomSurface').style.background || '').indexOf(art) === -1;
  app.applyRoomViewBackground({ id: 'room-art-only', bgImage: '', bgStyle: '#fff', cardArt: art });
  var roomNoBgNoCardArt = el('roomBgVideoLayer').classList.contains('hidden') && el('roomBgVideo').src === ''
    && el('activeRoomSurface').style.background === '#fff'
    && String(el('activeRoomSurface').style.background || '').indexOf(art) === -1;
  globalThis.__res = {
    ok: ok,
    artIsStorageUrl: art.indexOf('card-art/lobby/') !== -1 && art.indexOf('.mp4') !== -1,
    bgKept: bgAfter === oldBg,
    selectedBgKept: app.selectedBgImage === oldBg,
    ownBgKept: app.state.rooms[0].bgImage === oldBg,
    bgPreviewStillOldBg: el('roomBgPreviewVideo').src === oldBg && !el('roomBgPreviewVideo').classList.contains('hidden'),
    bgStatusStillVideo: el('roomBgStatus').textContent.indexOf('영상') !== -1,
    bgRpcCount: bgRpcs.length,
    cardRpcCount: findRpcs('arcana_set_room_card_art').length,
    lobbyShowsArtVideo: html.indexOf('<video src="' + art + '"') !== -1,
    lobbyNoOldBg: html.indexOf(oldBg) === -1,
    roomUsesBgOnly: roomUsesBgOnly,
    roomNoBgNoCardArt: roomNoBgNoCardArt,
    summarySeparate: summary.indexOf('방 안쪽: 영상 배경') !== -1 && summary.indexOf('로비 카드: 영상') !== -1,
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "방 배경을 기본 프리셋으로 되돌리면 bg_image 만 비우고 로비 상담방 카드 그림은 유지한다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var videoBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/room-bg-demo.mp4';
localStorage.setItem('arcana_default_bg_image', videoBg);
localStorage.setItem('arcana_counselor_card_art', SMALL_ART);
app.state.rooms[0].bgImage = videoBg;
app.state.rooms[0].cardArt = SMALL_ART;
app.applyCounselorSettings();
globalThis.__done = false;
app.setDefaultRoomBg('rose').then(function (res) {
  var bgRpcs = findRpcs('arcana_set_room_bg_image');
  var html = el('roomListGrid').innerHTML;
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY)); } catch (e) {}
  var savedMine = saved && saved.rooms ? saved.rooms.filter(function (r) { return r.id === 'room-mine'; })[0] : null;
  globalThis.__res = {
    res: res,
    presetStored: localStorage.getItem('arcana_default_bg') === 'rose',
    defaultBgImageGone: localStorage.getItem('arcana_default_bg_image') === null,
    selectedBgEmpty: app.selectedBgImage === '',
    artKept: localStorage.getItem('arcana_counselor_card_art') === SMALL_ART,
    ownBgCleared: app.state.rooms[0].bgImage === '',
    ownArtKept: app.state.rooms[0].cardArt === SMALL_ART,
    otherBgUntouched: app.state.rooms[1].bgImage === '',
    savedOwnBgCleared: !!(savedMine && savedMine.bgImage === ''),
    savedOwnArtKept: !!(savedMine && savedMine.cardArt === SMALL_ART),
    bgRpcCount: bgRpcs.length,
    bgRpcRoom: bgRpcs.length ? bgRpcs[0].args.p_room_id : '',
    bgRpcEmpty: bgRpcs.length ? bgRpcs[0].args.p_bg_image === '' : false,
    cardRpcCount: findRpcs('arcana_set_room_card_art').length,
    lobbyKeepsArt: html.indexOf("url('" + SMALL_ART + "')") !== -1,
    lobbyNoVideo: (html.match(/<video/g) || []).length === (html.match(/class="luna-lobby-media"/g) || []).length,
    bgStatusPreset: el('roomBgStatus').textContent.indexOf('기본') !== -1,
    toastDefault: logs.some(function (t) { return t.indexOf('기본 배경') !== -1 && t.indexOf('로비 카드 그림은 그대로') !== -1; }),
    toasts: logs.slice()
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "방 배경 영상을 올린 뒤 새 방을 열면 새 방에는 방 안쪽 배경(bg_image)으로만 들어가고 card_art 에는 들어가지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
app.selectedBgImage = '';
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('room-bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var bg = localStorage.getItem('arcana_default_bg_image') || '';
  var cfgArtBefore = app.getCounselorSettings().cardArt;
  app.enterRoom = function () { app._entered = true; };
  el('roomTitleInput').value = '영상 새 방';
  el('roomCategoryInput').value = '연애·재회';
  el('roomPriceInput').value = '40';
  return app.createCounselorRoom({ preventDefault: function () {} }).then(function () {
    var rpcs = findRpcs('arcana_create_room');
    var payload = rpcs.length ? rpcs[0].args.p_room : null;
    var newRoom = app.state.rooms[0];
    var saved = null;
    try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY)); } catch (e) {}
    var savedNew = saved && saved.rooms ? saved.rooms[0] : null;
    globalThis.__res = {
      uploadOk: ok,
      bgIsVideoUrl: bg.indexOf('card-art/lobby/') !== -1 && bg.indexOf('.mp4') !== -1,
      defaultCardArtEmpty: cfgArtBefore === '' && localStorage.getItem('arcana_counselor_card_art') === null,
      rpcCount: rpcs.length,
      payloadCardArtEmpty: !!(payload && payload.card_art === ''),
      payloadBgSame: !!(payload && payload.bg_image === bg),
      newRoomCardArtEmpty: !!(newRoom && newRoom.cardArt === ''),
      newRoomBgSame: !!(newRoom && newRoom.bgImage === bg),
      savedNewCardArtEmpty: !!(savedNew && savedNew.cardArt === ''),
      savedNewBgSame: !!(savedNew && savedNew.bgImage === bg),
      entered: app._entered === true,
      toasts: logs.slice()
    };
    globalThis.__done = true;
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "현재 방 4초 조회가 서버의 bg_image·card_art 를 반영하고 방금 이 기기에서 바꾼 값은 덮어쓰지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var videoBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/room-bg-demo.mp4';
app.currentRoomId = 'room-mine';
app._lastRoomMediaCheckAt = 0;
app._lastLocalMediaWriteAt = 0;
app._roomMediaChecking = false;
fake.maybeSingleResult = { data: { id: 'room-mine', bg_image: videoBg, bg_style: '#fff', title: '내 상담방', card_art: videoBg }, error: null };
var _origFrom = fake.from;
var recordedCols = '';
fake.from = function (table) {
  var q = _origFrom(table);
  var origSelect = q.select;
  q.select = function (cols) { recordedCols = cols; return origSelect.call(q, cols); };
  return q;
};
app.refreshCurrentRoomMediaFromCloud();
globalThis.__done = false;
Promise.resolve().then(function () {}).then(function () {}).then(function () {}).then(function () {
  fake.from = _origFrom;
  var out = {
    selectCols: recordedCols,
    roomBg: app.state.rooms[0].bgImage === videoBg,
    roomArt: app.state.rooms[0].cardArt === videoBg,
    savedHasVideoArt: (localStorage.getItem(STORAGE_KEY) || '').indexOf(videoBg) !== -1,
    checkingReset: app._roomMediaChecking === false
  };
  app.state.rooms[0].bgImage = videoBg;
  app.state.rooms[0].cardArt = SMALL_ART;
  app._lastLocalMediaWriteAt = Date.now();
  app._lastRoomMediaCheckAt = 0;
  fake.maybeSingleResult = { data: { id: 'room-mine', bg_image: '', bg_style: '#fff', title: '내 상담방', card_art: '' }, error: null };
  app.refreshCurrentRoomMediaFromCloud();
  Promise.resolve().then(function () {}).then(function () {}).then(function () {}).then(function () {
    out.freshBgKept = app.state.rooms[0].bgImage === videoBg;
    out.freshArtKept = app.state.rooms[0].cardArt === SMALL_ART;
    app._lastLocalMediaWriteAt = 0;
    app._lastRoomMediaCheckAt = 0;
    fake.maybeSingleResult = { data: { id: 'room-mine', bg_image: videoBg, bg_style: '#fff', title: '내 상담방' }, error: null };
    app.refreshCurrentRoomMediaFromCloud();
    Promise.resolve().then(function () {}).then(function () {}).then(function () {}).then(function () {
      out.missingArtKept = app.state.rooms[0].cardArt === SMALL_ART;
      out.finalBg = app.state.rooms[0].bgImage === videoBg;
      globalThis.__res = out;
      globalThis.__done = true;
    });
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "로비 새로고침은 서버의 bg_image·card_art 를 그대로 유지하고 로컬 옛 값으로 서버를 덮어쓰지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var videoBg = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/room-bg-demo.mp4';
app.state.rooms[0].bgImage = '';
app.state.rooms[0].cardArt = '';
fake.selectRows = [
  { id: 'room-mine', title: '내 상담방', host_name: '유진', host_id: 'u-host', category: '연애·재회', price: 50, upright_only: false, spreads: '3', bg_style: '#fff', bg_image: videoBg, card_art: videoBg, status: 'waiting', status_at: null, created_at: '' }
];
globalThis.__done = false;
app.refreshRoomsFromCloud(false).then(function () {
  var r = app.state.rooms.filter(function (x) { return x.id === 'room-mine'; })[0] || {};
  var html = el('roomListGrid').innerHTML;
  globalThis.__res = {
    bgKept: r.bgImage === videoBg,
    artKept: r.cardArt === videoBg,
    createCalls: findRpcs('arcana_create_room').length,
    cardArtCalls: findRpcs('arcana_set_room_card_art').length,
    bgCalls: findRpcs('arcana_set_room_bg_image').length,
    savedHasBoth: (localStorage.getItem(STORAGE_KEY) || '').split(videoBg).length - 1 >= 2,
    lobbyHasVideo: html.indexOf('<video src="' + videoBg + '"') !== -1
  };
  globalThis.__done = true;
});
""",
    "방 배경을 새 영상으로 바꾸면 옛 배경 파일만 서버 확인 뒤 Storage 에서 지운다 (로비 카드는 그대로)": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_sync_room_bg_to_card_art', '0');
localStorage.setItem('arcana_counselor_card_art', OLD_ART_URL);
installDeleteRpc('ok');
app.selectedBgImage = OLD_BG_URL;
app.counselorCardArt = OLD_ART_URL;
app.state.rooms[0].bgImage = OLD_BG_URL;
app.state.rooms[0].cardArt = OLD_ART_URL;
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('new-bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var bg = localStorage.getItem('arcana_default_bg_image') || '';
  var delRpcs = findRpcs('arcana_delete_unused_card_art');
  var bgRpcs = findRpcs('arcana_set_room_bg_image');
  var lastBgIdx = bgRpcs.length ? fake.calls.indexOf(bgRpcs[bgRpcs.length - 1]) : -1;
  var delIdx = delRpcs.length ? fake.calls.indexOf(delRpcs[0]) : -1;
  var delUrls = delRpcs.map(function (c) { return c.args.p_url; });
  globalThis.__res = {
    ok: ok,
    newBgIsStorageUrl: bg.indexOf('card-art/lobby/') !== -1 && bg.indexOf('.mp4') !== -1 && bg !== OLD_BG_URL,
    delCount: delRpcs.length,
    delUrlOldBg: delUrls.indexOf(OLD_BG_URL) !== -1,
    delUrlOldArt: delUrls.indexOf(OLD_ART_URL) !== -1,
    delAfterSave: lastBgIdx >= 0 && delIdx > lastBgIdx,
    removes: fakeStorageLog.removes.length,
    removeBucket: fakeStorageLog.removes[0] ? fakeStorageLog.removes[0].bucket : '',
    removePath: fakeStorageLog.removes[0] ? fakeStorageLog.removes[0].paths.join(',') : '',
    artKept: app.state.rooms[0].cardArt === OLD_ART_URL && app.counselorCardArt === OLD_ART_URL,
    bgUpdated: app.state.rooms[0].bgImage === bg,
    otherBgUntouched: app.state.rooms[1].bgImage === ''
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "방 배경을 바꿔도 옛 로비 카드 일러스트는 확인하지도, 지우지도 않는다 (별도 분리)": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_counselor_card_art', OLD_ART_URL);
installDeleteRpc('ok');
app.selectedBgImage = OLD_BG_URL;
app.counselorCardArt = OLD_ART_URL;
app.state.rooms[0].bgImage = OLD_BG_URL;
app.state.rooms[0].cardArt = OLD_ART_URL;
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('new-bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var bg = localStorage.getItem('arcana_default_bg_image') || '';
  var delRpcs = findRpcs('arcana_delete_unused_card_art');
  var delUrls = delRpcs.map(function (c) { return c.args.p_url; });
  var cardRpcs = findRpcs('arcana_set_room_card_art');
  var bgRpcs = findRpcs('arcana_set_room_bg_image');
  var lastBgIdx = bgRpcs.length ? fake.calls.indexOf(bgRpcs[bgRpcs.length - 1]) : -1;
  var bgPos = delUrls.indexOf(OLD_BG_URL);
  var bgDelIdx = bgPos >= 0 ? fake.calls.indexOf(delRpcs[bgPos]) : -1;
  globalThis.__res = {
    ok: ok,
    delCount: delRpcs.length,
    delOldBg: bgPos !== -1,
    delOldArt: delUrls.indexOf(OLD_ART_URL) !== -1,
    bgDelAfterBgSave: bgDelIdx > lastBgIdx,
    cardRpcCount: cardRpcs.length,
    removePathCount: fakeStorageLog.removes.length,
    removedPaths: fakeStorageLog.removes.map(function (r) { return r.paths.join('|'); }).join(','),
    oldArtKept: app.state.rooms[0].cardArt === OLD_ART_URL && app.counselorCardArt === OLD_ART_URL
      && localStorage.getItem('arcana_counselor_card_art') === OLD_ART_URL,
    bgUpdated: app.state.rooms[0].bgImage === bg
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "옛 방 배경과 옛 로비 카드가 같은 파일이어도 방 배경 교체는 방 배경 확인만 한 번 부른다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_counselor_card_art', OLD_BG_URL);
installDeleteRpc('ok');
app.selectedBgImage = OLD_BG_URL;
app.counselorCardArt = OLD_BG_URL;
app.state.rooms[0].bgImage = OLD_BG_URL;
app.state.rooms[0].cardArt = OLD_BG_URL;
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('new-bg.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  var delRpcs = findRpcs('arcana_delete_unused_card_art');
  globalThis.__res = {
    ok: ok,
    delCount: delRpcs.length,
    delUrlOld: delRpcs.length ? delRpcs[0].args.p_url === OLD_BG_URL : false,
    removes: fakeStorageLog.removes.length,
    removePath: fakeStorageLog.removes[0] ? fakeStorageLog.removes[0].paths.join(',') : ''
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "기본 배경으로 되돌리면 옛 배경 파일을 서버 확인 뒤 지우고 카드 그림은 그대로 둔다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_default_bg_image', OLD_BG_URL);
localStorage.setItem('arcana_counselor_card_art', OLD_ART_URL);
installDeleteRpc('ok');
app.selectedBgImage = OLD_BG_URL;
app.counselorCardArt = OLD_ART_URL;
app.state.rooms[0].bgImage = OLD_BG_URL;
app.state.rooms[0].cardArt = OLD_ART_URL;
globalThis.__done = false;
app.setDefaultRoomBg('opal').then(function (res) {
  var delRpcs = findRpcs('arcana_delete_unused_card_art');
  var bgRpcs = findRpcs('arcana_set_room_bg_image');
  var lastBgIdx = bgRpcs.length ? fake.calls.indexOf(bgRpcs[bgRpcs.length - 1]) : -1;
  var delIdx = delRpcs.length ? fake.calls.indexOf(delRpcs[0]) : -1;
  globalThis.__res = {
    delCount: delRpcs.length,
    delUrlOldBg: delRpcs.length ? delRpcs[0].args.p_url === OLD_BG_URL : false,
    delAfterSave: lastBgIdx >= 0 && delIdx > lastBgIdx,
    bgRpcEmpty: bgRpcs.length ? bgRpcs[0].args.p_bg_image === '' : false,
    removes: fakeStorageLog.removes.length,
    removePath: fakeStorageLog.removes[0] ? fakeStorageLog.removes[0].paths.join(',') : '',
    cardRpcCount: findRpcs('arcana_set_room_card_art').length,
    artKept: app.state.rooms[0].cardArt === OLD_ART_URL && app.counselorCardArt === OLD_ART_URL,
    bgCleared: app.state.rooms[0].bgImage === ''
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "상담사 카드 일러스트를 새 파일로 바꾸면 옛 카드 파일을 서버 확인 뒤 지운다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_counselor_card_art', OLD_ART_URL);
installDeleteRpc('ok');
app.counselorCardArt = OLD_ART_URL;
app.state.rooms[0].cardArt = OLD_ART_URL;
globalThis.__done = false;
app.handleCardArtUpload({ target: { files: [mediaFile('new-art.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 6 * 1024 * 1024)] } }).then(function (ok) {
  var delRpcs = findRpcs('arcana_delete_unused_card_art');
  var cardRpcs = findRpcs('arcana_set_room_card_art');
  var lastCardIdx = cardRpcs.length ? fake.calls.indexOf(cardRpcs[cardRpcs.length - 1]) : -1;
  var delIdx = delRpcs.length ? fake.calls.indexOf(delRpcs[0]) : -1;
  var art = localStorage.getItem('arcana_counselor_card_art') || '';
  globalThis.__res = {
    ok: ok,
    delCount: delRpcs.length,
    delUrlOldArt: delRpcs.length ? delRpcs[0].args.p_url === OLD_ART_URL : false,
    delAfterSave: lastCardIdx >= 0 && delIdx > lastCardIdx,
    removes: fakeStorageLog.removes.length,
    removePath: fakeStorageLog.removes[0] ? fakeStorageLog.removes[0].paths.join(',') : '',
    newArtIsStorageUrl: art.indexOf('card-art/lobby/') !== -1 && art !== OLD_ART_URL,
    stateUpdated: app.state.rooms[0].cardArt === art
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "기본으로 되돌리기(지우기)를 누르면 옛 카드 파일을 서버 확인 뒤 지운다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_counselor_card_art', OLD_ART_URL);
installDeleteRpc('ok');
app.counselorCardArt = OLD_ART_URL;
app.state.rooms[0].cardArt = OLD_ART_URL;
globalThis.__done = false;
app.clearCardArt().then(function (ok) {
  var delRpcs = findRpcs('arcana_delete_unused_card_art');
  var cardRpcs = findRpcs('arcana_set_room_card_art');
  var lastCardIdx = cardRpcs.length ? fake.calls.indexOf(cardRpcs[cardRpcs.length - 1]) : -1;
  var delIdx = delRpcs.length ? fake.calls.indexOf(delRpcs[0]) : -1;
  globalThis.__res = {
    ok: ok,
    delCount: delRpcs.length,
    delUrlOldArt: delRpcs.length ? delRpcs[0].args.p_url === OLD_ART_URL : false,
    delAfterSave: lastCardIdx >= 0 && delIdx > lastCardIdx,
    cardRpcEmpty: cardRpcs.length ? cardRpcs[0].args.p_card_art === '' : false,
    removes: fakeStorageLog.removes.length,
    removePath: fakeStorageLog.removes[0] ? fakeStorageLog.removes[0].paths.join(',') : '',
    artCleared: app.counselorCardArt === '' && app.state.rooms[0].cardArt === ''
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "아직 쓰는 파일(in_use)이나 서버 거절·Storage 실패여도 지우지 않고 업로드는 계속된다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_sync_room_bg_to_card_art', '0');
installDeleteRpc('in_use');
app.selectedBgImage = OLD_BG_URL;
app.state.rooms[0].bgImage = OLD_BG_URL;
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('a.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (okInUse) {
  var out = {
    okInUse: okInUse,
    rpcCountInUse: findRpcs('arcana_delete_unused_card_art').length,
    removesInUse: fakeStorageLog.removes.length
  };
  reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
  localStorage.setItem('arcana_sync_room_bg_to_card_art', '0');
  installDeleteRpc('error');
  app.selectedBgImage = OLD_BG_URL;
  app.state.rooms[0].bgImage = OLD_BG_URL;
  return app.handleRoomBgUpload({ target: { files: [mediaFile('b.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (okRpcErr) {
    out.okRpcErr = okRpcErr;
    out.removesRpcErr = fakeStorageLog.removes.length;
    reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
    localStorage.setItem('arcana_sync_room_bg_to_card_art', '0');
    installDeleteRpc('ok');
    fakeStorageState.removeFail = true;
    app.selectedBgImage = OLD_BG_URL;
    app.state.rooms[0].bgImage = OLD_BG_URL;
    return app.handleRoomBgUpload({ target: { files: [mediaFile('c.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (okRmErr) {
      out.okRmErr = okRmErr;
      out.removeAttempted = fakeStorageLog.removes.length;
      out.bgStillSet = (localStorage.getItem('arcana_default_bg_image') || '').indexOf('.mp4') !== -1;
      reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
      localStorage.setItem('arcana_sync_room_bg_to_card_art', '0');
      installDeleteRpc('missing');
      app.selectedBgImage = OLD_BG_URL;
      app.state.rooms[0].bgImage = OLD_BG_URL;
      return app.handleRoomBgUpload({ target: { files: [mediaFile('d.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (okMissing) {
        out.okMissing = okMissing;
        out.removesMissing = fakeStorageLog.removes.length;
        globalThis.__res = out;
        globalThis.__done = true;
      });
    });
  });
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "옛 값이 data URL 이면 삭제 확인 RPC 를 부르지 않는다": r"""
reset(); resetCardArt(); setupCounselorLobby(); installFakeStorage();
localStorage.setItem('arcana_sync_room_bg_to_card_art', '0');
installDeleteRpc('ok');
app.selectedBgImage = 'data:image/png;base64,' + 'A'.repeat(200);
app.state.rooms[0].bgImage = app.selectedBgImage;
globalThis.__done = false;
app.handleRoomBgUpload({ target: { files: [mediaFile('e.mp4', 'video/mp4', 'data:video/mp4;base64,AAAA', 8 * 1024 * 1024)] } }).then(function (ok) {
  globalThis.__res = {
    ok: ok,
    delCount: findRpcs('arcana_delete_unused_card_art').length,
    removes: fakeStorageLog.removes.length
  };
  globalThis.__done = true;
}).catch(function (e) {
  globalThis.__res = { error: String(e && e.message ? e.message : e) };
  globalThis.__done = true;
});
""",
    "예전 동기화로 로비 카드와 방 안쪽에 같은 파일이 남은 기본값은 한 번만 정리한다": r"""
reset(); resetCardArt();
var same = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/same-old.mp4';
localStorage.setItem('arcana_counselor_card_art', same);
localStorage.setItem('arcana_default_bg_image', same);
localStorage.setItem('arcana_sync_room_bg_to_card_art', '1');
localStorage.removeItem('arcana_room_decor_split_v1');
app.migrateLegacyRoomDecorDefaults();
var afterFirst = {
  artKept: localStorage.getItem('arcana_counselor_card_art') === same,
  bgCleared: localStorage.getItem('arcana_default_bg_image') === null,
  legacyGone: localStorage.getItem('arcana_sync_room_bg_to_card_art') === null,
  migratedFlag: localStorage.getItem('arcana_room_decor_split_v1') === '1'
};
localStorage.setItem('arcana_default_bg_image', same);
app.migrateLegacyRoomDecorDefaults();
var afterSecond = {
  bgKept: localStorage.getItem('arcana_default_bg_image') === same
};
globalThis.__res = { afterFirst: afterFirst, afterSecond: afterSecond };
""",
    "로그인 화면 상담사 카드에는 얼굴과 닉네임만 보이고 상태 배지(부재중·상담 중·대기중)는 숨긴다": r"""
reset(); resetCardArt(); setupCounselorLobby();
var rooms = [
  { id: 'r1', title: '방1', hostName: '유진', hostId: 'u1', cardArt: SMALL_ART, status: 'away', statusAt: '' },
  { id: 'r2', title: '방2', hostName: '오딧세이', hostId: 'u2', cardArt: '', status: 'counseling', statusAt: '' },
  { id: 'r3', title: '방3', hostName: '다른상담사', hostId: 'u3', cardArt: '', status: 'waiting', statusAt: '' }
];
app.renderAuthShowcase(rooms, []);
var html = el('authCounselorGallery').innerHTML;
globalThis.__res = {
  noStatusClass: html.indexOf('auth-counselor-status') === -1,
  noAway: html.indexOf('부재중') === -1,
  noCounseling: html.indexOf('상담 중') === -1,
  noWaiting: html.indexOf('대기중') === -1,
  hasNames: html.indexOf('유진') !== -1 && html.indexOf('오딧세이') !== -1 && html.indexOf('다른상담사') !== -1,
  hasMedia: html.indexOf(SMALL_ART) !== -1,
  cards: html.split('auth-counselor-card').length - 1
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
add("로비 카드 제목·리더 박스에서 블러·어두운 가로 박스가 사라지고 글자 그림자로 또렷하다",
    b and b["lobbyNoBlur"] is True and b["lobbyTitleShadow"] is True, b)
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
add("일러스트 카드 가운데(얼굴·일러스트)는 투명하고 블러 없이 글자 그림자로 또렷하다",
    e and e["artMiddleClear"] is True and e["artNoBlur"] is True and e["artTitleShadow"] is True, e)
add("상태 배지(● 상담 중 / 대기중)가 그대로 나온다",
    e and e["statusBadgeOn"] is True and e["statusBadgeOff"] is True, e)
add("내담자 카드에는 직접 입장 버튼 대신 상태 알림 버튼이 놓인다",
    e and e["clientNotifyOnBtn"] is True and e["clientNotifyOffBtn"] is True and e["clientNoDirectEnter"] is True, e)
add("상담방 안쪽 배경(bg_image)은 로비 카드에 새지 않고, 카드 장식이 없는 방은 기본 밤하늘 배경·어두운 글씨로 그린다",
    e and e["plainNoBgImage"] is True and e["plainDefaultBg"] is True and e["plainTitleDark"] is True, e)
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

i = res["관리자도 본인 상담방만 바꾸고 다른 상담사 방은 절대 건드리지 않는다"]
add("관리자도 hostId 가 본인인 방과 hostId 가 빈 본인 이름 방만 바꾼다",
    i and i["ok"] is True and i["mineArt"] is True and i["mineNameArt"] is True, i)
add("관리자 계정이어도 다른 상담사 방의 cardArt 는 절대 바꾸지 않는다",
    i and i["otherUnchanged"] is True and i["otherSameNameUnchanged"] is True, i)
add("서버 함수도 본인 방에만 부르고 다른 상담사 방에는 부르지 않는다",
    i and i["rpcCount"] == 2 and i["rooms"] == "room-mine,room-mine-name" and i["otherNotCalled"] is True, i)
add("모양이 이상한 그림 값은 본인 방만 비우고 남의 방은 그대로 둔다",
    i and i["ok2"] is True and i["storedAfterBad"] is None and i["badSentAsEmpty"] is True
    and i["ownCleared"] is True and i["otherStillThere"] is True, i)
add("그림 data URL 모양 점검(isSafeCardArt)이 동작한다", i and i["isSafeCheck"] is True, i)

i2 = res["내 상담방이 열려 있지 않으면 설정만 저장하고 다른 상담사 방은 그대로 두며 안내한다"]
add("열린 내 방이 없으면 서버 함수를 부르지 않고 다른 상담사 방도 그대로다",
    i2 and i2["ok"] is True and i2["rpcCount"] == 0 and i2["otherArt"] is True
    and i2["otherEmpty"] is True and i2["htmlOtherCount"] == 1, i2)
add("설정은 저장되고 앞으로 내 상담방을 열면 적용된다고 안내한다",
    i2 and i2["stored"] is True and i2["toastHasFutureNote"] is True and i2["toastNoApplied"] is True, i2)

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

n = res["파일 종류 판별: GIF·WebP·SVG·HEIC·MP4·WebM·MOV 확장자와 MIME 을 알아본다"]
info_expect = {
    "a.gif": "animated|image/gif|gif",
    "a.webp": "animated|image/webp|webp",
    "a.apng": "animated|image/apng|apng",
    "a.svg": "animated|image/svg+xml|svg",
    "a.heic": "animated|image/heic|heic",
    "a.heif": "animated|image/heif|heif",
    "a.avif": "animated|image/avif|avif",
    "a.bmp": "static|image/bmp|bmp",
    "a.jpg": "static|image/jpeg|jpg",
    "a.jpeg": "static|image/jpeg|jpg",
    "a.png": "static|image/png|png",
    "a.mp4": "video|video/mp4|mp4",
    "a.webm": "video|video/webm|webm",
    "a.mov": "video|video/quicktime|mov",
    "a.m4v": "video|video/x-m4v|m4v",
    "a.ogg": "video|video/ogg|ogg",
    "a.txt": "none|text/plain|txt",
    "a.xyz": "none||xyz",
}
add("GIF·WebP·APNG·SVG·HEIC·MP4·WebM·MOV 등을 각각 알맞은 종류·형식·확장자로 판별한다",
    n and all(n["infoMap"].get(k) == v for k, v in info_expect.items()), n)
add("영상 data URL 과 .mp4/.webm/.mov/.m4v/.ogg 경로만 영상으로 본다",
    n and n["videoData"] is True and n["videoUrlMp4"] is True and n["videoUrlWebm"] is True
    and n["videoUrlMov"] is True and n["videoUrlM4v"] is True and n["videoUrlOgg"] is True
    and n["gifNotVideo"] is True and n["pngNotVideo"] is True and n["webmNotVideo"] is True, n)

o = res["GIF·WebP·SVG·HEIC 는 canvas 로 굽지 않고 원본을 살려 저장한다"]
add("GIF·WebP·SVG·HEIC 를 올리면 canvas 압축 없이 원본 그대로 저장된다",
    o and len(o["results"]) == 4
    and all(r.get("ok") is True and r.get("preserved") is True for r in o["results"])
    and o["canvasCalls"] == 0 and o["canvasDraws"] == 0, o)

p = res["영상(MP4)과 GIF 는 Storage card-art 버킷에 올려 공개 URL 을 저장·표시한다"]
add("MP4 영상은 card-art 버킷 lobby 경로로 video/mp4 형식으로 올린다",
    p and p["ok"] is True and p["uploadCount"] == 1 and p["bucket"] == "card-art"
    and p["pathOk"] is True and p["contentType"] == "video/mp4" and p["upsert"] is False, p)
add("올린 영상의 공개 URL 이 안전 검사를 통과해 저장되고 서버 함수·내 방에도 반영된다",
    p and p["artIsStorageUrl"] is True and p["artSafe"] is True and p["rpcArtSame"] is True
    and p["mineArt"] is True, p)
add("로비 상담방 카드에 <video autoplay loop muted playsinline object-cover> 레이어와 어둠 그라데이션이 들어간다",
    p and p["lobbyVideoTag"] is True and p["lobbyBgDark"] is True and p["lobbyNoBgUrl"] is True
    and p["lobbyShade"] is True and p["lobbyShadeAfterVideo"] is True, p)
add("영상 카드 위에도 제목·상태 배지·입장 버튼이 또렷하게 보인다",
    p and p["lobbyTitle"] is True and p["lobbyBadge"] is True and p["lobbyEnterBtn"] is True, p)
add("미리보기 박스에도 <video> 레이어가 켜지고 어둠 그라데이션·흰 제목·영상 안내가 나온다",
    p and p["previewVideoShown"] is True and p["previewVideoSrc"] is True and p["previewVideoMuted"] is True
    and p["previewBgNone"] is True and p["previewShadeShown"] is True and p["previewTitleWhite"] is True
    and p["statusHasVideo"] is True and p["summaryHasVideo"] is True, p)
add("영상을 저장하면 영상 전용 한국어 안내가 뜨고, GIF 는 image/gif 로 올라가 미리보기가 이미지로 돌아간다",
    p and any("상담사 카드 영상을 저장했습니다" in t for t in p["toasts"])
    and p["gifOk"] is True and p["gifUploadCount"] == 2 and p["gifBucket"] == "card-art"
    and p["gifPathOk"] is True and p["gifContentType"] == "image/gif" and p["gifArtIsUrl"] is True
    and p["gifPreviewNotVideo"] is True and p["gifPreviewBgHasUrl"] is True, p)

q = res["내담자 로비에서도 영상 카드가 자동 반복 재생 <video> 로 그려지고 이상한 값은 버린다"]
add("내담자 로비 영상 카드에 <video autoplay loop muted playsinline> 레이어가 그려지고 어둠 그라데이션이 위에 깔린다",
    q and q["videoTag"] is True and q["videoClass"] is True and q["shadeAfterVideo"] is True
    and q["noBgImageUrl"] is True and q["darkBg"] is True, q)
add("영상 카드 위 글씨는 흰색·그림자로 또렷하고 상태 배지·상태 알림 버튼이 그대로 나온다",
    q and q["titleWhite"] is True and q["leaderWhite"] is True and q["badge"] is True
    and q["clientNotifyBtn"] is True, q)
add("허용되지 않은 영상 URL 은 버려서 로비에 <video> 나 주소가 들어가지 않는다",
    q and q["evilNoVideo"] is True and q["evilNotInHtml"] is True, q)

r = res["Storage URL 형식은 통과하고 위험한 URL·값은 거부한다"]
add("card-art 공개 URL 과 이미지·영상 data URL(GIF·WebP·SVG·HEIC·MOV 등)을 안전한 값으로 받는다",
    r and r["okUrlMp4"] is True and r["okUrlGif"] is True and r["okGifData"] is True
    and r["okWebpData"] is True and r["okSvgData"] is True and r["okHeicData"] is True
    and r["okHeifData"] is True and r["okMovData"] is True and r["okM4vData"] is True
    and r["okWebmData"] is True and r["okOggData"] is True and r["okMp4Data"] is True, r)
add("다른 호스트·다른 버킷·http·따옴표·꺾쇠·공백·상위 경로·스크립트·2,500,000자 초과는 거부한다",
    r and r["badEvilHost"] is True and r["badOtherBucket"] is True and r["badHttp"] is True
    and r["badQuote"] is True and r["badAngle"] is True and r["badSpace"] is True
    and r["badDotDot"] is True and r["badJavascript"] is True and r["badHtml"] is True
    and r["badTooLong"] is True and r["escapeAttr"] is True, r)

s = res["영상 Storage 업로드가 실패하면 작은 영상은 data URL 로 폴백하고 큰 영상·50MB 초과는 한국어로 안내한다"]
add("Storage 업로드가 실패하면 작은 영상은 data URL 로 폴백해 저장한다",
    s and s["smallOk"] is True and s["smallStored"] is True and s["uploadTried"] == 1, s)
add("큰 영상은 저장하지 않고 한국어로 용량을 안내한다",
    s and s["bigOk"] is False and s["bigStoredUnchanged"] is True
    and any("영상" in t and "120KB" in t for t in s["bigToast"]), s)
add("50MB 가 넘는 파일은 올리지 않고 50MB 안내를 띄운다",
    s and s["hugeOk"] is False and s["hugeUploadNotCalled"] is True
    and any("50MB" in t for t in s["hugeToast"]), s)

u = res["50MB 이하 영상(16MB·정확히 50MB)은 Storage 업로드로 받고 50MB를 넘으면 올리지 않는다"]
add("16MB 영상과 정확히 50MB 영상은 Storage 업로드로 받는다",
    u and u["midOk"] is True and u["midUploadCount"] == 1 and u["midGotUrl"] is True
    and u["edgeOk"] is True and u["edgeUploadCount"] == 2, u)
add("50MB 를 1바이트라도 넘으면 올리지 않고 50MB 안내를 띄운다",
    u and u["overOk"] is False and u["overUploadCount"] == 2
    and any("50MB" in t for t in u["overToast"]), u)

t = res["localStorage 용량 초과가 나도 앱이 멈추지 않고 카드 등록을 마친다"]
add("localStorage 저장이 실패해도 카드 등록·서버 반영을 마치고 멈추지 않는다",
    t and t["ok"] is True and t["roomArtSet"] is True and t["rpcCount"] == 1, t)

# ── 상담방 안 배경(모든 이미지·움직이는 그림·영상) ─────────────────────────
b1 = res["상담방 배경으로 영상을 올리면 Storage URL 로 저장되고 내 열린 방 배경·미리보기에 반영된다"]
add("상담방 배경 영상은 card-art 버킷으로 올려 공개 URL 을 저장하고 미리보기 <video> 로 반복 재생한다",
    b1 and b1["ok"] is True and b1["uploadCount"] == 1 and b1["bucket"] == "card-art"
    and b1["contentType"] == "video/mp4" and b1["bgIsStorageUrl"] is True and b1["isVideo"] is True
    and b1["selected"] is True and b1["previewVideoShown"] is True and b1["previewVideoSrc"] is True
    and b1["previewVideoMuted"] is True and b1["previewBgDark"] is True and b1["previewLabelHidden"] is True, b1)
add("상담방 배경을 올리면 본인 열린 방에만 arcana_set_room_bg_image 로 동기화하고 남의 방은 그대로 둔다",
    b1 and b1["rpcCount"] == 1 and b1["rpcRoom"] == "room-mine" and b1["rpcBgSame"] is True
    and b1["rpcKeySame"] is True and b1["ownBg"] is True and b1["otherBg"] == ""
    and any("열려 있는 내 상담방 1곳" in x for x in b1["toasts"]), b1)

b2 = res["상담방 배경으로 움직이는 그림(GIF)은 Storage 업로드·미리보기 background-image 로 받는다"]
add("상담방 배경 GIF 는 Storage 업로드 후 미리보기 background-image 로 보여 주고 영상 레이어는 숨긴다",
    b2 and b2["ok"] is True and b2["uploadCount"] == 1 and b2["pathGif"] is True
    and b2["bgIsStorageUrl"] is True and b2["notVideo"] is True
    and b2["previewVideoHidden"] is True and b2["previewVideoCleared"] is True
    and b2["previewBgHasUrl"] is True and b2["rpcBgSame"] is True, b2)

b3 = res["실제 상담방 안 배경이 영상이면 맨 밑바닥 <video> 레이어로 자동 반복 재생하고 정지 그림은 background-image 로 그린다"]
add("상담방 안 배경 영상은 roomBgVideoLayer(z-0) 의 <video> 로 muted·loop·playsinline 재생한다",
    b3 and b3["layerShown"] is True and b3["videoSrc"] is True and b3["muted"] is True
    and b3["loop"] is True and b3["playsInline"] is True and b3["surfaceDark"] is True, b3)
add("상담방 안 배경이 정지·움직이는 그림이면 기존 background-image 로, 없으면 프리셋으로 그린다",
    b3 and b3["staticLayerHidden"] is True and b3["staticVideoCleared"] is True
    and b3["staticSurfaceHasUrl"] is True and b3["presetBg"] is True
    and b3["evilTreatedAsNoBg"] is True, b3)

b4 = res["서버에서 받은 bg_image Storage URL 은 상담방 안쪽 배경에만 반영되고 로비·로그인 카드에는 새지 않는다"]
add("normalizeRoomRow 가 영상 Storage URL·예전 그림 data URL 은 받고 위험하거나 너무 긴 bg_image 는 버린다",
    b4 and b4["videoOk"] is True and b4["legacyOk"] is True and b4["quoteDropped"] is True
    and b4["evilDropped"] is True and b4["tooLongDropped"] is True, b4)
add("서버의 bg_image 는 로비 카드·로그인 갤러리에 새지 않고, 카드 일러스트가 있는 방만 card-art-card 로 그린다",
    b4 and b4["lobbyNoBgVideo"] is True and b4["lobbyNoBgUrl"] is True and b4["lobbyNoLegacyBg"] is True
    and b4["lobbyArtCards"] == 1 and b4["lobbyCardArtShown"] is True
    and b4["showcaseBgExcluded"] is True and b4["evilNotInHtml"] is True, b4)
add("상담방 안쪽 배경은 bg_image 만 쓰고 card_art 는 방 안으로 새지 않는다",
    b4 and b4["roomUsesBgOnly"] is True and b4["cardArtNotLeaking"] is True, b4)

b5 = res["상담방 배경 50MB 초과는 올리지 않고, 내담자·남의 방은 바꾸지 못한다"]
add("상담방 배경도 50MB 를 넘으면 올리지 않고 50MB 안내를 띄운다",
    b5 and b5["bigOk"] is False and b5["bigUploads"] == 0
    and any("50MB" in x for x in b5["bigToast"]), b5)
add("내담자는 상담방 배경을 올리거나 방에 반영하지 못한다",
    b5 and b5["clientOk"] is False and b5["clientApply"]["updated"] == 0
    and any("상담사·관리자만" in x for x in b5["toasts"]), b5)
add("관리자도 본인 상담방 배경만 바꾸고 다른 상담사 방은 건드리지 않는다",
    b5 and b5["adminApply"]["updated"] == 1 and b5["adminApply"]["failed"] == 0
    and b5["adminRpcs"] == "room-mine" and b5["adminMineBg"] is True
    and b5["adminOtherBg"] == "", b5)

b6 = res["방 개설 payload 의 bg_image 에 영상 Storage URL 을 싣고 위험한 값은 빈 값으로 보낸다"]
add("방 개설 payload 의 bg_image 에 영상 Storage URL 을 싣고 위험한 값은 빈 값으로 보낸다",
    b6 and b6["sentVideoBg"] is True and b6["sentEvilBg"] == "", b6)

# ── HTML 구조 정적 점검 ────────────────────────────────────────────────
body_start = html.find('id="counselorSettingsBody"')
creator_start = html.find('id="counselorRoomCreator"')
sec_start = html.find('id="cardArtSection"')
add("상담사·관리자 전용 방 꾸미기(#counselorSettingsBody) 안에 카드 일러스트 구역이 있다",
    body_start > 0 and sec_start > body_start and sec_start < creator_start and 'id="counselorSettingsBody"' in html)
sec_end = html.find('id="counselorRoomCreator"', sec_start)
sec_html = html[sec_start:sec_end] if sec_start > 0 else ''
add("카드 구역 제목이 '🖼️ 로비·로그인 상담방 카드 꾸미기'이고 상담방 안쪽 배경과 따로 저장된다고 안내한다",
    "🖼️ 로비·로그인 상담방 카드 꾸미기" in sec_html and "상담방 안쪽 배경과는 따로 저장되고 서로 바뀌지 않아요" in sec_html)
add("사진·일러스트·영상 파일 올리기 입력이 있고 app.handleCardArtUpload 를 부른다",
    'id="cardArtFileInput"' in sec_html and 'type="file"' in sec_html
    and 'accept="image/*,video/*,.gif,.webp,.avif,.bmp,.svg,.heic,.heif,.mp4,.webm,.mov,.m4v"' in sec_html
    and 'onchange="app.handleCardArtUpload(event)"' in sec_html)
add("미리보기 박스에 자동 반복 재생 <video> 레이어가 있다",
    'id="cardArtPreviewVideo"' in sec_html and 'autoplay loop muted playsinline' in sec_html
    and 'object-cover pointer-events-none' in sec_html)
add("로비 카드·미리보기 영상 레이어가 autoplay loop muted playsinline object-cover 로 그려진다",
    'autoplay loop muted playsinline preload="metadata" class="absolute inset-0 w-full h-full object-cover pointer-events-none"' in html
    and "escapeAttr(room.cardArt)" in html)
add("로비 카드 영상이 muted·loop·playsinline 으로 바로 재생을 시작하고 첫 터치 때 재시도한다",
    "this.playLobbyCardVideos();" in html and "this.armLobbyVideoGestureRetry();" in html
    and "document.querySelectorAll('#roomListGrid video')" in html
    and "v.muted = true;" in html and "v.play()" in html)
add("카드 값 검사가 Storage URL·GIF·SVG·HEIC·영상 data URL 을 받고 위험 문자·상위 경로를 막는다",
    "CARD_ART_STORAGE_URL_RE" in html and "storage\\/v1\\/object\\/public\\/card-art" in html
    and "svg\\+xml|heic|heif" in html and "video\\/(?:mp4|webm|quicktime|x-m4v|ogg)" in html
    and "CARD_ART_MAX_CHARS = 2500000" in html and "isVideoCardArt" in html
    and "function escapeAttr(value)" in html
    and "uploadCardArtToStorage(file, info)" in html
    and "prepareCardArtFile(file)" in html)
add("정지 그림만 canvas 로 압축하고 GIF·WebP·SVG·HEIC·영상은 원본 보존·Storage 업로드로 간다",
    "if (info.kind === 'static')" in html and "return await this.compressCardArtImage(file);" in html
    and "CARD_ART_PRESERVE_IMAGE_MIMES" in html and "supabaseClient.storage.from(CARD_ART_BUCKET)" in html
    and "card-art" in html and "52428800" in html and "15728640" not in html)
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
add("로비 카드가 cardArt 를 꽉 차게(cover) 넣고 흰 안개 대신 위·아래 어둠 그라데이션을 쓴다",
    "const hasCardArt = isSafeCardArt(room.cardArt)" in html
    and "background-image: url(\\'' + room.cardArt + '\\'); background-size: cover; background-position: center;" in html
    and "rgba(16,10,22,0.34)" in html and "rgba(16,10,22,0.62)" in html and "card-art-card" in html)
add("로비 카드·미리보기에서 가로 블러 박스를 없애고 가운데는 투명, 글자는 강한 그림자로 읽힌다",
    "backdrop-filter: blur(3px)" not in html and "rgba(18,12,24,0.36)" not in html
    and "rgba(16,10,22,0) 22%" in html and "rgba(16,10,22,0) 66%" in html
    and "rgba(18,12,22,0) 22%" in html and "rgba(18,12,22,0) 66%" in html
    and "text-shadow: 0 1px 6px rgba(0,0,0,0.92), 0 0 14px rgba(0,0,0,0.75)" in html
    and "title.style.textShadow = art ? '0 1px 6px rgba(0,0,0,0.92), 0 0 14px rgba(0,0,0,0.75)'" in html
    and "leader.style.textShadow = art ? '0 1px 6px rgba(0,0,0,0.92), 0 0 14px rgba(0,0,0,0.75)'" in html)
add("로비 카드에서 bgImage·bgStyle 을 쓰던 예전 흰 안개 배경 경로가 없어지고 기본 밤하늘 배경으로 그린다",
    "linear-gradient(rgba(255,255,255,0.78), rgba(255,255,255,0.88))" not in html
    and ": 'background: ' + room.bgStyle + ';'" not in html
    and "background: ' + DARK_ROOM_BG_PRESETS.opal + ';'" in html)
add("내담자 호출을 막는 권한 점검이 업로드·지우기·저장·방 반영 함수에 있다",
    all("isClientUser()" in html[html.find(sig):html.find(sig) + 500]
        for sig in ["async handleCardArtUpload(e) {", "async clearCardArt() {",
                    "async setCounselorCardArt(art, mode) {", "async applyCardArtToOpenRooms(art) {"]))
add("방 꾸미기 반영 대상은 관리자 예외 없이 본인 방(hostId·hostName)만 고른다",
    "isMyOwnRoomForCardArt(room, user)" in html
    and "if (user.role === 'admin') return true;" not in html
    and "room && room.id && this.isMyOwnRoomForCardArt(room, user)" in html)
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

mig7_path = os.path.join(ROOT, 'supabase', 'migrations', '20261218000007_상담사_카드_영상_확장.sql')
mig7 = open(mig7_path, encoding='utf-8').read() if os.path.isfile(mig7_path) else ''
add("영상 확장 마이그레이션 파일이 있고 공개 버킷 card-art(당시 15MB·image/*·video/*)를 만든다",
    'insert into storage.buckets' in mig7 and "'card-art', 'card-art', true" in mig7
    and '15728640' in mig7 and "array['image/*', 'video/*']" in mig7)
add("card-art 버킷 업로드 정책이 로그인한 기기만 안전한 경로로 허용한다",
    'create policy arcana_card_art_insert on storage.objects' in mig7
    and 'for insert to authenticated' in mig7 and "bucket_id = 'card-art'" in mig7
    and "name ~ '^[A-Za-z0-9][A-Za-z0-9._/-]{0,120}$'" in mig7)
add("arcana_card_art_is_valid 가 그림·영상 data URL 과 Storage URL 을 허용하고 2,500,000자까지 받는다",
    'create or replace function public.arcana_card_art_is_valid' in mig7
    and '2500000' in mig7 and 'svg[+]xml' in mig7 and 'heic|heif' in mig7
    and 'data:video/(mp4|webm|quicktime|x-m4v|ogg);base64' in mig7
    and 'storage/v1/object/public/card-art/' in mig7
    and "[<>\"''[:space:]]" in mig7)
add("arcana_create_room·arcana_set_room_card_art 가 새 검사 함수를 쓰고 권한 조건은 그대로다",
    mig7.count('public.arcana_card_art_is_valid(') >= 3
    and 'public.arcana_is_admin()' in mig7 and 'public.arcana_hash_key(p_owner_key)' in mig7
    and 'grant execute on function public.arcana_set_room_card_art(text, text, text) to anon, authenticated;' in mig7
    and "'reason', 'forbidden'" in mig7)

mig8_path = os.path.join(ROOT, 'supabase', 'migrations', '20261218000008_상담사_카드_영상_50MB_확대.sql')
mig8 = open(mig8_path, encoding='utf-8').read() if os.path.isfile(mig8_path) else ''
add("용량 확대 마이그레이션 파일이 card-art 버킷 file_size_limit 을 50MB(52428800)로 올린다",
    'insert into storage.buckets' in mig8 and "'card-art', 'card-art', true" in mig8
    and '52428800' in mig8 and "array['image/*', 'video/*']" in mig8
    and 'on conflict (id) do update' in mig8
    and 'file_size_limit = excluded.file_size_limit' in mig8)
add("앱 안내 문구·용량 초과 에러 메시지가 50MB 이하로 바뀌었고 15MB 문구는 남아 있지 않다",
    "영상은 50MB 이하까지 올릴 수 있고" in html and "50MB 이하의 그림·영상만 올릴 수 있습니다." in html
    and "15MB 이하" not in html and "15MB" not in html)

mig9_path = os.path.join(ROOT, 'supabase', 'migrations', '20261219000009_상담방_배경_영상_지원.sql')
mig9 = open(mig9_path, encoding='utf-8').read() if os.path.isfile(mig9_path) else ''
add("상담방 배경 마이그레이션 파일이 arcana_set_room_bg_image 를 만들고 card-art Storage URL·영상을 허용한다",
    'create or replace function public.arcana_set_room_bg_image(' in mig9
    and 'public.arcana_card_art_is_valid(v_bg)' in mig9
    and 'grant execute on function public.arcana_set_room_bg_image(text, text, text) to anon, authenticated;' in mig9
    and 'create or replace function public.arcana_create_room(p_room jsonb, p_owner_key text)' in mig9
    and 'v_bg_image' in mig9 and 'update public.rooms\n     set bg_image = v_bg' in mig9)
add("arcana_set_room_bg_image 는 주인 열쇠·관리자만 허용하고 2,500,000자·bad_bg 를 막는다",
    '2500000' in mig9 and "'bad_bg'" in mig9 and "'forbidden'" in mig9
    and 'public.arcana_hash_key(p_owner_key)' in mig9 and 'public.arcana_is_admin()' in mig9)

bg_input_pos = html.find('id="roomBgPreviewBox"')
bg_sec_start = html.rfind('<p class="text-xs font-bold text-[#2D2430] mb-1 keep-all break-words">🏠 상담방 안쪽 배경 꾸미기</p>', 0, bg_input_pos)
bg_sec_end = html.find('id="cardArtSection"', bg_input_pos)
bg_sec_html = html[bg_sec_start:bg_sec_end] if bg_sec_start > 0 and bg_sec_end > bg_sec_start else ''
add("상담방 배경 입력이 50MB 이하 이미지·움직이는 그림·영상을 받고 app.handleRoomBgUpload 를 부른다",
    'id="roomBgFileInput"' in bg_sec_html
    and 'accept="image/*,video/*,.gif,.webp,.avif,.bmp,.svg,.heic,.heif,.mp4,.webm,.mov,.m4v"' in bg_sec_html
    and 'onchange="app.handleRoomBgUpload(event)"' in bg_sec_html
    and "50MB 이하" in bg_sec_html and "자동으로 반복 재생" in bg_sec_html)
add("상담방 배경 미리보기 박스에 자동 반복 재생 <video> 레이어와 라벨이 있다",
    'id="roomBgPreviewBox"' in bg_sec_html and 'id="roomBgPreviewVideo"' in bg_sec_html
    and 'autoplay loop muted playsinline' in bg_sec_html and 'id="roomBgPreviewLabel"' in bg_sec_html)
add("상담방 안 배경(#activeRoomSurface)에 맨 밑바닥 z-0 영상 레이어와 내용을 위로 올리는 규칙이 있다",
    'id="roomBgVideoLayer"' in html and 'z-0 pointer-events-none' in html
    and 'id="roomBgVideo"' in html and 'autoplay loop muted playsinline preload="metadata"' in html
    and '#activeRoomSurface > *:not(#roomBgVideoLayer)' in html)
fn_start = html.find('async handleRoomBgUpload(e)')
fn_end = html.find('async compressCardArtImage(file)', fn_start)
fn_body = html[fn_start:fn_end] if fn_start > 0 else ''
add("handleRoomBgUpload 가 FileReader 대신 prepareCardArtFile 로 50MB 이하 이미지·영상을 받는다",
    fn_start > 0 and "const bg = await this.prepareCardArtFile(file);" in fn_body
    and "isSafeBgImage(bg)" in fn_body and "arcana_default_bg_image" in fn_body
    and "FileReader" not in fn_body)
add("applyBgImageToOpenRooms 가 arcana_set_room_bg_image 로 본인 방 배경만 동기화한다",
    "async applyBgImageToOpenRooms(bg)" in html and "supabaseClient.rpc('arcana_set_room_bg_image'" in html
    and "p_bg_image: value" in html and "isMyOwnRoomForCardArt(room, user)" in html)
add("applyRoomViewBackground 가 영상이면 roomBgVideoLayer 를 보여 주고 정지 그림이면 background-image 로 그린다",
    "applyRoomViewBackground(room) {" in html and "layer.classList.remove('hidden')" in html
    and "video.src = bg" in html and "center/cover no-repeat" in html
    and "this.applyRoomViewBackground(room);" in html)

# ── 방 꾸미기: 로비 상담방 카드 · 상담방 안쪽 배경 별도 분리 ─────────────
c1 = res["상담방 안쪽 배경 영상을 올려도 로비·로그인 상담방 카드(card_art)는 그대로다"]
add("상담방 안쪽 배경을 올리면 내 방 bg_image 만 바뀌고 card_art·로비 카드 그림은 그대로다",
    c1 and c1["ok"] is True and c1["bgIsStorageUrl"] is True and c1["artKept"] is True
    and c1["ownBgSame"] is True and c1["ownArtKept"] is True
    and c1["otherBgEmpty"] is True and c1["otherArtEmpty"] is True
    and c1["bgRpcCount"] == 1 and c1["bgRpcRoom"] == "room-mine" and c1["cardRpcCount"] == 0, c1)
add("방 배경 업로드는 card_art 서버 함수를 부르지 않고 로비 카드·카드 미리보기를 바꾸지 않는다",
    c1 and c1["lobbyStillOldArt"] is True and c1["lobbyNoVideo"] is True
    and c1["cardPreviewStillArt"] is True and c1["cardStatusStillIllust"] is True
    and c1["toastCombined"] is False and c1["toastBgOnly"] is True, c1)
add("방 배경 미리보기·상태·설정 요약은 방 안쪽(영상)과 로비 카드(일러스트)를 따로 보여 준다",
    c1 and c1["bgPreviewVideoShown"] is True and c1["bgStatusHasVideo"] is True
    and c1["summarySeparate"] is True
    and c1["savedMineArtKept"] is True and c1["savedMineBgSame"] is True, c1)

c2 = res["로비·로그인 상담방 카드에 영상을 올려도 상담방 안쪽 배경(bg_image)은 그대로이고 방 안에 새지 않는다"]
add("로비 카드에 영상을 올리면 card_art 만 바뀌고 방 안쪽 bg_image·기본 배경은 그대로다",
    c2 and c2["ok"] is True and c2["artIsStorageUrl"] is True and c2["bgKept"] is True
    and c2["selectedBgKept"] is True and c2["ownBgKept"] is True
    and c2["bgPreviewStillOldBg"] is True and c2["bgStatusStillVideo"] is True
    and c2["bgRpcCount"] == 0 and c2["cardRpcCount"] == 1, c2)
add("로비 카드에는 카드 영상이 보이고 방 안쪽 배경은 로비 카드로 바뀌지 않는다",
    c2 and c2["lobbyShowsArtVideo"] is True and c2["lobbyNoOldBg"] is True
    and c2["roomUsesBgOnly"] is True and c2["roomNoBgNoCardArt"] is True
    and c2["summarySeparate"] is True, c2)

c3 = res["방 배경을 기본 프리셋으로 되돌리면 bg_image 만 비우고 로비 상담방 카드 그림은 유지한다"]
add("프리셋으로 되돌리면 본인 방 bg_image 만 빈 값으로 되돌리고 서버에도 빈 값을 보낸다",
    c3 and c3["presetStored"] is True and c3["defaultBgImageGone"] is True
    and c3["selectedBgEmpty"] is True and c3["ownBgCleared"] is True
    and c3["savedOwnBgCleared"] is True and c3["bgRpcCount"] == 1
    and c3["bgRpcRoom"] == "room-mine" and c3["bgRpcEmpty"] is True and c3["otherBgUntouched"] is True, c3)
add("프리셋으로 되돌려도 로비 상담방 카드 그림(card_art)은 지워지지 않는다",
    c3 and c3["artKept"] is True and c3["ownArtKept"] is True and c3["savedOwnArtKept"] is True
    and c3["cardRpcCount"] == 0 and c3["lobbyKeepsArt"] is True and c3["lobbyNoVideo"] is True
    and c3["bgStatusPreset"] is True and c3["toastDefault"] is True, c3)

c4 = res["방 배경 영상을 올린 뒤 새 방을 열면 새 방에는 방 안쪽 배경(bg_image)으로만 들어가고 card_art 에는 들어가지 않는다"]
add("방 배경으로 올린 영상 URL 은 새 방 bg_image 로만 들어가고 새 방 card_art 는 비어 있다",
    c4 and c4["uploadOk"] is True and c4["bgIsVideoUrl"] is True and c4["defaultCardArtEmpty"] is True
    and c4["rpcCount"] == 1 and c4["payloadCardArtEmpty"] is True and c4["payloadBgSame"] is True
    and c4["newRoomCardArtEmpty"] is True and c4["newRoomBgSame"] is True
    and c4["savedNewCardArtEmpty"] is True and c4["savedNewBgSame"] is True and c4["entered"] is True, c4)

c5 = res["현재 방 4초 조회가 서버의 bg_image·card_art 를 반영하고 방금 이 기기에서 바꾼 값은 덮어쓰지 않는다"]
add("현재 방 조회가 card_art 칸도 골라 와 서버의 bg_image·card_art 를 방과 로컬에 반영한다",
    c5 and "card_art" in c5["selectCols"] and c5["roomBg"] is True and c5["roomArt"] is True
    and c5["savedHasVideoArt"] is True and c5["checkingReset"] is True, c5)
add("방금 이 기기에서 바꾼 bg_image·card_art 는 서버의 옛 값·빈 값으로 덮어쓰지 않는다",
    c5 and c5["freshBgKept"] is True and c5["freshArtKept"] is True, c5)
add("서버 응답에 card_art 칸이 없어도 지금 card_art 를 지우지 않는다",
    c5 and c5["missingArtKept"] is True and c5["finalBg"] is True, c5)

c6 = res["로비 새로고침은 서버의 bg_image·card_art 를 그대로 유지하고 로컬 옛 값으로 서버를 덮어쓰지 않는다"]
add("refreshRoomsFromCloud 가 서버의 bg_image·card_art 를 그대로 쓰고 서버로 덮어쓰기 호출을 하지 않는다",
    c6 and c6["bgKept"] is True and c6["artKept"] is True and c6["createCalls"] == 0
    and c6["cardArtCalls"] == 0 and c6["bgCalls"] == 0 and c6["savedHasBoth"] is True
    and c6["lobbyHasVideo"] is True, c6)

# ── 정적 점검 (별도 분리·오버플로우) ────────────────────────────────────────
lobby_start = html.find("renderLobby() {")
lobby_body = html[lobby_start:html.find("playLobbyCardVideos() {", lobby_start)] if lobby_start > 0 else ''
showcase_start = html.find("loginShowcaseCounselors(rooms, createdById) {")
showcase_body = html[showcase_start:html.find("renderAuthShowcase(rooms, rawRows) {", showcase_start)] if showcase_start > 0 else ''
add("'로비 상담방 카드에도 함께 적용' 체크박스와 동기화 함수가 없어졌다",
    'id="syncRoomBgToCardArt"' not in html and 'saveRoomBgSyncPreference' not in html
    and 'shouldSyncRoomBgToCardArt' not in html and '로비 상담방 카드에도 함께 적용' not in bg_sec_html)
add("방 꾸미기 안에 '🏠 상담방 안쪽 배경 꾸미기'와 '🖼️ 로비·로그인 상담방 카드 꾸미기' 두 칸이 제목으로 나뉜다",
    '🏠 상담방 안쪽 배경 꾸미기' in bg_sec_html and '🖼️ 로비·로그인 상담방 카드 꾸미기' in sec_html
    and 'id="roomBgSection"' in html and '안쪽 배경' in bg_sec_html and '상담방 카드(바깥)' in sec_html)
add("상담방 안쪽 배경 칸에 파일 올리기·미리보기·기본으로 되돌리기(지우기) 버튼과 상태 문구가 있다",
    'id="roomBgFileInput"' in bg_sec_html and 'id="roomBgPreviewBox"' in bg_sec_html
    and 'id="roomBgClearBtn"' in bg_sec_html and 'onclick="app.clearRoomBg()"' in bg_sec_html
    and 'id="roomBgStatus"' in bg_sec_html and '기본으로 되돌리기(지우기)' in bg_sec_html
    and 'async clearRoomBg()' in html
    and "await this.setDefaultRoomBg(preset)" in html[html.find("async clearRoomBg()"):html.find("async clearRoomBg()") + 1200])
add("handleRoomBgUpload 는 방 안쪽 배경만 바꾸고 setCounselorCardArt 로 로비 카드를 바꾸지 않는다",
    "shouldSyncRoomBgToCardArt" not in fn_body and "setCounselorCardArt" not in fn_body
    and "await this.applyBgImageToOpenRooms(bg);" in fn_body
    and "로비 상담방 카드는 그대로예요" in fn_body and "함께 적용했어요" not in fn_body)
sc_pre_start = html.find("async setCounselorCardArt(art, mode) {")
sc_pre_body = html[sc_pre_start:html.find("// 방 하나가 지금 로그인한 사용자", sc_pre_start)] if sc_pre_start > 0 else ''
add("로비 카드 영상 올리기(handleCardArtUpload·setCounselorCardArt)는 방 안쪽 배경을 바꾸지 않는다",
    sc_pre_start > 0 and "applyBgImageToOpenRooms" not in sc_pre_body and "arcana_set_room_bg_image" not in sc_pre_body
    and "arcana_default_bg_image" not in sc_pre_body)
add("예전 동기화 값은 한 번 정리하고, 같은 파일이 양쪽 기본값에 남았으면 방 안쪽 기본 배경만 비운다",
    "const LEGACY_ROOM_BG_SYNC_KEY = 'arcana_sync_room_bg_to_card_art'" in html
    and "const ROOM_DECOR_SPLIT_MIGRATED_KEY = 'arcana_room_decor_split_v1'" in html
    and "migrateLegacyRoomDecorDefaults() {" in html
    and "if (bg && art && bg === art)" in html
    and "localStorage.removeItem('arcana_default_bg_image')" in html
    and "this.migrateLegacyRoomDecorDefaults();" in html)
add("renderLobby 로비 카드에는 card_art 만 쓰고 방 안쪽 배경(bgImage·bgStyle)은 싣지 않는다",
    lobby_start > 0 and "room.bgImage" not in lobby_body and "room.bgStyle" not in lobby_body
    and "isSafeBgImage(room.bgImage)" not in lobby_body
    and "background: ' + DARK_ROOM_BG_PRESETS.opal + ';" in lobby_body)
add("loginShowcaseCounselors 로그인 화면 갤러리에도 card_art 만 쓰고 bg_image 는 섞지 않는다",
    showcase_start > 0 and "return isSafeCardArt(room.cardArt) ? room.cardArt : '';" in showcase_body
    and "isSafeBgImage(room.bgImage)" not in showcase_body)
sdb_start = html.find("async setDefaultRoomBg(preset)")
sdb_body = html[sdb_start:html.find("applyCounselorSettings() {", sdb_start)] if sdb_start > 0 else ''
add("setDefaultRoomBg 는 bg_image 만 되돌리고 setCounselorCardArt·clearCardArt 로 card_art 를 지우지 않는다",
    sdb_start > 0 and "res = await this.applyBgImageToOpenRooms('');" in sdb_body
    and "setCounselorCardArt" not in sdb_body and "clearCardArt" not in sdb_body, sdb_body[:400])
sc_start = html.find("async setCounselorCardArt(art, mode) {")
sc_body = html[sc_start:html.find("// 방 하나가 지금 로그인한 사용자", sc_start)] if sc_start > 0 else ''
add("카드 일러스트 기본값이 바뀌면 setCounselorCardArt 가 this.save() 로 저장하고 새 방도 그 값을 쓴다",
    "try { this.save(); } catch (err) {}" in sc_body
    and "const savedCardArt = this.getCounselorSettings().cardArt" in html
    and "|| (isSafeCardArt(this.counselorCardArt) ? this.counselorCardArt : '')" in html)
add("refreshCurrentRoomMediaFromCloud 가 card_art 도 조회하고 방금 이 기기에서 바꾼 값은 덮어쓰지 않는다",
    "select('id, bg_image, bg_style, title, card_art')" in html
    and "const localWriteFresh = this._lastLocalMediaWriteAt" in html
    and "Object.prototype.hasOwnProperty.call(row, 'card_art')" in html
    and "Object.prototype.hasOwnProperty.call(row, 'bg_image')" in html)
add("좁은 모바일 화면에서도 방 꾸미기 글자·미리보기·입력이 가로로 넘치지 않게 min-w-0·flex-wrap·break-words 를 갖췄다",
    'id="counselorSettingsBody" class="hidden space-y-4 min-w-0"' in html
    and 'id="roomBgFileInput"' in bg_sec_html and 'max-w-full min-w-0' in bg_sec_html
    and 'min-w-0 flex-1 overflow-hidden' in html
    and 'id="counselorSettingsSummary" class="text-[10.5px] font-semibold text-[#6B5E70] truncate min-w-0 flex-1"' in html
    and 'id="cardArtStatus" class="text-[11px] font-semibold text-[#6B5E70] keep-all min-w-0 flex-1"' in html
    and 'flex flex-wrap items-center justify-between gap-2 min-w-0' in sec_html
    and 'flex flex-wrap items-center gap-1.5 min-w-0' in sec_html
    and 'keep-all break-words' in sec_html)

# ── 이전 파일 자동 삭제 (2026-12-19) ──────────────────────────────────────
d1 = res["방 배경을 새 영상으로 바꾸면 옛 배경 파일만 서버 확인 뒤 Storage 에서 지운다 (로비 카드는 그대로)"]
add("방 배경 교체 시 옛 배경 URL 을 RPC 로 확인한 뒤 Storage API 로 지운다",
    d1 and d1["ok"] is True and d1["newBgIsStorageUrl"] is True
    and d1["delCount"] == 1 and d1["delUrlOldBg"] is True and d1["delUrlOldArt"] is False
    and d1["delAfterSave"] is True and d1["removes"] == 1
    and d1["removeBucket"] == "card-art" and d1["removePath"] == "lobby/old-bg-001.mp4", d1)
add("방 배경 교체 시 옛 카드 일러스트와 남의 방 배경은 건드리지 않는다",
    d1 and d1["artKept"] is True and d1["bgUpdated"] is True and d1["otherBgUntouched"] is True, d1)

d2 = res["방 배경을 바꿔도 옛 로비 카드 일러스트는 확인하지도, 지우지도 않는다 (별도 분리)"]
add("방 배경 교체 시 옛 방 배경만 확인해 지우고, 옛 카드 일러스트는 그대로 두며 card_art RPC·삭제 확인이 없다",
    d2 and d2["ok"] is True and d2["delCount"] == 1 and d2["delOldBg"] is True
    and d2["delOldArt"] is False and d2["bgDelAfterBgSave"] is True
    and d2["cardRpcCount"] == 0 and d2["removePathCount"] == 1
    and "lobby/old-bg-001.mp4" in d2["removedPaths"]
    and d2["oldArtKept"] is True and d2["bgUpdated"] is True, d2)

d3 = res["옛 방 배경과 옛 로비 카드가 같은 파일이어도 방 배경 교체는 방 배경 확인만 한 번 부른다"]
add("옛 방 배경과 옛 카드가 같은 파일이면 방 배경 확인·Storage 삭제를 한 번만 한다(실서버는 카드가 쓰는 중이면 in_use 로 거절)",
    d3 and d3["ok"] is True and d3["delCount"] == 1 and d3["delUrlOld"] is True
    and d3["removes"] == 1 and d3["removePath"] == "lobby/old-bg-001.mp4", d3)

d4 = res["기본 배경으로 되돌리면 옛 배경 파일을 서버 확인 뒤 지우고 카드 그림은 그대로 둔다"]
add("기본 배경으로 되돌리면 옛 배경 파일만 확인 후 지우고 카드 그림은 그대로 둔다",
    d4 and d4["delCount"] == 1 and d4["delUrlOldBg"] is True and d4["delAfterSave"] is True
    and d4["bgRpcEmpty"] is True and d4["removes"] == 1
    and d4["removePath"] == "lobby/old-bg-001.mp4" and d4["cardRpcCount"] == 0
    and d4["artKept"] is True and d4["bgCleared"] is True, d4)

d5 = res["상담사 카드 일러스트를 새 파일로 바꾸면 옛 카드 파일을 서버 확인 뒤 지운다"]
add("카드 일러스트·영상 교체 시 옛 파일을 저장 뒤 확인해 Storage 에서 지운다",
    d5 and d5["ok"] is True and d5["delCount"] == 1 and d5["delUrlOldArt"] is True
    and d5["delAfterSave"] is True and d5["removes"] == 1
    and d5["removePath"] == "lobby/old-art-002.png" and d5["newArtIsStorageUrl"] is True
    and d5["stateUpdated"] is True, d5)

d6 = res["기본으로 되돌리기(지우기)를 누르면 옛 카드 파일을 서버 확인 뒤 지운다"]
add("기본으로 되돌리기(지우기) 시 옛 카드 파일을 저장 뒤 확인해 Storage 에서 지운다",
    d6 and d6["ok"] is True and d6["delCount"] == 1 and d6["delUrlOldArt"] is True
    and d6["delAfterSave"] is True and d6["cardRpcEmpty"] is True and d6["removes"] == 1
    and d6["removePath"] == "lobby/old-art-002.png" and d6["artCleared"] is True, d6)

d7 = res["아직 쓰는 파일(in_use)이나 서버 거절·Storage 실패여도 지우지 않고 업로드는 계속된다"]
add("서버가 in_use·오류·없는 파일로 답하면 Storage 삭제를 부르지 않고 업로드도 계속된다",
    d7 and d7["okInUse"] is True and d7["rpcCountInUse"] == 1 and d7["removesInUse"] == 0
    and d7["okRpcErr"] is True and d7["removesRpcErr"] == 0
    and d7["okRmErr"] is True and d7["removeAttempted"] == 1 and d7["bgStillSet"] is True
    and d7["okMissing"] is True and d7["removesMissing"] == 0, d7)

d8 = res["옛 값이 data URL 이면 삭제 확인 RPC 를 부르지 않는다"]
add("옛 값이 Storage URL 이 아니면(data URL) 삭제 확인 RPC 를 부르지 않는다",
    d8 and d8["ok"] is True and d8["delCount"] == 0 and d8["removes"] == 0, d8)

mig11_path = os.path.join(ROOT, 'supabase', 'migrations', '20261219000011_이전_카드아트_파일_삭제.sql')
mig11 = open(mig11_path, encoding='utf-8').read() if os.path.isfile(mig11_path) else ''
add("이전 파일 삭제 마이그레이션 파일이 안전한 경로·미사용 확인 함수와 Storage 지우기 정책을 만든다",
    'arcana_delete_unused_card_art' in mig11
    and 'create or replace function public.arcana_card_art_path_from_url(p_url text)' in mig11
    and 'create or replace function public.arcana_card_art_is_used(p_name text)' in mig11
    and 'create or replace function public.arcana_delete_unused_card_art(p_url text)' in mig11
    and 'create policy arcana_card_art_delete_unused on storage.objects' in mig11
    and 'for delete to authenticated' in mig11
    and "bucket_id = 'card-art'" in mig11
    and "lobby/" in mig11
    and "'reason', 'in_use'" in mig11
    and "'reason', 'bad_url'" in mig11
    and 'grant execute on function public.arcana_delete_unused_card_art(text) to anon, authenticated;' in mig11
    and 'r.bg_image =' in mig11 and 'r.card_art =' in mig11)
add("마이그레이션은 storage.objects 를 SQL 로 직접 지우지 않고(서버 트리거가 막음) 안내 함수로 확인만 하게 했다",
    'delete from storage.objects' not in mig11
    and 'storage.allow_delete_query' not in mig11
    and 'Storage API' in mig11)
add("앱에 deleteUnusedStorageMedia 헬퍼가 있고 card-art URL 만 RPC 확인 뒤 Storage remove 로 지운다",
    "async function deleteUnusedStorageMedia(oldUrl) {" in html
    and "function cardArtStoragePath(url) {" in html
    and "supabaseClient.rpc('arcana_delete_unused_card_art', { p_url: oldUrl })" in html
    and "bucket.remove([targetPath])" in html
    and "supabaseClient.storage.from(CARD_ART_BUCKET)" in html)
add("deleteUnusedStorageMedia 는 try-catch 로 실패해도 흐름을 멈추지 않는다",
    (helper_start := html.find('async function deleteUnusedStorageMedia(oldUrl) {')) > 0
    and '      try {' in html[helper_start:helper_start + 2000]
    and '      } catch (err) {' in html[helper_start:helper_start + 2000])
add("setDefaultRoomBg·handleRoomBgUpload·setCounselorCardArt 가 바꾸기 전 값을 기억했다가 저장 뒤 deleteUnusedStorageMedia 를 부른다",
    "const prevBg = this.selectedBgImage;" in sdb_body
    and "await deleteUnusedStorageMedia(prevBg);" in sdb_body
    and "const prevBg = this.selectedBgImage;" in fn_body
    and "const prevArt = this.counselorCardArt;" not in fn_body
    and "await deleteUnusedStorageMedia(prevBg);" in fn_body
    and "const prevArt = this.counselorCardArt;" in sc_body
    and "if (prevArt && prevArt !== value) {" in sc_body
    and "await deleteUnusedStorageMedia(prevArt);" in sc_body)


# ── 예전 동기화 기본값 1회 정리 ───────────────────────────────────────────
m1 = res["예전 동기화로 로비 카드와 방 안쪽에 같은 파일이 남은 기본값은 한 번만 정리한다"]
add("예전처럼 양쪽 기본값이 같은 파일이면 방 안쪽 기본 배경만 지우고 로비 카드는 남기며, 다음부터는 건드리지 않는다",
    m1 and m1["afterFirst"]["artKept"] is True and m1["afterFirst"]["bgCleared"] is True
    and m1["afterFirst"]["legacyGone"] is True and m1["afterFirst"]["migratedFlag"] is True
    and m1["afterSecond"]["bgKept"] is True, m1)


# ── 로그인 화면 상담사 카드 상태 숨김 ──────────────────────────────────────
q1 = res["로그인 화면 상담사 카드에는 얼굴과 닉네임만 보이고 상태 배지(부재중·상담 중·대기중)는 숨긴다"]
add("로그인 화면 상담사 카드에 상태 배지(부재중·상담 중·대기중) 없이 얼굴·영상과 닉네임만 그린다",
    q1 and q1["noStatusClass"] is True and q1["noAway"] is True and q1["noCounseling"] is True
    and q1["noWaiting"] is True and q1["hasNames"] is True and q1["hasMedia"] is True
    and q1["cards"] == 3, q1)
add("로그인 화면 갤러리 코드에서 상태 배지 span·statusMeta·상태 CSS 를 없앴다",
    "auth-counselor-status" not in html and "const statusMeta = {" not in html
    and "auth-counselor-name" in html and "meta.text" not in showcase_body)
add("로비 상담방 카드의 상태 배지(● 상담 중 · 대기중 · ○ 부재중)는 그대로 남아 있다",
    "● 상담 중" in html and "○ 부재중" in html and "대기중" in html)

fails = 0
for name, ok, *rest in checks:
    print(("통과  " if ok else "실패  ") + name)
    if not ok:
        fails += 1
        if rest and rest[0] is not None:
            print("      ", json.dumps(rest[0], ensure_ascii=False)[:1500])
print("\n총 %d개 · 실패 %d개" % (len(checks), fails))
sys.exit(1 if fails else 0)
