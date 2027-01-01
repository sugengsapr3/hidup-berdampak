# English Grammar Mastery Academy

Dedicated module at `/grammar/`, available through the Resources menu, account
page and each family Learning Hub. All public learners use Google sign-in and
explicit enrollment; existing verified family owner accounts and admins can
enroll four separate family profiles at no charge. No public user can select
another learner's identity.

## Release checklist (preview before main)

1. Deploy the feature branch on Vercel Preview, using a **separate Neon preview
   database**, application SECRET_KEY and Google OAuth configuration. Do not
   point preview tests at production student data. Existing `children` and
   `learning_results` schema must be present for family verification and scores.
   Preview Grammar routes fail closed if the configured DATABASE_URL does not
   match the designated preview endpoint/database fingerprint in
   `grammar_academy/__init__.py`. The read-only `/grammar/preview-status`
   endpoint reports verification and aggregate curriculum counts without
   student data or connection secrets; it is disabled in production. Update
   the fingerprint if the approved Neon preview endpoint changes.
2. Admin opens `/grammar/admin` and imports
   `English_Grammar_Mastery_Academy_A1-C2_Paket_Lengkap_192_Bab_1920_Soal.zip`.
   The importer validates 6 levels, 192 chapters and 1,920 questions (2 easy /
   4 medium / 4 hard per chapter), parses JSON only, and saves content privately
   in Neon. It does not execute uploaded HTML or expose the bank/answer keys
   in this public repository. Identical re-imports are safe, changed curricula
   need a versioned migration.
3. Register a test public user (pending) and confirm restricted lesson and
   result endpoints. Test both monthly Rp10,000 and annual Rp100,000 plans using synthetic references
   only in the isolated UAT environment. Duplicate references and stale plan
   approvals must not extend access. Cancellation blocks new activation until a
   participant selects a plan again, without truncating paid access. Expired
   memberships must block access; verified renewal extends remaining time by
   one calendar month or year according to the plan.
4. Test each family profile (admin and matching existing Google account) and
   ensure other accounts cannot access its lessons or results. Submit a real
   10-question CBT, check score and per-level/difficulty breakdown on the
   Academy and existing Parent Dashboard; retry the same submission to verify
   idempotency. Test timed submission and remedial, then retake full CBT.
   Remedial updates the chapter practice score derived from persisted remaining
   questions, including after signing out and in again. It does not change
   the full-test grade or count as a full-CBT pass. Verify no public learner score
   appears on the family dashboard.
5. Review on mobile, and test old CBT result flow unchanged. Only then merge
   after UAT and import the real ZIP once into production.

## Subscription policy

Rp10,000/month or Rp100,000/year (Rp20,000 annual savings), cancel anytime.
No automatic renewal or automatic charge. Participants can select/change plans
or cancel on their own Academy page. Cancellation stops future renewal and
keeps previously paid access until its expiry; progress is preserved.
Registration is free, but public participants cannot access protected
materials until an admin verifies payment and records a unique receipt reference
in the admin screen. A changed plan never shortens already-paid access.
The v1 preview pricing migration preserves existing payment amounts and
expiry dates, labeling any prior payment as legacy_annual.
The payment ledger is private. Automatic Midtrans checkout, payment webhooks,
receipts/refunds and public payment instructions are deliberately **not**
enabled in this release; configure and verify these before a commercial
launch if automated payment is desired. No fallback grants paid access.

## Data and access

Neon tables: `grammar_members`, `grammar_payments`, `grammar_curriculum`,
`grammar_progress`, `grammar_attempts`. The family full-CBT score, difficulty
and subject breakdown are committed in the same transaction to Learning Hub.
Academy passes at 80% and mastery at 90%; general Parent Dashboard maintains
its existing 75% analytics target. The Academy tracks best and last full-CBT
scores and unresolved questions separately. Public member registration and
CBT histories are restricted to that user or designated administrator.

### Production Phase 1: family only
Production defaults to family-only access. Public signup, paid activation and public CBT routes remain closed; pricing is hidden. Explicitly set `GRAMMAR_PUBLIC_ENROLLMENT_ENABLED=1` only after approval and commercial readiness. Preview retains the subscription test flow. For production, import the validated curriculum and create family memberships without transferring preview attempts or results.
