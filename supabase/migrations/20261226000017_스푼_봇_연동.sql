-- ============================================================================
-- 아르카나 라이브 · 스푼 라디오 봇 연동 (OAuth 연결 저장소 · 1회용 state · 상태 보기 · 연동 시작 RPC)
-- 만든 날: 2026-12-26
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) public.spoon_connections  — 상담사(아르카나 회원) 1명당 스푼 연동 1개를 저장하는 표
--      · access_token / refresh_token 은 절대 클라이언트로 내려보내지 않는다.
--        (anon·authenticated 권한을 모두 회수하고 RLS를 켠다. Edge Function의 service_role 만 만진다.)
--      · user_id = auth.users.id (아르카나 로그인 계정), spoon_user_id = 스푼 /v1/me 의 userId
--      · status: connected(연동됨) / reauth_required(재연동 필요) / revoked(해제됨)
--   2) public.spoon_oauth_states — 스푼 동의 화면을 오가는 동안 쓰는 1회용 state(CSRF 방지)
--      · state 원문은 저장하지 않고 sha256 해시만 저장한다. 10분 만료 · 1회만 사용.
--   3) public.spoon_connection_status — 로그인한 본인 것만 보이는 안전한 상태 보기(토큰 칸 없음)
--      · 클라이언트는 이 뷰로 "연동됨/재연동 필요/미연동"만 확인한다.
--   4) public.arcana_spoon_oauth_start() — 로그인한 상담사·관리자가 스푼 동의 주소를 만들 때 부르는 RPC
--      · state를 만들어 DB에 저장하고, 완성된 스푼 authorize 주소를 돌려준다.
--
-- ▶ 기존 회원·방·채팅 행은 하나도 바꾸거나 지우지 않는다.
-- ▶ 여러 번 실행해도 안전하다. (if not exists / create or replace)
-- ▶ 되돌리기는 하지 않는 것을 권장한다. (되돌리려면 아래 세 표와 함수를 drop)
-- ============================================================================


-- ============================================================================
-- 1) 스푼 연동 토큰 저장 표
-- ============================================================================
create table if not exists public.spoon_connections (
  user_id          uuid primary key references auth.users(id) on delete cascade,
  spoon_user_id    text not null,
  access_token     text not null,
  refresh_token    text not null,
  scope            text not null default '',
  token_expires_at timestamptz not null,
  status           text not null default 'connected'
                     check (status in ('connected', 'reauth_required', 'revoked')),
  last_error       text,
  connected_at     timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  last_used_at     timestamptz
);

comment on table public.spoon_connections is
  '스푼 라디오 봇 OAuth 연동 토큰(상담사 1명당 1행). 서버(service_role) 전용 — 클라이언트 접근 금지.';
comment on column public.spoon_connections.user_id is '아르카나 라이브 로그인 계정(auth.users.id)';
comment on column public.spoon_connections.spoon_user_id is '스푼 GET /v1/me 의 userId (DJ 암호화 식별자)';
comment on column public.spoon_connections.token_expires_at is 'access_token 만료 시각(UTC)';
comment on column public.spoon_connections.status is 'connected / reauth_required / revoked';
comment on column public.spoon_connections.last_error is '마지막 실패 안내 문구(사용자에게 보여 줄 한국어 짧은 문장)';

-- 스푼 DJ 1명 = 연동 1개
create unique index if not exists spoon_connections_spoon_user_id_key
  on public.spoon_connections (spoon_user_id);

-- 토큰 칸을 포함한 표 전체를 클라이언트 역할에서 잠근다.
alter table public.spoon_connections enable row level security;

revoke all on table public.spoon_connections from public, anon, authenticated;
grant all on table public.spoon_connections to service_role;

drop policy if exists spoon_connections_service_role_all on public.spoon_connections;
create policy spoon_connections_service_role_all
  on public.spoon_connections
  for all
  to service_role
  using (true)
  with check (true);


-- ============================================================================
-- 2) OAuth 1회용 state 표 (CSRF 방지)
-- ============================================================================
create table if not exists public.spoon_oauth_states (
  state_hash text primary key,
  user_id    uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,
  used_at    timestamptz
);

create index if not exists spoon_oauth_states_user_id_idx
  on public.spoon_oauth_states (user_id, created_at desc);

comment on table public.spoon_oauth_states is
  '스푼 OAuth state 의 sha256 해시(1회용·10분 만료). 서버(service_role) 전용.';

alter table public.spoon_oauth_states enable row level security;

revoke all on table public.spoon_oauth_states from public, anon, authenticated;
grant all on table public.spoon_oauth_states to service_role;

drop policy if exists spoon_oauth_states_service_role_all on public.spoon_oauth_states;
create policy spoon_oauth_states_service_role_all
  on public.spoon_oauth_states
  for all
  to service_role
  using (true)
  with check (true);


-- ============================================================================
-- 3) 본인 것만 보이는 안전한 상태 보기 (토큰 칸은 없다)
-- ============================================================================
create or replace view public.spoon_connection_status
with (security_barrier = true) as
select
  c.user_id,
  c.spoon_user_id,
  c.status,
  c.scope,
  c.token_expires_at,
  c.connected_at,
  c.updated_at,
  c.last_used_at,
  c.last_error
from public.spoon_connections c
where c.user_id = auth.uid();

comment on view public.spoon_connection_status is
  '로그인한 본인의 스푼 연동 상태(토큰 제외). authenticated 만 select 가능.';

revoke all on table public.spoon_connection_status from public, anon, authenticated;
grant select on table public.spoon_connection_status to authenticated;


-- ============================================================================
-- 4) 스푼 연동 시작 RPC — state 생성 + authorize 주소 반환
--    · 로그인한 상담사(counselor) 또는 관리자(admin)만 호출 가능
--    · 같은 사용자가 미사용 state를 5개 넘게 쌓지 못한다.
-- ============================================================================
create or replace function public.arcana_spoon_oauth_start()
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_uid        uuid := auth.uid();
  v_role       text;
  v_state      text;
  v_hash       text;
  v_expires    timestamptz := now() + interval '10 minutes';
  v_client_id  constant text := 'f4e49a5a-9ea7-4f4a-bb59-42d30f44fa80';
  v_redirect   constant text := 'https://bjtbsvzwlaycudlhtmmx.supabase.co/functions/v1/spoon-oauth-callback';
  v_scope      constant text := 'me.read live.read chat.send';
begin
  if v_uid is null then
    return jsonb_build_object('ok', false, 'reason', 'not_authenticated',
                              'message', '로그인 후 다시 시도해 주세요.');
  end if;

  select p.role into v_role
    from public.profiles p
   where p.id = v_uid;

  if v_role is null or v_role not in ('counselor', 'admin') then
    return jsonb_build_object('ok', false, 'reason', 'counselor_only',
                              'message', '상담사 또는 관리자만 스푼 연동을 할 수 있습니다.');
  end if;

  -- 지난 state 정리: 하루 지난 것 전부, 본인 미사용분은 최근 5개만 남기고 삭제
  delete from public.spoon_oauth_states
   where expires_at < now() - interval '1 day';

  delete from public.spoon_oauth_states s
   where s.state_hash in (
     select s2.state_hash
       from public.spoon_oauth_states s2
      where s2.user_id = v_uid
        and s2.used_at is null
      order by s2.created_at desc
      offset 5
   );

  -- state: 32바이트 난수(hex 64자). DB에는 sha256 해시만 저장한다.
  v_state := replace(gen_random_uuid()::text, '-', '')
          || replace(gen_random_uuid()::text, '-', '');
  v_hash := encode(sha256(convert_to(v_state, 'UTF8')), 'hex');

  insert into public.spoon_oauth_states (state_hash, user_id, expires_at)
  values (v_hash, v_uid, v_expires);

  return jsonb_build_object(
    'ok', true,
    'state', v_state,
    'expires_at', v_expires,
    'authorize_url',
      'https://developers.spooncast.net/kr/oauth/authorize'
      || '?response_type=code'
      || '&client_id=' || v_client_id
      || '&redirect_uri=' || replace(replace(v_redirect, ':', '%3A'), '/', '%2F')
      || '&scope=' || replace(v_scope, ' ', '%20')
      || '&state=' || v_state
  );
end;
$function$;

revoke all on function public.arcana_spoon_oauth_start() from public, anon;
grant execute on function public.arcana_spoon_oauth_start() to authenticated;


-- ============================================================================
-- 적용 확인용 조회 (참고)
-- ============================================================================
-- select table_name, column_name, data_type
--   from information_schema.columns
--  where table_schema = 'public'
--    and table_name in ('spoon_connections', 'spoon_oauth_states', 'spoon_connection_status')
--  order by table_name, ordinal_position;
-- select grantee, privilege_type from information_schema.role_table_grants
--  where table_schema = 'public' and table_name in ('spoon_connections', 'spoon_oauth_states', 'spoon_connection_status');
