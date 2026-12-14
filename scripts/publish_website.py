"""Publish the reviewed assistant route, backing up and restoring on failure."""
from pathlib import Path
import subprocess
import shlex
import hashlib
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
WEB = ['ssh', '-i', r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa', '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', 'ubuntu@42.192.115.210']
def web(command, capture=False):
    return subprocess.run(WEB + [command], check=True, stdout=subprocess.PIPE if capture else None)

current = web('sudo -n cat /etc/nginx/sites-enabled/sravxpet.com', True).stdout.decode()
candidate = web('cat /home/ubuntu/sravx-assistant-release/sravxpet.com.candidate', True).stdout.decode()
anchor = '    location /api/ { return 403; }'
snippet = (ROOT / 'deploy' / 'nginx-assistant.conf').read_text(encoding='utf-8')
if current.count(anchor) != 1 or '/assistant/' in current or candidate != current.replace(anchor, snippet + '\n' + anchor):
    raise RuntimeError('Current configuration differs from reviewed baseline')
target = web('readlink -f /etc/nginx/sites-enabled/sravxpet.com', True).stdout.decode().strip()
if target != '/etc/nginx/sites-available/sravxpet.com':
    raise RuntimeError('Unexpected website configuration target')
web('curl -fsS --max-time 10 http://127.0.0.1:18000/readyz')
backup = '/home/ubuntu/sravx-assistant-release/sravxpet.com.before-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
web('sudo -n cp -a ' + shlex.quote(target) + ' ' + shlex.quote(backup))
try:
    web('sudo -n install -m 644 /home/ubuntu/sravx-assistant-release/sravxpet.com.candidate ' + shlex.quote(target))
    web('sudo -n nginx -t && sudo -n systemctl reload nginx')
    web('curl -fsS --max-time 15 --resolve sravxpet.com:443:127.0.0.1 https://sravxpet.com/assistant/ >/dev/null && curl -fsS --max-time 15 --resolve sravxpet.com:443:127.0.0.1 https://sravxpet.com/ >/dev/null && curl -fsS --max-time 15 --resolve sravxpet.com:443:127.0.0.1 https://sravxpet.com/api/v1/catalog/products >/dev/null')
except BaseException:
    web('sudo -n cp -a ' + shlex.quote(backup) + ' ' + shlex.quote(target) + ' && sudo -n nginx -t && sudo -n systemctl reload nginx')
    raise
print('PUBLISHED assistant route; backup=' + backup)
print('CONFIG_SHA256=' + hashlib.sha256(candidate.encode()).hexdigest())
