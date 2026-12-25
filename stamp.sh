#!/bin/sh
# 커밋 직전에 실행: index.html 머리말의 빌드 토큰만 현재 시각으로 바꿔
# 폰이 새 화면을 자동으로 받게 함. (본문의 다른 문자열은 건드리지 않음)
set -e
cd "$(dirname "$0")"
TOKEN=$(date +%Y%m%d%H%M%S)
python3 - "$TOKEN" <<'EOF'
import re, sys
token = sys.argv[1]
p = 'index.html'
lines = open(p, encoding='utf-8').read().split('\n')
done = False
for i in range(min(15, len(lines))):
    if 'arcana-build' in lines[i]:
        lines[i] = re.sub(r'(name="arcana-build" content=")[^"]*(")', r'\g<1>' + token + r'\g<2>', lines[i], count=1)
        done = True
        break
if not done:
    raise SystemExit('arcana-build meta not found')
open(p, 'w', encoding='utf-8').write('\n'.join(lines))
# 앱의 자동 업데이트 확인(checkForUpdate)이 889KB HTML 대신 읽는 작은 빌드 번호 파일
open('build.txt', 'w', encoding='utf-8').write(token + '\n')
print('build token ->', token)
EOF
# 루나봇 전용 페이지(lunabot/index.html)가 있으면 빌드 번호를 같이 맞춘다.
if [ -f lunabot/index.html ]; then
  python3 - "$TOKEN" <<'EOF2'
import re, sys
token = sys.argv[1]
p = 'lunabot/index.html'
lines = open(p, encoding='utf-8').read().split('\n')
for i in range(min(15, len(lines))):
    if 'arcana-build' in lines[i]:
        lines[i] = re.sub(r'(name="arcana-build" content=")[^"]*(")', r'\g<1>' + token + r'\g<2>', lines[i], count=1)
        open(p, 'w', encoding='utf-8').write('\n'.join(lines))
        break
EOF2
fi
