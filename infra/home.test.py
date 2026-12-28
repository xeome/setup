"""Exercise apply.py's home operations with cached pyinfra and a temporary HOME."""
import json
import os
import pathlib
import shlex
import stat
import subprocess
import sys
import tempfile

INFRA = pathlib.Path(__file__).resolve().parent
CACHE = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache") / "uv"

with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    # Not root / "home", which is the repo's tree here.
    home = root / "user"
    units = home / ".config/systemd/user"
    units.mkdir(parents=True)
    put, old, link = (units / name for name in ("new.service", "old.service", "alias.service"))
    other = home / ".config/systemd/user-local/other.service"
    other.parent.mkdir()
    log, order = root / "calls", root / "order"
    (home / ".oh-my-zsh").mkdir()
    state = home / ".local/state/dots"
    state.mkdir(parents=True)
    for key in ("name", "email"):
        (state / key).write_text("fixture\n")
    for rel in ("home/.local/bin/qt-theme", "infra/scripts/link-zen-chrome.sh"):
        script = root / rel
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(f"#!/bin/sh\nprintf '%s\\n' {script.name} >> {shlex.quote(str(order))}\n")
        script.chmod(0o755)

    token, stamp = state / "beszel-token", state / "beszel-agent.sha256"
    asked, releases = root / "asked", root / "infra/releases.toml"
    agent_unit = root / "home/.config/systemd/user/beszel-agent.service"
    agent_unit.parent.mkdir(parents=True)
    agent_unit.write_text("unit 1")

    def pin(agent="1", zjstatus="1"):
        releases.write_text(f'[zjstatus]\nversion = "{zjstatus}"\n[beszel-agent]\nversion = "{agent}"\n')

    def mode(path):
        return oct(stat.S_IMODE(path.stat().st_mode))

    pin()

    systemctl = root / "systemctl"
    systemctl.write_text(f'''#!{sys.executable}
import json, os, sys
from pathlib import Path

def read(path):
    p = Path(path)
    return os.readlink(p) if p.is_symlink() else p.read_text() if p.is_file() else None

with open({str(log)!r}, "a") as out:
    print(json.dumps([sys.argv[1:], [read(p) for p in {list(map(str, (put, old, link, other)))!r}]]), file=out)
with open({str(order)!r}, "a") as out:
    print(sys.argv[2], file=out)
sys.exit(sys.argv[2] == os.environ["FAIL"])
''')
    systemctl.chmod(0o755)
    env = {**os.environ, "HOME": str(home), "PATH": f"{root}:{os.environ['PATH']}",
           "UV_CACHE_DIR": os.environ.get("UV_CACHE_DIR") or str(CACHE), "PYTHONDONTWRITEBYTECODE": "1"}
    deploy = root / "home_ops.py"

    def apply(label, actions, at_reload=None, *, fail=None, beszel=False, restart=False, typed=None):
        log.write_text("")
        order.write_text("")
        asked.write_text("")
        master, slave = os.openpty()
        if typed:
            os.write(master, typed)
        # Without an answer to type, a question fails the apply instead of waiting for one.
        tty = os.ttyname(slave) if typed else str(root / "no-such-tty")
        actions = [(kind, str(path), payload, mode) for kind, path, payload, mode in actions]
        # Use the real apply order without including deploy.py or touching real scripts.
        deploy.write_text(f'''import os, pathlib, runpy, socket, sys
sys.path.insert(0, {str(INFRA)!r})
import askonce, home
os.umask(0o022)
home.ROOT = pathlib.Path({str(root)!r})
home.data.MACHINES[socket.gethostname()] = {{"wm": "hyprland", "text_scale": "fixture", "beszel": {beszel!r}}}
gates, gated, ask_once = home.gates, home.gated, askonce.ask_once
home.gates = lambda hostname: {{**dict.fromkeys(("system", "set-theme", "kvantum", "releases", "fonts")),
                               "beszel-agent": gates(hostname)["beszel-agent"]}}
home.gated = lambda name, *args: gated(name, *args) if name == "beszel-agent" else None

def ask(path, question, text=False):
    new = not path.exists()
    answer = ask_once(path, question, tty={tty!r}, text=text)
    if new:
        with open({str(asked)!r}, "a") as out:
            print(path.name, oct(path.stat().st_mode & 0o777), file=out)
    return answer

askonce.ask_once = ask
home.sources = lambda: []
home.plan = lambda *args: {actions!r}
runpy.run_path({str(INFRA / "apply.py")!r})
''')
        result = subprocess.run(["uvx", "--offline", "pyinfra@3.10.0", "-y", "@local", str(deploy)],
                                env={**env, "FAIL": fail or ""}, cwd=root,
                                check=not fail, capture_output=bool(fail), text=True)
        os.close(master)
        os.close(slave)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        expected = [] if at_reload is None else [[['--user', 'daemon-reload'], at_reload]]
        if restart:
            expected.append([['--user', 'restart', 'beszel-agent.service'], at_reload])
        assert calls == expected, f"{label}: expected systemctl calls {expected!r}, got {calls!r}"
        events = order.read_text().splitlines()
        if at_reload is not None:
            last = ["daemon-reload", "restart"] if restart else ["daemon-reload"]
            assert events[-len(last):] == last, f"{label}: {last} did not run last: {events!r}"
            events = events[:-len(last)]
        assert sorted(events) == ["link-zen-chrome.sh", "qt-theme"], events
        want = "beszel-token 0o600\n" if typed else ""
        assert asked.read_text() == want, f"{label}: expected new answers {want!r}, got {asked.read_text()!r}"
        if fail:
            output = result.stdout + result.stderr
            assert result.returncode != 0, f"{label}: apply unexpectedly succeeded\n{output}"
        if fail == "daemon-reload":
            assert "Run manually: systemctl --user daemon-reload" in output, f"{label}: recovery command missing\n{output}"

    put.write_text("before")
    old.write_text("retired")
    link.symlink_to("old.service")
    update = ("put", put, b"after", 0o644)
    delete = ("remove", old, None, None)
    relink = ("link", link, "new.service", None)
    unrelated = ("put", other, b"other", 0o644)
    apply("mixed batch", [delete, relink, update, unrelated], ["after", None, "new.service", "other"])
    apply("only a changed put", [("put", put, b"newer", 0o644)], ["newer", None, "new.service", "other"])
    apply("only a retired symlink", [("remove", link, None, None)], ["newer", None, None, "other"])
    apply("only a new symlink", [relink], ["newer", None, "new.service", "other"])
    apply("only a retired file", [("remove", put, None, None)], [None, None, "new.service", "other"])
    apply("only an unrelated put", [("put", other, b"new other", 0o644)])
    assert other.read_text() == "new other"
    stale, made = units / "old.service.d", units / "new"
    stale.mkdir()
    (stale / "override.conf").write_text("[Service]\nRestart=always\n")
    apply("only directory creation", [("dir", made, None, 0o755)])
    apply("only removal of a drop-in directory", [("remove", stale, None, None)],
          [None, None, "new.service", "new other"])
    assert made.is_dir() and not stale.exists()
    apply("only removal of an empty directory", [("remove", made, None, None)],
          [None, None, "new.service", "new other"])
    assert not made.exists()
    apply("no actions", [])
    apply("reload failure", [update], ["after", None, "new.service", "new other"], fail="daemon-reload")
    pin(agent="2")
    apply("a new agent version where beszel is false", [])
    assert not token.exists() and not stamp.exists()

    now = ["after", None, "new.service", "new other"]
    apply("the first apply where beszel is true", [], now, beszel=True, restart=True, typed=b"first token\n")
    assert token.read_text() == "first token"
    assert mode(stamp) == "0o644", f"the token's umask reached the rest of the apply: {mode(stamp)}"
    apply("nothing changed", [], beszel=True)
    pin(agent="2", zjstatus="2")
    apply("another release's new version", [], beszel=True)
    pin(agent="3", zjstatus="2")
    apply("a new agent version", [], now, beszel=True, restart=True)
    apply("nothing changed since the new version", [], beszel=True)

    agent_unit.write_text("unit 2")
    apply("a changed unit", [("put", put, b"agent", 0o644)], ["agent", *now[1:]], beszel=True, restart=True)
    now[0] = "agent"

    token.write_text("second token")
    token.chmod(0o644)
    apply("a replaced token", [], now, beszel=True, restart=True)
    assert mode(token) == "0o600", mode(token)
    token.chmod(0o640)
    apply("only the token's mode", [], beszel=True)
    assert mode(token) == "0o600", mode(token)

    # Neither retry has a unit change left to plan.
    agent_unit.write_text("unit 3")
    apply("reload failure before a restart", [("put", put, b"later", 0o644)], ["later", *now[1:]],
          beszel=True, fail="daemon-reload")
    now[0] = "later"
    apply("the apply after a failed reload", [], now, beszel=True, restart=True)
    agent_unit.write_text("unit 4")
    apply("restart failure", [], now, beszel=True, restart=True, fail="restart")
    apply("the apply after a failed restart", [], now, beszel=True, restart=True)
    apply("nothing changed since the failures", [], beszel=True)

    token.unlink()
    apply("beszel is false and the token is deleted", [])
    apply("the same token typed again, and a restart failure", [], now, beszel=True, restart=True,
          typed=b"second token\n", fail="restart")
    assert token.read_text() == "second token"
    apply("the apply after the same token and a failed restart", [], now, beszel=True, restart=True)
    apply("nothing changed since the same token", [], beszel=True)

    pin(agent="4")
    apply("a new agent version where beszel is false and a token is left", [])

print("home ops OK")
