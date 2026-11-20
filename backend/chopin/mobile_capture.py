"""In-memory implementation of the recorder's authoritative event boundary."""

from datetime import datetime, timezone
import time
import uuid

from .recorder import Recorder

MAX_EVENTS = 50_000
MAX_SESSION_SECONDS = 3600


class MobileRecorder(Recorder):
    retains_history = False
    publishes_live = False

    def __init__(self, store, event_limit=MAX_EVENTS):
        super().__init__(store)
        self.event_limit = event_limit
        self.flush_input = None
        self.takes = {}
        self.batch = []
        self.durations = {}

    def recover(self):
        # Nothing from an earlier process may be opened.
        pass

    def start(self, *, midi_enabled=True, microphone_enabled=False, source='live'):
        with self.lock:
            if self.active or self.saving:
                raise ValueError('A recording is already active.')
            if not midi_enabled or microphone_enabled:
                raise ValueError('Phone capture requires MIDI.')
            ident = uuid.uuid4().hex
            started = datetime.now(timezone.utc).isoformat()
            if not self.device_connected:
                raise ValueError('Connect and select a MIDI input first.')
            self.store.execute('INSERT INTO sessions(id,name,started,status,source) VALUES(?,?,?,?,?)',
                               (ident, 'Current take', started, 'recording', source))
            with self.input_lock:
                if not self.device_connected:
                    self.store.execute('DELETE FROM sessions WHERE id=?', (ident,))
                    raise ValueError('MIDI input disconnected before capture could start.')
                self.batch = []
                self.events = 0
                self.error = None
                self._capture_total = 0
                self.epoch = time.monotonic_ns()
                self.active = ident
            return ident

    def _enqueue(self, event):
        message = event.get('message')
        if not message:
            return
        size = len(message.get('data', ()))
        if (len(self.batch) >= self.event_limit or event['t'] >= MAX_SESSION_SECONDS
                or self._capture_total + size > MAX_EVENTS):
            self.error = 'Temporary capture limit reached. The take is incomplete.'
            return
        self._capture_total += size
        self.batch.append(event)
        self.events += 1

    def stop(self):
        with self.lock:
            if self.flush_input and not self.flush_input():
                self.input_failed("MIDI ended before input could drain")
            with self.input_lock:
                ident = self.active
                if not ident:
                    raise ValueError('No session is recording.')
                self.active = None
                duration = (time.monotonic_ns() - self.epoch) / 1e9
                self.takes[ident] = self.batch
                self.durations[ident] = duration
                self.batch = []
            self.store.execute('UPDATE sessions SET status=?,duration=?,events=?,error=? WHERE id=?',
                               ('incomplete' if self.error else 'saved', duration, self.events, self.error, ident))
            return ident

    def device_status(self, port, *, connected, error=None):
        super().device_status(port, connected=connected, error=error)
        if not connected:
            with self.input_lock:
                self.notes.clear()
                self.pedals = dict.fromkeys(self.pedals, 0)
                if not self.error:
                    self.input_failed('MIDI device disconnected')

    def events_ready(self):
        return True

    def read_events(self, ident):
        with self.input_lock:
            return list(self.batch if ident == self.active else self.takes.get(ident, []))

    def prune(self, keep):
        for ident in set(self.takes) - set(keep):
            del self.takes[ident], self.durations[ident]
            self.store.execute('DELETE FROM learning_attempts WHERE session_id=?', (ident,))
            self.store.execute('DELETE FROM sessions WHERE id=?', (ident,))

    def status(self):
        with self.input_lock:
            return {'active': self.active, 'duration': (time.monotonic_ns()-self.epoch)/1e9 if self.active else 0,
                    'events': self.events, 'error': self.error, 'notes': dict(self.notes),
                    'pedals': dict(self.pedals), 'recent': list(self.recent)}

    def discard(self):
        with self.lock, self.input_lock:
            self.active = None
            self.batch.clear()
            self.takes.clear()
            self.durations.clear()
            self.recent.clear()
            self.notes.clear()
            self.event_times.clear()
            self.learning_pedal_commands.clear()
            self.store.execute('DELETE FROM learning_attempts')
            self.store.execute('DELETE FROM sessions')
