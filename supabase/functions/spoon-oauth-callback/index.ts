// ============================================================================
// 아르카나 라이브 · 스푼 OAuth 콜백 Edge Function (spoon-oauth-callback)
// 배포 설정: verify_jwt = false (스푼이 DJ 브라우저를 이 주소로 리디렉트하므로)
//
// 흐름
//   1) DJ 브라우저가 ?code=...&state=... (또는 ?error=...) 로 돌아온다.
//   2) state 는 DB(spoon_oauth_states)에 sha256 해시로 1회만 저장된 값과 대조한다.
//      → 로그인한 아르카나 라이브 정식 회원(client·counselor·admin)만 발급할 수 있고
//        10분 만료 · 1회용 → CSRF 방지.
//   3) 스푼 POST /v1/oauth/token (Basic 인증, form-urlencoded) 으로 code → 토큰 교환.
//   4) GET /v1/me 로 DJ 식별자(userId) 확인.
//   5) public.spoon_connections 에 저장(서비스 롤 전용 표). 이전 토큰은 베스트 에포트로 폐기.
//   6) 아르카나 라이브 앱으로 결과를 리디렉트한다.
//        성공: {APP}?spoon=connected
//        실패: {APP}?spoon=error&spoon_code=<코드>&spoon_msg=<한국어 안내>
//
// 환경변수(Edge Function 시크릿): SPOON_CLIENT_ID, SPOON_CLIENT_SECRET
//   (SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 는 Supabase 가 자동 주입)
// 선택: SPOON_BASE_URL(기본 https://kr-openapi.spooncast.net),
//       SPOON_REDIRECT_URI(기본 이 함수의 공개 주소), ARCANA_APP_URL(기본 GitHub Pages 주소)
//
// 주의: 토큰·시크릿 값은 로그에 절대 남기지 않는다(상태 코드·오류 코드만 기록).
// ============================================================================

const SPOON_BASE_URL = (Deno.env.get('SPOON_BASE_URL') ?? 'https://kr-openapi.spooncast.net').replace(/\/+$/, '');
const SPOON_CLIENT_ID = Deno.env.get('SPOON_CLIENT_ID') ?? '';
const SPOON_CLIENT_SECRET = Deno.env.get('SPOON_CLIENT_SECRET') ?? '';
const SPOON_REDIRECT_URI = Deno.env.get('SPOON_REDIRECT_URI') ??
  'https://bjtbsvzwlaycudlhtmmx.supabase.co/functions/v1/spoon-oauth-callback';
const APP_URL = Deno.env.get('ARCANA_APP_URL') ?? 'https://ddakdagury80-crypto.github.io/arcana-live/';

const SUPABASE_URL = Deno.env.get('SUPABASE_URL') ?? '';
const SERVICE_KEY = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '';

// 아르카나 라이브 정식 회원(내담자·상담사·관리자)만 스푼 연동 가능.
// 익명 세션·프로필 행 없음(role '')은 거부한다.
const ALLOWED_ROLES = new Set(['client', 'counselor', 'admin']);

function appRedirect(params: Record<string, string>): Response {
  const u = new URL(APP_URL);
  for (const [k, v] of Object.entries(params)) u.searchParams.set(k, v);
  return new Response(null, {
    status: 302,
    headers: {
      Location: u.toString(),
      'Cache-Control': 'no-store',
      'Referrer-Policy': 'no-referrer',
    },
  });
}

function fail(code: string, msg: string): Response {
  return appRedirect({ spoon: 'error', spoon_code: code, spoon_msg: msg });
}

function success(): Response {
  return appRedirect({ spoon: 'connected' });
}

async function rest(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set('apikey', SERVICE_KEY);
  headers.set('Authorization', `Bearer ${SERVICE_KEY}`);
  headers.set('Accept', 'application/json');
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  return await fetch(`${SUPABASE_URL}/rest/v1/${path}`, { ...init, headers });
}

async function sha256Hex(s: string): Promise<string> {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

// 폐기는 베스트 에포트 — 실패해도 연동 저장을 막지 않는다.
async function revokeToken(token: string): Promise<void> {
  if (!token || !SPOON_CLIENT_ID || !SPOON_CLIENT_SECRET) return;
  try {
    await fetch(`${SPOON_BASE_URL}/v1/oauth/revoke`, {
      method: 'POST',
      headers: {
        Authorization: `Basic ${btoa(`${SPOON_CLIENT_ID}:${SPOON_CLIENT_SECRET}`)}`,
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: new URLSearchParams({ token }),
    });
  } catch (_e) {
    // 무시
  }
}

Deno.serve(async (req) => {
  try {
    if (req.method !== 'GET') {
      return new Response('Method Not Allowed', { status: 405, headers: { Allow: 'GET' } });
    }

    const url = new URL(req.url);
    const state = (url.searchParams.get('state') ?? '').trim();
    const code = (url.searchParams.get('code') ?? '').trim();
    const oauthError = (url.searchParams.get('error') ?? '').trim();

    if (!state || state.length > 512) {
      return fail('invalid_state', '연동 요청 정보가 올바르지 않습니다. 앱에서 다시 시도해 주세요.');
    }

    // 1) state 1회 소비: 해시 일치 · 미사용 · 미만료 → 사용 처리하고 user_id 받기
    const hash = await sha256Hex(state);
    const nowIso = new Date().toISOString();
    const consumeRes = await rest(
      `spoon_oauth_states?state_hash=eq.${hash}&used_at=is.null&expires_at=gt.${encodeURIComponent(nowIso)}`,
      {
        method: 'PATCH',
        headers: { Prefer: 'return=representation' },
        body: JSON.stringify({ used_at: nowIso }),
      },
    );
    if (!consumeRes.ok) {
      console.error('[spoon-oauth-callback] state lookup failed', consumeRes.status);
      return fail('server_error', '일시적인 오류가 발생했습니다. 잠시 뒤 다시 시도해 주세요.');
    }
    const consumed = await consumeRes.json().catch(() => []);
    const stateRow = Array.isArray(consumed) ? consumed[0] : null;
    if (!stateRow || typeof stateRow.user_id !== 'string') {
      return fail('invalid_state', '연동 요청이 만료되었거나 이미 사용되었습니다. 앱에서 다시 시도해 주세요.');
    }
    const userId: string = stateRow.user_id;

    // 2) 스푼이 돌려준 오류
    if (oauthError) {
      if (oauthError === 'access_denied') {
        return fail('denied', '스푼 연동을 허용하지 않으셨습니다. 다시 시도해 주세요.');
      }
      if (oauthError === 'invalid_scope') {
        return fail('invalid_scope', '스푼 앱에 등록되지 않은 권한입니다. 설정을 확인해 주세요.');
      }
      return fail('oauth_error', '스푼 연동 동의가 완료되지 않았습니다. 다시 시도해 주세요.');
    }
    if (!code) {
      return fail('missing_code', '스푼 인가 코드가 없습니다. 앱에서 다시 시도해 주세요.');
    }
    if (code.length > 2048) {
      return fail('invalid_code', '스푼 인가 코드가 올바르지 않습니다. 앱에서 다시 시도해 주세요.');
    }

    // 3) 정식 회원 역할 확인 (client·counselor·admin 만. 프로필 없음·익명 세션은 거부)
    const roleRes = await rest(`profiles?id=eq.${userId}&select=role`);
    if (!roleRes.ok) {
      console.error('[spoon-oauth-callback] role lookup failed', roleRes.status);
      return fail('server_error', '일시적인 오류가 발생했습니다. 잠시 뒤 다시 시도해 주세요.');
    }
    const roleRows = await roleRes.json().catch(() => []);
    const role = Array.isArray(roleRows) && roleRows[0] ? String(roleRows[0].role ?? '') : '';
    if (!ALLOWED_ROLES.has(role)) {
      return fail('forbidden', '아르카나 라이브 정식 회원만 스푼 연동을 할 수 있습니다.');
    }

    if (!SPOON_CLIENT_ID || !SPOON_CLIENT_SECRET) {
      console.error('[spoon-oauth-callback] spoon secrets are not configured');
      return fail('server_config', '스푼 앱 설정이 아직 준비되지 않았습니다. 관리자에게 알려 주세요.');
    }

    // 4) 인가 코드 → 토큰 교환
    let tokenRes: Response;
    try {
      tokenRes = await fetch(`${SPOON_BASE_URL}/v1/oauth/token`, {
        method: 'POST',
        headers: {
          Authorization: `Basic ${btoa(`${SPOON_CLIENT_ID}:${SPOON_CLIENT_SECRET}`)}`,
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: new URLSearchParams({
          grant_type: 'authorization_code',
          code,
          redirect_uri: SPOON_REDIRECT_URI,
        }),
      });
    } catch (_e) {
      return fail('token_failed', '스푼 서버에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    }
    if (!tokenRes.ok) {
      let errCode = '';
      try {
        const j = await tokenRes.json();
        errCode = String(j?.error ?? '');
      } catch (_e) { /* 본문 없음 */ }
      console.error('[spoon-oauth-callback] token exchange failed', tokenRes.status, errCode);
      if (errCode === 'invalid_grant') {
        return fail('code_expired', '스푼 인가 코드가 만료되었거나 이미 사용되었습니다. 앱에서 다시 시도해 주세요.');
      }
      if (errCode === 'invalid_client') {
        return fail('server_config', '스푼 앱 인증 설정에 문제가 있습니다. 관리자에게 알려 주세요.');
      }
      return fail('token_failed', '스푼 토큰 교환에 실패했습니다. 잠시 뒤 다시 시도해 주세요.');
    }
    const tokenBody = await tokenRes.json().catch(() => null) as Record<string, unknown> | null;
    const accessToken = String(tokenBody?.access_token ?? '');
    const refreshToken = String(tokenBody?.refresh_token ?? '');
    const expiresIn = Number.isFinite(Number(tokenBody?.expires_in)) ? Number(tokenBody?.expires_in) : 3600;
    const scope = String(tokenBody?.scope ?? '');
    if (!accessToken || !refreshToken) {
      return fail('token_failed', '스푼 토큰 응답이 올바르지 않습니다. 다시 시도해 주세요.');
    }

    // 5) /v1/me — 이 토큰이 가리키는 DJ 식별자
    let meRes: Response;
    try {
      meRes = await fetch(`${SPOON_BASE_URL}/v1/me`, {
        headers: { Authorization: `Bearer ${accessToken}`, Accept: 'application/json' },
      });
    } catch (_e) {
      return fail('me_failed', '스푼 DJ 정보를 확인하지 못했습니다. 다시 시도해 주세요.');
    }
    if (!meRes.ok) {
      console.error('[spoon-oauth-callback] /v1/me failed', meRes.status);
      return fail('me_failed', '스푼 DJ 정보를 확인하지 못했습니다. 다시 시도해 주세요.');
    }
    const me = await meRes.json().catch(() => null) as Record<string, unknown> | null;
    const spoonUserId = String(me?.userId ?? '');
    if (!spoonUserId) {
      return fail('me_failed', '스푼 DJ 정보를 확인하지 못했습니다. 다시 시도해 주세요.');
    }

    // 6) 이전 연동 정리 (베스트 에포트) — 같은 DJ의 다른 아르카나 계정 · 같은 계정의 옛 토큰
    const oldMineRes = await rest(`spoon_connections?user_id=eq.${userId}&select=refresh_token`);
    const oldMine = oldMineRes.ok ? await oldMineRes.json().catch(() => []) : [];
    const oldOthersRes = await rest(
      `spoon_connections?spoon_user_id=eq.${encodeURIComponent(spoonUserId)}&user_id=neq.${userId}&select=user_id,refresh_token`,
    );
    const oldOthers = oldOthersRes.ok ? await oldOthersRes.json().catch(() => []) : [];
    const oldTokens = [
      ...(Array.isArray(oldMine) ? oldMine : []),
      ...(Array.isArray(oldOthers) ? oldOthers : []),
    ];
    for (const row of oldTokens) {
      const rt = String(row?.refresh_token ?? '');
      if (rt && rt !== refreshToken) await revokeToken(rt);
    }
    if (Array.isArray(oldOthers) && oldOthers.length > 0) {
      await rest(
        `spoon_connections?spoon_user_id=eq.${encodeURIComponent(spoonUserId)}&user_id=neq.${userId}`,
        { method: 'DELETE' },
      );
    }

    // 7) 저장 (user_id 기준 upsert)
    const now = new Date();
    const upsertRes = await rest('spoon_connections?on_conflict=user_id', {
      method: 'POST',
      headers: { Prefer: 'resolution=merge-duplicates,return=minimal' },
      body: JSON.stringify({
        user_id: userId,
        spoon_user_id: spoonUserId,
        access_token: accessToken,
        refresh_token: refreshToken,
        scope,
        token_expires_at: new Date(now.getTime() + expiresIn * 1000).toISOString(),
        status: 'connected',
        last_error: null,
        connected_at: now.toISOString(),
        updated_at: now.toISOString(),
      }),
    });
    if (!upsertRes.ok) {
      const detail = (await upsertRes.text().catch(() => '')).slice(0, 300);
      console.error('[spoon-oauth-callback] save failed', upsertRes.status, detail);
      return fail('save_failed', '연동 정보를 저장하지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    }

    return success();
  } catch (e) {
    console.error('[spoon-oauth-callback] unexpected', e instanceof Error ? e.message : String(e));
    return fail('server_error', '일시적인 오류가 발생했습니다. 잠시 뒤 다시 시도해 주세요.');
  }
});
