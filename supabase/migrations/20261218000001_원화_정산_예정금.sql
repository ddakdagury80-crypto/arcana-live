-- ============================================================================
-- 아르카나 라이브 · 상담사 정산 구조를 "원화 정산 예정금"으로 전환
-- 만든 날: 2026-12-18
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) 회원 테이블(profiles)에 정산용 컬럼 3개를 추가합니다.
--      - received_coins          : 상담사가 지금까지 받은 코인 수 (참고용 표시)
--      - settlement_pending_won  : 아직 신청하지 않은 원화 정산 예정금
--      - settlement_requested_won: 정산 신청해서 지급 대기 중인 원화 금액
--   2) (안전장치) 예전 방식에서 상담사에게 쌓여 있던 코인 잔액을
--      원화 정산 예정금으로 옮겨 놓습니다. (1 코인 = 100원, 수수료 5% 반영 전 금액 기준)
--      ※ 이 블록은 이미 옮긴 계정은 건드리지 않아서 여러 번 실행해도 안전합니다.
--   3) 후원 처리 서버 함수(arcana_transfer_tip)를 새 구조로 다시 만듭니다.
--      - 내담자 코인만 차감하고, 상담사에게는 코인 잔액을 절대 더하지 않습니다.
--      - 상담사에게는 '받은 코인 수'와 '원화 정산 예정금'만 적립됩니다.
--      - 수수료 5%는 그대로입니다. (1 MC = 100원 기준, 정수 원 단위로 계산)
--
-- ▶ 실행하는 방법 (슈퍼베이스 화면 기준)
--   1. 인터넷 브라우저에서 supabase.com 을 열고 로그인합니다.
--   2. 가운데에 있는 '아르카나 라이브' 프로젝트( bjtb... )를 눌러 들어갑니다.
--   3. 왼쪽 메뉴 아래쪽의 'SQL Editor'를 누릅니다.
--   4. '+ New query'(새 쿼리) 버튼을 누릅니다.
--   5. 이 파일 내용 전체를 복사해서 큰 입력 칸에 붙여넣습니다.
--   6. 오른쪽 아래(또는 오른쪽 위)의 'RUN' 버튼을 누릅니다.
--   7. 'Success. No rows returned' 같은 성공 메시지가 뜨면 끝입니다.
--      ※ 이미 실행한 적이 있어도 다시 실행해도 안전하게 만들어 두었습니다.
-- ============================================================================

-- ────────────────────────────────────────────────────────────────────────────
-- 1) 정산용 컬럼 3개 추가 (이미 있으면 그냥 넘어감)
-- ────────────────────────────────────────────────────────────────────────────
alter table public.profiles
  add column if not exists received_coins numeric not null default 0;
alter table public.profiles
  add column if not exists settlement_pending_won bigint not null default 0;
alter table public.profiles
  add column if not exists settlement_requested_won bigint not null default 0;

-- ────────────────────────────────────────────────────────────────────────────
-- 2) 예전 방식에서 상담사에게 쌓인 코인 잔액을 정산 예정금(원)으로 이전
--    · 코인 1개 = 100원이므로 "코인 수 x 100원"을 예정금으로 옮기고
--      상담사 코인 잔액은 0으로 정리합니다.
--    · 대표(관리자)와 일반 내담자는 건드리지 않습니다.
--    · 새 정산 필드가 아직 0인 상담사만 대상이라, 여러 번 실행해도 중복 이전이 없습니다.
-- ────────────────────────────────────────────────────────────────────────────
update public.profiles
   set settlement_pending_won = settlement_pending_won + round(coins * 100)::bigint,
       coins = 0
 where role = 'counselor'
   and coins > 0
   and received_coins = 0
   and settlement_pending_won = 0
   and settlement_requested_won = 0;

-- ────────────────────────────────────────────────────────────────────────────
-- 3) 후원 처리 서버 함수(arcana_transfer_tip)를 새 구조로 다시 만들기
--    예전 버전이 남아 있으면 먼저 지웁니다(없으면 그냥 넘어감).
-- ────────────────────────────────────────────────────────────────────────────
drop function if exists public.arcana_transfer_tip(text, uuid, numeric);
drop function if exists public.arcana_transfer_tip(text, uuid, integer);
drop function if exists public.arcana_transfer_tip(text, uuid, int8);
drop function if exists public.arcana_transfer_tip(uuid, uuid, numeric);
drop function if exists public.arcana_transfer_tip(uuid, uuid, integer);
drop function if exists public.arcana_transfer_tip(uuid, uuid, int8);

create or replace function public.arcana_transfer_tip(
  p_room_id   text,
  p_sender_id uuid,
  p_amount    numeric
)
returns table (
  sender_coins          numeric,  -- 후원 후 내담자 코인 잔액
  fee_coins             numeric,  -- 플랫폼 수수료 (코인 단위, 참고용)
  received_coins        numeric,  -- 상담사 누적 받은 코인 수 (참고용)
  settlement_pending_won bigint,  -- 상담사 원화 정산 예정금 (누적)
  net_won               bigint    -- 이번 후원으로 적립된 원화 정산 예정금
)
language plpgsql
security definer
set search_path = public
as $$
declare
  v_amount        integer;
  v_sender_coins  numeric;
  v_fee_coins     numeric;
  v_net_won       bigint;
  v_host_id       uuid;
  v_received      numeric;
  v_pending       bigint;
begin
  -- 금액은 정수 코인으로만 받는다
  v_amount := round(p_amount)::integer;
  if v_amount is null or v_amount <= 0 then
    raise exception '후원 금액이 올바르지 않습니다.';
  end if;

  -- 내담자 정보를 잠그고 잔액 확인
  select coins into v_sender_coins
    from public.profiles
   where id = p_sender_id
   for update;
  if v_sender_coins is null then
    raise exception '후원하는 회원을 찾을 수 없습니다.';
  end if;
  if v_sender_coins < v_amount then
    raise exception '보유 문코인이 부족합니다.';
  end if;

  -- 방에서 상담사(방 주인) 찾기
  select host_id into v_host_id
    from public.rooms
   where id::text = p_room_id;
  if v_host_id is null then
    raise exception '상담방을 찾을 수 없습니다.';
  end if;

  -- 계산: 1 코인 = 100원, 수수료 5%
  -- 정수 원 단위로 계산해서 반올림 오차가 없게 한다.
  v_fee_coins := round(v_amount * 0.05 * 10) / 10.0;   -- 코인 단위 수수료 (참고용)
  v_net_won   := round(v_amount * 95)::bigint;         -- 상담사 몫 (원)

  -- 1) 내담자 코인 차감 (코인은 상담에 쓰이면 소멸)
  update public.profiles
     set coins = coins - v_amount
   where id = p_sender_id;

  -- 2) 상담사에게는 코인 잔액을 절대 더하지 않는다.
  --    '받은 코인 수'(참고용)와 '원화 정산 예정금'만 적립한다.
  update public.profiles
     set received_coins = received_coins + v_amount,
         settlement_pending_won = settlement_pending_won + v_net_won
   where id = v_host_id
   returning received_coins, settlement_pending_won
     into v_received, v_pending;

  -- 돌려줄 값 정리
  sender_coins           := v_sender_coins - v_amount;
  fee_coins              := v_fee_coins;
  received_coins         := v_received;
  settlement_pending_won := v_pending;
  net_won                := v_net_won;
  return next;
end;
$$;

-- ============================================================================
-- 끝. 실행이 성공했으면 앱 화면에서 후원 → 상담사 정산 예정금 확인 →
-- 관리자 콘솔 정산 승인까지 한 번 직접 눌러 보면 좋습니다.
-- ============================================================================
