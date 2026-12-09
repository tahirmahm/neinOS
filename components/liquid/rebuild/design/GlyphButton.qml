import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: control
    property string iconName: ""
    property string accessibleName: text
    property bool selected: checked
    property int iconSize: 21
    property bool primary: false

    implicitWidth: 44
    implicitHeight: 44
    padding: 0
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.Button
    Accessible.name: accessibleName

    background: Rectangle {
        radius: Math.min(width, height) * 0.30
        color: control.primary ? "#eaf9fbfe"
            : control.down ? Tokens.pressed
            : control.hovered || control.selected ? Tokens.hover : "transparent"
        border.width: control.visualFocus ? 2 : control.primary ? 1 : 0
        border.color: control.visualFocus ? Tokens.focus : "#bdffffff"
        opacity: control.enabled ? 1 : 0.48
        Behavior on color { ColorAnimation { duration: Tokens.hoverDuration } }
    }

    contentItem: Item {
        Image {
            anchors.centerIn: parent
            width: control.iconSize
            height: width
            source: Tokens.icon(control.iconName, Tokens.dark && !control.primary ? "light" : "dark")
            fillMode: Image.PreserveAspectFit
            opacity: control.enabled ? 1 : 0.42
        }
    }

    ToolTip.text: accessibleName
    ToolTip.delay: 650
    ToolTip.visible: hovered && accessibleName.length > 0 && !down
}
