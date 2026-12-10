import QtQuick
import Quickshell
import Quickshell.Wayland

// Edge-to-edge and square on purpose: a radius
// in this shell means "this responds to you", and the bar itself does not.
PanelWindow {
    id: root

    required property var modelData
    screen: modelData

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
        maxWidth: Math.max(0, rightRow.x - x - 16)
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
