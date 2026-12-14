"""Deploy to the explicitly selected PostgreSQL server; never print credentials."""
from pathlib import Path
import subprocess
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
SSH = ['ssh', '-i', str(ROOT / 'sravx_ai.pem'), '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', 'ubuntu@43.142.31.116']


def remote(command, data=None):
    return subprocess.run(SSH + [command], input=data, check=True)


def main():
    remote('mkdir -p /home/ubuntu/sravx-assistant /home/ubuntu/.config/sravx; chmod 700 /home/ubuntu/.config/sravx; test ! -f /etc/systemd/system/sravx-assistant.service')
    archive = ROOT / 'release' / 'sravx-assistant.zip'
    remote('install -m 600 /dev/stdin /home/ubuntu/sravx-assistant/release.zip', archive.read_bytes())
    # Only pass runtime keys, with local PostgreSQL access on the deployment host.
    config = dotenv_values(ROOT / 'app' / '.env')
    keys = ('DEEPSEEK_API_KEY', 'DEEPSEEK_BASE_URL', 'PGDATABASE', 'PGUSER', 'PGPASSWORD', 'EMBEDDING_MODEL', 'EMBEDDING_API_KEY', 'EMBEDDING_BASE_URL', 'DEFAPI_API_KEY', 'JEV_ENDPOINT', 'JEV_MODEL')
    import shlex
    lines = [key + '=' + shlex.quote(str(config[key])) for key in keys if config.get(key)]
    lines += ['PGHOST=127.0.0.1', 'PGPORT=5432', 'LANGCHAIN_TRACING_V2=false', 'LANGSMITH_TRACING=false']
    remote('install -m 600 /dev/stdin /home/ubuntu/.config/sravx/assistant.env', ('\n'.join(lines) + '\n').encode())
    remote('cd /home/ubuntu/sravx-assistant && python3 -m zipfile -e release.zip . && python3 -m venv .venv && .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements-prod.txt')


if __name__ == '__main__':
    main()
