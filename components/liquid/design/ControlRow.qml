import QtQuick
import QtQuick.Layouts

Item {
    id: row
    property string title: ""
    property string description: ""
    property string iconName: ""
    property bool separator: true
    property alias control: accessory.sourceComponent
    readonly property alias controlItem: accessory.item
    implicitWidth: 300
    implicitHeight: Math.max(52, content.implicitHeight + 24)
    Accessible.role: Accessible.Grouping
    Accessible.name: title

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.topMargin: 12
        anchors.bottomMargin: 12
        spacing: 12
        Image {
            visible: row.iconName !== ""
            source: Tokens.icon(row.iconName)
            fillMode: Image.PreserveAspectFit
            Layout.preferredWidth: 22
            Layout.preferredHeight: 22
            Layout.alignment: Qt.AlignVCenter
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text {
                text: row.title
                color: Tokens.text
                font.family: Tokens.fontFamily
                font.pixelSize: Tokens.bodySize
                font.weight: Font.Medium
                wrapMode: Text.Wrap
                Layout.fillWidth: true
                textFormat: Text.PlainText
            }
            Text {
                visible: text.length > 0
                text: row.description
                color: Tokens.secondary
                font.family: Tokens.fontFamily
                font.pixelSize: Tokens.secondarySize
                wrapMode: Text.Wrap
                Layout.fillWidth: true
                textFormat: Text.PlainText
            }
        }
        Loader {
            id: accessory
            visible: sourceComponent !== null
            Layout.alignment: Qt.AlignVCenter
        }
    }
    Rectangle {
        visible: row.separator
        height: 1
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        color: Tokens.divider
    }
}
