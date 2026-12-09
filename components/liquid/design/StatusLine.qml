import QtQuick
import QtQuick.Layouts

Item {
    id: line
    property string text: ""
    property string kind: "info"
    readonly property string iconName: kind === "success" ? "check" :
        kind === "warning" || kind === "error" ? "warning" : kind === "busy" ? "clock" : "info"
    implicitWidth: contents.implicitWidth
    implicitHeight: Math.max(contents.implicitHeight, 20)
    Accessible.role: Accessible.StaticText
    Accessible.name: text

    RowLayout {
        id: contents
        anchors.fill: parent
        spacing: 8
        Image {
            source: Tokens.icon(line.iconName)
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
        }
        Text {
            text: line.text
            textFormat: Text.PlainText
            font.family: Tokens.fontFamily
            font.pixelSize: Tokens.secondarySize
            wrapMode: Text.Wrap
            Layout.fillWidth: true
            color: line.kind === "error" ? Tokens.danger :
                line.kind === "success" ? Tokens.success : Tokens.secondary
        }
    }
}
