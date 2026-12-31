"""Private family TKA prep center; reuses the verified HTML CBT pipeline."""
import json
from flask import Blueprint, abort, current_app, make_response, redirect, render_template, url_for
from cbt_library import _admin, _table, _token, _verify_token
from cbt_manifest import parse_manifest
from cbt_progress import fetch_progress
from db import _conn, db_enabled
from tka_bank import MODES, PROFILES, SCOPE, SOURCES, package, packages

bp = Blueprint("tka", __name__, url_prefix="/generasi-berdampak/learninghub/tka")

@bp.before_request
def restrict_access():
    if not _admin():
        abort(403)

@bp.after_request
def private_headers(response):
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response

def manifest_for(p):
    q = p["questions"]
    return {"answer_keys": [x["key"] for x in q],
            "subject": ", ".join(dict.fromkeys(x["subject"] for x in q)),
            "question_subjects": [x["subject"] for x in q],
            "question_levels": [x["level"] for x in q]}

def html_for(p):
    html = render_template("LeaningHub/tka_exam.html", p=p, manifest=manifest_for(p))
    if parse_manifest(html) != manifest_for(p):
        raise ValueError("Invalid TKA manifest")
    return html

@bp.get("/")
def home():
    specs = packages()
    summaries = [dict(id=str(p["id"]), slug=p["slug"], title=p["title"], mode=p["mode"],
                      count=len(p["questions"]), minutes=p["minutes"],
                      question_count=len(p["questions"]), integrated=True,
                      installed=False) for p in specs]
    database_ok = False
    progress_ok = False
    if db_enabled():
        try:
            _table()
            with _conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT id,published,answer_keys IS NOT NULL FROM cbt_html_packages WHERE id=ANY(%s)", ([p["id"] for p in specs],))
                installed = {str(r[0]): (r[1],r[2]) for r in cur.fetchall()}
                for summary in summaries:
                    if summary["id"] in installed:
                        summary["installed"] = True
                        summary["published"],summary["integrated"] = installed[summary["id"]]
                database_ok = True
                for slug in PROFILES:
                    tracked = [p for p in summaries if p["slug"] == slug and p["installed"]]
                    if tracked:
                        fetch_progress(cur, slug, tracked, [])
                progress_ok = True
        except Exception:
            current_app.logger.exception("TKA progress unavailable")
    return render_template("LeaningHub/tka_center.html", profiles=PROFILES, scope=SCOPE, sources=SOURCES,
                           summaries=summaries, total=sum(p["count"] for p in summaries),
                           database_ok=database_ok, progress_ok=progress_ok, csrf=_token())

@bp.post("/activate")
def activate():
    """Explicit admin opt-in; insert only missing IDs; no overwrite or re-publish."""
    if not _verify_token():
        abort(400)
    if not db_enabled():
        abort(503)
    rows = []
    for p in packages():
        html = html_for(p)
        manifest = manifest_for(p)
        manifest["tka_private"] = True
        rows.append((p["id"],p["title"],p["slug"],html,json.dumps(manifest)))
    _table()
    with _conn() as conn, conn.cursor() as cur:
        for row in rows:
            cur.execute("""INSERT INTO cbt_html_packages
                  (id,title,child_slug,html_content,answer_keys,published)
                  VALUES (%s,%s,%s,%s,%s,TRUE)
                  ON CONFLICT (id) DO NOTHING""", row)
        conn.commit()
    return redirect(url_for("tka.home"))

@bp.get("/bank/<slug>/<mode>")
def bank(slug, mode):
    if slug not in PROFILES or mode not in MODES:
        abort(404)
    return render_template("LeaningHub/tka_bank.html", p=package(slug,mode))

@bp.get("/preview/<slug>/<mode>")
def preview(slug, mode):
    if slug not in PROFILES or mode not in MODES:
        abort(404)
    # Top-level browser preview is explicitly local, never submits to server.
    return make_response(html_for(package(slug,mode)))
