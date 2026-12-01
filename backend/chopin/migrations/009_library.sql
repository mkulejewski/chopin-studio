ALTER TABLE pieces ADD COLUMN collection TEXT NOT NULL DEFAULT '';
ALTER TABLE pieces ADD COLUMN parent_id TEXT REFERENCES pieces(id);
CREATE INDEX piece_parent ON pieces(parent_id);
CREATE TABLE studio_reviews(
 job_id TEXT PRIMARY KEY, piece_id TEXT NOT NULL REFERENCES pieces(id),
 head TEXT NOT NULL, version INTEGER NOT NULL, state TEXT NOT NULL
);
CREATE TABLE studio_revisions(
 id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES studio_reviews(job_id),
 parent TEXT REFERENCES studio_revisions(id), created TEXT NOT NULL,
 reason TEXT NOT NULL, sha256 TEXT NOT NULL, xml BLOB NOT NULL
);
CREATE INDEX studio_revision_job ON studio_revisions(job_id);
CREATE TABLE studio_approvals(
 reference_id TEXT PRIMARY KEY REFERENCES symbolic_scores(id), job_id TEXT NOT NULL,
 revision TEXT NOT NULL REFERENCES studio_revisions(id), volume_id TEXT NOT NULL REFERENCES volumes(id),
 pdf_sha256 TEXT NOT NULL, source_file TEXT NOT NULL, first_page INTEGER NOT NULL, last_page INTEGER NOT NULL,
 approved TEXT NOT NULL, reviewer TEXT NOT NULL, evidence TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
);
CREATE VIEW practice_scores AS SELECT s.* FROM symbolic_scores s
 WHERE NOT EXISTS(SELECT 1 FROM studio_approvals a WHERE a.reference_id=s.id AND a.active=0)
 AND (EXISTS(SELECT 1 FROM studio_approvals a WHERE a.reference_id=s.id AND a.active=1)
 OR NOT EXISTS(SELECT 1 FROM studio_approvals a JOIN symbolic_scores newer ON newer.id=a.reference_id
 WHERE newer.piece_id=s.piece_id AND newer.edition=s.edition AND a.active=1));
CREATE TRIGGER studio_volume_changed AFTER UPDATE OF filename,edition ON volumes
 WHEN OLD.filename IS NOT NEW.filename OR OLD.edition IS NOT NEW.edition
 BEGIN UPDATE studio_approvals SET active=0 WHERE volume_id=NEW.id; END;
CREATE TRIGGER studio_piece_changed AFTER UPDATE OF volume_id,start_page,end_page ON pieces
 WHEN OLD.volume_id IS NOT NEW.volume_id OR OLD.start_page IS NOT NEW.start_page OR OLD.end_page IS NOT NEW.end_page
 BEGIN UPDATE studio_approvals SET active=0 WHERE reference_id IN
 (SELECT id FROM symbolic_scores WHERE piece_id=NEW.id); END;
PRAGMA user_version=9;
