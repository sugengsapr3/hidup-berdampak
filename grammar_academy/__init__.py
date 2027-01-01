"""English Grammar Mastery Academy, separate public enrollment and family access."""
import hashlib
import hmac
import os
from urllib.parse import urlsplit, unquote
import secrets
import uuid
from random import SystemRandom

from flask import (Blueprint, abort, current_app, flash, make_response,
                   redirect, render_template, request, session, url_for)
from itsdangerous import URLSafeTimedSerializer, BadSignature

import db
from . import core, storage

bp = Blueprint("grammar", __name__, url_prefix="/grammar")
FAMILY = ("dzaky", "hadziq", "fiori", "hazel")
RNG = SystemRandom()
# Non-secret fingerprint of the designated isolated Neon preview endpoint + database.
PREVIEW_DB_FINGERPRINT = "87465a40b94dbd64daf03d0eb833b04b36b6fb1477e7524e15c5fc7af98cf984"

def preview_database_verified():
    try:
        parsed = urlsplit(db.DATABASE_URL or "")
        if parsed.scheme not in ("postgres", "postgresql") or not parsed.hostname:
            return False
        first, _, suffix = parsed.hostname.partition(".")
        host = first.removesuffix("-pooler") + "." + suffix
        fingerprint = hashlib.sha256((host + "/" + unquote(parsed.path.lstrip("/"))).encode()).hexdigest()
        return hmac.compare_digest(fingerprint, PREVIEW_DB_FINGERPRINT)
    except (ValueError, TypeError):
        return False

def is_preview():
    return os.environ.get("VERCEL_ENV") == "preview"

def public_enrollment_enabled():
    # Production launches with family access only unless explicitly enabled.
    default = "0" if os.environ.get("VERCEL_ENV") == "production" else "1"
    return os.environ.get("GRAMMAR_PUBLIC_ENROLLMENT_ENABLED", default).strip().lower() in ("1", "true", "yes")

@bp.get("/preview-status")
def preview_status():
    if not is_preview():
        abort(404)
    if not preview_database_verified():
        return {"preview_database_verified": False, "curriculum_ready": False}, 503
    try:
        with db._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT level, jsonb_array_length(chapters), (SELECT sum(jsonb_array_length(c->'questions')) FROM jsonb_array_elements(chapters) c) FROM grammar_curriculum")
            rows = cur.fetchall()
        ready = {level: (chapters, questions) for level, chapters, questions in rows} == {
            level: (total, total * 10) for level, (_, total) in core.LEVELS.items()}
        return {"preview_database_verified": True, "curriculum_ready": ready,
                "levels": len(rows), "chapters": sum(r[1] for r in rows),
                "questions": sum(r[2] or 0 for r in rows)}, 200 if ready else 503
    except Exception:
        return {"preview_database_verified": True, "curriculum_ready": False}, 503


def admin():
    return current_app.extensions["grammar_admin_check"]()

def email():
    return (session.get("user") or {}).get("email", "").strip().lower()

def csrf():
    return session.setdefault("grammar_csrf", secrets.token_urlsafe(32))

def validate_csrf(supplied):
    expected=session.get("grammar_csrf")
    if not expected or not isinstance(supplied,str) or not hmac.compare_digest(expected,supplied):
        abort(403)

@bp.before_request
def secure():
    if request.endpoint == "grammar.preview_status":
        return
    # Keep the anonymous landing available, but never connect a preview to the wrong DB.
    if is_preview() and not (request.endpoint == "grammar.home" and not email()):
        if not preview_database_verified():
            abort(503, "Database preview Academy belum terverifikasi.")
    # Do not let a default, publicly known development secret authorize enrollments.
    if current_app.secret_key in (None, "", "dev-secret-ganti-di-produksi"):
        if request.endpoint != "grammar.home" or email():
            abort(503)
    if request.endpoint != "grammar.home" and not email():
        if request.is_json:
            return {"error":"Silakan masuk kembali."},401
        return redirect(url_for("login",next="grammar"))
    if not public_enrollment_enabled():
        endpoint=request.endpoint
        if endpoint in ("grammar.subscription_plan","grammar.activate") or (
                endpoint in ("grammar.register","grammar.level_view","grammar.chapter_view",
                             "grammar.test_view","grammar.submit") and not request.args.get("child")):
            abort(403,"Pendaftaran Academy untuk umum belum dibuka.")

@bp.after_request
def private_response(response):
    response.headers["Cache-Control"]="private, no-store"
    response.headers["Vary"]="Cookie"
    if email() or request.endpoint != "grammar.home":
        response.headers["X-Robots-Tag"]="noindex, nofollow"
    return response

def require_db():
    if not db.db_enabled():
        abort(503, "Database Academy belum tersedia.")

def identity(cur, child=None):
    """Only authenticated account and the server-owned profile owner establish membership."""
    if not email():
        abort(401)
    if child:
        if child not in FAMILY:
            abort(404)
        cur.execute("SELECT name,owner_email FROM children WHERE slug=%s",(child,))
        row=cur.fetchone()
        if not row:
            abort(404)
        if not (admin() or (row[1] or "").strip().lower()==email()):
            abort(403)
        return {"key":f"family:{child}", "child":child,"email":None,"name":row[0]}
    return {"key":"public:"+hashlib.sha256(email().encode()).hexdigest(), "child":None,
            "email":email(),"name":(session.get("user") or {}).get("name") or "Peserta"}

def family_choices(cur):
    cur.execute("SELECT slug,name,owner_email FROM children WHERE slug=ANY(%s)",(list(FAMILY),))
    return [{"slug":slug,"name":name} for slug,name,owner in cur.fetchall()
            if admin() or (owner or "").strip().lower()==email()]

def signer():
    return URLSafeTimedSerializer(current_app.secret_key,salt="grammar-cbt-2027-v1")

def link(endpoint, child=None, **values):
    if child:
        values["child"]=child
    return url_for("grammar."+endpoint,**values)

def chapter(cur,level,number):
    if level not in core.LEVELS:
        abort(404)
    chapters=storage.curriculum(cur,level)
    if not chapters:
        abort(503,"Kurikulum belum diimpor oleh admin.")
    ch=core.chapter_for(chapters,number)
    if ch is None:
        abort(404)
    return ch

def require_member(cur, child, lock=False):
    ident=identity(cur,child)
    found=storage.member(cur,ident["key"],lock)
    if not found or not found["active"]:
        abort(403,"Daftar dan aktifkan akses Academy terlebih dahulu.")
    return found

@bp.get("/")
def home():
    child=request.args.get("child")
    context={"summary":core.progress_summary([]),"total":core.TOTAL,"member":None,
             "choices":[],"child":child,"name":None,"csrf":None,"unavailable":False,"ready":False,"plans":core.PLANS,"public_enabled":public_enrollment_enabled()}
    if email():
        if not db.db_enabled():
            context["unavailable"]=True
        else:
            with db._conn() as conn, conn.cursor() as cur:
                ident=identity(cur,child)
                storage.schema(cur)
                m=storage.member(cur,ident["key"]) if child or public_enrollment_enabled() else None
                context.update(member=m,name=ident["name"],choices=family_choices(cur),
                               csrf=csrf(),ready=storage.imported(cur)==set(core.LEVELS),summary=core.progress_summary(storage.progress(cur,ident["key"]) if m else []))
    elif child:
        return redirect(url_for("login",next="grammar"))
    return render_template("grammar/home.html",**context)

@bp.post("/register")
def register():
    validate_csrf(request.form.get("csrf"))
    require_db()
    child=request.args.get("child")
    with db._conn() as conn, conn.cursor() as cur:
        ident=identity(cur,child)
        storage.schema(cur)
        plan="monthly" if ident["child"] else request.form.get("plan","")
        if plan not in core.PLANS: abort(400,"Pilih paket bulanan atau tahunan.")
        storage.register(cur,ident,plan)
    flash("Pendaftaran berhasil. Akses keluarga langsung aktif; peserta umum menunggu aktivasi langganan.","success")
    return redirect(link("home",child))

@bp.post("/subscription/plan")
def subscription_plan():
    validate_csrf(request.form.get("csrf"))
    require_db()
    plan=request.form.get("plan","")
    if plan not in core.PLANS: abort(400,"Paket tidak valid.")
    with db._conn() as conn, conn.cursor() as cur:
        storage.schema(cur)
        ident=identity(cur)
        try:
            storage.select_plan(cur,ident["key"],plan)
        except ValueError as err:
            flash(str(err),"error")
            return redirect(url_for("grammar.home"))
    flash("Paket dipilih. Tidak ada penagihan otomatis. Aktivasi atau perpanjangan dilakukan setelah pembayaran diverifikasi.","success")
    return redirect(url_for("grammar.home"))

@bp.post("/subscription/cancel")
def subscription_cancel():
    validate_csrf(request.form.get("csrf"))
    require_db()
    if request.form.get("confirm")!="yes": abort(400,"Konfirmasi pembatalan diperlukan.")
    with db._conn() as conn, conn.cursor() as cur:
        storage.schema(cur)
        ident=identity(cur)
        try:
            storage.cancel(cur,ident["key"])
        except ValueError as err:
            flash(str(err),"error")
            return redirect(url_for("grammar.home"))
    flash("Langganan dibatalkan. Akses yang telah dibayar tetap berlaku sampai masa aktif habis. Progres tetap tersimpan.","success")
    return redirect(url_for("grammar.home"))

@bp.get("/level/<level>")
def level_view(level):
    if level not in core.LEVELS:
        abort(404)
    require_db()
    child=request.args.get("child")
    with db._conn() as conn, conn.cursor() as cur:
        storage.schema(cur)
        m=require_member(cur,child)
        rows=storage.progress(cur,m["key"])
        chapters=storage.curriculum(cur,level)
        if not chapters: abort(503,"Kurikulum belum diimpor oleh admin.")
    totals={c["id"]:len(c["questions"]) for c in chapters}
    scores={c:{"best":b,"last":l,"wrong":w,
               "learning":core.learning_progress(l,w,totals[c])}
            for lv,c,b,l,w in rows if lv==level and c in totals}
    return render_template("grammar/level.html",level=level,title=core.LEVELS[level][0],
                           chapters=chapters,scores=scores,child=child)

@bp.get("/chapter/<level>/<int:number>")
def chapter_view(level,number):
    require_db()
    child=request.args.get("child")
    with db._conn() as conn, conn.cursor() as cur:
        storage.schema(cur)
        m=require_member(cur,child)
        ch=chapter(cur,level,number)
        progress=storage.chapter_progress(cur,m["key"],level,number)
        if progress:
            progress["learning"]=core.learning_progress(progress["last"],progress["wrong"],len(ch["questions"]))
        cur.execute("""SELECT result, created_at FROM grammar_attempts
                       WHERE member_key=%s AND level=%s AND chapter=%s AND mode=\'remedial\'
                       ORDER BY created_at DESC, attempt_id DESC LIMIT 20""", (m["key"],level,number))
        remedial_history=[{"result": row[0], "created_at": row[1]} for row in cur.fetchall()]
    return render_template("grammar/chapter.html",level=level,ch=ch,progress=progress,child=child,remedial_history=remedial_history)

@bp.get("/test/<level>/<int:number>")
def test_view(level,number):
    require_db()
    child=request.args.get("child")
    mode=request.args.get("mode","full")
    if mode not in ("full","remedial"):
        abort(400)
    with db._conn() as conn, conn.cursor() as cur:
        storage.schema(cur)
        m=require_member(cur,child)
        ch=chapter(cur,level,number)
        previous=storage.chapter_progress(cur,m["key"],level,number)
    indices=list(range(len(ch["questions"]))) if mode=="full" else (previous or {}).get("wrong",[])
    if not indices:
        flash("Tidak ada soal yang perlu diremedial.","success")
        return redirect(link("chapter_view",child,level=level,number=number))
    seconds=max(180,90*len(indices))
    payload={"key":m["key"],"level":level,"chapter":number,"mode":mode,
             "attempt":str(uuid.uuid4()),"indices":indices,"source":str(previous["full_attempt"]) if previous else None}
    questions=[]
    for i in indices:
        q=ch["questions"][i]
        options=list(enumerate(q["options"]))
        RNG.shuffle(options)
        questions.append({"prompt":q["prompt"],"difficulty":q["difficulty"],"options":options})
    return render_template("grammar/test.html",level=level,ch=ch,questions=questions,
                          ticket=signer().dumps(payload),csrf=csrf(),seconds=seconds,
                          mode=mode,child=child)

@bp.post("/submit/<level>/<int:number>")
def submit(level,number):
    require_db()
    payload=request.get_json(silent=True)
    if not isinstance(payload,dict):
        return {"error":"Data tidak valid."},400
    validate_csrf(payload.get("csrf"))
    try:
        ticket=signer().loads(payload.get("ticket",""),max_age=24*3600)
        if ticket["level"]!=level or ticket["chapter"]!=number:
            raise ValueError()
        # First submission expires when timer ends plus short network grace; exact retries
        # of recorded attempts are still allowed for 24 hours.
        timed_ok=True
        try:
            signer().loads(payload["ticket"],max_age=max(180,90*len(ticket["indices"]))+45)
        except BadSignature:
            timed_ok=False
    except (BadSignature,ValueError,KeyError,TypeError):
        return {"error":"Sesi CBT tidak valid. Buka ulang tes."},400
    child=request.args.get("child")
    try:
        with db._conn() as conn, conn.cursor() as cur:
            storage.schema(cur)
            m=require_member(cur,child,lock=True)
            ch=chapter(cur,level,number)
            if ticket["key"]!=m["key"]:
                abort(403)
            if not timed_ok:
                cur.execute("SELECT 1 FROM grammar_attempts WHERE attempt_id=%s AND member_key=%s",
                            (uuid.UUID(ticket["attempt"]),m["key"]))
                if not cur.fetchone():
                    return {"error":"Waktu tes habis. Silakan mulai ulang."},409
            result=storage.save(cur,m,level,ch,ticket,payload.get("answers"))
        return result
    except ValueError as err:
        return {"error":str(err)},400

@bp.get("/admin")
def admin_view():
    if not admin():
        abort(403)
    require_db()
    with db._conn() as conn, conn.cursor() as cur:
        storage.schema(cur)
        cur.execute("""SELECT member_key,display_name,email,expires_at,
                    coalesce(expires_at > now(),false),selected_plan,cancelled_at
                    FROM grammar_members WHERE child_slug IS NULL
                    ORDER BY created_at DESC LIMIT 100""")
        public=cur.fetchall()
        imported=storage.imported(cur)
        children=family_choices(cur)
        for profile in children:
            m=storage.member(cur,"family:"+profile["slug"])
            profile["registered"]=bool(m)
            if m:
                s=core.progress_summary(storage.progress(cur,m["key"]))
                profile.update(attempted=sum(v["attempted"] for v in s.values()),
                               passed=sum(v["passed"] for v in s.values()),
                               mastered=sum(v["mastered"] for v in s.values()))
    return render_template("grammar/admin.html",public=public,children=children,csrf=csrf(),total=core.TOTAL,imported=sorted(imported),plans=core.PLANS,public_enabled=public_enrollment_enabled())

@bp.post("/admin/activate")
def activate():
    if not admin():
        abort(403)
    validate_csrf(request.form.get("csrf"))
    require_db()
    key=request.form.get("key","")
    ref=request.form.get("reference","").strip().casefold()
    plan=request.form.get("plan","")
    if plan not in core.PLANS: abort(400,"Paket tidak valid.")
    if not key.startswith("public:") or not 4<=len(ref)<=120 or request.form.get("verified")!="yes":
        abort(400,"Verifikasi pembayaran dan referensi wajib.")
    try:
        with db._conn() as conn, conn.cursor() as cur:
            storage.schema(cur)
            storage.approve(cur,key,ref,email(),plan)
        flash(f"Paket {core.PLANS[plan]['label'].lower()} berhasil diaktifkan/diperpanjang.","success")
    except ValueError as err:
        flash(str(err),"error")
    except db.psycopg.errors.UniqueViolation:
        flash("Referensi pembayaran sudah digunakan.","error")
    return redirect(url_for("grammar.admin_view"))

@bp.post("/admin/import")
def import_materials():
    if not admin():
        abort(403)
    validate_csrf(request.form.get("csrf"))
    require_db()
    upload=request.files.get("curriculum")
    if not upload:
        abort(400,"Pilih paket ZIP Academy.")
    try:
        levels=core.parse_zip(upload.stream.read(2_000_001))
        with db._conn() as conn, conn.cursor() as cur:
            storage.schema(cur)
            storage.import_curriculum(cur,levels)
        flash("Kurikulum privat A1–C2 berhasil diimpor: 192 bab, 1.920 soal.","success")
    except ValueError as err:
        flash(str(err),"error")
    return redirect(url_for("grammar.admin_view"))
