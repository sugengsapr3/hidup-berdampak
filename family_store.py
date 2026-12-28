"""Isolated PostgreSQL persistence for family accounts. No legacy DB access."""
import os
import uuid
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row


class FamilyConfigurationError(RuntimeError):
    pass


def preview_enabled():
    return (
        os.environ.get("FAMILY_MEMBERSHIP_ENABLED") == "1"
        and os.environ.get("VERCEL_ENV", "").lower() != "production"
    )


def _target(dsn):
    info = conninfo_to_dict(dsn)
    # Neon direct and pooled URLs may refer to the same DB.
    host = (info.get("host") or "").lower().replace("-pooler.", ".")
    port = str(info.get("port") or "5432")
    dbname = info.get("dbname") or info.get("user")
    if not host or not dbname or "," in host:
        raise FamilyConfigurationError("Use an explicit dedicated database host and name.")
    return host, port, dbname


def database_url():
    if not preview_enabled() or os.environ.get("FAMILY_QAS_DB_CONFIRMED") != "1":
        raise FamilyConfigurationError("Family preview is not enabled or DB isolation not confirmed.")
    dsn = os.environ.get("FAMILY_DATABASE_URL", "").strip()
    if not dsn:
        raise FamilyConfigurationError("Dedicated family QAS database is required.")
    try:
        target = _target(dsn)
        legacy = os.environ.get("DATABASE_URL", "").strip()
        if legacy and (legacy == dsn or _target(legacy) == target):
            raise FamilyConfigurationError("Family DB must not be the legacy DB.")
    except psycopg.Error as exc:
        raise FamilyConfigurationError("Invalid database configuration.") from exc
    return dsn


def _conn():
    return psycopg.connect(database_url(), row_factory=dict_row, connect_timeout=5)


def initialize():
    """Explicit operator action only; never called by a web request."""
    sql = (Path(__file__).resolve().parent / "migrations" / "001_family_membership.sql").read_text(encoding="utf-8")
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(sql)


def get_family(subject):
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, parent_name, owner_email, consent_at FROM hb_families WHERE owner_google_sub = %s",
            (subject,),
        )
        return cur.fetchone()


def register_family(subject, email, parent_name, consent_version):
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO hb_families (id, owner_google_sub, owner_email, parent_name, consent_version)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (owner_google_sub) DO NOTHING""",
            (uuid.uuid4(), subject, email, parent_name, consent_version),
        )


def list_students(subject):
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT s.id, s.display_name, s.grade_code FROM hb_family_students s
               JOIN hb_families f ON f.id = s.family_id
               WHERE f.owner_google_sub = %s ORDER BY s.created_at, s.id""",
            (subject,),
        )
        return cur.fetchall()


def add_student(subject, name, grade):
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO hb_family_students (id, family_id, display_name, grade_code)
               SELECT %s, f.id, %s, %s FROM hb_families f WHERE f.owner_google_sub = %s
               RETURNING id""",
            (uuid.uuid4(), name, grade, subject),
        )
        return cur.fetchone() is not None


def update_student(subject, student_id, name, grade):
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE hb_family_students s SET display_name = %s, grade_code = %s
               FROM hb_families f WHERE s.family_id = f.id AND f.owner_google_sub = %s AND s.id = %s
               RETURNING s.id""",
            (name, grade, subject, student_id),
        )
        return cur.fetchone() is not None


def delete_student(subject, student_id):
    with _conn() as conn, conn.cursor() as cur:
        cur.execute(
            """DELETE FROM hb_family_students s USING hb_families f
               WHERE s.family_id = f.id AND f.owner_google_sub = %s AND s.id = %s
               RETURNING s.id""",
            (subject, student_id),
        )
        return cur.fetchone() is not None


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["init-qas"]:
        raise SystemExit("Usage: python -m family_store init-qas")
    initialize()
    print("Family QAS schema checked.")
