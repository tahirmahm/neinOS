import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: win

    property string section: "apps"
    property bool hasResults: controller.rows.length > 0
    property color ink: "#101114"
    property color quiet: "#4b5260"
    property color line: "#230e1828"
    property var commands: [
        { key: "apps", name: "Applications" },
        { key: "files", name: "Files" },
        { key: "ask", name: "Ask" },
        { key: "agents", name: "Agents" }
    ]

    width: 640
    height: win.hasResults ? 410 : section === "agents" ? 280 : 214
    minimumWidth: 490
    minimumHeight: 214
    flags: Qt.Dialog | Qt.FramelessWindowHint
    visible: true
    title: "neinOS Command Palette"
    color: "transparent"
    font.family: "Inter"

    Shortcut {
        sequence: "Escape"
        onActivated: win.close()
    }

    Shortcut {
        sequence: "Ctrl+Return"
        enabled: !controller.busy && win.section === "agents"
        onActivated: controller.submit("agents", workflow.text)
    }

    background: Rectangle {
        color: controller.rendering === "Solid" ? "#f5f5f5" :
            controller.rendering === "Frost" ? "#f0f3f5f8" : "#dfedf1f7"
        border.width: 1
        border.color: "#d8ffffff"
        radius: 25

        Rectangle {
            visible: controller.rendering === "Liquid"
            anchors.fill: parent
            anchors.margins: 2
            color: "transparent"
            radius: 23
            border.width: 1
            border.color: "#45ffffff"
        }
    }

    component Tab: Button {
        id: tab
        required property string command
        Layout.fillWidth: true
        Layout.preferredHeight: 42
        implicitWidth: 102
        hoverEnabled: true

        Accessible.role: Accessible.PageTab
        Accessible.name: text
        Accessible.selected: win.section === command
        background: Rectangle {
            radius: 11
            color: win.section === tab.command ? "#f9fafb" :
                tab.hovered ? "#80ffffff" : "transparent"
            border.width: win.section === tab.command || tab.visualFocus ? 1 : 0
            border.color: tab.visualFocus ? "#526985" : line
        }
        contentItem: Row {
            spacing: 7

            Image {
                width: 17
                height: 17
                anchors.verticalCenter: parent.verticalCenter
                source: "assets/" + tab.command + ".svg"
                sourceSize.width: 36
                sourceSize.height: 36
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: tab.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
                font.family: win.font.family
                color: ink
                textFormat: Text.PlainText
            }
        }

        onClicked: {
            if (win.section !== command)
                prompt.clear()
            win.section = command
            controller.clear()
            if (command === "agents")
                workflow.forceActiveFocus()
            else if (command === "apps")
                apps.forceActiveFocus()
            else
                prompt.forceActiveFocus()
        }
    }

    component CommandButton: Button {
        id: control
        property bool attention: false
        Layout.preferredHeight: 38
        leftPadding: 15
        rightPadding: 15
        hoverEnabled: true
        background: Rectangle {
            radius: 10
            opacity: control.enabled ? 1 : 0.55
            color: control.attention ? "#ffcc04" : control.hovered ? "#ffffff" : "#d9ffffff"
            border.width: 1
            border.color: control.visualFocus ? "#526985" : line
        }
        contentItem: Text {
            text: control.text
            color: ink
            font.family: win.font.family
            font.pixelSize: 13
            font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }
    }

    component Choice: ComboBox {
        id: choice
        Layout.preferredHeight: 38
        leftPadding: 11
        rightPadding: 33
        hoverEnabled: true

        indicator: Image {
            x: choice.width - width - 11
            y: (choice.height - height) / 2
            width: 15
            height: 15
            source: "assets/chevron.svg"
        }

        background: Rectangle {
            color: choice.hovered ? "#faffffff" : "#b3ffffff"
            radius: 10
            border.width: 1
            border.color: choice.visualFocus ? "#526985" : line
        }

        contentItem: Text {
            text: choice.displayText
            color: ink
            font.pixelSize: 13
            font.family: win.font.family
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
    }

    component Input: TextField {
        color: ink
        font.pixelSize: 14
        padding: 11
        selectByMouse: true
        placeholderTextColor: quiet
        background: Rectangle {
            color: "#b3ffffff"
            radius: 10
            border.width: 1
            border.color: parent.activeFocus ? "#526985" : line
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Image {
                source: "assets/neinos.svg"
                sourceSize.width: 78
                sourceSize.height: 62
                Layout.preferredWidth: 39
                Layout.preferredHeight: 32
                fillMode: Image.PreserveAspectFit
            }

            Label {
                text: "neinOS"
                font.pixelSize: 21
                font.weight: Font.DemiBold
                color: ink
            }

            Item { Layout.fillWidth: true }

            Choice {
                Accessible.name: "Rendering mode"
                Layout.preferredWidth: 94
                model: ["Liquid", "Frost", "Solid"]
                currentIndex: model.indexOf(controller.rendering)
                onActivated: controller.setRendering(currentText)
            }

            CommandButton {
                text: "×"
                Accessible.name: "Close palette"
                Layout.preferredWidth: 38
                onClicked: win.close()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 5

            Repeater {
                model: win.commands
                delegate: Tab {
                    required property var modelData
                    objectName: "tab-" + modelData.key
                    command: modelData.key
                    text: modelData.name
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1
            color: line
        }

        RowLayout {
            Layout.fillWidth: true
            visible: win.section === "apps"
            spacing: 8

            Choice {
                id: apps
                Accessible.name: "Application to launch"
                Layout.fillWidth: true
                model: [
                    { name: "File Manager", app: "files" },
                    { name: "Terminal", app: "terminal" }
                ]
                textRole: "name"
                valueRole: "app"
            }

            CommandButton {
                text: "Open"
                enabled: !controller.busy
                onClicked: controller.submit("apps", apps.currentValue)
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: win.section === "files" || win.section === "ask"
            spacing: 8

            Input {
                id: prompt
                objectName: "prompt"
                Accessible.name: placeholderText
                Layout.fillWidth: true
                placeholderText: win.section === "files" ? "Search indexed files" : "Ask the configured model"
                maximumLength: 4000
                onAccepted: controller.submit(win.section, text)
            }

            CommandButton {
                objectName: "send-prompt"
                text: win.section === "files" ? "Search" : "Send"
                enabled: !controller.busy && prompt.text.trim().length > 0
                onClicked: controller.submit(win.section, prompt.text)
            }
        }

        GridLayout {
            visible: win.section === "agents"
            Layout.fillWidth: true
            columns: 4
            rowSpacing: 8
            columnSpacing: 8

            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 62
                Layout.columnSpan: 3

                TextArea {
                    id: workflow
                    objectName: "workflow-input"
                    Accessible.name: placeholderText
                    placeholderText: "One indexed-file query per workflow step"
                    placeholderTextColor: quiet
                    color: ink
                    padding: 10
                    font.pixelSize: 14
                    wrapMode: TextEdit.Wrap
                    background: Rectangle {
                        color: "#b3ffffff"
                        radius: 10
                        border.width: 1
                        border.color: workflow.activeFocus ? "#526985" : line
                    }
                }
            }

            CommandButton {
                objectName: "run-workflow"
                text: "Run workflow"
                enabled: !controller.busy && workflow.text.trim().length > 0
                onClicked: controller.submit("agents", workflow.text)
            }

            Input {
                id: job
                Layout.fillWidth: true
                Accessible.name: "Task ID"
                placeholderText: "Task ID"
                text: controller.job
                maximumLength: 20
                onAccepted: controller.submit("status", text)
            }

            CommandButton {
                objectName: "check-status"
                text: "Check status"
                enabled: !controller.busy && job.text.trim().length > 0
                onClicked: controller.submit("status", job.text)
            }

            CommandButton {
                objectName: "replay"
                text: "Replay"
                enabled: !controller.busy && job.text.trim().length > 0
                onClicked: controller.submit("replay", job.text)
            }

            CommandButton {
                text: "Cancel task"
                attention: true
                enabled: !controller.busy && job.text.trim().length > 0
                onClicked: controller.submit("cancel", job.text)
            }
        }

        Label {
            visible: controller.status.length > 0
            Layout.fillWidth: true
            color: quiet
            text: controller.status
            textFormat: Text.PlainText
            font.pixelSize: 13
            wrapMode: Text.Wrap
        }

        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: win.hasResults
            clip: true
            spacing: 7
            model: controller.rows
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                id: item
                required property var modelData
                radius: 10
                width: ListView.view.width
                height: itemContent.implicitHeight + 20
                color: "#d4ffffff"

                ColumnLayout {
                    id: itemContent
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    spacing: 3

                    TextEdit {
                        visible: text.length > 0
                        Layout.fillWidth: true
                        text: item.modelData.title
                        font.weight: Font.DemiBold
                        color: ink
                        textFormat: TextEdit.PlainText
                        wrapMode: TextEdit.WrapAnywhere
                        readOnly: true
                        selectByMouse: true
                        font.family: win.font.family
                        font.pixelSize: 13
                    }

                    TextEdit {
                        visible: text.length > 0
                        Layout.fillWidth: true
                        text: item.modelData.detail
                        color: quiet
                        textFormat: TextEdit.PlainText
                        wrapMode: TextEdit.Wrap
                        readOnly: true
                        selectByMouse: true
                        font.family: win.font.family
                        font.pixelSize: 13
                    }
                }
            }
        }

        Item {
            visible: !win.hasResults
            Layout.fillHeight: true
        }
    }
}
