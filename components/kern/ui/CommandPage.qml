import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    spacing: 14
    Item {
        Layout.fillWidth: true
        Layout.preferredHeight: 59
        Entry {
            id: input
            objectName: "commandInput"
            Accessible.name: "Command or workspace request"
            anchors.fill: parent
            leftPadding: 64
            rightPadding: shortcut.width + 24
            placeholderText: "What would you like to do?"
            font.pixelSize: Math.min(23, Math.max(17, width / 24))
            onAccepted: if (text.trim()) kern.prepare(text); else files.forceActiveFocus()
            KeyNavigation.down: files
            Component.onCompleted: Qt.callLater(forceActiveFocus)
            background: Rectangle {
                radius: 19
                color: Optical.dark ? "#c9424346" : "#d9ffffff"
                border.color: Optical.rim
            }
        }
        Image { anchors.left: parent.left; anchors.leftMargin: 20; anchors.verticalCenter: parent.verticalCenter; width: 26; height: 26; source: Optical.icon("search") }
        Rectangle {
            id: shortcut
            anchors.right: parent.right
            anchors.rightMargin: 13
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width >= 420 ? hint.implicitWidth + 18 : 0
            visible: width > 0
            height: 30
            radius: 10
            color: Optical.dark ? "#56575a" : "#d9dade"
            Copy { id: hint; anchors.centerIn: parent; text: input.text.length ? "Enter ↵" : "Super Space"; font.pixelSize: 13; font.weight: Font.Medium }
        }
    }
    Rectangle {
        Layout.fillWidth: true
        Layout.fillHeight: true
        color: Optical.dark ? "#763b3c3e" : "#55ffffff"
        radius: 17
        ColumnLayout {
            anchors.fill: parent
            spacing: 0
            CommandRow {
                id: files
                objectName: "filesRoute"
                Layout.fillWidth: true; Layout.fillHeight: true
                heading: "Find a file"; detail: "Search your computer"; glyph: "files"; divide: true
                KeyNavigation.up: input; KeyNavigation.down: create
                onClicked: kern.files()
            }
            CommandRow {
                id: create
                objectName: "createRoute"
                Layout.fillWidth: true; Layout.fillHeight: true
                heading: "Create a workspace"; detail: "Generate interactive functionality"; glyph: "launcher"; divide: true
                KeyNavigation.up: files; KeyNavigation.down: manage
                onClicked: kern.prepare(input.text)
            }
            CommandRow {
                id: manage
                objectName: "manageRoute"
                Layout.fillWidth: true; Layout.fillHeight: true
                heading: "Manage objectives"; detail: "Open and combine saved workspaces"; glyph: "workflow"
                KeyNavigation.up: create
                onClicked: kern.go("objects")
            }
        }
    }
}
