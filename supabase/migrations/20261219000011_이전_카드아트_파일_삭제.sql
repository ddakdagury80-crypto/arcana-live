-- ============================================================================
-- 아르카나 라이브 · 방 꾸미기 파일 교체 시 이전 파일 자동 삭제
-- 만든 날: 2026-12-19
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   상담사가 방 배경 사진·영상(rooms.bg_image)이나 상담사 카드 일러스트·영상
--   (rooms.card_art)을 바꾸거나 '기본으로 되돌리기(지우기)'를 누르면,
--   더 이상 어떤 방에서도 쓰지 않는 옛 card-art 버킷 파일(lobby/...)을 지울 수 있게 한다.
--
--   1) URL ↔ 파일 경로를 안전하게 다루는 작은 함수 두 개
--      · arcana_card_art_path_from_url(p_url)
--          card-art 버킷 공개 URL 중 'lobby/안전한이름' 만 경로('lobby/...')로 돌려준다.
--          ('..'·공백·따옴표·꺾쇠·다른 버킷·다른 경로는 모두 NULL = 거절)
--      · arcana_card_art_is_used(p_name)
--          지금 어떤 방의 bg_image 또는 card_art 가 그 파일을 가리키고 있으면 true.
--   2) 안내 함수 arcana_delete_unused_card_art(p_url text)
--      · p_url 이 card-art/lobby/... 공개 URL 이 아니면 {"ok":false,"reason":"bad_url"}
--      · 어떤 방이 아직 쓰고 있으면 {"ok":false,"reason":"in_use"}
--      · 아무도 안 쓰면 {"ok":true,"path":"lobby/...","exists":true|false}
--      ※ 실제 파일 삭제는 앱이 이 확인 뒤 Storage API
--        (storage.from('card-art').remove([path])) 로 한다.
--        storage.objects 를 SQL 로 직접 지우면 서버 트리거 protect_delete 가
--        "Direct deletion from storage tables is not allowed" 로 막고,
--        설령 우회해도 저장소의 실제 파일이 남아 용량이 줄지 않기 때문이다.
--   3) Storage 지우기 정책 arcana_card_art_delete_unused (storage.objects, DELETE)
--      · 로그인한 기기(authenticated, 익명 로그인 포함)가
--        card-art 버킷의 안전한 lobby/... 파일 중 '어떤 방에서도 안 쓰는 파일'만
--        Storage API 로 지울 수 있다.
--      · 아직 쓰는 파일은 관리자도 이 정책으로는 지울 수 없다. (실수 삭제 방지)
--      · 함께 만드는 읽기 정책 arcana_card_art_select_unused 는 같은 조건의 파일만
--        Storage API 에 보이게 한다. (Storage API 가 지우기 전에 파일 정보를 조회하는데,
--        이때도 SELECT 정책이 필요하기 때문이다. 쓰는 중인 파일은 조회도 되지 않는다)
--
--   ※ 이 파일은 여러 번 실행해도 안전합니다.
-- ============================================================================


-- ============================================================================
-- 0) 지금 Storage 지우기 정책 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
--    · 이 마이그레이션 전에는 card-art 버킷에 INSERT 정책만 있고 DELETE 정책이 없었다.
-- ============================================================================
select policyname, cmd, roles::text as roles
  from pg_policies
 where schemaname = 'storage'
   and tablename = 'objects'
 order by policyname;


-- ============================================================================
-- 1) 카드아트 공개 URL → 안전한 파일 경로
--    · 예: https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/123-abc.mp4
--          → lobby/123-abc.mp4
--    · lobby/ 바로 아래 한 칸 파일 이름만 받는다. (하위 폴더·'..'·공백·따옴표·꺾쇠 거절)
-- ============================================================================
create or replace function public.arcana_card_art_path_from_url(p_url text)
returns text
language sql
immutable
set search_path = public, pg_temp
as $$
  select case
           when p_url is null then null
           when p_url ~ '^https://bjtbsvzwlaycudlhtmmx[.]supabase[.]co/storage/v1/object/public/card-art/lobby/[A-Za-z0-9][A-Za-z0-9._-]{0,120}$'
            and p_url !~ '[.]{2}'
            and p_url !~ '[<>"''[:space:]]'
             then substring(p_url from 'card-art/(lobby/.*)$')
           else null
         end;
$$;

revoke all on function public.arcana_card_art_path_from_url(text) from public;
grant execute on function public.arcana_card_art_path_from_url(text) to anon, authenticated;


-- ============================================================================
-- 2) 그 파일을 아직 쓰는 방이 있는지
--    · 보안정의자로 rooms 를 읽어, 정책과 무관하게 언제나 정확히 확인한다.
-- ============================================================================
create or replace function public.arcana_card_art_is_used(p_name text)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
  select exists (
    select 1
      from public.rooms r
     where r.bg_image = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/' || p_name
        or r.card_art = 'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/' || p_name
  );
$$;

revoke all on function public.arcana_card_art_is_used(text) from public;
grant execute on function public.arcana_card_art_is_used(text) to authenticated, service_role;


-- ============================================================================
-- 3) 안내 함수 arcana_delete_unused_card_art(p_url text)
--    · 앱은  supabaseClient.rpc('arcana_delete_unused_card_art', { p_url: 옛URL })
--      로 불러 아직 쓰는 파일인지 먼저 확인하고, ok 이면 Storage API 로 지운다.
--    · 돌려주는 값:
--        {"ok": false, "reason": "bad_url"}   — card-art/lobby/... 공개 URL 이 아님
--        {"ok": false, "reason": "in_use"}    — 어떤 방이 아직 쓰고 있음 (지우면 안 됨)
--        {"ok": true, "path": "lobby/...", "exists": true}  — 지워도 되는 파일이 있음
--        {"ok": true, "path": "lobby/...", "exists": false} — 이미 지워졌거나 없는 파일
-- ============================================================================
create or replace function public.arcana_delete_unused_card_art(p_url text)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_path text;
begin
  v_path := public.arcana_card_art_path_from_url(p_url);
  if v_path is null then
    return jsonb_build_object('ok', false, 'reason', 'bad_url');
  end if;

  if public.arcana_card_art_is_used(v_path) then
    return jsonb_build_object('ok', false, 'reason', 'in_use');
  end if;

  return jsonb_build_object(
    'ok', true,
    'path', v_path,
    'exists', exists (
      select 1 from storage.objects o
       where o.bucket_id = 'card-art' and o.name = v_path
    )
  );
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_delete_unused_card_art(text) from public;
grant execute on function public.arcana_delete_unused_card_art(text) to anon, authenticated;


-- ============================================================================
-- 4) Storage 지우기 정책 — '어떤 방에서도 안 쓰는 card-art/lobby 파일만'
--    · Storage API 의 DELETE 는 storage.objects 의 DELETE 정책을 확인한다.
--    · 조건을 통과하지 못한 파일(아직 쓰는 파일·이상한 이름)은 지워지지 않는다.
-- ============================================================================
drop policy if exists arcana_card_art_delete_unused on storage.objects;
create policy arcana_card_art_delete_unused on storage.objects
  for delete to authenticated
  using (
    bucket_id = 'card-art'
    and public.arcana_card_art_path_from_url(
          'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/' || name
        ) is not null
    and not public.arcana_card_art_is_used(name)
  );

-- Storage API 는 파일을 지우기 전에 storage.objects 를 먼저 조회한다.
-- 그래서 지우기와 '같은 조건(어떤 방에서도 안 쓰는 안전한 lobby 파일)'만 보이게 하는
-- 읽기 정책을 함께 둔다. 쓰는 중인 파일은 이 정책으로도 보이지 않아 지울 수 없다.
-- (card-art 는 원래 공개 버킷이라 누구나 공개 URL 로 보는 파일이다. 목록 조회는 이 조건 안에서만 된다)
drop policy if exists arcana_card_art_select_unused on storage.objects;
create policy arcana_card_art_select_unused on storage.objects
  for select to authenticated
  using (
    bucket_id = 'card-art'
    and public.arcana_card_art_path_from_url(
          'https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/' || name
        ) is not null
    and not public.arcana_card_art_is_used(name)
  );


-- ============================================================================
-- 5) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select proname, pg_get_function_identity_arguments(oid) as args
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in ('arcana_card_art_path_from_url', 'arcana_card_art_is_used', 'arcana_delete_unused_card_art')
 order by proname;

select policyname, cmd, roles::text as roles, qual
  from pg_policies
 where schemaname = 'storage'
   and tablename = 'objects'
   and policyname in ('arcana_card_art_delete_unused', 'arcana_card_art_select_unused')
 order by policyname;

-- 함수 동작 미리보기 (읽기 전용 — 아무 파일도 지우지 않습니다)
select public.arcana_card_art_path_from_url('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/a.mp4') as 안전한_url,
       public.arcana_card_art_path_from_url('https://evil.example/card-art/lobby/a.mp4') as 다른_주소_거부,
       public.arcana_card_art_path_from_url('https://bjtbsvzwlaycudlhtmmx.supabase.co/storage/v1/object/public/card-art/lobby/../x.mp4') as 상위경로_거부;


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   drop policy if exists arcana_card_art_select_unused on storage.objects;
--   drop policy if exists arcana_card_art_delete_unused on storage.objects;
--   drop function if exists public.arcana_delete_unused_card_art(text);
--   drop function if exists public.arcana_card_art_is_used(text);
--   drop function if exists public.arcana_card_art_path_from_url(text);
-- ============================================================================
