"""Expiring CBT session markers: a started session is not a submitted result."""
LIVE_MINUTES = 5
LEGACY_KEY = "legacy:trensains"

def ensure_live_table(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cbt_live_sessions (
            child_slug TEXT NOT NULL,
            package_key TEXT NOT NULL,
            session_id UUID NOT NULL,
            last_seen TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            finished BOOLEAN NOT NULL DEFAULT FALSE,
            PRIMARY KEY(child_slug, package_key)
        )
    """)

def touch_session(cur, child, key, session_id, action):
    ensure_live_table(cur)
    if action == "start":
        cur.execute("""
            INSERT INTO cbt_live_sessions (child_slug, package_key, session_id)
            VALUES (%s,%s,%s)
            ON CONFLICT (child_slug, package_key) DO UPDATE
              SET session_id=EXCLUDED.session_id,last_seen=NOW(),finished=FALSE
              WHERE cbt_live_sessions.session_id <> EXCLUDED.session_id
                 OR NOT cbt_live_sessions.finished
        """, (child,key,session_id))
    elif action == "heartbeat":
        cur.execute("""
            UPDATE cbt_live_sessions SET last_seen=NOW()
            WHERE child_slug=%s AND package_key=%s AND session_id=%s AND NOT finished
        """, (child,key,session_id))
    else:
        raise ValueError("Invalid session action")
    return cur.rowcount > 0

def finish_session(cur, child, key, session_id):
    ensure_live_table(cur)
    cur.execute("""
        UPDATE cbt_live_sessions SET finished=TRUE
        WHERE child_slug=%s AND package_key=%s AND session_id=%s
    """, (child,key,session_id))

def overlay_live(packages, legacy, active_keys):
    for p in [*packages, *legacy]:
        key = str(p["id"]) if "id" in p else LEGACY_KEY if p.get("key") == "trensains" else None
        if key in active_keys:
            previous = p.get("progress", {})
            p["progress"] = {**previous,"kind":"in_progress","label":"Sedang dikerjakan"}

def fetch_live(cur, slug, packages, legacy):
    ensure_live_table(cur)
    cur.execute("""
        SELECT package_key FROM cbt_live_sessions
        WHERE child_slug=%s AND NOT finished
          AND last_seen > NOW() - (%s * INTERVAL '1 minute')
    """, (slug,LIVE_MINUTES))
    overlay_live(packages,legacy,{row[0] for row in cur.fetchall()})
