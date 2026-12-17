import QtQuick
import Quickshell.Services.Notifications
import Quickshell.Widgets

//
// ponytail: no inline replies; they need state the Notification object
// doesn't carry.
Surface {
    id: root

    required property var notif
    // Only the history list sets it; a popup's age would always read "now".
    property bool showAge: false
    // The popup stack sets it; its window leaves room for the shadow.
    property bool floating: false

    signal dismissed

    // The popup stack stops its expiry countdown while this is true.
    readonly property bool hovered: ma.containsMouse
    readonly property bool critical: notif?.urgency === NotificationUrgency.Critical
    readonly property string age: root.showAge && root.notif ? Notifs.age(root.notif) : ""
    // The spec reserves the "default" action for a click on the body, not a
    // button.
    readonly property var defaultAction: notif?.actions.find(a => a.identifier === "default") ?? null
    readonly property var otherActions: notif?.actions.filter(a => a.identifier !== "default") ?? []

    readonly property color base: floating ? Theme.raised : Theme.panel

    radius: floating ? Theme.radiusPop : Theme.radiusLg
    edge: floating ? Theme.line2 : Theme.line
    shadow: floating
    implicitWidth: 400
    implicitHeight: Math.max(64, col.implicitHeight + 28)
    fill: ma.containsMouse ? Qt.tint(base, Theme.hover) : base

    Behavior on fill {
        ColorAnimation {
            duration: Theme.anim
            easing.type: Theme.ease
        }
    }

    // Rounded itself because `clip` is a rectangular scissor and would square
    // the strip's ends. Inset by the card's 1px ring.
    Rectangle {
        visible: root.critical
        anchors.fill: parent
        anchors.margins: 1
        radius: root.radius - 1
        color: Qt.alpha(Theme.hot, 0.05)
    }

    Rectangle {
        visible: root.critical
        anchors {
            left: parent.left
            top: parent.top
            bottom: parent.bottom
            margins: 1
        }
        width: 2
        topLeftRadius: root.radius - 1
        bottomLeftRadius: root.radius - 1
        color: Theme.hot
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        // Nothing after invoke(): see the action buttons' MouseArea below.
        onClicked: root.defaultAction ? root.defaultAction.invoke() : root.dismissed()
    }

    IconImage {
        id: icon
        anchors {
            left: parent.left
            leftMargin: 18
            verticalCenter: parent.verticalCenter
        }
        implicitSize: 32
        visible: source != ""
        source: root.notif?.image || root.notif?.appIcon || ""
    }

    Column {
        id: col
        anchors {
            left: icon.visible ? icon.right : parent.left
            right: close.left
            leftMargin: icon.visible ? 12 : 18
            rightMargin: 10
            verticalCenter: parent.verticalCenter
        }
        spacing: 3

        BarText {
            text: (root.notif?.appName ?? "") + (root.age === "" ? "" : `  ·  ${root.age}`)
            color: Theme.dim
            font.pixelSize: Theme.caption
        }

        BarText {
            width: parent.width
            text: root.notif?.summary ?? ""
            weight: 600
            color: Theme.bright
            elide: Text.ElideRight
        }

        BarText {
            width: parent.width
            visible: text !== ""
            text: root.notif?.body ?? ""
            color: Theme.text
            weight: 400
            textFormat: Text.StyledText   // Notifs advertises bodyMarkupSupported
            wrapMode: Text.Wrap
            maximumLineCount: 6
            elide: Text.ElideRight
        }

        Row {
            spacing: 6
            visible: root.otherActions.length > 0
            topPadding: 4

            Repeater {
                model: root.otherActions

                delegate: Rectangle {
                    id: action

                    required property var modelData

                    implicitWidth: actionLabel.implicitWidth + 20
                    implicitHeight: Theme.control
                    radius: Theme.radius
                    color: actionMa.containsMouse ? Theme.hover : "transparent"
                    border.width: 1
                    border.color: Theme.line2

                    BarText {
                        id: actionLabel
                        anchors.centerIn: parent
                        text: action.modelData.text
                        font.pixelSize: Theme.body
                    }

                    MouseArea {
                        id: actionMa
                        anchors.fill: parent
                        hoverEnabled: true
                        // Nothing after this: invoking an action closes a
                        // non-resident notification and destroys this card
                        // mid-handler. dismiss() on the close button does too.
                        onClicked: action.modelData.invoke()
                    }
                }
            }
        }
    }

    Rectangle {
        id: close
        anchors {
            right: parent.right
            top: parent.top
            rightMargin: 6
            topMargin: 6
        }
        implicitWidth: Theme.control
        implicitHeight: Theme.control
        radius: Theme.radius
        color: closeMa.containsMouse ? Theme.hover : "transparent"

        BarText {
            anchors.centerIn: parent
            text: "✕"
            font.pixelSize: Theme.body - 2
            color: closeMa.containsMouse ? Theme.text : Theme.dim
        }

        MouseArea {
            id: closeMa
            anchors.fill: parent
            hoverEnabled: true
            onClicked: root.notif.dismiss()
        }
    }
}
