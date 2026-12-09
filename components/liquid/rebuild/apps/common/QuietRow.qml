import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../design" as Glass

Item {
    id: row
    property string label
    property string detail
    property bool divider: true
    default property alias actions: accessory.data
    implicitWidth: line.implicitWidth
    implicitHeight: Math.max(50, line.implicitHeight + 16)

    RowLayout {
        id: line
        anchors.fill: parent
        anchors.topMargin: 8
        anchors.bottomMargin: 8
        spacing: 12
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Label {
                Layout.fillWidth: true
                text: row.label
                color: Glass.Tokens.ink
                font.family: Glass.Tokens.fontFamily
                font.pixelSize: 14
                font.weight: Font.Medium
                wrapMode: Text.Wrap
            }
            Label {
                Layout.fillWidth: true
                visible: text.length > 0
                text: row.detail
                color: Glass.Tokens.muted
                font.family: Glass.Tokens.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
        }
        RowLayout {
            id: accessory
            spacing: 6
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Glass.Tokens.rule
        visible: row.divider
    }
}
