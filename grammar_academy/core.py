"""Immutable curriculum and server-side scoring. No database or Flask dependencies."""
import json
import io
import re
import zipfile
from collections import Counter

LEVELS = {"A1": ("Beginner", 34), "A2": ("Elementary", 32),
          "B1": ("Intermediate", 39), "B2": ("Upper Intermediate", 37),
          "C1": ("Advanced", 30), "C2": ("Proficiency", 20)}
TOTAL = sum(n for _, n in LEVELS.values())
PLANS = {
    "monthly": {"label":"Bulanan","amount":10000,"price":"Rp10.000","period":"bulan","interval":"1 month"},
    "annual": {"label":"Tahunan","amount":100000,"price":"Rp100.000","period":"tahun","interval":"1 year"},
}
PASS = 80
MASTERY = 90

def chapter_for(chapters, number):
    return next((c for c in chapters if int(c["id"]) == number), None)

def parse_zip(content):
    """Import only JSON literals from the original volumes. Never run HTML or JavaScript."""
    if len(content) > 2_000_000:
        raise ValueError("ZIP melebihi 2 MB.")
    try:
        archive=zipfile.ZipFile(io.BytesIO(content))
        with archive:
            entries=archive.infolist()
            if len(entries)>20 or sum(f.file_size for f in entries)>3_000_000:
                raise ValueError("Ukuran isi ZIP melebihi batas.")
            found={}
            for f in entries:
                match=re.fullmatch(r"English_Grammar_Mastery_Academy_Vol_0[1-6]_(A1|A2|B1|B2|C1|C2)_\d+_Bab_\d+_Soal\.html",f.filename)
                if not match:
                    continue
                level=match.group(1)
                if level in found:
                    raise ValueError("Level ganda dalam ZIP.")
                raw=archive.read(f).decode("utf-8")
                data=re.search(r"const chapters=(.*?);\n",raw,re.S)
                if not data:
                    raise ValueError(f"Materi {level} tidak ditemukan.")
                chapters=json.loads(data.group(1))
                validate_level(level,chapters)
                found[level]=chapters
            if set(found)!=set(LEVELS):
                raise ValueError("ZIP harus berisi enam volume A1–C2 yang lengkap.")
            return found
    except (zipfile.BadZipFile, UnicodeError, json.JSONDecodeError, RuntimeError, KeyError, TypeError, AttributeError, IndexError) as err:
        raise ValueError("Format ZIP Academy tidak valid.") from err

def validate_level(level,chapters):
    def string(v):
        return isinstance(v,str) and 0<len(v)<=8000
    if not isinstance(chapters,list) or len(chapters)!=LEVELS[level][1]:
        raise ValueError(f"Jumlah bab {level} tidak sesuai.")
    for idx,c in enumerate(chapters,1):
        if not isinstance(c,dict) or type(c.get("id")) is not int or c["id"]!=idx:
            raise ValueError(f"Nomor bab {level} tidak sesuai.")
        if not all(string(c.get(k)) for k in ("title","indo","formula","note","mistake")) or not isinstance(c.get("examples"),list) or not c["examples"] or not all(string(x) for x in c["examples"]):
            raise ValueError(f"Materi bab {level} {idx} tidak lengkap.")
        qs=c.get("questions")
        if not isinstance(qs,list) or len(qs)!=10:
            raise ValueError(f"CBT {level} {idx} harus 10 soal.")
        for q in qs:
            if not isinstance(q,dict) or not string(q.get("prompt")) or not isinstance(q.get("options"),list) or len(q["options"])!=4 or not all(string(x) for x in q["options"]) or len(set(q["options"]))!=4 or q.get("correct") not in q["options"]:
                raise ValueError(f"Pilihan CBT {level} {idx} tidak valid.")
            if q.get("difficulty") not in ("Mudah","Sedang","Sulit"):
                raise ValueError("Tingkat kesulitan tidak valid.")
            if "explanation" in q and not string(q["explanation"]):
                raise ValueError("Pembahasan tidak valid.")
        if Counter(q["difficulty"] for q in qs)!=Counter({"Mudah":2,"Sedang":4,"Sulit":4}):
            raise ValueError(f"Komposisi soal {level} {idx} tidak sesuai.")

def grade(chapter, indices, answers):
    """Canonical option indices, never browser-supplied grades."""
    if (not isinstance(answers, list) or len(answers) != len(indices)
        or not indices or len(set(indices)) != len(indices)):
        raise ValueError("Jumlah jawaban tidak sesuai.")
    result = []
    for i, chosen in zip(indices, answers):
        q = chapter["questions"][i]
        if chosen is not None and (type(chosen) is not int or not 0 <= chosen < len(q["options"])):
            raise ValueError("Semua soal harus dijawab dengan pilihan yang valid.")
        correct = chosen is not None and q["options"][chosen] == q["correct"]
        result.append({"index": i, "chosen": q["options"][chosen] if chosen is not None else "Tidak dijawab",
                       "correct": q["correct"], "ok": correct,
                       "prompt": q["prompt"], "difficulty": q["difficulty"],
                       "explanation": q.get("explanation") or chapter["note"]})
    count = sum(r["ok"] for r in result)
    return {"score": round(100 * count / len(result), 2), "correct_count": count,
            "total": len(result), "wrong": [r["index"] for r in result if not r["ok"]],
            "feedback": result}

def learning_progress(last, wrong, total):
    """Current chapter practice score, not a new full-exam grade."""
    score = round(100 * (total - len(wrong)) / total)
    improved = score > last
    return {"score": score, "improved": improved,
            "completed": improved and not wrong}


def progress_summary(rows):
    """Input rows (level, chapter, best_score, last_score, wrong_indices)."""
    result = {level: {"title": name, "total": total, "attempted": 0,
                      "passed": 0, "mastered": 0, "remedial_completed": 0} for level, (name, total) in LEVELS.items()}
    for level, _, best, last, wrong in rows:
        if level in result:
            item = result[level]
            item["attempted"] += 1
            item["passed"] += best >= PASS
            item["mastered"] += best >= MASTERY
            item["remedial_completed"] += last < 100 and not wrong
    return result
