import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Button {
    id: row
    required property string heading
    required property string detail
    required property string glyph
    property bool divide: false
    Accessible.name: heading
    Accessible.description: detail
    implicitHeight: 70
    padding: 8
    leftPadding: 14
    rightPadding: 15
    hoverEnabled: true
    contentItem: RowLayout {
        spacing: 16
        Rectangle {
            implicitWidth: 48; implicitHeight: 48; radius: 12
            color: Optical.dark ? "#393a3d" : "#e9ffffff"
            Image { anchors.centerIn: parent; width: 26; height: 26; source: Optical.icon(row.glyph) }
        }
        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true
            Copy { Layout.fillWidth: true; text: row.heading; font.pixelSize: 19; font.weight: Font.DemiBold }
            Copy { Layout.fillWidth: true; text: row.detail; color: Optical.secondary; font.pixelSize: 15 }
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
