-- ============================================================================
-- 아르카나 라이브 · 코인 충전 입금 계좌를 서버에 저장 (모든 기기에서 똑같이 보이게)
-- 만든 날: 2026-12-18
-- 대상: https://bjtbsvzwlaycudlhtmmx.supabase.co (아르카나 라이브 프로젝트)
--
-- ▶ 지금 무엇이 문제였나
--   · 관리자 콘솔에서 저장한 '입금 계좌 안내'가 그 브라우저 저장소(localStorage)에만 남았다.
--   · 그래서 관리자가 저장한 기기가 아닌 다른 기기·다른 사람 화면에는 입금 계좌가 보이지 않았다.
--
-- ▶ 이 파일이 하는 일 (위에서부터 순서대로 실행됩니다)
--   1) app_settings 라는 작은 설정 표를 만든다.
--      - key    : 설정 이름 (지금은 'deposit_account_info' 하나만 씁니다)
--      - value  : 설정 내용 (입금 계좌 안내 문구)
--      - updated_at : 마지막으로 저장한 시각
--   2) 표의 접근 권한(RLS)을 켠다.
--      - 읽기(SELECT)는 누구나 가능: 코인 충전 창에서 입금 계좌 안내를 보여 줘야 하기 때문입니다.
--      - 만들기(INSERT)·수정(UPDATE)·지우기(DELETE)는 관리자(public.arcana_is_admin())만 가능:
--        다른 사람이 입금 계좌를 자기 계좌로 바꿔치기하지 못하게 막습니다.
--      ※ 이 표에는 누구나 봐도 되는 값만 넣습니다. 비밀 값은 넣지 마세요.
--   3) 적용 확인용 조회를 실행해 결과를 눈으로 보여 준다. (데이터는 바꾸지 않음)
--
-- ▶ 실행하는 방법 (슈퍼베이스 화면 기준)
--   1. 인터넷 브라우저에서 supabase.com 을 열고 로그인합니다.
--   2. 가운데에 있는 '아르카나 라이브' 프로젝트( bjtb... )를 눌러 들어갑니다.
--   3. 왼쪽 메뉴 아래쪽의 'SQL Editor'를 누릅니다.
--   4. '+ New query'(새 쿼리) 버튼을 누릅니다.
--   5. 이 파일 내용 전체를 복사해서 큰 입력 칸에 붙여넣습니다.
--   6. 오른쪽 아래(또는 오른쪽 위)의 'RUN' 버튼을 누릅니다.
--   7. 'Success. No rows returned' 가 뜨고, 맨 아래 확인용 표가 보이면 끝입니다.
--      ※ 여러 번 실행해도 안전하게 만들어 두었습니다.
--
-- ▶ 실행 순서
--   · 이 파일을 먼저 실행한 뒤, 새 index.html(깃허브 자동 배포)을 쓰는 것이 가장 깔끔합니다.
--   · 순서가 바뀌어도 앱은 '이 기기에만 저장'으로 조용히 동작하니 고장 나지 않습니다.
--
-- ▶ 되돌리고 싶을 때 (필요할 때만 실행)
--   drop table if exists public.app_settings;
-- ============================================================================


-- ============================================================================
-- 1) 설정 표 만들기 (이미 있으면 그냥 넘어감)
-- ============================================================================
create table if not exists public.app_settings (
  key        text primary key,
  value      text not null default '',
  updated_at timestamptz not null default now()
);

comment on table public.app_settings is
  '앱 공용 설정. 누구나 읽을 수 있고(RLS SELECT true), 만들기·수정·지우기는 관리자만 가능하다. 비밀 값은 넣지 않는다.';
comment on column public.app_settings.key is
  '설정 이름. 예: deposit_account_info (코인 충전 입금 계좌 안내)';


-- ============================================================================
-- 2) 접근 권한(RLS) 켜기
-- ============================================================================
alter table public.app_settings enable row level security;

-- 앱(익명 키·로그인 사용자)이 표를 직접 읽을 수 있게 기본 권한을 준다.
-- (만들기·수정·지우기는 아래 정책상 관리자만 통과한다.)
grant select on public.app_settings to anon, authenticated;
grant insert, update, delete on public.app_settings to authenticated;

-- 여러 번 실행해도 안전하도록 같은 이름의 정책이 있으면 먼저 지운다.
drop policy if exists arcana_app_settings_select on public.app_settings;
drop policy if exists arcana_app_settings_insert_admin on public.app_settings;
drop policy if exists arcana_app_settings_update_admin on public.app_settings;
drop policy if exists arcana_app_settings_delete_admin on public.app_settings;

-- 읽기: 누구나 (코인 충전 창에서 입금 계좌 안내를 보여 줘야 함)
create policy arcana_app_settings_select on public.app_settings
  for select to anon, authenticated
  using (true);

-- 만들기: 관리자만
create policy arcana_app_settings_insert_admin on public.app_settings
  for insert to authenticated
  with check (public.arcana_is_admin());

-- 수정: 관리자만 (바꾸기 전 값과 바꾼 뒤 값 모두 관리자여야 함)
create policy arcana_app_settings_update_admin on public.app_settings
  for update to authenticated
  using (public.arcana_is_admin())
  with check (public.arcana_is_admin());

-- 지우기: 관리자만
create policy arcana_app_settings_delete_admin on public.app_settings
  for delete to authenticated
  using (public.arcana_is_admin());


-- ============================================================================
-- 3) 적용 확인 (읽기 전용 — 데이터는 바뀌지 않습니다)
-- ============================================================================

-- 3-1. app_settings 표와 칸 3개가 생겼는지
select column_name, data_type, is_nullable, column_default
  from information_schema.columns
 where table_schema = 'public'
   and table_name = 'app_settings'
 order by ordinal_position;

-- 3-2. RLS 가 켜졌는지 (relrowsecurity 가 true 여야 함)
select relname, relrelrowsecurity
  from pg_class
 where oid = 'public.app_settings'::regclass;

-- 3-3. 정책 목록
--      select 는 qual 칸이 true, 나머지(insert/update/delete)는 qual 또는 with_check 에 arcana_is_admin 이 보여야 합니다.
select policyname, cmd, roles, qual, with_check
  from pg_policies
 where schemaname = 'public'
   and tablename = 'app_settings'
 order by cmd, policyname;

-- 3-4. 지금 저장된 입금 계좌 안내 (아직 관리자가 저장 전이면 0줄이 나옵니다)
select key, value, updated_at
  from public.app_settings
 where key = 'deposit_account_info';

-- ============================================================================
-- 끝. 위 표 3-3 에서 insert/update/delete 정책에 arcana_is_admin 이 보이면 잠금이 잘 된 것입니다.
-- 이제 앱 관리자 콘솔에서 입금 계좌를 저장하면 모든 기기에 똑같이 보입니다.
-- ============================================================================
