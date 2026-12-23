-- ============================================================================
-- 아르카나 라이브 · 구글 원터치 '회원가입 유형(타로 상담사 / 일반 내담자)' 초기 역할 선택
-- 만든 날: 2026-12-24
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 왜 필요한가
--   · 회원가입 탭에서 '타로 상담사'를 고르고 구글로 바로 가입(signInWithOAuth)하면,
--     Auth 계정이 새로 생기면서 handle_new_user 트리거가 profiles 행을 role='client' 로
--     먼저 만들어 버린다.
--   · profiles 의 arcana_guard_profiles 트리거는 일반 사용자의 UPDATE 시 role 을 항상
--     old.role 로 되돌리므로, 앱이 곧바로 role='counselor' 로 고칠 수 없다.
--   · 그래서 '방금 가입한 본인 계정'에 한해서만 client → counselor 로 1회 바꿀 수 있는
--     작은 SECURITY DEFINER RPC 를 둔다.
--
-- ▶ 이 파일이 하는 일 (최소 수정 · 여러 번 실행해도 안전)
--   1) public.arcana_set_my_initial_role(p_role text) 추가
--      · auth.uid() 가 있어야 하고, 본인 profiles 행만 대상으로 한다.
--      · p_role 은 'counselor' 만 허용한다. ('client'·'admin'·그 밖의 값은 거부)
--      · 대상 행이 role='client' 일 때만 바꿀 수 있다.
--        role='admin' 은 절대 거부, 이미 counselor 면 변경 없이 ok(unchanged).
--      · auth.users.created_at 과 profiles.created_at 이 둘 다 지금부터 5분 이내인
--        '신규 가입 직후'에만 허용한다. (가입 후 5분이 지난 기존 회원·기존 client 는 거부)
--      · 익명(anonymous) 세션은 거부한다.
--      · 역할 컬럼만 바꾼다. coins·received_coins·settlement_pending_won·settlement_requested_won
--        은 건드리지 않는다. (그 사이 트리거는 내부 스위치 arcana.internal_write 로만 통과)
--      · 실행 권한은 authenticated 에게만 준다. (public·anon 회수)
--   2) 아래에 적용 확인용 읽기 전용 조회 2개.
--
-- ▶ 기존 profiles 10행은 하나도 바꾸지 않는다.
-- ▶ 되돌리기 (필요할 때만 실행)
--   drop function if exists public.arcana_set_my_initial_role(text);
-- ============================================================================

create or replace function public.arcana_set_my_initial_role(p_role text)
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_uid          uuid := auth.uid();
  v_role         text := lower(btrim(coalesce(p_role, '')));
  v_profile      public.profiles%rowtype;
  v_auth_created timestamptz;
  v_auth_anon    boolean;
begin
  -- 0) 로그인한 본인만
  if v_uid is null then
    return jsonb_build_object('ok', false, 'reason', 'not_authenticated');
  end if;

  -- 1) 'counselor' 만 허용한다. (관리자 승격·내담자로 내리는 변경·그 밖의 값 모두 거부)
  if v_role <> 'counselor' then
    return jsonb_build_object('ok', false, 'reason', 'counselor_only');
  end if;

  -- 2) Auth 계정 확인 (익명 세션 금지 · 신규 가입인지 시각 확인)
  select u.created_at, coalesce(u.is_anonymous, false)
    into v_auth_created, v_auth_anon
    from auth.users u
   where u.id = v_uid;

  if v_auth_created is null then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;
  if v_auth_anon then
    return jsonb_build_object('ok', false, 'reason', 'anonymous_not_allowed');
  end if;

  -- 3) 본인 프로필 행을 잠그고 확인
  select * into v_profile
    from public.profiles
   where id = v_uid
   for update;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'profile_not_found');
  end if;

  if coalesce(v_profile.role, 'client') = 'admin' then
    return jsonb_build_object('ok', false, 'reason', 'protected_admin');
  end if;
  if v_profile.role = 'counselor' then
    return jsonb_build_object('ok', true, 'unchanged', true, 'role', 'counselor');
  end if;
  if coalesce(v_profile.role, 'client') <> 'client' then
    return jsonb_build_object('ok', false, 'reason', 'not_allowed_role');
  end if;

  -- 4) 가입 직후 5분 이내에만: Auth 계정과 프로필이 둘 다 방금 만들어졌어야 한다.
  if v_auth_created <= now() - interval '5 minutes'
     or v_profile.created_at <= now() - interval '5 minutes' then
    return jsonb_build_object('ok', false, 'reason', 'too_old');
  end if;

  -- 5) 프로필 보호 트리거(역할 변경 차단)를 이 함수 안에서만 연다.
  --    역할 컬럼만 바꾸고 잔액·정산 컬럼은 그대로 둔다.
  perform set_config('arcana.internal_write', 'on', true);

  update public.profiles
     set role = 'counselor'
   where id = v_uid;

  return jsonb_build_object('ok', true, 'unchanged', false, 'role', 'counselor');
end;
$function$;

-- 공개(public)·비로그인(anon)에게는 열지 않는다. 로그인한 authenticated 만 실행 가능.
revoke all on function public.arcana_set_my_initial_role(text) from public, anon;
grant execute on function public.arcana_set_my_initial_role(text) to authenticated, service_role;


-- ============================================================================
-- 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select p.proname,
       pg_get_function_identity_arguments(p.oid) as args
  from pg_proc p
 where p.pronamespace = 'public'::regnamespace
   and p.proname in ('arcana_set_my_initial_role', 'handle_new_user', 'arcana_guard_profiles')
 order by p.proname;

select grantee, privilege_type
  from information_schema.routine_privileges
 where routine_schema = 'public'
   and routine_name = 'arcana_set_my_initial_role'
 order by grantee;

select id, email, nickname, role, coins
  from public.profiles
 order by created_at;
