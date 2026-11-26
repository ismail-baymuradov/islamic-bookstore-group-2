# Bahr — Islamic Bookstore Database Management System

A database-backed bookstore management application for classical and contemporary Islamic literature. The catalogue distinguishes original works, editions and individual volumes, and supports contributor roles, subjects, learning levels, inventory, complete-set checkout, customer history and sales analytics.

## Technology

PostgreSQL 17, Python/Flask, Psycopg, Jinja, Gunicorn, Docker Compose. The database contains 13 relational tables, integrity triggers, a transaction-safe checkout function and reporting views. The interface supports English and Arabic.

## Run locally

Prerequisites: Git and Docker with the Compose plugin. From a fresh repository clone, run:

```sh
docker compose up
```

Open http://localhost:8000. The database and web service initialize automatically on an empty volume. The first build needs internet access to retrieve base images and Python dependencies. No `.env` is necessary for a local-only demo. The included default connection and session values are public demo settings, not production secrets. Both local published ports are loopback-only.

| Role | Username | Local demonstration password |
| --- | --- | --- |
| Administrator | admin | DemoAdmin!2026 |
| Sales employee | employee | DemoEmployee!2026 |

These are synthetic classroom accounts, not credentials for a public deployment. Public-server test credentials must be rotated and given to the evaluator privately.

Stop services with `docker compose down` (data is retained). Do not use `down -v` unless intentionally deleting this installation's database. Existing installations must retain their original `.env` credentials and database volume. If needed, copy `.env.example` to `.env` and supply your existing credentials, not the example placeholders.

## Verification

```sh
docker compose exec -T web python -m unittest -v test_analytics test_navigation
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U bookstore_admin -d islamic_bookstore < sql/tests.sql
```

The second command uses shell input redirection (Bash); on Windows, use DBeaver to execute `sql/tests.sql` instead. Database tests are intended for a fresh demonstration installation, and roll back changes. See `sql/concurrency_test.md` for concurrent sales testing. See `README-database.md`, `README-web.md` and `DESIGN.md` for additional implementation details.

## Public demonstration

Public URL: **to be recorded after deployment**.

Deploy on a Linux VM using the separate `compose.public.yaml` override. See `deploy/DEPLOYMENT.md`. Do not expose PostgreSQL to the internet. The default local demonstration passwords must not be reused on a publicly reachable host. Use only synthetic data; HTTP does not encrypt logins. Configure trusted HTTPS for normal remote authenticated access, or restrict HTTP to a temporary classroom demonstration with test-only credentials. Do not use this as a production service without additional security review.

## Project files

- `database/`: numbered database initialization scripts, automatically run on a new volume.
- `app/`: Flask application, templates, stylesheet and static images.
- `sql/`: queries, tests and concurrency procedure.
- `deploy/`: server configuration and deployment instructions.
- `OCEAN-PHOTOS.md`: photographic asset provenance and credits; verify rights to the supplied photograph before publishing.
