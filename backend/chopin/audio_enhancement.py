"""Offline, non-destructive listening copies of finished acoustic recordings."""

import json
import logging
from contextlib import ExitStack
from pathlib import Path
from time import monotonic

from .platform.files import LOCAL_FILES, staging_path

log = logging.getLogger(__name__)


def recording_path(root, result):
    """Recognize microphone alternatives that were recorded, including old jobs."""
    if not isinstance(result, dict):
        return None
    name = result.get('filename')
    if name and Path(name).name == name and (
        result.get('capture_device') or result.get('engine') == 'AP-470 imported WAV'
    ):
        return root / 'audio' / name
    return None


def enhancement_target(source):
    return source.with_name(source.name + '.enhanced-v1.flac')


def enhanced_path(source):
    if source is None:
        return None
    target = enhancement_target(source)
    try:
        if target.stat().st_mtime_ns >= source.stat().st_mtime_ns:
            return target
    except FileNotFoundError:
        pass
    return None


def enhancement_files(source):
    """Include older derivatives and interrupted writes when deleting a source."""
    return [
        *source.parent.glob(source.name + '.enhanced-v*.flac'),
        *source.parent.glob('.' + source.name + '.enhanced-v*-*.flac'),
    ]


def delete_enhancements(source):
    for path in enhancement_files(source):
        path.unlink(missing_ok=True)


def remove_interrupted_writes(root):
    for directory in (root / 'sessions', root / 'audio'):
        pattern = '*/.*.enhanced-v*-*.flac' if directory.name == 'sessions' else '.*.enhanced-v*-*.flac'
        for path in directory.glob(pattern):
            path.unlink(missing_ok=True)


def enhancement_status(url, source):
    if enhanced_path(source):
        return {'enhanced_url': url + '?variant=enhanced'}
    if source is not None and source.is_file():
        return {'enhancement_pending': True}
    return {}


def playback_source(label, url, source):
    return {'label': label, 'url': url, **enhancement_status(url, source)}


def _filtered_blocks(source, cancelled):
    import numpy as np
    from scipy.signal import butter, sosfilt, sosfilt_zi

    source.seek(0)
    # Below the piano's 27.5 Hz A0 fundamental. Gently attenuate sub-bass
    # rumble and remove DC without a gate, compressor or stereo downmix.
    sos = butter(2, 20, 'highpass', fs=source.samplerate, output='sos')
    initial = sosfilt_zi(sos)[:, :, None]
    state = None
    for block in source.blocks(blocksize=65536, dtype='float64', always_2d=True):
        if cancelled():
            raise InterruptedError
        if state is None:
            state = initial * block[0][None, None, :]
        filtered, state = sosfilt(sos, block, axis=0, zi=state)
        yield filtered


def enhance_file(source, lock, *, files=LOCAL_FILES, cancelled=lambda: False):
    """Return whether a copy was published. Do the slow work outside the store lock."""
    import numpy as np
    import soundfile as sf

    with ExitStack() as staging:
        try:
            with lock:
                if cancelled() or not source.is_file() or enhanced_path(source):
                    return False
                original = source.stat()
                target = enhancement_target(source)
                staged = staging.enter_context(staging_path(files, target, suffix='.flac'))
            with sf.SoundFile(source) as audio:
                if not audio.frames:
                    raise ValueError('Saved audio is empty')
                peak = max(float(np.max(np.abs(block))) for block in _filtered_blocks(audio, cancelled))
                # Raise quiet recordings by at most 6 dB, with 1 dB of peak headroom.
                # Do not boost nearly silent inputs. One gain for the entire recording.
                boost = 10 ** (6 / 20) if peak >= 10 ** (-45 / 20) else 1
                gain = min(boost, 10 ** (-1 / 20) / peak) if peak else 1
                with sf.SoundFile(
                    staged, 'w', samplerate=audio.samplerate, channels=audio.channels,
                    format='FLAC', subtype='PCM_24',
                ) as output:
                    for block in _filtered_blocks(audio, cancelled):
                        output.write(block * gain)
                    if output.frames != audio.frames:
                        raise ValueError('Enhancement ended before the last audio frame')
            with staged.open('rb') as stream:
                files.sync(stream)
            with lock:
                if cancelled() or not source.is_file():
                    return False
                current = source.stat()
                if (current.st_ino, current.st_size, current.st_mtime_ns) != (
                    original.st_ino, original.st_size, original.st_mtime_ns
                ):
                    return False
                files.replace(staged, target)
                files.sync_directory(target.parent)
                return True
        except FileNotFoundError:
            if source.exists() and staged.exists():
                raise
            return False  # Audio cleanup may have removed the source and staging file.


def saved_sources(root, query):
    from .microphone import metadata

    for row in query("""SELECT id FROM sessions
        WHERE status IN ('saved','imported','recovered','incomplete')
        AND source<>'score_certification' ORDER BY started DESC"""):
        folder = root / 'sessions' / row['id']
        try:
            info = metadata(folder)
        except (OSError, ValueError):
            log.warning('Could not read microphone metadata for %s', row['id'])
            continue
        if info and (name := info.get('filename', 'microphone.flac')) and Path(name).name == name:
            yield folder / name
    for row in query("""SELECT jobs.result FROM jobs
        JOIN sessions ON sessions.id=json_extract(jobs.result,'$.session_id')
        WHERE jobs.kind='render' AND jobs.status='done'
        AND sessions.status IN ('saved','imported','recovered','incomplete')
        ORDER BY jobs.created DESC"""):
        if source := recording_path(root, json.loads(row['result'])):
            yield source


def enhance_saved(root, query, lock, *, files=LOCAL_FILES, cancelled=lambda: False, retry=None):
    """Run one serial pass. Failures leave original playback available."""
    retry = {} if retry is None else retry
    counts = {'created': 0, 'already_enhanced': 0, 'failed': 0}
    for source in saved_sources(root, query):
        if cancelled():
            break
        if retry.get(source, 0) > monotonic():
            continue
        try:
            if enhanced_path(source):
                counts['already_enhanced'] += 1
            elif enhance_file(source, lock, files=files, cancelled=cancelled):
                counts['created'] += 1
            retry.pop(source, None)
        except InterruptedError:
            break
        except (OSError, RuntimeError, ValueError):
            counts['failed'] += 1
            retry[source] = monotonic() + 60
            log.exception('Could not enhance saved recording %s', source.name)
    return counts


def main():
    import argparse
    import fcntl
    import sqlite3
    import threading
    from contextlib import closing

    from .platform.linux.paths import data_root

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=data_root())
    root = parser.parse_args().data_dir.resolve()
    database = root / 'studio.sqlite3'
    if not database.is_file():
        parser.error('No existing Chopin Studio database at the chosen data directory')
    logging.basicConfig(level=logging.INFO)
    with (root / 'backend.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, 'Chopin Studio is already running for this data directory.\n')
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row

            def query(sql):
                return db.execute(sql).fetchall()

            remove_interrupted_writes(root)
            counts = enhance_saved(root, query, threading.Lock())
            print(json.dumps(counts))
            return bool(counts['failed'])


if __name__ == '__main__':
    raise SystemExit(main())
