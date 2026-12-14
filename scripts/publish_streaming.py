"""Deploy streaming API and chat UI with scoped backups and rollback."""
from pathlib import Path
from datetime import datetime, timezone
import subprocess

ROOT=Path(__file__).resolve().parents[1]
AGENT=['ssh','-i',str(ROOT/'sravx_ai.pem'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@43.142.31.116']
WEB=['ssh','-i',r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@42.192.115.210']
def run(conn,cmd,data=None,capture=False):
 return subprocess.run(conn+[cmd],input=data,check=True,stdout=subprocess.PIPE if capture else None)

stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
backup='/home/ubuntu/sravx-assistant/stream-backup-'+stamp
web_backup='/home/ubuntu/sravx-assistant-release/stream-nginx-'+stamp
files=['app/api/chat.py','app/web/index.html','app/web/chat.js','app/web/style.css','tests/test_release.py']
run(AGENT,'mkdir -p '+backup+' && cd /home/ubuntu/sravx-assistant && cp --parents '+' '.join(files)+' '+backup+'/')
current=run(WEB,'sudo -n cat /etc/nginx/sites-available/sravxpet.com',capture=True).stdout
if b'location = /api/chat/stream' in current or current.count(b'    location /api/ { return 403; }')!=1:
 raise RuntimeError('Unexpected current website config')
snippet=(ROOT/'deploy/nginx-assistant.conf').read_text().split('location = /api/chat/stream {')[1]
candidate=current.replace(b'    location /api/ { return 403; }',('location = /api/chat/stream {'+snippet+'\n    location /api/ { return 403; }').encode())
run(WEB,'sudo -n cp -a /etc/nginx/sites-available/sravxpet.com '+web_backup)
try:
 run(AGENT,'install -m 644 /dev/stdin /home/ubuntu/sravx-assistant/app/api/chat.py',(ROOT/'app/api/chat.py').read_bytes())
 run(AGENT,'sudo -n systemctl restart sravx-assistant')
 run(AGENT,'for attempt in $(seq 1 20); do curl -fsS --max-time 2 http://10.0.0.16:8000/readyz 2>/dev/null && exit 0; sleep 1; done; exit 1')
 run(WEB,'sudo -n install -m 644 /dev/stdin /etc/nginx/sites-available/sravxpet.com',candidate)
 run(WEB,'sudo -n nginx -t && sudo -n systemctl reload nginx')
 for file in files[1:]:
  run(AGENT,'install -m 644 /dev/stdin /home/ubuntu/sravx-assistant/'+file,(ROOT/file).read_bytes())
 run(AGENT,'cd /home/ubuntu/sravx-assistant && set -a && . /home/ubuntu/.config/sravx/assistant.env && set +a && .venv/bin/python -m unittest discover -s tests -v')
except BaseException:
 for file in files:
  run(AGENT,'cp '+backup+'/'+file+' /home/ubuntu/sravx-assistant/'+file)
 run(AGENT,'sudo -n systemctl restart sravx-assistant')
 run(WEB,'sudo -n cp -a '+web_backup+' /etc/nginx/sites-available/sravxpet.com && sudo -n nginx -t && sudo -n systemctl reload nginx')
 raise
print('STREAM_DEPLOYED backup='+backup+' nginx_backup='+web_backup)
