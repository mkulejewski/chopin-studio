#!/usr/bin/env python3
"""Desktop entry point: one backend, independent of browser lifetime."""
import argparse
from contextlib import closing
import errno
import fcntl
import hashlib
from http.client import HTTPConnection, HTTPException
import json
import os
import shutil
from pathlib import Path
import socket
import subprocess
import sys
import time
import webbrowser

from chopin.platform.linux.desktop import STUDIO_TITLE, USAGE_STUDY_TITLE
from chopin.platform.linux.frontend_update import apply_pending_frontend, queue_frontend_rebuild
from chopin.platform.linux.paths import data_identity, data_root, state_root


DEFAULT_PORT = 8765
# Browser test configurations reserve 8766–8768.
DEFAULT_PORTS = (DEFAULT_PORT, 8780, 8781, 8782, 8783)
USAGE_STUDY_BUNDLE = Path('frontend/dist-usage-study')


def studio_windows(wmctrl, title=STUDIO_TITLE):
    """Identify only this localhost app window, never ordinary Chrome tabs."""
    try:
        result = subprocess.run([wmctrl, '-lx'], capture_output=True, text=True, timeout=1)
    except (OSError, subprocess.TimeoutExpired):
        return []
    windows = []
    for line in result.stdout.splitlines():
        fields = line.split(None, 4)
        if (len(fields) == 5 and fields[2].lower().startswith('127.0.0.1.')
                and fields[4] == title):
            windows.append(fields[0])
    return windows


def maximize_frontend(wmctrl, previous, title=STUDIO_TITLE):
    # Chrome can forward --app to an existing browser and ignore startup flags.
    # Prefer a newly created app window; reuse an existing one only after waiting.
    target = None
    for _ in range(20):
        windows = studio_windows(wmctrl, title)
        fresh = [ident for ident in windows if ident not in previous]
        if fresh:
            target = fresh[-1]
            break
        time.sleep(.2)
    if target is None:
        windows = studio_windows(wmctrl, title)
        target = windows[-1] if windows else None
    if target:
        # Repeat after window creation settles in case Chrome restores old bounds.
        for attempt in range(2):
            try:
                subprocess.run([wmctrl, '-ir', target, '-b', 'add,maximized_vert,maximized_horz'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                return
            if attempt == 0:time.sleep(.25)


def frontend_url(port=DEFAULT_PORT, *, usage_study=False):
    # A restored Chrome app window can keep the previous entry page. Give each
    # built interface its own URL; the Vite asset names already contain hashes.
    bundle = USAGE_STUDY_BUNDLE if usage_study else Path('frontend/dist')
    index = Path(__file__).resolve().parents[1] / bundle / 'index.html'
    url = f'http://127.0.0.1:{port}/?desktop=1'
    try:
        build = hashlib.sha256(index.read_bytes()).hexdigest()[:12]
    except OSError:
        return url
    return f'{url}&build={build}'


def open_frontend(fullscreen=False, *, port=DEFAULT_PORT, usage_study=False):
    url = frontend_url(port, usage_study=usage_study)
    browser = next((shutil.which(x) for x in ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable') if shutil.which(x)), None)
    if browser:
        options = ['--start-fullscreen'] if fullscreen else ['--start-maximized']
        wmctrl = shutil.which('wmctrl') if os.environ.get('DISPLAY') and not fullscreen else None
        title = USAGE_STUDY_TITLE if usage_study else STUDIO_TITLE
        previous = set(studio_windows(wmctrl, title)) if wmctrl else set()
        subprocess.Popen([browser, *options, '--app=' + url], start_new_session=True)
        if wmctrl:maximize_frontend(wmctrl, previous, title)
    else:
        webbrowser.open(url)


def studio_mode(port, instance_id):
    try:
        with closing(HTTPConnection('127.0.0.1', port, timeout=1)) as connection:
            connection.request('GET', '/api/status')
            response = connection.getresponse()
            if response.status != 200:
                return None
            reported_id = response.getheader('X-Chopin-Data-Identity')
            if reported_id is not None or port != DEFAULT_PORT:
                if reported_id != instance_id:
                    return None
                return 'usage-study' if response.getheader('X-Chopin-Usage-Study') == '1' else 'standard'
            # A pre-update backend can still be running on the original port.
            data = json.load(response)
            if isinstance(data, dict) and {'active', 'pedals', 'shutting_down'} <= data.keys():
                return 'standard'
    except (OSError, HTTPException, ValueError):
        return None


def ensure_backend(root, log, ports, *, skip_frontend_rebuild=False, usage_study=False):
    instance_id = data_identity(root / data_root())
    requested_mode = 'usage-study' if usage_study else 'standard'
    # Reuse the running service even if an earlier port has since become free.
    for port in ports:
        if running_mode := studio_mode(port, instance_id):
            if running_mode == requested_mode:
                return port
            raise RuntimeError('Shut down the current Chopin Studio instance before switching builds')

    study_bundle = root / USAGE_STUDY_BUNDLE
    if usage_study and not (study_bundle / 'index.html').is_file():
        raise RuntimeError('Build the analytical frontend with scripts/test-capped pnpm --dir frontend build:usage-study')

    for port in ports:
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind(('127.0.0.1', port))
                listener.listen()
            except OSError as exc:
                if exc.errno == errno.EADDRINUSE:
                    continue
                raise

            if not skip_frontend_rebuild and not usage_study:
                apply_pending_frontend(root, log)

            # Keep the port reserved until the backend takes over the socket.
            fd = listener.fileno()
            env = {
                **os.environ,
                'CHOPIN_DESKTOP_LAUNCH': '1',
                'CHOPIN_PORT': str(port),
                'CHOPIN_LISTEN_FD': str(fd),
            }
            if usage_study:
                env['CHOPIN_USAGE_STUDY_DIST'] = str(study_bundle)
            else:
                env.pop('CHOPIN_USAGE_STUDY_DIST', None)
            with log.open('a') as output:
                print(f'Starting Chopin Studio on 127.0.0.1:{port}', file=output, flush=True)
                process = subprocess.Popen(
                    [str(root / '.venv/bin/python'), '-m', 'chopin'], cwd=root,
                    stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
                    pass_fds=(fd,), env=env,
                )

        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError(f'The backend exited during startup (code {process.returncode})')
            if studio_mode(port, instance_id) == requested_mode:
                return port
            time.sleep(.25)
        raise RuntimeError(f'The backend did not become ready on port {port}')

    port_list = ', '.join(map(str, ports))
    raise RuntimeError(f'All requested local ports are in use ({port_list})')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fullscreen', action='store_true')
    parser.add_argument('--no-browser', action='store_true')
    frontend = parser.add_mutually_exclusive_group()
    frontend.add_argument('--queue-frontend-rebuild', action='store_true',
                          help='queue a capped frontend rebuild for the next cold launch and exit')
    frontend.add_argument('--skip-frontend-rebuild', action='store_true',
                          help='use the installed frontend for this launch and keep any rebuild queued')
    frontend.add_argument('--usage-study', action='store_true', help='launch the separate Linux analytical build')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.queue_frontend_rebuild:
        try:
            queue_frontend_rebuild(root)
        except OSError as exc:
            print(f'Could not queue the frontend rebuild: {exc}', file=sys.stderr)
            return 1
        print('Frontend rebuild queued for the next launch after Chopin Studio is stopped.')
        return 0
    ports = DEFAULT_PORTS
    if 'CHOPIN_PORT' in os.environ:
        try:
            port = int(os.environ['CHOPIN_PORT'])
        except ValueError:
            parser.error('CHOPIN_PORT must be an integer from 1 to 65535')
        if not 1 <= port <= 65535:
            parser.error('CHOPIN_PORT must be an integer from 1 to 65535')
        ports = (port,)

    state = state_root()
    log = state / 'launcher.log'
    # Launcher lock avoids two simultaneous desktop clicks spawning competing services.
    try:
        state.mkdir(parents=True, exist_ok=True)
        with (state / 'launcher.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            port = ensure_backend(root, log, ports, skip_frontend_rebuild=args.skip_frontend_rebuild,
                                  usage_study=args.usage_study)
    except (OSError, RuntimeError) as exc:
        message = f'Chopin Studio could not start. {exc}. See {log}.'
        print(message, file=sys.stderr)
        if not args.no_browser and (zenity := shutil.which('zenity')):
            subprocess.run([zenity, '--error', '--text', message], check=False)
        return 1
    if not args.no_browser:
        open_frontend(args.fullscreen, port=port, usage_study=args.usage_study)
    return 0

if __name__=='__main__':sys.exit(main())
