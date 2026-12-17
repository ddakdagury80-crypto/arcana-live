-- ============================================================================
-- 아르카나 라이브 · 3단계 보안 잠금 — "채팅·내담자 줄은 로그인한 기기만 쓴다"
-- 만든 날: 2026-12-18
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 지금 무엇이 문제였나 (2026-12-18 실제로 확인한 것)
--   · room_chats '만들기' 정책이 with check (true) — 앱 주소만 알면 아무나 남의 방에 글을 넣을 수 있었다.
--   · speaker_queue '만들기' 정책도 익명 포함 아무나 — 아무나 줄에 오르고 이름을 바꿀 수 있었다.
--   · 반대로 speaker_queue '수정'·'지우기'는 관리자만이라, 상담사의 [상담하기]·[상담 완료]가
--     실제로는 아무 일도 하지 않았다. (눈에만 성공한 것처럼 보이고 표는 그대로였다)
--   · 방 상태 바꾸기 함수(arcana_set_room_status)는 방 주인 확인이 없었다.
--   · profiles '만들기'가 익명 포함 아무나(true) — 아무나 회원 행을 만들 수 있었다.
--   · auth.users 에 새로 생기는 '익명 사용자'마다 profiles 행이 자동으로 생겨 회원 목록을 채웠다.
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) 채팅(room_chats) '만들기'를 '로그인한 기기'만으로 제한한다.
--      · 앱은 내담자·상담사 모두 처음 한 번만 자동으로 익명 로그인 세션을 받는다. (화면에 로그인 절차 없음)
--      · 그 방이 실제로 있는 방일 때만, 정해진 종류(대화·질문·안내·카드)만, 글 길이 제한 안에서 저장된다.
--   2) 내담자 줄(speaker_queue) '만들기'도 '로그인한 기기'만으로 제한한다.
--      · 새로 줄을 서는 것은 status='waiting' 뿐이다.
--   3) 상담사의 [상담하기]·[상담 완료]를 서버 함수(arcana_queue_set_status)로 살린다.
--      · 로그인한 기기 + (대표 관리자 또는 이 기기가 만든 방의 주인 열쇠)일 때만 바꾼다.
--      · [줄 비우기]는 예전처럼 관리자만 가능하다. (일반 상담사에게 열어 두면 아무나 남의 줄을 지울 수 있다)
--   4) 방 상태 바꾸기 함수(arcana_set_room_status)에 방 주인 확인을 넣는다.
--      · 방 주인 열쇠가 맞거나 대표 관리자일 때만 '상담 중/대기중'이 바뀐다.
--      · 열쇠를 함께 보내지 않는 예전 화면도 함수 모양은 그대로 쓸 수 있다. (3번째 값은 생략 가능)
--   5) 익명 사용자에게는 profiles 행을 자동으로 만들지 않는다. (회원 목록이 낯선 사람으로 차지 않게)
--   6) profiles '만들기·수정'을 '내 프로필이거나 대표 관리자'로 제한한다.
--      · 앱은 새로 가입할 때 '이 기기의 익명 세션 id'를 프로필 id 로 쓴다. 그래서 가입 흐름은 그대로 된다.
--      · 나중에 카카오·구글 계정을 붙일 때(linkIdentity)도 같은 id 가 유지된다.
--   7) 확인용 조회를 실행해 결과를 눈으로 보여 준다. (데이터는 바꾸지 않음)
--
-- ▶ 실행 순서 (꼭 이 순서로 하세요)
--   ① 먼저 새 index.html을 배포한다. (깃허브에 올리면 자동 배포)
--      ※ 순서를 바꾸면, 예전 화면을 켜 둔 기기는 잠깐 채팅이 저장되지 않습니다.
--   ② 그다음 이 파일을 실행한다.
--
-- ▶ 실행하는 방법 (수파베이스 화면 기준 — 어려우면 sql/세션잠금.html 안내를 보세요)
--   1. supabase.com 에 로그인 → '아르카나 라이브' 프로젝트(bjtb...)를 누릅니다.
--   2. 왼쪽 메뉴 아래쪽 'SQL Editor' → '+ New query'.
--   3. 이 파일 내용 전체를 붙여넣고 오른쪽 아래 'RUN' 을 누릅니다.
--   4. 'Success. No rows returned' 와 함께 맨 아래 확인용 표가 보이면 끝입니다.
--      ※ 여러 번 실행해도 안전하게 만들어 두었습니다.
--
-- ▶ 되돌리고 싶을 때
--   파일 맨 아래 ROLLBACK 주석을 참고하세요. (되돌리면 '누구나 남의 방에 글을 넣을 수 있는' 상태로 돌아갑니다)
-- ============================================================================


-- ============================================================================
-- 1) 채팅(room_chats) — 로그인한 기기만 만들 수 있다
--    · 읽기(select)·수정(update)·지우기(delete) 정책은 그대로 둔다.
--      (지우기는 관리자, 질문 지우기는 방 주인 함수 arcana_delete_question)
-- ============================================================================
alter table public.room_chats enable row level security;

do $$
declare
  r record;
begin
  for r in
    select policyname
      from pg_policies
     where schemaname = 'public'
       and tablename = 'room_chats'
       and cmd = 'INSERT'
  loop
    execute format('drop policy if exists %I on public.room_chats', r.policyname);
  end loop;
end $$;

create policy arcana_chats_insert_session on public.room_chats
  for insert to authenticated
  with check (
    (select auth.uid()) is not null
    and sender_role in ('client', 'counselor', 'admin', 'system')
    and msg_type in ('chat', 'question', 'notice', 'table_cast')
    and length(coalesce(sender, '')) <= 60
    and length(coalesce(text, '')) <= 20000
    and exists (select 1 from public.rooms r where r.id = room_chats.room_id)
  );


-- ============================================================================
-- 2) 내담자 줄(speaker_queue) — 로그인한 기기만 줄을 설 수 있다
--    · 줄에 오를 때는 status='waiting' 하나뿐이다.
-- ============================================================================
alter table public.speaker_queue enable row level security;

do $$
declare
  r record;
begin
  for r in
    select policyname
      from pg_policies
     where schemaname = 'public'
       and tablename = 'speaker_queue'
       and cmd = 'INSERT'
  loop
    execute format('drop policy if exists %I on public.speaker_queue', r.policyname);
  end loop;
end $$;

create policy arcana_queue_insert_session on public.speaker_queue
  for insert to authenticated
  with check (
    (select auth.uid()) is not null
    and status = 'waiting'
    and length(coalesce(nickname, '')) between 1 and 40
    and length(coalesce(session_key, '')) between 1 and 40
  );


-- ============================================================================
-- 3) 상담사의 [상담하기]·[상담 완료] — 서버 함수로 살리기
--    · 앱은  arcana_queue_set_status(p_id := '...', p_status := 'called',
--                                   p_counselor := '상담사 이름', p_room_id := 'room-...',
--                                   p_owner_key := '이 기기 방 열쇠')  로 부른다.
--    · 조건: 로그인한 기기 + (대표 관리자 또는 방 주인 열쇠가 맞는 기기)
--    · 돌려주는 값: {"ok": true, ...} 또는 {"ok": false, "reason": "이유"}
--      이유: no_session / bad_id / bad_status / forbidden / not_found / db_error
-- ============================================================================
create or replace function public.arcana_queue_set_status(
  p_id uuid,
  p_status text,
  p_counselor text default null,
  p_room_id text default null,
  p_owner_key text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_is_admin   boolean;
  v_is_staff   boolean;
begin
  if (select auth.uid()) is null then
    return jsonb_build_object('ok', false, 'reason', 'no_session');
  end if;

  if p_id is null then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  if p_status is null or p_status not in ('waiting', 'called', 'done') then
    return jsonb_build_object('ok', false, 'reason', 'bad_status');
  end if;

  v_is_admin := public.arcana_is_admin();

  -- 이 기기가 만든 방이 하나라도 있으면 '상담사 기기'로 본다.
  v_is_staff := false;
  if not v_is_admin and p_owner_key is not null and length(p_owner_key) >= 16 then
    select exists (
      select 1
        from public.rooms r
       where r.owner_key_hash is not null
         and r.owner_key_hash = public.arcana_hash_key(p_owner_key)
    ) into v_is_staff;
  end if;

  if not v_is_admin and not v_is_staff then
    return jsonb_build_object('ok', false, 'reason', 'forbidden');
  end if;

  update public.speaker_queue
     set status     = p_status,
         counselor  = case when p_status = 'called'
                           then coalesce(nullif(btrim(coalesce(p_counselor, '')), ''), counselor)
                           else counselor end,
         called_at  = case when p_status in ('called', 'done') then now() else called_at end,
         room_id    = case when p_status = 'called' and nullif(btrim(coalesce(p_room_id, '')), '') is not null
                           then p_room_id
                           else room_id end
   where id = p_id;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;

  return jsonb_build_object('ok', true, 'id', p_id, 'status', p_status, 'by_admin', v_is_admin);
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_queue_set_status(uuid, text, text, text, text) from public;
-- 익명 키(로그인 없는 손남)에게는 실행 권한도 주지 않는다. (기본 설정이 anon 에게도 주기 때문에 따로 회수)
revoke execute on function public.arcana_queue_set_status(uuid, text, text, text, text) from anon;
grant execute on function public.arcana_queue_set_status(uuid, text, text, text, text) to authenticated;


-- ============================================================================
-- 4) 방 상태 바꾸기 — 방 주인(열쇠를 가진 기기) 또는 대표 관리자만
--    · 앱은  arcana_set_room_status(p_room_id := 'room-...', p_status := 'counseling',
--                                   p_owner_key := '이 기기 방 열쇠')  로 부른다.
--    · 열쇠 없이 부르는 예전 화면도 오류 없이 돌아가되, 값은 바뀌지 않는다.
--    · 돌려주는 값: {"ok": true, ...} 또는 {"ok": false, "reason": "이유"}
-- ============================================================================
drop function if exists public.arcana_set_room_status(text, text);

create or replace function public.arcana_set_room_status(
  p_room_id text,
  p_status text,
  p_owner_key text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_hash     text;
  v_is_admin boolean;
begin
  if p_room_id is null or length(btrim(p_room_id)) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  if p_status is null or p_status not in ('waiting', 'counseling') then
    return jsonb_build_object('ok', false, 'reason', 'bad_status');
  end if;

  select r.owner_key_hash into v_hash
    from public.rooms r
   where r.id = p_room_id;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;

  v_is_admin := public.arcana_is_admin();

  if not v_is_admin then
    if v_hash is null or v_hash is distinct from public.arcana_hash_key(p_owner_key) then
      return jsonb_build_object('ok', false, 'reason', 'forbidden');
    end if;
  end if;

  update public.rooms
     set status = p_status,
         status_at = now()
   where id = p_room_id;

  return jsonb_build_object('ok', true, 'id', p_room_id, 'status', p_status, 'by_admin', v_is_admin);
end;
$$;

-- pagehide 때 오는 '방 유지' 요청은 로그인 세션 없이 익명 키만으로 오므로 anon 에게도 실행 권한을 준다.
-- (열쇠가 맞지 않으면 위에서 forbidden 으로 막힌다)
revoke all on function public.arcana_set_room_status(text, text, text) from public;
grant execute on function public.arcana_set_room_status(text, text, text) to anon, authenticated;


-- ============================================================================
-- 5) 익명 사용자에게는 회원(profiles) 행을 만들지 않는다
--    · 지금은 익명 로그인만 해도 handle_new_user 트리거가 profiles 행을 만들어
--      회원 목록에 'user' 라는 빈 회원이 쌓인다. 익명이면 그냥 넘어가게 바꾼다.
-- ============================================================================
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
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
      new.raw_user_meta_data->>'nickname',
      new.raw_user_meta_data->>'full_name',
      new.raw_user_meta_data->>'name',
      split_part(coalesce(new.email, 'user'), '@', 1)
    ),
    'client',
    120
  )
  on conflict (id) do nothing;

  return new;
end;
$$;


-- ============================================================================
-- 6) 회원(profiles) — 내 프로필이거나 대표 관리자만 만들고 고칠 수 있다
--    · 앱은 새로 가입할 때 '이 기기의 익명 세션 id'를 프로필 id 로 쓴다. 그래서 가입은 그대로 된다.
--    · role·coins 는 이미 트리거(arcana_guard_profiles)가 잠그고 있다.
--    · 수정 정책은 '내 것 또는 관리자'로 이미 잠겨 있어 그대로 두고, 중복된 옛 정책만 정리한다.
-- ============================================================================
alter table public.profiles enable row level security;

do $$
declare
  r record;
begin
  for r in
    select policyname
      from pg_policies
     where schemaname = 'public'
       and tablename = 'profiles'
       and cmd = 'INSERT'
  loop
    execute format('drop policy if exists %I on public.profiles', r.policyname);
  end loop;
end $$;

create policy arcana_profiles_insert_self on public.profiles
  for insert to authenticated
  with check (
    (select auth.uid()) is not null
    and ((select auth.uid()) = id or public.arcana_is_admin())
  );

-- 예전에 public 역할로 열려 있던 '본인 및 관리자 프로필 수정' 정책은
-- arcana_profiles_update 와 같은 조건이라 중복이다. 지워서 관리 지점을 하나로 만든다.
drop policy if exists "본인 및 관리자 프로필 수정" on public.profiles;


-- ============================================================================
-- 7) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================

-- 7-1. room_chats · speaker_queue '만들기' 정책이 '로그인한 기기'로 바뀌었는지
--      (roles 에 authenticated 가 보이고, with_check 에 auth.uid 가 보이면 정상)
select tablename, policyname, cmd, roles::text as roles, with_check
  from pg_policies
 where schemaname = 'public'
   and tablename in ('room_chats', 'speaker_queue')
   and cmd = 'INSERT'
 order by tablename;

-- 7-2. 함수 3개가 새로 생겼는지
select proname, pg_get_function_identity_arguments(oid) as args
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in ('arcana_set_room_status', 'arcana_queue_set_status', 'handle_new_user')
 order by proname;

-- 7-3. profiles '만들기' 정책이 '내 것 또는 관리자' 하나인지
select policyname, cmd, roles::text as roles, with_check
  from pg_policies
 where schemaname = 'public'
   and tablename = 'profiles'
   and cmd = 'INSERT'
 order by policyname;

-- 7-4. 지금까지 쌓인 익명 사용자 수 (앞으로는 이들이 profiles 행을 만들지 않습니다)
select count(*) filter (where is_anonymous) as 익명_사용자,
       count(*) filter (where not coalesce(is_anonymous, false)) as 실제_계정
  from auth.users;


-- ============================================================================
-- 남은 위험 (이 파일로 닫히지 않는 것 — 다음 단계 후보)
--   1) 아직 '진짜 로그인'이 아니다. 상담사·내담자를 계정으로 구분하지 못하고
--      익명 세션 + 방 주인 열쇠로만 확인한다. 카카오·구글 계정을 붙이면(linkIdentity)
--      '이 사람이 상담사 ○○다'를 서버가 확인할 수 있게 된다.
--   2) [줄 비우기]는 여전히 관리자만 된다. 일반 상담사에게 열면 아무나 남의 줄을 지울 수 있다.
--   3) 코인·정산(profiles.coins, settlement_*)은 아직 화면(localStorage) 계산이 기준이다.
--      실제 돈을 받는 단계 전에 서버 함수로 옮겨야 한다.
--
-- ROLLBACK (되돌리고 싶을 때 — 필요할 때만 실행)
--   drop function if exists public.arcana_queue_set_status(uuid, text, text, text, text);
--   drop function if exists public.arcana_set_room_status(text, text, text);
--   create or replace function public.arcana_set_room_status(p_room_id text, p_status text)
--   returns void language plpgsql security definer set search_path = public as $$
--   begin
--     if p_status not in ('waiting','counseling') then raise exception 'invalid status'; end if;
--     update public.rooms set status = p_status, status_at = now() where id = p_room_id;
--   end; $$;
--   grant execute on function public.arcana_set_room_status(text, text) to anon, authenticated;
--   drop policy if exists arcana_chats_insert_session on public.room_chats;
--   create policy arcana_chats_insert on public.room_chats for insert to anon, authenticated with check (true);
--   drop policy if exists arcana_queue_insert_session on public.speaker_queue;
--   create policy sq_insert on public.speaker_queue for insert to anon, authenticated with check (status = 'waiting');
--   drop policy if exists arcana_profiles_insert_self on public.profiles;
--   create policy arcana_profiles_insert on public.profiles for insert to anon, authenticated with check (true);
--   ※ 되돌리면 '앱 주소만 알면 누구나 남의 방에 글을 넣고 줄을 바꾸는' 상태로 돌아갑니다.
-- ============================================================================
