"""
Website brand "HIDUP. BERDAMPAK".
Ecosystem edukasi, pengembangan diri, kepemimpinan, dan dampak.
Dibangun dengan Python + Flask.

Menjalankan:
    pip install -r requirements.txt
    python app.py
Lalu buka http://127.0.0.1:5000
"""
import os
import re
import secrets
from datetime import datetime, timedelta

from flask import (
    Flask, render_template, request, abort, flash, redirect, url_for, session,
    make_response,
)
from itsdangerous import URLSafeSerializer, BadSignature
from authlib.integrations.flask_client import OAuth

import uuid

import data
import db
import payments
import emails

app = Flask(__name__)

from habit_checkout import bp as habit_checkout_bp
app.register_blueprint(habit_checkout_bp)

# CBT HTML library is isolated in its own Blueprint.
from cbt_library import bp as cbt_library_bp
app.register_blueprint(cbt_library_bp)

# Admin-only question bank: generate, review and publish CBT exams.
from question_generator import bp as question_generator_bp
app.register_blueprint(question_generator_bp)

# Per-child material catalog (Matematika): upload -> chapter detection -> admin confirmation.
from material_catalog import bp as material_catalog_bp
app.register_blueprint(material_catalog_bp)
# Secret key dari environment (fallback untuk dev lokal saja).
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-ganti-di-produksi")

# Email admin yang boleh mengakses dashboard (/admin). Pisah dengan koma di env
# ADMIN_EMAILS. Default: pemilik situs. Login tetap lewat Google.
ADMIN_EMAILS = [
    e.strip().lower()
    for e in os.environ.get("ADMIN_EMAILS", "sugengsapr3@gmail.com").split(",")
    if e.strip()
]


# Nomor WhatsApp untuk tombol "Hubungi" (listing rumah). Bisa di-override
# lewat env WHATSAPP_NUMBER. Format: 62xxxxxxxxxx (tanpa + atau spasi).
WHATSAPP_NUMBER = (os.environ.get("WHATSAPP_NUMBER") or "628119435424").strip()


def current_email():
    u = session.get("user")
    return (u.get("email", "") if u else "").lower()


def is_admin():
    return bool(current_email()) and current_email() in ADMIN_EMAILS


from grammar_academy import bp as grammar_bp
app.extensions["grammar_admin_check"] = is_admin
app.register_blueprint(grammar_bp)

import email_login
app.extensions["email_login_admins"] = lambda: set(ADMIN_EMAILS)
app.register_blueprint(email_login.bp)


def can_edit_child(child):
    """True bila user boleh mengedit anak ini: admin, atau pemilik (owner_email)."""
    if is_admin():
        return True
    owner = (child.get("owner_email") or "").lower() if child else ""
    return bool(current_email()) and current_email() == owner

# Konfigurasi cookie session agar andal saat alur OAuth (kembali dari Google).
# SameSite=Lax + Secure diperlukan supaya cookie 'state' OAuth tetap terbaca
# saat callback di lingkungan HTTPS/serverless (Vercel).
app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    SESSION_REFRESH_EACH_REQUEST=False,
)

# Only opt-in, verified OTP sessions use a persistent device token.
app.before_request(email_login.enforce_remembered_session)

# --- Konfigurasi OAuth Google -----------------------------------------
# Client ID & Secret diambil dari environment variable (tidak di-hardcode),
# sehingga aman di repo publik. Set di Vercel (SEMUA environment):
# GOOGLE_CLIENT_ID & GOOGLE_CLIENT_SECRET.
GOOGLE_CLIENT_ID = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
GOOGLE_CLIENT_SECRET = (os.environ.get("GOOGLE_CLIENT_SECRET") or "").strip()

oauth = OAuth(app)
if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:
    oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid email profile",
            "token_endpoint_auth_method": "client_secret_post",
        },
    )


def google_enabled():
    return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)


@app.context_processor
def inject_globals():
    """Data yang dipakai di semua template (navbar, footer)."""
    return {
        "site": data.SITE,
        "nav": data.NAV,
        "academy_endpoints": app.view_functions,
        "learn_topics": data.LEARN_TOPICS,
        "nav_business_items": data.NAV_BUSINESS_ITEMS,
        "nav_resources_items": data.NAV_RESOURCES_ITEMS,
        "footer_columns": data.FOOTER_COLUMNS,
        "current_year": datetime.now().year,
        "current_user": session.get("user"),
        "is_admin": is_admin(),
        "whatsapp_number": WHATSAPP_NUMBER,
    }


# ---------------------------------------------------------------- Beranda
@app.route("/")
def home():
    return render_template(
        "home.html",
        learn_topics=data.LEARN_TOPICS,
        featured=data.FEATURED,
        book=data.BOOKS[0],
        active="home",
    )


# ---------------------------------------------------------------- Belajar
@app.route("/belajar")
def learn():
    return render_template("learn.html", topics=data.LEARN_TOPICS, active="learn")


@app.route("/belajar/<slug>")
def learn_detail(slug):
    topic = next((t for t in data.LEARN_TOPICS if t["slug"] == slug), None)
    if topic is None:
        abort(404)
    return render_template("learn_detail.html", topic=topic, active="learn")


# ---------------------------------------------------------------- Generasi Berdampak
# Bagian dari Keluarga & Legacy: portofolio perjalanan anak.
# Baca dari DATABASE bila tersedia & sudah ada data; jika tidak, fallback ke data.py.
def _children_source():
    """Daftar anak dari DB bila ada, selain itu dari data.CHILDREN."""
    if db.db_enabled():
        try:
            rows = db.list_children()
            if rows:
                return rows
        except Exception as e:
            app.logger.error("Gagal baca children dari DB: %s", repr(e))
    return data.CHILDREN


def _child_source(slug):
    if db.db_enabled():
        try:
            c = db.get_child(slug)
            if c:
                return c
        except Exception as e:
            app.logger.error("Gagal baca child dari DB: %s", repr(e))
    return next((c for c in data.CHILDREN if c["slug"] == slug), None)


@app.route("/generasi-berdampak")
def generasi_berdampak():
    return render_template(
        "generasi_berdampak.html", children=_children_source(), active="learn"
    )


@app.route("/generasi-berdampak/<slug>")
def child_profile(slug):
    child = _child_source(slug)
    if child is None:
        abort(404)
    return render_template("child_profile.html", child=child, active="learn")

# =====================================================
# LEARNING HUB - GENERASI BERDAMPAK
# =====================================================

# The legacy Trensains route is not a cbt_html_packages row; it saves scores to learning_results.
LEGACY_CBT_PACKAGES = {
    "hadziq": ({"key": "trensains", "integrated": True},),
}


@app.route("/generasi-berdampak/learninghub")
def learninghub_home():
    student_slugs = ("dzaky", "hadziq", "fiori", "hazel")
    cbt_stats = {
        slug: {
            "published_count": None,
            "integrated_count": None,
            "status": "unavailable",
        }
        for slug in student_slugs
    }

    if db.db_enabled():
        try:
            from cbt_library import _table
            _table()
            with db._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT child_slug,
                           COUNT(DISTINCT id) AS published_count,
                           COUNT(DISTINCT id) FILTER (WHERE answer_keys IS NOT NULL) AS integrated_count
                    FROM cbt_html_packages
                    WHERE child_slug IN (%s, %s, %s, %s)
                      AND published = TRUE
                    GROUP BY child_slug
                    """,
                    student_slugs,
                )
                rows = cur.fetchall()

            database_counts = {
                slug: {"published_count": 0, "integrated_count": 0}
                for slug in student_slugs
            }
            for slug, published_count, integrated_count in rows:
                if slug in database_counts:
                    database_counts[slug] = {
                        "published_count": int(published_count),
                        "integrated_count": int(integrated_count),
                    }

            cbt_stats = {}
            for slug in student_slugs:
                legacy_packages = LEGACY_CBT_PACKAGES.get(slug, ())
                published_count = (
                    len(legacy_packages) + database_counts[slug]["published_count"]
                )
                integrated_count = (
                    sum(bool(package["integrated"]) for package in legacy_packages)
                    + database_counts[slug]["integrated_count"]
                )
                if published_count == 0:
                    status = "none"
                elif integrated_count == published_count:
                    status = "full"
                elif integrated_count > 0:
                    status = "partial"
                else:
                    status = "not_integrated"
                cbt_stats[slug] = {
                    "published_count": published_count,
                    "integrated_count": integrated_count,
                    "status": status,
                }
        except Exception:
            app.logger.exception("Gagal memuat ringkasan CBT Learning Hub")

    return render_template("LeaningHub/home.html", cbt_stats=cbt_stats)


@app.route("/generasi-berdampak/<slug>/learninghub")
def learninghub_child(slug):
    templates = {
        "dzaky": "LeaningHub/dzaky.html",
        "hadziq": "LeaningHub/hadziq.html",
        "fiori": "LeaningHub/fiori.html",
        "hazel": "LeaningHub/hazel.html",
    }

    if slug not in templates:
        abort(404)

    # Learning pages are public; children's results are restricted to logged-in admins.
    progress_visible = is_admin()
    legacy_cbt_exams = [dict(package) for package in LEGACY_CBT_PACKAGES.get(slug, ())]
    cbt_exams = []
    progress_available = False
    if db.db_enabled():
        try:
            from cbt_library import _table
            _table()
            with db._conn() as conn, conn.cursor() as cur:
                if progress_visible:
                    # Include unpublished packages for the historical title-uniqueness check.
                    cur.execute("""
                        SELECT id, title, answer_keys IS NOT NULL, published,
                               CASE WHEN jsonb_typeof(answer_keys->'answer_keys') = 'array'
                                    THEN jsonb_array_length(answer_keys->'answer_keys') END
                        FROM cbt_html_packages WHERE child_slug = %s
                        ORDER BY created_at DESC
                    """, (slug,))
                    packages = [
                        {"id": str(row[0]), "title": row[1], "integrated": row[2],
                         "published": row[3], "question_count": row[4]}
                        for row in cur.fetchall()
                    ]
                    cbt_exams = [package for package in packages if package["published"]]
                    # Missing analytics must not masquerade as 'belum dikerjakan'.
                    from cbt_progress import fetch_progress
                    fetch_progress(cur, slug, packages, legacy_cbt_exams)
                    progress_available = True
                else:
                    cur.execute("""
                        SELECT id, title, answer_keys IS NOT NULL
                        FROM cbt_html_packages
                        WHERE child_slug = %s AND published = TRUE
                        ORDER BY created_at DESC
                    """, (slug,))
                    cbt_exams = [
                        {"id": str(row[0]), "title": row[1], "integrated": row[2]}
                        for row in cur.fetchall()
                    ]
        except Exception:
            app.logger.exception("Gagal memuat daftar/status CBT Learning Hub untuk %s", slug)
    response = make_response(render_template(
        templates[slug],
        cbt_exams=cbt_exams,
        legacy_cbt_exams=legacy_cbt_exams,
        progress_visible=progress_visible,
        progress_available=progress_available,
    ))
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@app.route("/generasi-berdampak/hadziq/learninghub/cbt")
def learninghub_hadziq_cbt():
    return render_template("LeaningHub/hadziq_cbt.html")



# Token CSRF khusus tindakan hapus hasil CBT dari dashboard Admin.
def _learning_delete_csrf_token():
    token = session.get("learning_delete_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["learning_delete_csrf"] = token
    return token


@app.route("/generasi-berdampak/learninghub/dashboard/results/<int:result_id>/delete", methods=["POST"])
def delete_learning_test_result(result_id):
    # Hapus satu hasil ujian terpilih saja. Tidak ada bulk delete.
    if not is_admin():
        abort(403)
    import hmac
    submitted_token = request.form.get("csrf_token", "")
    if not hmac.compare_digest(submitted_token, _learning_delete_csrf_token()):
        abort(400)
    if not db.db_enabled():
        abort(503)
    try:
        with db._conn() as conn, conn.cursor() as cur:
            cur.execute("""DELETE FROM learning_results WHERE id = %s
                           AND coalesce(quiz_title,'') NOT LIKE 'Grammar Academy %%' RETURNING id""", (result_id,))
            removed = cur.fetchone()
            conn.commit()
        flash("Hasil ujian terpilih berhasil dihapus." if removed else "Hasil ujian tidak ditemukan atau dikelola oleh Grammar Academy.", "success" if removed else "warning")
    except Exception:
        app.logger.exception("Gagal menghapus hasil ujian dari dashboard")
        flash("Gagal menghapus hasil ujian. Coba lagi.", "error")
    selected = request.form.get("child", "dzaky")
    if selected not in ("dzaky", "hadziq", "fiori", "hazel"):
        selected = "dzaky"
    return redirect(url_for("parent_learning_dashboard", child=selected), code=303)


# =====================================================
# PARENT LEARNING DASHBOARD
# =====================================================

@app.route("/generasi-berdampak/learninghub/dashboard")
def parent_learning_dashboard():
    # Hanya admin yang boleh melihat hasil belajar anak
    if not is_admin():
        abort(403)

    children = [
        {"slug": "dzaky", "name": "Dzaky Albarra", "grade": "SMA Kelas 10"},
        {"slug": "hadziq", "name": "Hadziq Dizhwar", "grade": "SMP Kelas 9"},
        {"slug": "fiori", "name": "Fiori Ghania Albina", "grade": "SD Kelas 5"},
        {"slug": "hazel", "name": "Hazel Aghnia Dinara", "grade": "PAUD"},
    ]

    stats = {
        c["slug"]: {"count": 0, "avg": None, "best": None}
        for c in children
    }

    from learning_analytics import build_dashboard, fetch_dashboard
    selected = request.args.get("child", "dzaky")
    if selected not in stats:
        selected = "dzaky"
    analytics = build_dashboard([], [], selected)
    attempts = []
    level_analysis = None
    database_message = ""

    if not db.db_enabled():
        database_message = "Database belum diaktifkan."
    else:
        try:
            from question_generator import _schema as ensure_question_bank_schema
            ensure_question_bank_schema()
            with db._conn() as conn, conn.cursor() as cur:
                cur.execute("""
                    SELECT child_slug, COUNT(*),
                           ROUND(AVG(score), 1), MAX(score)
                    FROM learning_results
                    GROUP BY child_slug
                """)

                for slug, count, avg, best in cur.fetchall():
                    if slug in stats:
                        stats[slug] = {
                            "count": count,
                            "avg": avg,
                            "best": best
                        }

                cur.execute("""
                    SELECT id, child_slug, quiz_title, subject,
                           score, correct_count,
                           total_questions, submitted_at
                    FROM learning_results
                    WHERE child_slug = %s
                    ORDER BY submitted_at DESC NULLS LAST, id DESC
                    LIMIT 100
                """, (selected,))

                columns = [
                    "id", "child_slug", "quiz_title", "subject",
                    "score", "correct_count",
                    "total_questions", "submitted_at"
                ]

                attempts = [
                    dict(zip(columns, row))
                    for row in cur.fetchall()
                ]

                analytics = fetch_dashboard(cur, selected)

                if selected == "hadziq":
                    # Only attempts submitted after server-side level scoring have
                    # a trustworthy difficulty breakdown. Never fabricate older data.
                    from cbt_difficulty import ensure_table, recommendation
                    ensure_table(cur)
                    cur.execute("""
                        SELECT r.id, r.quiz_title, r.submitted_at,
                               d.difficulty, d.correct_count, d.total_questions
                        FROM learning_results r
                        JOIN cbt_difficulty_scores d ON d.result_id = r.id
                        WHERE r.id = (
                            SELECT r2.id FROM learning_results r2
                            WHERE r2.child_slug = %s
                              AND r2.subject = 'Matematika - SPLDV'
                              AND EXISTS (
                                SELECT 1 FROM cbt_difficulty_scores s
                                WHERE s.result_id = r2.id
                              )
                            ORDER BY r2.submitted_at DESC, r2.id DESC LIMIT 1
                        )
                        ORDER BY CASE d.difficulty
                            WHEN 'Mudah' THEN 1 WHEN 'Sedang' THEN 2 ELSE 3 END
                    """, ("hadziq",))
                    breakdown = cur.fetchall()
                    if breakdown:
                        levels = []
                        from cbt_difficulty import PASSING_GRADE
                        for _, _, _, difficulty, correct_count, total_questions in breakdown:
                            percent = round(correct_count * 100 / total_questions, 1)
                            levels.append({
                                "level": difficulty, "correct": correct_count,
                                "total": total_questions, "percent": percent,
                                "remedial": recommendation(difficulty, percent),
                                "needs_practice": percent < PASSING_GRADE,
                            })
                        level_analysis = {
                            "result_id": breakdown[0][0],
                            "title": breakdown[0][1],
                            "date": breakdown[0][2],
                            "passing_grade": PASSING_GRADE,
                            "levels": levels,
                            "needs_remedial": any(l["needs_practice"] for l in levels),
                        }
                        cur.execute(
                            "SELECT id FROM question_bank_drafts WHERE remedial_source_result_id=%s",
                            (breakdown[0][0],),
                        )
                        found_draft = cur.fetchone()
                        level_analysis["remedial_draft_id"] = found_draft[0] if found_draft else None

        except Exception:
            app.logger.exception("Learning Dashboard DB error")
            database_message = (
                "Tabel hasil ujian belum tersedia "
                "atau database tidak dapat dibaca."
            )

    response = make_response(render_template(
        "LeaningHub/dashboard.html",
        children=children,
        stats=stats,
        selected=selected,
        analytics=analytics,
        attempts=attempts,
        level_analysis=level_analysis,
        remedial_csrf_token=__import__("question_generator", fromlist=["_token"])._token(),
        delete_csrf_token=_learning_delete_csrf_token(),
        database_message=database_message
    ))

    response.headers["Cache-Control"] = "no-store, private"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"

    return response


# ==========================================
# API HASIL CBT HADZIQ - LEARNING HUB
# ==========================================
@app.post("/api/learninghub/hadziq/session")
def hadziq_cbt_session():
    import hmac
    from cbt_live import touch_session, LEGACY_KEY
    expected = os.environ.get("HADZIQ_CBT_PIN", "")
    supplied = request.headers.get("X-CBT-PIN", "")
    if not is_admin() and not (expected and hmac.compare_digest(supplied, expected)):
        return {"error": "PIN peserta tidak valid."}, 403
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("action") not in ("start", "heartbeat"):
        return {"error": "Aktivitas tidak valid."}, 400
    try:
        session_id = uuid.UUID(str(data.get("attempt_id")))
    except (ValueError, TypeError, AttributeError):
        return {"error": "ID sesi tidak valid."}, 400
    if not db.db_enabled():
        return {"error": "Database belum aktif."}, 503
    with db._conn() as conn, conn.cursor() as cur:
        active = touch_session(cur, "hadziq", LEGACY_KEY, session_id, data["action"])
    return {"active": active}, 200

@app.route("/api/learninghub/hadziq/results", methods=["POST"])
def save_hadziq_cbt_result():
    

    # Akses Admin atau PIN peserta Hadziq
    import hmac

    pin_tersimpan = os.environ.get("HADZIQ_CBT_PIN", "")
    pin_peserta = request.headers.get("X-CBT-PIN", "")

    pin_valid = (
        bool(pin_tersimpan)
        and hmac.compare_digest(pin_peserta, pin_tersimpan)
    )

    if not is_admin() and not pin_valid:
        return {"error": "PIN peserta tidak valid."}, 403


    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"error": "Format data harus JSON."}, 400


    answers = data.get("answers")

    if not isinstance(answers, dict):
        return {"error": "Jawaban CBT tidak valid."}, 400

    if len(answers) > 50:
        return {"error": "Jumlah jawaban melebihi 50 soal."}, 400

    for nomor, jawaban in answers.items():
        if str(nomor) not in {str(i) for i in range(50)}:
            return {"error": "Nomor soal tidak valid."}, 400

        if jawaban not in ("A", "B", "C", "D", "E"):
            return {"error": "Pilihan jawaban tidak valid."}, 400

  
    # Kunci jawaban 50 soal CBT Hadziq
    answer_keys = (
        "C C D D D C C C C D B E C D C D C D C C "
        "B C B D B D B D "
        "A B C D B B D "
        "C C A B C "
        "B C D A B "
        "C B D B C"
    ).split()

    # Hitung nilai berdasarkan jawaban peserta
    correct = sum(
        1
        for i, key in enumerate(answer_keys)
        if answers.get(str(i)) == key
    )

    total_questions = len(answer_keys)
    score = round(correct * 100 / total_questions, 2)

    # Simpan hasil CBT Hadziq ke database Neon
    if not db.db_enabled():
        return {"error": "Database belum aktif."}, 503
        
    # Validasi ID unik pengerjaan CBT
    attempt_id_raw = data.get("attempt_id")

    try:
        attempt_id = uuid.UUID(str(attempt_id_raw))
    except (ValueError, TypeError, AttributeError):
        return {"error": "ID pengerjaan ujian tidak valid."}, 400
    try:
        with db._conn() as conn:
            with conn.cursor() as cur:
    
                    cur.execute("""
                        INSERT INTO learning_results
                        (attempt_id, child_slug, quiz_title, subject,
                         score, correct_count, total_questions)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (attempt_id) DO NOTHING
                    """, (
                        attempt_id,
                        "hadziq",
                        "Tryout CBT Trensains 1",
                        "Matematika, IPA, Bahasa Arab, Akhlak",
                        score,
                        correct,
                        total_questions
                    ))
                    try:
                        from cbt_live import finish_session, LEGACY_KEY
                        with conn.transaction():
                            finish_session(cur, "hadziq", LEGACY_KEY, attempt_id)
                    except Exception:
                        app.logger.exception("Gagal menutup sesi CBT Hadziq")

            conn.commit()
    except Exception:
        app.logger.exception("Gagal menyimpan hasil CBT Hadziq")
        return {"error": "Gagal menyimpan nilai."}, 500

    return {
        "status": "calculated",
        "child_slug": "hadziq",
        "score": score,
        "correct_count": correct,
        "total_questions": total_questions
    }, 200 
# ---------------------------------------------------------------- Untuk Bisnis
@app.route("/untuk-bisnis")
def business():
    return render_template(
        "business.html",
        hero=data.BUSINESS_HERO,
        services=data.BUSINESS_SERVICES,
        capabilities=data.BUSINESS_CAPABILITIES,
        active="business",
    )


# ---------------------------------------------------------------- Buku
@app.route("/buku")
def books():
    return render_template("books.html", books=data.BOOKS, active="books")


@app.route("/buku/<slug>")
def book_detail(slug):
    book = next((b for b in data.BOOKS if b["slug"] == slug), None)
    if book is None:
        abort(404)
    return render_template("book_detail.html", book=book, active="books")


# ---------------------------------------------------------------- Sumber Daya
@app.route("/sumber-daya")
def resources():
    return render_template("resources.html", resources=data.RESOURCES, active="resources")


# ---------------------------------------------------------------- Tentang
@app.route("/tentang")
def about():
    return render_template("about.html", philosophy=data.PHILOSOPHY, active="about")


# ---------------------------------------------------------------- Login
@app.route("/login")
def login():
    response = make_response(render_template(
        "login.html",
        providers=data.AUTH_PROVIDERS,
        google_enabled=google_enabled(),
        otp_enabled=email_login.enabled(),
        otp_family_only=emails.otp_relay_selected(),
        otp_csrf=email_login.csrf(),
        login_destination=email_login.destination(request.args.get("next")),
        active="login",
    ))
    response.headers["Cache-Control"]="private, no-store"
    return response


# ---------------------------------------------------------------- OAuth Google
# Nama cookie khusus untuk menyimpan state OAuth (terpisah dari session Flask).
OAUTH_STATE_COOKIE = "g_oauth_state"


def _state_serializer():
    return URLSafeSerializer(app.secret_key, salt="oauth-state")


@app.route("/auth/google")
def auth_google():
    if not google_enabled():
        flash("Login Google belum dikonfigurasi. Coba lagi nanti.", "error")
        return redirect(url_for("login"))

    # Buat state acak sendiri; JANGAN mengandalkan session Flask (rapuh di serverless).
    state = secrets.token_urlsafe(24)
    redirect_uri = url_for("auth_google_callback", _external=True)

    # Bangun URL otorisasi Google secara manual dengan state kita.
    metadata = oauth.google.load_server_metadata()
    auth_endpoint = metadata["authorization_endpoint"]
    params = {
        "response_type": "code",
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    from urllib.parse import urlencode
    auth_url = f"{auth_endpoint}?{urlencode(params)}"

    # Simpan state di cookie terpisah yang ditandatangani (bertahan antar-invocation).
    resp = make_response(redirect(auth_url))
    signed = _state_serializer().dumps(state)
    resp.set_cookie(
        OAUTH_STATE_COOKIE, signed,
        max_age=600, httponly=True, secure=True, samesite="Lax",
    )
    return resp


@app.route("/auth/google/callback")
def auth_google_callback():
    if not google_enabled():
        abort(404)
    if request.args.get("error"):
        flash("Login Google dibatalkan.", "error")
        return redirect(url_for("login"))

    # Verifikasi state: bandingkan query 'state' dengan cookie bertanda tangan.
    returned_state = request.args.get("state", "")
    signed_cookie = request.cookies.get(OAUTH_STATE_COOKIE, "")
    try:
        expected_state = _state_serializer().loads(signed_cookie)
    except BadSignature:
        expected_state = None
    if not returned_state or returned_state != expected_state:
        app.logger.error("OAuth state mismatch (cookie hilang/berbeda).")
        flash("Sesi login kedaluwarsa. Silakan coba lagi.", "error")
        return redirect(url_for("login"))

    code = request.args.get("code")
    if not code:
        flash("Gagal masuk dengan Google. Silakan coba lagi.", "error")
        return redirect(url_for("login"))

    try:
        # Tukar authorization code -> token via requests langsung ke token endpoint,
        # menyertakan client_id & client_secret secara eksplisit (client_secret_post).
        import requests as _requests
        metadata = oauth.google.load_server_metadata()
        token_endpoint = metadata["token_endpoint"]
        redirect_uri = url_for("auth_google_callback", _external=True)
        token_resp = _requests.post(
            token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
            },
            timeout=15,
        )
        if token_resp.status_code != 200:
            app.logger.error("Token endpoint %s: %s", token_resp.status_code, token_resp.text)
            flash("Gagal masuk dengan Google. Silakan coba lagi.", "error")
            return redirect(url_for("login"))
        access_token = token_resp.json().get("access_token")
        # Ambil profil user dari endpoint userinfo memakai access token.
        info_resp = _requests.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        info = info_resp.json()
    except Exception as e:
        app.logger.error("OAuth token exchange gagal: %s", repr(e))
        flash("Gagal masuk dengan Google. Silakan coba lagi.", "error")
        return redirect(url_for("login"))

    if not info.get("email") or info.get("email_verified") is not True:
        flash("Tidak bisa membaca data akun Google.", "error")
        return redirect(url_for("login"))

    email_login.revoke_current_remembered_session()
    session.clear()
    session["user"] = {
        "name": info.get("name", info["email"].split("@")[0]),
        "email": info["email"],
        "picture": info.get("picture", ""),
    }
    # Simpan/update user ke database (jika DB tersedia). Jangan gagalkan login
    # kalau DB bermasalah, cukup catat error.
    if db.db_enabled():
        try:
            db.upsert_user(
                session["user"]["email"],
                session["user"]["name"],
                session["user"]["picture"],
            )
        except Exception as e:
            app.logger.error("Gagal simpan user ke DB: %s", repr(e))
    # Hapus cookie state yang sudah dipakai.
    resp = make_response(redirect(url_for("account")))
    resp.delete_cookie(OAUTH_STATE_COOKIE)
    flash(f"Selamat datang, {session['user']['name']} 👋", "success")
    return resp


@app.route("/logout")
def logout():
    email_login.revoke_current_remembered_session()
    session.clear()
    flash("Kamu sudah keluar.", "success")
    return redirect(url_for("home"))


@app.route("/akun")
def account():
    user = session.get("user")
    if not user:
        return redirect(url_for("login"))
    owned = []
    if db.db_enabled():
        try:
            owned = db.my_courses(user["email"])
        except Exception as e:
            app.logger.error("Gagal ambil kelas user: %s", repr(e))
    return render_template("account.html", owned=owned, active="")


# ---------------------------------------------------------------- Kelas (berbayar)
@app.route("/kelas")
def courses():
    items = db.list_courses() if db.db_enabled() else []
    return render_template("courses.html", courses=items, active="courses")


@app.route("/kelas/<slug>")
def course_detail(slug):
    course = db.get_course(slug) if db.db_enabled() else None
    if not course:
        abort(404)
    user = session.get("user")
    owned = bool(user) and db.has_access(user["email"], slug)
    return render_template(
        "course_detail.html", course=course, owned=owned, active="courses"
    )


@app.route("/kelas/<slug>/beli", methods=["POST"])
def course_buy(slug):
    """Mulai pembelian kelas.

    - Jika Midtrans aktif: buat order (pending) + transaksi Snap, arahkan user
      ke halaman pembayaran Midtrans. Akses diberikan lewat webhook setelah bayar.
    - Jika Midtrans belum dikonfigurasi: fallback beri akses langsung (mode uji),
      supaya alur tetap bisa dicoba sebelum key pembayaran dipasang.
    """
    user = session.get("user")
    if not user:
        return redirect(url_for("login"))
    course = db.get_course(slug) if db.db_enabled() else None
    if not course:
        abort(404)

    # Fallback mode uji (belum ada Midtrans): beri akses langsung.
    if not payments.is_enabled():
        try:
            db.enroll(user["email"], slug, status="paid")
            flash(f"(Mode uji) Kamu sekarang punya akses ke \u201c{course['title']}\u201d.", "success")
        except Exception as e:
            app.logger.error("Gagal enroll (mode uji): %s", repr(e))
            flash("Terjadi kesalahan. Coba lagi.", "error")
        return redirect(url_for("course_detail", slug=slug))

    # Mode pembayaran sungguhan (Midtrans Snap).
    order_id = f"HB-{slug[:12]}-{uuid.uuid4().hex[:10]}"
    amount = int(course["price"])
    try:
        db.create_order(order_id, user["email"], slug, amount, status="pending")
    except Exception as e:
        app.logger.error("Gagal buat order: %s", repr(e))
        flash("Terjadi kesalahan. Coba lagi.", "error")
        return redirect(url_for("course_detail", slug=slug))

    redirect_url, err = payments.create_snap_transaction(
        order_id, amount, course["title"], user["email"], user["name"]
    )
    if err:
        app.logger.error("Midtrans gagal: %s", err)
        flash("Gagal memulai pembayaran. Coba lagi nanti.", "error")
        return redirect(url_for("course_detail", slug=slug))
    return redirect(redirect_url)


@app.route("/midtrans/notify", methods=["POST"])
def midtrans_notify():
    """Webhook dari Midtrans. Set order 'paid' dan beri akses bila pembayaran sukses."""
    payload = request.get_json(silent=True) or {}
    order_id = payload.get("order_id", "")
    status_code = payload.get("status_code", "")
    gross_amount = payload.get("gross_amount", "")
    signature = payload.get("signature_key", "")
    txn_status = payload.get("transaction_status", "")
    fraud = payload.get("fraud_status", "accept")

    if not payments.verify_signature(order_id, status_code, gross_amount, signature):
        app.logger.error("Webhook signature tidak valid untuk %s", order_id)
        abort(403)

    order = db.get_order(order_id)
    if not order:
        abort(404)

    if txn_status in ("capture", "settlement") and fraud == "accept":
        db.set_order_status(order_id, "paid")
        db.enroll(order["email"], order["course_slug"], status="paid")
        # Kirim email notifikasi ke pembeli & admin (aman bila email belum dikonfigurasi).
        if emails.emails_enabled():
            try:
                course = db.get_course(order["course_slug"])
                course_title = course["title"] if course else order["course_slug"]
                buyer_name = db.get_user_name(order["email"]) or ""
                res = emails.send_purchase_emails(
                    order["email"], buyer_name, course_title, order["amount"]
                )
                app.logger.info("Email notif pembelian: %s", res)
            except Exception as e:
                app.logger.error("Gagal kirim email notif: %s", repr(e))
    elif txn_status in ("cancel", "deny", "expire"):
        db.set_order_status(order_id, "failed")
    return "OK", 200


@app.route("/kelas/<slug>/selesai")
def course_finish(slug):
    """Halaman kembali setelah user menyelesaikan pembayaran di Midtrans."""
    course = db.get_course(slug) if db.db_enabled() else None
    if not course:
        abort(404)
    user = session.get("user")
    owned = bool(user) and db.has_access(user["email"], slug)
    return render_template(
        "course_finish.html", course=course, owned=owned, active="courses"
    )


@app.route("/kelas/<slug>/belajar")
def course_learn(slug):
    """Ruang belajar: hanya untuk user yang sudah punya akses (sudah bayar)."""
    course = db.get_course(slug) if db.db_enabled() else None
    if not course:
        abort(404)
    user = session.get("user")
    # Wajib login.
    if not user:
        flash("Silakan masuk untuk mengakses materi kelas.", "error")
        return redirect(url_for("login"))
    # Wajib punya akses (sudah bayar).
    if not db.has_access(user["email"], slug):
        flash("Kamu belum punya akses ke kelas ini.", "error")
        return redirect(url_for("course_detail", slug=slug))
    materials = data.COURSE_MATERIALS.get(slug, [])
    return render_template(
        "course_learn.html", course=course, materials=materials, active="courses"
    )


# ---------------------------------------------------------------- Pencarian
def _build_search_index():
    """Kumpulkan semua konten yang bisa dicari menjadi satu daftar seragam."""
    index = []
    for t in data.LEARN_TOPICS:
        index.append({
            "title": t["title"], "desc": t.get("desc", ""), "body": t.get("intro", ""),
            "kind": "Belajar", "url": url_for("learn_detail", slug=t["slug"]),
        })
    for b in data.BOOKS:
        if b["status"] == "available":
            index.append({
                "title": b["title"], "desc": b.get("blurb", ""), "body": b.get("desc", ""),
                "kind": "Buku", "url": url_for("book_detail", slug=b["slug"]),
            })
    for s in data.BUSINESS_SERVICES:
        index.append({
            "title": s["title"], "desc": s.get("desc", ""), "body": "",
            "kind": "Untuk Bisnis", "url": url_for("business"),
        })
    for r in data.RESOURCES:
        index.append({
            "title": r["title"], "desc": r.get("desc", ""), "body": "",
            "kind": "Sumber Daya", "url": url_for("resources"),
        })
    return index


@app.route("/cari")
def search():
    query = request.args.get("q", "").strip()
    results = []
    if query:
        q = query.lower()
        for item in _build_search_index():
            haystack = f"{item['title']} {item['desc']} {item['body']}".lower()
            if q in haystack:
                results.append(item)
    return render_template("search.html", query=query, results=results, active="")


# ---------------------------------------------------------------- Bergabung
@app.route("/bergabung", methods=["GET", "POST"])
def join():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        if not email:
            flash("Mohon isi alamat email kamu.", "error")
        else:
            flash(
                "Terima kasih sudah bergabung. Satu refleksi pilihan akan segera "
                "hadir di inbox-mu 🌱",
                "success",
            )
            return redirect(url_for("join"))
    return render_template("join.html", active="join")


# ---------------------------------------------------------------- Rumah / Properti
@app.route("/rumah")
def properties():
    items = []
    if db.db_enabled():
        try:
            items = db.list_properties()
        except Exception as e:
            app.logger.error("properties list gagal: %s", repr(e))
            items = []
    return render_template("properties.html", properties=items, active="properties")


@app.route("/rumah/<slug>")
def property_detail(slug):
    prop = None
    if db.db_enabled():
        try:
            prop = db.get_property(slug)
        except Exception as e:
            app.logger.error("property_detail gagal: %s", repr(e))
            prop = None
    if not prop:
        abort(404)
    return render_template("property_detail.html", prop=prop, active="properties")


# ================================================================
# ADMIN — Dashboard Generasi Berdampak (hanya untuk admin)
# ================================================================
def _require_admin():
    """Kembalikan None bila admin; selain itu kembalikan redirect/abort."""
    if not session.get("user"):
        return redirect(url_for("login"))
    if not is_admin():
        abort(403)
    return None


@app.route("/admin")
def admin_home():
    guard = _require_admin()
    if guard:
        return guard
    # Tahan banting: bila tabel belum dibuat (belum pernah /admin/init),
    # query akan gagal. Jangan 500 — tampilkan state kosong agar tombol
    # "Inisialisasi Database" tetap bisa diklik.
    children = []
    if db.db_enabled():
        try:
            children = db.list_children()
        except Exception as e:
            app.logger.error("admin_home list_children gagal: %s", repr(e))
            children = []

    # Admin: tampilkan juga daftar kelas & rumah untuk dikelola.
    courses = []
    properties_list = []
    if db.db_enabled():
        try:
            courses = db.list_courses()
        except Exception as e:
            app.logger.error("admin_home list_courses gagal: %s", repr(e))
            courses = []
        try:
            properties_list = db.list_properties()
        except Exception as e:
            app.logger.error("admin_home list_properties gagal: %s", repr(e))
            properties_list = []

    return render_template(
        "admin/home.html", children=children, courses=courses,
        properties=properties_list, active=""
    )


@app.route("/admin/init")
def admin_init():
    """Buat tabel & migrasi data anak dari data.py (sekali). Hanya admin."""
    guard = _require_admin()
    if guard:
        return guard
    try:
        db.init_db()
        db.seed_children(data.CHILDREN)
        # Set/perbarui email pemilik tiap anak (idempoten, tak menimpa konten).
        db.set_child_owners(data.CHILDREN)
        # Seed listing rumah awal (hanya bila tabel properties masih kosong).
        db.seed_properties(data.PROPERTIES)
        # Selaraskan foto rumah seed dengan sumber terbaru (/static) — aman,
        # hanya menyentuh kolom photos.
        db.refresh_property_photos(data.PROPERTIES)
        flash("Database siap: data anak, email pemilik, & rumah dimigrasi.", "success")
    except Exception as e:
        app.logger.error("admin_init gagal: %s", repr(e))
        flash(f"Gagal inisialisasi: {e}", "error")
    return redirect(url_for("admin_home"))


def _load_editable_child(slug):
    """Ambil anak & pastikan user boleh mengeditnya.

    Kembalikan (child, None) bila boleh; (None, response) bila harus
    redirect/abort (belum login, DB belum siap, tidak ada, atau 403).
    """
    if not session.get("user"):
        return None, redirect(url_for("login"))
    try:
        child = db.get_child(slug)
    except Exception as e:
        app.logger.error("get_child gagal: %s", repr(e))
        flash("Database belum siap. Hubungi admin.", "error")
        return None, redirect(url_for("admin_home"))
    if not child:
        return None, abort(404)
    if not can_edit_child(child):
        return None, abort(403)
    return child, None


@app.route("/admin/anak/<slug>")
def admin_child(slug):
    child, resp = _load_editable_child(slug)
    if resp:
        return resp
    return render_template(
        "admin/child.html", child=child, sections=db.CHILD_SECTIONS, active=""
    )


@app.route("/admin/anak/<slug>/profil", methods=["POST"])
def admin_child_profile(slug):
    child, resp = _load_editable_child(slug)
    if resp:
        return resp
    f = request.form
    # Status (aktif/coming_soon) hanya boleh diubah admin. Untuk anak,
    # pertahankan status yang sudah ada.
    if is_admin():
        status = f.get("status", "active").strip()
    else:
        status = child.get("status", "active")
    db.upsert_child(
        slug,
        f.get("name", "").strip(),
        status,
        f.get("focus", "").strip(),
        f.get("short", "").strip(),
        f.get("intro", "").strip(),
        f.get("journey", "").strip(),
    )
    flash("Profil disimpan.", "success")
    return redirect(url_for("admin_child", slug=slug))


@app.route("/admin/anak/<slug>/item/tambah", methods=["POST"])
def admin_item_add(slug):
    child, resp = _load_editable_child(slug)
    if resp:
        return resp
    section = request.form.get("section", "").strip()
    # Semua field selain 'section' jadi isi konten (dict).
    content = {k: v.strip() for k, v in request.form.items() if k != "section" and v.strip()}
    if section and content:
        db.add_child_item(slug, section, content)
        flash("Item ditambahkan.", "success")
    else:
        flash("Mohon isi minimal satu kolom.", "error")
    return redirect(url_for("admin_child", slug=slug))


@app.route("/admin/item/<int:item_id>/hapus", methods=["POST"])
def admin_item_delete(item_id):
    if not session.get("user"):
        return redirect(url_for("login"))
    item = db.get_child_item(item_id)
    if not item:
        abort(404)
    # Pastikan user boleh mengedit anak pemilik item ini.
    back_slug = request.form.get("slug", "")
    child, resp = _load_editable_child(back_slug) if back_slug else (None, abort(403))
    if resp:
        return resp
    # Keamanan: item harus benar milik anak tersebut.
    if item.get("child_id") != child.get("id"):
        abort(403)
    db.delete_child_item(item_id)
    flash("Item dihapus.", "success")
    return redirect(url_for("admin_child", slug=back_slug))


@app.route("/admin/kelas", methods=["POST"])
def admin_course_add():
    """Tambah/perbarui kelas (hanya admin)."""
    guard = _require_admin()
    if guard:
        return guard
    f = request.form
    slug = f.get("slug", "").strip().lower()
    title = f.get("title", "").strip()
    description = f.get("description", "").strip()
    price_raw = f.get("price", "").strip().replace(".", "").replace(",", "")
    if not slug or not title:
        flash("Slug dan judul kelas wajib diisi.", "error")
        return redirect(url_for("admin_home"))
    try:
        price = int(price_raw or "0")
        if price < 0:
            raise ValueError
    except ValueError:
        flash("Harga harus berupa angka (contoh: 149000).", "error")
        return redirect(url_for("admin_home"))
    try:
        db.upsert_course(slug, title, description, price)
        flash(f"Kelas '{title}' disimpan.", "success")
    except Exception as e:
        app.logger.error("admin_course_add gagal: %s", repr(e))
        flash(f"Gagal menyimpan kelas: {e}", "error")
    return redirect(url_for("admin_home"))


@app.route("/admin/kelas/<slug>/hapus", methods=["POST"])
def admin_course_delete(slug):
    """Hapus kelas (hanya admin)."""
    guard = _require_admin()
    if guard:
        return guard
    try:
        db.delete_course(slug)
        flash("Kelas dihapus.", "success")
    except Exception as e:
        app.logger.error("admin_course_delete gagal: %s", repr(e))
        flash(f"Gagal menghapus kelas: {e}", "error")
    return redirect(url_for("admin_home"))


@app.route("/admin/rumah", methods=["POST"])
def admin_property_add():
    """Tambah/perbarui rumah (hanya admin)."""
    guard = _require_admin()
    if guard:
        return guard
    f = request.form
    slug = f.get("slug", "").strip().lower()
    title = f.get("title", "").strip()
    if not slug or not title:
        flash("Slug dan judul rumah wajib diisi.", "error")
        return redirect(url_for("admin_home"))
    price_raw = f.get("price", "").strip().replace(".", "").replace(",", "")
    try:
        price = int(price_raw or "0")
        if price < 0:
            raise ValueError
    except ValueError:
        flash("Harga harus berupa angka (contoh: 850000000).", "error")
        return redirect(url_for("admin_home"))
    # Foto: satu URL per baris (atau dipisah koma).
    raw_photos = f.get("photos", "")
    photos = [p.strip() for p in re.split(r"[\n,]+", raw_photos) if p.strip()]
    try:
        db.upsert_property(
            slug, title,
            f.get("description", "").strip(),
            price,
            f.get("address", "").strip(),
            f.get("maps_url", "").strip(),
            photos,
            f.get("status", "available").strip(),
        )
        flash(f"Rumah '{title}' disimpan.", "success")
    except Exception as e:
        app.logger.error("admin_property_add gagal: %s", repr(e))
        flash(f"Gagal menyimpan rumah: {e}", "error")
    return redirect(url_for("admin_home"))


@app.route("/admin/rumah/<slug>/hapus", methods=["POST"])
def admin_property_delete(slug):
    """Hapus rumah (hanya admin)."""
    guard = _require_admin()
    if guard:
        return guard
    try:
        db.delete_property(slug)
        flash("Rumah dihapus.", "success")
    except Exception as e:
        app.logger.error("admin_property_delete gagal: %s", repr(e))
        flash(f"Gagal menghapus rumah: {e}", "error")
    return redirect(url_for("admin_home"))


@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html", active=""), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html", active=""), 404


if __name__ == "__main__":
    app.run(debug=True)

