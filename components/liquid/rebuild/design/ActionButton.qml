import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

AbstractButton {
    id: control
    property string iconName: ""
    property bool primary: false
    property bool attention: false
    property bool loading: false
    readonly property color restingColor: attention ? Tokens.approval : primary ? Tokens.ink : Tokens.well
    readonly property color foreground: attention ? "#17222e" : primary ? Tokens.paper : Tokens.ink

    implicitWidth: Math.max(64, implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(Tokens.controlHeight, implicitContentHeight + topPadding + bottomPadding)
    leftPadding: 13
    rightPadding: 13
    topPadding: 6
    bottomPadding: 6
    enabled: !loading
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    font.family: Tokens.fontFamily
    font.pixelSize: Tokens.bodySize
    font.weight: Font.DemiBold
    Accessible.role: Accessible.Button
    Accessible.name: text

    background: Rectangle {
        radius: 11
        color: control.down ? Qt.darker(control.restingColor, 1.12)
            : control.hovered ? Qt.lighter(control.restingColor, 1.10) : control.restingColor
        border.width: control.visualFocus ? 2 : control.primary || control.attention ? 0 : 1
        border.color: control.visualFocus ? Tokens.focus : Tokens.rule
        opacity: control.enabled || control.loading ? 1 : 0.48
        Behavior on color { ColorAnimation { duration: Tokens.hoverDuration } }
    }

    contentItem: RowLayout {
        spacing: 6
        Image {
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
            visible: control.loading || control.iconName.length > 0
            source: Tokens.icon(control.loading ? "clock" : control.iconName,
                control.attention ? "dark" : Tokens.dark !== control.primary ? "light" : "dark")
        }
        Text {
            Layout.fillWidth: true
            text: control.loading ? qsTr("Working…") : control.text
            font: control.font
            color: control.foreground
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
    }
}
