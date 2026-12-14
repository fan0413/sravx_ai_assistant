from deploy_agent import ROOT, remote

remote('sudo -n install -m 644 /dev/stdin /etc/systemd/system/sravx-assistant.service',
       (ROOT / 'deploy' / 'sravx-assistant-postgres.service').read_bytes())
remote('sudo -n systemctl daemon-reload && sudo -n systemctl enable --now sravx-assistant')
