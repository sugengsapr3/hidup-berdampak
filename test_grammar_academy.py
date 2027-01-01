"""Tests use synthetic curriculum and isolated local PostgreSQL, never production.
Install pgserver for the optional end-to-end test.
"""
import io
import os
import json
import re
import tempfile
import uuid
import zipfile
from pathlib import Path

import pytest
from grammar_academy import core

def curriculum():
    levels={}
    for level,(_,total) in core.LEVELS.items():
        chapters=[]
        for n in range(1,total+1):
            chapters.append({"id":n,"title":f"Practice {n}","indo":"Konsep",
                "formula":"A test","note":"Test only","examples":["Example"],"mistake":"Example error",
                "questions":[{"prompt":f"Synthetic question {i}","options":["right","wrong1","wrong2","wrong3"],
                              "correct":"right","difficulty":(["Mudah"]*2+["Sedang"]*4+["Sulit"]*4)[i]}
                             for i in range(10)]})
        levels[level]=chapters
    return levels

def archive(levels):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for i,(level,chapters) in enumerate(levels.items(),1):
            z.writestr(f"English_Grammar_Mastery_Academy_Vol_0{i}_{level}_{len(chapters)}_Bab_{10*len(chapters)}_Soal.html",
                       "const chapters="+json.dumps(chapters)+";\n")
    return out.getvalue()

def test_import_and_grade():
    data=core.parse_zip(archive(curriculum()))
    assert sum(len(v) for v in data.values())==192
    assert sum(len(c["questions"]) for v in data.values() for c in v)==1920
    result=core.grade(data["A1"][0],list(range(10)),[0]*7+[1,None,2])
    assert result["score"]==70 and result["wrong"]==[7,8,9]
    assert core.grade(data["A1"][0],[7,8,9],[0,0,0])["score"]==100
    with pytest.raises(ValueError):
        core.grade(data["A1"][0],list(range(10)),[True]*10)

def test_learning_progress_after_remedial():
    assert core.learning_progress(50,[5,6,7,8,9],10)=={"score":50,"improved":False,"completed":False}
    assert core.learning_progress(50,[8,9],10)=={"score":80,"improved":True,"completed":False}
    assert core.learning_progress(50,[],10)=={"score":100,"improved":True,"completed":True}
    assert core.learning_progress(100,[],10)=={"score":100,"improved":False,"completed":False}
    summary=core.progress_summary([("A1",2,50,50,[])])["A1"]
    assert summary["remedial_completed"]==1 and summary["passed"]==summary["mastered"]==0


def test_import_rejects_incomplete():
    data=curriculum()
    del data["A2"]
    with pytest.raises(ValueError):
        core.parse_zip(archive(data))

def test_import_rejects_duplicate_choices():
    data=curriculum()
    data["C2"][-1]["questions"][0]["options"]=["right"]*4
    with pytest.raises(ValueError):
        core.parse_zip(archive(data))

def test_public_landing_and_auth():
    import app as module
    module.app.config.update(TESTING=True,SECRET_KEY="test-only-key")
    client=module.app.test_client()
    assert client.get("/grammar/").status_code==200
    html=client.get("/grammar/").get_data(as_text=True)
    assert "Rp10.000" in html and "Rp100.000" in html and "Batalkan kapan saja" in html
    assert client.get("/grammar/level/A1").status_code==302
    assert client.get("/grammar/admin").status_code==302

def test_isolated_postgresql_end_to_end(monkeypatch):
    if os.environ.get("REQUIRE_GRAMMAR_DB_TEST") == "1":
        import pgserver
    else:
        pgserver=pytest.importorskip("pgserver")
    import app as module
    import db
    from flask import session
    from grammar_academy import storage
    with tempfile.TemporaryDirectory() as folder:
        try:
            server=pgserver.get_server(Path(folder)/"pg",cleanup_mode="delete")
        except PermissionError:
            if os.environ.get("REQUIRE_GRAMMAR_DB_TEST") == "1":
                raise
            pytest.skip("Local PostgreSQL socket unavailable in this environment")
        monkeypatch.setattr(db,"DATABASE_URL",server.get_uri())
        monkeypatch.setattr(module,"ADMIN_EMAILS",["admin@example.test"])
        module.app.config.update(TESTING=True,SECRET_KEY="local-only-secret")
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("""CREATE TABLE children(slug TEXT PRIMARY KEY,name TEXT,owner_email TEXT);
                           INSERT INTO children VALUES ('dzaky','Test child','child@example.test'),
                           ('hadziq','Test sibling','sibling@example.test'),
                           ('fiori','Test child 3',NULL),('hazel','Test child 4',NULL);
                           CREATE TABLE learning_results(id SERIAL PRIMARY KEY,attempt_id UUID UNIQUE,
                           child_slug TEXT,quiz_title TEXT,subject TEXT,score NUMERIC,correct_count INTEGER,
                           total_questions INTEGER,submitted_at TIMESTAMPTZ DEFAULT now())""")
            storage.schema(cur)
        def login(client,email):
            with client.session_transaction() as s:
                s.clear();s["user"]={"email":email,"name":"Synthetic user","picture":""}
        def token(client):
            with client.session_transaction() as s:return s["grammar_csrf"]
        def register(client,child="",plan="monthly"):
            assert client.get("/grammar/"+("?child="+child if child else "")).status_code==200
            return client.post("/grammar/register"+("?child="+child if child else ""),data={"csrf":token(client),"plan":plan})
        def take(client,child="",mode="full",answers=None):
            query="?mode="+mode+("&child="+child if child else "")
            response=client.get("/grammar/test/A1/1"+query)
            assert response.status_code==200
            # No canonical correct-answer marker is included in HTML.
            html=response.get_data(as_text=True)
            ticket=json.loads(re.search(r'ticket=("[^"]+"), csrf=',html).group(1))
            return ("/grammar/submit/A1/1"+("?child="+child if child else ""),
                    {"csrf":token(client),"ticket":ticket,"answers":answers or [0]*10})
        admin=module.app.test_client();login(admin,"admin@example.test")
        assert admin.get("/grammar/admin").status_code==200
        assert admin.post("/grammar/admin/import",data={"csrf":token(admin),"curriculum":(io.BytesIO(archive(curriculum())),"academy.zip")}).status_code==302
        with db._conn() as conn,conn.cursor() as cur:assert storage.imported(cur)==set(core.LEVELS)
        assert admin.post("/grammar/admin/import",data={"csrf":token(admin),"curriculum":(io.BytesIO(archive(curriculum())),"academy.zip")}).status_code==302
        for slug in ("dzaky","hadziq","fiori","hazel"):
            assert register(admin,slug).status_code==302
            assert admin.get("/grammar/level/A1?child="+slug).status_code==200
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT child_slug FROM grammar_members WHERE child_slug IS NOT NULL ORDER BY child_slug")
            assert {r[0] for r in cur.fetchall()}=={"dzaky","hadziq","fiori","hazel"}
            cur.execute("SELECT count(*) FROM learning_results"); assert cur.fetchone()[0]==0

        public=module.app.test_client();login(public,"learner@example.test")
        assert register(public).status_code==302
        assert public.get("/grammar/level/A1").status_code==403
        assert public.get("/grammar/?child=dzaky").status_code==403
        assert public.get("/grammar/admin").status_code==403
        assert public.post("/grammar/register",data={"csrf":"wrong"}).status_code==403
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT member_key FROM grammar_members WHERE email='learner@example.test'")
            key=cur.fetchone()[0]
        payment={"csrf":token(admin),"key":key,"reference":"test-receipt-001","verified":"yes","plan":"monthly"}
        assert admin.post("/grammar/admin/activate",data=payment).status_code==302
        with db._conn() as conn,conn.cursor() as cur:
            expires=storage.member(cur,key)["expires"]
            cur.execute("SELECT amount,plan, expires_at-approved_at FROM grammar_payments WHERE reference='test-receipt-001'")
            amount,plan,duration=cur.fetchone()
            assert (amount,plan)==(10000,"monthly") and 27<=duration.days<=31
        assert admin.post("/grammar/admin/activate",data=payment).status_code==302
        with db._conn() as conn,conn.cursor() as cur:
            assert storage.member(cur,key)["expires"]==expires
        # Cancellation does not delete progress or shorten the paid term.
        assert public.post("/grammar/subscription/cancel",data={"csrf":token(public),"confirm":"yes"}).status_code==302
        assert public.get("/grammar/level/A1").status_code==200
        with db._conn() as conn,conn.cursor() as cur:
            m=storage.member(cur,key)
            assert m["cancelled"] and m["expires"]==expires
        assert admin.post("/grammar/admin/activate",data={**payment,"reference":"test-cancelled"}).status_code==302
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM grammar_payments")
            assert cur.fetchone()[0]==1
        assert public.post("/grammar/subscription/plan",data={"csrf":token(public),"plan":"annual"}).status_code==302
        # Stale monthly approval must not be accepted after plan change.
        assert admin.post("/grammar/admin/activate",data={**payment,"reference":"test-stale"}).status_code==302
        annual={**payment,"reference":"test-annual","plan":"annual"}
        assert admin.post("/grammar/admin/activate",data=annual).status_code==302
        with db._conn() as conn,conn.cursor() as cur:
            m=storage.member(cur,key)
            assert m["cancelled"] is None and m["plan"]=="annual"
            assert 365<=(m["expires"]-expires).days<=366
            cur.execute("SELECT amount,plan FROM grammar_payments WHERE reference='test-annual'")
            assert cur.fetchone()==(100000,"annual")
            cur.execute("SELECT count(*) FROM grammar_payments")
            assert cur.fetchone()[0]==2
        assert public.get("/grammar/level/A1").status_code==200
        assert public.get("/grammar/chapter/A1/1").status_code==200
        url,body=take(public)
        assert public.post(url,json=body).get_json()["score"]==100
        assert public.post(url,json=body).get_json()["score"]==100
        with db._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM learning_results"); assert cur.fetchone()[0]==0
            cur.execute("UPDATE grammar_members SET expires_at=now()-interval '1 second' WHERE member_key=%s",(key,))
        assert public.get("/grammar/level/A1").status_code==403
        child=module.app.test_client();login(child,"child@example.test")
        assert register(child,"dzaky").status_code==302
        assert child.get("/grammar/?child=hadziq").status_code==403
        url,body=take(child,"dzaky",answers=[0]*7+[1,2,None])
        assert child.post(url,json=body).get_json()["score"]==70
        assert child.post(url,json=body).get_json()["score"]==70
        url,body=take(child,"dzaky","remedial",[0,0,1])
        assert child.post(url,json=body).get_json()["wrong"]==[9]
        partial=child.get("/grammar/level/A1?child=dzaky").get_data(as_text=True)
        assert "<strong>90%</strong>" in partial and "Remedial berjalan" in partial
        url,body=take(child,"dzaky","remedial",[0])
        assert child.post(url,json=body).get_json()["score"]==100
        # New client and fresh authenticated session, not a browser-side cache.
        child=module.app.test_client();login(child,"child@example.test")
        level=child.get("/grammar/level/A1?child=dzaky").get_data(as_text=True)
        assert "<strong>100%</strong>" in level and "Remedial selesai" in level
        assert "CBT terakhir 70% · terbaik 70%" in level
        chapter=child.get("/grammar/chapter/A1/1?child=dzaky").get_data(as_text=True)
        assert '<div class="price">100%</div>' in chapter and "Riwayat Remedial" in chapter
        assert "Remedial selesai" in chapter and "0 soal masih perlu review" in chapter
        assert "1 bab remedial selesai" in child.get("/grammar/?child=dzaky").get_data(as_text=True)
        with db._conn() as conn,conn.cursor() as cur:
            p=storage.chapter_progress(cur,"family:dzaky","A1",1)
            assert p["best"]==p["last"]==70 and p["wrong"]==[]
            cur.execute("SELECT count(*) FROM grammar_attempts WHERE member_key=%s AND mode='remedial'",("family:dzaky",))
            assert cur.fetchone()[0]==2
            cur.execute("SELECT child_slug,score FROM learning_results")
            assert cur.fetchall()==[("dzaky",70)]
            cur.execute("SELECT sum(total_questions),sum(correct_count) FROM cbt_difficulty_scores")
            assert cur.fetchone()==(10,7)
        url,body=take(child,"dzaky")
        assert child.post(url,json=body).get_json()["score"]==100
        with db._conn() as conn,conn.cursor() as cur:
            assert storage.chapter_progress(cur,"family:dzaky","A1",1)["best"]==100
            cur.execute("SELECT count(*) FROM learning_results"); assert cur.fetchone()[0]==2
            for slug in ("hadziq","fiori","hazel"):
                assert storage.progress(cur,"family:"+slug)==[]
        server.cleanup()

def test_authenticated_views_and_ticket_without_db(monkeypatch):
    """Render actual templates and exercise signed identity/answer submission."""
    import app as module
    import db
    from grammar_academy import storage
    from flask import session
    class Cursor:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def cursor(self):return self
        def execute(self,query,params=()):self.query=query
        def fetchall(self):return []
    monkeypatch.setattr(db,"db_enabled",lambda:True)
    monkeypatch.setattr(db,"_conn",lambda:Cursor())
    monkeypatch.setattr(storage,"schema",lambda cur:None)
    monkeypatch.setattr(storage,"imported",lambda cur:set(core.LEVELS))
    monkeypatch.setattr(storage,"progress",lambda cur,key:[])
    monkeypatch.setattr(storage,"curriculum",lambda cur,level:curriculum()[level])
    monkeypatch.setattr(storage,"chapter_progress",lambda *a:None)
    monkeypatch.setattr(storage,"member",lambda cur,key,lock=False:{"key":key,"name":"Learner","child":None,"active":True,"expires":__import__("datetime").datetime.now(),"plan":"monthly","cancelled":None})
    monkeypatch.setattr(storage,"save",lambda cur,m,level,ch,ticket,answers:core.grade(ch,ticket["indices"],answers))
    module.app.config.update(TESTING=True,SECRET_KEY="mock-test-secret")
    c=module.app.test_client()
    with c.session_transaction() as s:s["user"]={"email":"learner@example.test","name":"Learner","picture":""}
    assert c.get("/grammar/").status_code==200
    assert c.get("/grammar/level/A1").status_code==200
    assert c.get("/grammar/chapter/A1/1").status_code==200
    html=c.get("/grammar/test/A1/1").get_data(as_text=True)
    ticket=json.loads(re.search(r'ticket=("[^"]+"), csrf=',html).group(1))
    with c.session_transaction() as s:csrf=s["grammar_csrf"]
    response=c.post("/grammar/submit/A1/1",json={"csrf":csrf,"ticket":ticket,"answers":[0]*7+[1,2,3],"score":100})
    assert response.status_code==200 and response.get_json()["score"]==70
    with c.session_transaction() as s:s["user"]={**s["user"],"email":"another@example.test"}
    assert c.post("/grammar/submit/A1/1",json={"csrf":csrf,"ticket":ticket,"answers":[0]*10}).status_code==403


def test_subscription_plans():
    assert core.PLANS["monthly"]["amount"]==10000
    assert core.PLANS["annual"]["amount"]==100000
    assert 12*core.PLANS["monthly"]["amount"]-core.PLANS["annual"]["amount"]==20000


def test_preview_database_guard(monkeypatch):
    import hashlib
    import app as module
    import db
    import grammar_academy as grammar
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setattr(grammar, "PREVIEW_DB_FINGERPRINT",
                        hashlib.sha256(b"preview.example.test/neondb").hexdigest())
    monkeypatch.setattr(db, "DATABASE_URL", "postgresql://u:p@preview-pooler.example.test/neondb")
    assert grammar.preview_database_verified()
    monkeypatch.setattr(db, "DATABASE_URL", "postgresql://u:p@production.example.test/neondb")
    def no_connect():
        raise AssertionError("Must not connect to wrong database")
    monkeypatch.setattr(db, "_conn", no_connect)
    module.app.config.update(TESTING=True, SECRET_KEY="test-only-key")
    client = module.app.test_client()
    assert client.get("/grammar/").status_code == 200
    status = client.get("/grammar/preview-status")
    assert status.status_code == 503
    assert status.json == {"preview_database_verified": False, "curriculum_ready": False}
    with client.session_transaction() as sess:
        sess["user"] = {"email": "test@example.test", "name": "Synthetic user", "picture": ""}
    assert client.get("/grammar/").status_code == 503
    assert client.post("/grammar/register").status_code == 503
    monkeypatch.setenv("VERCEL_ENV", "production")
    assert client.get("/grammar/preview-status").status_code == 404


def test_production_family_only_gate(monkeypatch):
    import app as module
    monkeypatch.setenv("VERCEL_ENV","production")
    monkeypatch.delenv("GRAMMAR_PUBLIC_ENROLLMENT_ENABLED", raising=False)
    module.app.config.update(TESTING=True,SECRET_KEY="test-only-key")
    client=module.app.test_client()
    html=client.get("/grammar/").get_data(as_text=True)
    assert "Pendaftaran umum belum dibuka" in html
    assert "Rp10.000" not in html and "Rp100.000" not in html
    with client.session_transaction() as sess:
        sess["user"]={"email":"test@example.test","name":"Synthetic","picture":""}
    for path in ("/grammar/register","/grammar/subscription/plan","/grammar/admin/activate","/grammar/submit/A1/1"):
        assert client.post(path).status_code==403
    assert client.get("/grammar/level/A1").status_code==403
    monkeypatch.setenv("GRAMMAR_PUBLIC_ENROLLMENT_ENABLED","1")
    from grammar_academy import public_enrollment_enabled
    assert public_enrollment_enabled()
