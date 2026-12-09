import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: view
    property string importing: ""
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
        text: kern.models.runtime === false ? "The packaged llama.cpp runtime is unavailable." :
              kern.models.selected === "disabled" ? "Synthesis is disabled. Saved objectives run locally." :
              "Select a local model for new workspaces."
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
        }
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
