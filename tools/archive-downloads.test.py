#!/usr/bin/env python3
"""ctime cannot be set, so the test moves the clock."""
import contextlib
import io
import os
import pathlib
import runpy
import tempfile
import time
from unittest import mock

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "home/.local/bin/archive-downloads"
DAY = 86400
now = time.time()


def run(days):
    with mock.patch("time.time", return_value=now + days * DAY), contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path(str(SCRIPT))


def tree():
    return {str(p.relative_to(downloads)): p.read_text() for p in downloads.rglob("*") if p.is_file()}


with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, HOME=tmp):
    downloads = pathlib.Path(tmp, "Downloads")
    (downloads / "project").mkdir(parents=True)
    before = {"çizelge (1).pdf": "new", "taken.pdf": "second", ".hidden": "h", "project/file": "p"}
    for rel, text in before.items():
        (downloads / rel).write_text(text)
    # An old mtime, as unpacking or wget leaves on a file that has just arrived.
    os.utime(downloads / "çizelge (1).pdf", (0, 0))
    month = time.strftime("%Y-%m", time.localtime((downloads / "çizelge (1).pdf").stat().st_ctime))
    taken = f"archive/{month}/taken.pdf"
    (downloads / taken).parent.mkdir(parents=True)
    (downloads / taken).write_text("first")
    before[taken] = "first"

    run(29)
    assert tree() == before, f"moved before 30 days: {tree()}"

    run(31)
    want = dict(before)
    want[f"archive/{month}/çizelge (1).pdf"] = want.pop("çizelge (1).pdf")
    assert tree() == want, f"after 31 days: {tree()}"

print("archive-downloads OK")
