import QtQuick
import Quickshell
import Quickshell.Networking

// Wifi signal ramp, hidden unless connected over wifi.
BarModule {
    id: root

    readonly property var device: Networking.devices.values.find(d => d.connected && d.type === DeviceType.Wifi) ?? null
    readonly property var network: device?.networks.values.find(n => n.connected) ?? null

    visible: device !== null
    tooltipText: menu.visible ? "" : `${network?.name ?? "?"}\nStrength: ${Math.round((network?.signalStrength ?? 0) * 100)}%\n${device?.name ?? ""}`

    onClicked: button => {
        if (button === Qt.RightButton)
            Quickshell.execDetached(["nm-connection-editor"]);
        else
            root.openMenu(menu);
    }

    BarLabel {
        glyph: true
        text: menu.bars(root.network?.signalStrength ?? 0)
        color: root.fg
    }

    NetMenu {
        id: menu
        anchorItem: root
        device: root.device
    }
}
