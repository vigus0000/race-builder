"""The quick start launcher, start.py at the root of the project."""

import importlib.util
import json
import socket
import sys

import pytest

from contract_helpers import REPO_ROOT


@pytest.fixture
def start():
    spec = importlib.util.spec_from_file_location("start", REPO_ROOT / "start.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def frontend(tmp_path, installed):
    manifest = {
        "dependencies": {"preact": "^1", "@types/three": "^1"},
        "devDependencies": {"vite": "^1"},
    }
    (tmp_path / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    for name in installed:
        folder = tmp_path / "node_modules" / name
        folder.mkdir(parents=True)
        (folder / "package.json").write_text("{}", encoding="utf-8")
    return tmp_path


def test_a_package_that_is_not_installed_is_named(start, tmp_path):
    folder = frontend(tmp_path, ["preact", "vite"])

    assert start.missing_packages(folder) == ["@types/three"]


def test_nothing_is_missing_when_all_are_installed(start, tmp_path):
    folder = frontend(tmp_path, ["preact", "vite", "@types/three"])

    assert start.missing_packages(folder) == []


def test_a_port_with_a_listener_is_in_use(start):
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]

        assert start.port_in_use(port)

    assert not start.port_in_use(port)


class Process:
    def __init__(self, code=None):
        self.code = code

    def poll(self):
        return self.code


def test_waiting_gives_up_when_the_server_has_stopped(start):
    assert not start.wait_for("http://127.0.0.1:9/", Process(code=1), timeout_s=30)


def test_waiting_gives_up_after_the_timeout(start):
    assert not start.wait_for("http://127.0.0.1:9/", Process(), timeout_s=0.2)


def test_the_servers_are_the_ones_the_project_uses(start):
    backend = start.backend_command()
    page = start.frontend_command("node")

    assert backend[0] == str(start.venv_python())
    assert backend[1:] == ["-m", "uvicorn", "app.main:app", "--port", "8000"]
    assert page == ["node", "node_modules/vite/bin/vite.js"]


def test_nothing_starts_when_a_port_is_taken(start, monkeypatch, capsys):
    monkeypatch.setattr(start, "port_in_use", lambda port: port == 5173)
    monkeypatch.setattr(
        start.subprocess, "Popen", lambda *a, **k: pytest.fail("started a server")
    )
    monkeypatch.setattr(
        start.subprocess, "run", lambda *a, **k: pytest.fail("installed something")
    )

    assert start.main(["--no-browser"]) == 1
    assert "5173" in capsys.readouterr().out


def test_an_old_python_is_refused(start, monkeypatch, capsys):
    monkeypatch.setattr(sys, "version_info", (3, 10, 0))

    assert start.main([]) == 1
    assert "3.11" in capsys.readouterr().out
