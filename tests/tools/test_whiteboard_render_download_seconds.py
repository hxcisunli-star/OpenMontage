"""OPENMONTAGE_RENDER_DOWNLOAD_SECONDS (2026-12-18, lesson 33 final render): a slow link made one whole-lesson download exceed the client's 900 s total.
The variable raises the budget of a download on the classic client of this run only; unset keeps 900; nonsense values fail loudly. Nothing touches the network."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs"))
sys.path.insert(0, str(ROOT))
wr = importlib.import_module("whiteboard_render")
from tools.video.remote_cpu_render import RemoteRenderClient  # noqa: E402

ARGS = SimpleNamespace(remote_identity="/nonexistent/key", remote_known_hosts="/nonexistent/known_hosts", remote_port="1")


def test_unset_keeps_the_client_default(monkeypatch):
    monkeypatch.delenv("OPENMONTAGE_RENDER_DOWNLOAD_SECONDS", raising=False)
    c = wr.make_client(ARGS)
    assert c.STREAM_DEADLINE == RemoteRenderClient.STREAM_DEADLINE == 900


def test_set_raises_this_instance_only(monkeypatch, capsys):
    monkeypatch.setenv("OPENMONTAGE_RENDER_DOWNLOAD_SECONDS", "5400")
    c = wr.make_client(ARGS)
    assert c.STREAM_DEADLINE == 5400.0
    assert RemoteRenderClient.STREAM_DEADLINE == 900                       # the class (and every other client) keeps 900
    assert c.STALL_WINDOW == RemoteRenderClient.STALL_WINDOW and c.STALL_MIN_BYTES == RemoteRenderClient.STALL_MIN_BYTES   # the stall guard is untouched
    assert "5400s" in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["abc", "10", "999999", "-5"])
def test_nonsense_values_fail_loudly(monkeypatch, bad):
    monkeypatch.setenv("OPENMONTAGE_RENDER_DOWNLOAD_SECONDS", bad)
    with pytest.raises(ValueError):
        wr.make_client(ARGS)
