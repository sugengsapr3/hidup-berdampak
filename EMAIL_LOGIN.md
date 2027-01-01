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
- Family owners can opt in to a persistent, private-device session for up to
  30 days. The checkbox is off by default; verification of a new OTP is still
  required before a session is established. The signed Secure, HttpOnly cookie
  contains a random token, not a code. Only its keyed hash is stored in Neon.
  The server checks the fixed expiration, revocation and current profile
  ownership on authenticated requests. Logout revokes the token and clears the
  cookie; closing the browser without logging out keeps an opted-in session
  active until expiration. Other OTP, Google and administrator sign-ins remain
  non-persistent. Clear the browser cookie or sign out on shared devices.
- Before release: verify actual receipt in a test inbox controlled by the user,
  verify login and family role with each authorized learner, check old Google
  login and existing CBT flows, then merge and configure production separately.
  Do not generate fake student scores or send unsolicited OTPs to children.


## Free family pilot: Gmail sender via Apps Script

Use a separate Apps Script project owned by the approved dedicated Gmail sender.
Install `integrations/gmail_otp_relay.gs`, manually run `setupRelay` as that
owner and approve **send mail only**. It generates a private shared secret in
Script Properties without logging it. In project settings, set
`OTP_ALLOWED_RECIPIENTS` to the approved family pilot email(s), starting with one.
Deploy as Web app, execute as the owner, access Anyone (the endpoint itself
still requires a time-limited HMAC signature, non-replayed nonce and exact
recipient allowlist; no anonymous sends). Copy the /exec URL and
`OTP_RELAY_SECRET` privately into the Vercel Preview environment as
`OTP_APPS_SCRIPT_URL` and sensitive `OTP_APPS_SCRIPT_SECRET`. Never commit
the secret, email list or credentials. Redeploy Preview. The relay is limited
to 30 delivery attempts/24h, 8 per recipient, 3/15 min and 60s cooldown,
plus the provider quota. The site also restricts the relay to existing family
profile owner emails. Google sign-in and Resend purchase emails are unchanged.
If configuration is incomplete or delivery fails, OTP authentication is denied.
For the approved Phase 1 family-only production release, configure the sending relay in Production separately; preserve the existing family-owner database restriction and independent relay allowlist. Do not enable public OTP or use this pilot for commercial bulk email. Public signup/activation remains disabled.
