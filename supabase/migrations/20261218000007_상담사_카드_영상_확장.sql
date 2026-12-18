-- ============================================================================
-- 아르카나 라이브 · 방 꾸미기 — 상담사 카드 모든 이미지·움직이는 영상 지원
-- 만든 날: 2026-12-18
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   로비 상담방 카드에 넣는 상담사 카드 일러스트(rooms.card_art)를
--   기존 '작은 그림 data URL'뿐 아니라 모든 이미지(JPG/PNG/WebP/GIF/AVIF/BMP/SVG/HEIC 등)와
--   움직이는 영상(MP4/WebM/MOV/M4V/OGG)까지 받을 수 있게 넓힌다.
--
--   1) Supabase Storage 공개 버킷 card-art 를 만든다. (파일당 15MB, image/*·video/* 만)
--      · 로그인한 기기(익명 세션 포함)만 안전한 경로로 올릴 수 있는 정책을 붙인다.
--      · 공개 버킷이라 공개 URL(.../storage/v1/object/public/card-art/...)로 누구나 볼 수 있다.
--   2) 카드 값 검사 함수 arcana_card_art_is_valid(text) 를 만든다.
--      · 빈 값 '' (기본 카드)
--      · Storage 공개 URL: https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/...
--        (안전한 경로 문자만. 따옴표·공백·꺾쇠·.. 차단)
--      · 그림 data URL: data:image/(png|jpeg|jpg|webp|gif|avif|bmp|svg+xml|heic|heif);base64,...
--      · 영상 data URL: data:video/(mp4|webm|quicktime|x-m4v|ogg);base64,...
--      · 길이는 넉넉하게 2,500,000자까지 (Storage 가 막혔을 때 작은 GIF·영상 data URL 폴백)
--   3) 방 만들기 함수(arcana_create_room)와 카드 바꾸기 함수(arcana_set_room_card_art)가
--      새 검사 함수를 쓰도록 갱신한다.
--      · 권한 조건(방 주인 열쇠 또는 대표 관리자)과 돌려주는 값 모양은 예전 그대로다.
--
--   ※ 이 파일은 여러 번 실행해도 안전합니다.
-- ============================================================================


-- ============================================================================
-- 1) Storage 공개 버킷 card-art
--    · 15MB = 15 * 1024 * 1024 = 15728640 바이트
--    · 허용 형식: image/*, video/*
-- ============================================================================
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('card-art', 'card-art', true, 15728640, array['image/*', 'video/*'])
on conflict (id) do update
  set name = excluded.name,
      public = excluded.public,
      file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;

-- 업로드 정책 — 로그인한 기기(익명 세션 포함)가 card-art 버킷에만, 안전한 경로로만 만든다.
-- (형식·용량은 버킷 설정 allowed_mime_types·file_size_limit 이 함께 막는다)
drop policy if exists arcana_card_art_insert on storage.objects;
create policy arcana_card_art_insert on storage.objects
  for insert to authenticated
  with check (
    bucket_id = 'card-art'
    and (select auth.uid()) is not null
    and name ~ '^[A-Za-z0-9][A-Za-z0-9._/-]{0,120}$'
    and name !~ '\.\.'
  );


-- ============================================================================
-- 2) 카드 값 검사 함수 — 모든 그림 data URL·영상 data URL·Storage 공개 URL 허용
-- ============================================================================
create or replace function public.arcana_card_art_is_valid(p_value text)
returns boolean
language sql
immutable
set search_path = public, pg_temp
as $$
  select
    coalesce(p_value, '') = ''
    or (
      length(p_value) <= 2500000
      -- 로비 카드 style·video src 에 들어가므로 따옴표·꺾쇠·공백·상위 경로를 막는다.
      and p_value !~ '[<>"''[:space:]]'
      and p_value !~ '\.\.'
      and (
        p_value ~ '^data:image/(png|jpeg|jpg|webp|gif|avif|bmp|svg[+]xml|heic|heif);base64,[A-Za-z0-9+/=]+$'
        or p_value ~ '^data:video/(mp4|webm|quicktime|x-m4v|ogg);base64,[A-Za-z0-9+/=]+$'
        or p_value ~ '^https://bjtbsvzwlaycudlhtmmx[.]supabase[.]co/storage/v1/object/public/card-art/[A-Za-z0-9._/-]+$'
      )
    );
$$;

revoke all on function public.arcana_card_art_is_valid(text) from public;
grant execute on function public.arcana_card_art_is_valid(text) to anon, authenticated;

comment on column public.rooms.card_art is
  '로비 상담방 카드에 꽉 차게 넣는 상담사 얼굴·일러스트·영상 (그림/영상 data URL 또는 card-art 버킷 공개 URL, 빈 값이면 기본 카드)';


-- ============================================================================
-- 3) 방 만들기 — payload.card_art 를 새 검사로 함께 저장
--    · 돌려주는 값과 막는 조건은 예전 그대로다.
--    · card_art 가 너무 길거나 허용 모양이 아니면 빈 값으로 둔다.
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

  -- 카드 값은 허용된 그림·영상 data URL 또는 card-art 공개 URL 만, 정해진 길이 안에서만 저장한다.
  if not public.arcana_card_art_is_valid(v_card_art) then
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
-- 4) 상담사 카드 바꾸기 — 방 주인 열쇠 또는 대표 관리자만
--    · 앱은  arcana_set_room_card_art(p_room_id := 'room-...',
--                                    p_owner_key := '이 기기 방 열쇠',
--                                    p_card_art := '...') 로 부른다.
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

  if length(v_art) > 2500000 then
    return jsonb_build_object('ok', false, 'reason', 'too_long');
  end if;

  if not public.arcana_card_art_is_valid(v_art) then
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
-- 5) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================

-- 5-1. card-art 버킷 설정
select id, name, public, file_size_limit, allowed_mime_types
  from storage.buckets
 where id = 'card-art';

-- 5-2. 업로드 정책
select policyname, roles, cmd
  from pg_policies
 where schemaname = 'storage'
   and tablename = 'objects'
   and policyname = 'arcana_card_art_insert';

-- 5-3. 함수 두 개가 새 모양인지
select proname, pg_get_function_identity_arguments(oid) as args
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in ('arcana_create_room', 'arcana_set_room_card_art', 'arcana_card_art_is_valid')
 order by proname;

-- 5-4. 새 검사 함수가 영상 URL·GIF 는 통과, 위험한 값은 거부하는지
select
  public.arcana_card_art_is_valid('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.mp4') as 영상_url_통과,
  public.arcana_card_art_is_valid('data:video/mp4;base64,AAAA') as 영상_dataurl_통과,
  public.arcana_card_art_is_valid('data:image/gif;base64,AAAA') as gif_통과,
  public.arcana_card_art_is_valid('https://evil.example.com/a.mp4') as 이상한_url_거부,
  public.arcana_card_art_is_valid('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/a.mp4" onerror="x') as 따옴표_거부;


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   drop function if exists public.arcana_set_room_card_art(text, text, text);
--   drop function if exists public.arcana_create_room(jsonb, text);
--   drop function if exists public.arcana_card_art_is_valid(text);
--   drop policy if exists arcana_card_art_insert on storage.objects;
--   delete from storage.buckets where id = 'card-art';
--   -- 예전 함수 두 개는 20261218000006_상담사_카드_일러스트.sql 을 다시 실행합니다.
-- ============================================================================
