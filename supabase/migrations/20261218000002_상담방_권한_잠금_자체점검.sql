-- ============================================================================
-- 아르카나 라이브 · 상담방 잠금 '자체 점검' 스크립트 (선택)
-- 만든 날: 2026-12-18
-- 대상: 20261218000002_상담방_권한_잠금.sql 을 실행한 뒤
--
-- ▶ 이 파일이 하는 일
--   시험용 방을 하나 만들었다가 지워 보면서, 잠금이 제대로 걸렸는지 확인합니다.
--   - 열쇠 없이 만들기 → 거절되어야 함 (bad_key)
--   - 주인 열쇠로 닫기 → 성공해야 함 (ok: true)
--   - 남의(틀린) 열쇠로 닫기 → 거절되어야 함 (forbidden)
--   - 없는 방 닫기 → not_found
--   ※ 맨 아래 rollback 때문에 시험용 방은 실제 DB에 남지 않습니다. (지워도 흔적이 없습니다)
--
-- ▶ 실행하는 방법
--   Supabase → SQL Editor → + New query → 이 파일 전체 붙여넣기 → RUN
--   결과 표에서 verdict 칸이 모두 '통과'인지 보세요.
-- ============================================================================

begin;

-- 1) 열쇠 없이 방 만들기 → 거절되어야 함
select '열쇠 없이 만들기(거절 기대)' as check_name,
       case when (public.arcana_create_room(
                    jsonb_build_object('id','test-room-lock-check-1','title','잠금 점검','host_name','점검',
                                       'host_id','test-host-lock-check','category','점검','price',50,
                                       'upright_only',false,'spreads','3','bg_style','#fff','bg_image',''),
                    '')::jsonb ->> 'reason') = 'bad_key'
            then '통과' else '실패' end as verdict;

-- 2) 주인 열쇠로 방 만들기 → 성공해야 함
select '열쇠 있고 만들기(성공 기대)' as check_name,
       case when (public.arcana_create_room(
                    jsonb_build_object('id','test-room-lock-check-2','title','잠금 점검','host_name','점검',
                                       'host_id','test-host-lock-check','category','점검','price',50,
                                       'upright_only',false,'spreads','3','bg_style','#fff','bg_image',''),
                    'owner-key-lock-check-0001')::jsonb ->> 'ok') = 'true'
            then '통과' else '실패' end as verdict;

-- 3) 남의(틀린) 열쇠로 닫기 → 거절되어야 함
select '틀린 열쇠로 닫기(거절 기대)' as check_name,
       case when (public.arcana_close_room('test-room-lock-check-2', 'someone-elses-key-9999')::jsonb ->> 'reason') = 'forbidden'
            then '통과' else '실패' end as verdict;

-- 3-1) 거절됐으니 방이 아직 있어야 함
select '거절 뒤 방이 남아 있는지' as check_name,
       case when exists (select 1 from public.rooms where id = 'test-room-lock-check-2')
            then '통과' else '실패' end as verdict;

-- 4) 주인 열쇠로 닫기 → 성공해야 함
select '주인 열쇠로 닫기(성공 기대)' as check_name,
       case when (public.arcana_close_room('test-room-lock-check-2', 'owner-key-lock-check-0001')::jsonb ->> 'ok') = 'true'
            then '통과' else '실패' end as verdict;

-- 4-1) 방이 실제로 사라졌는지
select '닫은 뒤 방이 없는지' as check_name,
       case when not exists (select 1 from public.rooms where id = 'test-room-lock-check-2')
            then '통과' else '실패' end as verdict;

-- 5) 없는 방 닫기 → not_found
select '없는 방 닫기(not_found 기대)' as check_name,
       case when (public.arcana_close_room('test-room-does-not-exist', 'owner-key-lock-check-0001')::jsonb ->> 'reason') = 'not_found'
            then '통과' else '실패' end as verdict;

rollback;
