"""Desktop startup and dedicated app window behavior."""
import socket
from types import SimpleNamespace

from scripts import launch


def test_window_filter_does_not_target_regular_browser_tabs(monkeypatch):
    output = ('0x1 0 google-chrome.Google-chrome host Chopin Studio\n'
              '0x2 0 127.0.0.1.Google-chrome host Other localhost app\n'
              '0x3 0 127.0.0.1.Google-chrome host Chopin Studio\n')
    monkeypatch.setattr(launch.subprocess, 'run', lambda *a, **k: SimpleNamespace(stdout=output))
    assert launch.studio_windows('/usr/bin/wmctrl') == ['0x3']


def test_maximization_prefers_new_app_window_and_reapplies_after_restore(monkeypatch):
    calls=[]
    monkeypatch.setattr(launch, 'studio_windows', lambda _: ['0xold', '0xnew'])
    monkeypatch.setattr(launch.time, 'sleep', lambda _: None)
    monkeypatch.setattr(launch.subprocess, 'run', lambda cmd, **kwargs: calls.append(cmd))
    launch.maximize_frontend('/usr/bin/wmctrl', {'0xold'})
    assert calls == [['/usr/bin/wmctrl', '-ir', '0xnew', '-b', 'add,maximized_vert,maximized_horz']]*2


def test_reused_window_is_maximized_when_chrome_does_not_create_another(monkeypatch):
    calls=[]
    monkeypatch.setattr(launch, 'studio_windows', lambda _: ['0xold'])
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
    monkeypatch.setattr(launch,'studio_windows',lambda _:['0xold'])
    monkeypatch.setattr(launch.subprocess,'Popen',lambda cmd,**kwargs:launches.append(cmd))
    monkeypatch.setattr(launch,'maximize_frontend',lambda wmctrl,previous:maximizations.append((wmctrl,previous)))
    launch.open_frontend()
    assert launches==[['/usr/bin/google-chrome','--start-maximized','--app=' + launch.frontend_url()]]
    assert maximizations==[('/usr/bin/wmctrl',{'0xold'})]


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
    monkeypatch.setattr(launch, 'studio_available', lambda port, instance_id: port in started_ports)
    monkeypatch.setattr(launch, 'open_frontend', lambda fullscreen, *, port: frontend_ports.append(port))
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
    assert launch.frontend_url(fallback).startswith(f'http://127.0.0.1:{fallback}/?desktop=1')
