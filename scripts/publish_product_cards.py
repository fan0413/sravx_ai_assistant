"""Publish card-bearing streaming replies without changing catalog data or website builds."""
from pathlib import Path
from datetime import datetime, timezone
import subprocess,hashlib
ROOT=Path(__file__).resolve().parents[1]
SSH=['ssh','-i',str(ROOT/'sravx_ai.pem'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@43.142.31.116']
def run(command,data=None,capture=False):return subprocess.run(SSH+[command],input=data,check=True,stdout=subprocess.PIPE if capture else None)
files=['app/api/chat.py','app/product_cards.py','app/tools/search_products.py','app/prompts/recommendation_promt.py','app/web/chat.js','app/web/style.css','tests/test_release.py','tests/test_product_cards.py']
backup='/home/ubuntu/sravx-assistant/cards-backup-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
run('mkdir -p '+backup)
existing=[]
for file in files:
 result=run('test -f /home/ubuntu/sravx-assistant/'+file+' && echo EXISTS || true',capture=True)
 if result.stdout.strip():
  existing.append(file);run('cd /home/ubuntu/sravx-assistant && cp --parents '+file+' '+backup+'/')
try:
 for file in files:run('install -m 644 /dev/stdin /home/ubuntu/sravx-assistant/'+file,(ROOT/file).read_bytes())
 run('cd /home/ubuntu/sravx-assistant && set -a && . /home/ubuntu/.config/sravx/assistant.env && set +a && .venv/bin/python -m unittest discover -s tests -v')
 run('sudo -n systemctl restart sravx-assistant')
 run('for attempt in $(seq 1 20); do curl -fsS --max-time 2 http://10.0.0.16:8000/readyz 2>/dev/null && exit 0; sleep 1; done; exit 1')
 for file in files:
  actual=run('sha256sum /home/ubuntu/sravx-assistant/'+file,capture=True).stdout.decode().split()[0]
  assert actual==hashlib.sha256((ROOT/file).read_bytes()).hexdigest()
except BaseException:
 for file in existing:run('cp '+backup+'/'+file+' /home/ubuntu/sravx-assistant/'+file)
 run('sudo -n systemctl restart sravx-assistant')
 raise
print('PRODUCT_CARDS_PUBLISHED backup='+backup)
