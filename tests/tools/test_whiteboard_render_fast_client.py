"""run_remote with the fast client (one SSH connection per client, ONE caller at a time; /usr/local/libexec/openmontage_fast.py, 2026-12-16):
every job gets its own pair of fast clients ("ctl": prepare/upload/submit/status, "aux": logs), the classic client keeps download, retire and
sweep; no fast client is ever used by two threads at once; every fast client is closed on the way out, also when a job is abandoned.
make_fast_factory loads the module so that its RemoteRenderError is the class run_remote catches, and OPENMONTAGE_RENDER_FAST=0 turns it off.
Fakes only; nothing touches the network."""
from __future__ import annotations

import importlib
import json
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
wr = importlib.import_module("whiteboard_render")
from tools.video.remote_cpu_render import RemoteRenderError  # noqa: E402
from test_whiteboard_render_remote_liveness import FakeClient  # noqa: E402


class FakeFast(FakeClient):
    """Records any call that starts while another call on the SAME client is still running."""

    def __init__(self, registry, **kw):
        super().__init__(**kw)
        self.active, self.overlaps, self.closed = 0, [], False
        self._lock = threading.Lock()
        registry.append(self)

    def _call(self, name, job_id, abort=None):
        with self._lock:
            self.active += 1
            if self.active > 1:
                self.overlaps.append(name)
        try:
            time.sleep(0.03)            # long enough for an overlapping caller to show up
            super()._call(name, job_id, abort)
        finally:
            with self._lock:
                self.active -= 1

    def close(self):
        self.closed = True


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(wr, "build_remote_input", lambda dest, props, pub, spec: dest.mkdir(parents=True))
    monkeypatch.setattr(wr, "composer_hash", lambda: "h")
    monkeypatch.setattr(wr, "QUEUE_STAGE_SLACK", 0)
    proj = tmp_path / "proj"
    (proj / "renders").mkdir(parents=True)
    args = SimpleNamespace(remote_runtime="rt", remote_timeout=60, remote_poll_seconds=0.05, remote_queue_seconds=None, remote_silent_seconds=3.0)
    groups = [{"id": f"j{i}", "chunks": [], "stills": [], "outputs": [], "expected": {}} for i in range(3)]
    installed, fasts = [], []

    def run(classic, fast_kw=None):
        def factory():
            return FakeFast(fasts, **(fast_kw or {}))
        backend = {"client": classic, "features": {"log_offset"}, "tabs": 2, "workers": 4, "render": {}, "fast": factory}
        return wr.run_remote(proj, args, backend, tmp_path / "props.json", tmp_path / "public", groups, installed.append, tmp_path)

    def ledger():
        f = proj / "renders" / "remote_pending_cleanup.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    return SimpleNamespace(run=run, installed=installed, fasts=fasts, ledger=ledger)


def names(client):
    return {c[0] for c in client.calls}


def test_each_job_gets_its_own_fast_clients_and_none_is_shared_between_threads(env):
    classic = FakeClient()
    failed = env.run(classic, {"script": ["queued", "running", "running", "completed"]})
    assert failed == set() and len(env.installed) == 3
    assert len(env.fasts) == 6                                        # 3 jobs x (ctl, aux)
    assert all(not f.overlaps for f in env.fasts), [f.overlaps for f in env.fasts]
    ctl_like = [f for f in env.fasts if "prepare" in names(f)]
    aux_like = [f for f in env.fasts if "logs" in names(f)]
    assert len(ctl_like) == 3 and all({"prepare", "upload", "submit", "status"} <= names(f) and "logs" not in names(f) for f in ctl_like)
    assert len(aux_like) == 3 and all(names(f) == {"logs"} for f in aux_like)
    assert {"download", "retire"} <= names(classic) and not ({"prepare", "upload", "submit", "status", "logs"} & names(classic))
    assert all(f.closed for f in env.fasts)
    assert env.ledger() == {}


def test_fast_clients_are_closed_when_a_job_is_abandoned(env):
    classic = FakeClient()
    try:
        failed = env.run(classic, {"hang": {"upload"}})                # every job is stuck in its upload phase and given up
    finally:
        for f in env.fasts:
            f.release.set()
    assert failed == {"j0", "j1", "j2"}
    assert all(f.closed for f in env.fasts)
    assert [c[2] for c in classic.calls if c[0] == "retire"] == [True, True, True]


def test_a_fast_client_that_cannot_start_falls_back_to_the_classic_client(env, capsys, tmp_path):
    classic = FakeClient(script=["running", "completed"])

    def broken():
        raise RemoteRenderError("unsafe render control directory")
    backend = {"client": classic, "features": {"log_offset"}, "tabs": 2, "workers": 4, "render": {}, "fast": broken}
    args = SimpleNamespace(remote_runtime="rt", remote_timeout=60, remote_poll_seconds=0.05, remote_queue_seconds=None, remote_silent_seconds=3.0)
    proj = tmp_path / "proj"
    group = {"id": "solo", "chunks": [], "stills": [], "outputs": [], "expected": {}}
    failed = wr.run_remote(proj, args, backend, tmp_path / "props.json", tmp_path / "public", [group], lambda g: None, tmp_path)
    assert failed == set()
    assert {"prepare", "upload", "submit", "status"} <= names(classic)
    assert "uses the classic client" in capsys.readouterr().out


def test_make_fast_factory_switch_and_missing_module(monkeypatch, tmp_path):
    args = SimpleNamespace(remote_identity=None, remote_known_hosts=None, remote_port=None)
    monkeypatch.setenv("OPENMONTAGE_RENDER_FAST", "0")
    assert wr.make_fast_factory(args)[0] is None
    monkeypatch.delenv("OPENMONTAGE_RENDER_FAST")
    monkeypatch.setattr(wr, "FAST_CLIENT", tmp_path / "missing.py")
    factory, note = wr.make_fast_factory(args)
    assert factory is None and "not installed" in note


@pytest.mark.skipif(not Path("/usr/local/libexec/openmontage_fast.py").is_file(), reason="fast client not installed here")
def test_the_installed_fast_client_raises_the_error_class_run_remote_catches():
    args = SimpleNamespace(remote_identity=None, remote_known_hosts=None, remote_port=None)
    factory, note = wr.make_fast_factory(args)
    assert factory is not None and note.startswith("fast client")
    fast_mod = sys.modules["remote_cpu_render"]
    import tools.video.remote_cpu_render as base
    assert fast_mod is base and fast_mod.RemoteRenderError is RemoteRenderError
