-- ============================================================================
-- 아르카나 라이브 · 방 꾸미기 — 상담사 카드 일러스트 (로비 상담방 카드)
-- 만든 날: 2026-12-18
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   상담사(또는 관리자)가 로비의 상담방 카드에 넣을 얼굴·일러스트를 올릴 수 있게
--   rooms 표에 card_art 칸을 따로 만든다. (방 안 배경 bg_image 와 서로 덮어쓰지 않는다)
--
--   1) public.rooms 에 card_art text not null default '' 칸 추가
--   2) 방 만들기 함수(arcana_create_room)가 payload 의 card_art 도 함께 저장하도록 갱신
--      · 기존 호출 모양(p_room jsonb, p_owner_key text)은 그대로라 예전 화면도 문제없다.
--   3) 카드 일러스트만 바꾸는 함수(arcana_set_room_card_art) 추가
--      · 그 방의 주인 열쇠(p_owner_key)가 맞거나 대표 관리자(arcana_is_admin())일 때만
--        갱신한다. 내담자·남의 방 기기는 forbidden 으로 막힌다.
--      · card_art 는 빈 값(지우기) 또는 'data:image/...;base64,...' 그림만 받는다.
--        (로비 카드의 style 에 들어가므로 따옴표·괄호 같은 글자로 HTML 을 끼워 넣지 못하게 막는다)
--      · 길이는 280,000자까지 (앱이 720px·약 120KB 이하로 줄여서 보낸다)
--   ※ 이 파일은 여러 번 실행해도 안전합니다.
-- ============================================================================


-- ============================================================================
-- 1) rooms.card_art 칸 추가
-- ============================================================================
alter table public.rooms
  add column if not exists card_art text not null default '';

comment on column public.rooms.card_art is
  '로비 상담방 카드에 꽉 차게 넣는 상담사 얼굴·일러스트 data URL (빈 값이면 기본 카드)';

-- 표 권한은 이미 열려 있지만, 칸 단위 권한을 쓰는 곳에서도 빠지지 않게 명시한다.
grant select (card_art), insert (card_art), update (card_art) on public.rooms to anon, authenticated;


-- ============================================================================
-- 2) 방 만들기 — payload.card_art 를 함께 저장
--    · 돌려주는 값과 막는 조건은 예전 그대로다.
--    · card_art 가 너무 길거나 그림 data URL 모양이 아니면 빈 값으로 둔다.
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
  v_card_art  text;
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
  v_card_art  := coalesce(p_room->>'card_art', '');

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

  -- 카드 일러스트는 그림 data URL 만, 정해진 길이 안에서만 저장한다.
  if length(v_card_art) > 280000
     or (v_card_art <> '' and v_card_art !~ '^data:image/(png|jpeg|jpg|webp|gif|avif|bmp);base64,[A-Za-z0-9+/=]+$') then
    v_card_art := '';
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
    id, title, host_name, host_id, category, price, upright_only, spreads, bg_style, bg_image, owner_key_hash, card_art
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
    v_key_hash,
    v_card_art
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
-- 3) 상담사 카드 일러스트 바꾸기 — 방 주인 열쇠 또는 대표 관리자만
--    · 앱은  arcana_set_room_card_art(p_room_id := 'room-...',
--                                    p_owner_key := '이 기기 방 열쇠',
--                                    p_card_art := 'data:image/...;base64,...') 로 부른다.
--      지우기는 p_card_art := '' 로 부른다.
--    · 돌려주는 값: {"ok": true, "id": "...", "has_art": true} 또는 {"ok": false, "reason": "이유"}
--      이유: bad_id / too_long / bad_art / not_found / forbidden / db_error
-- ============================================================================
create or replace function public.arcana_set_room_card_art(
  p_room_id text,
  p_owner_key text,
  p_card_art text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_art      text := coalesce(p_card_art, '');
  v_hash     text;
  v_is_admin boolean;
begin
  if p_room_id is null or length(btrim(p_room_id)) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  if length(v_art) > 280000 then
    return jsonb_build_object('ok', false, 'reason', 'too_long');
  end if;

  if v_art <> '' and v_art !~ '^data:image/(png|jpeg|jpg|webp|gif|avif|bmp);base64,[A-Za-z0-9+/=]+$' then
    return jsonb_build_object('ok', false, 'reason', 'bad_art');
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
     set card_art = v_art
   where id = p_room_id;

  return jsonb_build_object('ok', true, 'id', p_room_id, 'has_art', length(v_art) > 0, 'by_admin', v_is_admin);
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_set_room_card_art(text, text, text) from public;
grant execute on function public.arcana_set_room_card_art(text, text, text) to anon, authenticated;


-- ============================================================================
-- 4) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================

-- 4-1. card_art 칸이 생겼는지
select column_name, data_type, column_default, is_nullable
  from information_schema.columns
 where table_schema = 'public'
   and table_name = 'rooms'
   and column_name = 'card_art';

-- 4-2. 함수 두 개가 새 모양인지
select proname, pg_get_function_identity_arguments(oid) as args
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in ('arcana_create_room', 'arcana_set_room_card_art')
 order by proname;

-- 4-3. 지금 카드 일러스트가 들어가 있는 방 수
select count(*) filter (where coalesce(card_art, '') <> '') as 일러스트_있는_방,
       count(*) as 전체_방
  from public.rooms;


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   drop function if exists public.arcana_set_room_card_art(text, text, text);
--   -- arcana_create_room 은 20261218000002_상담방_권한_잠금.sql 의 정의로 다시 만듭니다.
--   alter table public.rooms drop column if exists card_art;
-- ============================================================================
