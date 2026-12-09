import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window
import "../design" as Liquid

ApplicationWindow {
    id: window
    objectName: "pluginManager"
    visible: true
    title: qsTr("Plugins")
    width: Math.min(780, Screen.desktopAvailableWidth - 64)
    height: Math.min(620, Screen.desktopAvailableHeight - 80)
    minimumWidth: 588
    minimumHeight: 420
    color: Liquid.Tokens.background

    readonly property var view: plugins.view
    readonly property var plugin: view.plugin
    readonly property string currentId: plugin.id || ""
    readonly property string state: plugin.state || ""
    readonly property bool canChange: view.online && !view.busy
    onCurrentIdChanged: {
        input.clear()
        if (detailScroll.contentItem) detailScroll.contentItem.contentY = 0
    }

    function reveal(item) {
        const scroll = detailScroll.contentItem
        if (!scroll || !item.visible) return
        const top = item.mapToItem(scroll.contentItem, 0, 0).y
        const bottom = top + item.height - scroll.height + 8
        if (top < scroll.contentY || bottom > scroll.contentY)
            scroll.contentY = Math.max(0, Math.min(top, bottom))
    }

    Binding { target: Liquid.Tokens; property: "scheme"; value: plugins.appearance.scheme || "system" }
    Binding { target: Liquid.Tokens; property: "reducedMotion"; value: plugins.appearance.reducedMotion === true }

    component Copy: Label {
        Layout.fillWidth: true
        font.family: Liquid.Tokens.fontFamily
        font.pixelSize: Liquid.Tokens.bodySize
        color: Liquid.Tokens.text
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    component Section: Copy {
        font.pixelSize: Liquid.Tokens.headingSize
        font.weight: Font.DemiBold
        Accessible.role: Accessible.Heading
    }

    component Detail: Copy {
        font.pixelSize: Liquid.Tokens.secondarySize
        color: Liquid.Tokens.secondary
    }

    component PluginEntry: ItemDelegate {
        id: entry
        property string description
        Layout.fillWidth: true
        implicitHeight: 60
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        leftPadding: 10
        rightPadding: 10
        Accessible.role: Accessible.ListItem
        Accessible.name: text
        Accessible.description: description
        background: Rectangle {
            radius: 11
            color: entry.down ? Liquid.Tokens.pressed : entry.hovered || entry.highlighted
                ? Liquid.Tokens.hover : "transparent"
            border.width: entry.visualFocus ? 2 : 0
            border.color: Liquid.Tokens.focus
            Behavior on color { ColorAnimation { duration: Liquid.Tokens.hoverDuration } }
        }
        contentItem: ColumnLayout {
            spacing: 4
            Label {
                Layout.fillWidth: true
                text: entry.text
                textFormat: Text.PlainText
                elide: Text.ElideRight
                color: Liquid.Tokens.text
                font.family: Liquid.Tokens.fontFamily
                font.pixelSize: 14
                font.weight: entry.highlighted ? Font.DemiBold : Font.Medium
            }
            Label {
                Layout.fillWidth: true
                text: entry.description
                textFormat: Text.PlainText
                elide: Text.ElideRight
                color: Liquid.Tokens.secondary
                font.family: Liquid.Tokens.fontFamily
                font.pixelSize: Liquid.Tokens.secondarySize
            }
        }
    }

    FileDialog {
        id: fileChooser
        objectName: "fileChooser"
        title: qsTr("Open a plugin manifest")
        fileMode: FileDialog.OpenFile
        nameFilters: [qsTr("JSON manifests (*.json)")]
        onAccepted: plugins.reviewFile(selectedFile)
    }

    Popup {
        id: confirmation
        property string action: ""
        anchors.centerIn: Overlay.overlay
        width: Math.min(416, window.width - 48)
        height: confirmationContent.implicitHeight + topPadding + bottomPadding
        modal: true
        focus: true
        padding: 24
        closePolicy: Popup.CloseOnEscape
        onOpened: dismissal.forceActiveFocus()
        background: Liquid.ContinuousSurface {
            radius: Liquid.Tokens.panelRadius
            fillColor: Liquid.Tokens.surface
            rimColor: Liquid.Tokens.divider
        }
        contentItem: ColumnLayout {
            id: confirmationContent
            spacing: 14
            Section {
                text: confirmation.action === "revoke" ? qsTr("Revoke plugin permission?") : qsTr("Remove this plugin?")
            }
            Copy {
                text: confirmation.action === "revoke"
                    ? qsTr("This prevents %1 from running. To use it again, remove it and review a new installation.").arg(window.plugin.title || "")
                    : qsTr("This removes %1 and its activation from your catalog.").arg(window.plugin.title || "")
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                Liquid.ActionButton {
                    id: dismissal
                    text: qsTr("Cancel")
                    onClicked: confirmation.close()
                }
                Liquid.ActionButton {
                    objectName: "confirmButton"
                    text: confirmation.action === "revoke" ? qsTr("Revoke permission") : qsTr("Remove plugin")
                    approval: true
                    onClicked: {
                        confirmation.close()
                        plugins.lifecycle(confirmation.action)
                    }
                }
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 24; Layout.rightMargin: 20
            Layout.topMargin: 16; Layout.bottomMargin: 16
            spacing: 12
            Image {
                Layout.preferredWidth: 24; Layout.preferredHeight: 24
                source: Liquid.Tokens.icon("plugins")
                fillMode: Image.PreserveAspectFit
            }
            Section {
                text: qsTr("Plugins")
                font.pixelSize: Liquid.Tokens.titleSize
            }
            Liquid.ActionButton {
                objectName: "importButton"
                text: qsTr("Import manifest…")
                available: !window.view.busy
                onClicked: fileChooser.open()
            }
            Liquid.IconButton {
                objectName: "refreshButton"
                text: qsTr("Refresh catalog")
                iconName: "refresh"
                available: !window.view.busy
                onClicked: plugins.refresh()
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Liquid.Tokens.divider }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 8; Layout.rightMargin: 20
            spacing: 12

            ScrollView {
                Layout.fillHeight: true
                Layout.preferredWidth: 194
                Layout.topMargin: 10
                Layout.bottomMargin: 10
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    width: parent ? parent.width : 194
                    spacing: 4
                    Detail {
                        Layout.leftMargin: 12; Layout.topMargin: 8
                        text: qsTr("Installed")
                        font.weight: Font.DemiBold
                    }
                    Detail {
                        Layout.leftMargin: 12; Layout.rightMargin: 8
                        Layout.topMargin: 5; Layout.bottomMargin: 8
                        visible: plugins.items.length === 0
                        text: window.view.online ? qsTr("No installed plugins") : qsTr("Catalog unavailable")
                    }
                    Repeater {
                        model: plugins.items
                        delegate: PluginEntry {
                            required property var modelData
                            objectName: "catalogEntry"
                            text: modelData.title
                            description: modelData.stateLabel
                            highlighted: window.currentId === modelData.id && window.state !== "preview"
                            enabled: !window.view.busy
                            onClicked: plugins.select(modelData.id)
                        }
                    }
                    Detail {
                        Layout.leftMargin: 12; Layout.topMargin: 12
                        visible: window.view.exampleAvailable
                        text: qsTr("Available locally")
                        font.weight: Font.DemiBold
                    }
                    PluginEntry {
                        objectName: "exampleButton"
                        visible: window.view.exampleAvailable
                        text: qsTr("Normalize whitespace")
                        description: qsTr("From neinOS")
                        enabled: !window.view.busy
                        highlighted: window.state === "preview" && window.currentId === "org.neinos.normalize-whitespace"
                        onClicked: plugins.reviewExample()
                    }
                }
            }
            Rectangle { Layout.fillHeight: true; width: 1; color: Liquid.Tokens.divider }

            ScrollView {
                id: detailScroll
                objectName: "pluginDetailScroll"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.topMargin: 16
                Layout.bottomMargin: 14
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                ColumnLayout {
                    width: detailScroll.availableWidth
                    spacing: 14
                    Section {
                        Layout.leftMargin: 10; Layout.rightMargin: 8
                        text: window.plugin.title || qsTr("Document tools")
                        font.pixelSize: 22
                    }
                    Copy {
                        Layout.leftMargin: 10; Layout.rightMargin: 8
                        color: Liquid.Tokens.secondary
                        text: window.plugin.purpose || qsTr("Choose a local tool or import a Fabric manifest to review its access.")
                    }
                    Detail {
                        Layout.leftMargin: 10; Layout.rightMargin: 8
                        visible: window.currentId !== ""
                        text: qsTr("%1 · Version %2").arg(window.plugin.stateLabel || "").arg(window.plugin.version || "")
                    }
                    Liquid.Panel {
                        visible: window.currentId !== ""
                        Layout.fillWidth: true
                        Layout.leftMargin: 8; Layout.rightMargin: 8
                        Layout.preferredHeight: 28 + access.implicitHeight
                        radius: Liquid.Tokens.windowRadius
                        padding: 14
                        ColumnLayout {
                            id: access
                            anchors.fill: parent
                            spacing: 6
                            Section { text: qsTr("Access") }
                            Copy { text: qsTr("This tool processes only the text you enter. It runs when you choose Run.") }
                            Detail {
                                text: window.plugin.publisher
                                    ? qsTr("Declared publisher · %1").arg(window.plugin.publisher) : qsTr("Publisher unspecified")
                            }
                            Detail {
                                visible: window.state === "preview"
                                text: qsTr("Declared source · %1").arg(window.plugin.source || "")
                            }
                            Detail {
                                visible: window.state === "preview"
                                text: qsTr("Input limit %1 bytes  ·  Output limit %2 bytes")
                                    .arg(window.plugin.inputLimit || 0).arg(window.plugin.outputLimit || 0)
                            }
                        }
                    }
                    Detail {
                        Layout.leftMargin: 10; Layout.rightMargin: 8
                        visible: window.view.duplicate || window.state === "revoked"
                        text: window.view.duplicate ? qsTr("This declaration matches an installed plugin identifier.")
                            : qsTr("Permission is revoked. Using this plugin again requires a new installation and approval.")
                    }
                    Flow {
                        Layout.fillWidth: true
                        Layout.leftMargin: 10; Layout.rightMargin: 8
                        Layout.preferredHeight: childrenRect.height
                        spacing: 8
                        Liquid.ActionButton {
                            id: installAction
                            objectName: "installButton"
                            onActiveFocusChanged: if (activeFocus) window.reveal(installAction)
                            visible: window.state === "preview"
                            text: qsTr("Install plugin")
                            primary: true
                            available: window.canChange && !window.view.duplicate
                            onClicked: plugins.install()
                        }
                        Liquid.ActionButton {
                            id: activateAction
                            objectName: "activateButton"
                            onActiveFocusChanged: if (activeFocus) window.reveal(activateAction)
                            visible: window.state === "inactive"
                            text: qsTr("Allow and activate")
                            approval: true
                            available: window.canChange
                            onClicked: plugins.lifecycle("activate")
                        }
                        Liquid.ActionButton {
                            id: suspendAction
                            objectName: "suspendButton"
                            onActiveFocusChanged: if (activeFocus) window.reveal(suspendAction)
                            visible: window.state === "active"
                            text: qsTr("Suspend")
                            available: window.canChange
                            onClicked: plugins.lifecycle("suspend")
                        }
                        Liquid.ActionButton {
                            id: revokeAction
                            objectName: "revokeButton"
                            onActiveFocusChanged: if (activeFocus) window.reveal(revokeAction)
                            visible: window.state === "active" || window.state === "inactive"
                            text: qsTr("Revoke permission")
                            available: window.canChange
                            onClicked: {
                                confirmation.action = "revoke"
                                confirmation.open()
                            }
                        }
                        Liquid.ActionButton {
                            id: removeAction
                            objectName: "removeButton"
                            onActiveFocusChanged: if (activeFocus) window.reveal(removeAction)
                            visible: window.state !== "" && window.state !== "preview"
                            text: qsTr("Remove")
                            available: window.canChange
                            onClicked: {
                                confirmation.action = "remove"
                                confirmation.open()
                            }
                        }
                    }
                    ColumnLayout {
                        visible: window.state === "active"
                        Layout.fillWidth: true
                        Layout.leftMargin: 10; Layout.rightMargin: 8
                        spacing: 8
                        Section { text: qsTr("Run tool") }
                        ScrollView {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 98
                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            TextArea {
                                id: input
                                objectName: "inputText"
                                placeholderText: qsTr("Enter or paste text")
                                Accessible.name: qsTr("Text to process")
                                selectByMouse: true
                                activeFocusOnTab: true
                                onActiveFocusChanged: if (activeFocus) window.reveal(input)
                                wrapMode: TextEdit.Wrap
                                textFormat: TextEdit.PlainText
                                color: Liquid.Tokens.text
                                selectedTextColor: Liquid.Tokens.surface
                                selectionColor: Liquid.Tokens.focus
                                placeholderTextColor: Liquid.Tokens.secondary
                                font.family: Liquid.Tokens.fontFamily
                                font.pixelSize: Liquid.Tokens.bodySize
                                padding: 12
                                background: Rectangle {
                                    radius: 11
                                    color: Liquid.Tokens.surface
                                    border.width: input.activeFocus ? 2 : 1
                                    border.color: input.activeFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
                                }
                            }
                        }
                        Liquid.ActionButton {
                            id: runAction
                            objectName: "runButton"
                            onActiveFocusChanged: if (activeFocus) window.reveal(runAction)
                            text: qsTr("Run")
                            primary: true
                            available: window.canChange && input.length > 0
                            onClicked: plugins.invoke(input.text)
                        }
                        ColumnLayout {
                            id: result
                            visible: window.view.output.ready === true
                            Layout.fillWidth: true
                            spacing: 8
                            onVisibleChanged: if (visible) Qt.callLater(function() { window.reveal(result) })
                            Section { text: qsTr("Result") }
                            Copy {
                                objectName: "runResult"
                                text: window.view.output.text || qsTr("Empty result")
                            }
                            Liquid.ActionButton {
                                id: copyAction
                                objectName: "copyButton"
                                text: qsTr("Copy result")
                                visible: Boolean(window.view.output.text)
                                onActiveFocusChanged: if (activeFocus) window.reveal(copyAction)
                                onClicked: plugins.copyOutput()
                            }
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: Liquid.Tokens.divider; visible: status.visible }
        Liquid.StatusLine {
            id: status
            objectName: "catalogStatus"
            Layout.fillWidth: true
            Layout.leftMargin: 24; Layout.rightMargin: 24
            Layout.topMargin: 10; Layout.bottomMargin: 10
            visible: text.length > 0
            text: window.view.notice
            kind: window.view.kind
        }
    }
}
