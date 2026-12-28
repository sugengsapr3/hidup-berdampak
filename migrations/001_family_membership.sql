-- Family Membership V1 Phase 02. Run ONLY against the dedicated QAS database.
-- No alteration or migration of the existing children, users or learning_results tables.
CREATE TABLE IF NOT EXISTS hb_families (
    id UUID PRIMARY KEY,
    owner_google_sub TEXT NOT NULL UNIQUE,
    owner_email TEXT NOT NULL,
    parent_name TEXT NOT NULL CHECK (char_length(parent_name) BETWEEN 2 AND 80),
    consent_version TEXT NOT NULL,
    consent_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hb_family_students (
    id UUID PRIMARY KEY,
    family_id UUID NOT NULL REFERENCES hb_families(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 60),
    grade_code TEXT NOT NULL CHECK (grade_code IN (
        'PAUD', 'TK', 'SD1', 'SD2', 'SD3', 'SD4', 'SD5', 'SD6',
        'SMP7', 'SMP8', 'SMP9', 'SMA10', 'SMA11', 'SMA12', 'OTHER'
    )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, family_id)
);

CREATE INDEX IF NOT EXISTS hb_family_students_family_idx
    ON hb_family_students (family_id, created_at, id);

CREATE TABLE IF NOT EXISTS hb_family_schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO hb_family_schema_version (version) VALUES (1)
ON CONFLICT (version) DO NOTHING;
