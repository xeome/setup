import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root

    property string tone: ""
    // Keeps the row from resizing when a value changes width.
    property int minWidth: 0
    // Modules blank this while their menu is open, since both hang below the
    // module and would stack.
    property string tooltipText: ""
    // A menu (a PopupWindow, not an Item) declared in a module lands here too,
    // and the RowLayout stores it without laying it out.
    default property alias content: layout.data

    signal clicked(int button)

    readonly property bool hovered: ma.containsMouse
    // Modules bind their labels to this so a fill takes its text with it.
    readonly property bool badge: tone === "warn" || tone === "hot"
    readonly property color hue: tone === "hot" ? Theme.hot : Theme.warm
    readonly property color fg: badge ? hue : tone === "sel" ? Theme.bright : Theme.text

    // The menu's grabFocus already closed it on the click that lands here, so a
    // click right after closing must not reopen it.
    function openMenu(menu: var): void {
        if (!menu.visible && Date.now() - menu.closedAt > 200)
            menu.visible = true;
    }

    // 7 px a side and the bar's 4 px row spacing put labels 18 px apart.
    implicitWidth: Math.max(minWidth, layout.implicitWidth + 14)
    implicitHeight: Theme.control

    radius: Theme.radius
    color: badge ? Qt.alpha(hue, hovered ? 0.16 : 0.11) : tone === "sel" ? (hovered ? Theme.line : Theme.sel) : hovered ? Theme.hover : "transparent"
    border.width: badge || tone === "sel" ? 1 : 0
    border.color: badge ? Qt.alpha(hue, 0.22) : Theme.line

    Behavior on color {
        ColorAnimation {
            duration: Theme.anim
            easing.type: Theme.ease
        }
    }

    // Assigned to `data` explicitly: the default property is aliased to
    // layout.data, so bare children here would land inside the layout.
    data: [
        RowLayout {
            id: layout
            anchors.centerIn: parent
            spacing: 6
        },

        MouseArea {
            id: ma
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
            onClicked: e => root.clicked(e.button)
        },

        Tooltip {
            anchorItem: root
            hovered: root.hovered && root.tooltipText !== ""

            BarText {
                text: root.tooltipText
                color: Theme.text
            }
        }
    ]
}
