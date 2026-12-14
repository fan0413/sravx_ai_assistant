from pathlib import Path
from datetime import datetime,timezone
import subprocess,hashlib,shlex
WEB=['ssh','-i',r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@42.192.115.210']
def run(cmd,data=None,capture=False):
 return subprocess.run(WEB+[cmd],input=data,check=True,stdout=subprocess.PIPE if capture else None)
base=run('readlink -f /var/www/sravx-web',capture=True).stdout.decode().strip()
if not base.startswith('/var/www/sravx-web-releases/') or '..' in base:raise RuntimeError('Unexpected target')
current=run('cat '+shlex.quote(base+'/index.html'),capture=True).stdout
old=b'/sravx-assistant-widget.js?v=20261112"'
if current.count(old)!=1:raise RuntimeError('Unexpected widget entry')
candidate=current.replace(old,b'/sravx-assistant-widget.js?v=20261112-drag"')
widget=Path('E:/sravxapp/sravx/public/sravx-assistant-widget.js').read_bytes()
backup='/home/ubuntu/sravx-assistant-release/drag-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
run('mkdir -p '+backup+' && cp -a '+shlex.quote(base+'/index.html')+' '+shlex.quote(base+'/sravx-assistant-widget.js')+' '+backup+'/')
try:
 run('sudo -n install -m 644 /dev/stdin '+shlex.quote(base+'/sravx-assistant-widget.js'),widget)
 run('sudo -n install -m 644 /dev/stdin '+shlex.quote(base+'/index.html.drag-next'),candidate)
 run('sudo -n mv '+shlex.quote(base+'/index.html.drag-next')+' '+shlex.quote(base+'/index.html'))
 for name,data in [('index.html',candidate),('sravx-assistant-widget.js',widget)]:
  actual=run('sha256sum '+shlex.quote(base+'/'+name),capture=True).stdout.decode().split()[0]
  if actual!=hashlib.sha256(data).hexdigest():raise RuntimeError('Hash mismatch')
except BaseException:
 run('sudo -n cp -a '+backup+'/index.html '+backup+'/sravx-assistant-widget.js '+shlex.quote(base+'/'))
 raise
print('DRAG_WIDGET_PUBLISHED backup='+backup)
