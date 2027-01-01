"""Email OTP sign-in for ordinary learners, using the existing verified user identity."""
import hashlib
import hmac
import os
import re
import secrets
import uuid

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, session, url_for)
import db
import emails

bp = Blueprint("email_login", __name__, url_prefix="/auth/email")
TTL_MINUTES = 10
MAX_GUESSES = 5
REMEMBER_DAYS = 30
REMEMBER_SCHEMA = """
CREATE TABLE IF NOT EXISTS email_login_remembered_sessions (
    token_hash TEXT PRIMARY KEY,
    email_key TEXT NOT NULL,
    child_slug TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS email_login_remembered_expiry_idx
    ON email_login_remembered_sessions(expires_at);
"""
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,63}", re.ASCII)
SCHEMA = """
CREATE TABLE IF NOT EXISTS email_login_challenges (
    id UUID PRIMARY KEY,
    email_key TEXT NOT NULL,
    network_key TEXT NOT NULL,
    email TEXT,
    code_hash TEXT,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    delivered BOOLEAN NOT NULL DEFAULT false,
    attempts INTEGER NOT NULL DEFAULT 0,
    consumed_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS email_login_issued_idx ON email_login_challenges(issued_at);
CREATE INDEX IF NOT EXISTS email_login_email_idx ON email_login_challenges(email_key,issued_at);
CREATE INDEX IF NOT EXISTS email_login_network_idx ON email_login_challenges(network_key,issued_at);
"""

def admin_emails():
    return current_app.extensions["email_login_admins"]()

def enabled():
    if os.environ.get("EMAIL_OTP_ENABLED", "1").strip().lower() not in ("1", "true", "yes"):
        return False
    if not db.db_enabled() or not emails.otp_email_enabled():
        return False
    if current_app.secret_key in (None, "", "dev-secret-ganti-di-produksi") or len(current_app.secret_key) < 32:
        return False
    if os.environ.get("VERCEL_ENV") == "preview":
        from grammar_academy import preview_database_verified
        if not preview_database_verified():
            return False
    return True

def csrf():
    return session.setdefault("email_login_csrf", secrets.token_urlsafe(32))

def check_csrf():
    expected = session.get("email_login_csrf")
    supplied = request.form.get("csrf", "")
    if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
        abort(403)

def destination(value):
    return value if value == "grammar" else "account"

def normalize(value):
    value = value.strip().lower()
    if len(value) > 254 or not EMAIL_PATTERN.fullmatch(value):
        return None
    local, domain = value.rsplit("@", 1)
    if len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in value or any(
        not part or len(part)>63 or part.startswith("-") or part.endswith("-") for part in domain.split(".")
    ):
        return None
    return value

def digest(purpose, *parts):
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    data = ("hb-email-login-v1:" + purpose + ":" + ":".join(str(p) for p in parts)).encode()
    return hmac.new(key, data, hashlib.sha256).hexdigest()

def create_remembered_session(email, child):
    """A 30-day, server-revocable token for a verified family owner only."""
    if not child or email in admin_emails():
        return None
    token = secrets.token_urlsafe(32)
    with db._conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(38261111)")
        cur.execute(REMEMBER_SCHEMA)
        cur.execute("DELETE FROM email_login_remembered_sessions WHERE expires_at <= now()")
        cur.execute("""
            INSERT INTO email_login_remembered_sessions(token_hash,email_key,child_slug,expires_at)
            SELECT %s,%s,slug,now()+make_interval(days => %s) FROM children
            WHERE slug=%s AND lower(trim(owner_email))=%s
            RETURNING token_hash
        """, (digest("remember",token),digest("email",email),REMEMBER_DAYS,child,email))
        return token if cur.fetchone() else None

def enforce_remembered_session():
    """Absolute expiry and revocation are checked on the server, not just in a cookie."""
    token = session.get("otp_remember_token")
    if not token or request.endpoint == "static":
        return
    email = (session.get("user") or {}).get("email","").strip().lower()
    valid = False
    if email and email not in admin_emails() and db.db_enabled():
        try:
            with db._conn() as conn, conn.cursor() as cur:
                cur.execute("""
                    SELECT EXISTS(
                        SELECT 1 FROM email_login_remembered_sessions r
                        JOIN children c ON c.slug=r.child_slug
                        WHERE r.token_hash=%s AND r.email_key=%s
                          AND lower(trim(c.owner_email))=%s
                          AND r.revoked_at IS NULL AND r.expires_at>now()
                    )
                """, (digest("remember",token),digest("email",email),email))
                valid = bool(cur.fetchone()[0])
        except Exception:
            current_app.logger.warning("Remembered login verification failed")
    if not valid:
        session.clear()

def revoke_current_remembered_session():
    token = session.get("otp_remember_token")
    if not token:
        return
    try:
        with db._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                UPDATE email_login_remembered_sessions SET revoked_at=now()
                WHERE token_hash=%s AND revoked_at IS NULL
            """, (digest("remember",token),))
    except Exception:
        current_app.logger.warning("Remembered login revocation failed")

def issue(email, network):
    """Serialize issuance across workers; rate limits survive cookie deletion."""
    challenge = str(uuid.uuid4())
    code = f"{secrets.randbelow(1000000):06d}"
    email_key = digest("email",email)
    network_key = digest("network",network or "unknown")
    with db._conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(38261110)")
        cur.execute(SCHEMA)
        # Only ephemeral OTP records are removed; user accounts and learning data are untouched.
        cur.execute("DELETE FROM email_login_challenges WHERE issued_at < now() - interval '48 hours'")
        cur.execute("""
            SELECT count(*) FILTER (WHERE issued_at > now()-interval '15 minutes'),
                   count(*) FILTER (WHERE email_key=%s AND issued_at > now()-interval '15 minutes'),
                   count(*) FILTER (WHERE email_key=%s),
                   count(*) FILTER (WHERE email_key=%s AND issued_at > now()-interval '60 seconds'),
                   count(*) FILTER (WHERE network_key=%s AND issued_at > now()-interval '15 minutes'),
                   count(*)
            FROM email_login_challenges WHERE issued_at > now()-interval '24 hours'
        """, (email_key,email_key,email_key,network_key))
        short, email_short, email_day, cooldown, network_short, total = cur.fetchone()
        if cooldown or email_short >= 3 or email_day >= 8 or short >= 40 or network_short >= 15 or total >= 150:
            return None, None
        cur.execute("""
            INSERT INTO email_login_challenges(id,email_key,network_key,email,code_hash,expires_at)
            VALUES (%s,%s,%s,%s,%s,now()+interval '10 minutes')
        """, (challenge,email_key,network_key,email,digest("code",challenge,email,code)))
    return challenge,code

def finish_delivery(challenge, ok):
    with db._conn() as conn, conn.cursor() as cur:
        if ok:
            cur.execute("UPDATE email_login_challenges SET delivered=true WHERE id=%s AND consumed_at IS NULL AND expires_at>now()", (challenge,))
        else:
            cur.execute("UPDATE email_login_challenges SET consumed_at=now(),code_hash=NULL,email=NULL WHERE id=%s", (challenge,))

def verify(challenge, code):
    """Atomic, one-use verification and account creation (never grants admin access)."""
    if not challenge:
        return None
    try:
        challenge = str(uuid.UUID(challenge))
    except (ValueError, TypeError, AttributeError):
        return None
    with db._conn() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT email,code_hash,attempts,delivered,consumed_at,expires_at>now()
            FROM email_login_challenges WHERE id=%s FOR UPDATE
        """, (challenge,))
        row = cur.fetchone()
        if not row:
            return None
        email, code_hash, attempts, delivered, consumed, unexpired = row
        if not email or not code_hash or not delivered or consumed or not unexpired or attempts >= MAX_GUESSES:
            return None
        if email in admin_emails():
            return None
        if not hmac.compare_digest(code_hash, digest("code",challenge,email,code)):
            if attempts+1 >= MAX_GUESSES:
                cur.execute("UPDATE email_login_challenges SET attempts=attempts+1,consumed_at=now(),email=NULL,code_hash=NULL WHERE id=%s", (challenge,))
            else:
                cur.execute("UPDATE email_login_challenges SET attempts=attempts+1 WHERE id=%s",(challenge,))
            return None
        # Do not replace an existing Google name, avatar, account, or enrollments.
        cur.execute("SELECT email,name,picture FROM users WHERE lower(trim(email))=%s ORDER BY id LIMIT 2", (email,))
        users = cur.fetchall()
        if len(users)>1:
            return None  # Ambiguous case-variant legacy accounts require admin review.
        cur.execute("SELECT slug,name FROM children WHERE lower(trim(owner_email))=%s ORDER BY slug LIMIT 2", (email,))
        children = cur.fetchall()
        child_slug = children[0][0] if len(children)==1 else None
        if users:
            user_email,name,picture = users[0]
        else:
            cur.execute("INSERT INTO users(email,name,picture) VALUES (%s,%s,'') ON CONFLICT (email) DO NOTHING RETURNING email,name,picture",
                        (email,children[0][1] if child_slug else "Peserta"))
            user=cur.fetchone()
            if not user:
                cur.execute("SELECT email,name,picture FROM users WHERE email=%s",(email,))
                user=cur.fetchone()
            user_email,name,picture=user
        cur.execute("UPDATE email_login_challenges SET consumed_at=now(),code_hash=NULL,email=NULL WHERE id=%s",(challenge,))
        return {"email":user_email,"name":name or "Peserta","picture":picture or ""},child_slug

@bp.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Robots-Tag"]="noindex, nofollow"
    return response

@bp.post("/request")
def request_code():
    check_csrf()
    if session.get("user"):
        return redirect(url_for("account"))
    target = destination(request.form.get("next"))
    if not enabled():
        flash("Login email belum tersedia. Silakan lanjutkan dengan Google.", "error")
        return redirect(url_for("login",next=target))
    email=normalize(request.form.get("email",""))
    if not email:
        flash("Periksa kembali alamat emailmu.", "error")
        return redirect(url_for("login",next=target))
    if email in admin_emails():
        # Admins are explicitly restricted to the existing Google login.
        flash("Kode belum berhasil dikirim. Coba lagi nanti atau gunakan Google.", "error")
        return redirect(url_for("login",next=target))
    try:
        # The domain-free Gmail relay is a family pilot only. The independent
        # Apps Script allowlist provides a second restriction on delivery.
        if emails.otp_relay_selected():
            with db._conn() as conn,conn.cursor() as cur:
                cur.execute("SELECT EXISTS(SELECT 1 FROM children WHERE lower(trim(owner_email))=%s)",(email,))
                if not cur.fetchone()[0]:
                    flash("Kode belum berhasil dikirim. Coba lagi nanti atau gunakan Google.","error")
                    return redirect(url_for("login",next=target))
        challenge,code=issue(email,request.remote_addr)
        if challenge:
            # Never put the code in the cookie, response, logs or URL.
            ok=emails.send_login_code(email,code)
            finish_delivery(challenge,ok)
            if ok:
                session["email_login_challenge"]=challenge
                session["email_login_destination"]=target
                session["email_login_remember"]=request.form.get("remember_device")=="1"
                flash("Kode telah dikirim. Periksa kotak masuk atau spam.", "success")
                return redirect(url_for("email_login.verify_code"))
        else:
            flash("Tunggu minimal 60 detik sebelum meminta kode lagi.", "error")
            if session.get("email_login_challenge"):
                return redirect(url_for("email_login.verify_code"))
            return redirect(url_for("login",next=target))
    except Exception:
        current_app.logger.warning("Email login request failed")
    flash("Kode belum berhasil dikirim. Coba lagi nanti atau gunakan Google.", "error")
    return redirect(url_for("login",next=target))

@bp.route("/verify",methods=["GET","POST"])
def verify_code():
    if session.get("user"):
        return redirect(url_for("account"))
    challenge=session.get("email_login_challenge")
    target=destination(session.get("email_login_destination"))
    if not enabled() or not challenge:
        return redirect(url_for("login",next=target))
    if request.method=="POST":
        check_csrf()
        code=request.form.get("code","").strip()
        result=None
        if re.fullmatch(r"[0-9]{6}",code):
            try:
                result=verify(challenge,code)
            except Exception:
                current_app.logger.warning("Email login verification failed")
        if result:
            user,child=result
            remember=bool(session.get("email_login_remember")) and bool(child)
            session.clear()
            session["user"]=user
            # Never persist Google/admin or unverified/non-family sessions.
            session.permanent=False
            if remember:
                try:
                    device_token=create_remembered_session(user["email"].strip().lower(),child)
                    if device_token:
                        session["otp_remember_token"]=device_token
                        session.permanent=True
                except Exception:
                    current_app.logger.warning("Remembered login creation failed")
                    flash("Masuk berhasil. Opsi tetap masuk belum tersedia pada sesi ini.","error")
            flash(f"Selamat datang, {user['name']}!", "success")
            if target=="grammar":
                from grammar_academy import FAMILY
                return redirect(url_for("grammar.home",child=child) if child in FAMILY else url_for("grammar.home"))
            return redirect(url_for("learninghub_child",slug=child) if child else url_for("account"))
        flash("Kode tidak cocok, sudah kedaluwarsa, atau telah digunakan. Coba lagi atau minta kode baru.", "error")
    return render_template("login_otp.html",otp_csrf=csrf(),login_destination=target,active="login")
