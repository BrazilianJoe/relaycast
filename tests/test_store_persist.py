"""Builtin fields reach disk only when someone remembers a new flag.

load() rewrote config.json when kick_transcode was missing, then again when
rumble had no page_url (00c08ff). A config that already has both keeps a
stale builtin help string forever, and the next field would need a third flag.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "relay"))

import platforms  # noqa: E402
import store  # noqa: E402


@pytest.fixture
def config_path(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)
    path = tmp_path / "config.json"
    monkeypatch.setattr(store, "CONFIG_PATH", path)
    return path


def _stock(dest_id: str) -> dict:
    return next(d for d in platforms.DESTINATIONS if d["id"] == dest_id)


def test_stale_builtin_help_is_written_without_a_new_flag(config_path):
    cfg = store._seed()
    cfg["kick_transcode"] = "720p60"
    for dest in cfg["destinations"]:
        if dest["id"] == "twitch":
            dest["key"] = "super-secret-key"
            dest["enabled"] = True
            dest["help"] = "STALE"
        if dest["id"] == "rumble":
            dest["page_url"] = "https://rumble.com/user/someone/live"
    cfg["destinations"].append(
        {
            "id": "facebook",
            "name": "Facebook",
            "ingest": "rtmps://live.example/rtmp",
            "key": "fb-key",
            "enabled": True,
            "hold": True,
            "builtin": False,
        }
    )
    config_path.write_text(json.dumps(cfg))

    store.load()

    disk = json.loads(config_path.read_text())
    twitch = next(d for d in disk["destinations"] if d["id"] == "twitch")
    assert twitch["help"] == _stock("twitch")["help"], (
        "load() refreshed builtin help in memory but left config.json stale. "
        "Write whenever the merged config differs from disk. "
        "Do not add another had_<field> flag next to kick_transcode / page_url."
    )
    assert twitch["key"] == "super-secret-key"
    assert twitch["enabled"] is True
    rumble = next(d for d in disk["destinations"] if d["id"] == "rumble")
    assert rumble["page_url"] == "https://rumble.com/user/someone/live"
    facebook = next(d for d in disk["destinations"] if d["id"] == "facebook")
    assert facebook["key"] == "fb-key"
    assert facebook["hold"] is True


def test_missing_page_url_is_seeded_when_kick_transcode_exists(config_path):
    cfg = store._seed()
    cfg["kick_transcode"] = "1080p60"
    for dest in cfg["destinations"]:
        if dest["id"] == "rumble":
            dest.pop("page_url")
    config_path.write_text(json.dumps(cfg))

    store.load()

    disk = json.loads(config_path.read_text())
    rumble = next(d for d in disk["destinations"] if d["id"] == "rumble")
    assert rumble["page_url"] == _stock("rumble")["page_url"], (
        "A new builtin field has to land in config.json even when kick_transcode "
        "is already set. Persist the merge instead of a one-off had_rumble_page flag."
    )
    assert disk["kick_transcode"] == "1080p60"


def test_load_does_not_rewrite_an_unchanged_config(config_path, monkeypatch):
    store.load()
    writes: list[dict] = []
    real_write = store._write

    def counting_write(cfg: dict) -> None:
        writes.append(cfg)
        real_write(cfg)

    monkeypatch.setattr(store, "_write", counting_write)
    store.load()
    assert writes == [], (
        "load() runs on every MediaMTX poll. After the merged config matches "
        "disk, do not write config.json again."
    )
