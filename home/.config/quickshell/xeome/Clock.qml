import QtQuick
import Quickshell

BarModule {
    id: root

    property bool precise: false

    onClicked: button => {
        if (button === Qt.RightButton)
            root.precise = !root.precise;
        else
            root.openMenu(cal);
    }

    SystemClock {
        id: clock
        precision: root.precise ? SystemClock.Seconds : SystemClock.Minutes
    }

    BarLabel {
        text: Qt.formatDateTime(clock.date, root.precise ? "HH:mm:ss" : "HH:mm")
        tabular: true
        color: Theme.bright
    }

    BarLabel {
        text: Qt.formatDateTime(clock.date, root.precise ? "dd/MM/yyyy" : "ddd dd MMM")
        color: Theme.dim
    }

    Calendar {
        id: cal
        anchorItem: root
        today: clock.date
    }
}
