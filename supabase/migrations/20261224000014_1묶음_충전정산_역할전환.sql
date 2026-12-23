-- ============================================================================
-- 아르카나 라이브 · 1묶음 수정: 문코인 충전 신청 · 상담사 정산 신청 서버 저장 + 회원 역할 전환
-- 만든 날: 2026-12-24
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) 문코인 충전 신청 표(public.charge_requests)를 만든다.
--      · 내담자(로그인한 본인)는 자기 신청만 INSERT·SELECT 할 수 있다.
--      · 대표 관리자(public.arcana_is_admin())는 전체를 보고, 서버 함수로 승인·거절한다.
--      · 승인 시 코인 적립은 public.arcana_approve_charge_request() 안에서 한 번에(원자적으로) 처리한다.
--   2) 상담사 정산 신청 표(public.settlement_requests)를 만든다.
--      · 상담사 본인은 자기 신청만 INSERT·SELECT 할 수 있다.
--      · 대표 관리자는 전체를 보고, 서버 함수로 지급 완료 처리한다.
--      · 신청 시 settlement_pending_won → settlement_requested_won 전환과 신청 행 저장은
--        public.arcana_request_settlement() 안에서 한 번에 처리한다.
--      · 지급 완료 시 settlement_requested_won 차감과 지급 완료 표시는
--        public.arcana_pay_settlement_request() 안에서 한 번에 처리한다.
--   3) 관리자 콘솔의 회원 역할 전환(상담사 ↔ 내담자) 함수
--      public.arcana_admin_set_user_role() 을 만든다. (관리자만 · 관리자 보호)
--   4) 모든 서버 함수는 SECURITY DEFINER 이고, 맨 앞에서 public.arcana_is_admin() 로
--      '지금 요청한 사람이 정말 대표 관리자인지'를 서버에서 확인한다.
--      (앱에서 보낸 id·역할 값을 그대로 믿지 않는다)
--
-- ▶ 기존 회원·방·채팅 행은 하나도 바꾸거나 지우지 않는다.
-- ▶ 여러 번 실행해도 안전하다. (if not exists / create or replace / drop policy if exists)
-- ▶ 되돌리기 (필요할 때만 실행)
--   drop function if exists public.arcana_approve_charge_request(uuid);
--   drop function if exists public.arcana_reject_charge_request(uuid);
--   drop function if exists public.arcana_request_settlement(bigint, text);
--   drop function if exists public.arcana_pay_settlement_request(uuid);
--   drop function if exists public.arcana_admin_set_user_role(uuid, text);
--   drop table if exists public.charge_requests;
--   drop table if exists public.settlement_requests;
-- ============================================================================


-- ============================================================================
-- 1) 문코인 충전 신청 표
-- ============================================================================
create table if not exists public.charge_requests (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references public.profiles(id) on delete cascade,
  nickname       text not null default '',
  amount_won     bigint not null,          -- 입금해야 하는 원화 금액 (1 MC = 100원)
  coins          numeric not null,         -- 충전할 문코인(MC) 수
  depositor_name text not null default '', -- 실제 입금자명
  status         text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
  created_at     timestamptz not null default now(),
  approved_at    timestamptz,
  approved_by    uuid references public.profiles(id),
  rejected_at    timestamptz,
  rejected_by    uuid references public.profiles(id),
  constraint charge_requests_positive check (amount_won > 0 and coins > 0),
  constraint charge_requests_names check (length(coalesce(nickname, '')) between 1 and 60
                                     and length(coalesce(depositor_name, '')) between 1 and 60)
);

comment on table public.charge_requests is
  '문코인(MC) 충전 입금 신청. 본인은 자기 신청만 넣고 읽을 수 있으며, 승인·거절과 코인 적립은 관리자 전용 서버 함수로만 처리한다.';

create index if not exists idx_charge_requests_created_at on public.charge_requests (created_at desc);
create index if not exists idx_charge_requests_user_id on public.charge_requests (user_id);

alter table public.charge_requests enable row level security;

revoke all on public.charge_requests from anon;
grant select, insert on public.charge_requests to authenticated;
grant all on public.charge_requests to service_role;

drop policy if exists arcana_charge_requests_select on public.charge_requests;
drop policy if exists arcana_charge_requests_insert_own on public.charge_requests;
drop policy if exists arcana_charge_requests_delete_admin on public.charge_requests;

-- 읽기: 본인 신청 또는 대표 관리자
create policy arcana_charge_requests_select on public.charge_requests
  for select to authenticated
  using (user_id = auth.uid() or public.arcana_is_admin());

-- 만들기: 본인 신청만, 새 '대기(pending)' 상태로만 넣을 수 있다.
-- (승인·거절 칸을 클라이언트가 미리 채워 넣지 못하게 막는다)
create policy arcana_charge_requests_insert_own on public.charge_requests
  for insert to authenticated
  with check (
    user_id = auth.uid()
    and status = 'pending'
    and coins > 0
    and amount_won > 0
    and approved_at is null
    and approved_by is null
    and rejected_at is null
    and rejected_by is null
  );

-- 지우기: 대표 관리자만 (잘못 들어온 신청 정리용)
create policy arcana_charge_requests_delete_admin on public.charge_requests
  for delete to authenticated
  using (public.arcana_is_admin());


-- ============================================================================
-- 2) 상담사 정산 신청 표
-- ============================================================================
create table if not exists public.settlement_requests (
  id             uuid primary key default gen_random_uuid(),
  counselor_id   uuid not null references public.profiles(id) on delete cascade,
  counselor_name text not null default '',
  bank_info      text not null default '',   -- 입금 계좌 안내 (신청 당시 프로필의 계좌)
  amount_won     bigint not null,            -- 정산 신청 금액 (원) — 5.0% 수수료가 이미 빠진 정산 예정금 기준
  fee_won        bigint not null default 0,  -- 플랫폼 수수료 (참고용 · 수수료는 후원 적립 때 이미 차감)
  net_won        bigint not null,            -- 실제 지급 대상 금액 (원)
  status         text not null default 'pending' check (status in ('pending', 'paid')),
  created_at     timestamptz not null default now(),
  paid_at        timestamptz,
  paid_by        uuid references public.profiles(id),
  constraint settlement_requests_positive check (amount_won > 0 and net_won >= 0)
);

comment on table public.settlement_requests is
  '상담사 원화 정산 지급 신청. 본인 신청만 넣고 읽을 수 있으며, 지급 완료 처리는 관리자 전용 서버 함수로만 진행한다.';

create index if not exists idx_settlement_requests_created_at on public.settlement_requests (created_at desc);
create index if not exists idx_settlement_requests_counselor_id on public.settlement_requests (counselor_id);

alter table public.settlement_requests enable row level security;

revoke all on public.settlement_requests from anon;
grant select, insert on public.settlement_requests to authenticated;
grant all on public.settlement_requests to service_role;

drop policy if exists arcana_settlement_requests_select on public.settlement_requests;
drop policy if exists arcana_settlement_requests_insert_own on public.settlement_requests;
drop policy if exists arcana_settlement_requests_delete_admin on public.settlement_requests;

-- 읽기: 본인 신청 또는 대표 관리자
create policy arcana_settlement_requests_select on public.settlement_requests
  for select to authenticated
  using (counselor_id = auth.uid() or public.arcana_is_admin());

-- 만들기: 본인 신청만, 새 '대기(pending)' 상태로만 넣을 수 있다.
create policy arcana_settlement_requests_insert_own on public.settlement_requests
  for insert to authenticated
  with check (
    counselor_id = auth.uid()
    and status = 'pending'
    and amount_won > 0
    and net_won >= 0
    and paid_at is null
    and paid_by is null
    and length(coalesce(counselor_name, '')) between 1 and 60
    and length(coalesce(bank_info, '')) <= 200
  );

-- 지우기: 대표 관리자만
create policy arcana_settlement_requests_delete_admin on public.settlement_requests
  for delete to authenticated
  using (public.arcana_is_admin());


-- ============================================================================
-- 3) 문코인 충전 승인 / 거절 서버 함수 (대표 관리자 전용)
--    · arcana_is_admin() 검증 필수
--    · 승인: 신청 행 잠금 → 'pending' 확인 → 프로필 코인 적립 → 상태 'approved'
--      모두 한 트랜잭션 안에서 처리되어 중복 승인으로 코인이 두 번 쌓이지 않는다.
-- ============================================================================
create or replace function public.arcana_approve_charge_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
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
$$;

create or replace function public.arcana_reject_charge_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_req public.charge_requests%rowtype;
begin
  if not public.arcana_is_admin() then
    raise exception '관리자만 충전 신청을 거절할 수 있습니다.' using errcode = '42501';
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

  update public.charge_requests
     set status = 'rejected',
         rejected_at = now(),
         rejected_by = auth.uid()
   where id = p_request_id;

  return jsonb_build_object('ok', true, 'id', p_request_id, 'status', 'rejected');
end;
$$;


-- ============================================================================
-- 4) 상담사 정산 신청 / 지급 완료 서버 함수
-- ============================================================================

-- 4-1. 정산 신청 (상담사 본인)
--      · 로그인한 본인 프로필을 잠그고 잔액(settlement_pending_won)을 확인한다.
--      · 신청 금액만큼 pending → requested 로 옮기고, 신청 행을 하나 만든다.
create or replace function public.arcana_request_settlement(
  p_amount_won bigint,
  p_bank_info  text default ''
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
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

  perform set_config('arcana.internal_write', 'on', true);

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
$$;

-- 4-2. 정산 지급 완료 처리 (대표 관리자 전용)
--      · 신청 행 잠금 → 'pending' 확인 → 상담사 settlement_requested_won 차감 → 상태 'paid'
create or replace function public.arcana_pay_settlement_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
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
$$;


-- ============================================================================
-- 5) 회원 역할 전환 (대표 관리자 전용) — 상담사 ↔ 내담자
--    · 'client' / 'counselor' 두 가지로만 바꿀 수 있다. (관리자 승격 불가)
--    · 관리자(role = 'admin') 행은 보호되어 바꿀 수 없다.
-- ============================================================================
create or replace function public.arcana_admin_set_user_role(
  p_user_id uuid,
  p_role    text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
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
$$;


-- ============================================================================
-- 6) 서버 함수 실행 권한 — 로그인한 사용자(authenticated)에게만 연다.
--    (익명 키만 쥔 요청(anon)은 실행할 수 없다. 함수 안에서도 관리자·본인 여부를 다시 확인한다)
-- ============================================================================
revoke all on function public.arcana_approve_charge_request(uuid) from public, anon;
revoke all on function public.arcana_reject_charge_request(uuid) from public, anon;
revoke all on function public.arcana_request_settlement(bigint, text) from public, anon;
revoke all on function public.arcana_pay_settlement_request(uuid) from public, anon;
revoke all on function public.arcana_admin_set_user_role(uuid, text) from public, anon;

grant execute on function public.arcana_approve_charge_request(uuid) to authenticated;
grant execute on function public.arcana_reject_charge_request(uuid) to authenticated;
grant execute on function public.arcana_request_settlement(bigint, text) to authenticated;
grant execute on function public.arcana_pay_settlement_request(uuid) to authenticated;
grant execute on function public.arcana_admin_set_user_role(uuid, text) to authenticated;


-- ============================================================================
-- 7) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================
select table_name,
       (select count(*) from information_schema.columns c
         where c.table_schema = 'public' and c.table_name = t.table_name) as column_count
  from information_schema.tables t
 where table_schema = 'public'
   and table_name in ('charge_requests', 'settlement_requests')
 order by table_name;

select tablename, policyname, cmd, roles
  from pg_policies
 where schemaname = 'public'
   and tablename in ('charge_requests', 'settlement_requests')
 order by tablename, cmd, policyname;

select proname, pg_get_function_identity_arguments(oid) as args, prosecdef
  from pg_proc
 where pronamespace = 'public'::regnamespace
   and proname in (
     'arcana_approve_charge_request',
     'arcana_reject_charge_request',
     'arcana_request_settlement',
     'arcana_pay_settlement_request',
     'arcana_admin_set_user_role'
   )
 order by proname;
