import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

// Edge-to-edge and square on purpose: a radius
// in this shell means "this responds to you", and the bar itself does not.
PanelWindow {
    id: root

    required property var modelData
    screen: modelData

    // Room for the centred pill once the title has shortened to nothing, so
    // the title gives way first, then the pill's text, then the pill.
    readonly property real room: 2 * (width / 2 - Theme.pad - Math.max(workspaces.width + 14, rightRow.width) - 16)

    WlrLayershell.namespace: "quickshell-bar"
    anchors {
        top: true
        left: true
        right: true
    }
    implicitHeight: Theme.barHeight
    color: "transparent"

    // Dark, panel at 88% for Hyprland to blur (lua_modules/rules.lua); light
    // stays opaque.
    Surface {
        anchors.fill: parent
        fill: Theme.light ? Theme.ground : Qt.alpha(Theme.panel, 0.88)
        radius: 0
        edged: false
        glow: Theme.glow
        glowFar: "transparent"
        glowSize: 600
        grain: "grain-ground.png"

        Rectangle {
            anchors {
                left: parent.left
                right: parent.right
                bottom: parent.bottom
            }
            height: 1
            color: Theme.line
        }
    }

    Workspaces {
        id: workspaces
        screen: root.modelData
        anchors {
            left: parent.left
            leftMargin: Theme.pad
            verticalCenter: parent.verticalCenter
        }
    }

    WindowTitle {
        id: title
        screen: root.modelData
        anchors {
            left: workspaces.right
            leftMargin: 14
            verticalCenter: parent.verticalCenter
        }
        maxWidth: Math.max(0, (pill.visible ? pill.x : rightRow.x) - x - 16)
    }

    // The launcher's keys (keybinds.lua) on a search field look-alike.
    Rectangle {
        id: pill

        readonly property real compact: 16 + search.implicitWidth + keys.implicitWidth + row.spacing
        readonly property bool showText: root.room >= compact + hint.implicitWidth + row.spacing

        anchors.centerIn: parent
        visible: root.room >= compact
        width: showText ? Math.min(360, root.room) : compact
        height: 28
        radius: 10
        color: pillMouse.containsMouse ? Theme.hover : Theme.card
        border.width: 1
        border.color: Theme.line

        Behavior on color {
            ColorAnimation {
                duration: Theme.anim
                easing.type: Theme.ease
            }
        }

        RowLayout {
            id: row
            anchors {
                fill: parent
                leftMargin: 10
                rightMargin: 6
            }
            spacing: 8

            BarLabel {
                id: search
                glyph: true
                text: "󰍉"
                color: Theme.dim
            }

            BarLabel {
                id: hint
                Layout.fillWidth: true
                visible: pill.showText
                text: "Search or run a command…"
                color: Theme.dim
                weight: 400
            }

            Row {
                id: keys
                spacing: 3

                Repeater {
                    model: ["Super", "R"]

                    Rectangle {
                        required property string modelData

                        width: key.implicitWidth + 10
                        height: key.implicitHeight + 2
                        radius: 5
                        color: Theme.sel
                        border.width: 1
                        border.color: Theme.line

                        BarText {
                            id: key
                            anchors.centerIn: parent
                            text: parent.modelData
                            color: Theme.dim
                            font.pixelSize: Theme.caption
                        }
                    }
                }
            }
        }

        MouseArea {
            id: pillMouse
            anchors.fill: parent
            hoverEnabled: true
            onClicked: Quickshell.execDetached(["vicinae", "toggle"])
        }
    }

    Row {
        id: rightRow
        anchors {
            right: parent.right
            rightMargin: Theme.pad
            verticalCenter: parent.verticalCenter
        }
        spacing: 4

        Media {}
        Clock {}
        Net {}
        Audio {}
        Battery {}
        Idle {
            window: root
        }
        Bell {
            screen: root.modelData
        }
        Tray {}
    }
}
