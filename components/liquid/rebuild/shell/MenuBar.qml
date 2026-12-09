import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import "../design" as Glass

Window {
    id: bar
    title: "neinOS menu bar"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    width: Screen.width
    height: 31
    color: "transparent"
    property bool controlVisible: false
    signal controlRequested()
    property date clock: new Date()

    Shortcut { sequence: "Escape"; enabled: bar.controlVisible; onActivated: bar.controlRequested() }

    Timer {
        interval: 15000
        repeat: true
        running: true
        onTriggered: bar.clock = new Date()
    }

    Glass.OpticalSurface {
        anchors.fill: parent
        surfaceRole: "chrome"
        radius: 0
        tint: optical ? "#76263246" : "#90283548"
        rim: "#305e7796"
    }

    component MenuItem: AbstractButton {
        id: item
        property string launchTarget: ""
        property bool emphatic: false
        implicitHeight: 25
        implicitWidth: label.implicitWidth + 18
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        enabled: shellService.available.includes(launchTarget)
        Accessible.name: text
        onClicked: shellService.openApp(launchTarget)

        background: Rectangle {
            radius: 6
            color: item.down ? "#4d98aac8" : item.hovered ? "#3190a5c1" : "transparent"
            border.width: item.visualFocus ? 1 : 0
            border.color: "#badfff"
        }
        contentItem: Label {
            id: label
            text: item.text
            leftPadding: 9
            rightPadding: 9
            font.family: Glass.Tokens.fontFamily
            font.pixelSize: 13
            font.weight: item.emphatic ? Font.DemiBold : Font.Medium
            color: "#f4f7fc"
            opacity: item.enabled ? 1 : 0.59
            verticalAlignment: Text.AlignVCenter
        }
    }

    component StatusButton: AbstractButton {
        id: item
        property string iconName: ""
        property bool selected: false
        property string appAction: ""
        implicitHeight: 25
        implicitWidth: 29
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: text
        onClicked: appAction ? shellService.openApp(appAction) : bar.controlRequested()
        background: Rectangle {
            radius: 7
            color: item.down ? "#5897adc7" : item.selected || item.hovered ? "#3e98adc9" : "transparent"
            border.width: item.visualFocus ? 1 : 0
            border.color: "#badfff"
        }
        contentItem: Item {
            Image {
                anchors.centerIn: parent
                width: 15
                height: 15
                source: Glass.Tokens.icon(item.iconName, "light")
                fillMode: Image.PreserveAspectFit
            }
        }
        ToolTip.visible: hovered && !bar.controlVisible
        ToolTip.delay: 650
        ToolTip.text: text
    }

    Row {
        anchors.left: parent.left
        anchors.leftMargin: 15
        anchors.verticalCenter: parent.verticalCenter
        spacing: 5

        AbstractButton {
            id: mark
            implicitWidth: 23
            implicitHeight: 23
            focusPolicy: Qt.StrongFocus
            hoverEnabled: true
            Accessible.name: "neinOS applications"
            enabled: shellService.available.includes("launcher")
            onClicked: shellService.openApp("launcher")
            background: Rectangle {
                radius: 6
                color: mark.hovered ? "#70263752" : "#63303c50"
                border.width: mark.visualFocus ? 1 : 0
                border.color: "#badfff"
            }
            contentItem: Item {
                Image {
                    anchors.centerIn: parent
                    width: 15
                    height: 15
                    source: Glass.Tokens.icon("mark", "light")
                    fillMode: Image.PreserveAspectFit
                }
            }
        }
        MenuItem { text: "neinOS"; launchTarget: "launcher"; emphatic: true }
        MenuItem { text: "Workspaces"; launchTarget: "workspaces" }
        MenuItem { text: "Agents"; launchTarget: "agents" }
        MenuItem { text: "Files"; launchTarget: "files" }
        MenuItem { text: "Terminal"; launchTarget: "terminal" }
    }

    Row {
        anchors.right: parent.right
        anchors.rightMargin: 11
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3

        StatusButton { text: "Search and Intelligence"; iconName: "search"; appAction: "intelligence"
                       enabled: shellService.available.includes("intelligence") }
        StatusButton { text: "Connections"; iconName: "network" }
        StatusButton { text: "Sound"; iconName: shellService.audio.muted ? "mute" : "audio"; visible: shellService.audio.available === true }
        StatusButton { text: "Control Centre"; iconName: "appearance"; selected: bar.controlVisible }
        Label {
            height: 25
            leftPadding: 6
            rightPadding: 5
            verticalAlignment: Text.AlignVCenter
            color: "#f4f7fc"
            font.family: Glass.Tokens.fontFamily
            font.pixelSize: 12
            font.weight: Font.Medium
            text: Qt.formatDate(bar.clock, "ddd d MMM") + "   " + Qt.formatTime(bar.clock, "HH:mm")
        }
    }
}
