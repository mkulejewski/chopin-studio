"""Versioned technical proxies, kept separate from the pianist's notes and level."""
from .analysis_selection import AnalysisReader


def assess(store,segment,reference,match,observed,expected,correct):
    wanted=sum(len(g['pitches']) for g in expected[match['reference_start']:match['reference_end']])
    played=sum(len(g['pitches']) for g in observed)
    precision=correct/played if played else 0
    recall=correct/wanted if wanted else 0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0
    coverage=len({b for _,b in match.get('pairs',[])})/max(1,len(expected))
    verified=reference['quality']=='verified'
    session=store.query('SELECT status,error FROM sessions WHERE id=?',(segment['session_id'],))[0]
    events_path=store.root/'sessions'/segment['session_id']/'events.jsonl'
    from .midi_files import journal_events
    capture_ok=session['status'] in ('saved','imported') and not session['error'] and not any(e.get('kind')=='capture_loss' for e in journal_events(events_path))
    reliable=verified and not match.get('location_ambiguous',False) and match['confidence']>=.85 and not any(n.get('grace') or n.get('ornaments') for n in reference['note_data'])
    level=('concert' if f1>=.98 else 'good' if f1>=.90 else 'practice') if reliable else None
    complete=coverage>=.95 and match['reference_start']==0 and match['reference_end']==len(expected)
    return {'version':'pitch-f1-v1','pitch_precision':round(100*precision,2),'pitch_recall':round(100*recall,2),
            'precision_score':round(100*f1,2),'coverage':round(coverage,4),'level':level,'piece_level':level if complete and reliable and capture_ok else None,
            'audio_candidate':bool(complete and reliable and capture_ok and f1>=.98 and not segment.get('discarded')),
            'reference_quality':reference['quality'],'capture_ok':capture_ok,
            'notice':'Technical pitch-alignment proxy only; concert is a threshold label, not a judgement of interpretation or audio quality. Partial passages do not update the automatic piece level. Unverified references, grace notes and written ornaments require review.',
            'thresholds':{'good':90,'concert':98,'whole_piece_coverage':.95}}


def piece_assessment(store,piece_id,*,current=None):
    """Latest current performance and latest eligible whole-piece level, by performance date."""
    piece=store.query('SELECT mastery,notes FROM pieces WHERE id=?',(piece_id,))
    if not piece:raise ValueError('Unknown piece')
    latest=None;level=None
    if current is None:
        current = AnalysisReader(store).current_rows(piece_id, newest_first=True)
    for row, result in current:
        assessment=result.get('assessment')
        item={'analysis_id':row['id'],'segment_id':row['segment_id'],'session_id':row['session_id'],'performed':row['started'],
              'assessment':assessment,'notes':result.get('notes',0)}
        if latest is None:latest=item
        if assessment and assessment.get('piece_level') and level is None:level=item
    suggestion=None
    if level and piece[0]['mastery'] is not None:
        automatic={'practice':1,'good':2,'concert':3}[level['assessment']['piece_level']]
        if abs(automatic-piece[0]['mastery'])>=.75:
            suggestion=f"Review your saved level ({piece[0]['mastery']}/3) alongside the automatic {level['assessment']['piece_level']} pitch assessment. Your notes and level have been retained."
    return {'latest_performance':latest,'automatic_level':level,'revision_suggestion':suggestion,'personal_notes':piece[0]['notes'],'personal_level':piece[0]['mastery']}


def library_performance(store):
    """Refresh the persisted whole-piece selections against current analyses."""
    with store.transaction():
        summaries = _best_whole_piece_performances(store)
        saved = {row['piece_id']: row['analysis_id'] for row in store.query(
            'SELECT piece_id,analysis_id FROM library_benchmarks'
        )}
        for piece_id, summary in summaries.items():
            analysis_id = summary['analysis_id']
            if saved.pop(piece_id, None) != analysis_id:
                store.execute(
                    'INSERT INTO library_benchmarks(piece_id,analysis_id) VALUES(?,?) '
                    'ON CONFLICT(piece_id) DO UPDATE SET analysis_id=excluded.analysis_id',
                    (piece_id, analysis_id),
                )
        for piece_id in saved:
            store.execute('DELETE FROM library_benchmarks WHERE piece_id=?', (piece_id,))
        return summaries


def _best_whole_piece_performances(store):
    summaries = {}
    for piece_id, performance in whole_piece_performances(store):
        best = summaries.get(piece_id)
        if best is None or performance['pitch_score'] > best['pitch_score']:
            summaries[piece_id] = performance
    return summaries


def whole_piece_performances(store, *, segment_ids=None):
    """Yield eligible saved scores by piece, newest performances first."""
    for row, result in AnalysisReader(store).current_rows(
        newest_first=True, compact=True, segment_ids=segment_ids,
    ):
        piece_id = row['piece_id']
        assessment = result['assessment'] or {}
        pitch_score = assessment.get('precision_score')
        if (
            not piece_id
            or not assessment.get('piece_level')
            or pitch_score is None
        ):
            continue
        yield piece_id, {
            'analysis_id': row['id'],
            'segment_id': row['segment_id'],
            'session_id': row['session_id'],
            'pitch_score': pitch_score,
            'coverage': assessment.get('coverage'),
            'reference_quality': assessment['reference_quality'],
            'tempo_bpm': result['bpm'],
            'performed': row['started'],
        }


def recording_pitch_scores(store, segment_ids):
    """Saved pitch estimates for listening and personal review."""
    references = {row['id']: row for row in store.query(
        'SELECT id,source,edition,quality FROM symbolic_scores'
    )} if segment_ids else {}
    for row, result in AnalysisReader(store).current_rows(
        compact=True, segment_ids=segment_ids,
    ):
        assessment = result['assessment'] or {}
        score = assessment.get('precision_score')
        quality = assessment.get('reference_quality')
        reference = references.get(result['reference_id'], {})
        if score is None or quality not in ('verified', 'provisional') or reference.get('quality') == 'rejected':
            continue
        yield row['segment_id'], {
            'pitch_score': score,
            'pitch_score_coverage': assessment.get('coverage'),
            'pitch_score_reference': {
                'quality': quality,
                'edition': reference.get('edition'),
                'source': reference.get('source'),
            },
        }
