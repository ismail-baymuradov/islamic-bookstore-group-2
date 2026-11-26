"""Replace the published local demonstration passwords before internet exposure."""
import secrets
from werkzeug.security import generate_password_hash
from db import connect

credentials = {name: secrets.token_urlsafe(24) for name in ('admin', 'employee', 'employee2')}
with connect() as conn:
    for username, password in credentials.items():
        result = conn.execute(
            'UPDATE user_account SET password_hash=%s WHERE username=%s RETURNING username',
            (generate_password_hash(password, method='pbkdf2:sha256:600000'), username),
        ).fetchone()
        if not result:
            raise RuntimeError(f'Missing demonstration account: {username}')
# Print only after committing all password updates.
print('Private demonstration credentials — do not commit or publish:')
for username, password in credentials.items():
    print(f'{username}: {password}')
