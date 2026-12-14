from pathlib import Path
import subprocess
from datetime import datetime,timezone
WEB=['ssh','-i',r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','ubuntu@42.192.115.210']
def run(cmd,data=None,capture=False):
 return subprocess.run(WEB+[cmd],input=data,check=True,stdout=subprocess.PIPE if capture else None)
current=run('sudo -n cat /etc/nginx/sites-available/sravxpet.com',capture=True).stdout
anchor=b'location /assistant/ {\n'
if current.count(anchor)!=1:raise RuntimeError('Unexpected config')
updated=current.replace(anchor,anchor+b'    add_header X-Frame-Options SAMEORIGIN always;\n    add_header X-Content-Type-Options nosniff always;\n    add_header Referrer-Policy strict-origin-when-cross-origin always;\n')
backup='/home/ubuntu/sravx-assistant-release/iframe-before-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
run('sudo -n cp -a /etc/nginx/sites-available/sravxpet.com '+backup)
try:
 run('sudo -n install -m 644 /dev/stdin /etc/nginx/sites-available/sravxpet.com',updated)
 run('sudo -n nginx -t && sudo -n systemctl reload nginx')
except BaseException:
 run('sudo -n cp -a '+backup+' /etc/nginx/sites-available/sravxpet.com && sudo -n nginx -t && sudo -n systemctl reload nginx')
 raise
print('SAME_ORIGIN_FRAME_ENABLED')
