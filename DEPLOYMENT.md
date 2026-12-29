# HealthAnalytics 4.0.0-rc.1 operator guide

## Choose the exposure

| Entry point | Data and identity | Intended use |
| --- | --- | --- |
| [GitHub Pages](https://monikasingh982.github.io/HealthAnalytics/) | Synthetic studies and tab-local files. No accounts or server uploads. | Interactive demo and temporary analysis |
| python serve.py | Synthetic hospital and follow-up studies only. No accounts or uploads. | Public portfolio demonstration behind HTTPS |
| python app.py | Loopback, private projects in local SQLite and encrypted project files. Guest hospital CSV copies are plaintext. | One trusted workstation |
| python private.py | PostgreSQL, encrypted project files, authenticated project access and secure cookies | Restricted institutional evaluation behind a TLS proxy |

Use synthetic or institutionally approved de-identified test data. This release has no clinical validation, regulatory certification, external security assessment or guarantee of anonymization. The default operator is responsible for source authorization, access review, deletion, backup retention and storage security. Keep identifiable health data out of every edition.

## GitHub Pages

The **Analyse your own file** flow passes a file directly to a dedicated worker in the current tab. The worker uses the same table validation and mapping rules as the pilot. No external server receives an analysis request. Reloading resets the worker. A separate sign-in link opens the private service without sending the file. To show that link in your own build, set **VITE_RESEARCH_URL** to your approved HTTPS workspace homepage. Omit it to hide the link. Only use a public URL without credentials or codes.

[Launch the public demo](https://monikasingh982.github.io/HealthAnalytics/). Visitors can open this link even when the original development computer is off. To update the site, push reviewed changes to main in [the repository](https://github.com/monikasingh982/HealthAnalytics) and check **Actions → Publish public demo**. GitHub Pages must use **GitHub Actions** as its publishing source. To roll back, revert the relevant source change and let the workflow publish again.

The workflow builds the frontend for the /HealthAnalytics/ path, checks the synthetic CSV digest, generates common results and downloads the pinned Pyodide runtime and wheels. A browser worker runs customized calculations in memory. A fresh Chrome session tests the generated directory without a Flask server before publication. Only tmp/pages/HealthAnalytics is deployed. The site has no remote Python API, login, upload endpoint or shared project storage. Budget up to about 62 MB of scientific runtime files on first use of advanced features, in addition to the application and sample assets.

To reproduce this build, install the Python and frontend dependencies described in the README and run the following commands in PowerShell from the repository root with the virtual environment active. Chrome is required for the browser checks.

~~~powershell
$env:VITE_PAGES = "true"
$env:VITE_REPOSITORY_URL = "https://github.com/monikasingh982/HealthAnalytics"
npm --prefix frontend run build -- --base /HealthAnalytics/ --outDir ../tmp/pages/HealthAnalytics
python scripts/build_pages.py
python scripts/verify_pages.py
Remove-Item Env:VITE_PAGES
Remove-Item Env:VITE_REPOSITORY_URL
~~~

Keep the release pipeline separate from uploads, private databases, user files and operator secrets. Never put credentials in VITE_ variables or files copied to the public directory.

## Public showcase with a Python server

Use the public entry point on a Python-capable service. For a source build, follow the root README. The supplied Dockerfile compiles the UI separately, runs the API as a non-root account and starts the showcase. Use the root of the packaged project as build context.

~~~sh
docker build -t healthanalytics:4.0.0-rc.1 .
docker run --rm -p 127.0.0.1:5000:5000 healthanalytics:4.0.0-rc.1
~~~

Set HOST and PORT as required by the platform. Terminate HTTPS at the edge and enforce request, timeout and concurrency limits. Leave private keys, database settings, upload directories and the job broker unset in this edition. Public requests are limited to 64 KiB by Waitress. Repeated synthetic custom analyses are cached. Other computation is on demand.

Confirm that GET /api/health reports 4.0.0-rc.1, GET /api/dataset reports 1,500 records with both uploads_enabled and accounts_enabled false, and POST /api/datasets/upload returns 403. Check [the overview](http://127.0.0.1:5000/#/overview) and [the modelling lab](http://127.0.0.1:5000/#/models).

## Railway pilot

Use a **Free or Trial** workspace with remaining credits, only for de-identified or synthetic research. Check the [Railway limits](https://docs.railway.com/pricing/free-plan) and the actual workspace before provisioning. Never upgrade a plan or enable overage for this pilot. Small services can sleep or stop when credits run out. Keep independent backups.

1. Within one new project create one PostgreSQL service with persistent storage and one Docker web service from the reviewed source. Provide a Railway-generated HTTPS domain to the web service only. Use the internal Postgres host. Disable any public database proxy. Use one web replica.
2. Set the web variable DATABASE_URL to the reference `${{Postgres.DATABASE_URL}}` if the database service is named Postgres. It must resolve to a private host ending in .railway.internal. Use **python manage.py keys** on a trusted machine and securely set the independent HA_SESSION_KEY and HA_DATA_KEY on the web service. Keep an offline backup of the data key. Do not put those values in source control, screenshots, deployment logs or frontend variables.
3. In the Railway web service settings, use the Dockerfile, start command **python private.py**, health check path **/api/health**, 240-second startup timeout and one replica with sleep when idle. The entry point uses the service hostname, upgrades the database schema and starts the invitation-only workspace. The web instance uses a single local workflow queue. Unarchived jobs are lost on restart. No Redis service or second volume is needed.
4. Verify the sign-in page at the HTTPS root. Confirm anonymous data requests require authentication. Register a test user using the procedure below. Save a small synthetic dataset and a result, restart the service, then confirm the project reopens and a second account cannot read it. Test a database restore in isolation before enrolling researchers.

### Registration codes

For the pilot, configure **HA_OPERATOR_EMAIL** with the verified operator email and **HA_OPERATOR_CODE** with a separate random 48-byte URL-safe token in the Railway web service variables. Never reuse the session or data key. At first start, this issues a single-use registration code for that address. View it privately in Railway, then register on the site using the matching email. If it expires before registration, replace just the operator code with a fresh random value and deploy the variable change. Redeploying an unchanged code does not reissue it. After successful registration the original secret can be removed. Keep HA_OPERATOR_EMAIL set.

After signing in, open **Projects → Registration codes**. Enter a verified recipient address and confirm the operator password, then choose **Issue registration code**. Share the code privately. To cancel a code for that email choose **Revoke code**. Neither action sends email. The operator role grants no access to other people's projects. Keep project invitations separate and only send them to authorized collaborators.

Alternatively, run the following **inside the private web service** in a trusted operator terminal. For Railway use its SSH session. For Compose use **docker compose exec web** before each command. Verify the intended recipient independently and deliver the code privately. It must never appear in a public issue or build log.

~~~sh
python manage.py invite researcher@example.org
python manage.py revoke-invite researcher@example.org
~~~

The first command generates a one-time registration code for the given email, valid for 24 hours. Generating a new one replaces the existing code. The second command cancels an outstanding registration. A registration grants a new account with an empty project list. Project owners invite collaborators separately. Local **python app.py** keeps its existing workstation behavior.

### Pilot storage and operating limits

On Railway, originals, versions and saved results use authenticated encryption in PostgreSQL. A single database snapshot covers these files and project metadata. The key must be backed up separately. Metadata including account emails, file names, project names and events is readable to database operators. Do not use identifying information in any of these fields. Never switch an existing deployment between file and database storage without migrating the objects first.

The pilot caps each upload at 5 MiB, 20,000 rows, 60 fields, 600,000 cells and 16 MB of in-memory tabular data. Expanded XLSX and Parquet data has a 12 MB limit. The service accepts up to 96 MiB of encrypted file content in total, with additional space needed for database overhead, metadata and backups. Monitor volume use. These limits reduce memory pressure and do not guarantee that every analysis fits the free tier. Use smaller cohorts if a calculation exceeds its budget.

See the [security checks and remaining limitations](SECURITY.md).

## Restricted research service

The Compose file is a starting point for a private pilot. Run a current Docker Compose implementation on a dedicated host with encrypted disks and a restricted network. Before use with an institution, configure a trusted identity gate, independently verify collaborator identities and review each project role. The hosted service requires an email-bound one-time code for registration. The local workstation still supports self-registration. An email address is a login name and does not prove control of an inbox.

1. Copy .env.example to .env on the host. Run **python manage.py keys** in a private terminal. Store the generated secrets in your secret manager. Set the indicated variable names in the host environment or the protected .env file. Keep the backup key separate. Never reuse example credentials or regenerate the file key against an existing collection.
2. Set HA_PUBLIC_HOST to the DNS hostname without scheme or path. The web service trusts this hostname and issues Secure cookies. Configure an HTTPS reverse proxy to preserve the original Host, reject other hosts and route to 127.0.0.1 port 5000. Keep direct service, database and broker ports inaccessible externally. Apply per-client rate limits at the proxy. The in-process fallback counts the direct peer.
3. Run the commands below. The migration job initializes the database using Alembic. The worker processes one job at a time. The named files volume must be writable by UID 10001. Verify container health and the login and logout paths over HTTPS.
4. Check a complete workflow on the synthetic follow-up study. Verify that a second user outside the project cannot read its artifacts. Invite a test collaborator, check their role and revoke it. Confirm the institution’s retention and backup procedures before enrolling users.

~~~sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec web python manage.py purge
~~~

For managed infrastructure, set HA_DATABASE_URL to a postgresql+psycopg URL and HA_REDIS_URL to a private Redis URL. Use verified TLS for remote database and broker connections. Mount HA_STORAGE on protected persistent storage. Set HA_SESSION_KEY to an independent random secret of at least 40 characters and HA_DATA_KEY to a Fernet key. Run **python -m alembic upgrade head** before startup. Run **python -m celery -A backend.jobs:celery worker --concurrency=1 --loglevel=WARNING** with the same data key and broker URL. Use a least-privilege application database role separate from the migration account on managed deployments. The included single-host Compose example shares the bootstrap database role. Never expose that credential to browsers.

Use one private web instance for the pilot. Multi-instance service needs shared storage, shared rate enforcement and concurrency testing. Redis is optional for single-process local evaluation. The local job queue is in memory and is lost on restart. Jobs are bound to a browser session, selected workspace and dataset. Cancellation is cooperative between stages. The local time limit is checked at stage boundaries. Celery also sets a 300-second hard task limit. Temporary job states have a 30-minute access window, and broker inputs expire in 10 minutes. Archive needed outputs in the project.

## Data and administration

- Project members can download original files. Restrict membership accordingly. Analysts can inspect data, run analyses and save outputs. Researchers can add data and versions. Administrators also manage roles, retention and deletion. Only owners can delete entire projects.
- Deliver an invitation code over a separately verified channel. It expires in 24 hours. The operator can issue a single-use 15-minute recovery code with **python manage.py recover user@example.org** after verifying identity. In Compose, prefix the command with **docker compose exec web**. No automatic email is sent. Logout and password recovery invalidate existing login revisions.
- The optional SQL connector requires HA_SOURCE_DATABASE with read-only credentials, HA_SOURCE_TABLES with comma-separated simple table names and HA_SOURCE_ADMINS with comma-separated authorized operator addresses. Enable only behind verified identity access. Projects cannot submit arbitrary SQL. Imports copy the selected table into the project. A FHIR JSON resource or Bundle is flattened into rows. This is file ingestion only. There is no live EHR connection, semantic FHIR validation or write-back.
- Use **python manage.py purge** on a scheduled operator job to enforce each project's age limit. A value of zero means manual retention. Purging acts on individual resources by creation date. Newer derived copies can remain after source expiry. Manual deletion of an original from Projects removes linked descendants. Backups, anonymous guest CSVs in uploads/ and downloaded reports require separate retention controls. The audit panel shows the most recent 100 project events. Logs are operational records, without tamper-evident guarantees.
- Raw project files, Parquet versions and generated artifacts are encrypted with the file key. Relational metadata such as emails, names, transformation details and audit events remains readable by the database operator. Encrypt the volume and backups. On a workstation the file key is under database/private/storage.key. Restrict the directory to the intended OS user. Keep a protected copy of the matching key away from the data.
- The UI warns about likely identifiers and unit inconsistencies using heuristics. Review all columns, free text and export contents. Masking one field does not remove indirect identifiers, the original or earlier versions.

## Backup and recovery

For the local SQLite edition, stop writes and set the independent HA_BACKUP_KEY in the operator environment. Use a new destination for each snapshot. The command encrypts the database and each project file inside the ZIP. Store the matching storage.key separately. Retain the application version and both keys under recovery controls.

~~~powershell
.\venv\Scripts\python.exe manage.py backup E:\ProtectedBackups\research-001.zip
.\venv\Scripts\python.exe manage.py restore E:\ProtectedBackups\research-001.zip E:\RestoredResearch
~~~

Restore requires a new empty path and checks database integrity and resource presence. Supply its original storage.key separately before first startup. Test on an isolated workstation by setting HA_STORAGE to the restored directory, starting app.py and opening a sample project and report. Perform scheduled restore drills.

For PostgreSQL, pause writes and workers, take a coordinated database backup with pg_dump or managed snapshots and snapshot the encrypted files volume at the same time. Preserve keys separately. Restore both to a fresh isolated environment running the matching release. Compare project inventories, permissions and sample reports, invalidate sessions and empty transient queues before switching traffic. Never use the SQLite backup command on the hosted service.

## Publication checklist

- Review release contents, data permissions, dependency notices, branding and your intended license. No open-source license has been selected. Set VITE_REPOSITORY_URL at build time to display a GitHub repository link.
- Build and test from the archive in a clean environment. Keep the SHA-256 manifest with the archive. Review tracked files before each push. Exclude .env, keys, generated reports, uploads, databases, caches and backups.
- The Release checks workflow builds and tests the software, exercises the public container and starts a disposable private stack. The separate Publish public demo workflow deploys only the browser edition. The hosted smoke test is gated to the CI hostname ci.invalid. Confirm this workflow succeeds on the intended Linux runner.
- Set a monitoring and rollback plan, request limits and resource budgets. Run organization-specific validation and security review. No live site or external account is created by packaging.
