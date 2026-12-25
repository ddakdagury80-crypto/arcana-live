-- ============================================================================
-- 아르카나 라이브 · 스푼 봇 방별 말투·인사 학습 설정 (bot_style) + 상태 보기 보강
-- 만든 날: 2026-12-26
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
-- 선행: 20261226000017_스푼_봇_연동.sql
--
-- ▶ 이 파일이 하는 일
--   1) public.spoon_connections.bot_style jsonb (기본 '{}') 추가
--      · 방장님(연결된 DJ)마다 자기 방에 맞는 봇 말투와 문구 예시를 저장한다.
--      · 모양: {
--          "tone": "warm" | "bright" | "calm",
--          "greetings":     ["...", ...],   -- 자주 쓰는 인사말 예시 (최대 12개, 항목 200자 이내)
--          "likeReactions": ["...", ...],   -- 좋아요·하트 감사 리액션 예시
--          "thanksReactions":["...", ...],  -- 선물·응원 감사 예시
--          "roomIntro": "..."               -- 방 소개 한 줄 (200자 이내)
--        }
--      · 문구 안에 {nickname} 을 넣으면 보낼 때 닉네임으로 바뀐다.
--      · 외부 AI 없이, 방장님이 넣어 둔 이 문구·패턴을 spoon-bot-send 가 먼저 재사용한다.
--   2) public.spoon_connection_status 보기 끝에 bot_style 칸 추가 (토큰 칸은 여전히 없음)
--   3) public.arcana_spoon_set_bot_style(p_style jsonb) — 방장님 본인이 말투·예시 문구를 저장하는 RPC
--      · 로그인한 상담사(counselor)·관리자(admin) 본인 행만, 스푼 연동이 있어야 저장 가능
--      · 값 정리(공백·제어문자 정리, 빈 값 버림, 중복 제거, 개수·길이 제한)를 서버에서 한다.
--
-- ▶ 기존 연동 토큰·다른 회원 데이터는 바꾸지 않는다. 여러 번 실행해도 안전하다.
-- ============================================================================

alter table public.spoon_connections
  add column if not exists bot_style jsonb not null default '{}'::jsonb;

comment on column public.spoon_connections.bot_style is
  '방장님별 봇 말투·문구 예시(JSON): {"tone":"warm|bright|calm","greetings":[],"likeReactions":[],"thanksReactions":[],"roomIntro":""}';


-- ── 1) 상태 보기: 끝에 bot_style 칸 추가 (기존 칸 이름·순서·타입은 그대로) ──
create or replace view public.spoon_connection_status
with (security_barrier = true) as
select
  c.user_id,
  c.spoon_user_id,
  c.status,
  c.scope,
  c.token_expires_at,
  c.connected_at,
  c.updated_at,
  c.last_used_at,
  c.last_error,
  c.bot_style
from public.spoon_connections c
where c.user_id = auth.uid();

revoke all on table public.spoon_connection_status from public, anon, authenticated;
grant select on table public.spoon_connection_status to authenticated;


-- ── 2) 방장님 말투·예시 문구 저장 RPC ──
create or replace function public.arcana_spoon_set_bot_style(p_style jsonb)
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_uid    uuid := auth.uid();
  v_role   text;
  v_conn   public.spoon_connections%rowtype;
  v_new    jsonb := coalesce(p_style, '{}'::jsonb);
  v_out    jsonb;
  v_tone   text;
  v_key    text;
  v_arr    jsonb;
  v_item   text;
  v_list   jsonb;
  v_room   text;
begin
  if v_uid is null then
    return jsonb_build_object('ok', false, 'reason', 'not_authenticated');
  end if;

  select p.role into v_role
    from public.profiles p
   where p.id = v_uid;

  if v_role is null or v_role not in ('counselor', 'admin') then
    return jsonb_build_object('ok', false, 'reason', 'counselor_only');
  end if;

  if jsonb_typeof(v_new) <> 'object' then
    return jsonb_build_object('ok', false, 'reason', 'bad_style');
  end if;

  select * into v_conn
    from public.spoon_connections
   where user_id = v_uid
   for update;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_connected');
  end if;

  v_out := coalesce(v_conn.bot_style, '{}'::jsonb);

  -- 말투
  if v_new ? 'tone' then
    v_tone := lower(btrim(coalesce(v_new ->> 'tone', '')));
    if v_tone in ('warm', 'bright', 'calm') then
      v_out := jsonb_set(v_out, '{tone}', to_jsonb(v_tone), true);
    end if;
  end if;

  -- 문구 배열 3종
  foreach v_key in array array['greetings', 'likeReactions', 'thanksReactions'] loop
    if v_new ? v_key then
      v_arr := v_new -> v_key;
      v_list := '[]'::jsonb;
      if v_arr is not null and jsonb_typeof(v_arr) = 'array' then
        for v_item in
          select btrim(regexp_replace(e #>> '{}', '[\x00-\x1F\x7F]+', ' ', 'g'))
            from jsonb_array_elements(v_arr) as e
           where jsonb_typeof(e) = 'string'
        loop
          v_item := btrim(regexp_replace(v_item, '\s+', ' ', 'g'));
          if v_item <> ''
             and char_length(v_item) <= 200
             and jsonb_array_length(v_list) < 12
             and not exists (
               select 1 from jsonb_array_elements_text(v_list) as e where e = v_item
             ) then
            v_list := v_list || to_jsonb(v_item);
          end if;
        end loop;
      end if;
      v_out := jsonb_set(v_out, array[v_key], v_list, true);
    end if;
  end loop;

  -- 방 소개 한 줄
  if v_new ? 'roomIntro' then
    v_room := btrim(regexp_replace(
      regexp_replace(coalesce(v_new ->> 'roomIntro', ''), '[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]+', '', 'g'),
      '\s+', ' ', 'g'));
    if char_length(v_room) > 200 then
      v_room := left(v_room, 200);
    end if;
    v_out := jsonb_set(v_out, '{roomIntro}', to_jsonb(v_room), true);
  end if;

  update public.spoon_connections
     set bot_style = v_out,
         updated_at = now()
   where user_id = v_uid;

  return jsonb_build_object('ok', true, 'bot_style', v_out);
end;
$function$;

revoke all on function public.arcana_spoon_set_bot_style(jsonb) from public, anon;
grant execute on function public.arcana_spoon_set_bot_style(jsonb) to authenticated;
