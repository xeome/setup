import QtQuick
import Quickshell.Wayland

// The window is read from the foreign-toplevel protocol, not compositor IPC:
// Hyprland.activeToplevel stays null until the first focus change, and sway's
// IPC has no equivalent.
//
// ponytail: one toplevel is active shell-wide, so unfocused monitors show
// "Desktop" rather than their own window.
Row {
    id: root

    required property var screen
    // The room the bar leaves before its right-hand modules. The title shrinks
    // first, then the class.
    property real maxWidth

    readonly property var window: Compositor.focusedMonitor === screen.name ? ToplevelManager.activeToplevel : null
    readonly property string title: window?.title ?? ""
    readonly property string appClass: (window?.appId ?? "").split(".").pop()
    readonly property bool hasClass: title !== "" && appClass !== ""

    spacing: 6

    BarLabel {
        id: titleLabel
        width: Math.min(implicitWidth, Math.max(0, root.maxWidth - (root.hasClass ? slash.implicitWidth + cls.implicitWidth + 2 * root.spacing : 0)))
        text: root.title === "" ? "Desktop" : root.title
        color: root.title === "" ? Theme.text : Theme.dim
        elide: Text.ElideRight
    }

    BarLabel {
        id: slash
        visible: root.hasClass
        text: "/"
        color: Theme.dim
    }

    BarLabel {
        id: cls
        visible: root.hasClass
        width: Math.min(implicitWidth, Math.max(0, root.maxWidth - titleLabel.width - slash.implicitWidth - 2 * root.spacing))
        text: root.appClass
        color: Theme.bright
        elide: Text.ElideRight
    }
}
