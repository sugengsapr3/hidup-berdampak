# Family Membership V1 — Phase 02 QAS

Scope: registration via Google, one parent/wali account per family, and multiple editable child profiles. **No production payments, membership entitlement, or shared CBT access yet.** The price Rp10.000/year is the planned price only. Use dummy child profiles in QAS.

## Deploy safely
1. Keep feature/family-membership-v1 as the development branch. Do not merge to main yet.
2. Create a dedicated Neon QAS project/database, not a copy of or connection to live family data. Do not reuse the legacy DATABASE_URL. The code rejects an identical DB target (including Neon pooler variant), but the operator must verify actual separation.
3. Obtain a stable HTTPS Vercel Preview URL and use branch-specific Preview environment variables only:
   - FAMILY_MEMBERSHIP_ENABLED=1
   - FAMILY_QAS_DB_CONFIRMED=1 (only after verifying isolation)
   - FAMILY_DATABASE_URL (dedicated Neon QAS connection string)
   - SECRET_KEY (strong random secret at least 32 characters, separate from production)
   - FAMILY_PUBLIC_ORIGIN (exact stable HTTPS origin, no route)
   - FAMILY_GOOGLE_CLIENT_ID and FAMILY_GOOGLE_CLIENT_SECRET (dedicated test OAuth web application).
4. In Google Cloud Console, register the exact authorized redirect URI: FAMILY_PUBLIC_ORIGIN + /keluarga/auth/google/callback. Add test users if the Google consent screen is in testing mode.
5. Run the migration against the verified QAS database with the QAS environment loaded securely: `python -m family_store init-qas`. Never run this using production variables. This migration is explicit and idempotent; the web request path does not run DDL.
6. Redeploy the branch preview after configuration. Open /keluarga/ and log in using a designated test Google account. The family routes respond 404 if disabled or VERCEL_ENV is production. They fail closed when QAS DB isolation or strong session secret configuration is missing. If preview deployment protection is enabled, authorized testers must be able to complete the Google redirect.
7. Register one family, add six dummy students, edit/remove profiles, and sign out. Repeat with a second Google test account; confirm cross-family profile mutations return 404.
8. Do not enable production or promote this branch until later payment/entitlement, privacy/consent, security review, and UAT gates are completed.

Secrets never belong in GitHub, chat, screenshots, or client JavaScript.

## Local tests
Install app requirements in an isolated environment:
```
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_family_membership.py' -v
```
The 12 tests use Flask's test client and mocked persistence/OAuth responses. They exercise the disabled/production gate, ownership checks at the route/store boundary, CSRF, consent, six child profiles, OAuth state/PKCE and verified identity, and logout isolation.

Optional SQL contract test (requires Node.js and Python on PATH):
```
npm install --no-save --no-package-lock @electric-sql/pglite@0.6.4
node tests/test_family_sql.mjs
```
This tests the exact SQL statements in family_store.py plus the migration in an in-memory PostgreSQL WASM engine. It is not a live Neon/psycopg test. Real OAuth, Neon and Vercel Preview integration remain QAS UAT tasks.

## Isolation and limitations
- New module family_membership.py and family_store.py. The legacy app only registers the blueprint. No legacy login session writes or legacy child/CBT data access from new routes.
- New tables prefixed hb_ in a dedicated database. All profile reads and mutations constrain authenticated Google subject to the owning family.
- QAS consent only authorizes test data use; it is not the final privacy policy, terms, or parental consent process.
- No entitlement is granted by registering, and there are no payment/CBT links. Future Phase 03–05 will implement server-side entitlement and shared CBT.
- Before public launch add production-grade auth/session review, rate limits, data-account deletion and policy flows, audit logging, payment verification/idempotency, separate content catalog and security/scale test. Do not expose legacy family CBT as a paid public service.
