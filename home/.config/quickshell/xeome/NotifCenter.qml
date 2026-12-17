import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

// The notification centre, opened from Bell: history and Do Not Disturb.
//
// A full-screen layer rather than a PopupWindow, so the empty area around the
// panel is the click-to-dismiss target.
PanelWindow {
    id: root

    WlrLayershell.namespace: "quickshell-notifcenter"
    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    visible: false

    MouseArea {
        anchors.fill: parent
        onClicked: root.visible = false
    }

    // A drawer: raised glass over Hyprland's blur in dark (rules.lua), so no
    // shadow, which Hyprland would blur into a halo.
    Surface {
        fill: Theme.light ? Theme.raised : Qt.alpha(Theme.raised, 0.88)
        radius: Theme.radiusLg
        anchors {
            top: parent.top
            right: parent.right
            topMargin: Theme.barHeight + 8
            rightMargin: 10
        }
        width: 420
        height: 520

        // Keeps clicks on the panel from reaching the dismiss area. Declared
        // first, so the controls below sit on top of it.
        MouseArea {
            anchors.fill: parent
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                BarText {
                    text: "Notifications"
                    font.pixelSize: Theme.title
                    weight: 600
                    color: Theme.bright
                }

                BarText {
                    Layout.fillWidth: true
                    text: Notifs.history.length
                    tabular: true
                    color: Theme.dim
                }

                Rectangle {
                    implicitWidth: clearLabel.implicitWidth + 20
                    implicitHeight: Theme.control
                    radius: Theme.radius
                    color: clearMa.containsMouse ? Theme.hover : "transparent"
                    border.width: 1
                    border.color: Theme.line2

                    BarText {
                        id: clearLabel
                        anchors.centerIn: parent
                        text: "Clear all"
                    }

                    MouseArea {
                        id: clearMa
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: Notifs.clearAll()
                    }
                }
            }

            Rule {}

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 44
                radius: Theme.radiusLg
                color: dndMa.containsMouse ? Qt.tint(Theme.panel, Theme.hover) : Theme.panel
                border.width: 1
                border.color: Theme.line

                BarText {
                    anchors {
                        left: parent.left
                        leftMargin: 12
                        verticalCenter: parent.verticalCenter
                    }
                    text: "Do Not Disturb"
                }

                Rectangle {
                    anchors {
                        right: parent.right
                        rightMargin: 12
                        verticalCenter: parent.verticalCenter
                    }
                    // Fully round: Theme.radius is for boxes.
                    implicitWidth: 30
                    implicitHeight: 18
                    radius: height / 2
                    color: Notifs.dnd ? Theme.bright : Theme.well
                    border.width: Notifs.dnd ? 0 : 1
                    border.color: Theme.line2

                    Behavior on color {
                        ColorAnimation {
                            duration: Theme.anim
                            easing.type: Theme.ease
                        }
                    }

                    Rectangle {
                        y: 3
                        x: Notifs.dnd ? 15 : 3
                        width: 12
                        height: 12
                        radius: height / 2
                        color: Notifs.dnd ? Theme.ground : Theme.dim

                        Behavior on x {
                            NumberAnimation {
                                duration: Theme.anim
                                easing.type: Theme.ease
                            }
                        }
                    }
                }

                MouseArea {
                    id: dndMa
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: Notifs.dnd = !Notifs.dnd
                }
            }

            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 6
                model: Notifs.history

                delegate: NotifCard {
                    id: card

                    required property var modelData

                    width: ListView.view.width
                    notif: modelData
                    showAge: true
                    onDismissed: card.modelData.dismiss()
                }

                BarText {
                    anchors.centerIn: parent
                    visible: Notifs.history.length === 0
                    text: "No notifications"
                    color: Theme.dim
                    weight: 400
                }
            }
        }
    }
}
