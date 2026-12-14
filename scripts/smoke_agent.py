"""At most five real chat requests, explicitly authorized by the owner."""
import subprocess
WEB = ['ssh', '-i', r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa', '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', 'ubuntu@42.192.115.210']

CODE = r'''
import json, urllib.request, urllib.error, uuid, time
session = 'release-' + str(uuid.uuid4())
cases = ['你好', 'SRAVX Basic通常使用什么钢材？', '我刚才问的是哪个系列？', '帮我查直剪']
for message in cases:
    started = time.monotonic()
    body = json.dumps({'message': message, 'session_id': session}).encode()
    request = urllib.request.Request('http://127.0.0.1:18000/api/chat', data=body, headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=115) as response:
            result = json.load(response)
        print(json.dumps({'question':message,'reply':result.get('reply'),'seconds':round(time.monotonic()-started,2)}, ensure_ascii=False), flush=True)
    except Exception as exc:
        print(json.dumps({'question':message,'error':type(exc).__name__,'seconds':round(time.monotonic()-started,2)},ensure_ascii=False), flush=True)
'''
subprocess.run(WEB + ['python3 -'], input=CODE.encode(), check=True)
