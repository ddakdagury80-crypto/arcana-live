-- ============================================================================
-- 아르카나 라이브 · 상담방 안 배경 사진에도 모든 이미지·GIF·영상 지원
-- 만든 날: 2026-12-19
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   상담방 안 기본 배경(rooms.bg_image)을 예전 '작은 그림 data URL'뿐 아니라
--   모든 이미지와 영상(MP4·WebM·MOV·M4V·OGG)까지 받을 수 있게 맞춘다.
--
--   1) rooms.bg_image 칸 설명을 새로 단다. (칸 자체는 이미 text 라서 모양 변경 없음)
--   2) 방 배경 바꾸기 함수 arcana_set_room_bg_image(p_room_id, p_owner_key, p_bg_image) 를 만든다.
--      · 방 주인 열쇠(owner_key_hash) 또는 대표 관리자만 바꿀 수 있다.
--      · 값 검사는 카드 일러스트·영상과 같은 public.arcana_card_art_is_valid(text) 를 쓴다.
--        - 빈 값 '' (기본 배경으로 되돌리기)
--        - card-art 공개 URL: https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/...
--        - 이미지 data URL: data:image/(png|jpeg|jpg|webp|gif|avif|bmp|svg+xml|heic|heif);base64,...
--        - 영상 data URL: data:video/(mp4|webm|quicktime|x-m4v|ogg);base64,...
--        - 길이 2,500,000자까지, 따옴표·꺾쇠·공백·.. 차단
--   3) 방 만들기 함수 arcana_create_room 도 bg_image 를 같은 검사로 저장한다.
--      · 검사를 통과하지 못한 bg_image 는 빈 값으로 둔다. (저장 거절이 아니라 안전한 기본값)
--      · 돌려주는 값·다른 조건·권한은 예전 그대로다.
--
--   ※ 이 파일은 여러 번 실행해도 안전합니다.
-- ============================================================================

comment on column public.rooms.bg_image is
  '상담방 안 배경 사진·움직이는 그림·영상 (그림/영상 data URL 또는 card-art 버킷 공개 URL, 빈 값이면 밝은 프리셋 배경)';


-- ============================================================================
-- 1) 방 배경 바꾸기 — 방 주인 열쇠 또는 대표 관리자만
--    · 앱은 arcana_set_room_bg_image(p_room_id := 'room-...',
--                                   p_owner_key := '이 기기 방 열쇠',
--                                   p_bg_image := '...') 로 부른다.
--      기본 배경으로 되돌리기는 p_bg_image := '' 로 부른다.
--    · 돌려주는 값: {"ok": true, "id": "...", "has_bg": true} 또는 {"ok": false, "reason": "이유"}
--      이유: bad_id / too_long / bad_bg / not_found / forbidden / db_error
-- ============================================================================
create or replace function public.arcana_set_room_bg_image(
  p_room_id text,
  p_owner_key text,
  p_bg_image text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_bg       text := coalesce(p_bg_image, '');
  v_hash     text;
  v_is_admin boolean;
begin
  if p_room_id is null or length(btrim(p_room_id)) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  if length(v_bg) > 2500000 then
    return jsonb_build_object('ok', false, 'reason', 'too_long');
  end if;

  if not public.arcana_card_art_is_valid(v_bg) then
    return jsonb_build_object('ok', false, 'reason', 'bad_bg');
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
     set bg_image = v_bg
   where id = p_room_id;

  return jsonb_build_object('ok', true, 'id', p_room_id, 'has_bg', length(v_bg) > 0, 'by_admin', v_is_admin);
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_set_room_bg_image(text, text, text) from public;
grant execute on function public.arcana_set_room_bg_image(text, text, text) to anon, authenticated;


-- ============================================================================
-- 2) 방 만들기 — payload.bg_image 도 새 검사로 저장
--    · 돌려주는 값과 막는 조건은 예전 그대로다.
--    · bg_image 가 너무 길거나 허용 모양이 아니면 빈 값으로 둔다.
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
  v_bg_image  text;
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
  v_bg_image  := coalesce(p_room->>'bg_image', '');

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

  -- 카드 값은 허용된 그림·영상 data URL 또는 card-art 공개 URL 만, 정해진 길이 안에서만 저장한다.
  if not public.arcana_card_art_is_valid(v_card_art) then
    v_card_art := '';
  end if;

  -- 방 배경도 같은 기준으로 검사한다. (예전 작은 그림 data URL 도 허용 모양 안에 들어간다)
  if not public.arcana_card_art_is_valid(v_bg_image) then
    v_bg_image := '';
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
    v_bg_image,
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
-- 3) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select proname, pg_get_function_identity_arguments(oid) as args
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in ('arcana_set_room_bg_image', 'arcana_create_room', 'arcana_card_art_is_valid')
 order by proname;


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   drop function if exists public.arcana_set_room_bg_image(text, text, text);
--   -- arcana_create_room 은 20261218000007_상담사_카드_영상_확장.sql 을 다시 실행합니다.
-- ============================================================================
