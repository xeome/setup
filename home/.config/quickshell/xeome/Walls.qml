import QtQuick
import QtQuick.Layouts
import Qt.labs.folderlistmodel
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "Calc.mjs" as Calc

// Super+Shift+W, through `qs -c xeome ipc call walls toggle`.
// set-wallpaper records the choice for login and hyprlock.
Scope {
    id: root

    readonly property string home: Quickshell.env("HOME")
    readonly property string dir: `${root.home}/.config/wallpapers`
    readonly property string setter: `${root.home}/.local/bin/set-wallpaper`

    property var scr: null
    property var files: []

    function toggle(): void {
        if (win.visible) {
            win.visible = false;
            return;
        }
        root.scr = Quickshell.screens.find(s => s.name === Compositor.focusedMonitor) ?? Quickshell.screens[0];
        record.reload();
        win.visible = true;
        list.currentIndex = Math.max(0, Calc.sourceOf(record.text().trim(), root.files));
        list.recenter();
        list.forceActiveFocus();
    }

    function apply(): void {
        const file = root.files[list.currentIndex];
        if (!file)
            return;
        Quickshell.execDetached([root.setter, `${root.dir}/${file}`]);
        win.visible = false;
    }

    IpcHandler {
        target: "walls"

        function toggle(): void {
            root.toggle();
        }
    }

    FileView {
        id: record

        path: `${root.home}/.local/state/dots/wallpaper`
        blockAllReads: true
    }

    // awww leaves a newly plugged-in screen black.
    Connections {
        target: Quickshell

        function onScreensChanged(): void {
            replug.restart();
        }
    }

    Timer {
        id: replug

        // Long enough for awww-daemon to see the new screen too.
        interval: 1000
        onTriggered: Quickshell.execDetached([root.setter])
    }

    // A FolderListModel started on a missing folder lists the working
    // directory instead and never notices the folder appearing.
    Process {
        running: true
        command: ["mkdir", "-p", root.dir]
        onExited: originals.folder = `file://${root.dir}`
    }

    FolderListModel {
        id: originals

        nameFilters: ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.JPG", "*.JPEG", "*.PNG", "*.WEBP"]
        showDirs: false
        onCountChanged: {
            const out = [];
            for (let i = 0; i < count; i++)
                out.push(get(i, "fileName"));
            root.files = out;
        }
    }

    PanelWindow {
        id: win

        // The slice geometry, from the screen: tall slices, the focused one
        // wide, each leaning right by `lean` across its height.
        readonly property real sliceH: Math.round(height * 0.55)
        readonly property real wideW: Math.round(width * 0.42)
        readonly property real narrowW: Math.round(width * 0.05)
        readonly property real lean: Math.round(sliceH * 0.12)

        screen: root.scr
        visible: false
        anchors {
            left: true
            right: true
            top: true
            bottom: true
        }
        color: "#D9000000"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: visible ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        WlrLayershell.namespace: "quickshell-walls"

        MouseArea {
            // One slice per notch (120): a touchpad sends many small deltas,
            // and a zero one when the gesture ends.
            property real travel: 0

            anchors.fill: parent
            // Above or below the strip only: beside a slice is the gap its
            // slant leaves, still the strip.
            onClicked: mouse => {
                if (mouse.y < list.y || mouse.y > list.y + list.height)
                    win.visible = false;
            }
            onWheel: wheel => {
                travel += wheel.angleDelta.y || wheel.angleDelta.x;
                for (; travel >= 120; travel -= 120)
                    list.decrementCurrentIndex();
                for (; travel <= -120; travel += 120)
                    list.incrementCurrentIndex();
            }
        }

        ListView {
            id: list

            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -Math.round(win.height * 0.04)
            width: parent.width
            height: win.sliceH
            orientation: ListView.Horizontal
            model: root.files
            // Neighbours' slanted edges are parallel, so the gap between
            // them is `spacing` all the way up.
            spacing: 10
            interactive: false
            focus: true
            keyNavigationEnabled: true
            onCurrentIndexChanged: Qt.callLater(list.recenter)

            // The focused slice in the middle, re-done on every width step of
            // every slice, because the one shrinking beside it moves it too.
            // forceLayout() first, or the position read is a frame old. No
            // highlight range: StrictlyEnforceRange re-picks the current item
            // as widths animate, and stepping left runs on to the first slice.
            function recenter(): void {
                forceLayout();
                positionViewAtIndex(currentIndex, ListView.Center);
            }

            Keys.onPressed: e => {
                if (e.key === Qt.Key_Escape)
                    win.visible = false;
                else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)
                    root.apply();
                else
                    return;
                e.accepted = true;
            }

            delegate: Item {
                id: slice

                required property string modelData
                required property int index
                readonly property bool current: ListView.isCurrentItem

                width: current ? win.wideW : win.narrowW
                height: win.sliceH

                Behavior on width {
                    NumberAnimation {
                        duration: Theme.anim
                        easing.type: Theme.ease
                    }
                }

                onWidthChanged: Qt.callLater(list.recenter)

                // The slice: an upright Item sheared into a parallelogram
                // (x shifted right by lean · (1 − y/h)) and clipped there. Its
                // image is sheared back, so the picture stays upright.
                Item {
                    id: shape

                    readonly property real k: win.lean / height

                    width: parent.width
                    height: parent.height
                    clip: true
                    transform: Matrix4x4 {
                        matrix: Qt.matrix4x4(1, -shape.k, 0, win.lean, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
                    }

                    Image {
                        width: slice.width + win.lean
                        height: slice.height
                        source: `file://${root.dir}/${encodeURIComponent(slice.modelData)}`
                        sourceSize.height: win.sliceH
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        transform: Matrix4x4 {
                            matrix: Qt.matrix4x4(1, shape.k, 0, -win.lean, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
                        }
                    }

                    Rectangle {
                        anchors.fill: parent
                        color: slice.current ? "transparent" : "#59000000"
                        border.width: 1
                        border.color: slice.current ? Theme.bright : Theme.line
                    }

                    // Inside the shear, so clicks follow the slanted edges.
                    MouseArea {
                        anchors.fill: parent
                        onClicked: slice.current ? root.apply() : list.currentIndex = slice.index
                    }
                }
            }
        }

        ColumnLayout {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: list.bottom
            anchors.topMargin: 28
            spacing: 8

            Surface {
                Layout.alignment: Qt.AlignHCenter
                implicitWidth: title.implicitWidth + Theme.pad * 2
                implicitHeight: title.implicitHeight + 12

                BarText {
                    id: title

                    anchors.centerIn: parent
                    text: list.count ? (root.files[list.currentIndex] ?? "").replace(/\.[^.]*$/, "") : "Run wallpapers in zsh to fetch pictures"
                    color: Theme.bright
                    weight: 600
                }
            }

            Surface {
                Layout.alignment: Qt.AlignHCenter
                implicitWidth: keys.implicitWidth + Theme.pad * 2
                implicitHeight: keys.implicitHeight + 10
                radius: Theme.radius

                BarText {
                    id: keys

                    anchors.centerIn: parent
                    text: list.count ? "←→  browse     ↵  apply     esc  close" : "esc  close"
                    color: Theme.dim
                    font.pixelSize: Theme.caption
                }
            }
        }
    }
}
