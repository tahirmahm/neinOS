import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    spacing: 12
    Copy { text: "Create a workspace"; font.pixelSize: 24; font.weight: Font.DemiBold }
    ScrollView {
        Layout.fillWidth: true; Layout.fillHeight: true
        background: Rectangle { radius: 14; color: Optical.paper; border.color: request.activeFocus ? Optical.ink : Optical.divider }
        TextArea {
            id: request
            objectName: "workspaceRequest"
            Accessible.name: "Describe the workspace you want to generate"
            text: kern.request
            placeholderText: "Describe the inputs and results your workspace needs…"
            wrapMode: TextEdit.Wrap
            padding: 14
            color: Optical.ink
            placeholderTextColor: Optical.secondary
            readOnly: !!kern.working
            font.pixelSize: 17
            Component.onCompleted: { cursorPosition = length; Qt.callLater(forceActiveFocus) }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        CheckBox {
            id: collections
            objectName: "listInputs"
            text: "Use number lists"
            enabled: !kern.working
            palette.windowText: Optical.ink
        }
        Item { Layout.fillWidth: true }
        KButton {
            objectName: "generateButton"
            text: "Generate workspace"
            primary: true
            enabled: !kern.working && !!request.text.trim()
            onClicked: kern.generate(request.text, collections.checked)
        }
    }
    Shortcut {
        sequence: "Ctrl+Return"
        enabled: !kern.working && !!request.text.trim()
        onActivated: kern.generate(request.text, collections.checked)
    }
}
