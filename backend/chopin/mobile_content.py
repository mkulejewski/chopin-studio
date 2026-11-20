"""Build-time approval and on-device verification of immutable Learning bundles."""

from .learning_definition import BUNDLES, lesson
from .learning_profiles import load_profile
from .learning_source import reviewed_reference
from .learning_transfer import correction_snapshot, digest, reference_fingerprint, utc_now

SCHEMA = 'chopin-mobile-content-v1'


def measures(bundle):
    return [measure['number'] for measure in bundle['measures']]


def descriptor(bundle, corrections, approval):
    source = bundle['source']
    return {'piece': bundle['piece_id'], 'revision': bundle['revision'],
            'bundle_sha256': digest(bundle), 'fingerprint': reference_fingerprint(bundle, corrections),
            'source': source, 'coverage': measures(bundle), 'corrections': corrections,
            'approval': approval}


def approve(certification, piece, ident):
    """Freeze one explicit approval for the exact full-score evidence and edits."""
    with certification.lifecycle_lock:
        bundle = certification.bundle(piece)
        store = certification.store
        ready, notice = certification.source.status(bundle)
        if not ready:
            raise ValueError(notice)
        take = certification.take(piece, ident)
        coverage = measures(bundle)
        if (take['origin'] != 'certification' or take['status'] != 'saved' or take['through_pause']
                or take['revision'] != bundle['revision'] or
                [take['start_measure'], take['end_measure']] != [coverage[0], coverage[-1]]):
            raise ValueError('Approval requires a complete, saved full-score read-through.')
        sessions = store.query('SELECT status,error FROM sessions WHERE id=?', (take['session_id'],))
        if not sessions or sessions[0] != {'status': 'saved', 'error': None}:
            raise ValueError('The certification recording has unavailable or incomplete capture.')
        import json
        corrections = correction_snapshot(load_profile(store, bundle)['corrections'])
        if corrections != correction_snapshot(json.loads(take['corrections'])):
            raise ValueError('Record a full-score review using the current saved reference corrections.')
        review = certification.review(piece, ident)
        if (review['pause_endpoint'] is not None or review['missing_count'] or review['extra_count']
                or not review['matched_count'] or [m['number'] for m in review['measures']] != coverage):
            raise ValueError('Resolve all pitch discrepancies and finish a matching full-score review before approval.')
        approval = {'status': 'approved', 'take': ident, 'at': utc_now(), 'matched': review['matched_count']}
        entry = descriptor(bundle, corrections, approval)
        store.set_setting('mobile_content_approval:' + piece, entry)
        return entry


def approved_entry(store, piece):
    bundle = lesson(piece)
    entry = store.setting('mobile_content_approval:' + piece)
    corrections = correction_snapshot(load_profile(store, bundle)['corrections'])
    if not entry or entry != descriptor(bundle, corrections, entry['approval']):
        raise ValueError(f'{piece}: the current edition and corrections have no compatible full-score mobile approval.')
    if not validate_entry(bundle, entry):
        raise ValueError(f'{piece}: invalid mobile approval.')
    from .learning_source import LearningSource
    ready, notice = LearningSource(store).status(bundle)
    if not ready:
        raise ValueError(f'{piece}: {notice}')
    return entry


def validate_entry(bundle, entry):
    if not reviewed_reference(bundle) or bundle['analysis_status'] not in ('model-reviewed', 'human-reviewed'):
        raise ValueError('This lesson has no reviewed pitch/attack bundle.')
    corrections = correction_snapshot(entry['corrections'])
    approval = entry['approval']
    if entry != descriptor(bundle, corrections, approval):
        raise ValueError('Mobile content does not match its edition, reference or coverage.')
    if approval is None:
        if corrections:
            raise ValueError('A provisional bundle cannot include local corrections.')
        return False
    if (set(approval) != {'status', 'take', 'at', 'matched'} or approval['status'] != 'approved'
            or not approval['take'] or not approval['at'] or type(approval['matched']) is not int
            or approval['matched'] <= 0):
        raise ValueError('Invalid full-score approval.')
    from .certification_matching import written_attacks
    if sum(len(notes) for _, notes in written_attacks(bundle, corrections)) != approval['matched']:
        raise ValueError('Approval does not cover every expected attack.')
    return True


def manifest(entries):
    return {'schema': SCHEMA, 'version': digest(entries), 'lessons': entries}


def development_manifest():
    return manifest([descriptor(lesson(piece), [], None) for piece in BUNDLES if reviewed_reference(lesson(piece))])


class MobileSource:
    """Trusted from the installed APK, never from imported personal progress."""

    def __init__(self, snapshot):
        if (snapshot.get('schema') != SCHEMA or not snapshot.get('lessons')
                or snapshot != manifest(snapshot['lessons'])):
            raise ValueError('Invalid installed Learning content manifest.')
        self.entries = {}
        self.certified = set()
        for entry in snapshot['lessons']:
            piece = entry['piece']
            if piece not in BUNDLES or piece in self.entries:
                raise ValueError('Unknown or duplicate installed lesson.')
            if validate_entry(lesson(piece), entry):
                self.certified.add(piece)
            self.entries[piece] = entry
        self.version = snapshot['version']

    def automatic_ready(self, bundle):
        return bundle['piece_id'] in self.certified

    def status(self, bundle):
        if bundle['piece_id'] not in self.entries:
            return False, 'This lesson is unavailable in the installed snapshot.'
        if self.automatic_ready(bundle):
            return True, 'Approved full-score Paderewski pitch/attack study'
        return True, 'Provisional mobile snapshot. Full-score approval is missing. Automatic advancement is disabled.'
