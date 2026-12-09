import QtQuick
import QtQuick.Controls

Row {
    id: lights
    required property Window target
    property bool previouslyMaximized: false
    spacing: 0
    Repeater {
        model: ["Close", "Minimise", "Fullscreen"]
        delegate: AbstractButton {
            id: lamp
            required property int index
            required property string modelData
            width: 20; height: 28
            Accessible.name: modelData
            hoverEnabled: true
            onClicked: {
                if (index === 0) lights.target.close()
                else if (index === 1) lights.target.showMinimized()
                else if (lights.target.visibility === Window.FullScreen) {
                    if (lights.previouslyMaximized) lights.target.showMaximized()
                    else lights.target.showNormal()
                } else {
                    lights.previouslyMaximized = lights.target.visibility === Window.Maximized
                    lights.target.showFullScreen()
                }
            }
            background: Item {
                Rectangle {
                    anchors.centerIn: parent
                    width: 12; height: 12; radius: 6
                    color: lights.target.active ? ["#ff6059","#ffbd30","#29c941"][lamp.index] : "#c2c3c6"
                    border.width: 1; border.color: Qt.darker(color, 1.15)
                    Text {
                        anchors.centerIn: parent
                        visible: lamp.hovered || lamp.visualFocus
                        text: ["×","−","⤢"][lamp.index]
                        font.pixelSize: 10; color: "#292626"
                    }
                }
            }
            TapHandler {
                enabled: lamp.index === 2
                acceptedButtons: Qt.RightButton
                onTapped: actions.popup()
            }
            Menu {
                id: actions
                MenuItem { text: "Maximise"; onTriggered: lights.target.showMaximized() }
                MenuItem { text: "Restore"; onTriggered: lights.target.showNormal() }
                MenuItem { text: "Tile left"; enabled: windowGrid.available; onTriggered: windowGrid.tile(false) }
                MenuItem { text: "Tile right"; enabled: windowGrid.available; onTriggered: windowGrid.tile(true) }
            }
        }
    }
}
