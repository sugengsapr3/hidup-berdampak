import hashlib
import json
import unittest
from unittest.mock import patch

from cbt_manifest import parse_manifest
from cbt_subjects import insert_subject_scores
from cbt_legacy_bridge import KNOWN, NEEDLE, can_upgrade, upgrade
from learning_analytics import build_dashboard

def html_manifest(m):
    return '<script id="hb-cbt-manifest" type="application/json">' + json.dumps(m) + '</script>'

class FullIntegrationTests(unittest.TestCase):
    def test_trensains_subject_scoring_and_dashboard(self):
        manifest = parse_manifest(html_manifest({
            "answer_keys": ["A"] * 50,
            "subject": "Matematika, IPA, Bahasa Arab",
            "question_subjects": ["Matematika"]*20 + ["IPA"]*20 + ["Bahasa Arab"]*10,
            "question_levels": ["Sedang"]*25 + ["Sulit"]*25,
        }))
        self.assertEqual(len(manifest["question_subjects"]), 50)
        self.assertEqual(len(manifest["question_levels"]), 50)
        answers = ["A"]*12 + ["B"]*8 + ["A"]*16 + ["B"]*4 + ["A"]*9 + ["B"]
        class Cursor:
            def __init__(self): self.rows=[]
            def execute(self, sql, args=None):
                if args: self.rows.append(args[1:])
        cur=Cursor()
        self.assertTrue(insert_subject_scores(cur, 42, manifest, answers))
        self.assertEqual(cur.rows,[("Matematika",12,20),("IPA",16,20),("Bahasa Arab",9,10)])
        result=build_dashboard([dict(title="Trensains",subject=manifest["subject"],correct=37,total=50,subjects=cur.rows)], [], "hadziq")
        self.assertEqual({m["name"]:m["score"] for m in result["subjects"]},{"Matematika":60,"IPA":80,"Bahasa Arab":90})
        self.assertEqual(result["gaps"][0]["gap"],15)
    def test_unknown_or_invalid_metadata(self):
        m=parse_manifest(html_manifest({"answer_keys":["A","B"],"question_subjects":["IPA","???"]}))
        self.assertNotIn("question_subjects",m)
        self.assertIsNone(parse_manifest("<html>no metadata</html>"))
        self.assertIsNone(parse_manifest(html_manifest({"answer_keys":["X"]})))
    def test_legacy_migration_requires_verified_digest_and_patch_point(self):
        original="<html>"+NEEDLE+"</html>"
        digest=hashlib.sha256(original.encode()).hexdigest()
        with patch.dict(KNOWN,{digest:("Fixture","A"*100)}):
            self.assertTrue(can_upgrade(original))
            self.assertIn("hb-cbt-submit-v1",upgrade(original)[0])
            self.assertFalse(can_upgrade(original+" "))
            self.assertIsNone(upgrade(original+" "))
            self.assertFalse(can_upgrade(None))
        self.assertFalse(can_upgrade(original))
        self.assertIsNone(upgrade(original))
    def test_no_migration_for_verified_hash_with_wrong_patch_point(self):
        original="<html>no patch</html>"
        digest=hashlib.sha256(original.encode()).hexdigest()
        with patch.dict(KNOWN,{digest:("Fixture","A"*100)}):
            self.assertFalse(can_upgrade(original))
            self.assertIsNone(upgrade(original))

if __name__=="__main__": unittest.main()
