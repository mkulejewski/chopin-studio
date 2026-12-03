"""Select the active MusicXML copy without altering historical references."""

RANKED_MUSICXML = """
 SELECT s.id,s.piece_id,ROW_NUMBER() OVER (
  PARTITION BY s.piece_id ORDER BY
   (s.quality='verified') DESC,
   (a.active IS 1) DESC,
   COALESCE(s.edition=v.edition,0) DESC,
   (s.edition=p.preferred_edition) DESC,
   s.created DESC,s.id
 ) AS priority
 FROM symbolic_scores s
 JOIN pieces p ON p.id=s.piece_id
 LEFT JOIN volumes v ON v.id=p.volume_id
 LEFT JOIN studio_approvals a ON a.reference_id=s.id
 WHERE lower(s.filename) LIKE '%.musicxml'
   AND s.quality IN ('verified','provisional')
   AND (a.active IS NULL OR a.active=1)
"""

PREFERRED_PRACTICE_SCORES = f"""
 SELECT s.* FROM practice_scores s
 WHERE lower(s.filename) NOT LIKE '%.musicxml'
 OR s.id IN (SELECT id FROM ({RANKED_MUSICXML}) WHERE priority=1)
"""


def practice_references(store, piece_id=None):
    if piece_id is None:
        return store.query(PREFERRED_PRACTICE_SCORES)
    return store.query(
        f"SELECT * FROM ({PREFERRED_PRACTICE_SCORES}) WHERE piece_id=?", (piece_id,)
    )
