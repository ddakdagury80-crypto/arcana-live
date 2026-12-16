#!/bin/sh
# 커밋 직전에 실행: index.html의 빌드 토큰을 현재 시각으로 바꿔 새 화면을 폰이 자동으로 받게 함
set -e
cd "$(dirname "$0")"
TOKEN=$(date +%Y%m%d%H%M%S)
python3 - "$TOKEN" <<'EOF'
import re, sys
token = sys.argv[1]
p = 'index.html'
s = open(p, encoding='utf-8').read()
s2 = re.sub(r'name="arcana-build" content="[^"]*"', 'name="arcana-build" content="%s"' % token, s)
open(p, 'w', encoding='utf-8').write(s2)
print('build token ->', token)
EOF
