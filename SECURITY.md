# HealthAnalytics pilot security

This release is for a small, invitation-only pilot with synthetic or approved de-identified data. Keep identifiable patient data and unapproved health records out of the service. This software has no clinical validation, security certification or guarantee of anonymization.

## Boundaries

- GitHub Pages serves synthetic samples and a browser-only file reader. Files selected there are processed in a tab-local worker. The browser still requests application code and scientific packages from the site. Clear the file or reload the tab when finished. Manage downloaded reports separately.
- The hosted Python service uses separate accounts, a separate hostname and a private database. Registration requires a 24-hour, email-bound, single-use operator code. Project invitations grant membership separately. Choosing **Upload to project** stores the original file before column mapping. Remove sensitive content before upload.
- Hosted requests use a secure, HTTP-only host cookie. State changes require the dashboard request header and check browser origin information. APIs do not enable cross-origin access. Signing out revokes the account’s existing sessions.
- Passwords are hashed with scrypt. Account recovery uses a separate single-use operator code with a 15-minute lifetime. Verify identities before issuing codes. Deliver codes over a trusted channel.
- The server checks project permissions for files and versions. Project members can download the originals. Only share a project with people authorized to see its contents. Use the least privileged role.
- File content is encrypted with the operator’s Fernet key. Database operators can read metadata. Administrators who control both the deployment secrets and storage can decrypt the files. The service does not provide end-to-end encryption.
- The [operator guide](DEPLOYMENT.md) covers storage limits, recovery, revocation, retention, backups and deployment. The Railway pilot uses an in-memory worker queue and request throttling within the single instance. Enforce additional rate limits at the edge for a larger service.

## Verification

The automated checks use synthetic fixtures. Run these commands from the repository root in a disposable environment with dependencies, Chrome and the production frontend build installed.

~~~sh
python -m pytest -q tests
python scripts/verify_private.py
npm --prefix frontend audit
python -m pip_audit -r requirements.txt
python -m bandit -r app.py backend analytics private.py manage.py serve.py
~~~

Use a separate tooling environment for pip-audit and Bandit. [Release checks](.github/workflows/checks.yml) also exercise migrations, PostgreSQL storage and a Celery worker in a disposable Compose environment.

The private tests cover one-time code reuse, expiry, revocation, wrong-email rejection, invalid requests, secure cookies, logged-out access, cross-project isolation, encrypted objects, storage limits, session revocation and reopening saved results. The HTTPS browser test uses a temporary loopback server with a temporary self-signed certificate. It does not test the cloud hostname or its certificate.

## Dependency advisory under review

The release audit reported [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) for the transitive Pillow package. The advisory listed no patched release at the time of review. The application does not use the affected ImageMath operations. The importer accepts tabular data and rejects standalone images. Keep monitoring the advisory, update when a fix is available and rerun the checks. Do not suppress the finding.

## Reporting and response

Contact the deployment operator privately. Exclude patient data, credentials, invitation codes and private reports. Include the affected release, feature, time and a description using synthetic data. If exposure is suspected, suspend affected access, preserve restricted audit records, assess scope, follow the organization’s response process and validate recovery before reopening. Never replace an encryption key without a tested recovery and migration plan.

Automated checks do not replace an independent security review, a restore drill or an assessment of the deployment’s privacy obligations.
