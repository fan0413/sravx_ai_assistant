"""One real request per invocation; owner authorized two total for this release."""
from pathlib import Path
import subprocess,json,sys
from deploy_agent import SSH, ROOT
case=sys.argv[1] if len(sys.argv)>1 else '1'
if case not in {'1','2'}:raise ValueError('Use case 1 or 2')
question='帮我查询并推荐目前在售的直剪，说明适合什么用途。' if case=='1' else '帮我查一下目前在售的弯剪，介绍查到的具体商品。'
code=r'''
import urllib.request,json,uuid,time,sys
question=json.load(sys.stdin)['question']
request=urllib.request.Request('https://sravxpet.com/api/chat/stream',data=json.dumps({'message':question,'session_id':'cards-release-'+str(uuid.uuid4())}).encode(),headers={'Content-Type':'application/json'})
events=[];started=time.monotonic()
with urllib.request.urlopen(request,timeout=115) as response:
 for line in response:
  if line.startswith(b'data: '):events.append(json.loads(line[6:]))
print(json.dumps({'question':question,'seconds':round(time.monotonic()-started,2),'events':events},ensure_ascii=False))
'''
import shlex
result=subprocess.run(SSH+['python3 -c '+shlex.quote(code)],input=json.dumps({'question':question}).encode(),capture_output=True,check=True)
report=json.loads(result.stdout)
output=ROOT/'release'/('real-product-cards-'+case+'.json')
output.write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
events=report['events'];cards=[p for e in events if e['type']=='products' for p in e['products']]
print(json.dumps({'case':case,'seconds':report['seconds'],'done':events[-1]['type']=='done','card_count':len(cards),'ids':[p['id'] for p in cards]},ensure_ascii=False))
if events[-1]['type']!='done' or not cards:raise RuntimeError('Review captured controlled report before proceeding')
