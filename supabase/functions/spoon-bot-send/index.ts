// ============================================================================
// 아르카나 라이브 · 스푼 봇 채팅 전송 Edge Function (spoon-bot-send)
// 배포 설정: verify_jwt = true (로그인한 아르카나 라이브 정식 회원 본인의 세션 JWT 필요)
//
// 요청: POST /functions/v1/spoon-bot-send
//   Authorization: Bearer <아르카나 로그인 세션 access_token>
//   apikey: <공개(publishable) 키>
//   Content-Type: application/json
//   본문 { kind, includeArcana?, ... }
//
//  【기본 모드 — 매너 좋은 범용 방송 매니저】 '아르카나 라이브' 를 언급하지 않는다.
//   kind = 'intro'          { includeArcana? }  봇 첫 입장 자기소개 (방장님이 봇을 켰을 때)
//          'welcome'        { nickname? }      청취자 입장 환영·인사
//          'like_react'                        좋아요·하트 감사 리액션
//          'thanks_gift'    { nickname? }      선물·응원 감사 리액션
//          'break'                             잠시 휴식·준비 중 안내
//          'closing'                           오늘 방송 마감 감사 안내
//          'custom'         { message }        방장이 직접 쓴 자유 멘트 (200자 이내, 문구를 바꾸지 않고 그대로 전송)
//   → 이 종류들에 includeArcana: true 를 명시했을 때만 아르카나 라이브 안내 문장을 뒤에 덧붙인다.
//
//  【방별 말투·인사 학습 (spoon_connections.bot_style)】
//   방장님이 arcana_spoon_set_bot_style RPC 로 저장해 둔 자기 방의 문구·말투를 먼저 재사용한다(외부 AI 없음).
//     bot_style = { tone:'warm'|'bright'|'calm', greetings:[...], likeReactions:[...], thanksReactions:[...], roomIntro:'...' }
//   · greetings     → welcome 에서 우선 사용 (없으면 tone 기본 문구)
//   · likeReactions → like_react 에서 우선 사용
//   · thanksReactions → thanks_gift 에서 우선 사용
//   · roomIntro     → intro 문구 끝에 붙임
//   · 예시 문구 안의 {nickname} 은 보낼 때 닉네임으로 바뀐다(닉네임이 없으면 자리를 비운다).
//   · 같은 예시가 여러 개면 무작위로 고르며, variant(정수) 를 주면 그 순번으로 고정된다.
//
//  【아르카나 라이브 (타로) 전용】 방장이 타로 상담을 진행할 때만 쓴다 — 기본적으로 서비스명이 들어간다.
//   kind = 'call_next'      { nickname, includeArcana? } 다음 내담자 호명
//                                                       (includeArcana:false 면 서비스명 없이 호명만)
//          'queue_status'   { count? }    현재 대기 인원 + 타로 신청 안내
//                                         count 를 안 넣으면 오늘(KST) speaker_queue 의 waiting 수를 자동 집계
//          'open'                         타로 접수 시작 안내
//   (kind 를 빼고 message 만 보내면 custom 으로 처리)
//   dryRun: true 를 함께 보내면 스푼으로 보내지 않고 만들어진 문구(text)만 미리보기로 돌려준다(연동 불필요).
//
// 문구에는 스푼 공식·제휴로 오인될 표현을 쓰지 않는다. 서비스명은 '아르카나 라이브' 표기만 쓴다.
// 200자 제한은 UTF-16 code unit 기준으로 서버에서 검사한다 (스푼 규칙과 동일).
//
// 흐름
//   1) JWT 의 sub(로그인 사용자) → profiles.role 이 client/counselor/admin 인지 확인
//      (아르카나 라이브 정식 회원이면 누구나 사용. 익명 세션·프로필 없음은 403 forbidden_role)
//   2) spoon_connections 에서 본인 연동 토큰 읽기 (표는 service_role 전용)
//   3) 만료 5분 전이면 refresh_token 으로 갱신 (회전하는 새 refresh_token 저장)
//   4) GET  /v1/live        — 방송 중(404 → 안내) · 채팅 얼림(isChatFrozen)
//   5) POST /v1/live/chat   — 204 성공. 401/502 는 토큰 갱신·백오프 후 1회 재시도
//
// 응답(공통): JSON { ok, code, message, ... } — 사용자에게 그대로 보여 줄 수 있는 한국어
//   성공 200 { ok:true, code:'sent', kind, text, length, count?, live:{liveId,title,listenerCount} }
//   실패 400 bad_request / invalid_kind / invalid_message / message_too_long /
//            invalid_nickname / invalid_count
//        401 not_authenticated (게이트웨이가 JWT 없음·무효를 먼저 막는다)
//        403 forbidden_role
//        409 not_connected / reauth_required / not_live / chat_frozen / bot_blocked / missing_scope
//        429 rate_limited
//        502 upstream_error
//
// 환경변수(Edge Function 시크릿): SPOON_CLIENT_ID, SPOON_CLIENT_SECRET
//   (SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 는 Supabase 가 자동 주입)
// 선택: SPOON_BASE_URL (기본 https://kr-openapi.spooncast.net)
//
// 주의: 토큰·시크릿 값은 응답·로그에 절대 남기지 않는다(상태 코드·오류 코드만 기록).
// ============================================================================

const SPOON_BASE_URL = (Deno.env.get('SPOON_BASE_URL') ?? 'https://kr-openapi.spooncast.net').replace(/\/+$/, '');
const SPOON_CLIENT_ID = Deno.env.get('SPOON_CLIENT_ID') ?? '';
const SPOON_CLIENT_SECRET = Deno.env.get('SPOON_CLIENT_SECRET') ?? '';
const SUPABASE_URL = Deno.env.get('SUPABASE_URL') ?? '';
const SERVICE_KEY = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '';

const APP_ORIGIN_DEFAULT = 'https://ddakdagury80-crypto.github.io';
const ALLOWED_ORIGINS = new Set([
  APP_ORIGIN_DEFAULT,
  'https://majestic-swan-9cefb4.netlify.app', // 옛 백업 주소
  'http://localhost:8888',
  'http://localhost:3000',
  'http://127.0.0.1:8888',
]);

const SERVICE_NAME = '아르카나 라이브';
// 아르카나 라이브 정식 회원(내담자·상담사·관리자)만 봇 채팅을 보낼 수 있다.
const ALLOWED_ROLES = new Set(['client', 'counselor', 'admin']);
const MAX_MESSAGE_LEN = 200; // UTF-16 code units — 스푼 /v1/live/chat 규칙
const MAX_NICKNAME_LEN = 30;
const REFRESH_MARGIN_MS = 5 * 60 * 1000;

type Kind =
  | 'intro' | 'welcome' | 'like_react' | 'thanks_gift' | 'break' | 'closing' | 'custom'
  | 'call_next' | 'queue_status' | 'open';
const KINDS: Kind[] = [
  'intro', 'welcome', 'like_react', 'thanks_gift', 'break', 'closing', 'custom',
  'call_next', 'queue_status', 'open',
];
// 아르카나 라이브(타로) 전용 종류 — 방장이 원해서 쓰는 것
const ARCANA_KINDS: Kind[] = ['call_next', 'queue_status', 'open'];

type Conn = {
  user_id: string;
  spoon_user_id: string;
  access_token: string;
  refresh_token: string;
  scope: string;
  token_expires_at: string;
  status: string;
  bot_style?: unknown;
};

// ---------------------------------------------------------------- CORS / 응답

function corsHeaders(req: Request): Record<string, string> {
  const origin = req.headers.get('Origin') ?? '';
  const allow = ALLOWED_ORIGINS.has(origin) ? origin : APP_ORIGIN_DEFAULT;
  return {
    'Access-Control-Allow-Origin': allow,
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Max-Age': '86400',
    'Vary': 'Origin',
  };
}

function jsonOut(
  cors: Record<string, string>,
  status: number,
  payload: Record<string, unknown>,
  extra: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      ...cors,
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      ...extra,
    },
  });
}

// ---------------------------------------------------------------- 유틸

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function b64urlDecode(s: string): string {
  const b64 = s.replace(/-/g, '+').replace(/_/g, '/');
  return atob(b64 + '='.repeat((4 - (b64.length % 4)) % 4));
}

// 게이트웨이(verify_jwt)가 서명·만료를 확인한 JWT 에서 sub 만 꺼낸다.
function jwtSub(req: Request): string | null {
  const h = req.headers.get('Authorization') ?? '';
  const m = h.match(/^Bearer\s+(.+)$/i);
  if (!m) return null;
  const parts = m[1].split('.');
  if (parts.length !== 3) return null;
  try {
    const payload = JSON.parse(b64urlDecode(parts[1]));
    return typeof payload?.sub === 'string' && payload.sub ? payload.sub : null;
  } catch (_e) {
    return null;
  }
}

function cleanInline(input: unknown): string {
  return String(input ?? '')
    .replace(/[\u0000-\u001F\u007F]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function kstDateKey(): string {
  return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
}

async function rest(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set('apikey', SERVICE_KEY);
  headers.set('Authorization', `Bearer ${SERVICE_KEY}`);
  headers.set('Accept', 'application/json');
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  return await fetch(`${SUPABASE_URL}/rest/v1/${path}`, { ...init, headers });
}

// ---------------------------------------------------------------- DB (service_role 전용 표)

async function getUserProfile(uid: string): Promise<{ role: string; nickname: string } | null> {
  const res = await rest(`profiles?id=eq.${uid}&select=role,nickname`);
  if (!res.ok) return null;
  const rows = await res.json().catch(() => []);
  if (!Array.isArray(rows) || !rows[0]) return null;
  return { role: String(rows[0].role ?? ''), nickname: String(rows[0].nickname ?? '') };
}

async function getConn(uid: string): Promise<Conn | null> {
  const res = await rest(
    `spoon_connections?user_id=eq.${uid}&select=user_id,spoon_user_id,access_token,refresh_token,scope,token_expires_at,status,bot_style`,
  );
  if (!res.ok) return null;
  const rows = await res.json().catch(() => []);
  return Array.isArray(rows) && rows[0] ? rows[0] as Conn : null;
}

async function updateConn(uid: string, patch: Record<string, unknown>): Promise<void> {
  try {
    await rest(`spoon_connections?user_id=eq.${uid}`, {
      method: 'PATCH',
      headers: { Prefer: 'return=minimal' },
      body: JSON.stringify(patch),
    });
  } catch (_e) { /* 상태 기록 실패는 본 응답을 막지 않는다 */ }
}

async function markReauth(uid: string): Promise<void> {
  await updateConn(uid, {
    status: 'reauth_required',
    last_error: '스푼 연동이 만료되었습니다. 아르카나 봇 화면에서 다시 연동해 주세요.',
    updated_at: new Date().toISOString(),
  });
}

// 오늘(KST) 아직 부르지 않은 대기 인원 수 (speaker_queue.session_key = KST 날짜)
async function countWaitingToday(): Promise<number | null> {
  try {
    const res = await rest(`speaker_queue?session_key=eq.${kstDateKey()}&status=eq.waiting&select=id`);
    if (!res.ok) return null;
    const rows = await res.json().catch(() => null);
    return Array.isArray(rows) ? rows.length : null;
  } catch (_e) {
    return null;
  }
}

// ---------------------------------------------------------------- 스푼 토큰

function needsRefresh(conn: Conn): boolean {
  const exp = new Date(conn.token_expires_at).getTime();
  if (!Number.isFinite(exp)) return true;
  return exp - Date.now() <= REFRESH_MARGIN_MS;
}

type RefreshResult =
  | { ok: true; conn: Conn }
  | { ok: false; reason: 'reauth_required' | 'upstream_error' };

async function refreshTokens(conn: Conn): Promise<RefreshResult> {
  if (!SPOON_CLIENT_ID || !SPOON_CLIENT_SECRET) {
    console.error('[spoon-bot-send] spoon secrets are not configured');
    return { ok: false, reason: 'upstream_error' };
  }
  let res: Response;
  try {
    res = await fetch(`${SPOON_BASE_URL}/v1/oauth/token`, {
      method: 'POST',
      headers: {
        Authorization: `Basic ${btoa(`${SPOON_CLIENT_ID}:${SPOON_CLIENT_SECRET}`)}`,
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: new URLSearchParams({ grant_type: 'refresh_token', refresh_token: conn.refresh_token }),
    });
  } catch (_e) {
    return { ok: false, reason: 'upstream_error' };
  }

  if (res.ok) {
    const t = await res.json().catch(() => null) as Record<string, unknown> | null;
    const accessToken = String(t?.access_token ?? '');
    const refreshToken = String(t?.refresh_token ?? '');
    if (!accessToken || !refreshToken) return { ok: false, reason: 'upstream_error' };
    const expiresIn = Number.isFinite(Number(t?.expires_in)) ? Number(t?.expires_in) : 3600;
    const scope = String(t?.scope ?? conn.scope ?? '');
    const now = new Date();
    const patch = {
      access_token: accessToken,
      refresh_token: refreshToken,
      token_expires_at: new Date(now.getTime() + expiresIn * 1000).toISOString(),
      scope,
      status: 'connected',
      last_error: null,
      updated_at: now.toISOString(),
    };
    // 같은 옛 refresh_token 으로 두 요청이 동시에 갱신하는 경우를 막기 위해 조건부로 저장한다.
    const upd = await rest(
      `spoon_connections?user_id=eq.${conn.user_id}&refresh_token=eq.${encodeURIComponent(conn.refresh_token)}`,
      { method: 'PATCH', headers: { Prefer: 'return=representation' }, body: JSON.stringify(patch) },
    ).catch(() => null);
    const rows = upd && upd.ok ? await upd.json().catch(() => []) : [];
    if (Array.isArray(rows) && rows[0]) return { ok: true, conn: rows[0] as Conn };
    // 다른 요청이 먼저 갱신했거나 조건부 저장이 빗나감 → DB 최신 행 재확인
    const fresh = await getConn(conn.user_id);
    if (fresh && fresh.refresh_token !== conn.refresh_token) return { ok: true, conn: fresh };
    if (fresh && fresh.refresh_token === conn.refresh_token) {
      // 우리가 받은 새 토큰 쌍으로 그대로 저장(조건 불일치가 일시적이었던 경우)
      await updateConn(conn.user_id, patch);
      return { ok: true, conn: { ...conn, ...patch } as Conn };
    }
    return { ok: false, reason: 'upstream_error' };
  }

  let errCode = '';
  try {
    const j = await res.json();
    errCode = String(j?.error ?? '');
  } catch (_e) { /* 본문 없음 */ }
  console.error('[spoon-bot-send] token refresh failed', res.status, errCode);

  if (res.status === 400 || res.status === 401) {
    // 다른 요청이 이미 갱신해 새 토큰이 저장됐는지 먼저 확인한다.
    const fresh = await getConn(conn.user_id);
    if (
      fresh && fresh.refresh_token !== conn.refresh_token &&
      new Date(fresh.token_expires_at).getTime() > Date.now() + 60_000
    ) {
      return { ok: true, conn: fresh };
    }
    await markReauth(conn.user_id);
    return { ok: false, reason: 'reauth_required' };
  }
  return { ok: false, reason: 'upstream_error' };
}

// ---------------------------------------------------------------- 스푼 API

function spoonFetch(path: string, token: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set('Authorization', `Bearer ${token}`);
  headers.set('Accept', 'application/json');
  return fetch(`${SPOON_BASE_URL}${path}`, { ...init, headers });
}

async function detailCodeOf(res: Response): Promise<string> {
  try {
    const text = await res.text();
    if (!text) return '';
    const j = JSON.parse(text);
    return String(j?.detailCode ?? '');
  } catch (_e) {
    return '';
  }
}

// ---------------------------------------------------------------- 문구 만들기

type Built = { ok: true; text: string; count?: number } | { ok: false; code: string; message: string };

// 선택 닉네임(비어 있어도 되는 칸) — 있으면 다듬고, 너무 길면 잘라서 오류 대신 안전하게 쓴다.
function optionalNickname(input: unknown): string {
  const n = cleanInline(input);
  return n.length > MAX_NICKNAME_LEN ? n.slice(0, MAX_NICKNAME_LEN).trim() : n;
}

// ---------------------------------------------------------------- 방별 말투·인사 (bot_style)

type Tone = 'warm' | 'bright' | 'calm';
type BotStyle = {
  tone: Tone;
  greetings: string[];
  likeReactions: string[];
  thanksReactions: string[];
  roomIntro: string;
};

function sanitizeStyle(raw: unknown): BotStyle {
  const s = (raw && typeof raw === 'object' && !Array.isArray(raw)) ? raw as Record<string, unknown> : {};
  const tone: Tone = (s.tone === 'bright' || s.tone === 'calm' || s.tone === 'warm') ? s.tone : 'warm';
  const arr = (v: unknown): string[] => Array.isArray(v)
    ? v.filter((x): x is string => typeof x === 'string')
      .map((x) => x.replace(/[\u0000-\u001F\u007F]+/g, ' ').replace(/\s+/g, ' ').trim())
      .filter((x) => x.length > 0 && x.length <= MAX_MESSAGE_LEN)
      .slice(0, 12)
    : [];
  const roomIntro = typeof s.roomIntro === 'string'
    ? s.roomIntro.replace(/[\u0000-\u001F\u007F]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, MAX_MESSAGE_LEN)
    : '';
  return {
    tone,
    greetings: arr(s.greetings),
    likeReactions: arr(s.likeReactions),
    thanksReactions: arr(s.thanksReactions),
    roomIntro,
  };
}

function pickFrom(list: string[], variant?: number): string {
  if (variant !== undefined && Number.isInteger(variant)) {
    return list[((variant % list.length) + list.length) % list.length];
  }
  const a = new Uint32Array(1);
  crypto.getRandomValues(a);
  return list[a[0] % list.length];
}

// {nickname} / {nickname}님 자리를 채운다. 닉네임이 없으면 자리를 비우고 문장부호를 정리한다.
function applyNickname(tpl: string, nickname: string): string {
  let out = tpl.replace(/\{nickname\}님/g, nickname ? `${nickname}님` : '')
               .replace(/\{nickname\}/g, nickname);
  if (!nickname) {
    out = out.replace(/\s*,\s*(?=[!.?~]|$)/g, '').replace(/^\s*[,.]\s*/, '');
  }
  return out.replace(/\s+/g, ' ').replace(/\s+([!,?])/g, '$1').trim();
}

const TONE_DEFAULTS: Record<Tone, Record<'intro' | 'welcome' | 'like_react' | 'thanks_gift' | 'break' | 'closing', string>> = {
  warm: {
    intro: '안녕하세요! 방장님 방송 진행을 도와드리는 매니저 봇입니다. 편하게 즐겨 주세요 :)',
    welcome: '어서 오세요! 편하게 방송 즐겨 주세요 :)',
    like_react: '좋아요 감사합니다! 덕분에 방송 분위기가 더 따뜻해졌어요 :)',
    thanks_gift: '선물 감사합니다! 큰 응원에 힘이 나요 :)',
    break: '잠시 휴식 시간을 가질게요. 곧 다시 이어서 방송할게요. 조금만 기다려 주세요 :)',
    closing: '오늘 방송 함께해 주셔서 감사합니다. 다음 방송에서 다시 만나요 :)',
  },
  bright: {
    intro: '안녕하세요! 방장님 방송 진행을 도와드리는 매니저 봇입니다. 오늘도 신나게 즐겨 주세요 :)',
    welcome: '어서 오세요! 오늘도 신나게 즐겨 주세요 :)',
    like_react: '좋아요 감사합니다! 덕분에 방송 분위기가 확 살아났어요 :)',
    thanks_gift: '선물 감사합니다! 큰 응원 덕분에 힘이 솟아요 :)',
    break: '잠깐 쉬어 갈게요! 금방 돌아올 테니 조금만 기다려 주세요 :)',
    closing: '오늘 방송 즐거우셨나요? 함께해 주셔서 감사합니다! 다음에 또 만나요 :)',
  },
  calm: {
    intro: '안녕하세요. 방장님 방송 진행을 도와드리는 매니저 봇입니다. 편안하게 즐겨 주세요.',
    welcome: '어서 오세요. 편안하게 방송을 즐겨 주세요 :)',
    like_react: '좋아요 감사합니다. 따뜻한 마음 잘 받았어요 :)',
    thanks_gift: '선물 감사합니다. 보내 주신 마음에 힘이 납니다 :)',
    break: '잠시 휴식 시간을 가질게요. 곧 다시 이어서 방송하겠습니다.',
    closing: '오늘 방송 함께해 주셔서 감사합니다. 다음 방송에서 다시 만나요 :)',
  },
};

function buildMessage(
  kind: Kind,
  body: Record<string, unknown>,
  autoCount: number | null,
  style: BotStyle,
  variant?: number,
): Built {
  // 아르카나 라이브 안내를 '명시적으로' 켰는지 (기본 false — 방장이 원할 때만)
  const includeArcana = body.includeArcana === true;

  // ── 자유 멘트: 절대 문구를 바꾸거나 서비스명을 붙이지 않는다 ──
  if (kind === 'custom') {
    const raw = typeof body.message === 'string' ? body.message : '';
    const text = raw.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '').trim();
    if (!text) return { ok: false, code: 'invalid_message', message: '보낼 문구가 비어 있습니다.' };
    return { ok: true, text };
  }

  // ── 아르카나 라이브 (타로) 전용 ──
  if (kind === 'call_next') {
    const nickname = cleanInline(body.nickname ?? body.name);
    if (!nickname) return { ok: false, code: 'invalid_nickname', message: '부를 내담자 닉네임을 넣어 주세요.' };
    if (nickname.length > MAX_NICKNAME_LEN) {
      return { ok: false, code: 'invalid_nickname', message: `닉네임은 ${MAX_NICKNAME_LEN}자까지 넣을 수 있습니다.` };
    }
    // call_next 는 기본으로 아르카나 안내를 포함하고, includeArcana:false 일 때만 빼는 것을 허용한다.
    const text = body.includeArcana === false
      ? `다음 내담자: ${nickname}님! 순번을 확인해 주세요.`
      : `[${SERVICE_NAME}] 다음 내담자: ${nickname}님! 앱 '${SERVICE_NAME}'의 '오늘의 내담자 줄'에서 순번을 확인해 주세요.`;
    return { ok: true, text };
  }

  if (kind === 'queue_status') {
    let count: number;
    if (body.count !== undefined && body.count !== null && body.count !== '') {
      const n = Number(body.count);
      if (!Number.isInteger(n) || n < 0 || n > 9999) {
        return { ok: false, code: 'invalid_count', message: '대기 인원은 0부터 9999 사이의 정수로 넣어 주세요.' };
      }
      count = n;
    } else {
      count = autoCount ?? 0;
    }
    const text = count > 0
      ? `[${SERVICE_NAME}] 지금 타로 대기 ${count}명이에요. 앱 '${SERVICE_NAME}' 로비의 '오늘의 내담자 줄'에서 방송 닉네임으로 신청해 주세요.`
      : `[${SERVICE_NAME}] 지금 타로 대기 중인 분은 없어요. 앱 '${SERVICE_NAME}' 로비의 '오늘의 내담자 줄'에서 방송 닉네임으로 신청해 주세요.`;
    return { ok: true, text, count };
  }

  if (kind === 'open') {
    return {
      ok: true,
      text: `[${SERVICE_NAME}] 오늘 타로 상담 접수를 시작합니다. 앱 '${SERVICE_NAME}' 로비의 '오늘의 내담자 줄'에서 방송 닉네임으로 신청해 주세요.`,
    };
  }

  // ── 매너 좋은 범용 방송 매니저 (기본: 아르카나 라이브 언급 없음) ──
  // 1순위: 방장님이 저장해 둔 그 방의 문구(bot_style), 2순위: 말투(tone) 기본 문구
  const td = TONE_DEFAULTS[style.tone];
  const arcanaNote: Record<string, string> = {
    intro: ` 타로 상담은 앱 '${SERVICE_NAME}'의 '오늘의 내담자 줄'에서 신청하실 수 있어요.`,
    welcome: ` 타로 상담은 앱 '${SERVICE_NAME}'의 '오늘의 내담자 줄'에서 신청하실 수 있어요.`,
    like_react: ` 타로 상담 신청은 앱 '${SERVICE_NAME}'에서 해 주세요.`,
    thanks_gift: ` 타로 상담은 앱 '${SERVICE_NAME}'의 '오늘의 내담자 줄'에서 신청하실 수 있어요.`,
    break: ` 타로 접수는 앱 '${SERVICE_NAME}'의 '오늘의 내담자 줄'에서 이어서 받을게요.`,
    closing: ` 타로 상담 신청은 앱 '${SERVICE_NAME}'에서 하실 수 있어요.`,
  };
  const withArcana = (base: string) => includeArcana ? base + (arcanaNote[kind] ?? '') : base;

  if (kind === 'intro') {
    const base = td.intro + (style.roomIntro ? ` ${style.roomIntro}` : '');
    return { ok: true, text: withArcana(base) };
  }

  if (kind === 'welcome') {
    const nickname = optionalNickname(body.nickname ?? body.name);
    let base: string;
    if (style.greetings.length > 0) {
      base = applyNickname(pickFrom(style.greetings, variant), nickname);
    } else {
      base = nickname ? `${nickname}님, ${td.welcome}` : td.welcome;
    }
    return { ok: true, text: withArcana(base) };
  }

  if (kind === 'like_react') {
    const nickname = optionalNickname(body.nickname ?? body.name);
    const base = style.likeReactions.length > 0
      ? applyNickname(pickFrom(style.likeReactions, variant), nickname)
      : (nickname ? `${nickname}님, ${td.like_react}` : td.like_react);
    return { ok: true, text: withArcana(base) };
  }

  if (kind === 'thanks_gift') {
    const nickname = optionalNickname(body.nickname ?? body.name);
    let base: string;
    if (style.thanksReactions.length > 0) {
      base = applyNickname(pickFrom(style.thanksReactions, variant), nickname);
    } else {
      base = nickname ? `${nickname}님, ${td.thanks_gift}` : td.thanks_gift;
    }
    return { ok: true, text: withArcana(base) };
  }

  if (kind === 'break') {
    return { ok: true, text: withArcana(td.break) };
  }

  // closing
  return { ok: true, text: withArcana(td.closing) };
}

// ---------------------------------------------------------------- 메인

Deno.serve(async (req) => {
  const cors = corsHeaders(req);

  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 204, headers: cors });
  }
  if (req.method !== 'POST') {
    return jsonOut(cors, 405, { ok: false, code: 'method_not_allowed', message: 'POST 로만 호출할 수 있습니다.' }, { Allow: 'POST' });
  }

  try {
    // 1) 로그인 사용자 확인 (게이트웨이가 JWT 서명·만료를 이미 확인했다)
    const uid = jwtSub(req);
    if (!uid) {
      return jsonOut(cors, 401, { ok: false, code: 'not_authenticated', message: '로그인이 필요합니다.' });
    }

    const profile = await getUserProfile(uid);
    if (!profile || !ALLOWED_ROLES.has(profile.role)) {
      return jsonOut(cors, 403, {
        ok: false,
        code: 'forbidden_role',
        message: '아르카나 라이브 정식 회원만 방송 채팅을 보낼 수 있습니다.',
      });
    }

    // 2) 요청 본문 확인
    let body: Record<string, unknown>;
    try {
      const parsed = await req.json();
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('not_object');
      body = parsed as Record<string, unknown>;
    } catch (_e) {
      return jsonOut(cors, 400, { ok: false, code: 'bad_request', message: '요청 본문이 올바른 JSON 이 아닙니다.' });
    }

    let kindRaw = typeof body.kind === 'string' ? body.kind.trim() : '';
    if (!kindRaw && typeof body.message === 'string') kindRaw = 'custom'; // message만 보내면 custom
    if (!KINDS.includes(kindRaw as Kind)) {
      return jsonOut(cors, 400, {
        ok: false,
        code: 'invalid_kind',
        message: `kind 는 ${KINDS.join(', ')} 중 하나여야 합니다.`,
        allowed: KINDS,
      });
    }
    const kind = kindRaw as Kind;

    // 3) 본인 스푼 연동 확인 (토큰·방별 말투 bot_style 을 함께 읽는다)
    const conn0 = await getConn(uid);
    let conn = conn0;
    const style = sanitizeStyle(conn0?.bot_style);
    let variant: number | undefined;
    if (typeof body.variant === 'number' && Number.isInteger(body.variant)) variant = body.variant;
    else if (typeof body.variant === 'string' && /^-?\d+$/.test(body.variant)) variant = Number(body.variant);

    // 4) 문구 만들기 (queue_status 이고 count 를 직접 안 줬을 때만 오늘 대기 수 자동 집계)
    let autoCount: number | null = null;
    if (kind === 'queue_status' && (body.count === undefined || body.count === null || body.count === '')) {
      autoCount = await countWaitingToday();
    }
    const built = buildMessage(kind, body, autoCount, style, variant);
    if (!built.ok) {
      return jsonOut(cors, 400, { ok: false, code: built.code, message: built.message });
    }
    const text = built.text;
    if (text.length > MAX_MESSAGE_LEN) {
      return jsonOut(cors, 400, {
        ok: false,
        code: 'message_too_long',
        message: `문구는 ${MAX_MESSAGE_LEN}자까지 보낼 수 있습니다. (지금 ${text.length}자)`,
      });
    }

    // 미리보기: dryRun:true 면 스푼으로 보내지 않고 만들어진 문구만 돌려준다 (연동 불필요 · 방별 말투는 연동돼 있으면 반영)
    if (body.dryRun === true) {
      const preview: Record<string, unknown> = {
        ok: true,
        code: 'dry_run',
        message: '연결하지 않고 문구만 만들었습니다.',
        kind,
        arcanaKind: ARCANA_KINDS.includes(kind),
        mentionsArcana: text.includes(SERVICE_NAME),
        text,
        length: text.length,
      };
      if (typeof built.count === 'number') preview.count = built.count;
      return jsonOut(cors, 200, preview);
    }

    // 5) 본인 스푼 연동이 실제로 보낼 수 있는 상태인지 확인
    if (!conn) {
      return jsonOut(cors, 409, {
        ok: false,
        code: 'not_connected',
        message: '스푼 연동이 되어 있지 않습니다. 아르카나 봇 화면에서 스푼 연동을 먼저 해 주세요.',
      });
    }
    if (conn.status !== 'connected') {
      return jsonOut(cors, 409, {
        ok: false,
        code: 'reauth_required',
        message: '스푼 연동이 만료되었습니다. 아르카나 봇 화면에서 다시 연동해 주세요.',
      });
    }

    if (needsRefresh(conn)) {
      const r = await refreshTokens(conn);
      if (!r.ok) {
        if (r.reason === 'reauth_required') {
          return jsonOut(cors, 409, {
            ok: false,
            code: 'reauth_required',
            message: '스푼 연동이 만료되었습니다. 아르카나 봇 화면에서 다시 연동해 주세요.',
          });
        }
        return jsonOut(cors, 502, {
          ok: false,
          code: 'upstream_error',
          message: '스푼 서버가 잠시 응답하지 않았습니다. 잠시 뒤 다시 시도해 주세요.',
        });
      }
      conn = r.conn;
    }

    // 5) GET /v1/live — 방송 중 · 채팅 얼림 확인
    let liveRes = await spoonFetch('/v1/live', conn.access_token);
    if (liveRes.status === 401) {
      const r = await refreshTokens(conn);
      if (!r.ok) return refreshFailedOut(cors, r.reason);
      conn = r.conn;
      liveRes = await spoonFetch('/v1/live', conn.access_token);
    }
    if (liveRes.status === 502 || liveRes.status === 500) {
      await sleep(500);
      liveRes = await spoonFetch('/v1/live', conn.access_token);
    }
    if (liveRes.status === 429) return rateLimitedOut(cors, liveRes);
    if (liveRes.status === 404) {
      return jsonOut(cors, 409, { ok: false, code: 'not_live', message: '지금 스푼 방송 중이 아니어서 보내지 못했습니다.' });
    }
    if (liveRes.status === 401) {
      await markReauth(uid);
      return jsonOut(cors, 409, {
        ok: false,
        code: 'reauth_required',
        message: '스푼 연동이 만료되었습니다. 아르카나 봇 화면에서 다시 연동해 주세요.',
      });
    }
    if (!liveRes.ok) {
      console.error('[spoon-bot-send] /v1/live failed', liveRes.status);
      return jsonOut(cors, 502, {
        ok: false,
        code: 'upstream_error',
        message: '스푼 서버가 잠시 응답하지 않았습니다. 잠시 뒤 다시 시도해 주세요.',
      });
    }
    const live = await liveRes.json().catch(() => null) as Record<string, unknown> | null;
    if (live && live.isChatFrozen === true) {
      return jsonOut(cors, 409, { ok: false, code: 'chat_frozen', message: '지금 방송 채팅이 얼려져 있어 보내지 못했습니다.' });
    }

    // 6) POST /v1/live/chat — 성공은 본문 없는 204
    let chatRes = await sendChat(conn.access_token, text);
    if (chatRes.status === 401) {
      const r = await refreshTokens(conn);
      if (!r.ok) return refreshFailedOut(cors, r.reason);
      conn = r.conn;
      chatRes = await sendChat(conn.access_token, text);
    }
    if (chatRes.status === 502 || chatRes.status === 500) {
      await sleep(600);
      chatRes = await sendChat(conn.access_token, text);
    }

    if (chatRes.status === 204) {
      await updateConn(uid, { last_used_at: new Date().toISOString(), last_error: null });
      const payload: Record<string, unknown> = {
        ok: true,
        code: 'sent',
        message: '방송 채팅으로 보냈습니다.',
        kind,
        arcanaKind: ARCANA_KINDS.includes(kind),
        mentionsArcana: text.includes(SERVICE_NAME),
        text,
        length: text.length,
        live: {
          liveId: live?.liveId ?? null,
          title: live?.title ?? '',
          listenerCount: live?.listenerCount ?? null,
        },
      };
      if (typeof built.count === 'number') payload.count = built.count;
      return jsonOut(cors, 200, payload);
    }
    if (chatRes.status === 429) return rateLimitedOut(cors, chatRes);
    if (chatRes.status === 404) {
      return jsonOut(cors, 409, { ok: false, code: 'not_live', message: '지금 스푼 방송 중이 아니어서 보내지 못했습니다.' });
    }
    if (chatRes.status === 400) {
      const detail = await detailCodeOf(chatRes);
      console.error('[spoon-bot-send] chat rejected 400', detail);
      return jsonOut(cors, 400, {
        ok: false,
        code: 'invalid_message',
        message: '스푼이 문구를 받아들이지 않았습니다. 문구를 확인해 주세요.',
      });
    }
    if (chatRes.status === 403) {
      const detail = await detailCodeOf(chatRes);
      if (detail === 'OAPI_MNGR_0208') {
        return jsonOut(cors, 409, { ok: false, code: 'chat_frozen', message: '지금 방송 채팅이 얼려져 있어 보내지 못했습니다.' });
      }
      if (detail === 'OAPI_MNGR_0209') {
        return jsonOut(cors, 409, {
          ok: false,
          code: 'bot_blocked',
          message: '방송에서 봇이 차단되어 보내지 못했습니다. 스푼 방송 설정을 확인해 주세요.',
        });
      }
      console.error('[spoon-bot-send] chat forbidden', detail || '(no detailCode)');
      return jsonOut(cors, 409, {
        ok: false,
        code: 'missing_scope',
        message: '스푼 채팅 전송 권한이 없습니다. 스푼 연동을 다시 해 주세요.',
      });
    }
    if (chatRes.status === 401) {
      await markReauth(uid);
      return jsonOut(cors, 409, {
        ok: false,
        code: 'reauth_required',
        message: '스푼 연동이 만료되었습니다. 아르카나 봇 화면에서 다시 연동해 주세요.',
      });
    }
    console.error('[spoon-bot-send] /v1/live/chat unexpected', chatRes.status);
    return jsonOut(cors, 502, {
      ok: false,
      code: 'upstream_error',
      message: '스푼 서버가 잠시 응답하지 않았습니다. 잠시 뒤 다시 시도해 주세요.',
    });
  } catch (e) {
    console.error('[spoon-bot-send] unexpected', e instanceof Error ? e.message : String(e));
    return jsonOut(cors, 500, {
      ok: false,
      code: 'server_error',
      message: '일시적인 오류가 발생했습니다. 잠시 뒤 다시 시도해 주세요.',
    });
  }
});

function sendChat(token: string, text: string): Promise<Response> {
  return spoonFetch('/v1/live/chat', token, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text }),
  });
}

function refreshFailedOut(cors: Record<string, string>, reason: 'reauth_required' | 'upstream_error'): Response {
  if (reason === 'reauth_required') {
    return jsonOut(cors, 409, {
      ok: false,
      code: 'reauth_required',
      message: '스푼 연동이 만료되었습니다. 아르카나 봇 화면에서 다시 연동해 주세요.',
    });
  }
  return jsonOut(cors, 502, {
    ok: false,
    code: 'upstream_error',
    message: '스푼 서버가 잠시 응답하지 않았습니다. 잠시 뒤 다시 시도해 주세요.',
  });
}

function rateLimitedOut(cors: Record<string, string>, res: Response): Response {
  const retryAfter = res.headers.get('Retry-After');
  const extra: Record<string, string> = {};
  if (retryAfter) extra['Retry-After'] = retryAfter;
  return jsonOut(
    cors,
    429,
    {
      ok: false,
      code: 'rate_limited',
      message: '지금 채팅이 몰려 보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.',
    },
    extra,
  );
}
