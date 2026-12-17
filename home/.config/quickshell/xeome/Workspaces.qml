import QtQuick

Rectangle {
    id: root

    required property var screen

    // ponytail: re-filters when workspaces are created or destroyed, not when
    // one moves to another monitor. Listen for moveworkspace if that bites.
    readonly property var list: Compositor.workspaces.filter(w => w.monitor?.name === root.screen.name)

    implicitWidth: row.implicitWidth + 6
    // The owner wants the bar's old 36 px here.
    implicitHeight: Theme.barHeight - Theme.gap * 2
    color: Theme.well
    radius: Theme.radius
    border.width: 1
    border.color: Theme.line2

    Row {
        id: row
        anchors.fill: parent
        anchors.margins: 3
        spacing: 2

        Repeater {
            model: root.list

            delegate: Rectangle {
                id: btn

                required property var modelData
                required property int index

                readonly property bool active: modelData.active

                width: Math.max(32, label.implicitWidth + 20)
                height: row.height
                radius: Theme.radius - 2
                color: active ? Theme.sel : ma.containsMouse ? Theme.hover : "transparent"
                border.width: active ? 1 : 0
                border.color: Theme.line

                Behavior on color {
                    ColorAnimation {
                        duration: Theme.anim
                        easing.type: Theme.ease
                    }
                }

                BarText {
                    id: label
                    anchors.centerIn: parent
                    // Inactive numbers stay `text`, not `dim`: you navigate
                    // by them.
                    text: btn.modelData.name
                    color: btn.active ? Theme.bright : btn.modelData.urgent ? Theme.hot : Theme.text
                    weight: btn.active ? 600 : Theme.weight
                }

                // On its own layer so
                // the animation cannot clobber the colour binding above.
                Rectangle {
                    anchors.fill: parent
                    radius: btn.radius
                    color: Theme.hot
                    visible: btn.modelData.urgent
                    opacity: 0.11

                    SequentialAnimation on opacity {
                        running: btn.modelData.urgent
                        loops: Animation.Infinite

                        NumberAnimation {
                            from: 0.11
                            to: 0.22
                            duration: 900
                        }
                        NumberAnimation {
                            from: 0.22
                            to: 0.11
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
}
