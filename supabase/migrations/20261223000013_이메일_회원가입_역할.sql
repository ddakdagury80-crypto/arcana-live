-- ============================================================================
-- 아르카나 라이브 · 이메일·비밀번호 정식 계정(Supabase Auth) 전환
-- 만든 날: 2026-12-23
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 왜 필요한가 (2026-12-23 실제 DB 확인)
--   · 앱의 '정식 회원가입'을 Supabase Auth(signUp)로 바꾸면서, 가입할 때
--     options.data 로 { nickname, role } 을 보낸다.
--   · 그런데 handle_new_user 트리거는 role 을 항상 'client' 로 박아 넣고 있었다.
--   · 그리고 profiles 의 arcana_guard_profiles 트리거는 일반 사용자의 role·coins 수정을
--     막고 있어서(관리자 승격 방지), 가입 뒤에 앱이 role 을 'counselor' 로 고칠 수 없다.
--   · 그래서 상담사가 정식 회원가입을 하면 profiles.role 이 'client' 로 남는 문제가 생긴다.
--
-- ▶ 이 파일이 하는 일 (최소 수정 · 여러 번 실행해도 안전)
--   · handle_new_user 가 raw_user_meta_data->>'role' 이 'counselor' 이면 처음부터
--     'counselor' 로 프로필을 만든다. 'client' 또는 그 밖의 값('admin' 포함)은 'client'.
--     → 관리자 승격은 클라이언트에서 절대 열지 않는다.
--   · 프로필 INSERT 권한(RLS: 내 것 또는 관리자)과 arcana_guard_profiles 트리거는 그대로 둔다.
--   · 기존 회원 행은 하나도 바꾸지 않는다. (읽기 전용 확인 조회만 맨 아래에 있음)
--
-- ▶ 되돌리기 (필요할 때만 실행)
--   create or replace function public.handle_new_user() ... (이전 정의: role 자리에 'client' 고정)
-- ============================================================================

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_role text := lower(btrim(coalesce(new.raw_user_meta_data->>'role', '')));
begin
  -- 익명 로그인(내담자·상담사 기기의 자동 세션)은 회원이 아니므로 프로필을 만들지 않는다.
  if coalesce(new.is_anonymous, false) then
    return new;
  end if;

  insert into public.profiles (id, email, nickname, role, moon_coins)
  values (
    new.id,
    new.email,
    coalesce(
      nullif(btrim(new.raw_user_meta_data->>'nickname'), ''),
      new.raw_user_meta_data->>'full_name',
      new.raw_user_meta_data->>'name',
      split_part(coalesce(new.email, 'user'), '@', 1)
    ),
    case when v_role = 'counselor' then 'counselor' else 'client' end,
    120
  )
  on conflict (id) do nothing;

  return new;
end;
$function$;


-- ============================================================================
-- 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select p.proname,
       pg_get_function_identity_arguments(p.oid) as args
  from pg_proc p
 where p.pronamespace = 'public'::regnamespace
   and p.proname in ('handle_new_user', 'arcana_guard_profiles')
 order by p.proname;

select id, email, nickname, role, coins
  from public.profiles
 where role in ('admin', 'counselor')
 order by created_at;
