CREATE TABLE IF NOT EXISTS reports (
    report_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id TEXT NOT NULL CHECK (project_id IN ('ALPHA', 'BETA', 'GAMMA')),
    sprint_id INTEGER NOT NULL CHECK (sprint_id > 0),
    period_start DATE NOT NULL,
    period_end DATE NOT NULL CHECK (period_end >= period_start),
    content TEXT NOT NULL CHECK (length(btrim(content)) > 0),
    sources JSONB NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(sources) = 'array'),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'awaiting_review', 'approved', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Extend the draft table in place so existing reports keep their IDs and contents.
ALTER TABLE reports
    ADD COLUMN IF NOT EXISTS evidence JSONB NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(evidence) = 'array'),
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;

UPDATE reports SET updated_at = created_at WHERE updated_at IS NULL;

ALTER TABLE reports
    ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP,
    ALTER COLUMN updated_at SET NOT NULL;

-- Generated drafts retain which data sources were unavailable during the run.
ALTER TABLE reports
    ADD COLUMN IF NOT EXISTS generation_run_id UUID,
    ADD COLUMN IF NOT EXISTS missing_sources JSONB NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(missing_sources) = 'array');

ALTER TABLE reports
    ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS report_versions (
    report_id UUID NOT NULL REFERENCES reports(report_id),
    version INTEGER NOT NULL CHECK (version > 0),
    content TEXT NOT NULL,
    sources JSONB NOT NULL,
    evidence JSONB NOT NULL,
    missing_sources JSONB NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'awaiting_review', 'approved', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (report_id, version)
);

INSERT INTO report_versions (report_id, version, content, sources, evidence, missing_sources, status, created_at)
SELECT report_id, version, content, sources, evidence, missing_sources, status, created_at
FROM reports
ON CONFLICT (report_id, version) DO NOTHING;

CREATE TABLE IF NOT EXISTS report_events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id UUID NOT NULL,
    version INTEGER NOT NULL,
    action TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    reason TEXT,
    FOREIGN KEY (report_id, version) REFERENCES report_versions (report_id, version)
);

ALTER TABLE report_events DROP CONSTRAINT IF EXISTS report_events_action_check;
ALTER TABLE report_events ADD CONSTRAINT report_events_action_check
    CHECK (action IN ('created', 'revised', 'submitted', 'approved', 'rejected', 'sent', 'deleted'));

CREATE UNIQUE INDEX IF NOT EXISTS report_send_once
ON report_events (report_id, version) WHERE action = 'sent';

CREATE INDEX IF NOT EXISTS report_events_history
ON report_events (report_id, occurred_at, event_id);
