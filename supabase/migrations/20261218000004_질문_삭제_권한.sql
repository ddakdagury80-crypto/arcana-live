-- ============================================================================
-- 아르카나 라이브 · 고정 질문 지우기 (상담이 끝난 질문을 상담사가 정리)
-- 만든 날: 2026-12-18
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 지금 무엇이 문제였나 (2026-12-18 수파베이스에서 직접 확인한 상태)
--   · room_chats 표의 '지우기(DELETE)' 정책은 arcana_chats_delete 하나뿐이고,
--     그 조건이 arcana_is_admin() 입니다.
--   · 그래서 대표 관리자 로그인 세션이 아니면 표에서 질문을 직접 지울 수 없습니다.
--     상담사 계정은 아직 수파베이스 로그인이 아니라 브라우저 저장소(localStorage) 방식이라
--     서버 입장에서는 '익명 요청'이고, 지우기를 보내도 오류 없이 '0줄 지움'으로 조용히 지나갑니다.
--   · 그래서 앱에 '질문 지우기' 버튼만 달면 이 기기에서만 지워지고,
--     내담자 화면과 서버에는 질문이 그대로 남습니다.
--
-- ▶ 이 파일이 하는 일
--   1) 서버 함수 public.arcana_delete_question 을 만든다.
--      · 방 주인 열쇠(방을 만들 때 그 기기에만 저장된 열쇠) 또는 대표 관리자만 지울 수 있다.
--        방 닫기 함수(arcana_close_room)와 똑같은 확인 방식입니다. 열쇠 원본은 서버에 남지 않고
--        지문(해시)만 비교합니다.
--      · 지울 수 있는 것은 그 방의 '질문'(msg_type = 'question') 한 줄뿐이다.
--        일반 대화·카드 배치 기록은 이 함수로 지울 수 없습니다.
--      · 돌려주는 값: {"ok": true, "removed": 1, ...} 또는 {"ok": false, "reason": "이유"}
--        이유: bad_id / bad_question / not_found / forbidden / db_error
--   2) 이 함수는 security definer 로 만들어 표의 RLS 를 통과하되,
--      위의 열쇠·관리자 확인을 먼저 하므로 아무나 남의 질문을 지울 수는 없다.
--   3) 익명(anon)·로그인 사용자(authenticated)가 이 함수만 실행할 수 있게 권한을 준다.
--   4) 적용 확인용 조회를 실행해 결과를 눈으로 보여 준다. (데이터는 바뀌지 않습니다)
--
-- ▶ 실행 순서 (꼭 이 순서로 하세요)
--   1) 이 파일 전체를 복사해 수파베이스 SQL Editor 에 붙여넣고 RUN 을 누른다.
--   2) 맨 아래 '적용 확인' 표에서 익명실행가능(anon_exec)이 true 로 나오면 성공입니다.
--   3) 앱에서 상담사 화면 → 고정 질문의 '✕ 지우기' → "질문을 지웠습니다." 가 뜨면 끝입니다.
--      (이 설정 전에는 "이 기기에서만 지워졌습니다. (서버 설정 확인 필요)" 라고 나옵니다.)
--
-- ▶ 되돌리기 (필요할 때만)
--   drop function if exists public.arcana_delete_question(text, uuid, text);
-- ============================================================================

begin;

-- ============================================================================
-- 1) 질문 한 줄 지우기 — 방 주인(열쇠를 가진 사람) 또는 대표 관리자만
--    · 앱은 arcana_delete_question(p_room_id := 'room-...', p_question_id := '질문 id',
--                                 p_owner_key := '열쇠') 로 부른다.
-- ============================================================================
create or replace function public.arcana_delete_question(
  p_room_id     text,
  p_question_id uuid,
  p_owner_key   text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_hash     text;
  v_is_admin boolean;
  v_deleted  bigint := 0;
begin
  if p_room_id is null or length(btrim(p_room_id)) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  if p_question_id is null then
    return jsonb_build_object('ok', false, 'reason', 'bad_question');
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

  -- 그 방의 '질문' 한 줄만 지운다. (일반 대화·카드 기록은 건드리지 않는다)
  delete from public.room_chats
   where id = p_question_id
     and room_id = p_room_id
     and msg_type = 'question';
  get diagnostics v_deleted = row_count;

  return jsonb_build_object(
    'ok', true,
    'id', p_question_id,
    'removed', v_deleted,
    'by_admin', v_is_admin
  );
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_delete_question(text, uuid, text) from public;
grant execute on function public.arcana_delete_question(text, uuid, text) to anon, authenticated;

commit;

-- ============================================================================
-- 2) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================

-- 2-1. 함수가 만들어졌는지 (익명실행가능이 true 여야 합니다)
select p.proname as "함수이름",
       pg_get_function_identity_arguments(p.oid) as "인자",
       p.prosecdef as "보안정의자",
       has_function_privilege('anon', p.oid, 'execute') as "익명실행가능",
       has_function_privilege('authenticated', p.oid, 'execute') as "로그인사용자실행가능"
  from pg_proc p
  join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
   and p.proname = 'arcana_delete_question';

-- 2-2. 지우기 정책은 그대로인지 (참고용 — 이 파일은 정책을 바꾸지 않습니다)
--      arcana_chats_delete 하나만 나오고 qual 에 arcana_is_admin 이 보이면 정상입니다.
--      질문 지우기는 위의 서버 함수가 열쇠로 처리하므로 정책은 그대로 두어도 됩니다.
select policyname as "정책이름", cmd as "동작", roles::text as "대상역할", qual as "조건"
  from pg_policies
 where schemaname = 'public'
   and tablename = 'room_chats'
 order by cmd, policyname;

-- 2-3. 지금 남아 있는 질문 수 (참고용)
select count(*) filter (where msg_type = 'question') as "질문수",
       count(*) as "전체채팅수"
  from public.room_chats;

-- ============================================================================
-- 끝. 2-1 에서 익명실행가능이 true 로 나오면 상담사 화면의 '✕ 지우기'가
-- 서버에도 반영되어 내담자 화면에서도 질문이 사라집니다.
-- ============================================================================
