"""Two owner-authorized real requests; do not rerun without a new budget."""
import subprocess
from deploy_agent import SSH
CODE=r'''
import json,urllib.request,uuid,time
for question in ['你好，请简短介绍你能帮我做什么。','SRAVX Basic通常使用什么钢材？']:
 request=urllib.request.Request('https://sravxpet.com/api/chat/stream',data=json.dumps({'message':question,'session_id':'stream-release-'+str(uuid.uuid4())}).encode(),headers={'Content-Type':'application/json'})
 started=time.monotonic(); tokens=[]; times=[]; completed=False
 with urllib.request.urlopen(request,timeout=115) as response:
  assert 'text/event-stream' in response.headers['Content-Type']
  for line in response:
   if not line.startswith(b'data: '):continue
   event=json.loads(line[6:])
   if event['type']=='reset':tokens=[];times=[]
   if event['type']=='token':tokens.append(event['text']);times.append(time.monotonic()-started)
   if event['type']=='error':raise RuntimeError('Redacted stream error')
   if event['type']=='done':completed=True
 elapsed=time.monotonic()-started
 result={'question':question,'chunks':len(tokens),'first_text_seconds':round(times[0],3) if times else None,'total_seconds':round(elapsed,3),'delivery_span_seconds':round(times[-1]-times[0],3) if times else None,'done':completed,'reply':''.join(tokens)}
 print(json.dumps(result,ensure_ascii=False),flush=True)
 assert completed and len(tokens)>1 and times[-1]>times[0]
'''
subprocess.run(SSH+['python3 -'],input=CODE.encode(),check=True)
