"""Build an allowlisted source archive; never include local environment files."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

ROOT = Path(__file__).resolve().parents[1]


def main():
    candidates = [ROOT / name for name in ('Dockerfile', '.dockerignore', '.env.example', 'requirements-prod.txt')]
    candidates += [path for directory in ('app', 'deploy', 'tests')
                   for path in (ROOT / directory).rglob('*') if path.is_file()]
    candidates += [ROOT / 'docs' / 'deployment.md']
    candidates += [ROOT / 'docs' / 'release-verification-2026-11-12.md']
    candidates += [ROOT / 'docs' / 'product-cards-release-2026-11-13.md']
    files = [path for path in candidates if
             '__pycache__' not in path.parts and path.suffix not in {'.pyc', '.pem', '.key'}
             and (not path.name.startswith('.env') or path.name == '.env.example')]
    # Check actual local secret values without printing them.
    from dotenv import dotenv_values
    config = dotenv_values(ROOT / 'app' / '.env')
    secrets = [str(value).encode() for key, value in config.items()
               if value and len(str(value)) >= 8 and any(token in key.upper() for token in ('KEY', 'PASSWORD', 'SECRET', 'TOKEN'))]
    for path in files:
        data = path.read_bytes()
        if b'-----BEGIN PRIVATE KEY-----' in data or b'-----BEGIN RSA PRIVATE KEY-----' in data:
            raise RuntimeError('Private key detected; package aborted')
        if any(secret in data for secret in secrets):
            raise RuntimeError('Credential detected; package aborted')
    output = ROOT / 'release'
    output.mkdir(exist_ok=True)
    archive = output / 'sravx-assistant.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
        for path in sorted(files):
            bundle.write(path, path.relative_to(ROOT).as_posix())
    print(f'PACKAGE_OK files={len(files)} bytes={archive.stat().st_size}')
    print('SHA256=' + hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
