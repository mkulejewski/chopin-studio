"""Private storage and endpoints for the separate Linux analytical build."""

import argparse
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StrictBool

Panel = Literal[
    'practice', 'practice-passage', 'practice-recall', 'learning', 'learning-review',
    'library-scores', 'library-recordings', 'library-digitization', 'library-details',
    'sessions', 'session-details', 'audio-cleanup', 'analysis', 'take-analysis',
    'progress', 'piece-progress', 'problem-progress', 'certification', 'reference',
    'settings', 'stop', 'edit', 'shutdown',
]
Action = Literal[
    'nav-practice', 'nav-learning', 'nav-library', 'nav-sessions', 'nav-analysis', 'nav-progress',
    'settings', 'dismiss-dialog', 'record', 'stop', 'save', 'keep-recording', 'choose-score',
    'score', 'clear-score', 'show-controls', 'hide-controls', 'open-lesson', 'library-scores',
    'library-recordings', 'library-digitization', 'library-filters', 'open-sessions', 'session',
    'all-sessions', 'open-analysis', 'select-analysis', 'audio-cleanup', 'edit-timeline',
    'piece-progress', 'next-page', 'previous-page', 'review-options', 'review-select-chunk',
    'review-include-current', 'review-selected', 'review-all-passages', 'review-passage',
    'review-last-page', 'review-learned', 'review-expanding', 'review-chunk', 'review-start-take',
    'review-return', 'review-return-chunk', 'learning-start', 'learning-finish', 'learning-pause',
    'learning-restart', 'review-retake', 'review-restart', 'other',
]
Task = Literal[
    'open-practice-score', 'open-learning', 'open-take-analysis', 'save-recording',
    'open-review', 'start-review-take', 'return-to-learning',
]
HISTORY_LIMIT = 500


class Payload(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Preference(Payload):
    enabled: StrictBool


class Journey(Payload):
    task: Task
    presses: Annotated[int, Field(strict=True, gt=0, le=10_000)]
    changes: Annotated[int, Field(strict=True, ge=0, le=10_000)]
    screens: Annotated[list[Panel], Field(min_length=1, max_length=12)]
    controls: Annotated[list[Action], Field(min_length=1, max_length=12)]


class Batch(Payload):
    generation: Annotated[int, Field(strict=True, ge=1, le=2**53-1)]
    actions: dict[Action, Annotated[int, Field(strict=True, gt=0, le=10_000)]]
    panels: dict[Panel, Annotated[int, Field(strict=True, gt=0, le=60_000)]]
    journeys: Annotated[list[Journey], Field(max_length=40)]


class UsageStudy:
    def __init__(self, root: Path):
        self.path = root / 'usage-study.sqlite3'

    @contextmanager
    def _transaction(self, *, write=False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, isolation_level=None)
        try:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 0 and write:
                db.execute('CREATE TABLE state (enabled INTEGER NOT NULL, generation INTEGER NOT NULL)')
                db.execute('INSERT INTO state VALUES (0, 0)')
                for table in ('actions', 'panels'):
                    db.execute(f'CREATE TABLE {table} (name TEXT PRIMARY KEY, total INTEGER NOT NULL)')
                db.execute('CREATE TABLE journeys (id INTEGER PRIMARY KEY, task TEXT NOT NULL, '
                           'presses INTEGER NOT NULL, changes INTEGER NOT NULL, screens TEXT NOT NULL, '
                           'controls TEXT NOT NULL)')
                db.execute('PRAGMA user_version = 1')
            elif version not in (0, 1):
                raise ValueError('Unsupported local usage history version')
            yield db
            db.commit()
        finally:
            db.close()

    @staticmethod
    def _state(db: sqlite3.Connection) -> dict:
        if db.execute('PRAGMA user_version').fetchone()[0] == 0:
            return {'enabled': False, 'generation': 0}
        enabled, generation = db.execute('SELECT enabled, generation FROM state').fetchone()
        return {'enabled': bool(enabled), 'generation': generation}

    def state(self) -> dict:
        if not self.path.exists():
            return {'enabled': False, 'generation': 0}
        with self._transaction() as db:
            return self._state(db)

    def set_enabled(self, enabled: bool) -> dict:
        if enabled:
            self.path.touch(mode=0o600, exist_ok=True)
        elif not self.path.exists():
            return self.state()
        with self._transaction(write=True) as db:
            db.execute('UPDATE state SET enabled=?, generation=generation+1 WHERE enabled != ?', (enabled, enabled))
            return self._state(db)

    def clear(self) -> dict:
        if not self.path.exists():
            return self.state()
        with self._transaction(write=True) as db:
            db.execute('PRAGMA secure_delete = ON')
            for table in ('actions', 'panels', 'journeys'):
                db.execute(f'DELETE FROM {table}')
            db.execute('UPDATE state SET generation=generation+1')
            return self._state(db)

    def add(self, batch: Batch) -> dict:
        if not self.path.exists():
            return self.state()
        with self._transaction(write=True) as db:
            state = self._state(db)
            if not state['enabled'] or state['generation'] != batch.generation:
                return state
            for table, totals in (('actions', batch.actions), ('panels', batch.panels)):
                db.executemany(f'INSERT INTO {table} VALUES (?, ?) ON CONFLICT(name) '
                               'DO UPDATE SET total=total+excluded.total', totals.items())
            if batch.journeys:
                db.executemany('INSERT INTO journeys (task, presses, changes, screens, controls) VALUES (?, ?, ?, ?, ?)', [
                    (item.task, item.presses, item.changes, ','.join(item.screens), ','.join(item.controls))
                    for item in batch.journeys
                ])
                db.execute('DELETE FROM journeys WHERE id <= (SELECT max(id) FROM journeys) - ?', (HISTORY_LIMIT,))
            return state

    def report(self) -> dict:
        report = {'actions': {}, 'panels': {}, 'tasks': {}}
        if not self.path.exists():
            return report
        with self._transaction() as db:
            if self._state(db)['generation'] == 0:
                return report
            for table in ('actions', 'panels'):
                report[table] = dict(db.execute(f'SELECT name, total FROM {table} ORDER BY total DESC, name'))
            journeys = defaultdict(list)
            for task, presses, changes, screens, controls in db.execute(
                    'SELECT task, presses, changes, screens, controls FROM journeys ORDER BY id'):
                journeys[task].append((presses, changes, screens, controls))
        for task, rows in journeys.items():
            routes = Counter((screens, controls) for _, _, screens, controls in rows).most_common(3)
            report['tasks'][task] = {
                'completed': len(rows),
                'median_presses': median(presses for presses, _, _, _ in rows),
                'median_changes': median(changes for _, changes, _, _ in rows),
                'paths': [{'screens': screens.split(','), 'controls': controls.split(','), 'count': count}
                          for (screens, controls), count in routes],
            }
        return report


def router(root: Path):
    study = UsageStudy(root)
    routes = APIRouter(prefix='/api/usage-study', include_in_schema=False)
    routes.get('')(study.state)
    routes.get('/report')(study.report)
    routes.delete('/history')(study.clear)
    routes.post('/batch')(study.add)

    @routes.put('')
    def configure(preference: Preference):
        return study.set_enabled(preference.enabled)

    return routes


def main():
    from .paths import data_root

    parser = argparse.ArgumentParser(description='Control the local Chopin Studio Linux usage study')
    parser.add_argument('action', choices=('enable', 'pause', 'status'))
    action = parser.parse_args().action
    root = data_root()
    if action == 'enable':
        root.mkdir(parents=True, exist_ok=True)
    study = UsageStudy(root)
    state = study.state() if action == 'status' else study.set_enabled(action == 'enable')
    print('Local usage study: ' + ('enabled' if state['enabled'] else 'paused or off'))


if __name__ == '__main__':
    main()
