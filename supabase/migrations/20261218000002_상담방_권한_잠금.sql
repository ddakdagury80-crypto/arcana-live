-- ============================================================================
-- 아르카나 라이브 · 2단계 보안 잠금 — "상담방은 그 방 주인만 닫는다"
-- 만든 날: 2026-12-18
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 지금 무엇이 문제였나 (2026-12-18 실제로 확인한 것)
--   · 방 목록 읽기는 로비에 필요하니 열려 있어야 한다.
--   · 방 '수정'은 이미 관리자만 가능하게 잠겨 있었다. (익명 키로 상태 바꾸기 시도 → 값이 그대로였음)
--   · 그런데 방 '삭제'는 익명 키만 있으면 누구나 됐다. (익명 키로 시험용 방 생성 → 삭제 → 사라짐)
--     즉 앱 주소만 아는 사람이 남의 상담방을 지울 수 있었다.
--   · 방 '만들기'도 익명 키로 아무 내용이나 넣을 수 있게 열려 있었다.
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) rooms 표에 owner_key_hash 칸을 하나 더 만든다. (방 주인 열쇠의 지문을 담는 칸)
--   2) 방 주인 열쇠 지문을 계산하는 작은 함수(arcana_hash_key)를 만든다.
--      - 앱이 방을 만들 때 무작위 열쇠를 만들어 '그 상담사 기기'에만 보관하고,
--        서버에는 열쇠 원본이 아니라 지문(SHA-256)만 보낸다. 서버에도 원본은 남지 않는다.
--   3) 방 만들기를 서버 함수(arcana_create_room)로만 할 수 있게 바꾼다.
--      - 익명 키로 rooms 표에 직접 넣는 길을 닫는다. (정책 삭제)
--      - 방마다 주인 열쇠 지문이 반드시 붙는다. 열쇠가 없으면 만들어지지 않는다.
--      - 한 상담사 계정의 방이 5개를 넘으면 거절한다. (방을 마구 만들며 로비를 채우는 것 방지)
--   4) 방 지우기를 서버 함수(arcana_close_room)로만 할 수 있게 바꾼다.
--      - 열쇠 지문이 맞는 '방 주인'만 지울 수 있다. 남의 방은 거절된다.
--      - 대표 관리자(Supabase 로그인 + profiles.role='admin')는 어느 방이든 정리할 수 있다.
--      - 방을 지울 때 그 방의 채팅(room_chats)도 함께 지운다. (예전에는 채팅이 남았다)
--      - 익명 키로 rooms 표를 직접 지우는 길을 닫는다. (정책 삭제 → 관리자 정책만 남김)
--   5) 확인용 조회 4개를 실행해 결과를 눈으로 보여 준다. (데이터는 바꾸지 않음)
--
-- ▶ 실행 순서 (꼭 이 순서로 하세요)
--   ① 먼저 새 index.html을 배포한다. (깃허브에 올리면 자동 배포)
--      ※ 순서를 바꾸면, 예전 화면을 켜 둔 사람은 잠깐 방을 못 만들 수 있습니다.
--   ② 그다음 이 파일을 실행한다.
--
-- ▶ 실행하는 방법 (슈퍼베이스 화면 기준)
--   1. 인터넷 브라우저에서 supabase.com 을 열고 로그인합니다.
--   2. 가운데에 있는 '아르카나 라이브' 프로젝트( bjtb... )를 눌러 들어갑니다.
--   3. 왼쪽 메뉴 아래쪽의 'SQL Editor'를 누릅니다.
--   4. '+ New query'(새 쿼리) 버튼을 누릅니다.
--   5. 이 파일 내용 전체를 복사해서 큰 입력 칸에 붙여넣습니다.
--   6. 오른쪽 아래(또는 오른쪽 위)의 'RUN' 버튼을 누릅니다.
--   7. 'Success. No rows returned' 가 뜨고, 맨 아래 확인용 표 4개가 보이면 끝입니다.
--      ※ 여러 번 실행해도 안전하게 만들어 두었습니다.
--
-- ▶ 사람이 할 일이 하나 있습니다 (잠금 이전에 만들어진 방)
--   · 이 파일을 실행하기 전에 만들어 둔 방은 '주인 열쇠'가 없어서, 상담사가 스스로 닫을 수 없습니다.
--   · 그 방들은 대표 관리자가 앱의 [관리자 콘솔] → '🚪 열린 상담방 정리'에서 닫을 수 있습니다.
--     (또는 그 방에 대표가 직접 들어갔다 나오면 닫힙니다.)
--
-- ▶ 되돌리고 싶을 때 (맨 아래 ROLLBACK 주석 참고)
-- ============================================================================


-- ============================================================================
-- 1) 방 주인 열쇠 지문 칸 추가 (이미 있으면 그냥 넘어감)
-- ============================================================================
alter table public.rooms
  add column if not exists owner_key_hash text;

comment on column public.rooms.owner_key_hash is
  '방 주인 열쇠의 SHA-256 지문. 열쇠 원본은 어디에도 저장하지 않는다. NULL 이면 잠금 이전에 만들어진 방.';


-- ============================================================================
-- 2) 열쇠 지문 계산 함수
--    · PostgreSQL 11+ 기본 함수 sha256() 만 쓴다. (별도 확장 설치 필요 없음)
--    · 빈 문자열이나 NULL 은 NULL 로 돌려준다.
-- ============================================================================
create or replace function public.arcana_hash_key(p_key text)
returns text
language sql
immutable
set search_path = public, pg_temp
as $$
  select case
           when p_key is null or length(p_key) = 0 then null
           else encode(sha256(convert_to(p_key, 'UTF8')), 'hex')
         end;
$$;

-- 이 함수는 서버 안에서만 쓰므로 일반 사용자에게는 실행 권한을 주지 않는다.
revoke all on function public.arcana_hash_key(text) from public;


-- ============================================================================
-- 3) 방 만들기 — 서버 함수로만 가능하게
--    · 앱은  arcana_create_room(p_room := {...}, p_owner_key := '무작위 열쇠')  로 부른다.
--    · 돌려주는 값: {"ok": true, "id": "room-..."} 또는 {"ok": false, "reason": "이유"}
--      이유: bad_id / bad_title / bad_host / bad_key / too_many_rooms / duplicate_id / db_error
-- ============================================================================
create or replace function public.arcana_create_room(p_room jsonb, p_owner_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_id        text;
  v_title     text;
  v_host_id   text;
  v_host_name text;
  v_key_hash  text;
  v_price     integer;
  v_count     integer;
begin
  if p_room is null then
    return jsonb_build_object('ok', false, 'reason', 'bad_payload');
  end if;

  v_id        := nullif(btrim(coalesce(p_room->>'id', '')), '');
  v_title     := nullif(btrim(coalesce(p_room->>'title', '')), '');
  v_host_id   := nullif(btrim(coalesce(p_room->>'host_id', '')), '');
  v_host_name := nullif(btrim(coalesce(p_room->>'host_name', '')), '');
  v_key_hash  := public.arcana_hash_key(p_owner_key);
  v_price     := greatest(10, coalesce(round(nullif(p_room->>'price', '')::numeric)::integer, 50));

  if v_id is null or length(v_id) > 80 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;
  if v_title is null or length(v_title) > 80 then
    return jsonb_build_object('ok', false, 'reason', 'bad_title');
  end if;
  if v_host_id is null or length(v_host_id) > 64
     or v_host_name is null or length(v_host_name) > 40 then
    return jsonb_build_object('ok', false, 'reason', 'bad_host');
  end if;
  if v_key_hash is null or length(coalesce(p_owner_key, '')) < 16 then
    return jsonb_build_object('ok', false, 'reason', 'bad_key');
  end if;

  -- 한 상담사가 방을 마구 만들지 못하게 막는다. (동시에 최대 5개)
  select count(*) into v_count from public.rooms where host_id = v_host_id;
  if v_count >= 5 then
    return jsonb_build_object('ok', false, 'reason', 'too_many_rooms');
  end if;

  if exists (select 1 from public.rooms where id = v_id) then
    return jsonb_build_object('ok', false, 'reason', 'duplicate_id');
  end if;

  insert into public.rooms (
    id, title, host_name, host_id, category, price, upright_only, spreads, bg_style, bg_image, owner_key_hash
  ) values (
    v_id,
    v_title,
    v_host_name,
    v_host_id,
    coalesce(nullif(p_room->>'category', ''), '종합 타로'),
    v_price,
    coalesce((p_room->>'upright_only')::boolean, false),
    coalesce(nullif(p_room->>'spreads', ''), '3'),
    coalesce(nullif(p_room->>'bg_style', ''), 'linear-gradient(135deg, #FDFBF7 0%, #F7F3FC 55%, #FDF4F7 100%)'),
    coalesce(p_room->>'bg_image', ''),
    v_key_hash
  );

  return jsonb_build_object('ok', true, 'id', v_id);
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_create_room(jsonb, text) from public;
grant execute on function public.arcana_create_room(jsonb, text) to anon, authenticated;


-- ============================================================================
-- 4) 방 닫기 — 방 주인(열쇠를 가진 사람) 또는 대표 관리자만
--    · 앱은  arcana_close_room(p_room_id := 'room-...', p_owner_key := '열쇠')  로 부른다.
--    · 돌려주는 값: {"ok": true, ...} 또는 {"ok": false, "reason": "이유"}
--      이유: bad_id / not_found / forbidden
-- ============================================================================
create or replace function public.arcana_close_room(p_room_id text, p_owner_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_hash       text;
  v_is_admin   boolean;
  v_chat_count bigint := 0;
begin
  if p_room_id is null or length(btrim(p_room_id)) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  select r.owner_key_hash into v_hash
    from public.rooms r
   where r.id = p_room_id;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;

  v_is_admin := public.arcana_is_admin();

  -- 관리자가 아니면 열쇠 지문이 정확히 같아야 한다.
  -- (is distinct from 은 NULL 끼리도 안전하게 '다르다'로 처리한다.)
  if not v_is_admin then
    if v_hash is null or v_hash is distinct from public.arcana_hash_key(p_owner_key) then
      return jsonb_build_object('ok', false, 'reason', 'forbidden');
    end if;
  end if;

  delete from public.room_chats where room_id = p_room_id;
  get diagnostics v_chat_count = row_count;

  delete from public.rooms where id = p_room_id;

  return jsonb_build_object(
    'ok', true,
    'id', p_room_id,
    'removed_chats', v_chat_count,
    'by_admin', v_is_admin
  );
end;
$$;

revoke all on function public.arcana_close_room(text, text) from public;
grant execute on function public.arcana_close_room(text, text) to anon, authenticated;


-- ============================================================================
-- 5) 표에 직접 쓰는 길 닫기 (RLS 정책 정리)
--    · 읽기(select) 정책은 로비에 필요하므로 그대로 둔다.
--    · 수정(update) 정책은 이미 관리자만이라 그대로 둔다.
--    · 만들기(insert): 정책을 지운다 → 이제 위의 서버 함수로만 만들 수 있다.
--    · 지우기(delete): 익명용 정책을 지우고 '관리자만' 정책 하나만 남긴다.
--      (관리자는 서버 함수 arcana_close_room 으로도 정리할 수 있다.)
-- ============================================================================
alter table public.rooms enable row level security;

-- 이전에 어떤 이름으로 만들어 두었든, rooms 의 '만들기'·'지우기' 정책은 모두 지운다.
-- (이름이 달라서 못 지우는 일을 막기 위해 목록을 돌면서 지운다.)
do $$
declare
  r record;
begin
  for r in
    select policyname
      from pg_policies
     where schemaname = 'public'
       and tablename = 'rooms'
       and cmd in ('INSERT', 'DELETE')
  loop
    execute format('drop policy if exists %I on public.rooms', r.policyname);
  end loop;
end $$;

-- 지우기는 관리자(대표)만 표에서 직접 가능하다. (일반 상담사는 위의 arcana_close_room 함수로만)
create policy arcana_rooms_delete_admin on public.rooms
  for delete to authenticated
  using (public.arcana_is_admin());


-- ============================================================================
-- 6) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================

-- 6-1. rooms 표에 열쇠 지문 칸이 생겼는지
select column_name, data_type
  from information_schema.columns
 where table_schema = 'public'
   and table_name = 'rooms'
   and column_name = 'owner_key_hash';

-- 6-2. 함수 3개가 생겼는지
select proname
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in ('arcana_hash_key', 'arcana_create_room', 'arcana_close_room')
 order by proname;

-- 6-3. rooms 정책 — insert 정책이 없어야 하고, delete 는 '관리자' 정책 하나여야 한다
--      (qual 칸에 true 가 보이면 누구나 지울 수 있다는 뜻이니, 그런 줄이 나오면 알려 주세요)
select policyname, cmd, roles, qual
  from pg_policies
 where schemaname = 'public'
   and tablename = 'rooms'
 order by cmd, policyname;

-- 6-4. 잠금 이전에 만들어져 '주인 열쇠'가 없는 방 (대표가 관리자 콘솔에서 정리)
select id, title, host_name, created_at
  from public.rooms
 where owner_key_hash is null
 order by created_at desc;


-- ============================================================================
-- 남은 위험 (이 파일로 닫히지 않는 것 — 다음 단계 후보)
--   1) 상담사·내담자 계정이 아직 Supabase 로그인이 아니라 브라우저 저장소(localStorage) 방식이다.
--      그래서 서버는 '이 사람이 상담사 ○○다'를 계정으로 확인하지 못하고, 위 열쇠로만 확인한다.
--      열쇠를 잃어버린 기기(브라우저 기록 삭제 등)에서는 자기 방을 닫을 수 없고, 대표가 정리해야 한다.
--   2) 채팅(room_chats) 쓰기와 '오늘의 내담자 줄'(speaker_queue) 쓰기는 아직 열려 있다.
--      아무나 남의 방에 메시지를 넣거나 줄을 바꿀 수 있다. 계정 인증이 붙는 3단계에서 닫아야 한다.
--   3) 방 상태 바꾸기 함수(arcana_set_room_status)는 방 주인 확인이 없다. (상태 표시만 바뀌는 낮은 위험)
--   4) 회원(profiles) 쓰기는 여전히 익명에게 열려 있다. (role·coins 는 트리거가 잠금)
--
-- ROLLBACK (되돌리고 싶을 때 — 필요할 때만 실행)
--   drop function if exists public.arcana_close_room(text, text);
--   drop function if exists public.arcana_create_room(jsonb, text);
--   drop function if exists public.arcana_hash_key(text);
--   drop policy if exists arcana_rooms_delete_admin on public.rooms;
--   create policy arcana_rooms_delete on public.rooms for delete to anon, authenticated using (true);
--   create policy arcana_rooms_insert on public.rooms for insert to anon, authenticated with check (true);
--   alter table public.rooms drop column if exists owner_key_hash;
--   ※ 되돌리면 '누구나 남의 방을 지울 수 있는' 예전 상태로 돌아간다.
-- ============================================================================
