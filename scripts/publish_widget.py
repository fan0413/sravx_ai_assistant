"""Publish only the widget and embedded-chat assets; preserve the live website build."""
from pathlib import Path
from datetime import datetime, timezone
import subprocess, hashlib, shlex

ROOT=Path(__file__).resolve().parents[1]
WEB=['ssh','-i',r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@42.192.115.210']
AGENT=['ssh','-i',str(ROOT/'sravx_ai.pem'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@43.142.31.116']
def run(connection,cmd,data=None,capture=False):
 return subprocess.run(connection+[cmd],input=data,check=True,stdout=subprocess.PIPE if capture else None)

stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
base=run(WEB,'readlink -f /var/www/sravx-web',capture=True).stdout.decode().strip()
if not base.startswith('/var/www/sravx-web-releases/') or '..' in base: raise RuntimeError('Unexpected site directory')
current=run(WEB,'cat '+shlex.quote(base+'/index.html'),capture=True).stdout
tag=b'<script defer src="/sravx-assistant-widget.js?v=20261112"></script>'
if b'sravx-assistant-widget.js' in current or current.count(b'</body>')!=1: raise RuntimeError('Review current entry first')
candidate=current.replace(b'</body>',tag+b'\n</body>')
backup='/home/ubuntu/sravx-assistant-release/widget-'+stamp
run(WEB,'mkdir -p '+backup+' && cp -a '+shlex.quote(base+'/index.html')+' '+backup+'/index.html')
agent_backup='/home/ubuntu/sravx-assistant/widget-backup-'+stamp
run(AGENT,'mkdir -p '+agent_backup+' && cp -a /home/ubuntu/sravx-assistant/app/web/chat.js /home/ubuntu/sravx-assistant/app/web/style.css '+agent_backup+'/')
try:
 for name in ['chat.js','style.css']:
  run(AGENT,'install -m 644 /dev/stdin /home/ubuntu/sravx-assistant/app/web/'+name,(ROOT/'app/web'/name).read_bytes())
 widget=Path('E:/sravxapp/sravx/public/sravx-assistant-widget.js').read_bytes()
 run(WEB,'sudo -n install -m 644 /dev/stdin '+shlex.quote(base+'/sravx-assistant-widget.js'),widget)
 # Atomic entry switch, keeping the previous entry available in the backup directory.
 run(WEB,'sudo -n install -m 644 /dev/stdin '+shlex.quote(base+'/index.html.widget-next'),candidate)
 run(WEB,'sudo -n mv '+shlex.quote(base+'/index.html.widget-next')+' '+shlex.quote(base+'/index.html'))
 for relative,data in [('index.html',candidate),('sravx-assistant-widget.js',widget)]:
  actual=run(WEB,'sha256sum '+shlex.quote(base+'/'+relative),capture=True).stdout.decode().split()[0]
  if actual != hashlib.sha256(data).hexdigest(): raise RuntimeError('Published hash mismatch')
except BaseException:
 run(WEB,'sudo -n cp -a '+backup+'/index.html '+shlex.quote(base+'/index.html'))
 for name in ['chat.js','style.css']:
  run(AGENT,'cp -a '+agent_backup+'/'+name+' /home/ubuntu/sravx-assistant/app/web/'+name)
 raise
print('WIDGET_PUBLISHED backup='+backup+' agent_backup='+agent_backup)
