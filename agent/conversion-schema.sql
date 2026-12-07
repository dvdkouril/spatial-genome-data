-- The conversion job's own database: which datasets/<folder> notebooks have
-- been run and uploaded. A folder is converted again only when its notebook
-- changes (a new git hash); a failed one also after a week, unless it was too
-- large to upload (note "too large ...").
CREATE TABLE IF NOT EXISTS conversions (
  folder       TEXT NOT NULL,                  -- datasets/<folder> in the repository
  notebook     TEXT NOT NULL,                  -- git hash of the notebook.py that was run
  status       TEXT NOT NULL CHECK (status IN ('converted', 'failed')),
  structures   INTEGER,                        -- Arrow files uploaded
  bytes        INTEGER,                        -- their total size
  converted_at TEXT NOT NULL,                  -- YYYY-MM-DD
  note         TEXT,                           -- why it failed, or how long it took
  manifest_url TEXT,                           -- the uploaded manifest.json (converted only)
  PRIMARY KEY (folder, notebook)
);
