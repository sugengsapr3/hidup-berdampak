# Passwordless email sign-in

The global login page has one email field, a primary action and Google login
as an alternative. Ordinary users do not need a separate registration page:
the first successful six-digit code creates the missing user record. Existing
user names, pictures, course access, and family profile ownership are unchanged.
A verified family owner arriving from Grammar Academy goes directly to their
Academy profile; from the general login screen they go to the Learning Hub.

## Configuration / release

- Keep Google OAuth as configured, including the administrator sign-in.
- In Vercel Preview configure a **separate sending-only Resend API key**
  as `OTP_RESEND_API_KEY` (or use the existing `RESEND_API_KEY` only if approved for
  the environment). Set `OTP_EMAIL_FROM` to an address on a verified sender
  domain controlled by Hidup Berdampak. Do not expose secrets in logs or Git.
  The existing purchase notification sender is unchanged.
- Email login remains disabled when the sender, API key, database, or
  sufficiently long SECRET_KEY is missing; `EMAIL_OTP_ENABLED=0` also disables it.
  Preview additionally requires the approved isolated Neon DB fingerprint.
- Requesting an OTP creates the private transient challenge table automatically.
  Codes are HMAC-protected and browser-bound, expire after ten minutes, and are
  single-use. Five wrong guesses lock a challenge. Rate limits: one send per
  email per 60 seconds, three per 15 minutes/eight per 24 hours; 15 per network
  per 15 minutes, 40 global per 15 minutes and 150 global per 24 hours. Reassess
  the global pilot limits before public commercial launch. Transient challenge
  records older than 48 hours are purged on subsequent issuance.
- Admin identities are not allowed to authenticate with email OTP.
- Before release: verify actual receipt in a test inbox controlled by the user,
  verify login and family role with each authorized learner, check old Google
  login and existing CBT flows, then merge and configure production separately.
  Do not generate fake student scores or send unsolicited OTPs to children.
