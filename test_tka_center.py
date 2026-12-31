import json
import unittest
import uuid
from unittest.mock import patch
from app import app
from cbt_manifest import parse_manifest
from cbt_result_handler import signer, save_result
from cbt_progress import progress_for_attempt
from tka_bank import packages, package, SCOPE, PROFILES, is_private
from tka_center import manifest_for, html_for

PREFIX="/generasi-berdampak/learninghub"
ADMIN="sugengsapr3@gmail.com"

class TkaTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"]=True
        self.client=app.test_client()
    def login(self):
        with self.client.session_transaction() as sess:
            sess["user"]={"email":ADMIN,"name":"Test Admin"}
    def test_bank_metadata_unique(self):
        packs=packages()
        self.assertEqual(len(packs),9)
        self.assertEqual(sum(len(p["questions"]) for p in packs),216)
        self.assertEqual(len({p["id"] for p in packs}),9)
        all_prompts=[]
        with app.test_request_context():
            for p in packs:
                self.assertTrue(is_private(p["id"]))
                self.assertEqual({q["subject"] for q in p["questions"]},set(SCOPE[p["level"]]))
                html=html_for(p)
                self.assertLess(len(html.encode()),350_000)
                self.assertEqual(parse_manifest(html),manifest_for(p))
                self.assertEqual(html,html_for(package(p["slug"],p["mode"])))
                for q in p["questions"]:
                    self.assertIn(q["key"],"ABCDE"[:len(q["options"])])
                    self.assertEqual(len(q["options"]),len(set(q["options"])))
                    self.assertTrue(q["explanation"])
                    all_prompts.append((p["slug"],q["prompt"]))
        self.assertEqual(len(all_prompts), len(set(all_prompts)))
    def test_anonymous_and_nonadmin_blocked(self):
        exam=package("hadziq","Diagnostic")["id"]
        for email in (None,"other@example.net"):
            if email:
                with self.client.session_transaction() as sess: sess["user"]={"email":email,"name":"Test User"}
            for suffix in ("/tka/","/tka/bank/hadziq/Diagnostic","/tka/preview/hadziq/Diagnostic",f"/cbt/{exam}",f"/cbt/{exam}/content"):
                self.assertEqual(self.client.get(PREFIX+suffix).status_code,403)
            for suffix in ("/tka/activate",f"/cbt/{exam}/result",f"/cbt/{exam}/session"):
                self.assertEqual(self.client.post(PREFIX+suffix,json={}).status_code,403)
    def test_admin_center_and_preview_without_db(self):
        self.login()
        with patch("tka_center.db_enabled",return_value=False):
            res=self.client.get(PREFIX+"/tka/")
            self.assertEqual(res.status_code,200)
            self.assertIn(b"216",res.data)
            self.assertIn(b"Database belum tersedia",res.data)
            self.assertEqual(res.headers["Cache-Control"],"private, no-store")
            self.assertEqual(self.client.post(PREFIX+"/tka/activate").status_code,400)
            res=self.client.get(PREFIX+"/tka/preview/hadziq/Diagnostic")
            self.assertEqual(res.status_code,200)
            self.assertIn(b"hb-cbt-submit-v1",res.data)
            self.assertIsNotNone(parse_manifest(res.get_data(as_text=True)))
            self.assertEqual(self.client.get(PREFIX+"/tka/bank/hadziq/Diagnostic").status_code,200)
    def test_activation_only_inserts_missing(self):
        self.login()
        self.client.get(PREFIX+"/tka/")
        with self.client.session_transaction() as s: csrf=s["cbt_upload_csrf"]
        class Cursor:
            def __init__(self): self.rows={};self.calls=[]
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def execute(self,sql,args):
                assert "ON CONFLICT (id) DO NOTHING" in sql
                self.calls.append(sql);self.rows.setdefault(args[0],args)
        cur=Cursor()
        class Conn:
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def cursor(self): return cur
            def commit(self): pass
        with patch("tka_center.db_enabled",return_value=True),patch("tka_center._table"),patch("tka_center._conn",return_value=Conn()):
            for _ in range(2):
                self.assertEqual(self.client.post(PREFIX+"/tka/activate",data={"csrf":csrf}).status_code,302)
            self.assertEqual(len(cur.rows),9)
            self.assertEqual(len(cur.calls),18)
            self.assertTrue(all(json.loads(r[4])["tka_private"] for r in cur.rows.values()))
    def test_server_uses_manifest_and_subject_scoring(self):
        p=package("dzaky","Tryout")
        manifest=manifest_for(p)
        exam=p["id"]
        class Cursor:
            def __init__(self): self.records=[];self.inserted=False
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def execute(self,sql,args=None):
                self.records.append((sql,args))
                if "SELECT title,child_slug" in sql:self.next=(p["title"],"dzaky",True,manifest)
                elif "SELECT EXISTS" in sql:self.next=(True,)
                elif "INSERT INTO learning_results" in sql:
                    self.next=None if self.inserted else (123,);self.inserted=True
            def fetchone(self): return self.next
        cur=Cursor()
        class Conn:
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def cursor(self): return cur
            def commit(self): pass
        with app.app_context(): token=signer().dumps({"exam":str(exam)})
        answers=manifest["answer_keys"][:30]+[None]*6
        payload=dict(token=token,attempt_id=str(uuid.uuid4()),answers=answers,score=100)
        with patch("cbt_result_handler._conn",return_value=Conn()):
            with app.test_request_context(json=payload): res,status=save_result(exam,True)
            with app.test_request_context(json=payload): retry,s2=save_result(exam,True)
        self.assertEqual((status,res["score"],res["correct_count"]),(200,83.33,30))
        self.assertEqual((s2,retry["status"]),(200,"already_received"))
        subs=[args for sql,args in cur.records if "INSERT INTO cbt_subject_scores" in sql]
        self.assertEqual(len(subs),5)
        self.assertIn((123,"Geografi",0,6),subs)
        self.assertEqual(progress_for_attempt(dict(correct=30,total=36,subjects=[(r[2],r[3]) for r in subs],exam_id=exam))["kind"],"remedial")

if __name__=="__main__":
    unittest.main()
