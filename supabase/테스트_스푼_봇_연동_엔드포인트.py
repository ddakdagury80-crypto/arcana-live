# ============================================================================
# 아르카나 라이브 · 스푼 봇 연동 엔드포인트 검증 스크립트 (2026-12-26)
#
# 확인하는 것
#   A. spoon-oauth-callback (공개 콜백) — 잘못된/만료/재사용 state 거부, error 리다이렉트,
#      코드 교환 실패 처리, 역할 검사(정식 회원 client·counselor·admin 허용 / 프로필 없음 거부)
#   B. RPC arcana_spoon_oauth_start — 권한(정식 회원 누구나)·authorize 주소 형식
#   C. spoon-bot-send — JWT 게이트웨이 차단, 프로필 없음 차단, 문구 종류별 기본/아르카나 모드·200자 검사,
#      미연동 안내, 가짜 토큰으로 401→갱신→재연동 필요 경로
#   D. RLS — anon/로그인 사용자가 spoon_connections(토큰 표)를 직접 못 읽음,
#      spoon_connection_status 는 본인 행만(토큰 칸 없음)
#   E. 뒤처리 — 임시 사용자(연쇄 삭제) 정리
#
# 실행: python3 테스트_스푼_봇_연동_엔드포인트.py
#   환경변수 SUPABASE_ACCESS_TOKEN 만 있으면 된다(관리 API로 서비스 롤 키를 읽어 쓰며 값은 출력하지 않는다).
#   이 스크립트는 임시 테스트 사용자 2명을 만들고 끝나면 지운다.
# ============================================================================

import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

REF = 'bjtbsvzwlaycudlhtmmx'
BASE = f'https://{REF}.supabase.co'
MGMT = 'https://api.supabase.com/v1'
ACCESS = os.environ['SUPABASE_ACCESS_TOKEN']
# 공개(publishable) 키 — index.html 에 들어 있는 공개 값
PUBLISHABLE = 'sb_publishable_gJ-ahT5BsPfJVFW7Ad9sNw_LQ_PKA5w'
FN_CALLBACK = f'{BASE}/functions/v1/spoon-oauth-callback'
FN_SEND = f'{BASE}/functions/v1/spoon-bot-send'
APP_URL = 'https://ddakdagury80-crypto.github.io/arcana-live/'

results = []
STATE = {'service_key': None, 'users': []}


def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:240]) if detail and not cond else ''))


def http(method, url, headers=None, body=None, follow=False):
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode('utf-8')
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req) as r:
            raw = r.read().decode('utf-8', 'replace')
            return r.status, dict(r.headers), raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        return e.code, dict(e.headers), raw


def mgmt(path, method='GET', body=None):
    st, _h, raw = http(method, MGMT + path, {
        'Authorization': 'Bearer ' + ACCESS,
        'Content-Type': 'application/json',
    }, body)
    return st, raw


def sql(query):
    st, raw = mgmt(f'/projects/{REF}/database/query', 'POST', {'query': query})
    if st not in (200, 201):
        raise RuntimeError(f'sql failed {st}: {raw[:400]}')
    return json.loads(raw) if raw.strip() else []


def supabase_auth(path, method='POST', body=None, bearer=None, apikey=PUBLISHABLE):
    headers = {'apikey': apikey, 'Content-Type': 'application/json'}
    if bearer:
        headers['Authorization'] = 'Bearer ' + bearer
    return http(method, BASE + path, headers, body)


def admin_headers():
    key = STATE['service_key']
    return {'apikey': key, 'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}


def create_user(label, role):
    # 관리 API로는 서비스 롤 키 원문을 읽을 수 없어서(해시만 반환), 익명 로그인으로 임시 세션을 받고
    # profiles 행을 SQL로 직접 만들어 상담사/내담자 역할을 붙인다.
    st, _h, raw = supabase_auth('/auth/v1/signup', 'POST', {})
    if st != 200:
        raise RuntimeError(f'anonymous signup failed {st}: {raw[:300]}')
    tok = json.loads(raw)
    uid = tok['user']['id']
    STATE['users'].append(uid)
    sql(f"begin; select set_config('arcana.internal_write','on', true); "
        f"insert into public.profiles (id, email, nickname, role, moon_coins) "
        f"values ('{uid}', 'spoon-test-{label}@example.com', '테스트{label}', '{role}', 120) "
        f"on conflict (id) do update set role = '{role}'; commit;")
    return {'id': uid, 'email': '', 'jwt': tok['access_token'], 'refresh': tok['refresh_token']}


def create_anon_only():
    """프로필 행이 없는 익명(자동) 세션 — 아르카나 라이브 정식 회원이 아니므로 계속 차단돼야 한다."""
    st, _h, raw = supabase_auth('/auth/v1/signup', 'POST', {})
    if st != 200:
        raise RuntimeError(f'anonymous signup failed {st}: {raw[:300]}')
    tok = json.loads(raw)
    uid = tok['user']['id']
    STATE['users'].append(uid)
    return {'id': uid, 'jwt': tok['access_token']}


def set_role(uid, role):
    sql(f"begin; select set_config('arcana.internal_write','on', true); "
        f"update public.profiles set role = '{role}' where id = '{uid}'; commit;")


def rpc_start(jwt=None):
    headers = {'apikey': PUBLISHABLE, 'Content-Type': 'application/json'}
    if jwt:
        headers['Authorization'] = 'Bearer ' + jwt
    st, _h, raw = http('POST', BASE + '/rest/v1/rpc/arcana_spoon_oauth_start', headers, {})
    try:
        body = json.loads(raw) if raw.strip() else None
    except Exception:
        body = raw
    return st, body


def call_send(jwt, payload, apikey=PUBLISHABLE, with_auth=True):
    headers = {'apikey': apikey, 'Content-Type': 'application/json'}
    if with_auth and jwt:
        headers['Authorization'] = 'Bearer ' + jwt
    st, _h, raw = http('POST', FN_SEND, headers, payload)
    try:
        body = json.loads(raw) if raw.strip() else None
    except Exception:
        body = raw
    return st, body


def location_params(headers):
    loc = headers.get('Location') or headers.get('location') or ''
    q = urllib.parse.urlparse(loc).query
    return loc, urllib.parse.parse_qs(q)


def main():
    # 서비스 롤 키가 필요한 부분이 없어졌다(관리 API는 해시만 돌려준다).
    st, raw = mgmt(f'/projects/{REF}/secrets')
    if st != 200:
        raise RuntimeError(f'secrets fetch failed {st}')
    secret_names = {s['name'] for s in json.loads(raw)}
    STATE['service_key'] = None
    check('관리 API: SPOON_CLIENT_ID / SPOON_CLIENT_SECRET 시크릿 등록됨',
          'SPOON_CLIENT_ID' in secret_names and 'SPOON_CLIENT_SECRET' in secret_names)

    st, raw = mgmt(f'/projects/{REF}/functions')
    fns = {f['slug']: f for f in json.loads(raw)} if st == 200 else {}
    cb, sd = fns.get('spoon-oauth-callback'), fns.get('spoon-bot-send')
    check('functions: spoon-oauth-callback ACTIVE · verify_jwt=false',
          cb and cb.get('status') == 'ACTIVE' and cb.get('verify_jwt') is False, cb and (cb.get('status'), cb.get('verify_jwt')))
    check('functions: spoon-bot-send ACTIVE · verify_jwt=true',
          sd and sd.get('status') == 'ACTIVE' and sd.get('verify_jwt') is True, sd and (sd.get('status'), sd.get('verify_jwt')))

    profiles_before = sql('select count(*)::int as n from public.profiles')[0]['n']
    counselor = create_user('counselor', 'counselor')
    client = create_user('client', 'client')
    other = create_user('other', 'counselor')
    no_profile = create_anon_only()   # 익명 세션 · profiles 행 없음
    print(f"임시 사용자 3명(+프로필 없는 익명 1명) 생성: counselor={counselor['id'][:8]}… client={client['id'][:8]}… other={other['id'][:8]}… anon={no_profile['id'][:8]}…")

    try:
        # ── B. OAuth 시작 RPC ──────────────────────────────────────────────
        st, body = rpc_start(None)
        check('RPC 익명(키만) 호출 거부', st in (401, 403), (st, str(body)[:120]))

        st, body = rpc_start(no_profile['jwt'])
        check('RPC 프로필 없는 익명 세션(회원 아님) → 거부 member_only',
              st == 200 and isinstance(body, dict) and body.get('ok') is False and body.get('reason') == 'member_only', (st, body))

        st, body = rpc_start(client['jwt'])
        client_ok = st == 200 and isinstance(body, dict) and body.get('ok') is True and str(body.get('authorize_url', '')).startswith('https://developers.spooncast.net/kr/oauth/authorize?')
        check('RPC 내담자(client) → authorize 주소 발급 (정식 회원 허용)',
              client_ok and len(body.get('state', '')) == 64, (st, str(body)[:200]))

        st, body = rpc_start(counselor['jwt'])
        ok_rpc = st == 200 and isinstance(body, dict) and body.get('ok') is True
        check('RPC 상담사(counselor) → authorize 주소 발급', ok_rpc, (st, str(body)[:200]))
        state = body.get('state', '') if ok_rpc else ''
        auth_url = body.get('authorize_url', '') if ok_rpc else ''
        expected_redirect_enc = urllib.parse.quote(FN_CALLBACK, safe='')
        check('authorize 주소 형식 (kr/oauth/authorize · response_type=code · client_id · redirect_uri · scope 3개 · state)',
              ok_rpc and auth_url.startswith('https://developers.spooncast.net/kr/oauth/authorize?')
              and 'response_type=code' in auth_url
              and 'client_id=f4e49a5a-9ea7-4f4a-bb59-42d30f44fa80' in auth_url
              and ('redirect_uri=' + expected_redirect_enc) in auth_url
              and 'scope=me.read%20live.read%20chat.send' in auth_url
              and ('state=' + state) in auth_url and len(state) == 64,
              auth_url[:220])

        # ── A. 콜백 ─────────────────────────────────────────────────────────
        st, h, _r = http('GET', FN_CALLBACK)
        loc, qp = location_params(h)
        check('콜백 파라미터 없음 → 302 리다이렉트 + invalid_state (500 아님)',
              st == 302 and loc.startswith(APP_URL) and qp.get('spoon') == ['error'] and qp.get('spoon_code') == ['invalid_state'], (st, loc))

        st, h, _r = http('GET', FN_CALLBACK + '?state=' + 'a' * 64 + '&code=abc')
        loc, qp = location_params(h)
        check('콜백 위조 state → invalid_state', st == 302 and qp.get('spoon_code') == ['invalid_state'], (st, loc))

        # 1회용 state 소비 + error=access_denied 리다이렉트
        st, h, _r = http('GET', FN_CALLBACK + '?state=' + state + '&error=access_denied')
        loc, qp = location_params(h)
        check('콜백 state 유효 + error=access_denied → 거절 안내 리다이렉트', st == 302 and qp.get('spoon_code') == ['denied'], (st, loc))

        st, h, _r = http('GET', FN_CALLBACK + '?state=' + state + '&code=abc')
        loc, qp = location_params(h)
        check('콜백 같은 state 재사용 → invalid_state (1회용)', st == 302 and qp.get('spoon_code') == ['invalid_state'], (st, loc))

        # 만료된 state
        expired_state = uuid.uuid4().hex + uuid.uuid4().hex
        hsh = hashlib.sha256(expired_state.encode('utf-8')).hexdigest()
        sql(f"insert into public.spoon_oauth_states (state_hash, user_id, expires_at) "
            f"values ('{hsh}', '{counselor['id']}', now() - interval '1 minute')")
        st, h, _r = http('GET', FN_CALLBACK + '?state=' + expired_state + '&code=abc')
        loc, qp = location_params(h)
        check('콜백 만료된 state → invalid_state', st == 302 and qp.get('spoon_code') == ['invalid_state'], (st, loc))

        # 역할 검사 1: 내담자(client)도 정식 회원이라 허용 → 가짜 인가 코드가 스푼 토큰 교환까지 간다(code_expired)
        st, body = rpc_start(client['jwt'])
        state2 = body.get('state', '') if isinstance(body, dict) else ''
        st, h, _r = http('GET', FN_CALLBACK + '?state=' + state2 + '&code=fake_code_' + uuid.uuid4().hex)
        loc, qp = location_params(h)
        check('콜백: 내담자(client) 역할 허용 → forbidden 이 아니라 토큰 교환까지 감(code_expired)',
              st == 302 and qp.get('spoon_code') == ['code_expired'], (st, loc))

        # 역할 검사 2: 프로필이 없는 익명 세션 → forbidden (state 는 DB에 직접 넣어 검사)
        nf_state = uuid.uuid4().hex + uuid.uuid4().hex
        nf_hash = hashlib.sha256(nf_state.encode('utf-8')).hexdigest()
        sql(f"insert into public.spoon_oauth_states (state_hash, user_id, expires_at) "
            f"values ('{nf_hash}', '{no_profile['id']}', now() + interval '10 minutes')")
        st, h, _r = http('GET', FN_CALLBACK + '?state=' + nf_state + '&code=abc')
        loc, qp = location_params(h)
        check('콜백: 프로필 없는 익명 세션(회원 아님) → forbidden', st == 302 and qp.get('spoon_code') == ['forbidden'], (st, loc))

        # 실제 스푼 토큰 교환 경로: 가짜 code → 스푼이 invalid_grant → code_expired
        st, body = rpc_start(counselor['jwt'])
        state3 = body.get('state', '') if isinstance(body, dict) else ''
        st, h, _r = http('GET', FN_CALLBACK + '?state=' + state3 + '&code=fake_code_' + uuid.uuid4().hex)
        loc, qp = location_params(h)
        check('콜백: 가짜 인가 코드 → 스푼 토큰 교환 거부(invalid_grant) → code_expired',
              st == 302 and qp.get('spoon_code') == ['code_expired'], (st, loc))

        st, _h, _r = http('POST', FN_CALLBACK)
        check('콜백 POST → 405', st == 405, st)

        # ── C. spoon-bot-send ───────────────────────────────────────────────
        st, body = call_send(None, {'kind': 'welcome'}, with_auth=False)
        check('전송: JWT 없음 → 401 (게이트웨이 차단)', st == 401, (st, str(body)[:100]))

        # 게이트웨이가 프로젝트 공개 키를 Authorization 에 넣은 요청을 어떻게 다루는지 확인
        st, body = call_send(PUBLISHABLE, {'kind': 'welcome'}, with_auth=True)
        check('전송: 공개 키를 JWT 자리에 넣음 → 게이트웨이 차단 또는 401 not_authenticated', st == 401, (st, str(body)[:100]))

        # 프로필이 없는 익명 세션 → 403 forbidden_role
        st_anon, _h, raw_anon = supabase_auth('/auth/v1/signup', 'POST', {})
        anon_tok = json.loads(raw_anon)
        STATE['users'].append(anon_tok['user']['id'])
        st, body = call_send(anon_tok['access_token'], {'kind': 'welcome'})
        check('전송: 프로필 없는 익명 세션 → 403 forbidden_role', st == 403 and isinstance(body, dict) and body.get('code') == 'forbidden_role', (st, body))

        st, body = call_send(client['jwt'], {'kind': 'welcome', 'dryRun': True})
        check('전송: 내담자(client) dryRun → 200 dry_run (정식 회원 허용)',
              st == 200 and isinstance(body, dict) and body.get('ok') is True and body.get('code') == 'dry_run', (st, body))

        st, body = call_send(client['jwt'], {'kind': 'welcome'})
        check('전송: 내담자(client) 연동 전 → 409 not_connected (역할은 허용, 연결만 없음)',
              st == 409 and isinstance(body, dict) and body.get('code') == 'not_connected', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'nope'})
        check('전송: 알 수 없는 kind → 400 invalid_kind', st == 400 and body.get('code') == 'invalid_kind', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'custom', 'message': '   '})
        check('전송: 빈 custom → 400 invalid_message', st == 400 and body.get('code') == 'invalid_message', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'custom', 'message': '가' * 201})
        check('전송: 201자 custom → 400 message_too_long', st == 400 and body.get('code') == 'message_too_long', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'custom', 'message': '😀' * 100, 'dryRun': True})
        check('전송: 이모지 100개(UTF-16 200자) custom dryRun 통과', st == 200 and body.get('code') == 'dry_run' and body.get('length') == 200, (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'custom', 'message': '😀' * 101})
        check('전송: 이모지 101개(UTF-16 202자) → 400 message_too_long', st == 400 and body.get('code') == 'message_too_long', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'call_next'})
        check('전송: call_next 닉네임 없음 → 400 invalid_nickname', st == 400 and body.get('code') == 'invalid_nickname', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'queue_status', 'count': -1})
        check('전송: queue_status count=-1 → 400 invalid_count', st == 400 and body.get('code') == 'invalid_count', (st, body))

        # dryRun 문구 검사 — 기본 모드는 아르카나 라이브를 언급하지 않는다
        previews = {}
        for kind, extra in [
            ('intro', {}), ('intro', {'includeArcana': True}),
            ('welcome', {}), ('welcome', {'nickname': '달빛'}),
            ('like_react', {}), ('thanks_gift', {}), ('thanks_gift', {'nickname': '별'}),
            ('break', {}), ('closing', {}),
            ('welcome', {'includeArcana': True}), ('like_react', {'includeArcana': True}),
            ('thanks_gift', {'includeArcana': True, 'nickname': '별'}),
            ('break', {'includeArcana': True}), ('closing', {'includeArcana': True}),
            ('call_next', {'nickname': '달빛리더'}),
            ('call_next', {'nickname': '달빛리더', 'includeArcana': False}),
            ('queue_status', {'count': 3}), ('queue_status', {'count': 0}),
            ('queue_status', {}),
            ('open', {}),
            ('custom', {'message': '오늘도 즐거운 방송 되세요!'}),
        ]:
            st, body = call_send(counselor['jwt'], {'kind': kind, 'dryRun': True, **extra})
            if st == 200 and isinstance(body, dict) and body.get('code') == 'dry_run':
                previews[(kind, json.dumps(extra, ensure_ascii=False, sort_keys=True))] = body
            else:
                previews[(kind, json.dumps(extra, ensure_ascii=False, sort_keys=True))] = None

        def pv(kind, extra):
            return previews.get((kind, json.dumps(extra, ensure_ascii=False, sort_keys=True))) or {}

        generic = [('intro', {}), ('welcome', {}), ('welcome', {'nickname': '달빛'}), ('like_react', {}),
                   ('thanks_gift', {}), ('thanks_gift', {'nickname': '별'}), ('break', {}), ('closing', {})]
        check('기본 모드 6종(intro/welcome/like_react/thanks_gift/break/closing): 아르카나 라이브 언급 없음 · 200자 이내',
              all(pv(k, e).get('text') and '아르카나 라이브' not in pv(k, e)['text'] and '스푼' not in pv(k, e)['text']
                  and len(pv(k, e)['text']) <= 200 and pv(k, e).get('mentionsArcana') is False for k, e in generic),
              [(k, pv(k, e).get('text')) for k, e in generic])

        inc = [('intro', {'includeArcana': True}), ('welcome', {'includeArcana': True}), ('like_react', {'includeArcana': True}),
               ('thanks_gift', {'includeArcana': True, 'nickname': '별'}), ('break', {'includeArcana': True}),
               ('closing', {'includeArcana': True})]
        check('includeArcana:true 6종: 아르카나 라이브 안내 포함 · 200자 이내',
              all(pv(k, e).get('text') and '아르카나 라이브' in pv(k, e)['text'] and len(pv(k, e)['text']) <= 200
                  and pv(k, e).get('mentionsArcana') is True for k, e in inc),
              [(k, pv(k, e).get('text')) for k, e in inc])

        check('welcome 닉네임 반영', '달빛님' in (pv('welcome', {'nickname': '달빛'}).get('text') or ''), pv('welcome', {'nickname': '달빛'}).get('text'))
        check('thanks_gift 닉네임 반영', '별님, ' in (pv('thanks_gift', {'nickname': '별'}).get('text') or ''), pv('thanks_gift', {'nickname': '별'}).get('text'))
        check('call_next: 닉네임 + 아르카나 라이브 안내 포함',
              '달빛리더님' in (pv('call_next', {'nickname': '달빛리더'}).get('text') or '')
              and '아르카나 라이브' in (pv('call_next', {'nickname': '달빛리더'}).get('text') or ''),
              pv('call_next', {'nickname': '달빛리더'}).get('text'))
        check('call_next includeArcana:false → 서비스명 없이 호명만',
              '달빛리더님' in (pv('call_next', {'nickname': '달빛리더', 'includeArcana': False}).get('text') or '')
              and '아르카나 라이브' not in (pv('call_next', {'nickname': '달빛리더', 'includeArcana': False}).get('text') or ''),
              pv('call_next', {'nickname': '달빛리더', 'includeArcana': False}).get('text'))
        check('queue_status count=3 → "대기 3명" + 아르카나 라이브',
              '대기 3명' in (pv('queue_status', {'count': 3}).get('text') or '') and '아르카나 라이브' in (pv('queue_status', {'count': 3}).get('text') or ''),
              pv('queue_status', {'count': 3}).get('text'))
        check('queue_status count=0 → 대기 중인 분 없음 문구',
              '대기 중인 분은 없어요' in (pv('queue_status', {'count': 0}).get('text') or ''),
              pv('queue_status', {'count': 0}).get('text'))
        today_kst = (datetime.now(timezone.utc) + timedelta(hours=9)).strftime('%Y-%m-%d')
        waiting_now = sql(f"select count(*)::int as n from public.speaker_queue where session_key = '{today_kst}' and status = 'waiting'")[0]['n']
        auto = pv('queue_status', {})
        check(f'queue_status count 자동 집계 = 오늘(KST {today_kst}) waiting {waiting_now}명',
              auto.get('count') == waiting_now and (f'대기 {waiting_now}명' in auto.get('text', '') if waiting_now > 0 else '대기 중인 분은 없어요' in auto.get('text', '')),
              (auto.get('count'), auto.get('text')))
        check('open: 아르카나 라이브 포함 · 200자 이내',
              '아르카나 라이브' in (pv('open', {}).get('text') or '') and len(pv('open', {}).get('text') or '') <= 200, pv('open', {}).get('text'))
        check('custom: 입력 문구 그대로(아르카나 문구 자동으로 붙이지 않음)',
              pv('custom', {'message': '오늘도 즐거운 방송 되세요!'}).get('text') == '오늘도 즐거운 방송 되세요!'
              and pv('custom', {'message': '오늘도 즐거운 방송 되세요!'}).get('mentionsArcana') is False,
              pv('custom', {'message': '오늘도 즐거운 방송 되세요!'}))
        check('intro: 매니저 봇 자기소개 문구 · 기본은 아르카나 미언급',
              '매니저 봇' in (pv('intro', {}).get('text') or '') and '아르카나 라이브' not in (pv('intro', {}).get('text') or ''),
              pv('intro', {}).get('text'))

        # 미연동 상태에서 전송 시도
        st, body = call_send(counselor['jwt'], {'kind': 'welcome'})
        check('전송: 미연동 상태 → 409 not_connected', st == 409 and isinstance(body, dict) and body.get('code') == 'not_connected', (st, body))

        # 가짜 연동 행을 하나 넣어 둔다(뒤에서 401→갱신→재연동 필요 경로를 시험한다)
        fake_access = 'at_fake_' + uuid.uuid4().hex
        fake_refresh = 'rt_fake_' + uuid.uuid4().hex
        exp = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        sql(f"insert into public.spoon_connections (user_id, spoon_user_id, access_token, refresh_token, scope, token_expires_at, status) "
            f"values ('{counselor['id']}', 'spoon-dj-test-{uuid.uuid4().hex[:8]}', '{fake_access}', '{fake_refresh}', "
            f"'me.read live.read chat.send', '{exp}', 'connected')")

        # 방별 말투·인사 학습(bot_style) RPC + 문구 우선 반영
        def rpc_style(payload, jwt=None):
            headers = {'apikey': PUBLISHABLE, 'Content-Type': 'application/json'}
            if jwt:
                headers['Authorization'] = 'Bearer ' + jwt
            st, _h, raw = http('POST', BASE + '/rest/v1/rpc/arcana_spoon_set_bot_style', headers, payload)
            try:
                b = json.loads(raw) if raw.strip() else None
            except Exception:
                b = raw
            return st, b

        st, body = rpc_style({'p_style': {'tone': 'warm'}}, None)
        check('말투저장: anon 호출 거부', st in (401, 403), (st, str(body)[:120]))

        st, body = rpc_style({'p_style': {'tone': 'warm'}}, no_profile['jwt'])
        check('말투저장: 프로필 없는 익명 세션 → member_only', st == 200 and isinstance(body, dict) and body.get('reason') == 'member_only', (st, body))

        st, body = rpc_style({'p_style': {'tone': 'warm'}}, client['jwt'])
        check('말투저장: 내담자(client) 연동 전 → 역할은 허용, not_connected',
              st == 200 and isinstance(body, dict) and body.get('ok') is False and body.get('reason') == 'not_connected', (st, body))

        messy = {
            'p_style': {
                'tone': 'bright',
                'greetings': ['  안녕하세요 {nickname}님! 반가워요 :)\n', '   ', '가' * 201,
                             '안녕하세요 {nickname}님! 반가워요 :)', 123, '오늘도 좋은 방송 되세요!'],
                'likeReactions': ['하트 감사해요 {nickname}님!'],
                'thanksReactions': ['{nickname}님, 선물 정말 감사합니다!'],
                'roomIntro': '  편안한   타로 방송입니다. ',
            }
        }
        st, body = rpc_style(messy, counselor['jwt'])
        bs = (body or {}).get('bot_style') if isinstance(body, dict) else None
        check('말투저장: 상담사 본인 → tone/예시 정리(빈값·201자·중복·숫자 제거, 공백 정리)',
              st == 200 and isinstance(body, dict) and body.get('ok') is True and isinstance(bs, dict)
              and bs.get('tone') == 'bright'
              and bs.get('greetings') == ['안녕하세요 {nickname}님! 반가워요 :)', '오늘도 좋은 방송 되세요!']
              and bs.get('likeReactions') == ['하트 감사해요 {nickname}님!']
              and bs.get('thanksReactions') == ['{nickname}님, 선물 정말 감사합니다!']
              and bs.get('roomIntro') == '편안한 타로 방송입니다.', (st, bs))

        st, body = rpc_style({'p_style': {'tone': 'loud'}}, counselor['jwt'])
        bs2 = (body or {}).get('bot_style') if isinstance(body, dict) else None
        check('말투저장: 허용되지 않은 tone 은 무시하고 기존 값 유지', st == 200 and bs2 and bs2.get('tone') == 'bright', (st, bs2))

        # 내담자(client) 본인 연동 행을 넣어, 내담자가 자기 말투를 저장하고 자기 상태만 보는지 확인한다
        client_fake_access = 'at_fake_client_' + uuid.uuid4().hex
        sql(f"insert into public.spoon_connections (user_id, spoon_user_id, access_token, refresh_token, scope, token_expires_at, status) "
            f"values ('{client['id']}', 'spoon-dj-client-{uuid.uuid4().hex[:8]}', '{client_fake_access}', 'rt_fake_client_{uuid.uuid4().hex}', "
            f"'me.read live.read chat.send', '{exp}', 'connected')")

        st, body = rpc_style({'p_style': {'tone': 'calm', 'greetings': ['{nickname}님 반가워요!']}}, client['jwt'])
        bsc = (body or {}).get('bot_style') if isinstance(body, dict) else None
        check('말투저장: 내담자(client) 본인 연동 행 → 정상 저장(calm·인사 예시)',
              st == 200 and isinstance(body, dict) and body.get('ok') is True and isinstance(bsc, dict)
              and bsc.get('tone') == 'calm' and bsc.get('greetings') == ['{nickname}님 반가워요!'], (st, body))

        # 내담자도 자기 bot_style 로 welcome 문구가 만들어진다 (dryRun)
        st, body = call_send(client['jwt'], {'kind': 'welcome', 'nickname': '달빛', 'variant': 0, 'dryRun': True})
        check('내담자 연동 반영: welcome → 내담자가 저장한 인사 예시[0] + {nickname} 치환',
              st == 200 and isinstance(body, dict) and body.get('text') == '달빛님 반가워요!', (st, body))
        st, body = call_send(client['jwt'], {'kind': 'like_react'})
        check('전송: 내담자 가짜 토큰 → 스푼 401 → 갱신 실패 → 409 reauth_required (본인 연동으로 진행)',
              st == 409 and isinstance(body, dict) and body.get('code') == 'reauth_required', (st, body))

        st, body = call_send(counselor['jwt'], {'kind': 'welcome', 'nickname': '달빛', 'variant': 0, 'dryRun': True})
        check('말투저장 반영: welcome → 저장한 인사 예시[0] + {nickname} 치환(아르카나 미언급)',
              st == 200 and body.get('text') == '안녕하세요 달빛님! 반가워요 :)', (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'welcome', 'variant': 1, 'dryRun': True})
        check('말투저장 반영: welcome 예시[1] + {nickname} 없을 때 자리 정리',
              st == 200 and body.get('text') == '오늘도 좋은 방송 되세요!', (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'like_react', 'nickname': '달빛', 'variant': 0, 'dryRun': True})
        check('말투저장 반영: like_react → 저장한 리액션 예시 + {nickname} 치환',
              st == 200 and body.get('text') == '하트 감사해요 달빛님!', (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'like_react', 'variant': 0, 'dryRun': True})
        check('말투저장 반영: like_react 닉네임 없을 때 문장부호 정리',
              st == 200 and body.get('text') == '하트 감사해요!', (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'thanks_gift', 'nickname': '별', 'variant': 0, 'dryRun': True})
        check('말투저장 반영: thanks_gift → 저장한 응원 감사 예시 + {nickname} 치환',
              st == 200 and body.get('text') == '별님, 선물 정말 감사합니다!', (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'intro', 'dryRun': True})
        check('말투저장 반영: intro → bright 말투 자기소개 + roomIntro(아르카나 미언급, 200자 이내)',
              st == 200 and '매니저 봇' in body.get('text', '') and '편안한 타로 방송입니다.' in body.get('text', '')
              and '아르카나 라이브' not in body.get('text', '') and len(body.get('text', '')) <= 200, (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'intro', 'includeArcana': True, 'dryRun': True})
        check('말투저장 반영: intro includeArcana:true → 아르카나 라이브 안내 포함',
              st == 200 and '아르카나 라이브' in body.get('text', ''), (st, body))
        st, body = call_send(counselor['jwt'], {'kind': 'welcome', 'nickname': '달빛', 'variant': 0, 'includeArcana': True, 'dryRun': True})
        check('말투저장 반영: 저장 문구 + includeArcana:true → 예시 문구 뒤에만 아르카나 안내',
              st == 200 and body.get('text', '').startswith('안녕하세요 달빛님! 반가워요 :) 타로 상담은 앱 \'아르카나 라이브\''), (st, body))

        # 상태 보기(spoon_connection_status)에 bot_style 칸이 보이고 토큰은 여전히 없다
        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + counselor['jwt']})
        rows_v = json.loads(raw) if st == 200 else []
        check('상태 보기: bot_style 포함 · 토큰 칸 없음',
              st == 200 and len(rows_v) == 1 and isinstance(rows_v[0].get('bot_style'), dict)
              and rows_v[0]['bot_style'].get('tone') == 'bright'
              and 'access_token' not in rows_v[0] and 'refresh_token' not in rows_v[0], (st, rows_v[:1]))

        st, body = call_send(counselor['jwt'], {'kind': 'like_react'})
        check('전송: 가짜 토큰 → 스푼 401 → 갱신 실패 → 409 reauth_required',
              st == 409 and isinstance(body, dict) and body.get('code') == 'reauth_required', (st, body))
        row = sql(f"select status, last_error from public.spoon_connections where user_id = '{counselor['id']}'")
        check('전송: 갱신 실패 뒤 DB 상태 reauth_required + 안내 문구 기록',
              row and row[0]['status'] == 'reauth_required' and row[0]['last_error'], row)

        st, body = call_send(counselor['jwt'], {'kind': 'like_react'})
        check('전송: reauth_required 상태 재호출 → 즉시 409 reauth_required', st == 409 and body.get('code') == 'reauth_required', (st, body))

        # 만료 5분 전 자동 갱신 경로
        near = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
        sql(f"update public.spoon_connections set status='connected', token_expires_at='{near}', refresh_token='rt_fake2_{uuid.uuid4().hex}' where user_id='{counselor['id']}'")
        st, body = call_send(counselor['jwt'], {'kind': 'like_react'})
        row = sql(f"select status from public.spoon_connections where user_id = '{counselor['id']}'")
        check('전송: 만료 임박 → 자동 갱신 시도 → 실패 시 reauth_required',
              st == 409 and body.get('code') == 'reauth_required' and row[0]['status'] == 'reauth_required', (st, body, row))

        # ── D. RLS ─────────────────────────────────────────────────────────
        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connections?select=*', {'apikey': PUBLISHABLE})
        check('RLS: anon → spoon_connections 읽기 거부', st in (401, 403), (st, raw[:120]))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connections?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + counselor['jwt']})
        check('RLS: 로그인 상담사 본인 JWT 로도 spoon_connections(토큰) 직접 읽기 거부', st in (401, 403), (st, raw[:120]))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connections?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + other['jwt']})
        check('RLS: 다른 상담사 JWT 로도 spoon_connections 직접 읽기 거부', st in (401, 403), (st, raw[:120]))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE})
        check('RLS: anon → spoon_connection_status 읽기 거부', st in (401, 403), (st, raw[:120]))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + counselor['jwt']})
        rows = json.loads(raw) if st == 200 else []
        check('RLS: 상담사 A → 상태 보기에서 본인 1행만, 토큰 칸 없음',
              st == 200 and len(rows) == 1 and rows[0].get('user_id') == counselor['id']
              and 'access_token' not in rows[0] and 'refresh_token' not in rows[0], (st, rows))

        # 다른 상담사(other)에게도 가짜 연동 행을 넣어 A 가 B 의 행을 못 보는지 확인
        sql(f"insert into public.spoon_connections (user_id, spoon_user_id, access_token, refresh_token, scope, token_expires_at, status) "
            f"values ('{other['id']}', 'spoon-dj-test-{uuid.uuid4().hex[:8]}', 'at_fake_{uuid.uuid4().hex}', 'rt_fake_{uuid.uuid4().hex}', "
            f"'me.read live.read chat.send', '{exp}', 'connected')")
        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + counselor['jwt']})
        rows = json.loads(raw) if st == 200 else []
        check('RLS: 상담사 A 상태 보기에 다른 상담사 B 의 연동 행이 보이지 않음', st == 200 and len(rows) == 1 and rows[0].get('user_id') == counselor['id'], (st, rows))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + other['jwt']})
        rows = json.loads(raw) if st == 200 else []
        check('RLS: 상담사 B → 자기 연동 행 1개만 보임(다중 DJ 별도 연결)',
              st == 200 and len(rows) == 1 and rows[0].get('user_id') == other['id'], (st, rows))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + client['jwt']})
        rows = json.loads(raw) if st == 200 else []
        check('RLS: 내담자 → 상태 보기에서 본인 1행만 보이고 토큰 칸이 없다',
              st == 200 and len(rows) == 1 and rows[0].get('user_id') == client['id']
              and 'access_token' not in rows[0] and 'refresh_token' not in rows[0], (st, rows))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_connection_status?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + no_profile['jwt']})
        rows = json.loads(raw) if st == 200 else None
        check('RLS: 프로필 없는 익명 세션 → 상태 보기 0행(아무 행도 보이지 않음)',
              st == 200 and rows == [], (st, rows))

        st, _h, raw = http('GET', BASE + '/rest/v1/spoon_oauth_states?select=*', {'apikey': PUBLISHABLE, 'Authorization': 'Bearer ' + counselor['jwt']})
        check('RLS: spoon_oauth_states(해시 표) 클라이언트 읽기 거부', st in (401, 403), (st, raw[:120]))

        # ── 미리보기 문구 출력(보고서용) ───────────────────────────────────
        print('\n=== 미리보기 문구 ===')
        for (kind, ex), b in previews.items():
            if b:
                print(f"[{kind} {ex}] ({b.get('length')}자, mentionsArcana={b.get('mentionsArcana')}) {b.get('text')}")
    finally:
        # ── E. 뒤처리 ────────────────────────────────────────────────────────
        ids = ','.join(f"'{u}'" for u in STATE['users'])
        if ids:
            try:
                sql(f"delete from public.spoon_connections where user_id in ({ids}); "
                    f"delete from public.spoon_oauth_states where user_id in ({ids}); "
                    f"delete from public.profiles where id in ({ids}); "
                    f"delete from auth.users where id in ({ids}); ")
            except Exception as e:
                print('cleanup sql error', e)
        left_u = sql(f"select count(*)::int as n from public.profiles where id in ({ids})")[0]['n'] if ids else 0
        left_c = sql(f"select count(*)::int as n from public.spoon_connections where user_id in ({ids})")[0]['n'] if ids else 0
        left_s = sql(f"select count(*)::int as n from public.spoon_oauth_states where user_id in ({ids})")[0]['n'] if ids else 0
        left_a = sql(f"select count(*)::int as n from auth.users where id in ({ids})")[0]['n'] if ids else 0
        check('뒤처리: 임시 사용자·프로필·연동 행·state 모두 삭제됨', left_u == 0 and left_c == 0 and left_s == 0 and left_a == 0, (left_u, left_c, left_s, left_a))
        profiles_after = sql('select count(*)::int as n from public.profiles')[0]['n']
        check('뒤처리: 기존 profiles 행 수 유지 (테스트 전 = 테스트 후)', profiles_after == profiles_before, (profiles_before, profiles_after))

    ok = sum(1 for _n, c, _d in results if c)
    bad = [n for n, c, _d in results if not c]
    print(f'\n총 {len(results)}개 점검 · 통과 {ok} · 실패 {len(bad)}')
    if bad:
        print('실패 목록:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
