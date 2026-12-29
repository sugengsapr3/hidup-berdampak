import hashlib
import json
import unittest
import uuid
from unittest.mock import patch
from flask import Flask

from cbt_sat_bridge import (
    KNOWN, QUESTIONS, OLD_LOAD, OLD_SAVE, OLD_BOOT, upgrade_sat,
    repair_known_sat_packages,
)
from cbt_manifest import parse_manifest
from cbt_result_handler import signer, save_result
from cbt_progress import progress_for_attempt


def fixture():
    version = "sat-test"
    questions = [
        {"id": str(i), "answer": i % 4, "options": ["a", "b", "c", "d"],
         "level": i // 40 + 1, "difficulty": ("Easy", "Easy", "Medium", "Hard", "Hard")[i // 40]}
        for i in range(200)
    ]
    html = ("<html>" + QUESTIONS + json.dumps({"slug": "dzaky", "version": version, "questions": questions})
            + "</script><script>" + OLD_LOAD + OLD_SAVE + OLD_BOOT + "</html>")
    return html, version


class SatMigrationTests(unittest.TestCase):
    def test_verified_conversion_only(self):
        html, version = fixture()
        digest = hashlib.sha256(html.encode()).hexdigest()
        with patch.dict(KNOWN, {digest: version}):
            converted, manifest = upgrade_sat(html, "dzaky")
            self.assertEqual(manifest["answer_keys"], list("ABCD" * 50))
            self.assertEqual(manifest["question_levels"], ["Mudah"] * 80 + ["Sedang"] * 40 + ["Sulit"] * 80)
            self.assertEqual(parse_manifest(converted), {k: v for k, v in manifest.items() if k != "sat_bridge"})
            self.assertTrue(manifest["sat_bridge"])
            self.assertIn("hb-sat-state-load-v1", converted)
            self.assertIsNone(upgrade_sat(html, "hadziq"))
            self.assertIsNone(upgrade_sat(html+" ", "dzaky"))
            self.assertIsNone(upgrade_sat(converted, "dzaky"))

    def test_migration_updates_same_id_and_is_idempotent(self):
        html, version = fixture()
        digest = hashlib.sha256(html.encode()).hexdigest()
        exam = uuid.uuid4()

        class Cursor:
            rowcount = 0
            rows = [(exam, html)]
            calls = []
            def execute(self, sql, args):
                self.calls.append((sql, args))
                if "UPDATE cbt_html_packages" in sql:
                    self.rowcount = 1
                    self.rows = []
            def fetchall(self):
                return self.rows

        cur = Cursor()
        with patch.dict(KNOWN, {digest: version}):
            self.assertEqual(repair_known_sat_packages(cur), 1)
            self.assertEqual(repair_known_sat_packages(cur), 0)
        update = [args for sql, args in cur.calls if "UPDATE cbt_html_packages" in sql]
        self.assertEqual(len(update), 1)
        self.assertEqual(update[0][-1], exam)
        self.assertEqual(len(json.loads(update[0][1])["answer_keys"]), 200)
        self.assertTrue(all("DELETE" not in sql and "INSERT" not in sql for sql, _ in cur.calls))

    def test_submission_server_scores_and_handles_duplicate(self):
        html, version = fixture()
        with patch.dict(KNOWN, {hashlib.sha256(html.encode()).hexdigest(): version}):
            _, manifest = upgrade_sat(html, "dzaky")
        exam, attempt = uuid.uuid4(), uuid.uuid4()
        app = Flask(__name__)
        app.secret_key = "local-test-secret"

        class Cursor:
            inserted = False
            records = []
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, sql, args=None):
                self.records.append((sql, args))
                if "SELECT title,child_slug" in sql:
                    self.next = ("SAT fixture", "dzaky", True, manifest)
                elif "SELECT EXISTS" in sql:
                    self.next = (True,)
                elif "INSERT INTO learning_results" in sql:
                    self.next = None if self.inserted else (123,)
                    self.inserted = True
            def fetchone(self): return self.next

        cur = Cursor()
        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def cursor(self): return cur
            def commit(self): pass

        with app.app_context():
            token = signer().dumps({"exam": str(exam)})
        answers = manifest["answer_keys"][:150] + [None]*50
        payload = {"token": token, "attempt_id": str(attempt), "answers": answers, "score": 100}
        with patch("cbt_result_handler._conn", return_value=Connection()):
            with app.test_request_context(json=payload):
                result, status = save_result(exam, False)
            with app.test_request_context(json=payload):
                retry, retry_status = save_result(exam, False)
        self.assertEqual((status, result["score"], result["correct_count"]), (200, 75, 150))
        self.assertEqual((retry_status, retry["status"]), (200, "already_received"))
        self.assertEqual(sum("INSERT INTO cbt_subject_scores" in sql for sql, _ in cur.records), 1)
        self.assertEqual(sum("INSERT INTO cbt_difficulty_scores" in sql for sql, _ in cur.records), 3)
        self.assertEqual(progress_for_attempt({"correct": 150, "total": 200, "subjects": [(150,200)], "levels": [(80,80),(40,40),(30,80)], "exam_id": exam})["kind"], "remedial")


if __name__ == "__main__":
    unittest.main()
