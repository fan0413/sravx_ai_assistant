from deploy_agent import remote, ROOT
from datetime import datetime,timezone
backup='/home/ubuntu/sravx-assistant/chat-assets-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
remote('mkdir -p '+backup+' && cp -a /home/ubuntu/sravx-assistant/app/web/index.html /home/ubuntu/sravx-assistant/app/web/chat.js /home/ubuntu/sravx-assistant/app/web/style.css '+backup+'/')
for name in ['index.html','chat.js','style.css']:
 remote('install -m 644 /dev/stdin /home/ubuntu/sravx-assistant/app/web/'+name,(ROOT/'app/web'/name).read_bytes())
print('CHAT_ASSETS_REFRESHED')
