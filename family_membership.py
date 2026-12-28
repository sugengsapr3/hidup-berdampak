"""Family Membership V1 — isolated, explicitly enabled QAS registration and profiles."""
import base64
import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import urlencode, urlsplit

import psycopg
import requests
from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template,
    request, session, url_for,
)

import family_store as store

bp = Blueprint("family_membership", __name__, url_prefix="/keluarga")
CONSENT_VERSION = "qas-2026-12-28"
GRADES = {
    "PAUD": "PAUD", "TK": "TK",
    **{f"SD{i}": f"SD kelas {i}" for i in range(1, 7)},
    **{f"SMP{i}": f"SMP kelas {i}" for i in range(7, 10)},
    **{f"SMA{i}": f"SMA kelas {i}" for i in range(10, 13)},
    "OTHER": "Lainnya",
}
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


def _oauth_config():
    origin = os.environ.get("FAMILY_PUBLIC_ORIGIN", "").rstrip("/")
    parsed = urlsplit(origin)
    client_id = os.environ.get("FAMILY_GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("FAMILY_GOOGLE_CLIENT_SECRET", "").strip()
    if (
        parsed.scheme != "https" or not parsed.netloc or parsed.path or parsed.query
        or parsed.fragment or parsed.username or parsed.password or not client_id or not client_secret
    ):
        raise store.FamilyConfigurationError("Family QAS OAuth requires a dedicated HTTPS origin and client.")
    return client_id, client_secret, origin + url_for(".google_callback")


@bp.before_request
def _preview_gate():
    if not store.preview_enabled():
        abort(404)
    # The legacy app has a development fallback secret. Never use it with family data.
    key = os.environ.get("SECRET_KEY", "")
    if len(key) < 32 or current_app.secret_key != key:
        abort(503)
    try:
        store.database_url()
    except store.FamilyConfigurationError:
        abort(503)
    if request.content_length is not None and request.content_length > 16_384:
        abort(413)


@bp.after_request
def _private_response(response):
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'none'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; form-action 'self' https://accounts.google.com; "
        "frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    return response


@bp.errorhandler(psycopg.Error)
def _database_unavailable(_error):
    # Do not log connection strings or submitted child data.
    current_app.logger.warning("Family QAS database request unavailable")
    return _page("unavailable"), 503


def _csrf():
    if not session.get("family_csrf"):
        session["family_csrf"] = secrets.token_urlsafe(32)
    return session["family_csrf"]


def _require_csrf():
    token = session.get("family_csrf")
    posted = request.form.get("csrf", "")
    if not isinstance(token, str) or not token or not hmac.compare_digest(token.encode(), posted.encode()):
        abort(400)


def _identity():
    user = session.get("family_identity")
    if not isinstance(user, dict):
        return None
    try:
        age = time.time() - float(user["signed_in_at"])
        if not (0 <= age <= 43200):
            return None
        if not isinstance(user["subject"], str) or not user["subject"] or not user["email"]:
            return None
    except (KeyError, TypeError, ValueError):
        return None
    return user


def _page(screen, **kwargs):
    return render_template(
        "family/portal.html", screen=screen, csrf=_csrf(),
        identity=_identity(), grades=GRADES, **kwargs,
    )


def _profile_values():
    name = request.form.get("name", "").strip()
    grade = request.form.get("grade", "")
    return (name, grade) if 1 <= len(name) <= 60 and grade in GRADES else None


@bp.get("")
@bp.get("/")
def landing():
    if _identity():
        return redirect(url_for(".dashboard"))
    return _page("landing")


@bp.get("/auth/google")
def google_login():
    try:
        client_id, _, callback = _oauth_config()
    except store.FamilyConfigurationError:
        return _page("unavailable"), 503
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    session.pop("family_identity", None)
    session.pop("family_csrf", None)
    session["family_oauth"] = {"state": nonce, "verifier": verifier, "issued_at": time.time()}
    return redirect(AUTH_URL + "?" + urlencode({
        "client_id": client_id, "redirect_uri": callback, "response_type": "code",
        "scope": "openid email profile", "state": nonce, "prompt": "select_account",
        "code_challenge": challenge, "code_challenge_method": "S256",
    }))


@bp.get("/auth/google/callback")
def google_callback():
    flow = session.pop("family_oauth", None)
    state = request.args.get("state", "")
    # OAuth state is one-use within the current signed session, short lived, and paired with PKCE.
    if not isinstance(flow, dict):
        abort(400)
    try:
        if (
            not isinstance(flow["state"], str) or not state
            or not hmac.compare_digest(flow["state"].encode(), state.encode())
            or not 0 <= time.time() - float(flow["issued_at"]) <= 600
        ):
            abort(400)
        verifier = flow["verifier"]
    except (KeyError, TypeError, ValueError):
        abort(400)
    if request.args.get("error") or not request.args.get("code"):
        flash("Login dibatalkan. Silakan coba lagi.")
        return redirect(url_for(".landing"))
    try:
        client_id, client_secret, callback = _oauth_config()
        token_response = requests.post(TOKEN_URL, data={
            "code": request.args["code"], "client_id": client_id, "client_secret": client_secret,
            "redirect_uri": callback, "grant_type": "authorization_code", "code_verifier": verifier,
        }, timeout=12, allow_redirects=False)
        if token_response.status_code != 200:
            raise ValueError("Token exchange failed")
        token = token_response.json().get("access_token")
        if not isinstance(token, str) or not token:
            raise ValueError("No access token")
        info_response = requests.get(USERINFO_URL, headers={"Authorization": "Bearer " + token},
                                     timeout=12, allow_redirects=False)
        if info_response.status_code != 200:
            raise ValueError("Userinfo failed")
        info = info_response.json()
        subject, email = info.get("sub"), info.get("email")
        if not (
            isinstance(subject, str) and 1 <= len(subject) <= 255
            and isinstance(email, str) and 3 <= len(email) <= 254
            and info.get("email_verified") is True
        ):
            raise ValueError("Google identity not verified")
    except (requests.RequestException, ValueError, TypeError, AttributeError, store.FamilyConfigurationError):
        flash("Login Google tidak berhasil. Gunakan akun dengan email terverifikasi.")
        return redirect(url_for(".landing"))
    # Separate from legacy session["user"]; no write to existing user/child tables.
    session["family_identity"] = {
        "subject": subject, "email": email,
        "name": str(info.get("name") or "")[:80], "signed_in_at": time.time(),
    }
    session.pop("family_csrf", None)
    return redirect(url_for(".dashboard"))


@bp.post("/keluar")
def logout():
    _require_csrf()
    for key in ("family_identity", "family_csrf", "family_oauth"):
        session.pop(key, None)
    return redirect(url_for(".landing"))


@bp.route("/daftar", methods=["GET", "POST"])
def register():
    user = _identity()
    if not user:
        return redirect(url_for(".landing"))
    if store.get_family(user["subject"]):
        return redirect(url_for(".dashboard"))
    if request.method == "POST":
        _require_csrf()
        name = request.form.get("parent_name", "").strip()
        if not 2 <= len(name) <= 80 or request.form.get("consent") != "yes":
            return _page("register", error="Isi nama orang tua dan konfirmasi persetujuan QAS."), 400
        store.register_family(user["subject"], user["email"], name, CONSENT_VERSION)
        return redirect(url_for(".dashboard"), code=303)
    return _page("register")


@bp.get("/dashboard")
def dashboard():
    user = _identity()
    if not user:
        return redirect(url_for(".landing"))
    family = store.get_family(user["subject"])
    if not family:
        return redirect(url_for(".register"))
    students = store.list_students(user["subject"])
    return _page("dashboard", family=family, students=students)


@bp.post("/anak")
def add_student():
    user = _identity()
    if not user:
        abort(401)
    _require_csrf()
    values = _profile_values()
    if not values:
        flash("Nama panggilan atau jenjang belum valid.")
        return redirect(url_for(".dashboard"), code=303)
    if not store.add_student(user["subject"], *values):
        abort(404)
    flash("Profil anak berhasil ditambahkan.")
    return redirect(url_for(".dashboard"), code=303)


@bp.post("/anak/<uuid:student_id>/ubah")
def update_student(student_id):
    user = _identity()
    if not user:
        abort(401)
    _require_csrf()
    values = _profile_values()
    if not values:
        flash("Nama panggilan atau jenjang belum valid.")
        return redirect(url_for(".dashboard"), code=303)
    if not store.update_student(user["subject"], student_id, *values):
        abort(404)
    flash("Profil anak berhasil diperbarui.")
    return redirect(url_for(".dashboard"), code=303)


@bp.post("/anak/<uuid:student_id>/hapus")
def delete_student(student_id):
    user = _identity()
    if not user:
        abort(401)
    _require_csrf()
    if request.form.get("confirm") != "yes":
        abort(400)
    if not store.delete_student(user["subject"], student_id):
        abort(404)
    flash("Profil anak berhasil dihapus.")
    return redirect(url_for(".dashboard"), code=303)
