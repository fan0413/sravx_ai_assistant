"""Stage and syntax-check a concrete website configuration without publishing."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WEB = ['ssh', '-i', r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa', '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', 'ubuntu@42.192.115.210']
def web(command, data=None, capture=False):
    return subprocess.run(WEB + [command], input=data, check=True, stdout=subprocess.PIPE if capture else None)

current = web('sudo -n cat /etc/nginx/sites-enabled/sravxpet.com', capture=True).stdout.decode()
anchor = '    location /api/ { return 403; }'
if current.count(anchor) != 1:
    raise RuntimeError('Website config changed; review required')
snippet = (ROOT / 'deploy' / 'nginx-assistant.conf').read_text(encoding='utf-8')
candidate = current.replace(anchor, snippet + '\n' + anchor)
web('mkdir -p /home/ubuntu/sravx-assistant-release; install -m 600 /dev/stdin /home/ubuntu/sravx-assistant-release/sravxpet.com.candidate', candidate.encode())
main = web('sudo -n cat /etc/nginx/nginx.conf', capture=True).stdout.decode()
# Use a temporary copied main config that substitutes only this one site include.
includes = web('ls /etc/nginx/sites-enabled', capture=True).stdout.decode().split()
replacement = '\n'.join('include ' + ('/home/ubuntu/sravx-assistant-release/sravxpet.com.candidate' if name == 'sravxpet.com' else '/etc/nginx/sites-enabled/' + name) + ';' for name in includes)
if 'include /etc/nginx/sites-enabled/*;' not in main:
    raise RuntimeError('Unexpected Nginx main include')
main = main.replace('include /etc/nginx/sites-enabled/*;', replacement)
web('install -m 600 /dev/stdin /home/ubuntu/sravx-assistant-release/nginx-test.conf', main.encode())
web('sudo -n nginx -t -c /home/ubuntu/sravx-assistant-release/nginx-test.conf')
print('WEBSITE_CANDIDATE_VALIDATED_NOT_PUBLISHED')
