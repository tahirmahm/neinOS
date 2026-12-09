import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Button {
    id: row
    readonly property real density: Math.max(0.82, Math.min(1.25, width / 632))
    required property string heading
    required property string detail
    required property string glyph
    property bool divide: false
    Accessible.name: heading
    Accessible.description: detail
    implicitHeight: 70 * density
    padding: 8
    leftPadding: 14
    rightPadding: 15
    hoverEnabled: true
    contentItem: RowLayout {
        spacing: 16
        Rectangle {
            implicitWidth: 48 * row.density; implicitHeight: 48 * row.density; radius: 12 * row.density
            color: Optical.dark ? "#393a3d" : "#e9ffffff"
            Image { anchors.centerIn: parent; width: 26 * row.density; height: 26 * row.density; source: Optical.icon(row.glyph) }
        }
        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true
            Copy { Layout.fillWidth: true; text: row.heading; font.pixelSize: 19 * row.density; font.weight: Font.DemiBold }
            Copy { Layout.fillWidth: true; text: row.detail; color: Optical.secondary; font.pixelSize: 15 * row.density }
        }
        Image { source: Optical.icon("arrow-right"); Layout.preferredWidth: 19; Layout.preferredHeight: 19 }
    }
    background: Rectangle {
        radius: 12
        color: row.hovered || row.visualFocus || row.down ? (Optical.dark ? "#48494b" : "#b3ffffff") : "transparent"
        border.width: row.visualFocus ? 2 : 0
        border.color: Optical.ink
        Rectangle {
            visible: row.divide
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            height: 1
            color: Optical.divider
        }
    }
}
