"""Verify the published URL from the independent Agent host; one authorized real chat."""
from deploy_agent import SSH
import subprocess

CODE = r'''
import urllib.request, json, uuid, hashlib, time
base='https://sravxpet.com'
for path in ['/','/assistant/','/assistant/assets/chat.js','/assistant/assets/style.css','/api/v1/catalog/products']:
    with urllib.request.urlopen(base+path,timeout=25) as response:
        data=response.read()
        print('PUBLIC_GET',path,response.status,'SHA256',hashlib.sha256(data).hexdigest(),flush=True)
request=urllib.request.Request(base+'/api/chat',data=json.dumps({'message':'SRAVX Basic通常使用什么钢材？','session_id':'public-release-'+str(uuid.uuid4())}).encode(),headers={'Content-Type':'application/json'})
started=time.monotonic()
with urllib.request.urlopen(request,timeout=115) as response:
    result=json.load(response)
    print('REAL_CHAT',response.status,'seconds',round(time.monotonic()-started,2),'reply',result['reply'],flush=True)
'''
subprocess.run(SSH+['python3 -'],input=CODE.encode(),check=True)
