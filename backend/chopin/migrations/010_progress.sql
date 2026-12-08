CREATE TABLE progress_personal_history(
 id INTEGER PRIMARY KEY,
 piece_id TEXT NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
 changed TEXT NOT NULL,
 before TEXT NOT NULL,
 after TEXT NOT NULL
);
CREATE INDEX progress_history_piece ON progress_personal_history(piece_id,id);
CREATE TRIGGER progress_personal_edit AFTER UPDATE OF mastery,intent,liking,forgotten,notes,practice_status ON pieces
 WHEN EXISTS(SELECT 1 FROM settings WHERE key='repertoire_seed_v2')
 AND (OLD.mastery IS NOT NEW.mastery OR OLD.intent IS NOT NEW.intent OR OLD.liking IS NOT NEW.liking
 OR OLD.forgotten IS NOT NEW.forgotten OR OLD.notes IS NOT NEW.notes OR OLD.practice_status IS NOT NEW.practice_status)
 BEGIN
 INSERT INTO progress_personal_history(piece_id,changed,before,after) VALUES(
 NEW.id,strftime('%Y-%m-%dT%H:%M:%fZ','now'),
 json_object('mastery',OLD.mastery,'intent',OLD.intent,'liking',OLD.liking,'forgotten',OLD.forgotten,'notes',OLD.notes,'practice_status',OLD.practice_status),
 json_object('mastery',NEW.mastery,'intent',NEW.intent,'liking',NEW.liking,'forgotten',NEW.forgotten,'notes',NEW.notes,'practice_status',NEW.practice_status));
 END;
CREATE TABLE progress_manual_practice(
 id TEXT PRIMARY KEY, piece_id TEXT REFERENCES pieces(id) ON DELETE SET NULL,
 started TEXT NOT NULL, seconds INTEGER NOT NULL CHECK(seconds BETWEEN 1 AND 86400),
 kind TEXT NOT NULL, notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE progress_problem_decisions(
 id INTEGER PRIMARY KEY, problem_id TEXT NOT NULL, piece_id TEXT NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
 changed TEXT NOT NULL, state TEXT NOT NULL, first_measure INTEGER, last_measure INTEGER, notes TEXT NOT NULL
);
CREATE INDEX progress_problem_decision_id ON progress_problem_decisions(problem_id,id);
CREATE TABLE progress_passage_groups(
 id TEXT PRIMARY KEY, piece_id TEXT NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
 title TEXT NOT NULL, first_measure INTEGER NOT NULL, last_measure INTEGER NOT NULL,
 members TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE progress_practice_context(
 session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
 started REAL NOT NULL, ended REAL,
 piece_id TEXT NOT NULL REFERENCES pieces(id), problem_id TEXT NOT NULL,
 first_measure INTEGER NOT NULL, last_measure INTEGER NOT NULL, tempo REAL,
 PRIMARY KEY(session_id,started)
);
ALTER TABLE practice_objectives ADD COLUMN details TEXT NOT NULL DEFAULT '{}';
CREATE TABLE progress_objective_links(
 objective_id TEXT NOT NULL REFERENCES practice_objectives(id) ON DELETE CASCADE,
 piece_id TEXT NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
 PRIMARY KEY(objective_id,piece_id)
);
CREATE TABLE progress_objective_history(
 id INTEGER PRIMARY KEY, objective_id TEXT NOT NULL REFERENCES practice_objectives(id) ON DELETE CASCADE,
 changed TEXT NOT NULL, state TEXT NOT NULL, details TEXT NOT NULL
);
CREATE TABLE progress_time_cache(
 session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
 signature TEXT NOT NULL, evidence TEXT NOT NULL
);
CREATE INDEX progress_segments_piece ON segments(piece_id,session_id);
CREATE INDEX progress_analysis_segment ON analyses(segment_id,created DESC,id DESC);
CREATE TABLE progress_self_recall(
 id TEXT PRIMARY KEY, piece_id TEXT NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
 tested TEXT NOT NULL, first_measure INTEGER, last_measure INTEGER, hand TEXT NOT NULL,
 scope TEXT NOT NULL, result TEXT NOT NULL, notes TEXT NOT NULL
);
PRAGMA user_version=10;
