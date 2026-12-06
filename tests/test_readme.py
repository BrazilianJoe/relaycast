"""README keeps restating facts that already live in code, then goes stale.

2781256 switched YouTube to RTMPS and Kick gained a real transcode, and
b9055b9 moved the VM default to 2 OCPU / 4 GB. The README still says nothing
is transcoded, quotes the old RTMP URL, and lists 1 OCPU / 6 GB.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "relay"))

import platforms  # noqa: E402


def _readme() -> str:
    return (ROOT / "README.md").read_text()


def _default(name: str) -> str:
    text = (ROOT / "terraform/variables.tf").read_text()
    block = re.search(rf'variable "{name}" \{{(.*?)\n\}}', text, re.S)
    assert block, f"terraform/variables.tf is missing variable {name}"
    value = re.search(r"default\s*=\s*(\d+)", block.group(1))
    assert value, f"{name} has no numeric default"
    return value.group(1)


def test_readme_quotes_builtin_ingest_urls():
    readme = _readme()
    for dest in platforms.DESTINATIONS:
        ingest = dest.get("ingest") or ""
        if not ingest:
            continue
        assert ingest in readme, (
            f"README is missing the {dest['id']} default ingest {ingest}. "
            "Copy it from relay/platforms.py DESTINATIONS; do not retype it."
        )


def test_readme_shape_matches_terraform_defaults():
    ocpus = _default("ocpus")
    memory = _default("memory_gbs")
    needle = f"{ocpus} / {memory} GB"
    assert needle in _readme(), (
        f"README shape table must include {needle!r}, the defaults in "
        "terraform/variables.tf (ocpus, memory_gbs). Do not keep an older size."
    )


def test_readme_does_not_claim_nothing_is_transcoded():
    fanout = (ROOT / "relay/fanout.py").read_text()
    if "def _kick_live_video" not in fanout:
        return
    readme = _readme()
    assert "Nothing is transcoded" not in readme, (
        "Kick live can transcode (relay/fanout.py _kick_live_video). "
        "Delete 'Nothing is transcoded' and say Kick may copy or transcode to 720p60/1080p60."
    )
    assert "CPU stays near idle" not in readme, (
        "Kick transcode is the CPU cost (relay/fanout.py _kick_live_video). "
        "Do not say CPU stays near idle."
    )
    for size in ("720p60", "1080p60"):
        assert size in readme, (
            f"README must name the Kick preset {size} while _kick_live_video exists. "
            "Those strings are store.KICK_SIZES."
        )


def test_readme_security_list_matches_terraform():
    tf = (ROOT / "terraform/main.tf").read_text()
    opened = set(re.findall(r"\bmin\s*=\s*(\d+)", tf))
    readme = _readme()
    sentence = re.search(r"Terraform only opens ([^.]+)\.", readme)
    assert sentence, (
        "README must keep a 'Terraform only opens ...' sentence. "
        "List every ingress min port from terraform/main.tf in it."
    )
    listed = set(re.findall(r"\d+", sentence.group(1)))
    assert listed == opened, (
        f"README says Terraform opens {sorted(listed)} but terraform/main.tf "
        f"opens {sorted(opened)}. Update that sentence to the security-list ports."
    )
