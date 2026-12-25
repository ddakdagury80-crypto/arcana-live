# 스푼 라디오 봇 연동 — 서버 구성과 프런트 연결 규격 (2026-12-26)

아르카나 라이브 Supabase 프로젝트 `bjtbsvzwlaycudlhtmmx`에 배포된 스푼 봇 연동 백엔드다.
설계 원칙: **스푼 공식 OAuth API로 동의한 DJ 본인 방송에만** 동작한다(다른 방송 진입·청취자 채팅 읽기 없음).
`spoon_connections`는 `user_id`(아르카나 로그인 계정) 기준이라, **아르카나 라이브 정식 회원(client 내담자 · counselor 상담사 · admin 관리자)**이면 누구나 각자 자기 스푼 계정을 따로 연동할 수 있다. (비로그인·익명 세션·프로필 없음은 계속 차단)

## 1. 배포된 것

| 종류 | 이름 | 설정 |
|---|---|---|
| DB 표 | `public.spoon_connections` | 회원 1명당 1행. RLS 켜짐 · anon/authenticated 권한 회수 · service_role 전용(토큰 포함) |
| DB 표 | `public.spoon_oauth_states` | OAuth state 의 sha256 해시(1회용 · 10분 만료). service_role 전용 |
| DB 뷰 | `public.spoon_connection_status` | 본인 행만 보이는 상태 보기(토큰 칸 없음 · `bot_style` 포함). authenticated 만 select |
| DB 함수 | `public.arcana_spoon_oauth_start()` | 로그인한 정식 회원(client·counselor·admin) → `{ok, state, expires_at, authorize_url}` |
| DB 함수 | `public.arcana_spoon_set_bot_style(p_style jsonb)` | 정식 회원 본인 방별 말투·예시 문구 저장(값 정리 포함) |
| Edge Function | `spoon-oauth-callback` (`verify_jwt: false`) | 스푼 OAuth 콜백 → 토큰 교환 → `/v1/me` → 저장 → 앱으로 302 |
| Edge Function | `spoon-bot-send` (`verify_jwt: true`) | 로그인한 정식 회원(client·counselor·admin) 세션으로 봇 채팅 전송(문구 종류 10종) |
| Edge Function 시크릿 | `SPOON_CLIENT_ID`, `SPOON_CLIENT_SECRET` | 값은 vault 에서 직접 주입(파일·로그에 없음) |
| 마이그레이션 | `migrations/20261226000017_스푼_봇_연동.sql`, `migrations/20261226000018_스푼_봇_방별_말투.sql`, `migrations/20261226000019_아르카나_봇_내담자_허용.sql` | 셋 다 실제 적용 완료(19는 내담자 포함 전체 회원 허용) |
| 검증 스크립트 | `테스트_스푼_봇_연동_엔드포인트.py` | 65개 점검(전부 통과). 임시 사용자는 스스로 정리함 |

## 2. 프런트에 붙일 때 (index.html)

supabase-js 클라이언트(`supabaseClient`)가 로그인 세션을 갖고 있다고 가정.

### 2-1. 스푼 연동 시작 — `상담사 설정 · 정산` 안 버튼

```js
const { data, error } = await supabaseClient.rpc('arcana_spoon_oauth_start');
if (!error && data && data.ok) {
  location.href = data.authorize_url;   // 스푼 동의 화면으로 이동
} else {
  alert(data?.message || '스푼 연동을 시작하지 못했어요.');
}
```

`data.authorize_url` 은 아래 주소를 서버가 정확히 만들어 준다(직접 만들 필요 없음):

```
https://developers.spooncast.net/kr/oauth/authorize
  ?response_type=code
  &client_id=f4e49a5a-9ea7-4f4a-bb59-42d30f44fa80
  &redirect_uri=https%3A%2F%2Fbjtbsvzwlaycudlhtmmx.supabase.co%2Ffunctions%2Fv1%2Fspoon-oauth-callback
  &scope=me.read%20live.read%20chat.send
  &state=<64자 hex · DB에 sha256 해시만 1회용 10분 저장>
```

- `redirect_uri` 는 스푼 개발자 센터에 등록한 값과 글자 하나까지 같아야 한다(이미 등록된 값 그대로).
- `reason`: `not_authenticated`(로그인 필요) / `member_only`(아르카나 라이브 정식 회원이 아님 — 익명 세션·프로필 없음) / `not_connected`(말투 저장 시 연동 필요).
- 2026-12-26부터 **정식 회원(client 내담자 포함) 누구나** 호출할 수 있다. (예전 `counselor_only` 사유는 `member_only` 로 바뀜)

### 2-2. 콜백 뒤 돌아오는 주소 (index.html 이 읽을 쿼리)

| 결과 | 주소 |
|---|---|
| 성공 | `https://ddakdagury80-crypto.github.io/arcana-live/?spoon=connected` |
| 실패 | `...?spoon=error&spoon_code=<코드>&spoon_msg=<한국어 안내>` |

`spoon_code`: `invalid_state` · `state_expired`(→ invalid_state 로 나옴) · `denied` · `invalid_scope` · `oauth_error` · `missing_code` · `invalid_code` · `forbidden` · `server_config` · `code_expired` · `token_failed` · `me_failed` · `save_failed` · `server_error`.
`spoon_msg` 를 그대로 토스트/알림에 띄우면 된다.

### 2-3. 연동 상태 확인

```js
const { data } = await supabaseClient.from('spoon_connection_status').select('*').maybeSingle();
// data: { user_id, spoon_user_id, status, scope, token_expires_at, connected_at, updated_at, last_used_at, last_error, bot_style } | null
// status: 'connected' | 'reauth_required' | 'revoked'
```

`spoon_connections`(토큰 표)는 클라이언트에서 직접 읽을 수 없다 — 반드시 이 뷰만 쓴다. 토큰 칸은 없다.

### 2-4. 방별 말투·인사 학습 저장 — `arcana_spoon_set_bot_style`

```js
const { data } = await supabaseClient.rpc('arcana_spoon_set_bot_style', {
  p_style: {
    tone: 'warm',                       // 'warm' | 'bright' | 'calm'
    greetings: ['안녕하세요 {nickname}님! 반가워요 :)'],  // 최대 12개 · 항목 200자
    likeReactions: ['하트 감사해요!'],                  // 최대 12개 · 200자
    thanksReactions: ['{nickname}님, 선물 정말 감사합니다!'],
    roomIntro: '편안한 타로 방송입니다.'                 // 방 소개 한 줄
  }
});
// → { ok:true, bot_style:{...정리된 결과...} }
```

- 보낸 칸만 바뀐다(안 보낸 칸은 유지). 빈 배열을 보내면 그 칸을 비운다.
- 서버가 공백·제어문자 정리, 빈 값·200자 초과·중복 제거, 12개 제한을 한다.
- 예시 문구 안 `{nickname}`(또는 `{nickname}님`)은 보낼 때 `닉네임`(님)으로 바뀐다. 닉네임이 없으면 자리를 비운다.
- 저장된 문구는 `spoon-bot-send` 가 **기본 문구보다 먼저** 사용한다(외부 AI 없음).

### 2-5. 봇 채팅 보내기 — `spoon-bot-send`

```js
const { data, error } = await supabaseClient.functions.invoke('spoon-bot-send', {
  body: { kind: 'welcome', nickname: '달빛' }   // 아래 표 참고
});
// data: { ok, code, message, kind, text, length, ... }
```

(직접 fetch 할 때는 `Authorization: Bearer <세션 access_token>`, `apikey: <공개 키>`, `Content-Type: application/json`)

#### kind 목록

**기본 모드 — 매너 좋은 범용 방송 매니저 (`아르카나 라이브` 자동 언급 없음)**
`includeArcana: true` 를 명시할 때만 뒤에 아르카나 라이브 안내 문장이 붙는다.

| kind | 본문 필드 | 기본 문구(tone=warm 기준) |
|---|---|---|
| `intro` | `{}` | 안녕하세요! 방장님 방송 진행을 도와드리는 매니저 봇입니다. 편하게 즐겨 주세요 :) + (저장된 `roomIntro`) |
| `welcome` | `{ nickname? }` | 어서 오세요! 편하게 방송 즐겨 주세요 :) (`nickname` 있으면 "○○님, " 앞에) · 저장된 `greetings` 우선 |
| `like_react` | `{ nickname? }` | 좋아요 감사합니다! 덕분에 방송 분위기가 더 따뜻해졌어요 :) · 저장된 `likeReactions` 우선 |
| `thanks_gift` | `{ nickname? }` | 선물 감사합니다! 큰 응원에 힘이 나요 :) · 저장된 `thanksReactions` 우선 |
| `break` | `{}` | 잠시 휴식 시간을 가질게요. 곧 다시 이어서 방송할게요. 조금만 기다려 주세요 :) |
| `closing` | `{}` | 오늘 방송 함께해 주셔서 감사합니다. 다음 방송에서 다시 만나요 :) |
| `custom` | `{ message }` | 방장님이 쓴 문구를 **그대로** 전송(아르카나 문구를 붙이지 않음) |

**아르카나 라이브(타로) 전용 — 방장이 타로 상담을 진행할 때만**

| kind | 본문 필드 | 문구 |
|---|---|---|
| `call_next` | `{ nickname, includeArcana? }` | `[아르카나 라이브] 다음 내담자: ○○님! 앱 '아르카나 라이브'의 '오늘의 내담자 줄'에서 순번을 확인해 주세요.` · `includeArcana:false` 면 서비스명 없이 호명만 |
| `queue_status` | `{ count? }` | `[아르카나 라이브] 지금 타로 대기 N명이에요. 앱 '아르카나 라이브' 로비의 '오늘의 내담자 줄'에서 방송 닉네임으로 신청해 주세요.` (0명이면 "대기 중인 분은 없어요" 문구) · `count` 생략 시 오늘(KST) `speaker_queue` 의 `waiting` 수 자동 집계 |
| `open` | `{}` | `[아르카나 라이브] 오늘 타로 상담 접수를 시작합니다. 앱 '아르카나 라이브' 로비의 '오늘의 내담자 줄'에서 방송 닉네임으로 신청해 주세요.` |

공통 선택 필드:
- `includeArcana: true` — 기본 모드 종류(intro/welcome/like_react/thanks_gift/break/closing)에 아르카나 라이브 안내 문장을 덧붙임 (기본 false)
- `dryRun: true` — 실제로 보내지 않고 `{ok:true, code:'dry_run', text, length, mentionsArcana}` 미리보기만 돌려줌(연동 없이도 됨)
- `variant: <정수>` — 저장된 예시가 여러 개일 때 그 순번으로 고정(미리보기·테스트용. 없으면 무작위)
- `kind` 없이 `message` 만 보내면 `custom` 으로 처리

#### 성공 응답 (HTTP 200)

```json
{ "ok": true, "code": "sent", "message": "방송 채팅으로 보냈습니다.", "kind": "welcome",
  "arcanaKind": false, "mentionsArcana": false, "text": "어서 오세요! ...", "length": 24,
  "live": { "liveId": 12345, "title": "방송 제목", "listenerCount": 12 } }
```

`queue_status` 는 `count` 도 포함. `dryRun` 은 `code:'dry_run'`, `live` 없음.

#### 실패 응답 (`{ ok:false, code, message }`, `message` 는 사용자에게 그대로 보여줄 한국어)

| HTTP | code | 뜻 / 할 일 |
|---|---|---|
| 401 | (게이트웨이 본문) | 로그인 세션 없음/만료 → 다시 로그인 |
| 403 | `forbidden_role` | 아르카나 라이브 정식 회원이 아님 (익명 세션·프로필 없음) |
| 400 | `bad_request` · `invalid_kind` · `invalid_message` · `message_too_long` · `invalid_nickname` · `invalid_count` | 요청 값 확인 (200자는 UTF-16 code unit 기준) |
| 409 | `not_connected` | 스푼 연동부터 하기 |
| 409 | `reauth_required` | 토큰 만료/갱신 실패 → 스푼 재연동 |
| 409 | `not_live` | 지금 스푼 방송 중이 아님 |
| 409 | `chat_frozen` | 방송 채팅이 얼려져 있음 |
| 409 | `bot_blocked` · `missing_scope` | 봇 차단/권한 부족 → 방장이 풀거나 재연동 |
| 429 | `rate_limited` | 잠시 뒤 재시도 (`Retry-After` 헤더 있을 수 있음) |
| 502 | `upstream_error` | 스푼 서버 일시 오류 → 잠시 뒤 재시도 |

## 3. 보안 메모

- `spoon_connections`(access/refresh 토큰) · `spoon_oauth_states`(state 해시)는 anon·authenticated 권한을 모두 회수해 **서버(service_role)만** 읽고 쓴다. 클라이언트는 `spoon_connection_status` 뷰로 본인 상태만 본다. (회원 개방 뒤에도 각 회원은 자기 `user_id` 행만 조회·수정한다.)
- OAuth state 는 32바이트 난수의 sha256 해시만 저장, 1회용, 10분 만료, 로그인한 정식 회원(client·counselor·admin)만 발급 → 콜백 CSRF 방지.
- 콜백은 Basic(client_id:client_secret) 로만 토큰 교환하고, `/v1/me` 로 DJ 식별자를 확인한다. 같은 DJ 가 다른 아르카나 계정에 이미 연결돼 있으면 옛 토큰을 폐기하고 새 연결로 합친다.
- 토큰·시크릿 값은 응답·로그·파일에 남기지 않는다(상태 코드·오류 코드만 로그).
- 스푼 용어 사용 주의: 문구에 "스푼 공식/제휴" 같은 표현을 쓰지 않는다. 서비스명은 `아르카나 라이브` 표기만 쓴다.
- 다시 배포할 때(관리 API):

```bash
curl -X POST "https://api.supabase.com/v1/projects/bjtbsvzwlaycudlhtmmx/functions/deploy?slug=spoon-bot-send" \
  -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN" \
  -F 'metadata={"entrypoint_path":"index.ts","verify_jwt":true};type=application/json' \
  -F 'file=@work/arcana-live/supabase/functions/spoon-bot-send/index.ts;filename=index.ts'

curl -X POST "https://api.supabase.com/v1/projects/bjtbsvzwlaycudlhtmmx/functions/deploy?slug=spoon-oauth-callback" \
  -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN" \
  -F 'metadata={"entrypoint_path":"index.ts","verify_jwt":false};type=application/json' \
  -F 'file=@work/arcana-live/supabase/functions/spoon-oauth-callback/index.ts;filename=index.ts'
```
