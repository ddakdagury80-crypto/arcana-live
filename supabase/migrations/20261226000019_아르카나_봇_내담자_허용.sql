-- ============================================================================
-- 아르카나 라이브 · 아르카나 봇(스푼 방송 매니저) 내담자(일반 회원) 전체 개방
-- 만든 날: 2026-12-26
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
-- 선행: 20261226000017_스푼_봇_연동.sql, 20261226000018_스푼_봇_방별_말투.sql
--
-- ▶ 이 파일이 하는 일
--   사용자가 "내담자도 가입하면 쓸수있게해"라고 지시해, 아르카나 라이브에 정식 가입한
--   모든 회원(client 내담자 · counselor 상담사 · admin 관리자)이 스푼 봇(아르카나 봇)을
--   바로 쓸 수 있도록 아래 두 RPC 의 허용 역할을 넓힌다.
--     1) public.arcana_spoon_oauth_start()   — 스푼 연동 시작(동의 주소 발급)
--     2) public.arcana_spoon_set_bot_style() — 방별 말투·예시 문구 저장
--
-- ▶ 보안 원칙 (계속 차단)
--   · 비로그인(anon) — 두 함수 모두 execute 권한 없음 그대로(401/403).
--   · 익명 세션(is_anonymous) · profiles 행이 없는 로그인 — v_role 이 null 이라 거부(member_only).
--   · 각 회원은 자기 user_id 행만 조회·수정한다. (spoon_connection_status 뷰는 user_id = auth.uid() 로
--     본인 행만 보이고 토큰 칸이 없으며, spoon_connections · spoon_oauth_states 표의 클라이언트 권한은
--     여전히 회수된 상태 — 바꾸지 않는다.)
--
-- ▶ 거절 사유 코드
--   · not_authenticated : 로그인 필요(auth.uid() 없음)
--   · member_only       : 아르카나 라이브 정식 회원(client·counselor·admin)이 아님
--                         (익명 세션·프로필 행 없음 등. 예전 counselor_only 를 대신한다.)
--   · not_connected     : 말투 저장 시 스푼 연동 필요
--
-- ▶ 기존 연동 토큰·다른 회원 데이터는 바꾸지 않는다. 여러 번 실행해도 안전하다.
-- ============================================================================


-- ── 1) 스푼 연동 시작 RPC — 정식 회원(client·counselor·admin) 허용 ────────────
create or replace function public.arcana_spoon_oauth_start()
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_uid        uuid := auth.uid();
  v_role       text;
  v_state      text;
  v_hash       text;
  v_expires    timestamptz := now() + interval '10 minutes';
  v_client_id  constant text := 'f4e49a5a-9ea7-4f4a-bb59-42d30f44fa80';
  v_redirect   constant text := 'https://bjtbsvzwlaycudlhtmmx.supabase.co/functions/v1/spoon-oauth-callback';
  v_scope      constant text := 'me.read live.read chat.send';
begin
  if v_uid is null then
    return jsonb_build_object('ok', false, 'reason', 'not_authenticated',
                              'message', '로그인 후 다시 시도해 주세요.');
  end if;

  select p.role into v_role
    from public.profiles p
   where p.id = v_uid;

  -- 아르카나 라이브 정식 회원(내담자·상담사·관리자)만. 익명 세션·프로필 없음은 거부.
  if v_role is null or v_role not in ('client', 'counselor', 'admin') then
    return jsonb_build_object('ok', false, 'reason', 'member_only',
                              'message', '아르카나 라이브 정식 회원만 스푼 연동을 할 수 있습니다.');
  end if;

  -- 지난 state 정리: 하루 지난 것 전부, 본인 미사용분은 최근 5개만 남기고 삭제
  delete from public.spoon_oauth_states
   where expires_at < now() - interval '1 day';

  delete from public.spoon_oauth_states s
   where s.state_hash in (
     select s2.state_hash
       from public.spoon_oauth_states s2
      where s2.user_id = v_uid
        and s2.used_at is null
      order by s2.created_at desc
      offset 5
   );

  -- state: 32바이트 난수(hex 64자). DB에는 sha256 해시만 저장한다.
  v_state := replace(gen_random_uuid()::text, '-', '')
          || replace(gen_random_uuid()::text, '-', '');
  v_hash := encode(sha256(convert_to(v_state, 'UTF8')), 'hex');

  insert into public.spoon_oauth_states (state_hash, user_id, expires_at)
  values (v_hash, v_uid, v_expires);

  return jsonb_build_object(
    'ok', true,
    'state', v_state,
    'expires_at', v_expires,
    'authorize_url',
      'https://developers.spooncast.net/kr/oauth/authorize'
      || '?response_type=code'
      || '&client_id=' || v_client_id
      || '&redirect_uri=' || replace(replace(v_redirect, ':', '%3A'), '/', '%2F')
      || '&scope=' || replace(v_scope, ' ', '%20')
      || '&state=' || v_state
  );
end;
$function$;

revoke all on function public.arcana_spoon_oauth_start() from public, anon;
grant execute on function public.arcana_spoon_oauth_start() to authenticated;


-- ── 2) 방별 말투·예시 문구 저장 RPC — 정식 회원(client·counselor·admin) 허용 ──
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

  -- 아르카나 라이브 정식 회원(내담자·상담사·관리자)만. 익명 세션·프로필 없음은 거부.
  if v_role is null or v_role not in ('client', 'counselor', 'admin') then
    return jsonb_build_object('ok', false, 'reason', 'member_only');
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


-- ============================================================================
-- 3) 상태 보기(spoon_connection_status) · 토큰 표 — 변경 없음 (확인만)
--    · spoon_connection_status: user_id = auth.uid() 로 본인 행만 보이고 토큰 칸이 없다.
--      authenticated 만 select 가능(anon 거부).
--    · spoon_connections · spoon_oauth_states: anon·authenticated 권한 회수(service_role 전용) 그대로.
-- ============================================================================
