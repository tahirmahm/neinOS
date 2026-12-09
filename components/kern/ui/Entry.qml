import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: field
    font.family: Optical.fontFamily
    font.pixelSize: 13
    implicitHeight: 30
    leftPadding: 14
    rightPadding: 14
    color: Optical.ink
    placeholderTextColor: Optical.secondary
    selectByMouse: true
    maximumLength: 4096
    background: Rectangle {
        color: Optical.paper
        radius: 11
        border.color: field.activeFocus ? Optical.ink : Optical.divider
        border.width: field.activeFocus ? 2 : 1
    }
}
