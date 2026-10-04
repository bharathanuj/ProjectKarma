"""Create local-development secrets; never overwrite an existing .env."""
from pathlib import Path
import secrets
p=Path(__file__).resolve().parents[1]/'.env'
if p.exists():raise SystemExit('.env already exists; left unchanged')
password=secrets.token_urlsafe(24)
p.write_text(f'''POSTGRES_PASSWORD={secrets.token_urlsafe(24)}
MINIO_ROOT_USER=karma-local
MINIO_ROOT_PASSWORD={secrets.token_urlsafe(24)}
BOOTSTRAP_EMAIL=admin@karma.local
BOOTSTRAP_PASSWORD={password}
PUBLIC_ORIGIN=http://localhost:8080
COOKIE_SECURE=false
LLM_ENABLED=false
''')
p.chmod(0o600)
print('Created .env. The local admin credentials are in that file. Run docker compose up --build.')
