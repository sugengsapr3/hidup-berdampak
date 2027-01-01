"""Passwordless authentication tests; no real emails, no production database."""
import os
import re
import tempfile
from pathlib import Path
import pytest

import app as module
import db
import email_login as otp
import emails

@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("VERCEL_ENV",raising=False)
    monkeypatch.setenv("EMAIL_OTP_ENABLED","1")
    monkeypatch.setattr(db,"DATABASE_URL","postgresql://example.invalid/neondb")
    monkeypatch.setattr(emails,"otp_email_enabled",lambda: True)
    monkeypatch.setattr(emails,"otp_relay_selected",lambda: False)
    monkeypatch.setattr(module,"ADMIN_EMAILS",["admin@example.test"])
    module.app.config.update(TESTING=True,SECRET_KEY="synthetic-test-secret-32-chars-only")
    return module.app.test_client()

def token(client):
    # Parse the CSRF token rendered into the actual HTML form.
    page=client.get("/login")
    assert page.status_code==200
    m=re.search(r'name="csrf" value="([^"]+)"',page.get_data(as_text=True))
    assert m
    return m[1]

def test_login_form_and_disabled(client,monkeypatch):
    assert 'type="submit" class="btn btn-gold"' in client.get("/login").get_data(as_text=True)
    monkeypatch.setattr(emails,"otp_relay_selected",lambda: True)
    html=client.get("/login").get_data(as_text=True)
    assert 'name="remember_device" value="1"' in html and 'value="1" checked' not in html
    monkeypatch.setattr(emails,"otp_relay_selected",lambda: False)
    assert client.post("/auth/email/request",data={"email":"learner@example.test"}).status_code==403
    monkeypatch.setattr(emails,"otp_email_enabled",lambda: False)
    html=client.get("/login").get_data(as_text=True)
    assert "Login dengan kode email belum tersedia" in html
    assert 'type="button" class="btn"' in html
    assert 'type="password"' not in html.lower()
    assert otp.normalize("  LEARNER@EXAMPLE.TEST ")=="learner@example.test"
    assert otp.normalize("a@example..test") is None

def test_admin_cannot_issue(client,monkeypatch):
    def fail(*args):
        pytest.fail("admin must not create OTP")
    monkeypatch.setattr(otp,"issue",fail)
    result=client.post("/auth/email/request",data={"email":"ADMIN@example.test","csrf":token(client)})
    assert result.status_code==302
    assert "/login" in result.location
    with client.session_transaction() as s:
        assert "user" not in s

def test_preview_wrong_database_disables_otp(client,monkeypatch):
    monkeypatch.setenv("VERCEL_ENV","preview")
    assert "Login dengan kode email belum tersedia" in client.get("/login").get_data(as_text=True)

def test_postgresql_otp_end_to_end(client,monkeypatch):
    if os.environ.get("REQUIRE_GRAMMAR_DB_TEST")=="1":
        import pgserver
    else:
        pgserver=pytest.importorskip("pgserver")
    with tempfile.TemporaryDirectory() as folder:
        try:
            server=pgserver.get_server(Path(folder)/"pg",cleanup_mode="delete")
        except PermissionError:
            if os.environ.get("REQUIRE_GRAMMAR_DB_TEST")=="1":
                raise
            pytest.skip("PostgreSQL socket unavailable")
        monkeypatch.setattr(db,"DATABASE_URL",server.get_uri())
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("""CREATE TABLE users(id SERIAL PRIMARY KEY,email TEXT UNIQUE NOT NULL,name TEXT NOT NULL,picture TEXT NOT NULL DEFAULT '');
            CREATE TABLE children(slug TEXT PRIMARY KEY,name TEXT,owner_email TEXT);
            INSERT INTO children VALUES ('dzaky','Test Child','child@example.test');
            INSERT INTO users(email,name,picture) VALUES ('existing@example.test','Existing User','avatar');""")
        delivered={}
        def send(email,code):
            delivered[email]=code
            return True
        monkeypatch.setattr(emails,"send_login_code",send)
        def request_otp(client,email,target="account",remember=False):
            csrf=token(client)
            r=client.post("/auth/email/request",data={"email":email,"csrf":csrf,"next":target,"remember_device":"1" if remember else ""})
            assert r.status_code==302 and "/verify" in r.location
            with client.session_transaction() as sess:
                assert "user" not in sess
                cid=sess["email_login_challenge"]
                assert all(value != delivered[email] for value in sess.values())
            return csrf,cid
        csrf,cid=request_otp(client,"child@example.test","grammar",remember=True)
        correct=delivered["child@example.test"]
        wrong="000000" if correct!="000000" else "111111"
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT code_hash FROM email_login_challenges WHERE id=%s",(cid,))
            assert cur.fetchone()[0]!=correct
        assert client.post("/auth/email/verify",data={"code":correct}).status_code==403
        # A different browser cannot verify without this challenge.
        other=module.app.test_client()
        assert "/login" in other.get("/auth/email/verify").location
        for _ in range(2):
            assert client.post("/auth/email/verify",data={"code":wrong,"csrf":csrf}).status_code==200
        # Resend is throttled even if the browser's cookies are erased.
        r=other.post("/auth/email/request",data={"email":"child@example.test","csrf":token(other)})
        assert "/login" in r.location
        r=client.post("/auth/email/verify",data={"code":correct,"csrf":csrf})
        assert r.location.endswith("/grammar/?child=dzaky")
        with client.session_transaction() as sess:
            assert sess["user"]["email"]=="child@example.test"
            assert sess["user"]["name"]=="Test Child"
            assert "email_login_challenge" not in sess
            assert sess.permanent and sess.get("otp_remember_token")
            device_token=sess["otp_remember_token"]
        cookie_name=module.app.config["SESSION_COOKIE_NAME"]
        cookie=client.get_cookie(cookie_name)
        assert cookie and cookie.expires is not None
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT token_hash, extract(epoch FROM (expires_at-now())) FROM email_login_remembered_sessions")
            token_hash,remaining=cur.fetchone()
            assert token_hash!=device_token and 29*86400<remaining<=30*86400
        # Continued access in the same browser with no new OTP.
        assert "Kamu sudah masuk sebagai" in client.get("/login").get_data(as_text=True)
        assert "/login" in module.app.test_client().get("/akun").location
        # A captured cookie is rejected after logout, even before its client expiry.
        replay=module.app.test_client()
        replay.set_cookie(cookie_name,cookie.value)
        assert "Kamu sudah masuk sebagai" in replay.get("/login").get_data(as_text=True)
        assert client.get("/logout").status_code==302
        assert "/login" in replay.get("/akun").location
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT revoked_at IS NOT NULL FROM email_login_remembered_sessions")
            assert cur.fetchone()[0]
        # A new opted-in session expires on the server even if the browser keeps the cookie.
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("UPDATE email_login_challenges SET issued_at=now()-interval '2 minutes' WHERE id=%s",(cid,))
        expiry_client=module.app.test_client()
        c,expiry_id=request_otp(expiry_client,"child@example.test","grammar",remember=True)
        assert expiry_client.post("/auth/email/verify",data={"code":delivered["child@example.test"],"csrf":c}).status_code==302
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("UPDATE email_login_remembered_sessions SET expires_at=now()-interval '1 second' WHERE revoked_at IS NULL")
        assert "/login" in expiry_client.get("/akun").location
        with module.app.app_context():
            assert otp.verify(cid,correct) is None
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT name FROM users WHERE email='child@example.test'")
            assert cur.fetchone()[0]=="Test Child"
        # A family owner choosing not to remember stays browser-session-only.
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("UPDATE email_login_challenges SET issued_at=now()-interval '2 minutes' WHERE id=%s",(expiry_id,))
        ordinary=module.app.test_client()
        c,_=request_otp(ordinary,"child@example.test","grammar")
        assert ordinary.post("/auth/email/verify",data={"code":delivered["child@example.test"],"csrf":c}).status_code==302
        with ordinary.session_transaction() as sess:
            assert not sess.permanent and "otp_remember_token" not in sess
        assert ordinary.get_cookie(cookie_name).expires is None
        # Existing Google identity is not overwritten, and public learners land on account.
        existing=module.app.test_client()
        c,existing_id=request_otp(existing,"existing@example.test")
        r=existing.post("/auth/email/verify",data={"code":delivered["existing@example.test"],"csrf":c})
        assert r.location.endswith("/akun")
        with existing.session_transaction() as sess:
            assert sess["user"]["name"]=="Existing User"
            assert sess["user"]["picture"]=="avatar"
            assert not sess.permanent and "otp_remember_token" not in sess
        assert existing.get_cookie(cookie_name).expires is None
        # Five wrong guesses render the correct code unusable.
        locked=module.app.test_client()
        c,locked_id=request_otp(locked,"locked@example.test")
        correct=delivered["locked@example.test"]
        wrong="000000" if correct!="000000" else "111111"
        for _ in range(5):
            assert locked.post("/auth/email/verify",data={"code":wrong,"csrf":c}).status_code==200
        assert locked.post("/auth/email/verify",data={"code":correct,"csrf":c}).status_code==200
        with locked.session_transaction() as sess:
            assert "user" not in sess
        # Expiry enforced by database time, not browser time.
        expired=module.app.test_client()
        c,expired_id=request_otp(expired,"expire@example.test")
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("UPDATE email_login_challenges SET expires_at=now()-interval '1 minute' WHERE id=%s",(expired_id,))
        assert expired.post("/auth/email/verify",data={"code":delivered["expire@example.test"],"csrf":c}).status_code==200
        with expired.session_transaction() as sess:
            assert "user" not in sess
        # Undelivered code cannot establish a session, even with an exact code.
        failed=module.app.test_client()
        monkeypatch.setattr(emails,"send_login_code",lambda email,code: False)
        r=failed.post("/auth/email/request",data={"email":"fail@example.test","csrf":token(failed)})
        assert "/login" in r.location
        with failed.session_transaction() as sess:
            assert "email_login_challenge" not in sess
            assert "user" not in sess
