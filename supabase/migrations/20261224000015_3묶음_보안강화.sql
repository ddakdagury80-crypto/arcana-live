-- ============================================================================
-- 아르카나 라이브 · 3묶음 수정: 보안 구멍 4개 차단 (XSS 방지 DB 보호 · 정산 컬럼 잠금 · 후원 함수 신원 확인 · 채팅 읽기 최소화)
-- 만든 날: 2026-12-24
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) public.arcana_guard_profiles() 보강 (profiles INSERT/UPDATE 보호 트리거)
--      · INSERT(비관리자): role 은 client/counselor 만, coins·received_coins·settlement_pending_won·settlement_requested_won 은 0 으로 강제
--      · UPDATE(비관리자): role 은 항상 OLD 로 복원.
--        current_setting('arcana.allow_profile_balance', true) 가 '1' 이 아니면
--        coins·received_coins·settlement_pending_won·settlement_requested_won 도 모두 OLD 로 복원.
--        → 상담사가 본인 프로필을 직접 고쳐 정산 예정금을 부풀릴 수 없다.
--   2) 서버 함수들이 프로필 잔액·정산 컬럼을 바꿀 때만 허용 스위치를 켠다.
--      · arcana_transfer_tip      : 'arcana.internal_write' 대신 'arcana.allow_profile_balance' = '1'
--      · arcana_request_settlement: 'arcana.internal_write' 대신 'arcana.allow_profile_balance' = '1'
--      · arcana_approve_charge_request · arcana_pay_settlement_request · arcana_admin_set_user_role
--        : 관리자 전용이라 기존 'arcana.internal_write' 유지 + 'arcana.allow_profile_balance' = '1' 도 함께 설정
--   3) public.arcana_transfer_tip() 호출자 신원 확인
--      · auth.uid() 가 없으면 거부(로그인 필요)
--      · p_sender_id 가 auth.uid() 와 다르면 거부 → 남의 id 로 남의 코인을 차감시킬 수 없다. (관리자 예외 없음)
--      · p_amount > 0, 보유 코인 충분 확인(행 잠금 FOR UPDATE) 유지
--      · PUBLIC·anon 실행 권한 회수, authenticated 에게만 실행 권한 부여
--   4) room_chats 읽기·쓰기 정책 정리
--      · SELECT(arcana_chats_select): anon(비로그인) 차단, authenticated(익명 세션 포함)만 허용
--      · INSERT(arcana_chats_insert_session): auth.uid() IS NOT NULL + 실제 존재하는 방인지 확인(기존과 동일하게 유지)
--
-- ▶ 기존 회원·방·채팅 행은 하나도 바꾸거나 지우지 않는다.
-- ▶ 여러 번 실행해도 안전하다. (create or replace / drop policy if exists)
-- ▶ 되돌리기 (필요할 때만 실행 — 보안이 약해지므로 권장하지 않음)
--   drop policy if exists arcana_chats_select on public.room_chats;
--   create policy arcana_chats_select on public.room_chats for select to anon, authenticated using (true);
--   grant execute on function public.arcana_transfer_tip(text, uuid, numeric) to anon;
--   -- arcana_guard_profiles() 는 이전 정의(role·coins 만 보호)로 되돌리려면 별도 SQL 필요.
-- ============================================================================


-- ============================================================================
-- 1) profiles 보호 트리거 보강 — 정산 컬럼까지 잠근다
-- ============================================================================
create or replace function public.arcana_guard_profiles()
returns trigger
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
begin
  -- 서버 내부(관리자 콘솔 RPC·마이그레이션)에서만 여는 스위치
  if current_setting('arcana.internal_write', true) = 'on' then
    return new;
  end if;

  -- 대표 관리자가 바꾸는 것은 그대로 허용
  if public.arcana_is_admin() then
    return new;
  end if;

  if tg_op = 'INSERT' then
    if coalesce(new.role, 'client') not in ('client', 'counselor') then
      new.role := 'client';
    end if;
    -- 가입·프로필 생성 시 잔액과 정산 금액은 항상 0 에서 시작한다.
    new.coins := 0;
    new.received_coins := 0;
    new.settlement_pending_won := 0;
    new.settlement_requested_won := 0;
    return new;
  end if;

  -- UPDATE: 역할은 누가 보내든 항상 원래 값으로 되돌린다.
  new.role := old.role;

  -- 잔액·정산 컬럼은 서버 RPC 가 'arcana.allow_profile_balance' = '1' 로 문을 열었을 때만 바꿀 수 있다.
  if current_setting('arcana.allow_profile_balance', true) is distinct from '1' then
    new.coins := old.coins;
    new.received_coins := old.received_coins;
    new.settlement_pending_won := old.settlement_pending_won;
    new.settlement_requested_won := old.settlement_requested_won;
  end if;

  return new;
end;
$function$;

-- 기존 트리거가 이 함수를 쓰도록 붙어 있는지 확인 (이미 붙어 있으면 그대로 둔다)
do $$
begin
  if not exists (
    select 1 from pg_trigger t
     where t.tgrelid = 'public.profiles'::regclass
       and t.tgname = 'arcana_guard_profiles_trg'
  ) then
    -- 트리거 이름이 다를 수 있으므로, 이 함수를 쓰는 트리거가 있으면 건드리지 않는다.
    if not exists (
      select 1 from pg_trigger t
       where t.tgrelid = 'public.profiles'::regclass
         and not t.tgisinternal
         and t.tgfoid = 'public.arcana_guard_profiles()'::regprocedure
    ) then
      create trigger arcana_guard_profiles_trg
        before insert or update on public.profiles
        for each row execute function public.arcana_guard_profiles();
    end if;
  end if;
end $$;


-- ============================================================================
-- 2) 후원 함수 arcana_transfer_tip — 호출자 신원 확인 + 잔액 스위치
-- ============================================================================
create or replace function public.arcana_transfer_tip(p_room_id text, p_sender_id uuid, p_amount numeric)
returns table(sender_coins numeric, fee_coins numeric, received_coins numeric, settlement_pending_won bigint, net_won bigint)
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_uid           uuid := auth.uid();
  v_amount        integer;
  v_sender_coins  numeric;
  v_fee_coins     numeric;
  v_net_won       bigint;
  v_host_id       uuid;
  v_received      numeric;
  v_pending       bigint;
begin
  -- 0) 로그인한 본인만, 그리고 '본인 id' 로만 후원할 수 있다.
  if v_uid is null then
    raise exception '로그인이 필요합니다.' using errcode = '42501';
  end if;
  if p_sender_id is distinct from v_uid then
    raise exception '본인 코인만 후원할 수 있습니다.' using errcode = '42501';
  end if;

  -- 1) 금액은 정수 코인으로만 받는다
  v_amount := round(p_amount)::integer;
  if v_amount is null or v_amount <= 0 then
    raise exception '후원 금액이 올바르지 않습니다.';
  end if;

  -- 2) 내담자 정보를 잠그고 잔액 확인
  select coins into v_sender_coins
    from public.profiles
   where id = v_uid
     for update;
  if v_sender_coins is null then
    raise exception '후원하는 회원을 찾을 수 없습니다.';
  end if;
  if v_sender_coins < v_amount then
    raise exception '보유 문코인이 부족합니다.';
  end if;

  -- 3) 방에서 상담사(방 주인) 찾기
  select host_id into v_host_id
    from public.rooms
   where id::text = p_room_id;
  if v_host_id is null then
    raise exception '상담방을 찾을 수 없습니다.';
  end if;

  -- 4) 계산: 1 코인 = 100원, 수수료 5%
  --    정수 원 단위로 계산해서 반올림 오차가 없게 한다.
  v_fee_coins := round(v_amount * 0.05 * 10) / 10.0;   -- 코인 단위 수수료 (참고용)
  v_net_won   := round(v_amount * 95)::bigint;         -- 상담사 몫 (원)

  -- 프로필 보호 트리거에서 잔액·정산 컬럼만 열어 준다. (역할 변경은 여전히 막힘)
  perform set_config('arcana.allow_profile_balance', '1', true);

  -- 5) 내담자 코인 차감 (코인은 상담에 쓰이면 소멸)
  --    ※ 이 함수는 RETURNS TABLE 의 출력 이름(received_coins, settlement_pending_won)과
  --      표의 컬럼 이름이 같아서, 표에 별칭(p)을 주고 컬럼을 p.컬럼 으로 분명히 적는다.
  update public.profiles p
     set coins = p.coins - v_amount
   where p.id = v_uid;

  -- 6) 상담사에게는 코인 잔액을 절대 더하지 않는다.
  --    '받은 코인 수'(참고용)와 '원화 정산 예정금'만 적립한다.
  update public.profiles p
     set received_coins = coalesce(p.received_coins, 0) + v_amount,
         settlement_pending_won = coalesce(p.settlement_pending_won, 0) + v_net_won
   where p.id = v_host_id
   returning p.received_coins, p.settlement_pending_won
        into v_received, v_pending;

  -- 7) 돌려줄 값 정리
  sender_coins           := v_sender_coins - v_amount;
  fee_coins              := v_fee_coins;
  received_coins         := v_received;
  settlement_pending_won := v_pending;
  net_won                := v_net_won;
  return next;
end;
$function$;

-- PUBLIC·anon 에게 열려 있던 실행 권한을 거둔다. (로그인한 authenticated 만)
revoke all on function public.arcana_transfer_tip(text, uuid, numeric) from public, anon;
grant execute on function public.arcana_transfer_tip(text, uuid, numeric) to authenticated, service_role;


-- ============================================================================
-- 3) 정산 신청 함수 arcana_request_settlement — 잔액 스위치로 전환
--    (비관리자 상담사 본인이 실행하므로 'internal_write' 전체 개방 대신
--     'allow_profile_balance' 만 연다 → 역할·다른 쓰기는 계속 막힘)
-- ============================================================================
create or replace function public.arcana_request_settlement(p_amount_won bigint, p_bank_info text default ''::text)
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_uid        uuid := auth.uid();
  v_profile    public.profiles%rowtype;
  v_amount     bigint := greatest(0, coalesce(p_amount_won, 0));
  v_bank       text;
  v_id         uuid;
  v_pending    bigint;
  v_requested  bigint;
begin
  if v_uid is null then
    raise exception '로그인이 필요합니다.' using errcode = '42501';
  end if;

  select * into v_profile
    from public.profiles
   where id = v_uid
   for update;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;
  if coalesce(v_profile.role, 'client') not in ('counselor', 'admin') then
    return jsonb_build_object('ok', false, 'reason', 'forbidden');
  end if;
  if v_amount <= 0 then
    return jsonb_build_object('ok', false, 'reason', 'invalid_amount');
  end if;
  if v_amount > coalesce(v_profile.settlement_pending_won, 0) then
    return jsonb_build_object('ok', false, 'reason', 'insufficient_pending');
  end if;

  v_bank := coalesce(
    nullif(btrim(coalesce(p_bank_info, '')), ''),
    nullif(btrim(coalesce(v_profile.bank, '')), ''),
    ''
  );

  perform set_config('arcana.allow_profile_balance', '1', true);

  update public.profiles
     set settlement_pending_won = coalesce(settlement_pending_won, 0) - v_amount,
         settlement_requested_won = coalesce(settlement_requested_won, 0) + v_amount
   where id = v_uid
   returning settlement_pending_won, settlement_requested_won
     into v_pending, v_requested;

  insert into public.settlement_requests
    (counselor_id, counselor_name, bank_info, amount_won, fee_won, net_won, status)
  values
    (v_uid,
     coalesce(nullif(btrim(coalesce(v_profile.nickname, '')), ''), '상담사'),
     left(v_bank, 200),
     v_amount,
     0,
     v_amount,
     'pending')
  returning id into v_id;

  return jsonb_build_object(
    'ok', true,
    'id', v_id,
    'counselor_id', v_uid,
    'amount_won', v_amount,
    'fee_won', 0,
    'net_won', v_amount,
    'pending_won', coalesce(v_pending, 0),
    'requested_won', coalesce(v_requested, 0),
    'bank_info', left(v_bank, 200)
  );
end;
$function$;


-- ============================================================================
-- 4) 관리자 전용 RPC 들 — 기존 internal_write 유지 + allow_profile_balance 도 함께 설정
--    (관리자는 트리거를 이미 통과하지만, 스위치를 명시적으로 남겨 둔다)
-- ============================================================================
create or replace function public.arcana_approve_charge_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_req   public.charge_requests%rowtype;
  v_coins numeric;
begin
  if not public.arcana_is_admin() then
    raise exception '관리자만 충전 신청을 승인할 수 있습니다.' using errcode = '42501';
  end if;

  select * into v_req
    from public.charge_requests
   where id = p_request_id
   for update;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;
  if v_req.status <> 'pending' then
    return jsonb_build_object('ok', false, 'reason', 'already_processed', 'status', v_req.status);
  end if;

  -- 프로필 보호 트리거(arcana_guard_profiles)를 이 함수 안의 쓰기에서만 열어 둔다.
  perform set_config('arcana.internal_write', 'on', true);
  perform set_config('arcana.allow_profile_balance', '1', true);

  update public.profiles
     set coins = coalesce(coins, 0) + v_req.coins
   where id = v_req.user_id
   returning coins into v_coins;

  if v_coins is null then
    return jsonb_build_object('ok', false, 'reason', 'user_not_found');
  end if;

  update public.charge_requests
     set status = 'approved',
         approved_at = now(),
         approved_by = auth.uid()
   where id = p_request_id;

  return jsonb_build_object(
    'ok', true,
    'id', p_request_id,
    'user_id', v_req.user_id,
    'coins', v_req.coins,
    'amount_won', v_req.amount_won,
    'user_coins', v_coins
  );
end;
$function$;


create or replace function public.arcana_pay_settlement_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_req       public.settlement_requests%rowtype;
  v_requested bigint;
begin
  if not public.arcana_is_admin() then
    raise exception '관리자만 정산 지급 완료 처리할 수 있습니다.' using errcode = '42501';
  end if;

  select * into v_req
    from public.settlement_requests
   where id = p_request_id
   for update;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;
  if v_req.status <> 'pending' then
    return jsonb_build_object('ok', false, 'reason', 'already_processed', 'status', v_req.status);
  end if;

  perform set_config('arcana.internal_write', 'on', true);
  perform set_config('arcana.allow_profile_balance', '1', true);

  update public.profiles
     set settlement_requested_won = greatest(0, coalesce(settlement_requested_won, 0) - v_req.net_won)
   where id = v_req.counselor_id
   returning settlement_requested_won into v_requested;

  update public.settlement_requests
     set status = 'paid',
         paid_at = now(),
         paid_by = auth.uid()
   where id = p_request_id;

  return jsonb_build_object(
    'ok', true,
    'id', p_request_id,
    'counselor_id', v_req.counselor_id,
    'net_won', v_req.net_won,
    'requested_won', coalesce(v_requested, 0)
  );
end;
$function$;


create or replace function public.arcana_admin_set_user_role(p_user_id uuid, p_role text)
returns jsonb
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_role   text := lower(btrim(coalesce(p_role, '')));
  v_target public.profiles%rowtype;
begin
  if not public.arcana_is_admin() then
    raise exception '관리자만 회원 역할을 바꿀 수 있습니다.' using errcode = '42501';
  end if;

  if v_role not in ('client', 'counselor') then
    return jsonb_build_object('ok', false, 'reason', 'invalid_role');
  end if;

  select * into v_target
    from public.profiles
   where id = p_user_id
   for update;

  if not found then
    return jsonb_build_object('ok', false, 'reason', 'not_found');
  end if;
  if coalesce(v_target.role, 'client') = 'admin' then
    return jsonb_build_object('ok', false, 'reason', 'protected_admin');
  end if;
  if coalesce(v_target.role, 'client') = v_role then
    return jsonb_build_object('ok', true, 'unchanged', true, 'id', p_user_id, 'role', v_role);
  end if;

  perform set_config('arcana.internal_write', 'on', true);
  perform set_config('arcana.allow_profile_balance', '1', true);

  update public.profiles
     set role = v_role
   where id = p_user_id;

  return jsonb_build_object(
    'ok', true,
    'id', p_user_id,
    'nickname', coalesce(v_target.nickname, ''),
    'role', v_role
  );
end;
$function$;


-- ============================================================================
-- 5) room_chats RLS — 비로그인(anon) 읽기 차단 + 쓰기 최소 조건 재확인
-- ============================================================================
alter table public.room_chats enable row level security;

-- 5-1) 읽기: 로그인 세션(익명 세션 포함 = authenticated)만. 비로그인(anon)은 빈 결과.
drop policy if exists arcana_chats_select on public.room_chats;
create policy arcana_chats_select on public.room_chats
  for select to authenticated
  using (true);

-- 5-2) 쓰기: 로그인 세션 + 실제 존재하는 방 + 허용된 역할·종류·길이만 (기존 조건과 동일)
drop policy if exists arcana_chats_insert_session on public.room_chats;
create policy arcana_chats_insert_session on public.room_chats
  for insert to authenticated
  with check (
    (select auth.uid()) is not null
    and sender_role in ('client', 'counselor', 'admin', 'system')
    and msg_type in ('chat', 'question', 'notice', 'table_cast')
    and length(coalesce(sender, '')) <= 60
    and length(coalesce(text, '')) <= 20000
    and exists (select 1 from public.rooms r where r.id = room_chats.room_id)
  );
