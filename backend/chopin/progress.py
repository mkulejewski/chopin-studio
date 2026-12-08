"""Current measure evidence and recall history, separate from personal mastery."""
import json
from collections import defaultdict
from .practice_time import PracticeTime
from .progress_recall import retention_history


def current_analyses(store, piece_id):
    from .analysis_selection import AnalysisReader
    yield from AnalysisReader(store).current_rows(piece_id)


def piece_progress(store, piece_id, now=None, *, current=None):
    measures = {}; mistakes = defaultdict(list)
    selected = current_analyses(store, piece_id) if current is None else current
    for row, result in selected:
        if result.get('match',{}).get('location_ambiguous'): continue
        passage = result.get('passages', {})
        for measure in passage.get('measures', []):
            if measure['measure'] is None: continue
            key = (passage.get('reference_id'), measure['measure'],passage.get('reference_revision'))
            item = measures.setdefault(key, {'reference_id': key[0], 'reference_revision':key[2], 'measure': key[1], 'attempts': 0, 'seconds': 0, 'history': []})
            item['attempts'] += 1
            item['latest'] = measure
            item['history'].append({'date': row['started'], 'missing': measure['missing'], 'extra': measure['extra'], 'trusted': passage.get('trusted', False)})
        # Time intervals are assigned once; long gaps are pauses, not inferred work.
        points = passage.get('points', [])
        for i, point in enumerate(points):
            key = (passage.get('reference_id'), point['measure'],passage.get('reference_revision'))
            if key not in measures or point['time'] is None: continue
            end = points[i+1]['time'] if i+1 < len(points) else row['end']
            dt = min(row['end'], end)-max(row['start'], point['time']) if end is not None else 0
            if 0 < dt <= 8: measures[key]['seconds'] += dt
        # Deduplicate a mistake within an attempt; recurring means distinct takes.
        keys = {(o.get('measure'), o.get('kind'), o.get('pitch')) for o in result.get('observations', [])}
        for key in keys:
            if key[0] is not None:
                mistakes[(result.get('reference_id'), *key,result.get('reference_revision'))].append({'date': row['started'], 'segment_id': row['segment_id'], 'trusted': passage.get('trusted', False)})
    for item in measures.values(): item['history']=item['history'][-12:]
    objectives = store.query('''SELECT * FROM practice_objectives WHERE piece_id=? OR
        id IN (SELECT objective_id FROM progress_objective_links WHERE piece_id=?) ORDER BY completed,created''', (piece_id,piece_id))
    for obj in objectives:
        # Union overlapping manual attributions; timeline edits clip stale ranges.
        spans = defaultdict(list)
        obj['details'] = json.loads(obj['details'])
        obj['linked_pieces'] = [r['piece_id'] for r in store.query(
            'SELECT piece_id FROM progress_objective_links WHERE objective_id=? ORDER BY piece_id',(obj['id'],))]
        obj['history'] = store.query('SELECT changed,state,details FROM progress_objective_history WHERE objective_id=? ORDER BY id',(obj['id'],))
        for entry in obj['history']:
            entry['details'] = json.loads(entry['details'])
        obj['attributions'] = store.query('SELECT * FROM practice_problem_time WHERE objective_id=? ORDER BY created',(obj['id'],))
        for span in store.query('''SELECT t.*,s.start AS segment_start,s.end AS segment_end FROM practice_problem_time t
          JOIN segments s ON s.session_id=t.session_id JOIN sessions ps ON ps.id=s.session_id
          WHERE t.objective_id=? AND s.discarded=0 AND (s.piece_id=? OR EXISTS(
          SELECT 1 FROM progress_objective_links l WHERE l.objective_id=t.objective_id AND l.piece_id=s.piece_id)) AND ps.status IN ('saved','imported','recovered','incomplete')
          AND NOT EXISTS(SELECT 1 FROM recording_deletions d WHERE d.segment_id=s.id AND d.scope='recording')''', (obj['id'],obj['piece_id'])):
            start=max(span['start'],span['segment_start']); end=min(span['end'],span['segment_end'])
            if end>start: spans[span['session_id']].append((start,end))
        seconds = 0
        for ranges in spans.values():
            edge = None
            for start,end in sorted(ranges):
                seconds += max(0,end-max(start,edge if edge is not None else start)); edge=max(edge or end,end)
        obj['seconds'] = seconds
    return {'measures': list(measures.values()),
            'recurring_mistakes': [{'reference_id': k[0], 'reference_revision':k[4], 'measure': k[1], 'kind': k[2], 'pitch': k[3], 'attempts': len(v), 'history': v[-12:]} for k,v in mistakes.items() if len(v)>=2],
            'retention': retention_history(store, piece_id, now=now), 'objectives': objectives,
            'notice': 'Measure time estimates omit gaps over eight seconds. Recurring differences are review candidates, not confirmed errors. Recall records are revision and hand specific. Problem time is explicitly attributed and may overlap other objectives.'}


def piece_time(store, piece_id):
    return PracticeTime(store).summary(piece_id)["recorded_seconds"]


def progress_overview(store):
    """Reuse current evidence per piece during this request, without a persistent cache."""
    from .analysis_selection import AnalysisReader
    from .assessment import piece_assessment
    rows = store.query("SELECT p.id,p.title,p.genre,p.opus,p.mastery,p.intent,p.liking,p.forgotten,COUNT(s.id) AS attempts,SUM(CASE WHEN s.discarded=0 THEN s.end-s.start ELSE 0 END) AS seconds,SUM(s.complete) AS complete,MAX(ps.started) AS last_practised FROM pieces p LEFT JOIN segments s ON s.piece_id=p.id AND NOT EXISTS(SELECT 1 FROM recording_deletions d WHERE d.segment_id=s.id AND d.scope='recording') LEFT JOIN sessions ps ON ps.id=s.session_id GROUP BY p.id ORDER BY seconds DESC")
    reader = AnalysisReader(store)
    result = []
    accounting = PracticeTime(store)
    for row in rows:
        # Hold one piece's evidence at a time. Large histories still materialize
        # per-piece results as before; no process-wide catalogue cache is added.
        current = list(reader.current_rows(row['id']))
        newest = sorted(current, key=lambda item: (item[0]['started'], item[0]['start'], item[0]['created'], item[0]['id']), reverse=True)
        time = accounting.summary(row['id'])
        result.append({**row, **time, 'seconds': time['recorded_seconds'],
                       'machine': piece_assessment(store, row['id'], current=newest),
                       'practice': piece_progress(store, row['id'], current=current)})
    return result
