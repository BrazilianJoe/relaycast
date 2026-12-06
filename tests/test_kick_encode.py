"""Kick 'copy' must not be treated as a 720p60 transcode.

Before 2781256, store.kick_transcode mapped every non-1080 token (including
"copy") to 720p60, and fanout._ffmpeg_out did `kick_size or "720p60"`, so an
explicit copy still started libx264. app.js then grew a second parser.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "relay"))

import fanout  # noqa: E402
import store  # noqa: E402

KICK_URL = "rtmps://example.global-contribute.live-video.net:443/app/stream-key"
SOURCE = "rtmp://mediamtx:1935/live/key"


def test_copy_token_is_not_720p60():
    got = store.kick_transcode({"kick_transcode": "copy"})
    assert got == "copy", (
        f"kick_transcode returned {got!r} for 'copy'. "
        "Map copy aliases only in store.parse_kick_transcode / KICK_COPY_ALIASES, "
        "and keep the stored mode as 'copy' so the encode is skipped."
    )
    assert store.kick_live_size("copy") == "", (
        "kick_live_size('copy') must be '' (no preset). "
        "An empty size is what _ffmpeg_out checks before calling _kick_live_video."
    )


def test_copy_aliases_skip_the_preset():
    for raw in ("off", "none", "false", "0", "COPY"):
        assert store.kick_live_size(raw) == "", (
            f"{raw!r} must join KICK_COPY_ALIASES and kick_live_size must return ''. "
            "Do not fall through to the 720p60 default."
        )


def test_ffmpeg_blank_kick_size_copies():
    cmd = fanout._ffmpeg_out(SOURCE, KICK_URL, "kick", "live", "")
    assert "libx264" not in cmd, (
        "empty kick size means copy (OBS already encoded). "
        "Do not substitute 720p60 inside _ffmpeg_out (`kick_size or \"720p60\"`); "
        "call _kick_live_video only when kick_size is 720p60 or 1080p60."
    )
    assert cmd[cmd.index("-c:v") + 1] == "copy"


def test_ffmpeg_named_sizes_still_transcode():
    for size, rate in (("720p60", "4500k"), ("1080p60", "6000k")):
        cmd = fanout._ffmpeg_out(SOURCE, KICK_URL, "kick", "live", size)
        assert "libx264" in cmd, f"{size} must transcode"
        assert rate in cmd, f"{size} must use {rate}"


def test_app_js_does_not_reparse_kick_mode():
    js = (ROOT / "relay/static/app.js").read_text()
    match = re.search(r"function kickSizeOf\(s, d\) \{([\s\S]*?)\n\}", js)
    assert match, (
        "kickSizeOf must keep displaying the canonical kickTranscode from /api/status. "
        "Do not delete it and re-parse aliases at the call sites."
    )
    body = match.group(1)
    assert "off" not in body and "1080p60" not in body and '"copy"' not in body, (
        "kickSizeOf re-parses Kick modes (the fallback used to turn anything "
        "except 1080p60 into 720p60). Display the canonical value from "
        "store.kick_transcode (copy, 720p60, 1080p60). Aliases stay in "
        "store.parse_kick_transcode."
    )


def test_kick_size_of_passes_canonical_modes_through():
    script = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const m = src.match(/function kickSizeOf\(s, d\) \{[\s\S]*?\n\}/);
if (!m) process.exit(2);
eval(m[0]);
for (const v of ["copy", "720p60", "1080p60"]) {
  if (kickSizeOf({ kickTranscode: v }, {}) !== v) process.exit(3);
  if (kickSizeOf({}, { kickTranscode: v }) !== v) process.exit(4);
}
if (kickSizeOf({}, {}) !== "720p60") process.exit(5);
if (kickSizeOf(null, null) !== "720p60") process.exit(6);
"""
    result = subprocess.run(
        ["node", "-e", script, str(ROOT / "relay/static/app.js")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "kickSizeOf must return the status value unchanged "
        f"(exit {result.returncode}). {result.stderr}"
    )
