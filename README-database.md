# Islamic Bookstore — Database setup

PostgreSQL 17; SQL development and administration with DBeaver.

## Structure

- `database/01_schema.sql`: relational schema, keys and indexes.
- `database/02_integrity.sql`: cross-table validation and historical protection.
- `database/03_operations.sql`: atomic checkout and restricted database application role.
- `database/04_views.sql`: reporting and catalogue views.
- `database/05_seed.sql`: demonstration records and sales.
- `sql/queries.sql`: analytical and catalogue queries.
- `sql/tests.sql`: rollback-only acceptance tests.
- `sql/concurrency_test.md`: two-session inventory tests.

Only the five numbered SQL files belong in the directory mounted at `/docker-entrypoint-initdb.d`. The official PostgreSQL image processes them alphabetically on initialization of an empty data volume. On a previously initialized database with the existing schema but no data, run scripts 02 through 05 once in DBeaver as `bookstore_admin`, using autocommit and executing each entire file in order. Do not rerun 01 or delete the data volume. In case of an error stop, roll back any aborted transaction and inspect the first error. The scripts are deliberately not migrations or repeatable seed scripts.

The `bookstore_app` group role has no login; a separate runtime login will be provisioned for the web application. The trusted backend must enforce authenticated web users and permissions, and supply the employee identity from the session, not from client input. Database owners are trusted administrators and can bypass role-based restrictions. Edition-to-work associations, edition publication languages and volume identity attributes are protected conservatively; incorrect unsold editions/volumes can be removed and recreated subject to foreign keys. Historical reports use current descriptive catalogue names and historical quantities/prices. Sample data is illustrative, not verified bibliographic or commercial data.

## Local demonstration accounts

| Username | Password | Role |
|---|---|---|
| admin | DemoAdmin!2026 | administrator |
| employee | DemoEmployee!2026 | sales_employee |
| employee2 | DemoEmployee2!2026 | sales_employee |

These are public demonstration credentials, not production secrets. The database stores Werkzeug-compatible PBKDF2-SHA256 hashes, not plaintext. Use isolated fictional data and rotate credentials for any non-demo environment.

## Validation

Execute `sql/queries.sql` statement by statement for report evidence. Execute `sql/tests.sql` as one script; expected PASS notices and a rollback followed by row counts. Sequence values may advance during rolled-back tests, so identifier gaps are normal. The concurrency test requires two actual connections. Do not claim runtime validation until these scripts have run successfully in PostgreSQL 17.
