-- ============================================================================
-- 아르카나 라이브 · 상담사 카드 영상 용량 한도 50MB로 확대
-- 만든 날: 2026-12-19
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   20261218000007_상담사_카드_영상_확장.sql 에서 만든 Storage 공개 버킷 card-art 의
--   파일당 용량 한도를 15MB(15728640 바이트)에서 50MB(52428800 바이트)로 올린다.
--   · 버킷 공개 여부(true)·허용 형식(image/*, video/*)·업로드 정책은 그대로 둔다.
--   · 앱(index.html)의 CARD_ART_MAX_FILE_BYTES 도 52428800 으로 맞춰져 있다.
--   · 이미 관리 API로 52428800 을 적용해 두었고, 이 파일은 같은 상태를 다시 만들 수
--     있게 남기는 기록이다. (여러 번 실행해도 안전합니다)
-- ============================================================================

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('card-art', 'card-art', true, 52428800, array['image/*', 'video/*'])
on conflict (id) do update
  set file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;


-- ============================================================================
-- 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
--   file_size_limit = 52428800 이면 정상입니다.
-- ============================================================================
select id, name, public, file_size_limit, allowed_mime_types
  from storage.buckets
 where id = 'card-art';


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   update storage.buckets set file_size_limit = 15728640 where id = 'card-art';
-- ============================================================================
