"""Install a queued desktop frontend build at the next cold launch."""

import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


PENDING = '.rebuild-on-startup'
BUILDING = '.rebuild-on-startup.building'
ENTRY_SCRIPT = re.compile(r'<script\b[^>]*\bsrc=["\'](/assets/[\w.-]+\.js)["\']')


def queue_frontend_rebuild(root):
    (root / 'frontend' / PENDING).touch()


def _checkout_backend_running(root):
    for process in Path('/proc').iterdir():
        if not process.name.isdecimal():
            continue
        try:
            args = (process / 'cmdline').read_bytes().split(b'\0')
            if (b'-m', b'chopin') in zip(args, args[1:]) and (process / 'cwd').resolve(strict=True) == root:
                return True
        except (OSError, RuntimeError):
            continue
    return False


def _entry(bundle):
    try:
        match = ENTRY_SCRIPT.search((bundle / 'index.html').read_text())
    except (OSError, UnicodeError):
        return None
    if match:
        script = bundle / match[1].lstrip('/')
        if script.is_file():
            return script.relative_to(bundle)
    return None


def _replace_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.frontend-', delete=False) as handle:
        temporary = Path(handle.name)
    try:
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def _build(root, destination, log):
    if shutil.which('pnpm'):
        command = ['pnpm', '--dir', 'frontend', 'build', '--outDir', str(destination)]
    elif shutil.which('npm'):
        command = ['npm', '--prefix', 'frontend', 'run', 'build', '--', '--outDir', str(destination)]
    else:
        raise RuntimeError('pnpm or npm is needed to rebuild the installed frontend')
    subprocess.run([str(root / 'scripts/test-capped'), *command], cwd=root,
                   stdout=log, stderr=subprocess.STDOUT, check=True)


def apply_pending_frontend(root, log_path):
    frontend = root / 'frontend'
    pending = frontend / PENDING
    building = frontend / BUILDING
    dist = frontend / 'dist'
    if not (pending.exists() or building.exists()):
        return
    with (frontend / '.rebuild-on-startup.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (pending.exists() or building.exists()) or _checkout_backend_running(root):
            return
        with log_path.open('a') as log:
            try:
                # Requests made during this build keep their own marker. A
                # crash leaves the claimed marker for the next launch to retry.
                if pending.exists():
                    pending.replace(building)
                print('Rebuilding the queued Chopin Studio frontend', file=log, flush=True)
                with tempfile.TemporaryDirectory(prefix='chopin-frontend-') as folder:
                    bundle = Path(folder)
                    _build(root, bundle, log)
                    entry = _entry(bundle)
                    if entry is None:
                        raise RuntimeError('the build did not produce a usable index and entry script')
                    if _checkout_backend_running(root):
                        print('A backend started during the build. The update remains queued.', file=log)
                        return
                    for source in bundle.rglob('*'):
                        relative = source.relative_to(bundle)
                        if source.is_file() and relative != Path('index.html'):
                            _replace_file(source, dist / relative)
                    if _checkout_backend_running(root):
                        print('A backend started during asset staging. The update remains queued.', file=log)
                        return
                    _replace_file(bundle / 'index.html', dist / 'index.html')
                    if _entry(dist) != entry:
                        raise RuntimeError('the installed frontend entry did not match the build')
            except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
                print(f'Frontend rebuild is still queued: {error}', file=log)
                if _entry(dist) is None:
                    raise RuntimeError('the queued frontend rebuild failed and there is no usable installed bundle') from error
                print('Starting with the previously installed frontend.', file=log)
                return
            building.unlink()
            print(f'Installed frontend entry {entry}', file=log)
