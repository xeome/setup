import QtQuick

// Every label in the shell.
//
// Set `weight`, not `font.weight`. Qt rounds font.weight to the nearest 100,
// so the weight also drives Inter Variable's wght axis to render as asked.
// Reading font.weight inside the axis binding instead is a binding loop.
//
Text {
    property int weight: Theme.weight
    property bool tabular: false

    color: Theme.text
    font.family: Theme.family
    font.pixelSize: Theme.body
    font.weight: weight
    font.variableAxes: ({
            wght: weight
        })
    font.features: ({
            tnum: tabular ? 1 : 0
        })
    renderType: Text.NativeRendering
}
