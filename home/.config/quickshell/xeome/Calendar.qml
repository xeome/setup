import QtQuick
import QtQuick.Layouts
import Quickshell
import "Calc.mjs" as Calc

// The clock's calendar. Click-toggled rather than hover-shown: a popup that
// dies on mouse-leave has no month arrows you can actually reach.
Popup {
    id: root

    // Today, live from the clock, so both the highlight and the reset target
    // roll over at midnight with the popup open.
    required property var today

    // Months away from today. The arrows walk it; the title resets it.
    property int offset: 0

    readonly property var first: new Date(today.getFullYear(), today.getMonth() + offset, 1)

    readonly property int todayWeek: Calc.isoWeek(today)

    // Six Monday-first weeks — enough for any month, including a 31-day one
    // that starts on a Sunday.
    readonly property var weeks: {
        const origin = new Date(first.getFullYear(), first.getMonth(), 1 - (first.getDay() + 6) % 7);
        const out = [];
        for (let w = 0; w < 6; w++) {
            const monday = new Date(origin.getFullYear(), origin.getMonth(), origin.getDate() + w * 7);
            const days = [];
            for (let d = 0; d < 7; d++) {
                const c = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + d);
                days.push({
                    day: c.getDate(),
                    inMonth: c.getMonth() === first.getMonth(),
                    today: c.toDateString() === today.toDateString(),
                    weekend: d > 4
                });
            }
            out.push({
                week: Calc.isoWeek(monday),
                days: days
            });
        }
        return out;
    }

    contentWidth: body.implicitWidth + 28
    contentHeight: body.implicitHeight + 28

    // Reopening should land on the current month, not wherever you browsed to.
    onVisibleChanged: if (!visible)
        offset = 0

    component NavButton: Rectangle {
        id: nav

        property string glyph
        signal activated

        implicitWidth: Theme.control
        implicitHeight: Theme.control
        radius: Theme.radius
        color: navMa.containsMouse ? Theme.hover : "transparent"
        border.width: 1
        border.color: Theme.line2

        BarText {
            anchors.centerIn: parent
            text: nav.glyph
        }

        MouseArea {
            id: navMa
            anchors.fill: parent
            hoverEnabled: true
            onClicked: nav.activated()
        }
    }

    ColumnLayout {
        id: body
        anchors.centerIn: parent
        spacing: 9

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            NavButton {
                glyph: "󰅁"
                onActivated: root.offset--
            }

            BarText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: Qt.formatDateTime(root.first, "MMMM yyyy")
                font.pixelSize: Theme.body
                weight: 600
                color: Theme.bright
            }

            NavButton {
                glyph: "󰅂"
                onActivated: root.offset++
            }
        }

        Rule {}

        Column {
            Layout.alignment: Qt.AlignHCenter
            spacing: 2

            Row {
                spacing: 2

                // Spacer above the week-number column.
                Item {
                    width: 24
                    height: 20
                }

                Repeater {
                    model: ["M", "T", "W", "T", "F", "S", "S"]

                    delegate: BarText {
                        required property string modelData

                        width: 34
                        height: 20
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        text: modelData
                        font.pixelSize: Theme.caption
                        color: Theme.dim
                    }
                }
            }

            Repeater {
                model: root.weeks

                delegate: Row {
                    id: weekRow

                    required property var modelData

                    spacing: 2

                    BarText {
                        width: 24
                        height: 34
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        tabular: true
                        text: weekRow.modelData.week
                        font.pixelSize: Theme.caption
                        color: weekRow.modelData.week === root.todayWeek && root.offset === 0 ? Theme.text : Theme.dim
                    }

                    Repeater {
                        model: weekRow.modelData.days

                        delegate: Rectangle {
                            id: cell

                            required property var modelData

                            width: 34
                            height: 34
                            radius: Theme.radius
                            color: cell.modelData.today ? Theme.text : "transparent"

                            BarText {
                                anchors.centerIn: parent
                                tabular: true
                                text: cell.modelData.day
                                weight: cell.modelData.today ? 600 : Theme.weight
                                color: cell.modelData.today ? Theme.ground : cell.modelData.inMonth ? Theme.text : Theme.dim
                            }
                        }
                    }
                }
            }
        }

        Rule {}

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            BarText {
                Layout.fillWidth: true
                text: Qt.formatDateTime(root.today, "ddd d MMM yyyy") + "  ·  week " + root.todayWeek
                font.pixelSize: Theme.caption
                color: Theme.dim
            }

            Rectangle {
                implicitWidth: todayLabel.implicitWidth + 20
                implicitHeight: Theme.control
                radius: Theme.radius
                color: todayMa.containsMouse && root.offset !== 0 ? Theme.hover : "transparent"
                border.width: 1
                border.color: Theme.line2
                opacity: root.offset === 0 ? 0.4 : 1

                BarText {
                    id: todayLabel
                    anchors.centerIn: parent
                    text: "Today"
                }

                MouseArea {
                    id: todayMa
                    anchors.fill: parent
                    hoverEnabled: true
                    enabled: root.offset !== 0
                    onClicked: root.offset = 0
                }
            }
        }
    }
}
