#!/usr/bin/env python3
"""python3 -I tools/themes.test.py

Without a viewer gtk4-broadwayd draws one or two frames a second, so every state
sits on a widget of its own, set before the window opens, and one capture of the
window holds them all. The labels are full blocks and the icon is a solid
square, so the pixel in their middle is the colour of the text.

THEMES_PNG=<folder> also saves every capture there.
"""
import configparser
import json
import os
import pathlib
import re
import runpy
import select
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODES = {"dark": "graphiteDark", "light": "graphite"}
BLOCK, ICON = "███", "media-playback-stop-symbolic"
SIDES = ("left", "right", "top", "bottom")
STATES = ("rest", "hover", "pressed", "pressed hover")
KINDS = {"plain": (), "suggested": ("suggested-action",), "destructive": ("destructive-action",),
         "flat": ("flat",), "flat suggested": ("flat", "suggested-action"),
         "flat destructive": ("flat", "destructive-action")}
failures = []


def fail(number, what):
    failures.append((number, what))


def channels(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def contrast(a, b):
    def luminance(c):
        r, g, b = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in (v / 255 for v in c)]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def near(a, b):
    return all(abs(x - y) <= 1 for x, y in zip(a, b))


class Shot:
    """BGRA bytes, as cairo and GTK both hand them out."""

    def __init__(self, data, stride, box):
        self.data, self.stride, self.box = data, stride, box

    def at(self, x, y):
        i = int(y) * self.stride + int(x) * 4
        b, g, r = self.data[i:i + 3]
        return r, g, b

    def fill(self, widget):
        x, y, _, h = self.box(widget)
        return self.at(x + 3, y + h // 2)

    def middle(self, widget):
        x, y, w, h = self.box(widget)
        return self.at(x + w // 2, y + h // 2)

    def sides(self, widget):
        x, y, w, h = self.box(widget)
        return {"left": self.at(x, y + h // 2), "right": self.at(x + w - 1, y + h // 2),
                "top": self.at(x + w // 2, y), "bottom": self.at(x + w // 2, y + h - 1)}


def readable(shot, number, name, fill, text, least=4.5):
    fill, text = shot.fill(fill), shot.middle(text)
    if contrast(fill, text) < least:
        fail(number, f"{name}: text {text} on {fill} is {contrast(fill, text):.2f}:1, under {least}:1")


def drawn(shot, name, widget, swatch, sides=SIDES):
    want, got = shot.fill(swatch), shot.fill(widget)
    if not near(want, got):
        fail(5, f"{name}: fill is {got}, not {want}")
    want, got = shot.sides(swatch)["top"], shot.sides(widget)
    wrong = {side: got[side] for side in sides if not near(got[side], want)}
    if wrong:
        fail(5, f"{name}: outline is {wrong}, not {want}")


def fades(shot, name, on, off):
    a, b = (contrast(shot.fill(button), shot.middle(label)) for button, label in (on, off))
    if not b < a:
        fail(5, f"{name}: a disabled label has {b:.2f}:1 and an enabled one {a:.2f}:1")


def beside(shot, widget):
    """The window shows left of a widget inside its margin. In the wrong mode
    every other result would be about the wrong colours."""
    x, y, _, h = shot.box(widget)
    if not near(shot.at(x - 6, y + h // 2), channels(palette["ground"])):
        raise AssertionError(f"the window is {shot.at(x - 6, y + h // 2)}, not {mode} mode's ground")


def until(ready, what, turn):
    end = time.monotonic() + 20
    while not (done := ready()):
        if time.monotonic() > end:
            raise TimeoutError(what)
        turn()
        time.sleep(0.01)
    return done


# {edge} is an inset shadow in GTK 4 and a border in GTK 3.
SWATCHES = {"rest": ("transparent", "@graphite_line2"), "hover": ("@graphite_hover", "@graphite_line2"),
            "pressed": ("@graphite_sel", "@graphite_line2"), "track": ("@graphite_well", "@graphite_line2"),
            "active": ("@graphite_sel", "@borders"), "clear": ("transparent", "transparent"),
            "card": ("@card_bg_color", "@card_bg_color"), "row": ("@card_bg_color", "@borders"),
            "view": ("@view_bg_color", "@view_bg_color"), "selected": ("@graphite_sel", "transparent"),
            "hovered": ("@graphite_hover", "transparent")}


def swatch_css(edge):
    return "".join(f".t-{name} {{ background-color: {fill}; background-image: none; {edge} {line}; }}\n"
                   for name, (fill, line) in SWATCHES.items()).encode()


def draw_gtk4(adw):
    import gi
    gi.require_version("Gtk", "4.0")
    if adw:
        gi.require_version("Adw", "1")
        from gi.repository import Adw
        Adw.init()
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if mode == "dark" else Adw.ColorScheme.FORCE_LIGHT)
    from gi.repository import Gdk, Gio, GLib, Gtk
    Gtk.init()
    settings = Gtk.Settings.get_default()
    settings.props.gtk_enable_animations = False
    if not adw:
        settings.props.gtk_theme_name = f"graphite-{mode}"
        settings.props.gtk_interface_color_scheme = getattr(Gtk.InterfaceColorScheme, mode.upper())
    css = Gtk.CssProvider()
    css.load_from_bytes(GLib.Bytes.new(swatch_css("box-shadow: inset 0 0 0 1px")))
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    flags = Gtk.StateFlags
    STATE = {"rest": 0, "hover": flags.PRELIGHT, "pressed": flags.ACTIVE, "pressed hover": flags.ACTIVE | flags.PRELIGHT}

    def turn():
        GLib.MainContext.default().iteration(False)

    def capture(window):
        window.unset_state_flags(flags.BACKDROP)
        w, h = window.get_width(), window.get_height()
        snapshot = Gtk.Snapshot()
        Gtk.WidgetPaintable.new(window).snapshot(snapshot, w, h)
        if not (node := snapshot.to_node()):
            return None  # nothing laid out yet
        texture = window.get_renderer().render_texture(node, None)
        data, stride = Gdk.TextureDownloader.new(texture).download_bytes()
        if folder := os.environ.get("THEMES_PNG"):
            texture.save_to_png(f"{folder}/{'adw' if adw else 'gtk4'}-{mode}-{window.get_title()}.png")

        def box(widget):
            r = widget.compute_bounds(window)[1]
            return round(r.origin.x), round(r.origin.y), round(r.size.width), round(r.size.height)
        return Shot(data.get_data(), stride, box)

    def show(window, last):
        window.present()
        shot = until(lambda: window.get_mapped() and last.get_width() and capture(window), "the window was never drawn", turn)
        beside(shot, last)
        return shot

    def put(parent, *widgets):
        for w in widgets:
            (parent.pack_start if parent.get_css_name() == "headerbar" else parent.append)(w)
        return widgets[0]

    def row(parent, *classes):
        box = put(parent, Gtk.Box(spacing=6))
        for c in classes:
            box.add_css_class(c)
        return box

    def inside(widget, *names):
        child = widget.get_first_child()
        while child:
            if child.get_css_name() in names:
                return child
            if found := inside(child, *names):
                return found
            child = child.get_next_sibling()

    def button(classes, icon, state):
        b = Gtk.Button(icon_name=ICON) if icon else Gtk.Button(label=BLOCK)
        for c in classes:
            b.add_css_class(c)
        b.set_state_flags(flags(STATE[state]), False)
        return b

    def buttons(where, parent, header=False):
        made = []
        for state in STATES:
            line = put(parent, Adw.HeaderBar(show_title=False)) if header else row(parent)
            for kind, classes in KINDS.items():
                for icon in (False, True):
                    b = put(line, button(classes, icon, state))
                    made.append((f"{where}: {kind} {'icon' if icon else 'text'} button, {state}", b))
        return made

    def swatches(parent, *names):
        made = {}
        for name in names:
            # The margin keeps one drawn on another clear of its outline.
            made[name] = put(parent, Gtk.Box(width_request=24, height_request=24, valign=Gtk.Align.CENTER,
                                             margin_start=8, margin_end=8, margin_top=8, margin_bottom=8))
            made[name].add_css_class(f"t-{name}")
        return made

    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=12, margin_end=12, margin_bottom=12)
    if not adw:
        window = Gtk.Window(title="plain", child=page)
        tick = put(page, Gtk.CheckButton(active=True))
        shot = show(window, tick)
        check = inside(tick, "check")
        x, y, w, h = shot.box(check)
        fill = shot.at(x + w // 2, y + 2)
        if not near(fill, channels(palette["bright"])):
            fail(3, f"a checked box is {fill}, not bright {channels(palette['bright'])}")
        best = max(contrast(fill, shot.at(i, j)) for i in range(x + 3, x + w - 3) for j in range(y + 3, y + h - 3))
        if best < 4.5:
            fail(3, f"the tick in a checked box is {best:.2f}:1")
        return

    text = [(4.5, *b) for b in buttons("content", page)]
    text += [(4.5, *b) for b in buttons("header bar", page, header=True)]
    # In light mode these are libadwaita's own look, which is weaker.
    osd = put(page, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6))
    osd.add_css_class("osd")
    text += [(2.5 if mode == "light" else 4.5, *b) for b in buttons(".osd", osd)]

    actions = put(page, Gtk.ListBox())
    actions.add_css_class("boxed-list")
    for kind in ("suggested", "destructive"):
        for state in STATES:
            r = put(actions, Adw.ButtonRow(title=BLOCK))
            r.add_css_class(f"{kind}-action")
            r.set_state_flags(flags(STATE[state]), False)
            text.append((4.5, f"content: {kind} button row, {state}", r))

    tones = {}
    for tone, token in (("error", "hot"), ("warning", "warm"), ("success", "ok")):
        line = row(page)
        tones[tone] = channels(palette[token]), [
            put(line, Gtk.Entry(text=BLOCK)), put(line, Gtk.SpinButton.new_with_range(0, 9, 1)),
            put(line, Gtk.Label(label=BLOCK))]
        for w in tones[tone][1]:
            w.add_css_class(tone)
    osd_line = row(osd)
    osd_entry = put(osd_line, Gtk.Entry(text=BLOCK))
    osd_entry.add_css_class("error")

    def toggles(parent):
        group = put(parent, Adw.ToggleGroup(valign=Gtk.Align.CENTER))
        for _ in range(2):
            group.add(Adw.Toggle(label=BLOCK))
        active = inside(group, "toggle")
        idle = active.get_next_sibling()
        while idle.get_css_name() != "toggle":
            idle = idle.get_next_sibling()
        return group, active, idle
    osd_idle = toggles(osd_line)[2]

    table = []
    refs = swatches(row(page), "rest", "hover", "pressed", "clear", "track", "card", "row", "view")
    on_track, on_view = (swatches(refs[name], inner)[inner] for name, inner in (("track", "active"), ("view", "selected")))
    head = put(page, Adw.HeaderBar(show_title=False))
    head_refs = swatches(head, "rest", "hover", "pressed")
    lines = {state: row(page) for state in ("rest", "hover", "pressed")}
    for state, line in lines.items():
        drop, combo = Gtk.DropDown.new_from_strings([BLOCK]), Gtk.ComboBoxText()
        combo.append_text(BLOCK)
        combo.set_active(0)
        typed = Gtk.ComboBoxText.new_with_entry()
        in_head = Gtk.DropDown.new_from_strings([BLOCK])
        typed.append_text(BLOCK)  # with nothing to choose from it is disabled
        put(line, drop, combo, typed)
        put(head, in_head)
        parts = [("text button", put(line, button((), False, state))), ("drop-down", inside(drop, "button")),
                 ("combo box", inside(combo, "button"))]
        table += [(f"{name}, {state}", b, refs[state], SIDES) for name, b in parts]
        # Its left edge is the line it shares with the field.
        parts.append(("", inside(typed, "button")))
        table.append((f"arrow beside a typing field, {state}", parts[-1][1], refs[state], ("right", "top", "bottom")))
        table.append((f"drop-down in a header bar, {state}", inside(in_head, "button"), head_refs[state], SIDES))
        for where, parent, ref in (("", line, refs), (" in a header bar", head, head_refs)):
            for half, other, sides in (("button", "menubutton", ("left", "top", "bottom")),
                                       ("menubutton", "button", ("right", "top", "bottom"))):
                split = put(parent, Adw.SplitButton(label=BLOCK, menu_model=Gio.Menu(), valign=Gtk.Align.CENTER))
                pair = {"button": inside(split, "button"), "menubutton": inside(inside(split, "menubutton"), "button")}
                name = f"split button{where}, {'label' if half == 'button' else 'arrow'} half, {state}"
                table.append((name, pair[half], ref[state], sides))
                if state != "rest":
                    table.append((f"{name}: the other half", pair[other], ref["rest"], ()))
                else:
                    table.append((f"{name}: line between the halves", inside(split, "separator"), ref["rest"], ("line",)))
                parts.append((name, pair[half]))
        for _, b in [*parts, ("", inside(in_head, "button"))]:
            b.set_state_flags(flags(STATE[state]), False)

    group, active, idle = toggles(lines["rest"])
    table += [("toggle group, active segment", active, on_track, SIDES),
              ("toggle group, inactive segment", idle, refs["track"], ())]
    spins, apart = put(page, Gtk.ListBox()), put(page, Gtk.ListBox())
    spins.add_css_class("boxed-list")
    apart.add_css_class("boxed-list-separate")
    spin = inside(put(spins, Adw.SpinRow.new_with_range(0, 9, 1)), "spinbutton")
    table += [("spin row's inner box", spin, refs["card"], SIDES),
              ("separate-list row", put(apart, Adw.ActionRow(title=BLOCK)), refs["row"], SIDES)]
    factory = Gtk.SignalListItemFactory()
    factory.connect("setup", lambda _, item: item.set_child(Gtk.Box(width_request=40, height_request=40)))
    grid = put(page, Gtk.GridView(model=Gtk.SingleSelection(model=Gtk.StringList.new(["a", "b"])), factory=factory))
    flow = put(page, Gtk.FlowBox())
    flow.add_css_class("t-view")
    flow.append(Gtk.Box(width_request=40, height_request=40))
    flow.select_child(flow.get_child_at_index(0))
    table += [("selected flow box cell", flow.get_child_at_index(0), on_view, SIDES)]
    disabled = put(lines["rest"], button((), False, "rest"))
    disabled.set_sensitive(False)

    window = Adw.Window(title="controls", content=page, default_width=1600)
    shot = show(window, flow)
    enabled = table[0][1]
    hovered = next(b for name, b, *_ in table if name == "text button, hover")
    if near(shot.fill(enabled), shot.fill(hovered)):
        raise AssertionError("a hovered text button looks like a resting one, so states aren't drawn")

    for least, name, b in text:
        readable(shot, 1, name, b, inside(b, "label", "image") if "row" not in name else inside(b, "box"), least)
    for tone, (want, widgets) in tones.items():
        for w in widgets:
            c = (inside(w, "text") or w).get_color()
            got = tuple(round(v * 255) for v in (c.red, c.green, c.blue))
            if not near(got, want):
                fail(2, f"{tone} {w.get_css_name()}: text is {got}, not {want}")
            if w.get_css_name() != "label":
                wrong = {side: px for side, px in shot.sides(w).items() if not near(px, want)}
                if wrong:
                    fail(2, f"{tone} {w.get_css_name()}: outline is {wrong}, not {want}")
    if mode == "light":
        typed = inside(osd_entry, "text")
        x, y, _, h = shot.box(typed)
        ink, field = shot.at(x + 5, y + h // 2), shot.fill(osd_entry)
        if contrast(ink, field) < 4.5:
            fail(2, f".osd: error entry's text {ink} on {field} is {contrast(ink, field):.2f}:1")
        readable(shot, 2, ".osd: toggle group's inactive segment", osd_idle, inside(osd_idle, "label"))

    for name, widget, swatch, sides in table:
        if sides == ("line",):
            if not near(shot.middle(widget), shot.sides(swatch)["top"]):
                fail(5, f"{name} is {shot.middle(widget)}, not {shot.sides(swatch)['top']}")
        else:
            drawn(shot, name, widget, swatch, sides)
    want, got = shot.sides(refs["track"])["top"], shot.sides(group)
    if wrong := {side: px for side, px in got.items() if not near(px, want)}:
        fail(5, f"toggle group's track: outline is {wrong}, not {want}")
    x, y, w, h = shot.box(active)
    if not near(shot.at(x + w // 2, y + h), shot.fill(refs["track"])):
        fail(5, f"toggle group's active segment casts a shadow: {shot.at(x + w // 2, y + h)} below it")
    ink = shot.middle(inside(active, "label"))
    if not near(ink, channels(palette["bright"])):
        fail(5, f"toggle group's active segment: text is {ink}, not bright")
    drawn(shot, "selected grid cell", grid.get_first_child(), on_view)
    fades(shot, "text button", (enabled, inside(enabled, "label")), (disabled, inside(disabled, "label")))

    # A dialog dims what is behind it. The answers get one of their own, because
    # they stack and would leave the other buttons no room.
    def ask(title, dialog, names):
        back = Gtk.Box()
        behind = put(back, Gtk.Label(label=BLOCK, valign=Gtk.Align.START, margin_start=24, margin_top=24))
        window = Adw.Window(title=title, content=back, default_width=1000, default_height=760)
        before = show(window, behind)
        dialog.present(window)
        text = names(dialog)

        def dimmed():
            shot = text[-1][1].get_width() and capture(window)
            return shot and shot.fill(back) != before.fill(back) and shot
        shot = until(dimmed, "the background behind an open dialog never changed", turn)
        for name, b in text:
            readable(shot, 1, name, b, inside(b, "label", "image"))
        return before.middle(behind), shot.middle(behind), before.fill(back), shot.fill(back)

    def answers(dialog):
        found = []

        def walk(widget):
            child = widget.get_first_child()
            while child:
                found.append(child) if child.get_css_name() == "button" else walk(child)
                child = child.get_next_sibling()
        walk(dialog)
        made = []
        for kind in ("suggested", "destructive", "plain"):
            mine = [b for b in found if kind == "plain" or b.has_css_class(f"{kind}-action")]
            for state, b in zip(STATES, mine, strict=True):
                b.set_state_flags(flags(STATE[state]), False)
                made.append((f"alert dialog: {kind} answer, {state}", b))
                found.remove(b)
        return made
    extra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    text = buttons("alert dialog", extra)
    dialog = Adw.AlertDialog(heading="Heading", body="Body", extra_child=extra)
    dialog.add_response("ok", BLOCK)
    old, new, was, ground = ask("dialog", dialog, lambda _: text)
    dialog = Adw.AlertDialog(heading="Heading", body="Body")
    for i in range(3 * len(STATES)):
        dialog.add_response(str(i), BLOCK)
        dialog.set_response_appearance(str(i), Adw.ResponseAppearance(i % 3))
    ask("answers", dialog, answers)
    if mode == "dark" and not all(0.4 <= n / o <= 0.6 for n, o in zip(new, old)):
        fail(4, f"behind a dialog the text goes from {old} to {new}, not to about half")
    if mode == "light" and contrast(new, ground) < 4.5:
        fail(4, f"behind a dialog the text {new} on {ground} is {contrast(new, ground):.2f}:1")
    if mode == "light" and not sum(ground) < sum(was):
        fail(4, f"behind a dialog the background goes from {was} to {ground}, which isn't darker")


def draw_gtk3():
    import cairo
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    settings = Gtk.Settings.get_default()
    settings.props.gtk_theme_name = f"graphite-{mode}"
    settings.props.gtk_enable_animations = False
    css = Gtk.CssProvider()
    css.load_from_data(swatch_css("border: 1px solid"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    flags = Gtk.StateFlags
    STATE = {"rest": 0, "hover": flags.PRELIGHT, "pressed": flags.ACTIVE, "pressed hover": flags.ACTIVE | flags.PRELIGHT,
             "checked": flags.CHECKED, "checked hover": flags.CHECKED | flags.PRELIGHT}

    def capture(window):
        size = window.get_allocation()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size.width, size.height)
        window.draw(cairo.Context(surface))
        if folder := os.environ.get("THEMES_PNG"):
            surface.write_to_png(f"{folder}/gtk3-{mode}-{window.get_title()}.png")

        def box(widget):
            # In GTK 3 the theme's margin is part of the allocation.
            style, a = widget.get_style_context(), widget.get_allocation()
            m = style.get_margin(style.get_state())
            x, y = widget.translate_coordinates(window, 0, 0)
            return x + m.left, y + m.top, a.width - m.left - m.right, a.height - m.top - m.bottom
        return Shot(bytes(surface.get_data()), surface.get_stride(), box)

    def turn():
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

    def show(window, last):
        window.show_all()
        until(lambda: window.get_mapped() and last.get_allocated_width() > 1, "the window never got a size", turn)
        window.unset_state_flags(flags.BACKDROP)
        # Before its first frame a window draws nothing.
        return until(lambda: (shot := capture(window)).middle(last) != (0, 0, 0) and shot,
                     "the window was never drawn", turn)

    def style(widget, *classes):
        for c in classes:
            widget.get_style_context().add_class(c)
        return widget

    def put(parent, widget):
        parent.add(widget)
        return widget

    def row(parent, *classes):
        return style(put(parent, Gtk.Box(spacing=0 if "linked" in classes else 6)), *classes)

    def column(parent, *classes):
        return style(put(parent, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)), *classes)

    def inside(widget, *types):
        children = []
        if isinstance(widget, Gtk.Container):
            widget.forall(children.append)  # a combo box hides its button from get_children()
        for child in children:
            if isinstance(child, types):
                return child
            if found := inside(child, *types):
                return found

    def button(classes, icon, state):
        b = Gtk.Button.new_from_icon_name(ICON, Gtk.IconSize.BUTTON) if icon else Gtk.Button(label=BLOCK)
        b.set_state_flags(flags(STATE[state]), False)
        return style(b, *classes)

    def buttons(where, parent, header=False):
        made = []
        for state in STATE:
            line = put(parent, Gtk.HeaderBar()) if header else row(parent)
            for kind, classes in KINDS.items():
                for icon in (False, True):
                    b = put(line, button(classes, icon, state))
                    made.append((f"{where}: {kind} {'icon' if icon else 'text'} button, {state}", b))
        return made

    def swatches(parent, *names):
        made = {}
        for name in names:
            box = Gtk.Box(width_request=24, height_request=24, valign=Gtk.Align.CENTER, margin=8)
            made[name] = style(put(parent, box), f"t-{name}")
        return made

    def answers(add, parent_name):
        made = []
        for kind in ("plain", "suggested", "destructive"):
            for state in STATE:
                b = style(add(BLOCK, len(made)), *KINDS[kind])
                b.set_state_flags(flags(STATE[state]), False)
                made.append((f"{parent_name}: {kind} text button, {state}", b))
        return made

    window = Gtk.Window(title="controls")
    page = column(window)
    page.props.margin = 12
    text = buttons("content", page) + buttons("header bar", page, header=True)
    text += buttons(".osd", column(page, "osd"))
    bar = put(page, Gtk.InfoBar(message_type=Gtk.MessageType.ERROR))
    text += answers(bar.add_button, "error message bar")
    note = put(bar.get_content_area(), Gtk.Label(label=BLOCK))

    refs = swatches(row(page), "rest", "hover", "pressed", "clear", "hovered", "view")
    on_view = swatches(refs["view"], "hovered", "selected")
    head = put(page, Gtk.HeaderBar())
    head_refs = swatches(head, "rest", "hover", "pressed")
    table = []
    for state in ("rest", "hover", "pressed"):
        line = row(page)
        combo, typed = put(line, Gtk.ComboBoxText()), put(line, Gtk.ComboBoxText.new_with_entry())
        combo.append_text(BLOCK)
        combo.set_active(0)
        typed.append_text(BLOCK)
        combos = [inside(box, Gtk.ToggleButton) for box in (combo, typed)]
        for b in combos:
            b.set_state_flags(flags(STATE[state]), False)
        table += [(f"text button, {state}", put(line, button((), False, state)), refs[state], SIDES),
                  (f"destructive icon button, {state}", put(line, button(KINDS["destructive"], True, state)), refs[state], SIDES),
                  (f"combo box, {state}", combos[0], refs[state], SIDES),
                  (f"arrow beside a typing field, {state}", combos[1], refs[state], ("right", "top", "bottom")),
                  (f"text button in a header bar, {state}", put(head, button((), False, state)), head_refs[state], SIDES)]
        if state != "pressed":
            ref = refs["clear" if state == "rest" else "hovered"]
            table.append((f"flat text button, {state}", put(line, button(("flat",), False, state)), ref, SIDES))
    for name, parent, icon, ref in (("content", page, False, refs), ("content, icons only", page, True, refs),
                                    ("a header bar", head, False, head_refs)):
        group = row(parent, "linked")
        members = [put(group, button((), icon, "rest")) for _ in range(3)]
        table += [(f"linked group in {name}: {side} end", members[i], ref["rest"], (side,))
                  for i, side in ((0, "left"), (2, "right"))]
    rows = put(page, Gtk.ListBox())
    items = {}
    for state in ("hover", "selected", "pressed"):
        items[state] = put(rows, Gtk.ListBoxRow(height_request=30))
        items[state].set_state_flags(flags.SELECTED if state == "selected" else flags(STATE[state]), False)
    table += [("hovered list row", items["hover"], on_view["hovered"], ()),
              ("selected list row", items["selected"], on_view["selected"], ())]
    disabled = put(line, button((), False, "rest"))
    disabled.set_sensitive(False)

    shot = show(window, rows)
    beside(shot, rows)
    enabled = table[0][1]
    hovered = next(b for name, b, *_ in table if name == "text button, hover")
    if near(shot.fill(enabled), shot.fill(hovered)):
        raise AssertionError("a hovered text button looks like a resting one, so states aren't drawn")

    def judge(shot, text, table):
        for name, b in text:
            readable(shot, 1, name, b, inside(b, Gtk.Label, Gtk.Image))
        for name, widget, swatch, sides in table:
            drawn(shot, name, widget, swatch, sides)

    judge(shot, text, table)
    x, y, w, h = shot.box(note)
    ink, bar_fill = shot.middle(note), shot.at(x - 3, y + h // 2)
    if contrast(ink, bar_fill) < 4.5:
        fail(1, f"error message bar: text {ink} on {bar_fill} is {contrast(ink, bar_fill):.2f}:1")
    pressed = shot.fill(items["pressed"])
    if pressed in (shot.fill(items["hover"]), shot.fill(items["selected"])):
        fail(5, f"a pressed list row is {pressed}, like a hovered or a selected one")
    fades(shot, "text button", (enabled, inside(enabled, Gtk.Label)), (disabled, inside(disabled, Gtk.Label)))

    dialog = Gtk.MessageDialog(text="Heading", secondary_text="Body", title="dialog")
    area = dialog.get_content_area()
    text = buttons("message dialog", column(area))
    refs = swatches(row(area), "rest", "hover", "pressed")
    text += answers(dialog.add_button, "message dialog answers")
    shot = show(dialog, text[-1][1])
    if not dialog.get_style_context().has_class("csd"):
        raise AssertionError("the message dialog isn't drawn by GTK, so its theme rules don't apply")
    judge(shot, text, [(f"text button in a message dialog, {state}", b, refs[state], SIDES)
                       for state in refs for name, b in text if name == f"message dialog answers: plain text button, {state}"])


def private(home, run, **extra):
    """An environment with no way to the live session."""
    return {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_RUNTIME_DIR": str(run), "LANG": "C.UTF-8",
            "DBUS_SESSION_BUS_ADDRESS": "disabled:", "GIO_USE_VFS": "local", "GTK_A11Y": "none", "NO_AT_BRIDGE": "1",
            "ADW_DISABLE_PORTAL": "1", "GDK_DEBUG": "no-portals", "GTK_USE_PORTAL": "0",
            **{k: v for k, v in os.environ.items() if k == "THEMES_PNG"}, **extra}


def draw(kind, mode, home):
    daemon = "broadwayd" if kind == "gtk3" else "gtk4-broadwayd"
    covers = {"adw": (1, 2, 4, 5), "gtk4": (3,), "gtk3": (1, 5)}[kind]
    with tempfile.TemporaryDirectory() as run:
        env = private(home, run, GDK_BACKEND="broadway", BROADWAY_DISPLAY=":1", GSETTINGS_BACKEND="memory")
        server = subprocess.Popen([daemon, "--unixsocket", f"{run}/http", ":1"], env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            if not select.select([server.stdout], [], [], 20)[0] or b"Listening" not in server.stdout.readline():
                why = f"{daemon} didn't start"
            else:
                done = subprocess.run([sys.executable, "-I", __file__, kind, mode], env=env, capture_output=True,
                                      text=True, timeout=90)
                if done.returncode == 0:
                    return [(n, f"{kind} {mode}: {what}") for n, what in json.loads(done.stdout.splitlines()[-1])]
                why = done.stderr.strip().splitlines()[-1] if done.stderr.strip() else f"exit {done.returncode}"
        except subprocess.TimeoutExpired:
            why = "still drawing after 90 seconds"
        finally:
            server.terminate()
            server.wait()
            server.stdout.close()
    return [(n, f"{kind} {mode}: nothing drawn: {why}") for n in covers]


GROUPS = [f"Colors:{g}" for g in ("Window", "View", "Button", "Selection", "Tooltip", "Complementary", "Header")]


def scheme_file(home, name):
    return home / f".local/share/color-schemes/{name}.colors"


def check_schemes(home, palettes):
    keys = {}
    for mode, name in MODES.items():
        path, p = scheme_file(home, name), palettes[mode]
        if not path.is_file():
            fail(6, f"{mode}: no {path.name}")
            continue
        ini = configparser.ConfigParser(interpolation=None, delimiters="=")
        ini.optionxform = str
        try:
            ini.read_string(path.read_text())
        except configparser.Error as e:
            fail(6, f"{path.name}: {e}")
            continue
        if missing := {*GROUPS, "General", "UiSettings"} - {*ini.sections()}:
            fail(6, f"{path.name}: no group {sorted(missing)}")
            continue
        if ini["UiSettings"].get("ColorScheme") != name:
            fail(6, f"{path.name}: ColorScheme is {ini['UiSettings'].get('ColorScheme')}")
        if ini["General"].get("Name") != f"Graphite {mode.title()}":
            fail(6, f"{path.name}: its display name is {ini['General'].get('Name')}")
        colours = {g: {k: tuple(map(int, v.split(","))) for k, v in ini[g].items()} for g in GROUPS}
        for g, found in colours.items():
            keys[f"{path.name} [{g}]"] = {*found}
            for text in (k for k in found if k.startswith("Foreground")):
                for fill in ("BackgroundNormal", "BackgroundAlternate"):
                    if (ratio := contrast(found[text], found[fill])) < 4.5:
                        fail(6, f"{path.name} [{g}]: {text} on {fill} is {ratio:.2f}:1")
        for g, want in (("Window", p["ground"]), ("View", p["panel"]), ("Selection", p["flat"]["sel"])):
            if (got := colours[f"Colors:{g}"]["BackgroundNormal"]) != channels(want):
                fail(6, f"{path.name}: the {g} background is {got}, not {channels(want)}")
    # KColorScheme's own list (its color-scheme files' keys).
    full = {"BackgroundNormal", "BackgroundAlternate", "DecorationFocus", "DecorationHover",
            *(f"Foreground{k}" for k in ("Normal", "Inactive", "Active", "Link", "Visited", "Negative", "Neutral", "Positive"))}
    for where, found in keys.items():
        if found != full:
            fail(6, f"{where}: its keys differ from the full set by {sorted(found ^ full)}")


KEPT = ("top=1\n\n[General]\nMixedCase Key[$e]=$HOME/Ünï code\nmixedcase key=2\n\n",
        "[KFileDialog Settings][Nested Group]\nShow hidden=true\n   indented = kept\n\n", "[Colorful]\nlast=1\n")
OLD = ("[Colors:Window]\nBackgroundNormal=1,2,3\n\n", "[Colors:Header][Inactive]\nBackgroundNormal=4,5,6\n\n",
       "[UiSettings]\nColorScheme=Other\n\n")


def check_qt_theme(home):
    script = ROOT / "home/.local/bin/qt-theme"
    target, keyfile = home / ".config/kdeglobals", home / ".config/glib-2.0/settings/keyfile"
    keyfile.parent.mkdir(parents=True, exist_ok=True)
    before = "".join(a + b for a, b in zip(KEPT, (OLD[0], OLD[1] + OLD[2], "")))
    with tempfile.TemporaryDirectory() as run:
        def go():
            return subprocess.run([script], env=private(home, run, GSETTINGS_BACKEND="keyfile"), capture_output=True,
                                  text=True, timeout=60)

        for setting, name in (("prefer-dark", MODES["dark"]), ("prefer-light", MODES["light"]), ("default", MODES["dark"])):
            keyfile.write_text(f"[org/gnome/desktop/interface]\ncolor-scheme='{setting}'\n")
            scheme = scheme_file(home, name)
            text = scheme.read_text() if scheme.is_file() else ""
            groups = "".join(g for g in re.split(r"(?m)^(?=\[)", text) if g.startswith(("[Colors:", "[UiSettings]")))
            if not groups:
                fail(7, f"{setting}: no colour groups in {scheme.name}")
            for what, start, want in (("with other settings there", before, "".join(KEPT) + groups),
                                      ("a second run", None, "".join(KEPT) + groups),
                                      ("no kdeglobals yet", "", groups)):
                if start:
                    target.write_text(start)
                elif start == "":
                    target.unlink(missing_ok=True)
                done = go()
                got = target.read_text() if target.is_file() else None
                if done.returncode or got != want:
                    fail(7, f"{setting}, {what}: exit {done.returncode}, kdeglobals is {got!r:.400}")
            target.write_text(before)
            kept = scheme.with_suffix(".away")
            if text:
                scheme.rename(kept)
            done = go()
            if text:
                kept.rename(scheme)
            if not done.returncode or target.read_text() != before:
                fail(7, f"{setting}, scheme file missing: exit {done.returncode}, "
                        f"kdeglobals {'unchanged' if target.read_text() == before else 'changed'}")


def main():
    infra = runpy.run_path(str(ROOT / "infra/home.py"))
    data = infra["data"]
    for program in ("broadwayd", "gtk4-broadwayd", "gsettings"):
        if not shutil.which(program):
            fail(0, f"{program} isn't installed")
    for theme in ("adw-gtk3/gtk-3.0", "adw-gtk3-dark/gtk-3.0", "adw-gtk3/gtk-4.0", "adw-gtk3-dark/gtk-4.0"):
        if not pathlib.Path("/usr/share/themes", theme, "gtk.css").is_file():
            fail(0, f"adw-gtk-theme isn't installed: no {theme}")
    if not failures:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            render = infra["renderer"](next(iter(data.MACHINES)), home)
            for folder in (".config/gtk-4.0", ".local/share/themes", ".local/share/color-schemes"):
                for src in (ROOT / "home" / folder).rglob("*"):
                    if src.is_file():
                        dest = home / src.relative_to(ROOT / "home")
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        if src.suffix == ".j2":
                            dest.with_suffix("").write_bytes(render(src.read_text()))
                        else:
                            shutil.copy(src, dest)
            for mode in MODES:
                for kind in ("adw", "gtk4", "gtk3"):
                    failures.extend(draw(kind, mode, home))
            check_schemes(home, data.PALETTE)
            check_qt_theme(home)
    for number, what in sorted(failures, key=lambda f: f[0]):
        print(f"FAIL {number}: {what}")
    if failures:
        sys.exit(f"{len(failures)} failures")
    print("themes OK")


if len(sys.argv) > 1:
    kind, mode = sys.argv[1:]
    palette = runpy.run_path(str(ROOT / "infra/data.py"))["PALETTE"][mode]
    if kind == "gtk3":
        draw_gtk3()
    else:
        draw_gtk4(kind == "adw")
    print(json.dumps(failures))
else:
    main()
