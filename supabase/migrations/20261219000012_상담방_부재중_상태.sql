-- ============================================================================
-- 아르카나 라이브 · 상담방 '부재중(away)' 상태 추가
-- 만든 날: 2026-12-19
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   상담사가 로그아웃해도 상담방을 지우지 않고 '부재중'으로 남길 수 있게
--   arcana_set_room_status(p_room_id, p_status, p_owner_key)가 받는 상태값을
--   ('waiting', 'counseling', 'away') 세 가지로 넓힌다.
--
--   1) 방 번호가 비어 있으면 bad_id 로 거절한다.
--   2) 상태가 waiting·counseling·away 가 아니면 bad_status 로 거절한다.
--   3) 방이 없으면 not_found, 방 주인 열쇠(owner_key_hash)가 아니고
--      대표 관리자(public.arcana_is_admin())도 아니면 forbidden 으로 거절한다.
--   4) 통과하면 rooms.status 와 status_at 을 바꾸고
--      {"ok": true, "id": ..., "status": ..., "by_admin": ...} 를 돌려준다.
--
--   ※ 보안·열쇠·관리자 검증은 기존 함수와 똑같이 유지한다.
--   ※ 이 파일은 여러 번 실행해도 안전합니다.
-- ============================================================================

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

  if p_status is null or p_status not in ('waiting', 'counseling', 'away') then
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

-- pagehide·로그아웃 때 오는 상태 요청은 로그인 세션 없이 익명 키만으로도 오므로 anon 에게도 실행 권한을 준다.
-- (열쇠가 맞지 않으면 위에서 forbidden 으로 막힌다)
revoke all on function public.arcana_set_room_status(text, text, text) from public;
grant execute on function public.arcana_set_room_status(text, text, text) to anon, authenticated;


-- ============================================================================
-- 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select proname, pg_get_function_identity_arguments(oid) as args,
       pg_get_functiondef(oid) as def
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname = 'arcana_set_room_status';


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   위 create or replace 함수에서 허용 상태를 ('waiting', 'counseling')으로
--   되돌려 다시 실행하면 됩니다.
-- ============================================================================
