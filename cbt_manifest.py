"""Parse validated CBT upload metadata without changing legacy migrations."""
import json
from cbt_subjects import ALLOWED_QUESTION_SUBJECTS
from cbt_difficulty import LEVELS

def parse_manifest(html):
    # Manifest is an exact marker emitted by the standard ChatGPT CBT template.
    marker = '<script id="hb-cbt-manifest" type="application/json">'
    if marker not in html or '</script>' not in html.split(marker, 1)[1]:
        return None
    raw = html.split(marker, 1)[1].split('</script>', 1)[0]
    try:
        value = json.loads(raw)
        keys = value.get("answer_keys")
        if not isinstance(keys, list) or not (1 <= len(keys) <= 200):
            return None
        if any(key not in ("A", "B", "C", "D", "E") for key in keys):
            return None
        manifest = {"answer_keys": keys, "subject": str(value.get("subject", "CBT"))[:100]}
        for field, allowed in (("question_subjects", ALLOWED_QUESTION_SUBJECTS),
                               ("question_levels", LEVELS)):
            labels = value.get(field)
            if (isinstance(labels, list) and len(labels) == len(keys)
                    and all(isinstance(label, str) and label in allowed for label in labels)):
                manifest[field] = labels
        return manifest
    except (ValueError, TypeError, AttributeError):
        return None

