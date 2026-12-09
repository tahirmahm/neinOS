import QtQuick
import QtQuick.Controls.Basic

Button {
    id: control
    property bool primary: false
    implicitHeight: 30
    leftPadding: 12
    rightPadding: 12
    hoverEnabled: true
    opacity: enabled ? 1 : 0.53
    contentItem: Copy {
        text: control.text
        font.pixelSize: 13
        font.weight: Font.DemiBold
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        color: control.primary ? "#101114" : Optical.ink
        wrapMode: Text.NoWrap
    }
    background: Rectangle {
        radius: 11
        color: control.primary ? (control.down ? "#e5ba00" : Optical.highlight) :
               (control.hovered || control.down ? (Optical.dark ? "#414144" : "#e6e7ea") : Optical.paper)
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Optical.ink : (control.primary ? color : Optical.divider)
    }
}
