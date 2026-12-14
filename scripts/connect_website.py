"""Prepare a dedicated website-to-agent SSH tunnel; no existing private key is copied."""
import subprocess
from deploy_agent import remote

WEB = ['ssh', '-i', r'C:\Users\Fan\.ssh\sravx-ubuntu-rsa', '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', 'ubuntu@42.192.115.210']

def web(command, data=None, capture=False):
    return subprocess.run(WEB + [command], input=data, check=True, stdout=subprocess.PIPE if capture else None)

web('mkdir -p /home/ubuntu/.ssh; chmod 700 /home/ubuntu/.ssh; test -f /home/ubuntu/.ssh/sravx-agent-tunnel || ssh-keygen -q -t ed25519 -N "" -f /home/ubuntu/.ssh/sravx-agent-tunnel')
public = web('cat /home/ubuntu/.ssh/sravx-agent-tunnel.pub', capture=True).stdout.strip()
restricted = b'restrict,port-forwarding,permitopen="10.0.0.16:8000" ' + public + b'\n'
# append only this dedicated public key, preserving all existing authorized keys
remote("python3 -c 'import pathlib,sys; p=pathlib.Path.home()/\".ssh/authorized_keys\"; data=sys.stdin.buffer.read(); original=p.read_bytes() if p.exists() else b\"\"; p.write_bytes(original+(b\"\\n\" if original and not original.endswith(b\"\\n\") else b\"\")+data) if data.strip() not in original else None; p.chmod(0o600)'", restricted)
known = subprocess.run(['ssh-keygen', '-F', '43.142.31.116', '-f', r'C:\Users\Fan\.ssh\known_hosts'], check=True, capture_output=True).stdout
known = b'\n'.join(line for line in known.splitlines() if not line.startswith(b'#')) + b'\n'
web('install -m 600 /dev/stdin /home/ubuntu/.ssh/sravx-agent-known-hosts', known)
service = b'''[Unit]
Description=SRAVX website to AI tunnel
After=network-online.target
Wants=network-online.target
[Service]
User=ubuntu
ExecStart=/usr/bin/ssh -N -i /home/ubuntu/.ssh/sravx-agent-tunnel -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/home/ubuntu/.ssh/sravx-agent-known-hosts -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -L 127.0.0.1:18000:10.0.0.16:8000 ubuntu@43.142.31.116
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
'''
web('sudo -n install -m 644 /dev/stdin /etc/systemd/system/sravx-agent-tunnel.service', service)
web('sudo -n systemctl daemon-reload && sudo -n systemctl enable --now sravx-agent-tunnel')
