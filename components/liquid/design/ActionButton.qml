import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: button
    property string iconName: ""
    property bool primary: false
    property bool approval: false
    property bool busy: false
    property bool available: true
    property bool iconOnly: false
    property int iconSize: 18
    property string busyText: qsTr("Working…")
    readonly property color foreground: approval ? Tokens.accentText
        : primary ? Tokens.surface : Tokens.text
    readonly property bool paleIcon: primary && !approval ? !Tokens.dark : Tokens.dark && !approval
    readonly property color rest: approval ? Tokens.accent : primary ? Tokens.text : Tokens.surface

    enabled: available && !busy
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    padding: iconOnly ? 8 : 13
    implicitWidth: Math.max(44, symbols.implicitWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(Tokens.controlHeight, symbols.implicitHeight + 12)
    font.family: Tokens.fontFamily
    font.pixelSize: 14
    font.weight: Font.DemiBold

    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.description: busy ? busyText : ""

    background: Rectangle {
        radius: 11
        color: {
            if (button.approval || button.primary) {
                if (button.down) return Qt.tint(button.rest, "#30000000")
                if (button.hovered) return Qt.tint(button.rest, "#1cffffff")
                return button.rest
            }
            return button.down ? Tokens.pressed : button.hovered ? Tokens.hover : button.rest
        }
        opacity: !button.enabled && !button.busy ? 0.48 : 1
        border.width: button.visualFocus ? 2 : 1
        border.color: button.visualFocus ? Tokens.focus :
            button.approval || button.primary ? color : Tokens.divider
        Behavior on color { ColorAnimation { duration: button.down ? Tokens.pressDuration : Tokens.hoverDuration } }
    }
    contentItem: Item {
        implicitWidth: symbols.implicitWidth
        implicitHeight: symbols.implicitHeight
        opacity: !button.enabled && !button.busy ? 0.48 : 1
        Row {
            id: symbols
            anchors.centerIn: parent
            spacing: 8
            Image {
                visible: button.iconName !== "" || button.busy
                width: button.iconSize
                height: width
                anchors.verticalCenter: parent.verticalCenter
                fillMode: Image.PreserveAspectFit
                source: Tokens.icon(button.busy ? "clock" : button.iconName,
                    button.paleIcon ? "light" : "dark")
            }
            Text {
                visible: !button.iconOnly
                maximumLineCount: 1
                elide: Text.ElideRight
                width: Math.min(implicitWidth, Math.max(0, button.availableWidth -
                    (button.iconName || button.busy ? button.iconSize + symbols.spacing : 0)))
                anchors.verticalCenter: parent.verticalCenter
                text: button.busy ? button.busyText : button.text
                textFormat: Text.PlainText
                font: button.font
                color: button.foreground
            }
        }
    }
}
