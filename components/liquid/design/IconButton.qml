import QtQuick
import QtQuick.Controls.Basic

ActionButton {
    id: button
    iconOnly: true
    implicitWidth: Tokens.controlHeight
    implicitHeight: Tokens.controlHeight
    ToolTip.text: text
    ToolTip.delay: 650
    ToolTip.visible: hovered && text.length > 0 && !down
}
