-- ============================================================================
-- 아르카나 라이브 · 상담방 안에서 방 이름(제목) 바꾸기
-- 만든 날: 2026-12-19
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 무엇을 하나
--   방을 만든 뒤 상담방 안에서도 방 이름(rooms.title)을 바꿀 수 있게
--   함수 arcana_set_room_title(p_room_id, p_owner_key, p_title) 을 만든다.
--
--   1) 방 번호가 비어 있으면 bad_id 로 거절한다.
--   2) 앞뒤 공백(스페이스·탭·줄바꿈)을 지운 이름이 비면 empty_title,
--      80자를 넘으면 too_long 으로 거절한다.
--   3) 기존 arcana_set_room_bg_image 와 같은 기준으로
--      방이 없으면 not_found, 방 주인 열쇠(owner_key_hash)가 아니고
--      대표 관리자(public.arcana_is_admin())도 아니면 forbidden 으로 거절한다.
--   4) 통과하면 rooms.title 을 새 이름으로 바꾸고
--      {"ok": true, "title": "바뀐 이름"} 을 돌려준다.
--      실패 시 {"ok": false, "reason": "이유"}
--
--   ※ 이 파일은 여러 번 실행해도 안전합니다.
-- ============================================================================

create or replace function public.arcana_set_room_title(
  p_room_id text,
  p_owner_key text,
  p_title text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_title    text := btrim(coalesce(p_title, ''), E' \t\n\r\f\v');
  v_hash     text;
  v_is_admin boolean;
begin
  if p_room_id is null or length(btrim(p_room_id)) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'bad_id');
  end if;

  if length(v_title) = 0 then
    return jsonb_build_object('ok', false, 'reason', 'empty_title');
  end if;

  if length(v_title) > 80 then
    return jsonb_build_object('ok', false, 'reason', 'too_long');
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
     set title = v_title
   where id = p_room_id;

  return jsonb_build_object('ok', true, 'title', v_title);
exception
  when others then
    return jsonb_build_object('ok', false, 'reason', 'db_error', 'message', sqlerrm);
end;
$$;

revoke all on function public.arcana_set_room_title(text, text, text) from public;
grant execute on function public.arcana_set_room_title(text, text, text) to anon, authenticated;


-- ============================================================================
-- 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select proname, pg_get_function_identity_arguments(oid) as args
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname = 'arcana_set_room_title';


-- ============================================================================
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   drop function if exists public.arcana_set_room_title(text, text, text);
-- ============================================================================
