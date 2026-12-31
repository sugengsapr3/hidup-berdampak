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
2. Admin opens `/grammar/admin` and imports
   `English_Grammar_Mastery_Academy_A1-C2_Paket_Lengkap_192_Bab_1920_Soal.zip`.
   The importer validates 6 levels, 192 chapters and 1,920 questions (2 easy /
   4 medium / 4 hard per chapter), parses JSON only, and saves content privately
   in Neon. It does not execute uploaded HTML or expose the bank/answer keys
   in this public repository. Identical re-imports are safe, changed curricula
   need a versioned migration.
3. Register a test public user (pending) and confirm restricted lesson and
   result endpoints. Activate with an explicitly verified Rp10,000 payment
   reference (use synthetic test reference in preview only). Duplicate payment
   reference must not extend access; expired memberships must block access;
   a renewal extends remaining time by one calendar year.
4. Test each family profile (admin and matching existing Google account) and
   ensure other accounts cannot access its lessons or results. Submit a real
   10-question CBT, check score and per-level/difficulty breakdown on the
   Academy and existing Parent Dashboard; retry the same submission to verify
   idempotency. Test timed submission and remedial, then retake full CBT.
   Remedial does not change the full-test grade. Verify no public learner score
   appears on the family dashboard.
5. Review on mobile, and test old CBT result flow unchanged. Only then merge
   after UAT and import the real ZIP once into production.

## Subscription policy

Rp10,000 for 12 months, no auto-renewal. Registration is free, but public
participants cannot access protected materials until an admin verifies
payment received and records a unique receipt reference in the admin screen.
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
