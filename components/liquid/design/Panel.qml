import QtQuick
import QtQuick.Controls.Basic

Control {
    id: panel
    default property alias contents: holder.data
    property real radius: Tokens.panelRadius
    property color backgroundColor: Tokens.surface
    property color rimColor: Tokens.divider
    padding: 24
    implicitWidth: 240
    implicitHeight: 120

    contentItem: Item { id: holder }
    background: ContinuousSurface {
        radius: panel.radius
        fillColor: panel.backgroundColor
        rimColor: panel.rimColor
    }
}
