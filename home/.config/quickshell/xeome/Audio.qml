import QtQuick
import Quickshell
import Quickshell.Services.Pipewire

// Output volume, plus a hot mic glyph and "Rec" while something records. Left
// click opens AudioMenu; right click opens pavucontrol for the per-app volume
// the menu does not do.
BarModule {
    id: root

    readonly property var sink: Pipewire.defaultAudioSink
    readonly property int volume: Math.round((sink?.audio?.volume ?? 0) * 100)
    readonly property bool muted: sink?.audio?.muted ?? false

    // The node name, not `device.api`: `properties` is only filled for nodes
    // bound through a tracker, and bluez5 names every sink
    // `bluez_output.<mac>.<profile>`.
    readonly property bool overBluetooth: sink?.name.startsWith("bluez_output.") ?? false

    // A noise-suppression filter chain (rnnoise) holds a `capture.*` stream
    // open permanently; that is not someone recording.
    readonly property var recorders: Pipewire.nodes.values.filter(n => n.type === PwNodeType.AudioInStream && !n.name.startsWith("capture."))

    minWidth: Math.round(Theme.body * 5.5)
    tooltipText: menu.visible ? "" : [`Volume: ${volume}%`].concat(recorders.map(n => `󰍬 ${n.description || n.name}`)).join("\n")

    onClicked: button => {
        if (button === Qt.RightButton)
            Quickshell.execDetached(["pavucontrol"]);
        else
            root.openMenu(menu);
    }

    // Volume/muted are unreadable until the node is bound.
    PwObjectTracker {
        objects: [root.sink]
    }

    BarLabel {
        visible: root.recorders.length > 0
        glyph: true
        text: "󰍬"
        color: root.fg
    }

    Rectangle {
        visible: root.recorders.length > 0
        implicitWidth: 14
        implicitHeight: 14
        radius: 7
        color: Qt.alpha(Theme.hot, 0.2)

        Rectangle {
            anchors.centerIn: parent
            width: 8
            height: 8
            radius: 4
            color: Theme.hot
        }
    }

    BarLabel {
        visible: root.recorders.length > 0
        text: "Rec"
        color: root.fg
    }

    BarLabel {
        glyph: true
        // Over bluetooth the headset glyph replaces the volume ramp; the bar
        // has no width for both.
        text: root.muted ? "󰖁" : root.overBluetooth ? "󰂰" : root.volume > 66 ? "󰕾" : root.volume > 33 ? "󰖀" : "󰕿"
        color: root.muted ? Theme.dim : root.fg
    }

    BarLabel {
        visible: !root.muted
        text: `${root.volume}%`
        tabular: true
        color: root.fg
    }

    AudioMenu {
        id: menu
        anchorItem: root
        recorders: root.recorders
    }
}
