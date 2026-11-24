CREATE TABLE library_benchmarks (
    piece_id TEXT PRIMARY KEY REFERENCES pieces(id) ON DELETE CASCADE,
    analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE
);

PRAGMA user_version=8;
