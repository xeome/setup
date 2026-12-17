import QtQuick
import QtQuick.Effects

// Every panel in the shell: the bar, menus, tooltips, the OSD, notifications.
// Children go on top of it like on a Rectangle.
//
// The ring sits inside the item because hosts fill their
// window, which clips anything outside. A popover sets `shadow`, and its
// window leaves Theme.shadowPad around it for the shadow to land in.
Item {
    id: root

    property color fill: Theme.raised
    property color edge: Theme.line2
    property int radius: Theme.radiusPop
    // False on the bar: it is square, edge to edge, and draws its own bottom rule.
    property bool edged: true
    property bool lifted: false
    property bool shadow: false

    readonly property int inset: edged ? 1 : 0

    RectangularShadow {
        visible: root.shadow
        anchors.fill: parent
        offset.y: Theme.shadowY
        blur: Theme.shadowBlur
        radius: root.radius
        color: Theme.shadow
    }

    Rectangle {
        visible: root.edged
        anchors.fill: parent
        radius: root.radius
        color: "transparent"
        border.width: 1
        border.color: Theme.ring
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: root.inset
        radius: Math.max(0, root.radius - root.inset)
        color: root.fill
        border.width: root.inset
        border.color: root.edge
    }

    // A rounded ring cut to its top part, so the highlight bends with the
    // corners and stops before the sides.
    Item {
        visible: root.edged && root.lifted
        anchors {
            left: parent.left
            right: parent.right
            top: parent.top
            margins: 2
        }
        height: root.radius
        clip: true

        Rectangle {
            width: parent.width
            height: parent.height * 3
            radius: Math.max(0, root.radius - 2)
            color: "transparent"
            border.width: 1
            border.color: Theme.lift
        }
    }
}
