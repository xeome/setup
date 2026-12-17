import QtQuick

// A mode or tool in a toolbar pill (Shot, ShotEditor, Walls). Selected is
// `sel`, never a colour.
Rectangle {
    id: chip

    property alias text: label.text
    property bool on

    signal clicked

    implicitWidth: label.implicitWidth + 24
    implicitHeight: Theme.control
    radius: Theme.radius
    color: chip.on ? Theme.sel : chipMa.containsMouse ? Theme.hover : "transparent"
    border.width: chip.on ? 1 : 0
    border.color: Theme.line

    BarText {
        id: label

        anchors.centerIn: parent
        color: chip.on ? Theme.bright : Theme.dim
        weight: chip.on ? 600 : Theme.weight
    }

    MouseArea {
        id: chipMa

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: chip.clicked()
    }
}
