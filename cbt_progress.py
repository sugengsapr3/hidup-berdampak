"""Per-package CBT progress; use persisted scores, not HTML publication status."""
from collections import Counter
from cbt_difficulty import PASSING_GRADE, ensure_table as ensure_difficulty_table
from cbt_subjects import ensure_subject_table
from cbt_live import fetch_live

LEGACY_TITLE = "Tryout CBT Trensains 1"

def ensure_exam_reference(cur):
    # Older rows stay NULL; old packages can be matched conservatively by title.
    cur.execute("""
        SELECT EXISTS (
            SELECT 1 FROM pg_attribute
            WHERE attrelid = 'learning_results'::regclass
              AND attname = 'exam_id' AND NOT attisdropped
        )
    """)
    if not cur.fetchone()[0]:
        cur.execute("ALTER TABLE learning_results ADD COLUMN IF NOT EXISTS exam_id UUID")

def progress_for_attempt(result):
    if result is None:
        return {"kind": "new", "label": "Belum dikerjakan"}
    correct, total = result["correct"], result["total"]
    if not total or correct is None or not 0 <= correct <= total:
        return {"kind": "unknown", "label": "Hasil belum dapat diverifikasi"}
    score = round(100 * correct / total, 2)
    subject_rows = result.get("subjects") or []
    level_rows = result.get("levels") or []
    # Only use a breakdown when it accounts for the entire result.
    def complete(rows):
        return (bool(rows) and all(n > 0 and 0 <= c <= n for c, n in rows)
                and sum(n for c, n in rows) == total
                and sum(c for c, n in rows) == correct)
    valid_subjects = subject_rows if complete(subject_rows) else []
    valid_levels = level_rows if complete(level_rows) else []
    gaps = any(c*100 < PASSING_GRADE*n for c,n in [*valid_subjects,*valid_levels])
    if correct*100 < PASSING_GRADE*total or gaps:
        kind, label = "remedial", "Perlu remedial"
    elif valid_subjects or valid_levels:
        kind, label = "passed", "Lulus · Tidak perlu remedial"
    else:
        kind, label = "passed_total", "Lulus · berdasarkan nilai total"
    return {"kind": kind, "label": label, "score": score,
            "correct": correct, "total": total, "historical": not result.get("exam_id")}

def attach_progress(packages, results, slug, legacy=()):
    """Results must be ordered newest-first; exact UUID wins, titles only for unambiguous old rows."""
    counts = Counter(p["title"] for p in packages)
    by_id, by_title = {}, {}
    for r in results:
        if r["exam_id"]:
            by_id.setdefault(str(r["exam_id"]), r)
        else:
            by_title.setdefault(r["title"], r)
    for p in packages:
        if not p["integrated"]:
            p["progress"] = {"kind": "untracked", "label": "Nilai belum terintegrasi"}
            continue
        matched = by_id.get(str(p["id"]))
        previous = by_title.get(p["title"])
        reserved = slug == "hadziq" and p["title"] == LEGACY_TITLE
        if matched is None and previous is not None:
            if not reserved and counts[p["title"]] == 1 and previous["total"] == p["question_count"]:
                matched = previous
            else:
                p["progress"] = {"kind": "unknown", "label": "Riwayat lama belum terverifikasi"}
                continue
        p["progress"] = progress_for_attempt(matched)
    for p in legacy:
        if p["key"] == "trensains":
            old = by_title.get(LEGACY_TITLE)
            if old is not None and (counts[LEGACY_TITLE] or old["total"] != 50):
                p["progress"] = {"kind": "unknown", "label": "Riwayat lama belum terverifikasi"}
            else:
                p["progress"] = progress_for_attempt(old)

def fetch_progress(cur, slug, packages, legacy):
    ensure_exam_reference(cur)
    ensure_subject_table(cur)
    ensure_difficulty_table(cur)
    cur.execute("""
        WITH latest AS (
            SELECT DISTINCT ON (exam_id, quiz_title)
                id, exam_id, quiz_title, correct_count, total_questions, submitted_at
            FROM learning_results
            WHERE child_slug = %s
            ORDER BY exam_id, quiz_title, submitted_at DESC NULLS LAST, id DESC
        )
        SELECT l.exam_id, l.quiz_title, l.correct_count, l.total_questions,
            COALESCE((SELECT json_agg(json_build_array(s.correct_count,s.total_questions))
                FROM cbt_subject_scores s WHERE s.result_id=l.id), '[]'::json),
            COALESCE((SELECT json_agg(json_build_array(d.correct_count,d.total_questions))
                FROM cbt_difficulty_scores d WHERE d.result_id=l.id), '[]'::json)
        FROM latest l ORDER BY l.submitted_at DESC NULLS LAST, l.id DESC
    """, (slug,))
    results = [dict(zip(("exam_id","title","correct","total","subjects","levels"), row))
               for row in cur.fetchall()]
    attach_progress(packages, results, slug, legacy)
    fetch_live(cur, slug, packages, legacy)
