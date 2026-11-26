# Bahr — Islamic Bookstore

## Local development

The application uses the existing PostgreSQL 17 database, initialized by the numbered SQL and shell scripts in `database/`. It connects through the restricted `bookstore_web` login, which inherits `bookstore_app`. The application does not use the database owner credentials.

For an existing installation, preserve `.env`, `compose.yaml`, all database scripts and the `bookstore_data` volume. Merge the updated `app/` directory into the repository, overwriting matching application files. From the repository root:

```sh
docker compose up -d --build web
docker compose ps
docker compose logs --tail=100 web
```

Open http://localhost:8000. If the restricted login has not yet been provisioned, follow the initial setup below first.

## Initial setup (only if not already completed)

Copy `.env.example` to `.env` if it does not exist. Supply distinct random values for `APP_DB_PASSWORD` and `SECRET_KEY`, and the correct `DB_PASSWORD` for the existing database. Keep `COOKIE_SECURE=0` for local HTTP. Never commit `.env`.

For an existing volume where the five database SQL initialization scripts have already run:

```sh
docker compose up -d db
docker compose exec -T db bash /docker-entrypoint-initdb.d/06_application_login.sh
docker compose up -d --build web
```

For a new empty volume, the PostgreSQL image initializes the numbered scripts automatically. Do not rerun schema or seed scripts against an existing populated database. Do not use `docker compose down -v` unless intentionally discarding the database.

## Demonstration accounts

| Role | Username | Password |
| --- | --- | --- |
| Administrator | admin | DemoAdmin!2026 |
| Sales employee | employee | DemoEmployee!2026 |

These are local demonstration credentials only. Public deployment requires an isolated demonstration environment with no private data, secure configuration, and a policy for access to the administrator demo account.

## Application functionality

- Login, logout, hashed passwords, CSRF protection, server-side authorization and English/Arabic navigation.
- Work CRUD, combined catalogue filtering, edition details and collection availability.
- Administrator management of contributors, categories, publishers, editions, volumes and accounts.
- Contributor assignment and removal at work and edition level, including multiple roles.
- Atomic restocking; existing volume stock is not directly editable in the catalogue form.
- Customer creation, editing, purchase history and eligible deletion by administrators.
- Individual-volume and complete-set checkout through the existing `record_sale()` function; no client-supplied selling prices or user IDs. Historical sales are read-only.
- Accounts are deactivated instead of deleted. The signed-in administrator cannot deactivate or demote their own account.

The edition's work and publication language, and the volume's edition and number, are immutable under the database's existing triggers. Forms reflect these rules. Referenced records cannot be destructively deleted. Catalogue data is multilingual as entered; interface localization does not translate stored content automatically.

## Manual acceptance tests

Use disposable records wherever possible. Successful sales are deliberately permanent and reduce stock; test them against a disposable database or record the new expected baseline for your demonstration.

1. Sign in as admin. Open each navigation module. Create and update a temporary contributor, category, publisher and work. Assign a category to the work and attach the contributor with two allowed roles. Create an edition and a volume for the temporary work. Verify details and filtering.
2. Restock the temporary volume by 2; check that stock increases by exactly 2. Change its price; verify stock remains unchanged. Attempt an invalid volume number on a new record and confirm rejection.
3. Delete the temporary unsold volume, edition and work in dependency order; then delete the unreferenced publisher, contributor and category. Verify protected records cannot be removed.
4. Create a temporary customer and edit their contact information. Open their history and verify it is initially empty.
5. Create a temporary employee account with a unique username and test login. Deactivate that account from admin and confirm login is denied. Attempt to demote the signed-in administrator and confirm rejection.
6. Log in as the sales employee. Confirm catalogue, customers and sales are available, while `/manage/accounts`, `/manage/volumes`, `/works/new` and contribution editing return HTTP 403.
7. In a disposable test database, record a mixed purchase (one complete set plus one individual volume of that set). Verify the receipt combines quantities, stock decreases correctly, and the customer's history contains the purchase. Submit an empty sale and attempt a purchase exceeding available stock; verify no sale or inventory change is committed. An incomplete edition must show zero complete sets.
8. Switch to Arabic and verify forms, menus and messages appear right-to-left. Stored titles and names remain in their recorded language. Switch back to English.

The administrator analytics page is available at `/analytics`. It includes live catalogue and stock counts, revenue, completed sales and units sold, sales rankings by work and edition, language revenue, low-stock products, unsold products and complete collection availability. Dates are inclusive Istanbul calendar dates; the sales reports respect the selected period while inventory and unsold-product reports remain current and all-time respectively. The employee must receive HTTP 403 when requesting `/analytics`. The visual refinement is included; public deployment remains a separate deliverable. The shared design tokens are documented in `DESIGN.md`.

## Analytics verification

After rebuilding the web service, run these read-only integration checks using the existing container and database (both active account roles must exist):

```sh
docker compose exec -T web python -m unittest -v test_analytics
```

The checks verify role restrictions, sales and stock totals, date filtering, and Arabic RTL rendering. They do not modify database records. The test client simulates authenticated sessions, so manually verify actual username/password login as well. Avoid concurrent writes during the tests to ensure stable comparison totals.

For the untouched demonstration seed, the expected analytics totals are 4 works, 5 editions, 8 in-stock volume records, 39 copies in stock, 3 sales, 8 units sold and TRY 1,810 revenue. Changes from actual purchases or restocking will update the figures. Capture the dashboard, one filtered report, an inventory availability report, and the employee access-denied result for the interface chapter.


## Bahr visual interface

The public landing page is now `/`. The protected catalogue has moved to `/catalogue`; existing work-detail, management, checkout and analytics URLs remain unchanged. `/scholars` is a read-only contributor directory for both signed-in roles. Its links filter the catalogue by exact contributor ID. The subject cards and inventory counts use live data after login. Guests do not receive database counts or staff information. Signing out clears the authenticated session and displays a farewell page.

The locally bundled `app/static/ocean.webp` is an original procedurally rendered ocean illustration, not a photograph copied from another site. All other imagery is limited to simple interface icons. The Arabic text of Al-Kahf 18:109 was checked against https://quran.com/al-kahf/109/tafsirs/ar-tafsir-jalalayn; the English sentence is a rendering of its meaning, not a quotation from a named translation. The verse is kept in a separate reflective section on the welcome, login and farewell pages. No external image or font service is required.

To apply the update, overwrite `app/`, `DESIGN.md` and this README from the archive, preserving `database/`, `sql/`, `.env`, and `compose.yaml`. Then rebuild:

```sh
docker compose up -d --build web
docker compose exec -T web python -m unittest -v test_analytics test_navigation
```

The seven read-only tests require active administrator and employee accounts. Manually verify real login credentials, subject and contributor links, mobile navigation, Arabic switching, and logout. Do not reset the database. Verify existing CRUD and checkout using disposable data as described above.

## Photographic interface update

Extract this update over the existing project root. Run `powershell -ExecutionPolicy Bypass -File .\download-ocean-photos.ps1` to retrieve the two selected Unsplash photographs (optional; bundled fallback crops work offline). Run `docker compose up -d --build --force-recreate --no-deps web`. Open `/` and `/login`, then run `docker compose exec -T web python -m unittest -v test_analytics test_navigation`. No database scripts or volume reset are needed. See OCEAN-PHOTOS.md for asset provenance.
