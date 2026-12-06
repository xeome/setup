"""
What this repo puts in ~. home/ holds every file at the path it has under ~,
a `.j2` suffix marks a Jinja2 template, and git's own modes carry +x and
symlinks. What a path alone cannot say is the manifest below.

plan() reads home/ and ~ and returns only what differs, so an apply that
changes nothing hands pyinfra no file op. ops() turns that into pyinfra
operations. The repo wins over an edit made in ~: `dots --dry --diff` shows
what an apply would overwrite.

    python3 -I infra/home.py   # self-check
"""
import base64
import filecmp
import hashlib
import io
import json
import os
import pathlib
import re
import runpy
import shlex
import stat
import subprocess
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
data = types.SimpleNamespace(**runpy.run_path(str(ROOT / "infra/data.py")))


def imports_managed(text):
    """vicinae's settings.json with chezmoi.json among its imports. The file is
    vicinae's own: its GUI rewrites it whole. It is JSONC, so it is edited as
    text, matched loosely enough for any spacing the GUI writes."""
    imports = re.search(r'"imports"\s*:\s*\[(\s*\])?', text)
    if '"chezmoi.json"' in text:
        return text
    if not text.strip():
        return '{\n   "imports": ["chezmoi.json"]\n}\n'
    if imports:
        # An empty list gets no trailing comma.
        entry = '"imports": ["chezmoi.json"]' if imports[1] else imports[0] + '"chezmoi.json", '
        return text[: imports.start()] + entry + text[imports.end():]
    # The first line that opens the object; the header above it is comments.
    lines = text.splitlines(keepends=True)
    i = next(n for n, line in enumerate(lines) if line.lstrip().startswith("{"))
    lines.insert(i + 1, '   "imports": ["chezmoi.json"],\n')
    return "".join(lines)


def drops_font_family(text):
    """vicinae's settings.json without font.normal.family, which its GUI writes
    and which hides Vicinae's default family ("auto", its bundled Inter).
    Edited as text, like imports_managed, so the comment header and everything
    else stay byte for byte.
    A hand-added // comment elsewhere passes untouched but one in a font file stops."""
    if '"font"' not in text:
        return text
    decode, space = json.JSONDecoder().raw_decode, re.compile(r"\s*")

    def members(i):
        """(key, key start, value start, value end)."""
        if text[i] != "{":
            return []
        found, i = [], space.match(text, i + 1).end()
        while text[i] != "}":
            key, colon = decode(text, i)
            value = space.match(text, space.match(text, colon).end() + 1).end()
            end = decode(text, value)[1]
            found.append((key, i, value, end))
            i = space.match(text, end).end()
            if text[i] == ",":
                i = space.match(text, i + 1).end()
        return found

    lines = text.splitlines(keepends=True)
    start = next((len("".join(lines[:n])) + line.index("{") for n, line in enumerate(lines)
                  if line.lstrip().startswith("{")), None)
    if start is None:
        return text
    path = []
    for name in ("font", "normal", "family"):
        found = members(start)
        n = next((n for n, m in enumerate(found) if m[0] == name), None)
        if n is None:
            return text
        path.append((found, n))
        start = found[n][2]
    while len(path) > 1 and len(path[-1][0]) == 1:
        path.pop()
    found, n = path[-1]
    if n + 1 < len(found):
        cut = found[n][1], found[n + 1][1]
    elif n:
        cut = found[n - 1][3], found[n][3]
    else:
        cut = found[n][1], found[n][3]
    return text[: cut[0]] + text[cut[1]:]


def vicinae_settings(text):
    # imports_managed returns early once chezmoi.json is imported.
    return drops_font_family(imports_managed(text))


def enables_theme(text):
    """Vencord's settings.json with graphite.theme.css in enabledThemes, and
    nothing else changed. The file is Vencord's own: its GUI rewrites it and
    its cloud sync replaces it."""
    settings = json.loads(text) if text.strip() else {}
    themes = settings.setdefault("enabledThemes", [])
    if "graphite.theme.css" in themes:
        return text
    themes.append("graphite.theme.css")
    return json.dumps(settings, indent=4)


# Directories that hold only what home/ has for them: an apply deletes
# anything else it finds in one.
EXACT = {
    ".config/emoji", ".config/ghostty/themes", ".config/gtk-4.0", ".config/hypr/bin", ".config/hypr/lua_modules",
    ".config/mpv", ".config/mpv/fonts", ".config/mpv/script-opts", ".config/mpv/scripts", ".config/quickshell",
    ".config/quickshell/xeome", ".config/sway/conf.d", ".config/vesktop/themes", ".local/share/themes",
    ".local/share/themes/graphite-dark", ".local/share/themes/graphite-light", ".local/share/vicinae/themes",
}
PRIVATE = {
    ".config/alacritty/alacritty.toml", ".config/cli-proxy-api/config.yaml", ".config/equibop", ".config/htop", ".config/htop/htoprc", ".config/mpv",
    ".config/rbw", ".config/rbw/config.json", ".config/vesktop", ".config/wtf/config.yml", ".local/share", ".ssh",
    ".ssh/config", ".ssh/config.d/01-globals.conf", ".ssh/controlmasters",
}
# apply writes these once; they hold per-machine state (a key typed in by hand).
CREATE = {".config/hypr/user.local.lua", ".config/cli-proxy-api/config.yaml"}
# Not written on a machine with this wm, and an exact directory under one of
# these keeps what it has. hyprlock is the lock screen on every machine, so
# hyprlock.conf and the bin/ scripts its labels call are not listed.
IGNORED = {
    "sway": (".config/hypr/hyprland.lua", ".config/hypr/user.local.lua", ".config/hypr/lua_modules"),
    "hyprland": (".config/sway",),
}
MERGES = {
    ".config/vicinae/settings.json": vicinae_settings,
    ".config/vesktop/settings/settings.json": enables_theme,
    # Equibop runs Equicord, a Vencord fork that keeps enabledThemes in the same place.
    ".config/equibop/settings/settings.json": enables_theme,
}
# Paths this repo once wrote and no longer has, and stale files left beside a
# config it now writes. Deleting a file from home/ leaves it in ~ unless its
# directory is exact: list it here until every machine has applied.
RETIRED = (".local/bin/sessionizer", ".local/share/sessionizer",
           ".config/zellij/config.kdl.bak", ".config/zellij/config.kdl.bak.1",
           ".local/share/gpg-key.asc.age")


def sources(root=ROOT):
    """Every file under home/ that git tracks or would track, relative to it.
    From the repo root, because `git ls-files home/` run from infra/ lists
    nothing. A tracked file deleted from the working tree is left out."""
    # -z: without it git quotes a path that is not ASCII.
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "-co", "--exclude-standard", "home/"],
                         capture_output=True, text=True, check=True).stdout.split("\0")
    return [p.removeprefix("home/") for p in out if p and os.path.lexists(root / p)]


def renderer(hostname, home):
    import jinja2

    env = jinja2.Environment(loader=jinja2.FileSystemLoader(ROOT / "infra/templates"),
                             undefined=jinja2.StrictUndefined, keep_trailing_newline=True)

    def fail(message):
        raise ValueError(f"{hostname}: {message}")

    env.filters["quote"] = lambda v: json.dumps(str(v), ensure_ascii=False)
    env.globals.update(
        palette=data.PALETTE, term=data.TERMINAL, ansi=data.ansi, rgb=data.rgb, rgba=data.rgba, qt=data.qt,
        m=data.MACHINES[hostname], home=str(home), uid=os.getuid(),
        # Asked once per machine by apply.py.
        user=lambda key: (state(home) / key).read_text().strip(),
        b64=lambda path: base64.b64encode((ROOT / path).read_bytes()).decode(),
        fail=fail,
    )
    return lambda text: env.from_string(text).render().encode()


def plan(hostname, home, sources, tree=ROOT / "home"):
    """What an apply has to do to `home` for it to hold `sources`, the files
    under `tree`: a list of (kind, path, payload, mode).

        ("dir", path, None, mode)        make the directory, or fix its mode
        ("put", path, bytes | src, mode) write the file, or fix its mode
        ("link", path, target, None)
        ("remove", path, None, None)
    """
    if not sources:
        # Every file in an exact directory would be planned as a stray.
        raise ValueError("no sources: home/ lists no files")
    home, tree = pathlib.Path(home), pathlib.Path(tree)
    ignored = IGNORED[data.MACHINES[hostname]["wm"]]

    def skipped(rel):
        return any(rel == i or rel.startswith(i + "/") for i in ignored)

    def mode_of(path):
        return stat.S_IMODE(path.lstat().st_mode)

    render = renderer(hostname, home)
    wanted = {}
    for src in sources:
        rel = src.removesuffix(".j2")
        if not skipped(rel):
            wanted[rel] = tree / src
    wanted.update({rel: merge for rel, merge in MERGES.items() if not skipped(rel)})
    dirs = sorted({str(p) for rel in wanted for p in pathlib.PurePath(rel).parents if str(p) != "."})

    made, removed, linked, put = [], [], [], []
    for rel in dirs:
        mode = 0o700 if rel in PRIVATE else 0o755
        if not (home / rel).is_dir() or mode_of(home / rel) != mode:
            made.append(("dir", str(home / rel), None, mode))

    for rel, src in sorted(wanted.items()):
        dest = home / rel
        if rel in MERGES:
            now = dest.read_text() if dest.is_file() else ""
            new = src(now)
            payload, same = new.encode(), new == now and dest.is_file()
        elif src.is_symlink():
            target = os.readlink(src)
            if not dest.is_symlink() or os.readlink(dest) != target:
                linked.append(("link", str(dest), target, None))
            continue
        elif rel in CREATE and os.path.lexists(dest):
            continue
        elif src.suffix == ".j2":
            payload = render(src.read_text())
            same = dest.is_file() and dest.read_bytes() == payload
        else:
            payload = str(src)
            same = dest.is_file() and filecmp.cmp(src, dest, shallow=False)
        mode = 0o600 if rel in PRIVATE else 0o755 if not callable(src) and os.access(src, os.X_OK) else 0o644
        if dest.is_symlink() or dest.is_dir():
            # A put would follow the link and overwrite the file it points to,
            # or land inside the directory.
            removed.append(("remove", str(dest), None, None))
            same = False
        if not same or mode_of(dest) != mode:
            put.append(("put", str(dest), payload, mode))

    for rel in sorted(EXACT):
        if skipped(rel) or not (home / rel).is_dir():
            continue
        for name in sorted(os.listdir(home / rel)):
            child = f"{rel}/{name}"
            if child not in wanted and child not in dirs and not skipped(child):
                removed.append(("remove", str(home / child), None, None))
    removed += [("remove", str(home / rel), None, None) for rel in RETIRED if os.path.lexists(home / rel)]
    # A removal has to come before the put to the same path.
    return made + removed + linked + put


def ops(actions):
    from pyinfra.operations import files

    unit_dir = pathlib.Path.home() / ".config/systemd/user"
    reload_units = False
    for kind, path, payload, mode in actions:
        if kind == "dir":
            files.directory(name=path, path=path, mode=f"{mode:o}")
            continue
        if kind == "remove" and os.path.islink(path):
            files.link(name=f"Remove {path}", path=path, present=False)
        elif kind == "remove" and os.path.isdir(path):
            files.directory(name=f"Remove {path}", path=path, present=False)
        elif kind == "remove":
            files.file(name=f"Remove {path}", path=path, present=False)
        elif kind == "link":
            files.link(name=path, path=path, target=payload, force=True)
        else:
            # Explicit mode: the local connector copies from a 0600 temp file.
            files.put(name=path, src=io.BytesIO(payload) if isinstance(payload, bytes) else payload, dest=path,
                      mode=f"{mode:o}", create_remote_dir=False)
        if unit_dir in pathlib.Path(path).parents:
            reload_units = True
    return reload_units


def state(home):
    return pathlib.Path(home) / ".local/state/dots"


def gates(hostname):
    """{step: its inputs}. apply.py runs a gated step only when a byte of its
    inputs changed since the step last succeeded."""
    infra = ROOT / "infra"
    system = [infra / name for name in ("deploy.py", "cmdline.py", "askonce.py")]
    for path in sorted((infra / "files").rglob("*")):
        if path.is_file():
            system += [str(path.relative_to(infra)), path]
    return {
        # Everything the system half reads, and nothing else of data.py: a
        # change to the palette or to another machine asks for no password.
        "system": system + [repr(data.system_inputs(hostname))],
        "set-theme": [infra / "scripts/set-theme.sh"],
        "kvantum": [repr(data.PALETTE), ROOT / "tools/kvantum.py", ROOT / "home/.config/quickshell/xeome/grain-ground.png"],
        "fonts": [infra / "scripts/configure-fonts.sh", repr(data.MACHINES[hostname]["text_scale"])],
        "releases": [infra / "releases.toml", infra / "releases.py"],
    }


def stale(name, inputs, home):
    digest = hashlib.sha256()
    for i in inputs:
        digest.update(hashlib.sha256(i.read_bytes() if isinstance(i, pathlib.Path) else i.encode()).digest())
    stamp = state(home) / f"{name}.sha256"
    return None if stamp.is_file() and stamp.read_text() == digest.hexdigest() else digest.hexdigest()


def gated(name, inputs, home, step):
    """The stamp is an operation, not
    a write here: this runs while pyinfra plans, in a dry run too, and pyinfra
    stops at the first failed operation, so a failed step is never stamped."""
    from pyinfra.operations import server

    digest = stale(name, inputs, home)
    if digest:
        step()
        stamp = shlex.quote(str(state(home) / f"{name}.sha256"))
        server.shell(name=f"Stamp {name}", commands=[
            f"mkdir -p {shlex.quote(str(state(home)))} && printf %s {digest} > {stamp}"])


if __name__ == "__main__":
    import shutil
    import tempfile

    def do(actions):
        """What ops() has pyinfra do, done here, so each case can plan again."""
        for kind, dest, payload, mode in actions:
            dest = pathlib.Path(dest)
            if kind == "dir":
                dest.mkdir(exist_ok=True)
                dest.chmod(mode)
            elif kind == "put":
                dest.write_bytes(payload if isinstance(payload, bytes) else pathlib.Path(payload).read_bytes())
                dest.chmod(mode)
            elif kind == "link":
                dest.unlink(missing_ok=True)
                dest.symlink_to(payload)
            elif dest.is_dir() and not dest.is_symlink():
                shutil.rmtree(dest)
            else:
                dest.unlink()

    def kinds(actions):
        return sorted((kind, str(pathlib.Path(dest).relative_to(home))) for kind, dest, _, _ in actions)

    def mode(rel):
        return stat.S_IMODE((home / rel).lstat().st_mode)

    assert MERGES[".config/vicinae/settings.json"] is vicinae_settings
    sway = next(h for h, m in data.MACHINES.items() if m["wm"] == "sway")
    hypr = next(h for h, m in data.MACHINES.items() if m["wm"] == "hyprland")
    # The manifest of a made-up tree, so the cases do not move when home/ does.
    EXACT, PRIVATE, CREATE, RETIRED = {"a", "wm/only"}, {"secret", "secret/key"}, {"once"}, ("old",)
    IGNORED = {"hyprland": ("wm",), "sway": ()}
    MERGES = {"merged/list": lambda text: text if "ours" in text else text + "ours\n"}

    with tempfile.TemporaryDirectory() as tmp:
        repo, home = pathlib.Path(tmp, "repo"), pathlib.Path(tmp, "home")
        tree = repo / "home"
        home.mkdir()
        files = {"a/kept": "kept\n", "a/çay": "a name git quotes\n", "a/tpl.j2": "{{ palette.dark.text }} {{ m.wm }} {{ rgba(palette.dark.line) }}\n",
                 "run": "#!/bin/sh\n", "once": "default\n", "wm/only/x": "x\n", "secret/key": "k\n"}
        for rel, text in files.items():
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
            (tree / rel).write_text(text)
        (tree / "run").chmod(0o755)
        (tree / "link").symlink_to("a/kept")
        subprocess.run(["git", "init", "-q", repo], check=True)
        srcs = sources(repo)
        assert sorted(srcs) == sorted([*files, "link"]), srcs

        try:
            plan(sway, home, [], tree)
        except ValueError:
            pass
        else:
            raise AssertionError("an empty source list planned: every file in an exact dir would be a stray")

        do(plan(sway, home, srcs, tree))
        assert (home / "a/kept").read_text() == "kept\n"
        dark = data.PALETTE["dark"]
        assert (home / "a/tpl").read_text() == f"{dark['text']} sway rgba(255, 255, 255, 0.08)\n", (home / "a/tpl").read_text()
        assert not (home / "a/tpl.j2").exists()
        assert os.readlink(home / "link") == "a/kept"
        assert (home / "merged/list").read_text() == "ours\n"
        got = {rel: oct(mode(rel)) for rel in ("a", "a/kept", "run", "secret", "secret/key", "once")}
        want = {"a": "0o755", "a/kept": "0o644", "run": "0o755", "secret": "0o700", "secret/key": "0o600", "once": "0o644"}
        assert got == want, got
        assert plan(sway, home, srcs, tree) == [], f"a synced home still plans {kinds(plan(sway, home, srcs, tree))}"

        (home / "a/stray").write_text("s")
        (home / "a/straydir").mkdir()
        (home / "a/straydir/x").write_text("s")
        actions = plan(sway, home, srcs, tree)
        assert kinds(actions) == [("remove", "a/stray"), ("remove", "a/straydir")], kinds(actions)
        do(actions)
        assert sorted(p.name for p in (home / "a").iterdir()) == ["kept", "tpl", "çay"]

        (home / "wm/only/stray").write_text("s")
        (home / "wm/only/x").write_text("edited")
        # (a/tpl renders the wm, so the other machine has that one file to write.)
        assert kinds(plan(hypr, home, srcs, tree)) == [("put", "a/tpl")], kinds(plan(hypr, home, srcs, tree))
        assert kinds(plan(sway, home, srcs, tree)) == [("put", "wm/only/x"), ("remove", "wm/only/stray")]
        do(plan(sway, home, srcs, tree))

        (home / "once").write_text("mine")
        assert plan(sway, home, srcs, tree) == []
        assert (home / "once").read_text() == "mine"

        (home / "merged/list").write_text("theirs\n")
        do(plan(sway, home, srcs, tree))
        assert (home / "merged/list").read_text() == "theirs\nours\n"
        assert plan(sway, home, srcs, tree) == []

        (home / "old").write_text("retired")
        actions = plan(sway, home, srcs, tree)
        assert kinds(actions) == [("remove", "old")], kinds(actions)
        do(actions)
        assert not (home / "old").exists()

        # A link pointed elsewhere, as `systemctl --user enable` leaves one.
        (home / "link").unlink()
        (home / "link").symlink_to("/elsewhere")
        actions = plan(sway, home, srcs, tree)
        assert kinds(actions) == [("link", "link")], kinds(actions)
        do(actions)
        assert os.readlink(home / "link") == "a/kept"

        (home / "a/kept").chmod(0o600)
        (home / "secret").chmod(0o755)
        (home / "run").write_text("edited")
        (home / "link").unlink()
        (home / "link").write_text("a file now")
        (home / "secret/key").unlink()
        (home / "secret/key").symlink_to("../a/kept")
        actions = plan(sway, home, srcs, tree)
        want = [("dir", "secret"), ("link", "link"), ("put", "a/kept"), ("put", "run"), ("put", "secret/key"), ("remove", "secret/key")]
        assert kinds(actions) == want, kinds(actions)
        do(actions)
        assert (oct(mode("a/kept")), oct(mode("secret")), oct(mode("run"))) == ("0o644", "0o700", "0o755")
        assert (home / "run").read_text() == "#!/sh\n".replace("/sh", "/bin/sh") and os.readlink(home / "link") == "a/kept"
        assert not (home / "secret/key").is_symlink() and (home / "a/kept").read_text() == "kept\n", "a put wrote through a link"
        assert plan(sway, home, srcs, tree) == []

        one = stale("step", [tree / "run", "text"], home)
        assert one and stale("step", [tree / "run", "text"], home) == one
        (home / ".local/state/dots").mkdir(parents=True)
        (home / ".local/state/dots/step.sha256").write_text(one)
        assert stale("step", [tree / "run", "text"], home) is None
        assert stale("step", [tree / "run", "other"], home) not in (None, one)
        (tree / "run").write_text("#!/bin/sh\nchanged\n")
        assert stale("step", [tree / "run", "text"], home) not in (None, one)

    def jsonc(text):
        return json.loads("".join(line for line in text.splitlines(keepends=True) if not line.lstrip().startswith("//")))

    header = "// written by the GUI\n//\n// see the docs\n\n"
    override = '"font": {\n      "rendering": "native",\n      "normal": {\n         "family": "SF Pro Display"\n      }\n   }'
    theme = '"theme": {\n      "dark": {\n         "name": "graphite"\n      }\n   }'
    desktop = header + '{\n   "imports": ["chezmoi.json"],\n   ' + override + ',\n   ' + theme + '\n}\n'
    want = {"imports": ["chezmoi.json"], "font": {"rendering": "native"}, "theme": {"dark": {"name": "graphite"}}}
    only = '"font": {\n      "normal": {\n         "family": "SF Pro Display"\n      }\n   }'
    no_font = header + '{\n   ' + theme + '\n}\n'
    no_family = header + '{\n   "font": {\n      "rendering": "native"\n   },\n   ' + theme + '\n}\n'
    provider = '"providers": {\n      "x": {\n         "preferences": {\n            "family": "keep"\n         }\n      }\n   }'
    with_size = '{\n   "font": {\n      "normal": {\n         "family": "SF Pro Display",\n         "size": 12\n      }\n   }\n}\n'
    got = drops_font_family(desktop)
    assert jsonc(got) == want and got.startswith(header), got
    assert jsonc(drops_font_family('{\n   ' + theme + ',\n   ' + only + '\n}\n')) == {"theme": {"dark": {"name": "graphite"}}}
    assert jsonc(drops_font_family('{\n   ' + only + ',\n   ' + theme + '\n}\n')) == {"theme": {"dark": {"name": "graphite"}}}
    assert drops_font_family(no_font) is no_font
    assert drops_font_family(no_family) is no_family
    mine = '{ // mine\n   ' + theme + '\n}\n'
    assert drops_font_family(mine) is mine
    try:
        drops_font_family('{ // mine\n   ' + override + '\n}\n')
        raise AssertionError("a font block that can't be read went through")
    except json.JSONDecodeError:
        pass
    assert jsonc(drops_font_family('{\n   ' + provider + ',\n   ' + override + '\n}\n')) == {
        "providers": {"x": {"preferences": {"family": "keep"}}}, "font": {"rendering": "native"}}
    assert jsonc(vicinae_settings(desktop)) == want
    assert jsonc(drops_font_family(with_size)) == {"font": {"normal": {"size": 12}}}
    gui = jsonc(vicinae_settings(header + '{\n   ' + override + ',\n   ' + theme + '\n}\n'))
    assert "chezmoi.json" in gui["imports"] and "normal" not in gui["font"], gui
    # ~/.config/equibop-flags.conf read as /usr/bin/equibop reads it
    flags_tpl = (ROOT / "home/.config/equibop-flags.conf.j2").read_text()
    base = ["--proxy-server=socks5://127.0.0.1:1080", "--enable-features=AcceleratedVideoEncoder,VaapiIgnoreDriverChecks"]

    def equibop_args(host):
        text = renderer(host, home)(flags_tpl).decode()
        return [w for line in text.splitlines() if not line.startswith("#") for w in line.split()]

    def screen(scale):
        return {"output": "X", "mode": "1920x1080@60", "position": "0x0", "scale": scale, "workspaces": [1]}

    for host, m in list(data.MACHINES.items()):
        want = base + ([f"--force-device-scale-factor={m['text_scale']}"] if m["text_scale"] != 1 else [])
        assert equibop_args(host) == want, (host, equibop_args(host))
    made_up = {"made-up-125": {"wm": "hyprland", "text_scale": 1.25, "monitors": [screen(1), screen(1)]}}
    for i in range(3):
        made_up[f"made-up-scaled-{i}"] = {"wm": "hyprland", "text_scale": 1.1,
                                          "monitors": [screen(2 if n == i else 1) for n in range(3)]}
    data.MACHINES.update(made_up)
    try:
        args = equibop_args("made-up-125")
        assert args == base + ["--force-device-scale-factor=1.25"], args
        for i in range(3):
            host = f"made-up-scaled-{i}"
            try:
                equibop_args(host)
            except ValueError as e:
                assert host in str(e), e
            else:
                raise AssertionError(f"{host}: rendered a scale factor over a scale-2 monitor")
    finally:
        for host in made_up:
            del data.MACHINES[host]
    # hyprlock's label sizes are the bar's (Theme.qml.j2) in points: Pango reads font_size at 96 dpi.
    lock_tpl = (ROOT / "home/.config/hypr/hyprlock.conf.j2").read_text()
    for host, m in data.MACHINES.items():
        body = round(14 * m["text_scale"])
        caption, title = round(round(body * 0.8) * 0.75), round(round(body * 1.2) * 0.75)
        body = round(body * 0.75)
        doto = (150, "Doto @ROND=100,wght=900")
        want = {"%H": doto, "%M": doto, "%d %b": (title, "Inter Variable @wght=650"),
                "--title": (title, "Inter Variable @wght=650"), "weather.sh": (body, "Inter Variable @wght=550"),
                "infonlock": (body, "Inter Variable @wght=550"), "--artist": (body, "Inter Variable @wght=550"),
                "--length": (caption, "Inter Variable @wght=550"), "--source": (caption, "Inter Variable @wght=550"),
                "--album": (caption, "Inter Variable @wght=550"), "--status": (14, "Inter Variable @wght=550")}
        got, fields = {}, []
        for kind, block in re.findall(r"^(label|input-field) \{\n(.*?)^\}", renderer(host, home)(lock_tpl).decode(), re.M | re.S):
            props = dict(re.findall(r"^\s*(\w+) = (.*)$", block, re.M))
            if kind == "input-field":
                fields.append(props["font_family"])
            else:
                got[next(k for k in want if k in props["text"])] = (int(props["font_size"]), props["font_family"])
        assert got == want, (host, got)
        assert fields == ["Inter Variable @wght=550"], (host, fields)
    # default.kdl and default.swap.kdl each hold a copy of the zjstatus block.
    zjstatus = [[line.strip() for line in re.search(
        r'^( *)plugin location="file:~/.local/share/zellij/plugins/zjstatus\.wasm" \{\n(.*?)^\1\}',
        (ROOT / "home/.config/zellij/layouts" / name).read_text(), re.M | re.S)[2].splitlines()]
        for name in ("default.kdl", "default.swap.kdl")]
    assert zjstatus[0] == zjstatus[1], "zjstatus block differs between default.kdl and default.swap.kdl"
    print("home OK")
