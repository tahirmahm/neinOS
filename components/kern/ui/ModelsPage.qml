import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: view
    property string importing: ""
    readonly property var remote: kern.models.remote || ({})
    property bool editingRemote: false
    spacing: 10
    FileDialog {
        id: picker
        title: "Import verified GGUF model"
        nameFilters: ["GGUF files (*.gguf)"]
        onAccepted: kern.modelAction("install", view.importing, selectedFile)
    }
    RowLayout {
        Layout.fillWidth: true
        Copy { Layout.fillWidth: true; text: "Synthesis models"; font.pixelSize: 24; font.weight: Font.DemiBold }
        KButton {
            text: "Disable synthesis"
            visible: !!kern.models.selected && kern.models.selected !== "disabled"
            enabled: !kern.working
            onClicked: kern.modelAction("disable", "", "")
        }
    }
    Copy {
        Layout.fillWidth: true
        color: Optical.secondary
        text: kern.models.selected === "remote" ? "Selected remote model · " + (view.remote.model || "Profile unavailable") :
              kern.models.runtime === false ? "The packaged llama.cpp runtime is unavailable." :
              kern.models.selected === "disabled" ? "Synthesis is disabled. Saved objectives run locally." :
              "Choose a provider for new workspaces and extensions."
    }
    ScrollView {
        id: scroll
        Layout.fillWidth: true; Layout.fillHeight: true
        contentWidth: availableWidth; clip: true
        ColumnLayout {
            width: scroll.availableWidth
            spacing: 10
            Repeater {
                model: kern.models.models || []
                delegate: Rectangle {
                    id: card
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: body.implicitHeight + 28
                    radius: 14; color: Optical.paper; border.color: Optical.divider
                    ColumnLayout {
                        id: body
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 14; spacing: 6
                        Copy { text: card.modelData.name; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Copy {
                            Layout.fillWidth: true
                            color: Optical.secondary; font.pixelSize: 14
                            text: (card.modelData.bytes / 1073741824).toFixed(2) + " GiB  ·  " +
                                  (card.modelData.selected ? "Selected" : card.modelData.bundled ? "Preinstalled" : card.modelData.installed ? "Installed" : "Available")
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 6
                            KButton {
                                visible: !card.modelData.installed
                                text: "Download"; enabled: !kern.working
                                onClicked: kern.modelAction("install", card.modelData.id, "")
                            }
                            KButton {
                                visible: !card.modelData.installed
                                text: "Import…"; enabled: !kern.working
                                onClicked: { view.importing = card.modelData.id; picker.open() }
                            }
                            KButton {
                                visible: card.modelData.installed && !card.modelData.selected
                                text: "Use model"; primary: true; enabled: !kern.working
                                onClicked: kern.modelAction("select", card.modelData.id, "")
                            }
                            KButton {
                                visible: card.modelData.installed && !card.modelData.bundled && !card.modelData.selected
                                text: "Remove"; enabled: !kern.working
                                onClicked: removal.ask(card.modelData.id, card.modelData.name)
                            }
                        }
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Copy { text: "Remote provider"; font.pixelSize: 18; font.weight: Font.DemiBold }
                Copy {
                    Layout.fillWidth: true
                    color: Optical.secondary
                    text: "Remote generation sends your request to this HTTPS endpoint. Extending a workspace also sends its field and result names, labels and types."
                }
                Copy {
                    Layout.fillWidth: true
                    visible: !!view.remote.endpoint || !!view.remote.error
                    text: view.remote.error || ((view.remote.model || "") + " · " + (view.remote.endpoint || ""))
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    KButton {
                        objectName: "configureRemoteButton"
                        text: view.remote.endpoint ? "Edit provider" : "Configure provider"
                        enabled: !kern.working
                        onClicked: {
                            endpoint.text = view.remote.endpoint || ""
                            remoteModel.text = view.remote.model || ""
                            bearer.clear()
                            view.editingRemote = !view.editingRemote
                        }
                    }
                    KButton {
                        text: "Use remote provider"
                        objectName: "selectRemoteButton"
                        visible: !!view.remote.endpoint && kern.models.selected !== "remote" && !view.editingRemote
                        enabled: !kern.working
                        onClicked: kern.modelAction("select", "remote", "")
                    }
                    KButton {
                        text: "Forget provider"
                        visible: !!view.remote.endpoint || !!view.remote.error
                        enabled: !kern.working
                        onClicked: forget.open()
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: view.editingRemote
                    Copy { text: "HTTPS chat completions endpoint" }
                    Entry { id: endpoint; objectName: "remoteEndpoint"; Layout.fillWidth: true; placeholderText: "https://host.example/v1/chat/completions" }
                    Copy { text: "Model name" }
                    Entry { id: remoteModel; objectName: "remoteModelName"; Layout.fillWidth: true; placeholderText: "Model served by the endpoint" }
                    Copy { text: "Bearer token (optional)" }
                    Entry {
                        id: bearer; objectName: "remoteToken"; Layout.fillWidth: true
                        echoMode: TextInput.Password
                        inputMethodHints: Qt.ImhHiddenText | Qt.ImhNoPredictiveText
                        placeholderText: "Enter a token, or leave empty for no authorization header"
                    }
                    Copy {
                        Layout.fillWidth: true
                        color: Optical.secondary
                        text: "The server must support llama.cpp grammar constraints. Saving replaces the stored credentials. Select Use remote provider to activate it."
                    }
                    KButton {
                        objectName: "saveRemoteButton"; text: "Save provider"
                        enabled: !kern.working && !!endpoint.text.trim() && !!remoteModel.text.trim()
                        onClicked: {
                            kern.configureRemote(endpoint.text, remoteModel.text, bearer.text)
                            bearer.clear()
                            view.editingRemote = false
                        }
                    }
                }
            }
        }
    }
    Dialog {
        id: forget
        title: "Forget remote provider and credentials?"
        modal: true
        anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Yes | Dialog.No
        onAccepted: kern.modelAction("forgetRemote", "", "")
    }
    Dialog {
        id: removal
        property string targetId
        function ask(id, name) { targetId = id; title = "Remove " + name + "?"; open() }
        modal: true
        anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Yes | Dialog.No
        onAccepted: kern.modelAction("remove", targetId, "")
    }
}
