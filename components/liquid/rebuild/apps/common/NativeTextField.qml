import QtQuick
import QtQuick.Controls
import "../../design" as Glass

TextField {
    id: control
    implicitHeight: 36
    leftPadding: 11
    rightPadding: 11
    font.family: Glass.Tokens.fontFamily
    font.pixelSize: 14
    color: Glass.Tokens.ink
    placeholderTextColor: Glass.Tokens.muted
    selectionColor: Glass.Tokens.focus
    selectedTextColor: "white"
    background: Rectangle {
        radius: 9
        color: Glass.Tokens.well
        border.width: control.activeFocus ? 1.5 : 1
        border.color: control.activeFocus ? Glass.Tokens.focus : Glass.Tokens.rule
    }
}
