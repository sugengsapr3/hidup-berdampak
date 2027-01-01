"""Separate academy enrollment, payment ledger and CBT progress.
All writes are in the caller's transaction; no public student records.
"""
import uuid
import json
import hashlib
from .core import PLANS

def schema(cur):
    cur.execute("""
      CREATE TABLE IF NOT EXISTS grammar_curriculum (
        level TEXT PRIMARY KEY,
        digest TEXT NOT NULL,
        chapters JSONB NOT NULL,
        imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
      );
      CREATE TABLE IF NOT EXISTS grammar_members (
        member_key TEXT PRIMARY KEY,
        email TEXT,
        child_slug TEXT UNIQUE,
        display_name TEXT NOT NULL,
        expires_at TIMESTAMPTZ,
        selected_plan TEXT NOT NULL DEFAULT 'monthly' CHECK (selected_plan IN ('monthly','annual')),
        cancelled_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CHECK ((email IS NOT NULL) <> (child_slug IS NOT NULL))
      );
      CREATE TABLE IF NOT EXISTS grammar_payments (
        reference TEXT PRIMARY KEY,
        member_key TEXT NOT NULL REFERENCES grammar_members(member_key),
        amount INTEGER NOT NULL,
        plan TEXT NOT NULL,
        CONSTRAINT grammar_payments_plan_amount_check CHECK (
           (plan = 'monthly' AND amount = 10000) OR
           (plan = 'annual' AND amount = 100000) OR
           (plan = 'legacy_annual' AND amount = 10000)
        ),
        approved_by TEXT NOT NULL,
        approved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL
      );
      CREATE TABLE IF NOT EXISTS grammar_progress (
        member_key TEXT NOT NULL REFERENCES grammar_members(member_key),
        level TEXT NOT NULL,
        chapter INTEGER NOT NULL,
        best_score INTEGER NOT NULL CHECK (best_score BETWEEN 0 AND 100),
        last_score INTEGER NOT NULL CHECK (last_score BETWEEN 0 AND 100),
        wrong_indices JSONB NOT NULL,
        full_attempt UUID NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (member_key, level, chapter)
      );
      CREATE TABLE IF NOT EXISTS grammar_attempts (
        attempt_id UUID PRIMARY KEY,
        member_key TEXT NOT NULL REFERENCES grammar_members(member_key),
        level TEXT NOT NULL,
        chapter INTEGER NOT NULL,
        mode TEXT NOT NULL CHECK (mode IN ('full','remedial')),
        result JSONB NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
      );
    """)
    # Upgrade the earlier preview schema without rewriting balances or results.
    cur.execute("""SELECT EXISTS (SELECT 1 FROM pg_constraint
                    WHERE conrelid='grammar_payments'::regclass
                    AND conname='grammar_payments_plan_amount_check')""")
    if not cur.fetchone()[0]:
        cur.execute("SELECT pg_advisory_xact_lock(38261109)")
        cur.execute("""ALTER TABLE grammar_members
                           ADD COLUMN IF NOT EXISTS selected_plan TEXT NOT NULL DEFAULT 'monthly'
                           CHECK (selected_plan IN ('monthly','annual'));
                       ALTER TABLE grammar_members ADD COLUMN IF NOT EXISTS cancelled_at TIMESTAMPTZ;
                       ALTER TABLE grammar_payments ADD COLUMN IF NOT EXISTS plan TEXT NOT NULL DEFAULT 'legacy_annual';
                       ALTER TABLE grammar_payments DROP CONSTRAINT IF EXISTS grammar_payments_amount_check;
                       DO $$ BEGIN
                         ALTER TABLE grammar_payments ADD CONSTRAINT grammar_payments_plan_amount_check
                           CHECK ((plan='monthly' AND amount=10000) OR
                                  (plan='annual' AND amount=100000) OR
                                  (plan='legacy_annual' AND amount=10000));
                       EXCEPTION WHEN duplicate_object THEN NULL;
                       END $$;
                    """)

def imported(cur):
    cur.execute("SELECT level FROM grammar_curriculum")
    return {r[0] for r in cur.fetchall()}

def curriculum(cur,level):
    cur.execute("SELECT chapters FROM grammar_curriculum WHERE level=%s",(level,))
    row=cur.fetchone()
    return row[0] if row else []

def import_curriculum(cur, levels):
    # Immutable once imported so chapter / question indices remain valid for all progress.
    cur.execute("LOCK TABLE grammar_curriculum IN SHARE ROW EXCLUSIVE MODE")
    for level,chapters in levels.items():
        data=json.dumps(chapters,ensure_ascii=False,sort_keys=True,separators=(",",":"))
        digest=hashlib.sha256(data.encode()).hexdigest()
        cur.execute("SELECT digest FROM grammar_curriculum WHERE level=%s",(level,))
        row=cur.fetchone()
        if row and row[0]!=digest:
            raise ValueError("Kurikulum berbeda dari versi aktif. Perlu migrasi versi agar progres tetap akurat.")
        if not row:
            cur.execute("INSERT INTO grammar_curriculum(level,digest,chapters) VALUES (%s,%s,%s::jsonb)",(level,digest,data))

def member(cur, key, lock=False):
    cur.execute("""SELECT member_key, display_name, child_slug, expires_at,
                   (child_slug IS NOT NULL OR coalesce(expires_at > now(), false)),selected_plan,cancelled_at
                   FROM grammar_members WHERE member_key=%s""" + (" FOR UPDATE" if lock else ""), (key,))
    row = cur.fetchone()
    if row:
        return dict(zip(("key","name","child","expires","active","plan","cancelled"),row))
    return None

def register(cur, ident, plan="monthly"):
    if plan not in PLANS:
        raise ValueError("Pilih paket yang valid.")
    cur.execute("""INSERT INTO grammar_members(member_key,email,child_slug,display_name,selected_plan)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT (member_key) DO NOTHING""",
                (ident["key"], ident["email"], ident["child"], ident["name"],plan))

def select_plan(cur,key,plan):
    if plan not in PLANS:
        raise ValueError("Pilih paket yang valid.")
    cur.execute("""UPDATE grammar_members SET selected_plan=%s,cancelled_at=NULL
                   WHERE member_key=%s AND child_slug IS NULL RETURNING member_key""",(plan,key))
    if not cur.fetchone():
        raise ValueError("Daftar terlebih dahulu.")

def cancel(cur,key):
    # Cancel future manual renewal; preserve already-paid access and progress.
    cur.execute("""UPDATE grammar_members SET cancelled_at=coalesce(cancelled_at,now())
                   WHERE member_key=%s AND child_slug IS NULL RETURNING member_key""",(key,))
    if not cur.fetchone():
        raise ValueError("Peserta belum terdaftar.")

def progress(cur, key):
    cur.execute("""SELECT level,chapter,best_score,last_score,wrong_indices
                   FROM grammar_progress WHERE member_key=%s""", (key,))
    return cur.fetchall()

def chapter_progress(cur, key, level, chapter):
    cur.execute("""SELECT best_score,last_score,wrong_indices,full_attempt
                   FROM grammar_progress WHERE member_key=%s AND level=%s AND chapter=%s""",
                (key,level,chapter))
    row=cur.fetchone()
    return dict(zip(("best","last","wrong","full_attempt"),row)) if row else None

def approve(cur, key, ref, admin_email, expected_plan):
    """Admin confirms actual receipt offline for the selected package.
    Existing paid time is preserved across upgrades, cancellation and renewal.
    """
    m=member(cur,key,lock=True)
    if not m or m["child"]:
        raise ValueError("Peserta umum tidak ditemukan.")
    if m["cancelled"]:
        raise ValueError("Peserta membatalkan langganan. Minta peserta memilih paket kembali.")
    if expected_plan not in PLANS or m["plan"]!=expected_plan:
        raise ValueError("Paket pilihan peserta berubah. Muat ulang halaman admin.")
    plan=PLANS[expected_plan]
    cur.execute("SELECT 1 FROM grammar_payments WHERE reference=%s", (ref,))
    if cur.fetchone():
        raise ValueError("Referensi pembayaran sudah digunakan.")
    cur.execute("""UPDATE grammar_members SET expires_at=greatest(coalesce(expires_at,now()),now())+%s::interval
                   WHERE member_key=%s RETURNING expires_at""", (plan["interval"],key))
    expires=cur.fetchone()[0]
    cur.execute("""INSERT INTO grammar_payments(reference,member_key,amount,plan,approved_by,expires_at)
                   VALUES (%s,%s,%s,%s,%s,%s)""", (ref,key,plan["amount"],expected_plan,admin_email,expires))
    return expires

def record_family_result(cur, child, level, chapter, attempt_id, result, answers):
    """Same transaction as grammar progress; existing Learning Hub reads this result."""
    from cbt_progress import ensure_exam_reference
    from cbt_difficulty import insert_scores
    from cbt_subjects import insert_subject_scores
    ensure_exam_reference(cur)
    exam_id=uuid.uuid5(uuid.NAMESPACE_URL, f"hidup-berdampak/grammar/{child}/{level}/{chapter['id']}")
    title=f"Grammar Academy {level} · {chapter['id']:02d} — {chapter['title']}"
    cur.execute("""INSERT INTO learning_results
      (attempt_id,child_slug,quiz_title,subject,score,correct_count,total_questions,exam_id)
      VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
      ON CONFLICT (attempt_id) DO NOTHING RETURNING id""",
      (attempt_id, child, title, "Bahasa Inggris - Grammar Academy", result["score"],
       result["correct_count"],result["total"],exam_id))
    row=cur.fetchone()
    if not row:
        raise ValueError("ID percobaan sudah dipakai.")
    manifest={"answer_keys":[chr(65+q["options"].index(q["correct"])) for q in chapter["questions"]],
              "question_levels":[q["difficulty"] for q in chapter["questions"]],
              "question_subjects":["Bahasa Inggris"]*len(answers)}
    letters=[chr(65+a) if a is not None else None for a in answers]
    insert_scores(cur,row[0],manifest,letters)
    insert_subject_scores(cur,row[0],manifest,letters)

def save(cur, m, level, chapter, ticket, answers):
    from .core import grade
    key=m["key"]
    number=chapter["id"]
    attempt=uuid.UUID(ticket["attempt"])
    mode=ticket["mode"]
    cur.execute("SELECT member_key,level,chapter,mode,result FROM grammar_attempts WHERE attempt_id=%s",(attempt,))
    previous=cur.fetchone()
    if previous:
        if tuple(previous[:4]) != (key,level,number,mode):
            raise ValueError("ID percobaan tidak cocok.")
        return previous[4]
    old=chapter_progress(cur,key,level,number)
    indices=ticket["indices"]
    if mode=="full":
        if indices!=list(range(len(chapter["questions"]))):
            raise ValueError("Paket CBT tidak valid.")
    elif mode=="remedial":
        if not old or str(old["full_attempt"])!=ticket.get("source") or old["wrong"]!=indices:
            raise ValueError("Daftar remedial sudah berubah. Muat ulang bab.")
    else:
        raise ValueError("Mode CBT tidak valid.")
    result=grade(chapter,indices,answers)
    result["mode"]=mode
    if mode=="full":
        cur.execute("""INSERT INTO grammar_progress
           (member_key,level,chapter,best_score,last_score,wrong_indices,full_attempt)
           VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s)
           ON CONFLICT (member_key,level,chapter) DO UPDATE SET
             best_score=greatest(grammar_progress.best_score,excluded.best_score),
             last_score=excluded.last_score,wrong_indices=excluded.wrong_indices,
             full_attempt=excluded.full_attempt,updated_at=now()""",
           (key,level,number,int(result["score"]),int(result["score"]),json.dumps(result["wrong"]),attempt))
        if m["child"]:
            record_family_result(cur,m["child"],level,chapter,attempt,result,answers)
    else:
        # Remedial clears corrected mistakes but cannot inflate a full-test score.
        cur.execute("""UPDATE grammar_progress SET wrong_indices=%s::jsonb,updated_at=now()
               WHERE member_key=%s AND level=%s AND chapter=%s""",
               (json.dumps(result["wrong"]),key,level,number))
    cur.execute("""INSERT INTO grammar_attempts(attempt_id,member_key,level,chapter,mode,result)
                   VALUES (%s,%s,%s,%s,%s,%s::jsonb)""",
                (attempt,key,level,number,mode,json.dumps(result)))
    return result
