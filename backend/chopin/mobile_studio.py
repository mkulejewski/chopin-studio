"""The offline phone host for the shared Learning, MIDI and recognition services."""

from functools import lru_cache
import json
from pathlib import Path
import time

from .learning import LearningSelection
from .learning_definition import DEFAULTS, HANDS, lesson
from .learning_profiles import load_profile, save_profile
from .learning_score import attack_score_xml
from .learning_transfer import chunk_flags, export_progress, merge_progress
from .midi_input import MidiInput
from .mobile_capture import MAX_SESSION_SECONDS, MobileRecorder
from .mobile_content import MobileSource
from .mobile_midi import AndroidInput
from .mobile_practice import analyse, practice_recognizer
from .store import Store

MOBILE_ROUTINE_DEFAULTS = {**DEFAULTS, 'review_measure_retry': True}


class MobileStudio:
    def __init__(self, root, snapshot, transport=None, *, event_limit=50_000):
        self.source = MobileSource(snapshot)
        catalogue = [(piece, lesson(piece)['title']) for piece in self.source.entries]
        self.persistent = Store(Path(root), catalogue=catalogue)
        self.volatile = Store(Path(root), memory=True, catalogue=catalogue)
        self.recorder = MobileRecorder(self.volatile, event_limit)
        self.transport = transport
        self.input = MidiInput(self.recorder, AndroidInput(transport)) if transport else None
        self.practice_result = None
        self.practice_live = None
        self.practice_last_at = 0
        self.practice_takes = []
        self.workspace = 'home'
        self.review_preview = False
        self.pedal_owner = 'android-learning'
        self.pedal_since = 0
        self.pedal_enabled = False
        self.foreground = False
        self._recognizer = None

        for piece, entry in self.source.entries.items():
            bundle = lesson(piece)
            key = 'mobile_profile_fingerprint:' + piece
            previous = self.persistent.setting(key)
            if previous != entry['fingerprint']:
                with self.persistent.transaction():
                    if previous:
                        archive = self.persistent.query('SELECT state FROM learning_profiles WHERE piece_id=?', (piece,))
                        if archive:
                            self.persistent.set_setting(f'mobile_old_profile:{piece}:{previous}', json.loads(archive[0]['state']))
                    self.persistent.execute('DELETE FROM learning_profiles WHERE piece_id=?', (piece,))
                    profile = load_profile(self.persistent, bundle, config_defaults=MOBILE_ROUTINE_DEFAULTS)
                    profile['corrections'] = entry['corrections']
                    save_profile(self.persistent, bundle, profile)
                    self.persistent.set_setting(key, entry['fingerprint'])
        self.learning = LearningSelection(self.volatile, self.recorder, profile_store=self.persistent,
                                          source=self.source, pieces=self.source.entries,
                                          config_defaults=MOBILE_ROUTINE_DEFAULTS)
        if self.input:
            self.volatile.set_setting('preferred_device', self.persistent.setting('preferred_device', ''))
            self.recorder.flush_input = self.input.driver.flush
            self.input.start()

    @property
    def current(self):
        return self.learning.current

    @property
    def recognizer(self):
        if self._recognizer is None:
            self._recognizer = practice_recognizer(self.source)
        return self._recognizer

    def _state(self):
        snap = self.current.snapshot()
        target = snap['target']
        profile = snap['profile']
        active = snap['active']
        evidence = snap['history']
        capture = self.recorder.status()
        if active and target['kind'] != 'visible' and not active['assisted']:
            evidence = []
            capture['recent'] = []
            capture['notes'] = {}
        chunk_statuses = self._chunk_status(snap)
        return {
            'workspace': self.workspace,
            'device': {'connected': self.input.connected if self.input else ('Synthetic MIDI' if self.recorder.device_connected else None),
                       'ports': self.input.devices if self.input else [],
                       'error': self.input.error if self.input else None,
                       'capabilities': self.input.profile(self.input.connected) if self.input and self.input.connected else None},
            'capture': capture, 'practice': self.practice_result, 'live': self.practice_live,
            'practice_takes': self.practice_takes, 'pending': snap['pending_at'] is not None,
            'learning_error': snap['controller_error'],
            'piece': self.current.piece_id,
            'pieces': [{'id': k, 'title': lesson(k)['title'], 'certified': k in self.source.certified}
                       for k in self.source.entries],
            'content': {k: v for k, v in self.source.entries[self.current.piece_id].items() if k != 'corrections'},
            'bundle_version': self.source.version,
            'notice': snap['source_notice'], 'target': target, 'learning_target': snap['learning_target'],
            'hand': profile['hand'], 'config': profile['config'], 'chunks': profile['chunks'],
            'flags': snap['manual_chunks'], 'chunk_statuses': chunk_statuses,
            'progress': snap['progress'], 'streak': profile['streak'],
            'active': {k: active[k] for k in ('id', 'assisted')} if active else None,
            'score_visible': self._visible(snap),
            'review_preview': self.review_preview,
            'expanding_ready': self.current.piece_id == 'e25-1' and snap['automatic_ready']
                and snap['review']['learned_end'] is not None,
            'objective': self.persistent.setting('mobile_objective:' + self.current.piece_id, ''),
            'latest': evidence[0]['result'] if evidence else None,
            'pedal_enabled': self.pedal_enabled,
            'last_transfer': self.persistent.setting('mobile_transfer_status'),
        }

    def _chunk_status(self, snap):
        profile = snap['profile']
        completed = set(profile['completed'])
        hidden = {stage['chunk'] for stage in snap['stages'] if stage['kind'] == 'hidden' and stage['id'] in completed}
        return [{'automatic': index in hidden, **flag} for index, flag in enumerate(snap['manual_chunks'])]

    def _visible(self, snap):
        target, active = snap['target'], snap['active']
        return self.workspace == 'learning' and bool(target) and (
            target['kind'] == 'visible' or (active and active['assisted']) or (self.review_preview and not active))

    @lru_cache(maxsize=32)
    def _measure_score(self, piece, hand, number):
        bundle = lesson(piece)
        entry = self.source.entries[piece]
        measure = next(m for m in bundle['measures'] if m['number'] == number)
        score = {**bundle, 'measures': [measure]}
        return {'number': number, 'xml': attack_score_xml(score, hand=hand, corrections=entry['corrections'], schematic=True)}

    def score(self, target_id, hand, measure=None):
        snap = self.current.snapshot()
        target = snap['target']
        if not self._visible(snap) or target['id'] != target_id or snap['profile']['hand'] != hand:
            raise ValueError('The expected score is concealed for this assignment.')
        chunks = snap['profile']['chunks']
        selection = chunks[target['chunk']] if measure is None else next(
            (chunk for chunk in chunks if chunk['start'] <= measure <= chunk['end']), None)
        if not selection:
            raise ValueError('Choose a measure in the assignment.')
        start = max(selection['start'], target['start'])
        end = min(selection['end'], target['end'])
        if end < start:
            raise ValueError('This chunk is outside the current assignment.')
        return [self._measure_score(self.current.piece_id, hand, number) for number in range(start, end + 1)]

    def _step(self):
        if self.recorder.active:
            hard_stop = (self.recorder.status()['duration'] >= MAX_SESSION_SECONDS
                         or bool(self.recorder.error))
            if hard_stop:
                if not self.recorder.error:
                    self.recorder.input_failed('Maximum temporary take length reached')
                self.stop()
        if self.workspace == 'learning' and self.foreground:
            self.current.last_frontend = time.monotonic()
            if self.pedal_enabled:
                commands = self.recorder.learning_commands(self.pedal_owner, self.pedal_since)['commands']
                for command in commands:
                    self.pedal_since = command['id']
                    target = self.current.snapshot()['target']
                    active = self.current.active
                    if target and self.recorder.device_connected and not self.recorder.error:
                        self.review_preview = False
                        self.current.repeat_from_pedal(self.pedal_owner, command['id'],
                                                       active['id'] if active else None, target['id'])
            self.current.tick()
        if self.workspace == 'practice' and self.recorder.active and time.monotonic() - self.practice_last_at > 2:
            self.practice_last_at = time.monotonic()
            self.practice_live = analyse(self.recognizer, self.recorder.read_events(self.recorder.active)[-2000:], live=True)
        history = self.current.snapshot()['history']
        self.recorder.prune([row['session_id'] for row in history if row['result']][:1])

    def stop(self):
        if self.current.active:
            self.current.pause()
        elif self.recorder.active:
            self.practice_finish()
        else:
            self.current.pending = None

    def practice_finish(self):
        ident = self.recorder.stop()
        result = analyse(self.recognizer, self.recorder.read_events(ident))
        result.update(id=ident, duration=self.recorder.durations[ident], error=self.recorder.error)
        if self.recorder.error:
            result['differences'] = []
            result['recommendation'] = 'Reconnect the instrument and record the passage again.'
        self.practice_takes = [result, *self.practice_takes[:1]]
        self.practice_result = result
        self.practice_live = None

    def _progress(self):
        by_hand = {}
        bundle = self.current.lesson()
        profile = self.current.profile()
        for hand in HANDS:
            selected = {**profile, 'hand': hand}
            evidence = profile if hand == profile['hand'] else profile['hand_progress'].get(hand, {})
            by_hand[hand] = {'stages': evidence.get('stage_index', 0),
                             'flags': chunk_flags(self.persistent, bundle, selected)}
        return by_hand

    def dispatch(self, operation, args):
        if operation == 'state':
            return self._state()
        if operation == 'score':
            return self.score(**args)
        if operation == 'progress':
            return self._progress()
        if operation == 'transfer_saved':
            self.persistent.set_setting('mobile_transfer_status', args['status'])
            return True
        if operation == 'workspace':
            workspace = args['value']
            if workspace not in ('home', 'learning', 'practice', 'progress', 'settings'):
                raise ValueError('Unknown workspace.')
            if self.workspace == 'learning' and workspace != 'learning':
                self.current.pause()
                self._set_pedal(False)
            self.workspace = workspace
        elif operation == 'select':
            if self.recorder.active:
                raise ValueError('Finish the current take before changing the piece.')
            self.learning.select(args['piece'])
            self.review_preview = False
        elif operation == 'device':
            if self.recorder.active:
                raise ValueError('Finish the take before changing the MIDI port.')
            port = args['port']
            if self.input is None or port not in self.input.devices:
                raise ValueError('Choose an available USB MIDI input.')
            self.transport.requestAccess(port)
            self.persistent.set_setting('preferred_device', port)
            self.volatile.set_setting('preferred_device', port)
            self.input.request_reconnect()
        elif operation == 'hand':
            self.current.select_hand(args['hand'])
            self.review_preview = False
        elif operation == 'manual':
            self.current.mark_chunk(args['chunk'], args['learnt'])
        elif operation == 'browse':
            if self.current.active:
                raise ValueError('Finish the current attempt before changing chunks.')
            profile = self.current.profile()
            index = args['chunk']
            if type(index) is not int or not 0 <= index < len(profile['chunks']):
                raise ValueError('Choose a chunk in the selected lesson.')
            chunk = profile['chunks'][index]
            self.current.pending = None
            self.current.review_target = self.current.review_assignment(profile, chunk['start'], chunk['end'], index)
            self.review_preview = True
        elif operation == 'objective':
            text = args['text']
            if not isinstance(text, str) or len(text) > 240:
                raise ValueError('Use at most 240 characters for your practice objective.')
            self.persistent.set_setting('mobile_objective:' + self.current.piece_id, text.strip())
        elif operation == 'expanding_review':
            self._require_foreground()
            self.review_preview = False
            self.current.review(mode='expanding')
        elif operation == 'resume':
            self.current.leave_review()
            self.review_preview = False
        elif operation == 'practice_start':
            self._require_foreground()
            if self.workspace != 'practice':
                raise ValueError('Open Practice to start a take.')
            self.recorder.start()
            self.practice_live = None
            self.practice_last_at = 0
        elif operation == 'practice_finish':
            if self.current.active:
                raise ValueError('Use Finish in Learning for the current attempt.')
            self.practice_finish()
        elif operation == 'start':
            self._require_foreground()
            self.review_preview = False
            self.current.start()
        elif operation == 'finish':
            self.current.finish()
        elif operation == 'pause':
            self.current.pause()
        elif operation == 'restart':
            self._require_foreground()
            if not self.current.active:
                self.current.start()
            else:
                self.current.restart_take(self.current.active['id'], whole_take=True)
        elif operation == 'peek':
            if not self.current.active:
                raise ValueError('Start recall before consulting the score.')
            self.current.assist()
        elif operation == 'pedal':
            self._set_pedal(args['enabled'])
        elif operation == 'continue':
            if type(args['enabled']) is not bool or self.current.active:
                raise ValueError('Change continuation between attempts.')
            self.current.configure({**self.current.profile()['config'], 'auto_continue': args['enabled']})
        elif operation == 'export':
            doc = export_progress(self.persistent, 'chopin-studio-android')
            return doc
        elif operation == 'import':
            result = merge_progress(self.persistent, args['document'], pieces=self.source.entries,
                                    token=args.get('token'), decisions=args.get('decisions'))
            if args.get('token'):
                self.persistent.set_setting('mobile_transfer_status',
                                            f"Imported {result['compatible']} compatible changes.")
            return result
        else:
            raise ValueError('Unknown phone action.')
        self._step()
        return self._state()

    def _require_foreground(self):
        if not self.foreground:
            raise ValueError('Start the phone recording service first.')

    def _set_pedal(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('Choose a pedal setting.')
        result = self.recorder.learning_pedal_control(self.pedal_owner, enabled)
        self.pedal_enabled = enabled
        self.pedal_since = result['after']

    def service_failed(self):
        self.recorder.input_failed('The recording service encountered an error')
        self.stop()
        self.foreground = False

    def service_state(self):
        self._step()
        return bool(self.recorder.active or self.current.pending)

    def close(self):
        if self.input:
            self.input.close()
        self.recorder.discard()
        self._measure_score.cache_clear()
        self.volatile.db.close()
        self.persistent.db.close()


def create(root, snapshot, transport):
    return MobileStudio(root, json.loads(snapshot), transport)


def call(studio, operation, payload):
    return json.dumps(studio.dispatch(operation, json.loads(payload)), ensure_ascii=False)
