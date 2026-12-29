"""Repair only the 19 verified original Dzaky SAT Math packages.

The SHA-256 allowlist was generated from the original 19-package archive.
Never execute or interpret arbitrary uploaded JavaScript. Extract the JSON
question data only after an exact fingerprint matches.
"""
import hashlib
import json

KNOWN = {
    '1cb7bdaf7c564048581b3eafd98bce635f788e1a439fa7c170d40e550b54f0bf': 'sat-01-linear-equations-one-variable-mastery-20261229',
    'd1bbbaf2f8c0a7c4125cbd5ddc5b620de9153565dbe1c0c0442734591235b179': 'sat-02-linear-equations-in-two-variables-mastery-20261229',
    '0119dddda5a8f7381daf06cc683944ba5389220d7eb2cc2310a8acb7d7eb3f30': 'sat-03-linear-functions-mastery-20261229',
    'e581f90eb1dd457a4736fa1fc362f8f79234c28a7be5a6dadcb5458e114324a5': 'sat-04-systems-of-two-linear-equations-mastery-20261229',
    '78bbd14b628cea220d4a95fe63711797227e286b272888677825baa1394bbd0f': 'sat-05-linear-inequalities-mastery-20261229',
    'a25486d74a508323fb5a5950767685ff9f201d7611633570426ddb0c67e4513c': 'sat-06-equivalent-expressions-mastery-20261229',
    '02e6cf7b7c3eb8ab8c01a8bb52584a1123d665ab896985f1f52872b31c2b0a6b': 'sat-07-nonlinear-equations-and-systems-mastery-20261229',
    '3c4a9d8558bf4c3eac157b6542f9efac70cc5b15f87e1f62033343a3ec5e7db6': 'sat-08-nonlinear-functions-mastery-20261229',
    '14085625ea8642187610a8bfdb05166807adc49e7993e2986b7deb9d2004c185': 'sat-09-ratios-rates-proportions-and-units-mastery-20261229',
    '89bccd46c29be1b73321ba6f5229b0246f22216454de3e475ecf2495975c26c4': 'sat-10-percentages-mastery-20261229',
    '87ce3b68599c816d424d9a68ba6debcdc6a7968ce64dae3482e91d79e640c51f': 'sat-11-one-variable-data-center-and-spread-mastery-20261229',
    'd5717170ddcb4f4da3e71173dc79939dfba46e3a7f529f88075fd19c976828e7': 'sat-12-two-variable-data-models-and-scatterplots-mastery-20261229',
    'b2b3937b4b5dcbd8a70a2cc1b0ad4dd095dcf3dd296a67a0c08a14a6ec0666bc': 'sat-13-probability-and-conditional-probability-mastery-20261229',
    '5a177c1e3217abca02d638642c2da67eb8bcc3efe2bd8a0854f424bb8cc994d7': 'sat-14-statistical-inference-and-margin-of-error-mastery-20261229',
    '3cc81e501fc2cb01d1d3eb30e12ae0209d45787f2030d7f0054c67bf0928a5e7': 'sat-15-statistical-claims-and-experiments-mastery-20261229',
    'b9f334b878e9735ef5bb62ea6cb57b41b6817e234f45f452ed548808cd1bbd92': 'sat-16-area-and-volume-mastery-20261229',
    '997a3b5108ac7780e2a08c8451a92de0366daa067787771eb2d4dde002d2d3d6': 'sat-17-lines-angles-and-triangles-mastery-20261229',
    'd847400b8545dec7a7c64fac7a0347d5932e25868153da585e3549ea07558d28': 'sat-18-right-triangles-and-trigonometry-mastery-20261229',
    '9fabf32d03a2abda2c54642d844628d2232d69fd144d23284fb57c9a87faae0d': 'sat-19-circles-mastery-20261229',
}

QUESTIONS = '<script id="hb-cbt-questions" type="application/json">'
MANIFEST = '<script id="hb-cbt-manifest" type="application/json">'
OLD_LOAD = """try{const old=JSON.parse(localStorage.getItem(KEY));if(old?.attempt_id&&old.levels?.length===5&&old.levels.every(v=>v.answers?.length===40&&v.flags?.length===40&&['new','active','finished'].includes(v.phase)))state=old}catch(e){storeOK=false}"""
OLD_SAVE = """function save(){try{localStorage.setItem(KEY,JSON.stringify(state))}catch(e){storeOK=false}}"""
OLD_BOOT = "\nhome();\n</script>"

# The iframe intentionally has an opaque origin and cannot use localStorage.
# A narrow parent bridge stores this one exam's state on the same browser.
NEW_LOAD = """const embedded=window.parent!==window;
function validState(old){return old&&typeof old.attempt_id==='string'&&Array.isArray(old.levels)&&old.levels.length===5&&old.levels.every(v=>v&&Array.isArray(v.answers)&&v.answers.length===40&&v.answers.every(a=>a===null||Number.isInteger(a)&&a>=0&&a<4)&&Array.isArray(v.flags)&&v.flags.length===40&&v.flags.every(f=>typeof f==='boolean')&&['new','active','finished'].includes(v.phase)&&Number.isInteger(v.cur)&&v.cur>=0&&v.cur<40&&Array.isArray(v.remHistory));}
function restore(raw){if(!raw)return;try{const old=JSON.parse(raw);if(validState(old))state=old;else storeOK=false}catch(e){storeOK=false}}
if(!embedded){try{restore(localStorage.getItem(KEY))}catch(e){storeOK=false}}"""
NEW_SAVE = """function save(){try{const raw=JSON.stringify(state);if(embedded)window.parent.postMessage({type:'hb-sat-state-save-v1',state:raw},ORIGIN);else localStorage.setItem(KEY,raw)}catch(e){storeOK=false}}"""
NEW_BOOT = """
if(!embedded){home()}else{
 let ready=false;
 $('home-sync').textContent='Loading your saved LearningHub progress…';
 $('reset-all').disabled=true;
 $('report-all').disabled=true;
 const timeout=setTimeout(()=>{if(!ready)$('home-sync').textContent='LearningHub progress could not be loaded. Reopen this CBT from LearningHub before starting.'},8000);
 window.addEventListener('message',e=>{
  if(e.source!==window.parent||e.origin!==ORIGIN||!e.data)return;
  if(e.data.type==='hb-sat-state-load-v1'&&!ready){
   if(!e.data.ok){$('home-sync').textContent='Browser storage is unavailable. Enable storage and reopen this CBT to avoid losing your progress.';return}
   ready=true;clearTimeout(timeout);restore(e.data.state);$('reset-all').disabled=false;home();
  }else if(e.data.type==='hb-sat-state-saved-v1'&&!e.data.ok){
   storeOK=false;$('home-sync').textContent='Progress could not be saved. Do not close this test before completing the result.';
   $('report-sync').textContent=$('home-sync').textContent;
  }
 });
 window.parent.postMessage({type:'hb-sat-state-load-v1'},ORIGIN);
}
</script>"""

DIFFICULTY = {"Easy": "Mudah", "Medium": "Sedang", "Hard": "Sulit"}


def upgrade_sat(html, child_slug):
    """Return (patched HTML, manifest) only for an exact original Dzaky file."""
    if child_slug != "dzaky" or not isinstance(html, str):
        return None
    version = KNOWN.get(hashlib.sha256(html.encode("utf-8")).hexdigest())
    if not version or MANIFEST in html:
        return None
    if any(html.count(needle) != 1 for needle in (QUESTIONS, OLD_LOAD, OLD_SAVE, OLD_BOOT)):
        return None
    try:
        data = json.loads(html.split(QUESTIONS, 1)[1].split("</script>", 1)[0])
        questions = data["questions"]
        if data["slug"] != child_slug or data["version"] != version or len(questions) != 200:
            return None
        keys, difficulties = [], []
        for i, q in enumerate(questions):
            answer = q["answer"]
            if (type(answer) is not int or not 0 <= answer < 4
                    or len(q["options"]) != 4 or q["level"] != i // 40 + 1):
                return None
            keys.append("ABCD"[answer])
            difficulties.append(DIFFICULTY[q["difficulty"]])
        if len({q["id"] for q in questions}) != 200:
            return None
    except (KeyError, ValueError, TypeError, AttributeError, IndexError):
        return None
    # The additional DB-only sat_bridge metadata enables the scoped parent bridge.
    manifest = {"answer_keys": keys, "subject": "Matematika - SAT Math",
                "question_subjects": ["Matematika"] * 200,
                "question_levels": difficulties, "sat_bridge": True}
    embedded_manifest = {k: v for k, v in manifest.items() if k != "sat_bridge"}
    patched = html.replace(QUESTIONS, MANIFEST + json.dumps(embedded_manifest, separators=(",", ":")) + "</script>\n" + QUESTIONS, 1)
    patched = patched.replace(OLD_LOAD, NEW_LOAD, 1).replace(OLD_SAVE, NEW_SAVE, 1).replace(OLD_BOOT, NEW_BOOT, 1)
    return patched, manifest


def repair_known_sat_packages(cur):
    """Idempotent in-place migration. Keeps all exam IDs and existing results."""
    cur.execute("""
        SELECT id, html_content FROM cbt_html_packages
        WHERE child_slug = 'dzaky' AND answer_keys IS NULL
          AND encode(sha256(convert_to(html_content, 'UTF8')), 'hex') = ANY(%s)
        FOR UPDATE
    """, (list(KNOWN),))
    repaired = 0
    for exam_id, html in cur.fetchall():
        converted = upgrade_sat(html, "dzaky")
        if converted is None:
            continue
        patched, manifest = converted
        cur.execute("""
            UPDATE cbt_html_packages SET html_content=%s, answer_keys=%s
            WHERE id=%s AND child_slug='dzaky' AND answer_keys IS NULL
        """, (patched, json.dumps(manifest), exam_id))
        repaired += cur.rowcount
    return repaired
