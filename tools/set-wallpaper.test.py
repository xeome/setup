#!/usr/bin/env python3
"""python3 -I tools/set-wallpaper.test.py — runs home/.local/bin/set-wallpaper
against stand-ins for awww and its daemon, which need a compositor. They keep
what awww 0.12.1 does: with no daemon the client exits 1 at once, a second
daemon dies, and a daemon answers before it has its screens: until then `query`
lists nothing with exit 0 and `img` exits 1."""
import contextlib
import os
import pathlib
import signal
import subprocess
import tempfile
import time

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "home/.local/bin/set-wallpaper"
AWWW = """#!/bin/bash
kill -0 "$(cat "$FAKE/up")" 2>/dev/null || exit 1
[[ $1 == img ]] || exec cat "$FAKE/screens"
[[ -s $FAKE/screens ]] || { echo 'Error: "none of the requested outputs are valid"' >&2; exit 1; }
touch "$FAKE/decoding"
[[ ${*: -1} != *slow* ]] || sleep 0.5
printf '%s\\0' "$@" >"$FAKE/shown"
"""
DAEMON = """#!/bin/bash
echo "$$ $*" >>"$FAKE/daemons"
[[ -z $BROKEN ]] || exit 1
sleep 0.3
kill -0 "$(cat "$FAKE/up")" 2>/dev/null && exit 134
touch "$FAKE/screens"
echo $$ >"$FAKE/up"
sleep 0.3
printf %s "$SCREENS" >"$FAKE/screens"
exec sleep 60
"""
SCREENS = "eDP-1: 3840x2160\nHDMI-A-1: 1920x1200\n"


class Session:
    """A home and a PATH of its own, and whatever daemon the script leaves."""

    def __init__(self, tmp, broken="", screens=SCREENS):
        self.root = pathlib.Path(tmp)
        self.record = self.root / "home/.local/state/dots/wallpaper"
        (self.root / "home").mkdir()
        (self.root / "bin").mkdir()
        for name, text in (("awww", AWWW), ("awww-daemon", DAEMON)):
            (self.root / "bin" / name).write_text(text)
            (self.root / "bin" / name).chmod(0o755)
        self.env = {"HOME": str(self.root / "home"), "FAKE": tmp, "BROKEN": broken, "SCREENS": screens,
                    "PATH": f"{self.root / 'bin'}:/usr/bin"}

    def picture(self, name):
        path = self.root / name
        path.touch()
        return str(path)

    def start(self, *args):
        return subprocess.Popen([SCRIPT, *args], env=self.env, cwd=self.root, start_new_session=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(self, proc):
        """(exit code, stderr). Reads to the end of both pipes, which a daemon
        holding one never reaches, then kills what is left of the caller's group."""
        try:
            err = proc.communicate(timeout=15)[1]
        except subprocess.TimeoutExpired:
            raise AssertionError("the daemon holds the caller's output or the lock") from None
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
        return proc.returncode, err

    def run(self, *args):
        return self.finish(self.start(*args))

    def daemons(self):
        """[(pid, arguments)] of every daemon started."""
        log = self.root / "daemons"
        return [(int(line.split()[0]), line.split()[1:]) for line in log.read_text().splitlines()] if log.exists() else []

    def shown(self):
        """(picture, options) of the last `awww img`, or None."""
        log = self.root / "shown"
        if not log.exists():
            return None
        _, *options, path = log.read_text().split("\0")[:-1]
        return path, dict(zip(options[::2], options[1::2], strict=True))


@contextlib.contextmanager
def session(**kw):
    with tempfile.TemporaryDirectory() as tmp:
        s = Session(tmp, **kw)
        try:
            yield s
        finally:
            for pid, _ in s.daemons():
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)


EFFECT = {"--transition-type": "random", "--transition-duration": "2", "--transition-fps": "60"}
STILL = {"--transition-type": "none"}

with session() as s:
    lake = s.picture("lake at  dawn.png")
    assert s.run("lake at  dawn.png") == (0, "")
    assert s.shown() == (lake, EFFECT), s.shown()
    assert s.record.read_text() == lake + "\n", s.record.read_text()
    [(_, args)] = s.daemons()
    assert args == ["--no-cache"], args

    (s.root / "shown").unlink()
    assert s.run() == (0, "")
    assert s.shown() == (lake, STILL), s.shown()
    assert len(s.daemons()) == 1, s.daemons()

    code, err = s.run("gone.png")
    assert code and err, (code, err)
    assert s.record.read_text() == lake + "\n", s.record.read_text()

with session() as s:
    assert s.run() == (0, "")
    s.record.parent.mkdir(parents=True)
    s.record.write_text(f"{s.root}/gone.png\n")
    assert s.run() == (0, "")
    assert (s.daemons(), s.shown()) == ([], None), (s.daemons(), s.shown())

# The pick stays recorded for the next login.
with session(broken="yes") as s:
    lake = s.picture("lake.png")
    began = time.monotonic()
    code, err = s.run(lake)
    took = time.monotonic() - began
    assert code and err, (code, err)
    assert 4 < took < 8, took
    assert s.shown() is None, s.shown()
    assert s.record.read_text() == lake + "\n", s.record.read_text()

with session(screens="") as s:
    lake = s.picture("lake.png")
    began = time.monotonic()
    code, err = s.run(lake)
    took = time.monotonic() - began
    assert code and err, (code, err)
    assert 4 < took < 8, took
    assert s.shown() is None, s.shown()

    again = s.start()
    time.sleep(0.5)
    (s.root / "screens").write_text(SCREENS)
    assert s.finish(again) == (0, "")
    assert s.shown() == (lake, STILL), s.shown()
    assert len(s.daemons()) == 1, s.daemons()

with session() as s:
    lake = s.picture("lake.png")
    s.record.parent.mkdir(parents=True)
    s.record.write_text(lake + "\n")
    both = [s.start(), s.start()]
    assert [s.finish(p) for p in both] == [(0, ""), (0, "")]
    assert s.shown() == (lake, STILL), s.shown()
    assert len(s.daemons()) == 1, s.daemons()

    (s.root / "decoding").unlink()
    first = s.start(s.picture("slow.png"))
    while not (s.root / "decoding").exists():
        assert first.poll() is None, s.finish(first)
        time.sleep(0.01)
    hill = s.picture("hill.png")
    assert s.run(hill) == (0, "")
    assert s.finish(first) == (0, "")
    assert s.shown() == (hill, EFFECT), s.shown()
    assert s.record.read_text() == hill + "\n", s.record.read_text()

print("set-wallpaper OK")
