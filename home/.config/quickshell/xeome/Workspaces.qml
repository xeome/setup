import QtQuick

Row {
    id: root

    required property var screen

    // ponytail: re-filters when workspaces are created or destroyed, not when
    // one moves to another monitor. Listen for moveworkspace if that bites.
    readonly property var list: Compositor.workspaces.filter(w => w.monitor?.name === root.screen.name)

    spacing: 2

    Repeater {
        model: root.list

        delegate: Rectangle {
            id: btn

            required property var modelData

            readonly property bool active: modelData.active

            width: 24
            height: 24
            radius: 8
            color: active ? Theme.sel : ma.containsMouse ? Theme.hover : "transparent"

            Behavior on color {
                ColorAnimation {
                    duration: Theme.anim
                    easing.type: Theme.ease
                }
            }

            BarLabel {
                anchors.centerIn: parent
                // Inactive numbers stay `text`, not `dim`: you navigate
                // by them.
                text: btn.modelData.name
                color: btn.active ? Theme.bright : Theme.text
            }

            // Urgent pulses on its own layer, so the animation cannot
            // clobber the colour binding above.
            Rectangle {
                anchors.fill: parent
                color: Theme.hot
                radius: btn.radius
                visible: btn.modelData.urgent
                opacity: 0.45

                SequentialAnimation on opacity {
                    running: btn.modelData.urgent
                    loops: Animation.Infinite

                    NumberAnimation {
                        from: 0.45
                        to: 0.75
                        duration: 900
                    }
                    NumberAnimation {
                        from: 0.75
                        to: 0.45
                        duration: 900
                    }
                }
            }

            MouseArea {
                id: ma
                anchors.fill: parent
                hoverEnabled: true
                onClicked: btn.modelData.activate()
            }
        }
    }
}
