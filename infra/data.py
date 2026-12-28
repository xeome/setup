"""
The one copy of the graphite palette, the terminal colours and what differs
between machines. home.py renders the templates in home/ from it, apply.py
gates the system half on system_inputs(), and tools/ reads it too.

Every reader loads this file by path, because `python3 -I` drops the script's
own directory from sys.path. tools/data.test.py fails when a value here is
written out anywhere else in the repo.
"""

def channels(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def rgb(h):
    return ", ".join(map(str, channels(h)))


def rgba(h):
    return f"rgba({rgb(h)}, {round(int(h[7:9] or 'ff', 16) / 255, 2):g})"


def qt(h):
    return f"#{h[7:9] or 'ff'}{h[1:7]}".upper()


# graphite-ui's tokens (~/.claude/skills/graphite-ui/
# assets/tokens.css), the owner's exact values. Opaque colours are #rrggbb,
# translucent ones #rrggbbaa, with the token's alpha rounded to a byte.
PALETTE: dict[str, dict] = {
    "dark": {
        "ground": "#08090a",
        "panel": "#0f1012",
        "raised": "#17181b",
        "well": "#0b0c0e",
        "rule": "#2a2b30",
        "grid": "#1c1d21",

        "text": "#d7d9de",
        "bright": "#f5f6f7",
        "dim": "#8c919b",

        "ok": "#62bb78",
        "cool": "#62a6b0",
        "warm": "#e5ae52",
        "hot": "#e2715a",

        "s1": "#5c96df", "s2": "#d2794f", "s3": "#36a996", "s4": "#b48e23",
        "s5": "#cc729e", "s6": "#68a65a", "s7": "#9a83d8", "s8": "#d67271",

        "line": "#ffffff13",
        "line2": "#ffffff1f",
        "ring": "#00000080",
        "lift": "#ffffff09",
        "hover": "#ffffff09",
        "sel": "#ffffff11",
        "shadow": "#00000073",
    },
    "light": {
        "ground": "#eeeef0",
        "panel": "#ffffff",
        "raised": "#ffffff",
        "well": "#f7f7f8",
        "rule": "#c9c9cf",
        "grid": "#ebebee",
        "text": "#2a2b30",
        "bright": "#0b0b0d",
        "dim": "#61646c",
        "ok": "#006629",
        "cool": "#17606a",
        "warm": "#7b5000",
        "hot": "#a32e11",
        "s1": "#346db2", "s2": "#a85329", "s3": "#107869", "s4": "#85670a",
        "s5": "#a44e7a", "s6": "#3d792f", "s7": "#755eaf", "s8": "#ad4e4f",
        "line": "#00000016",
        "line2": "#00000024",
        "ring": "#00000009",
        "lift": "#ffffff00",
        "hover": "#00000009",
        "sel": "#0000000e",
        "shadow": "#00000014",
    },
}
_DARK, _LIGHT = PALETTE["dark"], PALETTE["light"]


def over(top, under):
    a = int(top[7:9], 16) / 255
    return "#" + "".join(f"{round(t * a + u * (1 - a)):02x}" for t, u in zip(channels(top), channels(under)))


def mix(a, b, t):
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(channels(a), channels(b)))


for _p in PALETTE.values():
    _p["flat"] = {
        "line": over(_p["line"], _p["ground"]),
        "hover": over(_p["hover"], _p["ground"]),
        "sel": over(_p["line2"], _p["ground"]),
        "hoverRaised": over(_p["hover"], _p["raised"]),
    }


# Bright is the same hue
# mixed toward `text`, never toward the background, so every one keeps 4.5:1
# on the panel (tools/data.test.py checks it). Colour 0 is not a true black:
# text in it must stay faintly visible (held at 1.5-2:1).
def _terminal(p, black):
    hues = {"red": p["hot"], "green": p["ok"], "yellow": p["warm"], "blue": p["s1"],
            "magenta": p["s7"], "cyan": p["cool"]}
    return {
        "normal": {"black": black, **hues, "white": p["text"]},
        "bright": {"black": p["dim"], **{k: mix(v, p["text"], 0.3) for k, v in hues.items()},
                   "white": p["bright"]},
        "background": p["panel"],
        "foreground": p["text"],
        "cursor": p["bright"],
        "cursorText": p["panel"],
        "selection": over(p["line2"], p["panel"]),
    }


TERMINAL = {"dark": _terminal(_DARK, "#3a3b3f"), "light": _terminal(_LIGHT, _LIGHT["text"])}
TERMINAL["light"]["normal"]["white"] = _LIGHT["rule"]


def ansi(mode):
    return [*TERMINAL[mode]["normal"].values(), *TERMINAL[mode]["bright"].values()]


# Set on the kernel cmdline.
CONSOLE = ["#000000", *ansi("dark")[1:]]

# What differs between machines. Every machine must be listed: there is no
# default. Laptop or desktop is left out: infra/deploy.py asks hostnamectl.
#
#   wm          hyprland or sway: picks the compositor config and its packages.
#   lock_output the output hyprlock puts its input field, player and system info on.
#   text_scale  multiplies GTK and quickshell text; terminals stay at 11pt.
#   beszel      whether apply.py asks for a Beszel token and starts the agent. The
#               binary and its unit land everywhere; without a token the unit is skipped.
#   monitors    each output, and the workspaces it holds.
MACHINES = {
    "xeome-desktop": {
        "wm": "hyprland",
        "lock_output": "DP-3",
        # 1.1 is a compromise for the 27" 1440p at 65 cm: 1.35 reached the 12'
        # x-height reading floor but looked too big. The ultrabook gets there
        # through monitor scale 2, so its text stays at 1.
        "text_scale": 1.1,
        "beszel": True,
        "monitors": [
            {"output": "HDMI-A-1", "mode": "2560x1440@75", "position": "0x0", "scale": 1, "workspaces": [1, 4]},
            {"output": "DP-3", "mode": "1920x1080@144", "position": "2560x360", "scale": 1,
             "workspaces": [2, 3, 5, 6, 7, 8, 9]},
        ],
    },
    "emin-ultrabook": {
        "wm": "hyprland",
        "lock_output": "eDP-1",
        "text_scale": 1,
        "beszel": True,
        "monitors": [
            {"output": "DP-3", "mode": "3840x2160@60", "position": "0x0", "scale": 2, "workspaces": [2, 4, 5, 6]},
            {"output": "eDP-1", "mode": "1920x1200@60", "position": "0x1080", "scale": 1,
             "workspaces": [1, 3, 7, 8, 9]},
        ],
    },
    # HP ProBook running swayfx, docked to an HP E24 G4. eDP-1 sits left of the
    # external. Undocking is safe: sway ignores output directives for outputs
    # that aren't connected, and HDMI-A-1's workspaces fall back to the only
    # screen left.
    "emin-probook": {
        "wm": "sway",
        "lock_output": "eDP-1",
        "text_scale": 1,
        "beszel": False,
        "monitors": [
            {"output": "eDP-1", "mode": "1920x1080@60", "position": "0x0", "scale": 1, "workspaces": [1, 3]},
            {"output": "HDMI-A-1", "mode": "1920x1080@60", "position": "1920x0", "scale": 1,
             "workspaces": [2, 4, 5, 6, 7, 8, 9]},
        ],
    },
}


def system_inputs(hostname):
    """All the system half (infra/deploy.py) reads from this file. apply.py
    runs that half again when this changes, and only then."""
    m = MACHINES[hostname]
    vt = [f"vt.default_{name}=" + ",".join(str(channels(c)[i]) for c in CONSOLE)
          for i, name in enumerate(("red", "grn", "blu"))]
    return {"hostname": hostname, "wm": m["wm"], "vt": vt}
