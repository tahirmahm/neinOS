import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    property var record: kern.record
    property var edits: ({})
    property var invalid: ({})
    property bool inspecting: false
    readonly property bool draft: !!view.record.preview
    property bool editing: false
    property bool maintaining: false
    Component.onCompleted: {
        if (view.record.id && kern.mission.target === view.record.id) {
            view.inspecting = true
            view.maintaining = true
            Qt.callLater(() => { if (kern.page === "workspace") kern.maintain("status", {}) })
        }
    }
    readonly property bool dirty: Object.keys(edits).length > 0
    readonly property bool valid: Object.keys(invalid).length === 0
    readonly property bool compact: width < 555
    spacing: 10

    function edit(key, value, ok) {
        const updated = Object.assign({}, edits)
        const errors = Object.assign({}, invalid)
        if (ok) delete errors[key]
        else errors[key] = true
        if (ok && JSON.stringify(value) === JSON.stringify(record.values[key])) delete updated[key]
        else updated[key] = value
        invalid = errors
        edits = updated
    }
    Connections {
        target: kern
        function onRecordChanged() { view.edits = ({}); view.invalid = ({}) }
    }
    RowLayout {
        Layout.fillWidth: true
        ColumnLayout {
            Layout.fillWidth: true; spacing: 2
            Copy {
                Layout.fillWidth: true
                text: view.record.program.title
                font.pixelSize: 24; font.weight: Font.DemiBold
                maximumLineCount: 2; elide: Text.ElideRight
            }
            Copy { text: view.draft ? (view.record.preview === "extension" ? "Extension preview · unsaved" : "Generated draft · check the calculations") : "Revision " + view.record.revision; font.pixelSize: 13; color: Optical.secondary }
        }
        KButton {
            objectName: "inspectButton"
            text: view.inspecting ? "Workspace" : "Inspect"
            onClicked: view.inspecting = !view.inspecting
        }
        KButton {
            objectName: "applyButton"
            text: view.draft ? "Test inputs" : "Apply"; primary: !view.draft
            enabled: !kern.working && view.dirty && view.valid
            onClicked: kern.update(view.edits)
        }
        KButton {
            objectName: "saveButton"
            visible: view.draft
            text: view.record.preview === "extension" ? "Apply extension" : "Save"
            primary: true; enabled: !kern.working && !view.dirty
            onClicked: kern.save()
        }
    }
    ScrollView {
        id: scroller
        Layout.fillWidth: true; Layout.fillHeight: true
        clip: true
        contentWidth: availableWidth
        ColumnLayout {
            width: scroller.availableWidth
            spacing: 12
            Copy { Layout.fillWidth: true; color: Optical.secondary; text: view.record.prompt; maximumLineCount: 4; elide: Text.ElideRight }
            ColumnLayout {
                visible: view.inspecting
                Layout.fillWidth: true
                spacing: 8
                Copy { text: "Execution"; font.pixelSize: 18; font.weight: Font.DemiBold }
                Copy {
                    Layout.fillWidth: true
                    text: view.record.trace.recomputed.length + " recomputed  ·  " + view.record.trace.reused.length + " reused"
                    color: Optical.secondary
                }
                Repeater {
                    model: view.record.program.outputs
                    delegate: Copy {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.id + " = " + modelData.op + "(" + modelData.args.join(", ") + ")"
                        font.family: Qt.fontFamilies().includes("IBM Plex Mono") ? "IBM Plex Mono" : "monospace"
                    }
                }
                Copy { visible: view.record.provenance.sources.length > 0; text: "Source revisions"; font.weight: Font.DemiBold }
                Repeater {
                    model: view.record.provenance.sources
                    delegate: Copy {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.title + " · revision " + modelData.revision
                    }
                }
            }
            ColumnLayout {
                visible: view.inspecting && !view.draft
                Layout.fillWidth: true
                RowLayout {
                    KButton { text: "Extend…"; onClicked: view.editing = !view.editing }
                    KButton { text: "Versions"; enabled: !kern.working; onClicked: kern.history() }
                    KButton {
                        objectName: "maintenanceToggle"
                        text: "Maintain…"; enabled: !kern.working
                        onClicked: { view.maintaining = !view.maintaining; if (view.maintaining) kern.maintain("status", {}) }
                    }
                }
                Entry {
                    id: extension
                    objectName: "extensionRequest"
                    visible: view.editing; Layout.fillWidth: true; placeholderText: "Describe the capability to add…"
                    onAccepted: if (text.trim() && !kern.working) kern.extend(text)
                }
                KButton {
                    objectName: "previewExtension"
                    visible: view.editing; text: "Preview extension"; enabled: !!extension.text.trim() && !kern.working
                    onClicked: kern.extend(extension.text)
                }
                Repeater {
                    model: kern.versions
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        Copy { text: "Version " + modelData.version; Layout.fillWidth: true }
                        KButton {
                            text: "Restore"; enabled: !kern.working && modelData.version !== view.record.capability?.version
                            onClicked: { confirmRestore.version = modelData.version; confirmRestore.open() }
                        }
                    }
                }
                Repeater {
                    model: kern.receipts
                    delegate: Copy {
                        required property var modelData
                        Layout.fillWidth: true
                        text: "Revision " + modelData.revision + " · SHA-256 " + modelData.sha256
                        font.family: Optical.mono
                        font.pixelSize: 12
                        wrapMode: Text.WrapAnywhere
                    }
                }
                Loader {
                    visible: view.maintaining; active: view.maintaining; Layout.fillWidth: true
                    source: "MaintenancePane.qml"
                }
            }
            GridLayout {
                visible: !view.inspecting
                Layout.fillWidth: true
                columns: view.compact ? 1 : 2
                columnSpacing: 12; rowSpacing: 12
                Rectangle {
                    Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
                    Layout.preferredWidth: 300
                    implicitHeight: inputs.implicitHeight + 32
                    radius: 16; color: Optical.paper; border.color: Optical.divider
                    ColumnLayout {
                        id: inputs
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 16; spacing: 9
                        Copy { text: "Inputs"; font.weight: Font.DemiBold; font.pixelSize: 18 }
                        Repeater {
                            model: view.record.program.fields
                            delegate: ColumnLayout {
                                id: field
                                required property var modelData
                                Layout.fillWidth: true; spacing: 3
                                Copy { Layout.fillWidth: true; text: field.modelData.label; font.pixelSize: 14; font.weight: Font.Medium }
                                Loader {
                                    Layout.fillWidth: true
                                    sourceComponent: field.modelData.kind === "number_list" ? listField :
                                                     field.modelData.kind === "boolean" ? boolField : textField
                                }
                                Component {
                                    id: listField
                                    NumberSeries {
                                        objectName: "workspaceInput_" + field.modelData.id
                                        port: field.modelData.id
                                        label: field.modelData.label
                                        values: view.record.values[port]
                                        enabled: !kern.working
                                        onEdited: (numbers, valid) => view.edit(port, numbers, valid)
                                    }
                                }
                                Component {
                                    id: boolField
                                    Switch {
                                        objectName: "workspaceInput_" + field.modelData.id
                                        Accessible.name: field.modelData.label
                                        enabled: !kern.working
                                        checked: view.record.values[field.modelData.id]
                                        text: checked ? "On" : "Off"
                                        palette.windowText: Optical.ink
                                        onToggled: view.edit(field.modelData.id, checked, true)
                                    }
                                }
                                Component {
                                    id: textField
                                    Entry {
                                        objectName: "workspaceInput_" + field.modelData.id
                                        Accessible.name: field.modelData.label
                                        readOnly: !!kern.working
                                        text: String(view.record.values[field.modelData.id])
                                        inputMethodHints: field.modelData.kind === "number" ? Qt.ImhFormattedNumbersOnly : Qt.ImhNone
                                        onTextEdited: {
                                            const numeric = field.modelData.kind === "number"
                                            const typed = numeric ? Number(text) : text
                                            view.edit(field.modelData.id, typed, !numeric || (text.trim().length > 0 && isFinite(typed)))
                                        }
                                        onAccepted: if (view.dirty && view.valid && !kern.working) kern.update(view.edits)
                                    }
                                }
                            }
                        }
                    }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
                    Layout.preferredWidth: 300
                    implicitHeight: outputs.implicitHeight + 32
                    radius: 16; color: Optical.paper; border.color: Optical.divider
                    ColumnLayout {
                        id: outputs
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 16; spacing: 9
                        Copy { text: "Results"; font.weight: Font.DemiBold; font.pixelSize: 18 }
                        Repeater {
                            model: view.record.program.outputs
                            delegate: ColumnLayout {
                                id: output
                                required property var modelData
                                Layout.fillWidth: true; spacing: 3
                                Copy { Layout.fillWidth: true; text: output.modelData.label; color: Optical.secondary; font.pixelSize: 14 }
                                readonly property var resultValue: view.record.results[modelData.id]
                                readonly property bool series: resultValue !== null &&
                                    typeof resultValue === "object" && typeof resultValue.length === "number"
                                Loader {
                                    Layout.fillWidth: true
                                    active: output.series && output.resultValue.length > 0
                                    visible: active
                                    sourceComponent: SeriesChart {
                                        values: Array.from(output.resultValue)
                                        label: output.modelData.label
                                    }
                                }
                                Copy {
                                    objectName: "workspaceResult_" + output.modelData.id
                                    Layout.fillWidth: true
                                    text: output.series ? (output.resultValue.length ? Array.from(output.resultValue).join(", ") : "No values") : String(output.resultValue)
                                    font.pixelSize: 22; font.weight: Font.DemiBold
                                }
                                Copy {
                                    Layout.fillWidth: true; visible: view.draft
                                    text: output.modelData.op + "(" + output.modelData.args.join(", ") + ")"
                                    font.pixelSize: 12; color: Optical.secondary
                                }
                                Entry {
                                    id: expected
                                    objectName: "expected_" + output.modelData.id
                                    Layout.fillWidth: true; visible: view.draft
                                    placeholderText: "Expected result (optional)"
                                    Accessible.name: output.modelData.label + " expected result"
                                }
                                Copy {
                                    Layout.fillWidth: true; visible: view.draft && !!expected.text
                                    objectName: "comparison_" + output.modelData.id
                                    text: {
                                        const actual = view.record.results[output.modelData.id]
                                        const match = typeof actual === "number" ?
                                            !!expected.text.trim() && Number(expected.text) === actual : String(actual) === expected.text
                                        return match ? "Matches this example" : "Differs from expected result"
                                    }
                                    font.pixelSize: 13; font.weight: Font.DemiBold
                                }
                            }
                        }
                    }
                }
            }
            Copy {
                visible: !view.valid || view.dirty
                text: view.valid ? "Unapplied changes" : "Enter a finite number in each numeric field."
                color: Optical.secondary; font.pixelSize: 13
            }
            KButton {
                visible: !!kern.error
                text: "Reload saved revision"
                enabled: !kern.working
                onClicked: kern.open(view.record.id)
            }
        }
    }
    Dialog {
        id: confirmRestore
        property int version
        title: "Restore capability version " + version + "?"
        modal: true; anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Yes | Dialog.No
        onAccepted: kern.rollback(version)
    }
    Shortcut {
        sequence: "Ctrl+S"
        enabled: view.dirty && view.valid && !kern.working
        onActivated: kern.update(view.edits)
    }
}
