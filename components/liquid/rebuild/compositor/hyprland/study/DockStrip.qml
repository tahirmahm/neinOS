import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Shapes
import "Outline.js" as Outline

Item {
    id: dock

    property bool compositorMaterial: false
    property bool reducedMotion: false
    property var availableApps: []
    property var runningApps: []
    property url artwork: Qt.resolvedUrl("../../../../design/icons/")
    signal activated(string app)

    implicitWidth: buttonsRow.implicitWidth + 18
    implicitHeight: 55

    readonly property var applications: [
        { id: "files", name: "Files", icon: "files" },
        { id: "browser", name: "Web", icon: "browser" },
        { id: "terminal", name: "Terminal", icon: "terminal" },
        { id: "intelligence", name: "Intelligence", icon: "mark" },
        { id: "workspaces", name: "Workspaces", icon: "workspace" },
        { id: "settings", name: "Settings", icon: "settings" },
    ]

    Shape {
        x: 0.5
        y: 0.5
        width: dock.width - 1
        height: dock.height - 1
        ShapePath {
            strokeColor: "#70f9fbff"
            strokeWidth: 1
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: 0; y2: dock.height
                GradientStop { position: 0; color: dock.compositorMaterial ? "#70eef5ff" : "#b0e4ebf6" }
                GradientStop { position: 1; color: dock.compositorMaterial ? "#506a819c" : "#a695a8c0" }
            }
            PathSvg { path: Outline.svg(dock.width - 1, dock.height - 1, 21) }
        }
    }

    Row {
        id: buttonsRow
        spacing: 3
        anchors.centerIn: parent

        Repeater {
            model: dock.applications

            Basic.Button {
                id: button
                required property var modelData
                readonly property bool featured: modelData.id === "intelligence"
                readonly property bool active: dock.runningApps.indexOf(modelData.id) >= 0

                width: 44
                height: 45
                enabled: dock.availableApps.indexOf(modelData.id) >= 0
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus
                Accessible.name: modelData.name
                onClicked: dock.activated(modelData.id)
                Basic.ToolTip.visible: hovered
                Basic.ToolTip.delay: 440
                Basic.ToolTip.text: modelData.name

                background: Rectangle {
                    x: 2; y: 1; width: 40; height: 40; radius: 15
                    color: button.down ? "#72f4f8ff" : button.featured ? "#d8edf4ff" : button.hovered ? "#58f7fbff" : "transparent"
                    border.color: button.activeFocus ? "#244e78" : button.featured ? "#94ffffff" : "transparent"
                    border.width: button.activeFocus ? 1.5 : 1
                    opacity: button.enabled ? 1 : 0.55
                }

                contentItem: Item {
                    RetargetSpring {
                        id: hoverSpring
                        target: button.down ? 0.94 : button.hovered ? 1.10 : 1
                        animated: !dock.reducedMotion
                    }
                    Image {
                        x: (parent.width - width) / 2
                        y: (parent.height - height) / 2 - 2
                        width: 22; height: 22
                        sourceSize.width: 64; sourceSize.height: 64
                        source: dock.artwork.toString() + button.modelData.icon + "-dark.svg"
                        fillMode: Image.PreserveAspectFit
                        opacity: button.enabled ? 1 : 0.42
                        scale: hoverSpring.value
                        Accessible.ignored: true
                    }
                    Rectangle {
                        visible: button.active
                        width: 3; height: 3; radius: 1.5
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 1
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: "#324153"
                    }
                }
            }
        }
    }
}
