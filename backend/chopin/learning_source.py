"""Edition and pitch reference eligibility shared by the score workflows."""

import hashlib


def reviewed_reference(bundle):
    return bundle.get("reference_status") in ("model-reviewed", "human-reviewed")


class LearningSource:
    def __init__(self, store):
        self.store = store
        self.pdf_cache = None
        self.reference_cache = None

    def automatic_ready(self, bundle):
        return reviewed_reference(bundle)

    def status(self, bundle):
        automatic_ready = reviewed_reference(bundle)
        if bundle.get('analysis_status') not in ('model-reviewed', 'human-reviewed') or (not automatic_ready and not bundle.get('allow_scan_study')):
            return False, 'This lesson or its digital counterpart is provisional and needs in-depth review before advancement.'
        rows = self.store.query('SELECT * FROM volumes WHERE id=?', (bundle['source'].get('volume_id', 'etudes'),))
        if not rows or not rows[0]['filename']:
            return False, f"Import the reviewed Paderewski {bundle['source'].get('volume_id', 'etudes').title()} PDF in Library."
        path = self.store.root / 'scores' / rows[0]['filename']
        try:
            stat = path.stat()
            key = (str(path), stat.st_mtime_ns, stat.st_size)
            if not self.pdf_cache or self.pdf_cache[0] != key:
                self.pdf_cache = (key, hashlib.sha256(path.read_bytes()).hexdigest())
            if self.pdf_cache[1] != bundle['source']['pdf_sha256']:
                return False, 'This PDF differs from the reviewed Paderewski scan. Learning needs edition review before advancement.'
        except OSError:
            return False, 'The reviewed PDF is unavailable.'
        if bundle["source"].get("edition") and bundle.get("review_date"):
            source = bundle["source"]
            piece = self.store.query(
                "SELECT volume_id,start_page,end_page FROM pieces WHERE id=?",
                (bundle["piece_id"],),
            )
            if (
                not piece or rows[0]["edition"] != source["edition"]
                or piece[0]["volume_id"] != source["volume_id"]
                or [piece[0]["start_page"], piece[0]["end_page"]] != source["pdf_pages"]
            ):
                return False, "The Library edition or page range changed. Review the lesson source."
            ref = self.store.query(
                """SELECT s.filename FROM studio_approvals a JOIN symbolic_scores s
                ON s.id=a.reference_id WHERE a.revision=? AND s.piece_id=?""",
                (bundle["revision"], bundle["piece_id"]),
            )
            if not ref:
                return False, "The reviewed Library reference is unavailable."
            from .symbolic import unpack_xml
            from .digitization.engines import digest

            path = self.store.root / "references" / ref[0]["filename"]
            try:
                stat = path.stat()
                key = (str(path), stat.st_mtime_ns, stat.st_size, bundle["revision"])
                if self.reference_cache is None or self.reference_cache[0] != key:
                    revision = self.store.query(
                        "SELECT xml FROM studio_revisions WHERE id=?", (bundle["revision"],)
                    )[0]["xml"]
                    expected = hashlib.sha256(unpack_xml(revision, ".musicxml")).hexdigest()
                    self.reference_cache = (key, digest(path) == expected)
                if not self.reference_cache[1]:
                    return False, "The approved reference file changed."
            except OSError:
                return False, "The reviewed Library reference is unavailable."
            return True, "Visually reviewed Library reference · " + source["edition"]
        return (True, 'Full Paderewski pitch/attack counterpart · model-reviewed' if automatic_ready else
                'Paderewski scan study · provisional digital draft. Automatic grading, finish and mistake restart are disabled; use your own memory judgement to progress.')
