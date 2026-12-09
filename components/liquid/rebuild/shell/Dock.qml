import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import "../design" as Glass

Window {
    id: dock
    title: "neinOS dock"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    width: items.implicitWidth + 16
    height: 55

    Glass.OpticalSurface {
        anchors.fill: parent
        surfaceRole: "dock"
        radius: 26
        tint: optical ? "#9de2e9f4" : "#dfe7f3"
        rim: optical ? "#d2f9fbff" : "#f4f8fc"
    }

    component Divider: Item {
        width: 9
        height: 44
        Rectangle {
            anchors.centerIn: parent
            width: 1
            height: 26
            color: "#584e6178"
        }
    }

    component DockItem: Item {
        id: item
        property string action: ""
        property string glyph: ""
        property string label: ""
        property bool primary: false
        width: 44
        height: 49
        readonly property bool available: shellService.available.includes(action)
        readonly property bool running: shellService.running.includes(action)

        AbstractButton {
            id: tile
            anchors.top: parent.top
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            height: 44
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            enabled: item.available
            Accessible.name: item.label + (item.running ? ", running" : "")
            onClicked: shellService.openApp(item.action)
            background: Rectangle {
                anchors.fill: parent
                anchors.margins: 3
                radius: 13
                color: item.primary ? "#f6fcfdff"
                     : tile.down ? "#b0e1e9f4" : tile.hovered ? "#a9eff5fb" : "transparent"
                border.width: tile.visualFocus ? 2 : item.primary || tile.hovered ? 1 : 0
                border.color: tile.visualFocus ? "#325e90" : "#e4ffffff"
                Behavior on color { ColorAnimation { duration: Glass.Tokens.hoverDuration } }
            }
            contentItem: Item {
                Image {
                    anchors.centerIn: parent
                    width: item.primary ? 24 : 22
                    height: width
                    source: Glass.Tokens.icon(item.glyph, "dark")
                    opacity: tile.enabled ? 1 : 0.42
                    fillMode: Image.PreserveAspectFit
                }
            }
            ToolTip.visible: hovered && !down
            ToolTip.delay: 650
            ToolTip.text: item.available ? item.label : item.label + " unavailable"
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 1
            height: 3
            width: 3
            radius: 1.5
            color: "#34485d"
            visible: item.running
        }
    }

    Row {
        id: items
        anchors.centerIn: parent
        spacing: 1
        DockItem { action: "launcher"; glyph: "launcher"; label: "Applications" }
        Divider {}
        DockItem { action: "files"; glyph: "files"; label: "Files" }
        DockItem { action: "browser"; glyph: "browser"; label: "Browser" }
        DockItem { action: "terminal"; glyph: "terminal"; label: "Terminal" }
        DockItem { action: "intelligence"; glyph: "mark"; label: "Intelligence"; primary: true }
        DockItem { action: "workspaces"; glyph: "workspace"; label: "Workspaces" }
        DockItem { action: "settings"; glyph: "settings"; label: "Settings" }
        Divider {}
        DockItem { action: "trash"; glyph: "trash"; label: "Trash" }
    }
}
