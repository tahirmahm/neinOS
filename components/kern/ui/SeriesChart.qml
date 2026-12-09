import QtQuick

Item {
    id: chart
    required property var values
    required property string label
    implicitHeight: 84
    readonly property real extent: Math.max(0, ...values.map(value => Math.abs(value))) || 1
    readonly property bool negative: values.some(value => value < 0)
    readonly property bool positive: values.some(value => value > 0)
    readonly property real zeroY: negative ? (positive ? height / 2 : 1) : height - 1
    Accessible.role: Accessible.Graphic
    Accessible.name: label + ". " + values.join(", ")

    Rectangle {
        width: parent.width; height: 1
        y: chart.zeroY
        color: Optical.divider
    }
    Repeater {
        model: chart.values
        delegate: Rectangle {
            required property int index
            required property real modelData
            readonly property real slotWidth: chart.width / Math.max(1, chart.values.length)
            x: index * slotWidth
            width: Math.max(1, Math.min(20, slotWidth - 2))
            height: Math.abs(modelData / chart.extent) *
                    (modelData >= 0 ? chart.zeroY : chart.height - chart.zeroY)
            y: modelData >= 0 ? chart.zeroY - height : chart.zeroY
            color: Optical.ink
            radius: Math.min(2, height / 2)
        }
    }
}
