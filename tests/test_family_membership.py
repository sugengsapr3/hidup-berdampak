"""Local Flask route and OAuth contract tests. Persistence is mocked here."""
import os
import time
import unittest
import uuid
from unittest.mock import Mock, patch

from flask import Flask, session

import family_membership as family
import family_store


class FakeStore:
    def __init__(self):
        self.families = {}
        self.students = {}

    def get_family(self, subject):
        return self.families.get(subject)

    def register_family(self, subject, email, name, version):
        self.families.setdefault(subject, {"id": uuid.uuid4(), "owner_email": email, "parent_name": name})

    def list_students(self, subject):
        return [s for s in self.students.values() if s["subject"] == subject]

    def add_student(self, subject, name, grade):
        if subject not in self.families:
            return False
        sid = uuid.uuid4()
        self.students[sid] = {"id": sid, "subject": subject, "display_name": name, "grade_code": grade}
        return True

    def update_student(self, subject, sid, name, grade):
        student = self.students.get(sid)
        if not student or student["subject"] != subject:
            return False
        student.update(display_name=name, grade_code=grade)
        return True

    def delete_student(self, subject, sid):
        if sid not in self.students or self.students[sid]["subject"] != subject:
            return False
        del self.students[sid]
        return True


class FamilyTests(unittest.TestCase):
    def setUp(self):
        key = "test-only-0123456789-0123456789-0123456789"
        self.env = patch.dict(os.environ, {
            "FAMILY_MEMBERSHIP_ENABLED": "1",
            "FAMILY_QAS_DB_CONFIRMED": "1",
            "FAMILY_DATABASE_URL": "postgresql://test@qas-test.example/hb_family",
            "DATABASE_URL": "postgresql://test@legacy-test.example/hb_legacy",
            "VERCEL_ENV": "preview", "SECRET_KEY": key,
            "FAMILY_PUBLIC_ORIGIN": "https://qas.example",
            "FAMILY_GOOGLE_CLIENT_ID": "dummy-client",
            "FAMILY_GOOGLE_CLIENT_SECRET": "dummy-secret",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.app = Flask("family_membership", template_folder="templates", static_folder="static")
        self.app.config.update(TESTING=True, SECRET_KEY=key)
        self.app.register_blueprint(family.bp)
        self.client = self.app.test_client()
        self.fake = FakeStore()
        for name in ("get_family", "register_family", "list_students", "add_student", "update_student", "delete_student"):
            p = patch.object(family.store, name, getattr(self.fake, name))
            p.start()
            self.addCleanup(p.stop)

    def signin(self, client, subject):
        with client.session_transaction() as sess:
            sess["family_identity"] = {"subject": subject, "email": subject + "@example.com",
                "name": subject, "signed_in_at": time.time()}
        client.get("/keluarga/daftar")
        with client.session_transaction() as sess:
            return sess["family_csrf"]

    def register(self, client, subject):
        token = self.signin(client, subject)
        result = client.post("/keluarga/daftar", data={"csrf": token, "parent_name": subject + " Parent", "consent": "yes"})
        self.assertEqual(result.status_code, 303)
        return token

    def test_disabled_and_production(self):
        with patch.dict(os.environ, {"FAMILY_MEMBERSHIP_ENABLED": "0"}):
            self.assertEqual(self.client.get("/keluarga/").status_code, 404)
        with patch.dict(os.environ, {"VERCEL_ENV": "production"}):
            self.assertEqual(self.client.get("/keluarga/").status_code, 404)

    def test_same_database_denied_including_pooler(self):
        with patch.dict(os.environ, {"FAMILY_DATABASE_URL": "postgresql://other@legacy-test-pooler.example/hb_legacy"}):
            self.assertEqual(self.client.get("/keluarga/").status_code, 503)

    def test_weak_secret_and_missing_confirmation(self):
        with patch.dict(os.environ, {"SECRET_KEY": "short"}):
            self.assertEqual(self.client.get("/keluarga/").status_code, 503)
        with patch.dict(os.environ, {"FAMILY_QAS_DB_CONFIRMED": "0"}):
            self.assertEqual(self.client.get("/keluarga/").status_code, 503)

    def test_landing_and_private_headers(self):
        r = self.client.get("/keluarga/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Rp10.000", r.data)
        self.assertEqual(r.headers["Cache-Control"], "private, no-store")
        self.assertEqual(r.headers["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("frame-ancestors 'none'", r.headers["Content-Security-Policy"])

    def test_legacy_login_not_family_login(self):
        with self.client.session_transaction() as sess:
            sess["user"] = {"email": "legacy@example.com"}
        self.assertEqual(self.client.get("/keluarga/dashboard").status_code, 302)
        self.assertEqual(self.client.post("/keluarga/anak").status_code, 401)

    def test_registration_requires_consent_and_csrf(self):
        token = self.signin(self.client, "Alpha")
        self.assertEqual(self.client.post("/keluarga/daftar", data={"parent_name": "Alpha", "consent": "yes"}).status_code, 400)
        self.assertEqual(self.client.post("/keluarga/daftar", data={"csrf": token, "parent_name": "Alpha"}).status_code, 400)
        self.assertEqual(len(self.fake.families), 0)

    def test_registration_and_more_than_four_profiles(self):
        token = self.register(self.client, "Alpha")
        for i in range(6):
            self.assertEqual(self.client.post("/keluarga/anak", data={"csrf": token, "name": f"Dummy {i}", "grade": "SD1"}).status_code, 303)
        r = self.client.get("/keluarga/dashboard")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"6 profil", r.data)
        self.assertIn(b"Belum aktif", r.data)
        self.client.post("/keluarga/daftar", data={"csrf": token, "parent_name": "Duplicate", "consent": "yes"})
        self.assertEqual(len(self.fake.families), 1)

    def test_invalid_profile_and_csrf(self):
        token = self.register(self.client, "Alpha")
        self.assertEqual(self.client.post("/keluarga/anak", data={"csrf": "bad", "name": "Dummy", "grade": "SD1"}).status_code, 400)
        self.client.post("/keluarga/anak", data={"csrf": token, "name": "Dummy", "grade": "INVALID"})
        self.assertEqual(len(self.fake.students), 0)

    def test_cross_family_isolation_and_profile_edit_delete(self):
        alpha = self.register(self.client, "Alpha")
        self.client.post("/keluarga/anak", data={"csrf": alpha, "name": "Alpha Child", "grade": "SD2"})
        sid = next(iter(self.fake.students))
        other = self.app.test_client()
        beta = self.register(other, "Beta")
        self.assertNotIn(b"Alpha Child", other.get("/keluarga/dashboard").data)
        self.assertEqual(other.post(f"/keluarga/anak/{sid}/ubah", data={"csrf": beta, "name": "Hijack", "grade": "SD1"}).status_code, 404)
        self.assertEqual(other.post(f"/keluarga/anak/{sid}/hapus", data={"csrf": beta, "confirm": "yes"}).status_code, 404)
        self.assertEqual(self.client.post(f"/keluarga/anak/{sid}/ubah", data={"csrf": alpha, "name": "Updated", "grade": "SD3"}).status_code, 303)
        self.assertIn(b"Updated", self.client.get("/keluarga/dashboard").data)
        self.assertEqual(self.client.post(f"/keluarga/anak/{sid}/hapus", data={"csrf": alpha}).status_code, 400)
        self.assertEqual(self.client.post(f"/keluarga/anak/{sid}/hapus", data={"csrf": alpha, "confirm": "yes"}).status_code, 303)
        self.assertEqual(len(self.fake.students), 0)

    def test_oauth_state_pkce_and_verified_identity(self):
        response = self.client.get("/keluarga/auth/google")
        self.assertEqual(response.status_code, 302)
        self.assertIn("code_challenge_method=S256", response.location)
        with self.client.session_transaction() as sess:
            state = sess["family_oauth"]["state"]
        token = Mock(status_code=200)
        token.json.return_value = {"access_token": "dummy-token"}
        info = Mock(status_code=200)
        info.json.return_value = {"sub": "verified-subject", "email": "test@example.com", "email_verified": True}
        with patch.object(family.requests, "post", return_value=token) as post, patch.object(family.requests, "get", return_value=info):
            r = self.client.get("/keluarga/auth/google/callback", query_string={"state": state, "code": "dummy-code"})
            self.assertEqual(r.status_code, 302)
            self.assertTrue(post.call_args.kwargs["data"]["code_verifier"])
        with self.client.session_transaction() as sess:
            self.assertEqual(sess["family_identity"]["subject"], "verified-subject")
            self.assertNotIn("user", sess)
            self.assertNotIn("family_oauth", sess)

    def test_oauth_rejects_wrong_state_and_unverified_email(self):
        self.client.get("/keluarga/auth/google")
        self.assertEqual(self.client.get("/keluarga/auth/google/callback?state=wrong&code=x").status_code, 400)
        self.client.get("/keluarga/auth/google")
        with self.client.session_transaction() as sess:
            state = sess["family_oauth"]["state"]
        token = Mock(status_code=200)
        token.json.return_value = {"access_token": "dummy-token"}
        info = Mock(status_code=200)
        info.json.return_value = {"sub": "test", "email": "x@example.com", "email_verified": False}
        with patch.object(family.requests, "post", return_value=token), patch.object(family.requests, "get", return_value=info):
            self.client.get("/keluarga/auth/google/callback", query_string={"state": state, "code": "x"})
        with self.client.session_transaction() as sess:
            self.assertNotIn("family_identity", sess)

    def test_logout_keeps_legacy_session(self):
        token = self.register(self.client, "Alpha")
        with self.client.session_transaction() as sess:
            sess["user"] = {"email": "legacy@example.com"}
        self.assertEqual(self.client.post("/keluarga/keluar", data={"csrf": token}).status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertNotIn("family_identity", sess)
            self.assertIn("user", sess)


if __name__ == "__main__":
    unittest.main()
