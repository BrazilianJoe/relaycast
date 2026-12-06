"""Hand-bumped ?v= query strings drift.

app.css on the login page is still ?v=2. index.html and rumble.html were
bumped together through v=12, and app.js is on its own v=16. gate() already
sends Cache-Control: no-store for /static/, so the queries do not bust cache
and they do go stale.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_static_responses_are_no_store():
    app_py = (ROOT / "relay/app.py").read_text()
    assert re.search(r'startswith\("/static/"\).*?no-store', app_py, re.S), (
        "app.gate must set Cache-Control: no-store for /static/ "
        "(same response branch as / and /login). "
        "That header replaces hand-bumped ?v= query strings."
    )


def test_html_has_no_hand_bumped_asset_versions():
    offenders = sorted(
        path.name
        for path in (ROOT / "relay/static").glob("*.html")
        if "?v=" in path.read_text()
    )
    assert not offenders, (
        f"{', '.join(offenders)} hand-bumps ?v= "
        "(login.html stayed on app.css?v=2 while index.html reached v=12). "
        "Delete the query string. app.gate sends Cache-Control: no-store for /static/."
    )
