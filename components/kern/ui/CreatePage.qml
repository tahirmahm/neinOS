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
    KButton {
        objectName: "generateButton"
        Layout.alignment: Qt.AlignRight
        text: "Generate workspace"
        primary: true
        enabled: !kern.working && !!request.text.trim()
        onClicked: kern.generate(request.text)
    }
    Shortcut {
        sequence: "Ctrl+Return"
        enabled: !kern.working && !!request.text.trim()
        onActivated: kern.generate(request.text)
    }
}
