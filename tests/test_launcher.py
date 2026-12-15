"""Desktop startup and dedicated app window behavior."""
import os
import socket
import subprocess
from types import SimpleNamespace

import pytest

from chopin.platform.linux import frontend_update
from scripts import launch


def test_window_filter_does_not_target_regular_browser_tabs(monkeypatch):
    output = ('0x1 0 google-chrome.Google-chrome host Chopin Studio\n'
              '0x2 0 127.0.0.1.Google-chrome host Other localhost app\n'
              '0x3 0 127.0.0.1.Google-chrome host Chopin Studio\n')
    monkeypatch.setattr(launch.subprocess, 'run', lambda *a, **k: SimpleNamespace(stdout=output))
    assert launch.studio_windows('/usr/bin/wmctrl') == ['0x3']


def test_maximization_prefers_new_app_window_and_reapplies_after_restore(monkeypatch):
    calls=[]
    monkeypatch.setattr(launch, 'studio_windows', lambda *_: ['0xold', '0xnew'])
    monkeypatch.setattr(launch.time, 'sleep', lambda _: None)
    monkeypatch.setattr(launch.subprocess, 'run', lambda cmd, **kwargs: calls.append(cmd))
    launch.maximize_frontend('/usr/bin/wmctrl', {'0xold'})
    assert calls == [['/usr/bin/wmctrl', '-ir', '0xnew', '-b', 'add,maximized_vert,maximized_horz']]*2


def test_reused_window_is_maximized_when_chrome_does_not_create_another(monkeypatch):
    calls=[]
    monkeypatch.setattr(launch, 'studio_windows', lambda *_: ['0xold'])
    monkeypatch.setattr(launch.time, 'sleep', lambda _: None)
    monkeypatch.setattr(launch.subprocess, 'run', lambda cmd, **kwargs: calls.append(cmd))
    launch.maximize_frontend('/usr/bin/wmctrl', {'0xold'})
    assert all(cmd[2] == '0xold' for cmd in calls) and len(calls) == 2


def test_explicit_fullscreen_keeps_its_launch_flag_and_skips_maximize(monkeypatch):
    calls=[]
    monkeypatch.setattr(launch.shutil, 'which', lambda name: '/usr/bin/google-chrome' if name=='google-chrome' else None)
    monkeypatch.setenv('DISPLAY', ':0')
    monkeypatch.setattr(launch.subprocess, 'Popen', lambda cmd, **kwargs: calls.append(cmd))
    monkeypatch.setattr(launch, 'maximize_frontend', lambda *a: (_ for _ in ()).throw(AssertionError('must not maximize fullscreen')))
    launch.open_frontend(fullscreen=True, port=8780)
    assert calls == [['/usr/bin/google-chrome', '--start-fullscreen', '--app=' + launch.frontend_url(8780)]]


def test_default_launch_keeps_maximized_flag_and_applies_window_fallback(monkeypatch):
    launches=[];maximizations=[]
    paths={'google-chrome':'/usr/bin/google-chrome','wmctrl':'/usr/bin/wmctrl'}
    monkeypatch.setattr(launch.shutil,'which',lambda name:paths.get(name))
    monkeypatch.setenv('DISPLAY',':0')
    monkeypatch.setattr(launch,'studio_windows',lambda *_:['0xold'])
    monkeypatch.setattr(launch.subprocess,'Popen',lambda cmd,**kwargs:launches.append(cmd))
    monkeypatch.setattr(launch,'maximize_frontend',lambda wmctrl,previous,title:maximizations.append((wmctrl,previous,title)))
    launch.open_frontend()
    assert launches==[['/usr/bin/google-chrome','--start-maximized','--app=' + launch.frontend_url()]]
    assert maximizations==[('/usr/bin/wmctrl',{'0xold'},'Chopin Studio')]


def test_frontend_url_changes_when_the_built_entry_changes(tmp_path, monkeypatch):
    launcher = tmp_path / 'scripts/launch.py'
    launcher.parent.mkdir()
    index = tmp_path / 'frontend/dist/index.html'
    index.parent.mkdir(parents=True)
    monkeypatch.setattr(launch, '__file__', str(launcher))
    assert launch.frontend_url() == 'http://127.0.0.1:8765/?desktop=1'
    index.write_text('<script src="/assets/old.js"></script>')
    before = launch.frontend_url()
    assert '&build=' in before
    assert launch.frontend_url() == before
    index.write_text('<script src="/assets/new.js"></script>')
    assert launch.frontend_url() != before


def test_port_conflict_passes_reserved_fallback_to_backend_and_browser(tmp_path, monkeypatch):
    started_ports = []
    frontend_ports = []
    update_checks = []

    def start_backend(cmd, *, env, pass_fds, **kwargs):
        port = int(env['CHOPIN_PORT'])
        assert pass_fds == (int(env['CHOPIN_LISTEN_FD']),)
        with socket.fromfd(pass_fds[0], socket.AF_INET, socket.SOCK_STREAM) as listener:
            assert listener.getsockname() == ('127.0.0.1', port)
            assert listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN)
        started_ports.append(port)
        return SimpleNamespace(poll=lambda: None)

    monkeypatch.setattr(launch.sys, 'argv', ['launch.py'])
    monkeypatch.setattr(launch.subprocess, 'Popen', start_backend)
    monkeypatch.setattr(launch, 'studio_mode', lambda port, instance_id: 'standard' if port in started_ports else None)
    monkeypatch.setattr(launch, 'apply_pending_frontend', lambda root, log: update_checks.append(not started_ports))
    monkeypatch.setattr(launch, 'open_frontend', lambda fullscreen, *, port, usage_study: frontend_ports.append(port))
    monkeypatch.delenv('CHOPIN_PORT', raising=False)
    monkeypatch.setenv('CHOPIN_DATA_DIR', str(tmp_path / 'data'))
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path))
    with socket.socket() as alternate:
        alternate.bind(('127.0.0.1', 0))
        fallback = alternate.getsockname()[1]
        with socket.socket() as occupied:
            occupied.bind(('127.0.0.1', 0))
            occupied.listen()
            preferred = occupied.getsockname()[1]
            monkeypatch.setattr(launch, 'DEFAULT_PORTS', (preferred, fallback))
            alternate.close()
            assert launch.main() == 0
    # A later launch reuses the alternate service even after the preferred port clears.
    assert launch.main() == 0
    assert started_ports == [fallback]
    assert frontend_ports == [fallback, fallback]
    assert update_checks == [True]
    assert launch.frontend_url(fallback).startswith(f'http://127.0.0.1:{fallback}/?desktop=1')


def test_queue_frontend_rebuild_exits_without_launching(tmp_path, monkeypatch):
    frontend = tmp_path / 'frontend'
    frontend.mkdir()
    monkeypatch.setattr(launch, '__file__', str(tmp_path / 'scripts/launch.py'))
    monkeypatch.setattr(launch.sys, 'argv', ['launch.py', '--queue-frontend-rebuild'])
    monkeypatch.setattr(launch, 'ensure_backend', lambda *args, **kwargs: pytest.fail('must not launch'))
    assert launch.main() == 0
    assert (frontend / frontend_update.PENDING).is_file()


def test_skip_frontend_rebuild_keeps_the_request(tmp_path, monkeypatch):
    frontend = tmp_path / 'frontend'
    frontend.mkdir()
    frontend_update.queue_frontend_rebuild(tmp_path)
    monkeypatch.setattr(launch, '__file__', str(tmp_path / 'scripts/launch.py'))
    monkeypatch.setattr(launch.sys, 'argv', ['launch.py', '--skip-frontend-rebuild', '--no-browser'])
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path / 'state'))
    monkeypatch.delenv('CHOPIN_PORT', raising=False)
    calls = []
    monkeypatch.setattr(launch, 'ensure_backend', lambda *args, **kwargs: calls.append(kwargs) or 8765)
    assert launch.main() == 0
    assert calls == [{'skip_frontend_rebuild': True, 'usage_study': False}]
    assert (frontend / frontend_update.PENDING).is_file()


def make_frontend_bundle(bundle, version):
    (bundle / 'assets').mkdir(parents=True, exist_ok=True)
    (bundle / 'index.html').write_text(f'<script type="module" src="/assets/{version}.js"></script>')
    (bundle / f'assets/{version}.js').write_text(version)


def test_queued_build_waits_for_shutdown_and_installs_entry_last(tmp_path, monkeypatch):
    frontend = tmp_path / 'frontend'
    dist = frontend / 'dist'
    make_frontend_bundle(dist, 'old')
    original = (dist / 'index.html').read_text()
    log = tmp_path / 'launcher.log'
    frontend_update.queue_frontend_rebuild(tmp_path)
    calls = []

    def build(root, destination, log_file):
        calls.append(destination)
        assert root == tmp_path and destination != dist
        assert (dist / 'index.html').read_text() == original
        make_frontend_bundle(destination, 'new')
        frontend_update.queue_frontend_rebuild(root)

    replace = frontend_update._replace_file

    def check_replacement_order(source, destination):
        if destination.name == 'index.html':
            assert (dist / 'assets/new.js').is_file()
        replace(source, destination)

    monkeypatch.setattr(frontend_update, '_build', build)
    monkeypatch.setattr(frontend_update, '_replace_file', check_replacement_order)
    monkeypatch.setattr(frontend_update, '_checkout_backend_running', lambda root: True)
    frontend_update.apply_pending_frontend(tmp_path, log)
    assert not calls and (frontend / frontend_update.PENDING).exists()
    monkeypatch.setattr(frontend_update, '_checkout_backend_running', lambda root: False)
    frontend_update.apply_pending_frontend(tmp_path, log)
    assert len(calls) == 1 and (dist / 'assets/old.js').is_file()
    assert frontend_update._entry(dist).as_posix() == 'assets/new.js'
    assert (frontend / frontend_update.PENDING).exists()  # A newer request arrived during the build.
    assert not (frontend / frontend_update.BUILDING).exists()


def test_failed_build_preserves_installed_bundle_and_retries(tmp_path, monkeypatch):
    frontend = tmp_path / 'frontend'
    dist = frontend / 'dist'
    make_frontend_bundle(dist, 'old')
    log = tmp_path / 'launcher.log'
    frontend_update.queue_frontend_rebuild(tmp_path)
    monkeypatch.setattr(frontend_update, '_checkout_backend_running', lambda root: False)

    def fail_build(root, destination, log_file):
        make_frontend_bundle(destination, 'unfinished')
        raise subprocess.CalledProcessError(1, ['scripts/test-capped'])

    monkeypatch.setattr(frontend_update, '_build', fail_build)
    frontend_update.apply_pending_frontend(tmp_path, log)
    assert frontend_update._entry(dist).as_posix() == 'assets/old.js'
    assert not (dist / 'assets/unfinished.js').exists()
    assert (frontend / frontend_update.BUILDING).exists()
    assert 'Starting with the previously installed frontend' in log.read_text()

    monkeypatch.setattr(frontend_update, '_build', lambda root, folder, output: make_frontend_bundle(folder, 'new'))
    frontend_update.apply_pending_frontend(tmp_path, log)
    assert frontend_update._entry(dist).as_posix() == 'assets/new.js'
    assert not (frontend / frontend_update.BUILDING).exists()


def test_backend_starting_during_build_keeps_the_old_frontend(tmp_path, monkeypatch):
    frontend = tmp_path / 'frontend'
    dist = frontend / 'dist'
    make_frontend_bundle(dist, 'old')
    frontend_update.queue_frontend_rebuild(tmp_path)
    running = iter((False, True))
    monkeypatch.setattr(frontend_update, '_checkout_backend_running', lambda root: next(running))
    monkeypatch.setattr(frontend_update, '_build', lambda root, folder, output: make_frontend_bundle(folder, 'new'))
    frontend_update.apply_pending_frontend(tmp_path, tmp_path / 'launcher.log')
    assert frontend_update._entry(dist).as_posix() == 'assets/old.js'
    assert not (dist / 'assets/new.js').exists()
    assert (frontend / frontend_update.BUILDING).is_file()


@pytest.mark.parametrize(('manager', 'build_command'), [
    ('pnpm', ['--config.verify-deps-before-run=false', '--dir', 'frontend', 'build']),
    ('npm', ['--prefix', 'frontend', 'run', 'build', '--']),
])
def test_deferred_build_uses_cap_with_installed_package_manager(tmp_path, monkeypatch, manager, build_command):
    target = tmp_path / 'staging'
    tools = tmp_path / 'tools'
    calls = []
    monkeypatch.setattr(frontend_update.shutil, 'which', lambda name: str(tools / name) if name in ('node', manager) else None)
    monkeypatch.setattr(frontend_update.subprocess, 'run', lambda command, **kwargs: calls.append((command, kwargs)))
    with (tmp_path / 'launcher.log').open('w') as log:
        frontend_update._build(tmp_path, target, log)
        (command, options), = calls
        assert command == [str(tmp_path / 'scripts/test-capped'), str(tools / manager), *build_command, '--outDir', str(target)]
        child_environment = options.pop('env')
        assert child_environment['PATH'].split(os.pathsep)[:2] == [str(tools), str(tools)]
        assert options == {'cwd': tmp_path, 'stdout': log, 'stderr': subprocess.STDOUT, 'check': True}


def test_queued_build_remembers_terminal_tools_for_a_desktop_with_no_node_on_path(tmp_path, monkeypatch):
    frontend = tmp_path / 'frontend'
    frontend.mkdir()
    node = tmp_path / 'node-bin' / 'node'
    manager = tmp_path / 'package-manager' / 'pnpm'
    for executable in (node, manager):
        executable.parent.mkdir()
        executable.write_text('#!/bin/sh\nexit 0\n')
        executable.chmod(0o700)
    monkeypatch.setenv('PATH', os.pathsep.join(map(str, (node.parent, manager.parent))))
    frontend_update.queue_frontend_rebuild(tmp_path)
    toolchain = frontend / frontend_update.TOOLCHAIN
    original = toolchain.read_bytes()
    bare_path = str(tmp_path / 'desktop-path')
    monkeypatch.setenv('PATH', bare_path)
    frontend_update.queue_frontend_rebuild(tmp_path)
    assert toolchain.read_bytes() == original

    calls = []
    monkeypatch.setattr(frontend_update.subprocess, 'run', lambda command, **kwargs: calls.append((command, kwargs)))
    with (tmp_path / 'launcher.log').open('w') as log:
        frontend_update._build(tmp_path, tmp_path / 'staging', log)
    (command, options), = calls
    assert command[1] == str(manager)
    assert options['env']['PATH'].split(os.pathsep) == [str(node.parent), str(manager.parent), bare_path]

    node.unlink()
    with (tmp_path / 'launcher.log').open('a') as log:
        with pytest.raises(RuntimeError, match='queue the rebuild from a terminal'):
            frontend_update._build(tmp_path, tmp_path / 'staging', log)
