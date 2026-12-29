"""Evidence-based parent dashboard analytics; no inferred scores for mixed exams."""
from collections import defaultdict

TARGET = 75
GOALS = {
    "dzaky": "IELTS ≥ 7.5 · SAT Math ≥ 700 · Persiapan kuliah 2029",
    "hadziq": "Kesiapan masuk SMA · Penguasaan materi SMP",
    "fiori": "Kesiapan masuk SMP · Penguasaan materi SD",
    "hazel": "Kesiapan SD · Literasi dan numerasi dasar",
}
# Normalize only explicit aliases; preserve other subject labels from the exam.
ALIASES = {"pai": "Agama Islam", "agama islam": "Agama Islam",
           "matematika": "Matematika", "math": "Matematika",
           "bahasa inggris": "Bahasa Inggris", "english": "Bahasa Inggris",
           "bahasa indonesia": "Bahasa Indonesia", "ipa": "IPA",
           "psikotes": "Psikotes", "tajwid": "Tajwid"}
GENERIC = {"", "cbt", "campuran", "umum", "general"}

def classify(raw):
    label = (raw or "").strip()
    if label.casefold() in GENERIC or "," in label or ";" in label:
        return None, None
    first, sep, topic = label.partition(" - ")
    first = first.strip()
    if not first or first.casefold() in GENERIC:
        return None, None
    return ALIASES.get(first.casefold(), first), topic.strip() if sep else None

def pct(correct, total):
    return round(100 * correct / total, 1) if total > 0 and 0 <= correct <= total else None

def metric(name, correct, total):
    score = pct(correct, total)
    if score is None:
        return None
    return {"name": name, "score": score, "target": TARGET,
            "gap": round(max(0, TARGET - score), 1), "correct": correct, "total": total}

def build_dashboard(rows, trend, child_slug):
    """Rows are latest per (quiz title, subject), not all retakes."""
    subject_counts = defaultdict(lambda: [0, 0])
    topic_counts = defaultdict(lambda: [0, 0])
    gaps = []
    unclassified = 0
    for r in rows:
        subject, topic = classify(r["subject"])
        correct, total = r["correct"], r["total"]
        if pct(correct, total) is None:
            continue
        # A stored verified breakdown takes precedence over the overall score.
        breakdown = r.get("subjects") or []
        valid = [b for b in breakdown if classify(b[0])[0] and pct(b[1], b[2]) is not None]
        if valid and sum(b[2] for b in valid) == total and sum(b[1] for b in valid) == correct:
            for label, c, n in valid:
                name, _ = classify(label)
                subject_counts[name][0] += c
                subject_counts[name][1] += n
        elif subject:
            subject_counts[subject][0] += correct
            subject_counts[subject][1] += total
        else:
            unclassified += 1
        if subject and topic:
            topic_counts[(subject, topic)][0] += correct
            topic_counts[(subject, topic)][1] += total
        for label, c, n in r.get("levels") or []:
            m = metric((topic or r["title"]) + " · " + label, c, n)
            if m and m["gap"] > 0:
                m.update(kind="Level kesulitan", action="Latih soal level ini, review kesalahan, lalu ulangi CBT.")
                gaps.append(m)

    subjects = [metric(name, *counts) for name, counts in subject_counts.items()]
    subjects.sort(key=lambda m: (m["score"], m["name"]))
    topics = [metric(subject + " · " + topic, *counts) for (subject, topic), counts in topic_counts.items()]
    topics.sort(key=lambda m: (m["score"], m["name"]))
    for m in topics:
        if m["gap"] > 0:
            gaps.append(dict(m, kind="Bab", action="Review materi bab ini, kerjakan 10–20 soal, lalu ulangi CBT."))
    for m in subjects:
        if m["gap"] > 0:
            gaps.append(dict(m, kind="Mata pelajaran", action="Kerjakan diagnostik per bab untuk menemukan konsep yang perlu diperbaiki."))
    gaps.sort(key=lambda m: (-m["gap"], {"Level kesulitan": 0, "Bab": 1, "Mata pelajaran": 2}[m["kind"]], m["name"]))
    met = sum(m["gap"] == 0 for m in subjects)
    return {"subjects": subjects, "gaps": gaps, "topics": topics, "trend": trend,
            "met": met, "assessed": len(subjects),
            "progress": round(100 * met / len(subjects)) if subjects else None,
            "unclassified": unclassified, "goal": GOALS.get(child_slug, ""), "target": TARGET}

def fetch_dashboard(cur, child_slug):
    from cbt_subjects import ensure_subject_table
    from cbt_difficulty import ensure_table
    ensure_subject_table(cur)
    ensure_table(cur)
    cur.execute("""
        WITH latest AS (
            SELECT DISTINCT ON (quiz_title, subject) id, quiz_title, subject,
                correct_count, total_questions
            FROM learning_results WHERE child_slug=%s
            ORDER BY quiz_title, subject, submitted_at DESC NULLS LAST, id DESC
        )
        SELECT l.quiz_title,l.subject,l.correct_count,l.total_questions,
            COALESCE((SELECT json_agg(json_build_array(s.subject,s.correct_count,s.total_questions))
                FROM cbt_subject_scores s WHERE s.result_id=l.id), '[]'::json),
            COALESCE((SELECT json_agg(json_build_array(d.difficulty,d.correct_count,d.total_questions))
                FROM cbt_difficulty_scores d WHERE d.result_id=l.id), '[]'::json)
        FROM latest l
    """, (child_slug,))
    rows = [dict(zip(("title","subject","correct","total","subjects","levels"), row)) for row in cur.fetchall()]
    cur.execute("""
        SELECT quiz_title, score, submitted_at FROM learning_results
        WHERE child_slug=%s AND score BETWEEN 0 AND 100
        ORDER BY submitted_at DESC NULLS LAST, id DESC LIMIT 8
    """, (child_slug,))
    trend = [{"title": title, "score": float(score), "date": date} for title, score, date in reversed(cur.fetchall())]
    return build_dashboard(rows, trend, child_slug)
