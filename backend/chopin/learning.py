"""Edition-bound memorization: durable attempts and pitch-only partial-order matching.

Each staff has an ordered sequence of attacks; notes within a chord are unordered.
No elapsed-time, duration, velocity or tempo value enters the pitch judgement.
The bounded beam can decline a valid ambiguous performance, never invent a pass:
a pass is always a zero-edit path consuming the entire assigned reference.
"""
from datetime import datetime, timezone
import copy
import json
import re
import threading
import time
import uuid

from .learning_transfer import chunk_flags, mark, reference_fingerprint

from .learning_definition import (
    BUNDLE as BUNDLE, BUNDLES as BUNDLES, DEFAULTS as DEFAULTS, HANDS as HANDS,
    HAND_LABELS as HAND_LABELS, PROGRESS_FIELDS as PROGRESS_FIELDS,
    REVIEW_PAUSE_SECONDS as REVIEW_PAUSE_SECONDS, lesson as lesson, stages as stages,
)
from .learning_matching import (
    note_name as note_name, reference_groups as reference_groups, _choices as _choices,
    _advance as _advance, _consume as _consume, ornament_position as ornament_position,
    ornament_allowed as ornament_allowed, PitchPrefixMatcher as PitchPrefixMatcher,
    evaluate as evaluate,
)
from .learning_profiles import inherit_both_hands_progress, load_profile, save_profile
from .learning_source import LearningSource, reviewed_reference


PASSAGE_SEQUENCE_MODES = ('learned-passages', 'selected-chunks')
PASSAGE_REVIEW_MODES = ('learned-passage', *PASSAGE_SEQUENCE_MODES)


def desktop_lesson(piece_id='e25-1'):
    if piece_id == 'n15-1':
        from .learning_desktop import nocturne_four_measure_plan
        return nocturne_four_measure_plan(lesson)
    return lesson() if piece_id == 'e25-1' else lesson(piece_id)


class Learning:
    def __init__(self, store, recorder, piece_id='e25-1', *, profile_store=None, source=None,
                 config_defaults=DEFAULTS, auto_continue_reviews_and_peeks=False, desktop_plan=False):
        self.piece_id = piece_id
        self.studio_bundle = store.setting("studio_lesson_"+piece_id) if desktop_plan else None
        self.store, self.recorder = store, recorder
        self.profile_store = profile_store or store
        self.config_defaults = config_defaults
        self.desktop_plan = desktop_plan
        self.auto_continue_reviews_and_peeks = auto_continue_reviews_and_peeks
        self.lock = threading.RLock()
        self.active = None
        self.review_target = None
        self.initial_view = True
        self.pending = None
        self.last_count = -1
        self.completion_at = None
        self.last_evaluation = None
        self.staff_matcher = None
        self.staff_attempt = None
        self.last_pedal_repeat = 0
        self.source = source or LearningSource(store)
        self.last_frontend = time.monotonic()
        self.error = None
        store.execute("UPDATE learning_attempts SET status='interrupted' WHERE status='recording' AND piece_id=?", (piece_id,))

    def lesson(self):
        if self.studio_bundle:
            return self.studio_bundle
        if self.desktop_plan:
            return desktop_lesson(self.piece_id)
        return lesson() if self.piece_id == 'e25-1' else lesson(self.piece_id)

    def automatic_ready(self):
        return reviewed_reference(self.lesson()) and self.source.automatic_ready(self.lesson())

    def profile(self):
        profile=load_profile(self.profile_store, self.lesson(), config_defaults=self.config_defaults)
        if self.studio_bundle:
            sequence=stages(profile["chunks"],self.studio_bundle)
            while profile["stage_index"]<len(sequence) and sequence[profile["stage_index"]]["id"] in profile["completed"]:
                profile["stage_index"]+=1
        return profile

    def save(self, profile):
        save_profile(self.profile_store, self.lesson(), profile)

    def mark_chunk(self, index, learnt):
        with self.lock:
            profile = self.profile()
            affected_review = False
            target = self.review_target or {}
            target = target.get('review_full_target', target)
            if not learnt and target.get('review_mode') in PASSAGE_REVIEW_MODES:
                if 0 <= index < len(profile['chunks']):
                    chunk_start = profile['chunks'][index]['start']
                    affected_review = any(start <= chunk_start <= end for start, end in (
                        [target['start'], target['end']], *target.get('review_remaining', [])))
                if affected_review and self.active:
                    raise ValueError('Pause the review before marking a chunk in its passages unlearnt.')
            mark(self.profile_store, self.lesson(), profile, index, learnt)
            snapshot = self.snapshot()
            if (self.desktop_plan and not learnt and not self.active
                    and (self.review_target or self.pending)
                    and (affected_review or (snapshot['learning_target'] or {}).get('relearning'))):
                self.review_target = None
                self.pending = None
                return self.snapshot()
            return snapshot

    def _learning_state(self, profile):
        bundle = self.lesson()
        sequence = stages(profile['chunks'], bundle)
        completed = set(profile['completed'])
        recalled = {stage['chunk'] for stage in sequence
                    if stage['kind'] == 'hidden' and stage['id'] in completed}
        flags = chunk_flags(
            self.profile_store, bundle, profile,
            recalled=recalled if self.desktop_plan else (),
            include_relearning=self.desktop_plan,
        )
        index = profile['stage_index']
        target = sequence[index] if index < len(sequence) else None
        for stage in sequence:
            token = flags[stage['chunk']].get('relearning')
            if not token:
                continue
            progress = profile.get('relearning', {}).get(token, {})
            kind = 'hidden' if progress.get('visible_complete') else 'visible'
            if stage['kind'] == kind:
                target = {**stage, 'id': f"relearn:{token}:{stage['id']}", 'relearning': token}
                break
        return sequence, flags, target, recalled

    @staticmethod
    def _stage_progress(profile, target):
        if token := target.get('relearning'):
            return profile.setdefault('relearning', {}).setdefault(token, {'streak': 0})
        return profile

    def _complete_stage(self, profile, target, *, manual=False):
        progress = self._stage_progress(profile, target)
        progress.update(streak=0, manual_streak=False)
        if token := target.get('relearning'):
            if target['kind'] == 'visible':
                progress['visible_complete'] = True
            else:
                flags = self._learning_state(profile)[1]
                if flags[target['chunk']].get('relearning') == token:
                    mark(self.profile_store, self.lesson(), profile, target['chunk'], True)
                profile['relearning'].pop(token, None)
            return
        profile['completed'].append(target['id'])
        profile['stage_index'] += 1
        if self.desktop_plan and target['kind'] == 'hidden' and (
                manual or self._learning_state(profile)[1][target['chunk']].get('relearning')):
            mark(self.profile_store, self.lesson(), profile, target['chunk'], True)

    def source_status(self):
        return self.source.status(self.lesson())

    def review_assignment(self, profile, start, end, chunk_index=None):
        return {'id': f"review:{start}:{end}:{profile['generation']}", 'kind': 'review',
                'start': start, 'end': end, 'chunk': chunk_index if chunk_index is not None else next(i for i,c in enumerate(profile['chunks']) if c['end']>=end),
                'focus': ('Review this learned chunk.' if chunk_index is not None else 'Recall the learned span of this section.' if self.lesson().get('section_order') else 'Recall the piece from the pickup through this point.')+' Review never changes your learning position or correct-attempt streak.'}

    def _nocturne_reviews(self):
        return self.desktop_plan and self.piece_id == 'n15-1'

    @staticmethod
    def _learned_passages(chunks, learned):
        spans = []
        for index, chunk in enumerate(chunks):
            if index not in learned:
                continue
            if spans and spans[-1][1] + 1 == chunk['start']:
                spans[-1][1] = chunk['end']
            else:
                spans.append([chunk['start'], chunk['end']])
        return spans

    def _learned_last_page(self, measures, passages):
        page = measures[-1]['pdf_page']
        # The Nocturne's return starts on the preceding scan page at measure 49.
        if self._nocturne_reviews() or not passages or page == measures[0]['pdf_page']:
            return None
        start = next(measure['number'] for measure in measures if measure['pdf_page'] == page)
        end = measures[-1]['number']
        if any(first <= start and end <= last for first, last in passages):
            return [start, end]
        return None

    def _passage_review_assignment(self, profile, spans, mode, passage_number=1, *, chunk_indices=None):
        (start, end), *remaining = spans
        target = self.review_assignment(profile, start, end)
        target.update(id=f"{target['id']}:{mode}", focus='Recall this connected learned passage.', review_mode=mode)
        if mode in PASSAGE_SEQUENCE_MODES:
            target.update(review_remaining=remaining, passage_number=passage_number,
                          passage_count=passage_number + len(remaining))
        if chunk_indices is not None:
            target['review_chunk_indices'] = chunk_indices
        return target

    def snapshot(self, *, opening=False):
        with self.lock:
            bundle = self.lesson()
            profile = self.profile()
            sequence, manual_chunks, learning_target, recalled = self._learning_state(profile)
            # Decision identifiers match pending relearning work internally.
            for flag in manual_chunks:
                flag.pop('relearning', None)
            independent = bundle.get('connection_strategy') == 'independent-sections'
            current_section = profile['chunks'][learning_target['chunk']]['section'] if learning_target else bundle.get('section_order', [0])[-1]
            review_chunks = [(i, c) for i, c in enumerate(profile['chunks'])
                             if not independent or c['section'] == current_section]
            if independent and current_section in bundle.get('backward_sections', []):
                review_chunks = list(reversed(review_chunks))
            learned = (
                {i for i, flag in enumerate(manual_chunks) if flag['learnt']}
                if self.desktop_plan else recalled
            )
            span = []
            for index, chunk in review_chunks:
                if index in learned:
                    span.append(chunk)
                elif span or not self._nocturne_reviews():
                    break
            learned_start = min((c['start'] for c in span), default=None)
            learned_end = max((c['end'] for c in span), default=None)
            current_start, current_end = learned_start, learned_end
            if learning_target:
                current_start, current_end = learning_target['start'], learning_target['end']
                if learned_start is not None and learned_start <= current_end + 1 and learned_end >= current_start - 1:
                    current_start = min(current_start, learned_start)
                    current_end = max(current_end, learned_end)
                elif not self._nocturne_reviews():
                    current_start = min(current_start, learned_start if learned_start is not None else current_start)
                    current_end = max(current_end, learned_end or current_end)
            passages = self._learned_passages(profile['chunks'], learned) if self.desktop_plan else []
            if self._nocturne_reviews() and passages and learned_end is None:
                learned_start, learned_end = passages[0]
            ready, source_notice = self.source_status()
            if self.initial_view or (opening and self.desktop_plan and not self.active and not self.pending):
                self.initial_view = False
                if learning_target and learning_target.get('relearning'):
                    self.review_target = None
                elif self.desktop_plan:
                    self.review_target = (self._passage_review_assignment(profile, passages, 'learned-passages')
                                          if ready and passages else None)
                elif learned_end is not None:
                    self.review_target = self.review_assignment(profile, learned_start, learned_end)
            target = self.review_target or learning_target
            if self.desktop_plan and self.active and not self.review_target:
                running = self.active['target']
                if running.get('relearning') or (learning_target or {}).get('relearning'):
                    target = running
            if target and target.get('relearning'):
                progress = profile.get('relearning', {}).get(target['relearning'], {})
                profile = {**profile, 'streak': progress.get('streak', 0)}
            history = self.store.query("SELECT * FROM learning_attempts WHERE piece_id=? AND COALESCE(json_extract(target, '$.hand'), 'both')=? ORDER BY created DESC LIMIT 12", (bundle['piece_id'], profile['hand']))
            for row in history:
                row['target'] = json.loads(row['target'])
                row['result'] = json.loads(row['result']) if row['result'] else None
            passage_attempts = self._completed_passage_attempts(history)
            return {'lesson': {k: v for k, v in bundle.items() if k not in ('measures', 'chunks')},
                    **({'default_chunks': bundle['chunks']} if self.desktop_plan and self.piece_id == 'n15-1' else {}),
                    'profile': profile, 'manual_chunks': manual_chunks, 'stages': sequence, 'automatic_ready': self.automatic_ready(), 'target': target, 'learning_target': learning_target, 'ready': ready,
                    'review': {'active': self.review_target is not None, 'learned_start': learned_start, 'learned_end': learned_end,
                               'current_start': current_start if independent else bundle['measures'][0]['number'],
                               'current_end': current_end,
                               **({'learned_passages': passages,
                                   'learned_last_page': self._learned_last_page(bundle['measures'], passages)}
                                  if self.desktop_plan else {})},
                    'source_notice': source_notice, 'active': self.active,
                    'pending_at': self.pending, 'history': history, 'controller_error': self.error,
                    **({'review_passage_attempts': passage_attempts} if passage_attempts else {}),
                    'progress': {'completed': profile['stage_index'], 'total': len(sequence)},
                    'target_page': next((m['pdf_page'] for m in bundle['measures'] if target and m['number'] == target['start']), bundle['source']['pdf_pages'][0])}

    def _completed_passage_attempts(self, history):
        if not history or not (history[0]['result'] or {}).get('passage_review_complete'):
            return []
        final = history[0]
        target = final['target'].get('review_full_target', final['target'])
        previous_ids = target.get('previous_passage_attempt_ids', [])
        if not previous_ids:
            return []
        # A long review can outlast the recent history window. Load its exact
        # takes from storage in passage order, even after reopening Learning.
        previous = self.store.query(
            'SELECT a.* FROM json_each(?) AS passage JOIN learning_attempts AS a ON a.id=passage.value '
            'WHERE a.piece_id=? ORDER BY passage.key', (json.dumps(previous_ids), self.piece_id))
        for row in previous:
            row['target'] = json.loads(row['target'])
            row['result'] = json.loads(row['result'])
        return [*previous, final]

    def select_hand(self, hand):
        if hand not in HANDS:
            raise ValueError('Choose both, right or left hand.')
        with self.lock:
            profile = self.profile()
            if hand == profile['hand']:
                return self.snapshot()
            if self.active:
                raise ValueError('Finish or pause the attempt before changing hands.')
            profile['hand_progress'][profile['hand']] = copy.deepcopy({
                k: profile[k] for k in PROGRESS_FIELDS if k in profile})
            progress = profile['hand_progress'].get(hand, {'stage_index': 0, 'streak': 0, 'completed': []})
            for field in PROGRESS_FIELDS:
                profile.pop(field, None)
            profile.update(copy.deepcopy(progress))
            profile['hand'] = hand
            profile['generation'] += 1
            self.pending = None
            self.review_target = None
            self.save(profile)
            return self.snapshot()

    def configure(self, config, chunks=None):
        with self.lock:
            if self.active:
                raise ValueError('Finish or pause the attempt before changing the lesson.')
            self.pending = None
            self.review_target = None
            profile = self.profile()
            profile['config'] = config
            if chunks is not None:
                # Require complete, ordered, non-overlapping coverage, even after edits.
                first, last = self.lesson()['measures'][0]['number'], self.lesson()['measures'][-1]['number']
                if not chunks or len(chunks) > 100 or chunks[0]['start'] != first or chunks[-1]['end'] != last:
                    raise ValueError(f'Chunks must cover measures {first} through {last}.')
                for i, c in enumerate(chunks):
                    if c['start'] > c['end'] or (i and c['start'] != chunks[i-1]['end']+1):
                        raise ValueError('Chunks must cover every measure exactly once, without gaps or overlap.')
                    section = next(s for s in self.lesson()['sections'] if s['start'] <= c['start'] <= s['end'])
                    if c['end'] > section['end']:
                        raise ValueError('Keep a chunk inside its musical section; edit boundaries within sections.')
                    c['section'] = self.lesson()['sections'].index(section)
                    c['label'] = f"{c['start']}–{c['end']}"
                same = [(c['start'], c['end'], c['focus']) for c in chunks] == [(c['start'], c['end'], c['focus']) for c in profile['chunks']]
                if not same:
                    profile.update(chunks=chunks, stage_index=0, streak=0, completed=[], automatic_completed={}, hand_progress={}, relearning={})
                    profile['generation'] += 1
            # Repetition requirements are shared across all hand modes.
            for progress in [profile, *profile['hand_progress'].values()]:
                progress.update(streak=0, manual_streak=False)
                for retry in progress.get('relearning', {}).values():
                    retry.update(streak=0, manual_streak=False)
            self.save(profile)
            return self.snapshot()

    def expanding_assignment(self, profile, chunks, count):
        count = min(count, len(chunks))
        target = self.review_assignment(profile, chunks[-count]['start'], chunks[-1]['end'])
        target.update(review_mode='expanding', review_chunks=chunks, chunk_count=count,
                      total_chunks=len(chunks), review_complete=False)
        target['id'] += ':expanding'
        target['focus'] = f"Recall the last {count} of {len(chunks)} learned chunks. Each unassisted pass adds two earlier chunks; learning progress is preserved."
        return target

    def _expand_review(self, profile, target):
        if target['chunk_count'] == target['total_chunks']:
            return {**target, 'review_complete': True}
        return self.expanding_assignment(profile, target['review_chunks'], target['chunk_count'] + 2)

    def _review_continuation(self, profile, target):
        if self.auto_continue_reviews_and_peeks and profile['config']['auto_continue'] and not target.get('review_complete'):
            return time.time() + REVIEW_PAUSE_SECONDS
        return None

    def review(self, include_current=False, chunk_index=None, mode='standard', passage_start=None, passage_end=None,
               *, chunk_indices=None, generation=None):
        with self.lock:
            if self.active and chunk_index is None:
                raise ValueError('Finish or pause the current take before starting review.')
            if mode not in ('standard', 'expanding', *PASSAGE_REVIEW_MODES):
                raise ValueError('Unknown review mode.')
            if mode == 'expanding' and (self.piece_id != 'e25-1' or include_current or chunk_index is not None):
                raise ValueError('Expanding review supports only learned Aeolian Harp chunks.')
            if (mode == 'learned-passage') != (passage_start is not None):
                raise ValueError('Choose the start of one learned passage for a connected review.')
            if passage_end is not None and (passage_start is None or passage_end < passage_start):
                raise ValueError('Choose an ordered measure range for a connected review.')
            if mode != 'selected-chunks' and (chunk_indices is not None or generation is not None):
                raise ValueError('Chunk selections require the selected-chunks review mode.')
            if mode in PASSAGE_REVIEW_MODES and (
                    not self.desktop_plan or include_current or chunk_index is not None):
                raise ValueError('Passage reviews use only learned chunks in Linux Learning.')
            snap = self.snapshot()
            if not snap['ready']:
                raise ValueError(snap['source_notice'])
            profile = snap['profile']
            if mode == 'standard' and self._nocturne_reviews() and chunk_index is None and not include_current:
                mode = 'learned-passages'
            if mode in PASSAGE_REVIEW_MODES:
                if self.recorder.active:
                    raise ValueError('A recording is already active. Finish it before starting Learning.')
                passages = snap['review']['learned_passages']
                if mode == 'selected-chunks':
                    if generation != profile['generation']:
                        raise ValueError('The lesson changed. Select the learned chunks again.')
                    if not chunk_indices:
                        raise ValueError('Select at least one learned chunk to review.')
                    selected = set(chunk_indices)
                    if any(not 0 <= i < len(snap['manual_chunks']) or not snap['manual_chunks'][i]['learnt']
                           for i in selected):
                        raise ValueError('Every selected chunk must be learned for the current hand.')
                    passages = self._learned_passages(profile['chunks'], selected)
                    chunk_indices = sorted(selected)
                elif passage_end is not None:
                    passages = [[passage_start, passage_end]] if any(
                        start <= passage_start <= passage_end <= end for start, end in passages) else []
                elif passage_start is not None:
                    passages = [span for span in passages if span[0] == passage_start]
                if not passages:
                    raise ValueError('No matching learned passage. Choose one of the currently learned ranges.')
                self.review_target = self._passage_review_assignment(
                    profile, passages, mode, chunk_indices=chunk_indices)
                self.pending = None
                return self.start()
            start = snap['review']['current_start'] if include_current else snap['review']['learned_start']
            end = snap['review']['current_end'] if include_current else snap['review']['learned_end']
            if chunk_index is not None:
                if not 0 <= chunk_index < len(snap['profile']['chunks']):
                    raise ValueError('Unknown chunk.')
                chunk = snap['profile']['chunks'][chunk_index]
                if not snap['manual_chunks'][chunk_index]['learnt'] and (
                        self.desktop_plan or not any(
                            t['kind'] == 'hidden' and t['chunk'] == chunk_index
                            and t['id'] in snap['profile']['completed'] for t in snap['stages']
                        )):
                    raise ValueError('This chunk has not been learned yet.')
                start, end = chunk['start'], chunk['end']
            if end is None or start is None:
                raise ValueError('No chunks learned yet. Complete hidden recall or include the current chunk.')
            if self.active:
                self.finish(aborted=True, preserve_streak=True)
            self.pending = None
            self.review_target = self.review_assignment(profile, start, end, chunk_index)
            if mode == 'expanding':
                chunks = [dict(start=c['start'], end=c['end']) for c in profile['chunks']
                          if c['start'] >= start and c['end'] <= end]
                self.review_target = self.expanding_assignment(profile, chunks, 2)
            return self.start()

    def leave_review(self):
        with self.lock:
            if self.active and self.active['target']['kind'] == 'review':
                self.finish(aborted=True)
            self.review_target = None
            self.pending = None
            return self.snapshot()

    def start(self):
        with self.lock:
            self.last_frontend = time.monotonic()
            snap = self.snapshot()
            if not snap['ready']:
                raise ValueError(snap['source_notice'])
            assignment = snap['target']
            if not assignment:
                raise ValueError('All lesson stages are complete. Restart the lesson to review it.')
            if self.active or self.recorder.active:
                raise ValueError('A recording is already active. Finish it before starting Learning.')
            passage = assignment.get('review_full_target', assignment)
            if passage.get('review_mode') in PASSAGE_REVIEW_MODES:
                if passage.get('review_complete'):
                    raise ValueError('This review is complete. Choose a new review to play again.')
                if not any(start <= passage['start'] and end >= passage['end']
                           for start, end in snap['review']['learned_passages']):
                    raise ValueError('This learned passage has changed. Select a current learned range to review.')
            ident = uuid.uuid4().hex
            profile = snap['profile']
            target = {**assignment, 'hand': profile['hand'], 'config': profile['config'], 'variants': profile.get('corrections', []) + profile['variants'],
                      'generation': profile['generation'], 'streak_before': profile['streak'],
                      'manual_streak_known': 'manual_streak' in profile}
            sid = self.recorder.start(midi_enabled=True, microphone_enabled=False)
            self.store.execute("UPDATE sessions SET source='learning',name=? WHERE id=?", (f"Learning {self.lesson()['title']} · {target['start']}–{target['end']} · {target['kind']} · {HAND_LABELS[profile['hand']]} · {ident[:6]}", sid))
            self.recorder.mark('learning_attempt', {'id': ident, 'piece_id': self.piece_id, 'target': target})
            try:
                self.store.execute('INSERT INTO learning_attempts VALUES(?,?,?,?,?,?,?,?)',
                    (ident, self.piece_id, sid, self.lesson()['revision'], 'recording', datetime.now(timezone.utc).isoformat(), json.dumps(target), None))
            except Exception:
                self.recorder.stop()
                raise
            self.active = {'id': ident, 'session_id': sid, 'target': target, 'assisted': False}
            groups = reference_groups(self.lesson(), target['start'], target['end'], target['variants'], target.get('hand', 'both'))
            self.minimum_attacks = len({(g['position'], n['pitch']) for staff in groups for g in staff for n in g['notes']})
            self.pending = None
            self.error = None
            self.last_count = -1
            self.completion_at = None
            self.last_evaluation = None
            self.restart_matcher = PitchPrefixMatcher(self.lesson(), target) if self.automatic_ready() and self._auto_retry(target) else None
            return self.snapshot()

    def _auto_retry(self, target):
        key = 'review_measure_retry' if target['kind'] == 'review' else 'auto_restart_on_mistake'
        return target['config'].get(key, self.config_defaults[key])

    def assist(self):
        with self.lock:
            if self.active:
                self.active['assisted'] = True
                self.recorder.mark('learning_peek', {})
            return self.snapshot()

    def _observed(self, sid):
        events = self.recorder.read_events(sid)
        return [e['message']['note'] for e in events if e.get('message', {}).get('type') == 'note_on'
                and e['message'].get('velocity', 0) > 0], events

    def finish(self, aborted=False, restarted=False, preserve_streak=False, auto_restarted=False):
        with self.lock:
            if not self.active:
                raise ValueError('No Learning attempt is recording.')
            active = self.active
            sid = active['session_id']
            if self.recorder.active == sid:
                self.recorder.stop()
            elif self.recorder.active:
                raise ValueError('A different recording is active; Learning is paused.')
            observed, events = self._observed(sid)
            session = self.store.query('SELECT * FROM sessions WHERE id=?', (sid,))[0]
            result = evaluate(self.lesson(), active['target'], observed, active['target']['variants']) if not aborted and self.automatic_ready() else {
                'version': 'learning-pitch-order-v1', 'passed': False, 'uncertain': False,
                'errors': [], 'error_count': 0, 'played_attacks': len(observed),
                'notice': 'Unevaluated take.' if aborted else 'Digital reference is provisional. This take has no automatic pitch verdict; assess your recall against the Paderewski scan.'}
            capture_ok = session['status'] == 'saved' and not session['error'] and not any(e.get('kind') == 'capture_loss' for e in events)
            source_ok, _ = self.source_status()
            assisted = active['assisted'] and active['target']['kind'] != 'visible'
            result.update(capture_ok=capture_ok, assisted=assisted, aborted=aborted, restarted=restarted,
                          auto_restarted=auto_restarted, suspended_for_review=preserve_streak)
            result['passed'] = bool(result['passed'] and capture_ok and source_ok and not assisted and not aborted)
            if not capture_ok or not source_ok:
                result['notice'] = 'Recording or edition integrity could not be confirmed. Progress has not advanced.'
            elif aborted and not self.recorder.retains_history:
                result['notice'] = 'Attempt stopped without grading. The recording is temporary.'
            elif aborted:
                result['notice'] = ('Take automatically restarted after a pitch/order mismatch; MIDI saved without evaluation. Your correct-attempt streak is unchanged.' if auto_restarted else
                                    'Take restarted; MIDI saved without evaluation. Your correct-attempt streak is unchanged.' if restarted else
                                    'Take saved to enter chunk review. Your correct-attempt streak is unchanged.' if preserve_streak else
                                    'Attempt paused; MIDI saved. This attempt does not count toward advancement.')
            elif assisted:
                result['notice'] = 'Score consulted. Repeat without assistance to count toward recall.'
            profile = self.profile()
            target = active['target']
            is_review = target['kind'] == 'review'
            progress = self._stage_progress(profile, target)
            stage_completed = False
            if is_review:
                result['notice'] += ' Review preserves Learning position and streak.'
            if not is_review and result['passed']:
                progress['streak'] += 1
                kind = target['kind']
                required = profile['config'][kind] if kind in ('visible', 'hidden') else profile['config']['connections']
                stage_completed = progress['streak'] >= required
                if stage_completed:
                    if not target.get('relearning') and not progress.get('manual_streak') and (
                            not self.recorder.retains_history or progress['streak'] == 1
                            or target.get('manual_streak_known')):
                        profile.setdefault('automatic_completed', {})[target['id']] = {
                            'hand': profile['hand'], 'at': datetime.now(timezone.utc).isoformat(),
                            'method': result['version'], 'reference': reference_fingerprint(self.lesson(), profile['corrections']),
                        }
                else:
                    progress.setdefault('manual_streak', progress['streak'] > 1)
            elif not is_review and not restarted and not preserve_streak:
                progress.update(streak=0, manual_streak=False)
            next_review = self.review_target
            review_advanced = False
            # A rewind records from the affected bar through the original end;
            # its assessment remains distinct from the interrupted full range.
            original_review = active['target'].get('review_full_target')
            if (is_review and original_review and not aborted
                    and self.automatic_ready() and capture_ok and source_ok and not result.get('uncertain')
                    and result.get('played_attacks', 0) > 0 and result.get('error_count') == 0):
                next_review = original_review
                result['notice'] += ' This verdict covers the recorded range from the rewind point.'
            if (is_review and result['passed'] and not restarted and next_review.get('review_mode') == 'expanding'
                    and (not original_review or self.auto_continue_reviews_and_peeks)):
                next_review = self._expand_review(profile, next_review)
                review_advanced = not next_review['review_complete']
                if review_advanced:
                    result_notice = ' Next review adds two earlier chunks, up to the full learned range.'
                else:
                    result_notice = ' Expanding review complete: all learned chunks recalled.'
                result['notice'] += result_notice
            passage_review = original_review or next_review or {}
            passage_mode = passage_review.get('review_mode')
            if (is_review and passage_mode in PASSAGE_SEQUENCE_MODES
                    and not aborted and capture_ok and source_ok
                    and (observed or (self.minimum_attacks == 0 and self.automatic_ready()))):
                if not observed:
                    result['notice'] = 'This passage has no expected notes for the selected hand. Review preserves Learning position and streak.'
                remaining = passage_review['review_remaining']
                if remaining:
                    next_review = self._passage_review_assignment(
                        profile, remaining, passage_mode, passage_review['passage_number'] + 1,
                        chunk_indices=passage_review.get('review_chunk_indices'))
                    next_review['previous_passage_attempt_ids'] = [
                        *passage_review.get('previous_passage_attempt_ids', []), active['id']]
                    review_advanced = True
                    result['notice'] += ' The next learned passage is ready to review.'
                else:
                    next_review = {**passage_review, 'review_complete': True}
                    result['passage_review_complete'] = True
                    result['notice'] += ' All passages in this review have a saved take.'
            # The desktop commits history and progress together. The phone
            # retains attempt evidence only in its memory-backed store.
            with self.store.transaction():
                if stage_completed:
                    self._complete_stage(profile, target)
                self.store.execute('UPDATE learning_attempts SET status=?,result=? WHERE id=?',
                    ('restarted' if restarted else 'paused' if aborted else 'evaluated', json.dumps(result), active['id']))
                self.save(profile)
            self.review_target = next_review
            self.active = None
            self.pending = None
            retry_after_peek = self.auto_continue_reviews_and_peeks and assisted and not restarted
            if profile['config']['auto_continue'] and not aborted and source_ok and capture_ok:
                if is_review:
                    if review_advanced or retry_after_peek:
                        self.pending = self._review_continuation(profile, next_review)
                elif (result['passed'] or retry_after_peek) and self._learning_state(profile)[2]:
                    self.pending = time.time() + REVIEW_PAUSE_SECONDS
            return self.snapshot()

    def repeat_from_pedal(self, owner, command_id, attempt_id, target_id, review_restart='beginning'):
        with self.lock:
            with self.recorder.input_lock:
                valid = (owner == self.recorder.learning_pedal_owner
                         and time.monotonic() < self.recorder.learning_pedal_until
                         and any(c['id'] == command_id and c['owner'] == owner
                                 for c in self.recorder.learning_pedal_commands))
            if not valid or command_id <= self.last_pedal_repeat:
                return self.snapshot()
            self.last_pedal_repeat = command_id
            snapshot = self.snapshot()
            target = snapshot['target']
            if not target or target['id'] != target_id:
                return snapshot
            if target.get('review_mode') in PASSAGE_SEQUENCE_MODES and target.get('review_complete'):
                return snapshot
            from_measure = target['kind'] == 'review' and review_restart == 'measure'
            if self.active:
                if attempt_id != self.active['id']:
                    return snapshot
                if from_measure:
                    if not self.automatic_ready() or not self.recorder.events_ready():
                        self.error = 'Could not locate the review measure yet. Use Restart whole review or try the pedal again.'
                        return self.snapshot()
                    observed, events = self._observed(self.active['session_id'])
                    matcher = PitchPrefixMatcher(self.lesson(), self.active['target'])
                    matcher.feed(observed)
                    if (matcher.retake_measure is None or self.recorder.error
                            or any(e.get('kind') == 'capture_loss' for e in events)):
                        self.error = 'Could not locate the review measure. Use Restart whole review.'
                        return self.snapshot()
                return self.restart_take(attempt_id, whole_take=not from_measure)
            if not from_measure and target.get('review_full_target'):
                self.review_target = target['review_full_target']
            self.pending = None
            return self.start()

    def restart_take(self, attempt_id, automatic=False, whole_take=False):
        with self.lock:
            if not self.active:
                snap = self.snapshot()
                last = snap['history'][0] if snap['history'] else None
                current_review = (self.review_target or {}).get('review_full_target') or self.review_target
                last_review = (last['target'].get('review_full_target') or last['target']) if last else None
                if (whole_take or not last or last['id'] != attempt_id or not last['session_id']
                        or last['target']['kind'] != 'review' or not current_review
                        or last_review['id'] != current_review['id']
                        or last['target']['generation'] != snap['profile']['generation']
                        or last['target']['config'] != snap['profile']['config']):
                    raise ValueError('Start the current review before retaking it.')
                return self._retake_review_measure(last['target'], last['session_id'], last['result']['assisted'])
            if self.active['id'] != attempt_id:
                return self.snapshot()  # A repeated restart request is harmless.
            ready, notice = self.source_status()
            if not ready:
                raise ValueError(notice)
            assisted = self.active['assisted']
            target, sid = self.active['target'], self.active['session_id']
            if target['kind'] == 'review' and not whole_take:
                if not self.automatic_ready():
                    raise ValueError('Measure location requires a reviewed reference. Use Restart whole review.')
                # Check before stopping, so uncertainty leaves the take intact.
                if automatic and self.restart_matcher.retake_measure is None:
                    return self.snapshot()
            finished = self.finish(aborted=True, restarted=True, auto_restarted=automatic)
            if not finished['history'][0]['result']['capture_ok']:
                return finished
            if target['kind'] == 'review' and not whole_take:
                return self._retake_review_measure(target, sid, assisted)
            if whole_take and target.get('review_full_target'):
                self.review_target = target['review_full_target']
            # No review countdown, no grade and no change of assignment or streak.
            self.start()
            # A retry keeps the exposed score visible in the workspace. Mark
            # assistance before returning, so it cannot earn a hidden pass.
            return self.assist() if assisted else self.snapshot()

    def _retake_review_measure(self, target, sid, assisted):
        if not self.automatic_ready():
            raise ValueError('Measure location requires a reviewed reference.')
        observed, events = self._observed(sid)
        session = self.store.query('SELECT * FROM sessions WHERE id=?', (sid,))[0]
        if session['status'] != 'saved' or session['error'] or any(e.get('kind') == 'capture_loss' for e in events):
            raise ValueError('Recording integrity could not be confirmed. Start a fresh review.')
        matcher = PitchPrefixMatcher(self.lesson(), target)
        matcher.feed(observed)
        measure = matcher.retake_measure
        if measure is None:
            raise ValueError('The measure location is uncertain. MIDI saved; use Start review to repeat the assigned range.')
        original = copy.deepcopy(target.get('review_full_target') or self.review_target)
        retry = self.review_assignment(self.profile(), measure, original['end'])
        retry.update(review_full_target=original, review_measure_retry=True)
        self.review_target = retry
        self.start()
        return self.assist() if assisted else self.snapshot()

    def accept_take(self, ident):
        """Count a pianist's memory judgement without changing pitch evidence."""
        with self.lock:
            if self.active:
                raise ValueError('Finish the current attempt before assessing the previous take.')
            rows = self.store.query("SELECT * FROM learning_attempts WHERE piece_id=? AND COALESCE(json_extract(target, '$.hand'), 'both')=? ORDER BY created DESC LIMIT 1", (self.piece_id, self.profile()['hand']))
            if not rows or rows[0]['id'] != ident:
                raise ValueError('Only the most recent finished take can be counted as remembered.')
            row = rows[0]
            target = json.loads(row['target'])
            result = json.loads(row['result']) if row['result'] else None
            original = target.get('review_full_target')
            if original and original.get('review_mode') == 'expanding' and target['end'] == original['end']:
                # Explicit self-assessment of a segmented review is separate
                # from the automatic pitch verdict of its final captured part.
                if result and result.get('review_sequence_accepted'):
                    return self.snapshot()
                profile = self.profile()
                current = self.review_target
                if self.auto_continue_reviews_and_peeks and current:
                    current = current.get('review_full_target', current)
                if (not current or current['id'] != original['id'] or current.get('review_complete')
                        or row['revision'] != self.lesson()['revision']
                        or profile['generation'] != target['generation'] or profile['config'] != target['config']
                        or row['status'] != 'evaluated' or not result or not result.get('capture_ok')
                        or result.get('aborted')):
                    raise ValueError('Finish the remaining current review with intact MIDI before marking the sequence correct.')
                if self.auto_continue_reviews_and_peeks and (
                        result['passed'] or not result.get('error_count') or not result.get('played_attacks')):
                    raise ValueError('Mark review sequence correct is available after a finished take with note differences.')
                ready, notice = self.source_status()
                if not ready:
                    raise ValueError(notice)
                result.update(review_sequence_accepted=True, accepted_at=datetime.now(timezone.utc).isoformat(),
                              acceptance_reason='Pianist manually marked the segmented review correct; separate captured ranges and pitch verdicts retained.')
                self.store.execute('UPDATE learning_attempts SET result=? WHERE id=?', (json.dumps(result), ident))
                self.review_target = self._expand_review(profile, original)
                if self.auto_continue_reviews_and_peeks:
                    self.pending = self._review_continuation(profile, self.review_target)
                return self.snapshot()
            if target['kind'] == 'review' and target.get('review_mode') == 'expanding':
                if result and result.get('manual_accepted'):
                    return self.snapshot()
                profile = self.profile()
                current = self.review_target
                if (not current or current['id'] != target['id'] or current.get('review_mode') != 'expanding'
                        or row['revision'] != self.lesson()['revision'] or profile['generation'] != target['generation']
                        or profile['config'] != target['config']):
                    raise ValueError('The review assignment has changed. Record the current review range.')
                if (not result or row['status'] != 'evaluated' or result.get('passed')
                        or result.get('aborted') or not result.get('capture_ok')):
                    raise ValueError('Finish a review take with intact MIDI before marking it correct.')
                ready, notice = self.source_status()
                if not ready:
                    raise ValueError(notice)
                next_review = self._expand_review(profile, current)
                result.update(manual_accepted=True, accepted_at=datetime.now(timezone.utc).isoformat(),
                              acceptance_reason='Pianist manually marked this build-backward review correct; score peeks are allowed.')
                self.store.execute('UPDATE learning_attempts SET result=? WHERE id=?', (json.dumps(result), ident))
                self.review_target = next_review
                self.pending = self._review_continuation(profile, next_review)
                return self.snapshot()
            if target['kind'] == 'review':
                raise ValueError('Review never changes the learning streak. Return to Learning for counted repetitions.')
            if result and result.get('manual_accepted'):
                return self.snapshot()  # Repeated clicks/retries are idempotent.
            if not result or row['status'] != 'evaluated' or result.get('passed') or result.get('aborted') or result.get('assisted') or not result.get('capture_ok'):
                raise ValueError('Use a finished, unassisted take with intact MIDI for this memory judgement.')
            profile = self.profile()
            current = self._learning_state(profile)[2]
            if (row['revision'] != self.lesson()['revision'] or not current or current['id'] != target['id']
                    or profile['generation'] != target['generation'] or profile['config'] != target['config']):
                raise ValueError('The lesson has changed since that take. Repeat the current assignment.')
            ready, notice = self.source_status()
            if not ready:
                raise ValueError(notice)
            before = target.get('streak_before')
            if before is None:
                raise ValueError('This older take has no saved streak snapshot. Make a new attempt to use memory judgement.')
            progress = self._stage_progress(profile, current)
            progress.update(streak=before+1, manual_streak=True)
            kind = target['kind']
            required = profile['config'][kind] if kind in ('visible', 'hidden') else profile['config']['connections']
            stage_completed = progress['streak'] >= required
            result.update(manual_accepted=True, accepted_at=datetime.now(timezone.utc).isoformat(),
                          acceptance_reason='Pianist declares the passage remembered despite accidental key errors.')
            # The original passed=False, errors and notice remain unchanged.
            with self.store.transaction():
                if stage_completed:
                    self._complete_stage(profile, current, manual=True)
                inherit_both_hands_progress(profile)
                self.store.execute('UPDATE learning_attempts SET result=? WHERE id=?', (json.dumps(result), ident))
                self.store.execute('INSERT OR REPLACE INTO learning_profiles VALUES(?,?,?)',
                    (self.piece_id, self.lesson()['revision'], json.dumps(profile)))
            self.pending = time.time()+REVIEW_PAUSE_SECONDS if profile['config']['auto_continue'] and self._learning_state(profile)[2] else None
            return self.snapshot()

    def advance_stage(self, stage_id, generation):
        """The pianist may move on by self-assessment, without grading a take."""
        with self.lock:
            if self.review_target:
                raise ValueError('Return to Learning before advancing a learning stage.')
            profile = self.profile()
            sequence, _, current, _ = self._learning_state(profile)
            if self.desktop_plan and self.active:
                current = self.active['target']
            if generation != profile['generation']:
                raise ValueError('The lesson changed. Review the current stage before advancing.')
            if not current or current['id'] != stage_id:
                if (any(t['id'] == stage_id for t in sequence[:profile['stage_index']])
                        or any(record['stage_id'] == stage_id and record['generation'] == generation
                               for record in profile.get('manual_advances', []))):
                    return self.snapshot()  # Already advanced; do not skip another stage.
                raise ValueError('Unknown current stage.')
            ready, notice = self.source_status()
            if not ready:
                raise ValueError(notice)
            if self.active:
                self.finish(aborted=True)
                profile = self.profile()
            profile.setdefault('manual_advances', []).append({
                'stage_id': stage_id, 'generation': generation, 'revision': self.lesson()['revision'],
                'accepted_at': datetime.now(timezone.utc).isoformat(),
                'reason': 'Pianist chose the next stage by self-assessment.'})
            with self.profile_store.transaction():
                self._complete_stage(profile, current, manual=True)
                self.save(profile)
            self.pending = time.time()+REVIEW_PAUSE_SECONDS if profile['config']['auto_continue'] and self._learning_state(profile)[2] else None
            return self.snapshot()

    def pause(self):
        with self.lock:
            self.pending = None
            return self.finish(aborted=True) if self.active else self.snapshot()

    def restart(self):
        with self.lock:
            if self.active:
                raise ValueError('Pause the attempt before restarting.')
            self.pending = None
            self.review_target = None
            p = self.profile()
            p.update(stage_index=0, streak=0, completed=[], generation=p['generation']+1, automatic_completed={}, manual_streak=False)
            p.pop('relearning', None)
            self.save(p)
            return self.snapshot()

    def variant(self, note_id, action, pitch, reason, *, correction=False, spelling=None):
        with self.lock:
            if self.active:
                raise ValueError('Finish or pause before changing reference notes or personal rules.')
            all_notes = {n['id']: n for hand in ('right', 'left')
                         for staff in reference_groups(self.lesson(), self.lesson()['measures'][0]['number'], self.lesson()['measures'][-1]['number'], hand=hand) for g in staff for n in g['notes']}
            note = all_notes.get(note_id)
            if not note:
                raise ValueError('Unknown note occurrence in this edition revision.')
            profile = self.profile()
            collection = 'corrections' if correction else 'variants'
            if correction and any(v['note_id'] == note_id for v in profile['variants']):
                raise ValueError('Revoke the personal rule for this note before correcting its reference.')
            if action == 'revoke' and not any(v['note_id'] == note_id for v in profile[collection]):
                return self.snapshot()
            self.pending = None
            self.review_target = None
            profile[collection] = [v for v in profile[collection] if v['note_id'] != note_id]
            if action != 'revoke':
                profile[collection].append({'note_id': note_id, 'action': action,
                    'pitch': note['pitch'] if correction and action == 'omit' else pitch,
                    'reason': reason, 'measure': note['measure'], 'staff': note['staff'],
                    'original_pitch': note['pitch'], 'kind': 'correction' if correction else 'personal',
                    'spelling': spelling})
            # Retain earlier unaffected progress; recheck the changed chunk and
            # every cumulative stage that depends on it. Historical MIDI is kept.
            sequence = stages(profile['chunks'], self.lesson())
            affected = next(i for i, t in enumerate(sequence) if t['start'] <= note['measure'] <= t['end'])
            progress_by_hand = {**profile['hand_progress'], profile['hand']: profile}
            for hand, progress in progress_by_hand.items():
                if hand != 'both' and hand != ('right' if note['staff'] == 1 else 'left'):
                    continue
                progress['stage_index'] = min(progress['stage_index'], affected)
                progress['completed'] = progress['completed'][:progress['stage_index']]
                progress['automatic_completed'] = {stage_id: evidence for stage_id, evidence in progress.get('automatic_completed', {}).items() if stage_id in progress['completed']}
                progress.update(streak=0, manual_streak=False)
            profile['generation'] += 1
            self.save(profile)
            return self.snapshot()

    def correct_note(self, note_id, replacement, reason, action='replace'):
        pitch, spelling = 60, None
        if action == 'replace':
            match = re.fullmatch(r'([A-Ga-g])([#b♯♭♮]?)(-?\d)', replacement.strip())
            if not match:
                raise ValueError('Enter a note such as E5, Eb5 or F#4.')
            step, accidental, octave = match.groups()
            alter = 1 if accidental in ('#', '♯') else -1 if accidental in ('b', '♭') else 0
            step, octave = step.upper(), int(octave)
            pitch = 12*(octave+1) + {'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[step] + alter
            if not 0 <= pitch <= 127:
                raise ValueError('That note is outside the MIDI range.')
            spelling = {'step': step, 'alter': alter, 'octave': octave}
        return self.variant(note_id, action, pitch, reason, correction=True, spelling=spelling)

    def live_staves(self, attempt_id, show_expected=True, first_measure=None):
        from .learning_staves import LiveStaffMatcher, played_only
        with self.lock:
            if not self.automatic_ready():
                raise ValueError('The digital draft needs full Paderewski review before staff comparison. Use the source scan.')
            rows = self.store.query('SELECT * FROM learning_attempts WHERE id=? AND piece_id=?', (attempt_id, self.lesson()['piece_id']))
            if not rows:
                raise ValueError('Learning take not found.')
            row = rows[0]
            if not row['session_id'] or row['revision'] != self.lesson()['revision']:
                raise ValueError('This take has no MIDI or uses a different reference revision.')
            active = bool(self.active and self.active['id'] == attempt_id)
            if active:
                self.recorder.events_ready()
            try:
                observed, _ = self._observed(row['session_id'])
            except OSError as exc:
                raise ValueError('The saved MIDI journal is unavailable.') from exc
            target = json.loads(row['target'])
            expected_visible = bool(show_expected and (not active or target['kind']=='visible' or self.active['assisted']))
            if len(observed) > self.lesson().get('attack_limit', 6000):
                raise ValueError('Take too long for live notation; finish and use a shorter passage.')
            if self.staff_attempt != attempt_id or self.staff_matcher.count > len(observed):
                self.staff_attempt = attempt_id
                self.staff_matcher = LiveStaffMatcher(self.lesson(), target)
            self.staff_matcher.feed(observed[self.staff_matcher.count:])
            projection = self.staff_matcher.comparison(
                not active and row['status']=='evaluated', first_measure, live=active)
            if not expected_visible:
                projection = played_only(projection)
            follow_page = None
            if active and expected_visible and not projection.get('uncertain'):
                measure = self.staff_matcher.follow_measure(advance=target['kind'] == 'visible')
                if measure is not None:
                    follow_page = next((m['pdf_page'] for m in self.lesson()['measures']
                                        if m['number'] == measure), None)
            return {**projection, 'follow_page': follow_page, 'attempt_id': attempt_id, 'active': active,
                    'expected_visible': expected_visible, 'played_attacks': len(observed),
                    'key_fifths': next((m.get('key_fifths', self.lesson().get('key_fifths', 0)) for m in self.lesson()['measures'] if m['number']==projection['first_measure']), self.lesson().get('key_fifths',0)),
                    'notice': 'Live alignment is provisional. Note spacing follows the reference; timing is not graded.' if expected_visible else
                              'Played notes only during hidden recall, using reference rhythm and beaming. Alignment is provisional; upcoming notes stay hidden.'}

    def tick(self):
        with self.lock:
            if self.error:
                return
            if (self.pending or self.active) and time.monotonic()-self.last_frontend > 15:
                self.pause()
                return
            if self.pending and time.time() >= self.pending:
                self.pending = None
                self.start()
                return
            if not self.active:
                return
            if self.recorder.active != self.active['session_id']:
                self.finish(aborted=True)
                return
            if not self.automatic_ready():
                return
            config = self.active['target']['config']
            retry_enabled = self._auto_retry(self.active['target'])
            if not config['auto_finish'] and not retry_enabled:
                return
            # The writer is authoritative. Flush pending writes before reading;
            # never take notes from the lossy live-recognition queue.
            if not self.recorder.events_ready():
                return
            with self.recorder.input_lock:
                notes_down = any(self.recorder.notes.values())
            observed, events = self._observed(self.active['session_id'])
            if retry_enabled and len(observed) <= self.lesson().get('attack_limit', 6000):
                self.restart_matcher.feed(observed[self.restart_matcher.count:])
                if self.restart_matcher.mistaken and self.active['target']['kind'] == 'review':
                    self.active['mistake_detected'] = True
                    self.active['mistake_measure'] = self.restart_matcher.retake_measure
                if (self.restart_matcher.mistaken and not notes_down and not self.recorder.error
                        and not any(e.get('kind') == 'capture_loss' for e in events)):
                    self.restart_take(self.active['id'], automatic=True)
                    return
            if not config['auto_finish']:
                return
            if len(observed) < self.minimum_attacks:
                return
            if len(observed) != self.last_count:
                self.last_count = len(observed)
                self.last_evaluation = evaluate(self.lesson(), self.active['target'], observed, self.active['target']['variants'])
                self.completion_at = time.monotonic() if self.last_evaluation['passed'] else None
            if self.completion_at and not notes_down and time.monotonic()-self.completion_at >= 1.5:
                self.finish()


class LearningSelection:
    """One active lesson per application, with independent saved profiles."""

    def __init__(self, store, recorder, *, profile_store=None, source=None, pieces=BUNDLES,
                 config_defaults=DEFAULTS, auto_continue_reviews_and_peeks=False, desktop_plan=False):
        self.store, self.recorder = store, recorder
        self.profile_store = profile_store or store
        self.config_defaults = config_defaults
        self.desktop_plan = desktop_plan
        self.auto_continue_reviews_and_peeks = auto_continue_reviews_and_peeks
        self.source = source
        self.pieces = dict(pieces) if isinstance(pieces, dict) else pieces
        if desktop_plan and isinstance(self.pieces,dict):
            self.pieces.update(dict.fromkeys(store.setting("studio_lesson_ids", [])))
        self.lock = threading.RLock()
        selected = self.profile_store.setting('learning_piece', 'e25-1')
        if selected not in self.pieces:
            selected = next(iter(pieces))
        self.current = self.controller(selected)
        self.controllers = {selected: self.current}

    def controller(self, piece):
        return Learning(self.store, self.recorder, piece, profile_store=self.profile_store,
                        source=self.source, config_defaults=self.config_defaults,
                        auto_continue_reviews_and_peeks=self.auto_continue_reviews_and_peeks,
                        desktop_plan=self.desktop_plan)

    def select(self, piece):
        if piece not in self.pieces:
            raise ValueError('No approved lesson exists for this piece.')
        with self.lock:
            if self.current.piece_id != piece:
                self.current.pause()
                if piece not in self.controllers:
                    self.controllers[piece] = self.controller(piece)
                self.current = self.controllers[piece]
            self.profile_store.set_setting('learning_piece', piece)
            return self.current
