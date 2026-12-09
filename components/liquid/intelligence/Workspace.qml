import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import "../design" as Liquid

ApplicationWindow {
    id: window
    visible: true
    width: Math.min(intelligence.initialView === "command" ? 680 : 800, Screen.desktopAvailableWidth - 32)
    // Wayland may report the whole output as available. Reserve space for the
    // desktop's bars and server-side decoration at fractional output scales.
    height: Math.min(intelligence.initialView === "command" ? 440 : 600,
                     Math.max(minimumHeight, Math.floor(Screen.height * 0.74)))
    minimumWidth: 480
    minimumHeight: 360
    color: Liquid.Tokens.background
    title: "Intelligence"
    font.family: Liquid.Tokens.fontFamily
    font.pixelSize: Liquid.Tokens.bodySize
    palette.window: Liquid.Tokens.background
    palette.base: Liquid.Tokens.surface
    palette.windowText: Liquid.Tokens.text
    palette.text: Liquid.Tokens.text
    palette.button: Liquid.Tokens.surface
    palette.buttonText: Liquid.Tokens.text
    palette.light: Liquid.Tokens.surface
    palette.mid: Liquid.Tokens.divider
    palette.dark: Liquid.Tokens.secondary
    palette.highlight: Liquid.Tokens.focus
    palette.highlightedText: Liquid.Tokens.surface

    onClosing: function(event) {
        if (intelligence.installing) {
            intelligence.stopInstallation()
            event.accepted = false
        }
    }

    Binding { target: Liquid.Tokens; property: "scheme"; value: intelligence.appearance.scheme || "system" }
    Binding { target: Liquid.Tokens; property: "reducedMotion"; value: intelligence.appearance.reducedMotion === true }
    Component.onCompleted: if (intelligence.view === "command") searchField.forceActiveFocus()

    component Headline: Label {
        color: Liquid.Tokens.text
        font.family: Liquid.Tokens.fontFamily
        font.pixelSize: Liquid.Tokens.headingSize
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Copy: Label {
        color: Liquid.Tokens.secondary
        font.family: Liquid.Tokens.fontFamily
        font.pixelSize: Liquid.Tokens.secondarySize
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Entry: TextField {
        color: Liquid.Tokens.text
        placeholderTextColor: Liquid.Tokens.secondary
        padding: 12
        implicitHeight: 44
        font.pixelSize: Liquid.Tokens.bodySize
        selectByMouse: true
        background: Rectangle {
            radius: 11
            color: Liquid.Tokens.surface
            border.color: parent.activeFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
            border.width: parent.activeFocus ? 2 : 1
        }
    }
    component Outline: Rectangle {
        radius: 14
        color: Liquid.Tokens.surface
        border.color: Liquid.Tokens.divider
    }

    Shortcut { sequence: "Esc"; enabled: intelligence.view === "command"; onActivated: window.close() }
    FolderDialog {
        id: projectPicker
        title: "Authorize a private project folder"
        onAccepted: intelligence.chooseProject(selectedFolder)
    }
    FileDialog {
        id: modelPicker
        title: "Import the supported Qwen model"
        nameFilters: ["GGUF models (*.gguf)"]
        onAccepted: intelligence.importModel(selectedFile)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Image {
                source: Liquid.Tokens.icon("mark")
                Layout.preferredHeight: 24
                Layout.preferredWidth: 24
                fillMode: Image.PreserveAspectFit
            }
            Headline { text: "Intelligence"; Layout.fillWidth: true; elide: Text.ElideRight; wrapMode: Text.NoWrap }
            Repeater {
                model: [
                    { label: "Command", value: "command", icon: "search" },
                    { label: "Agents", value: "agents", icon: "agents" },
                    { label: "Models", value: "models", icon: "model" }
                ]
                delegate: Liquid.ActionButton {
                    required property var modelData
                    text: modelData.label
                    iconName: window.width > 590 ? modelData.icon : ""
                    primary: intelligence.view === modelData.value
                    onClicked: {
                        intelligence.show(modelData.value)
                        if (modelData.value === "command") searchField.forceActiveFocus()
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Liquid.Tokens.divider }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: intelligence.view === "agents" ? 1 : intelligence.view === "models" ? 2 : 0

            ColumnLayout {
                spacing: 12
                Entry {
                    id: searchField
                    objectName: "commandInput"
                    Layout.fillWidth: true
                    placeholderText: "Find an app, search files or ask…"
                    Accessible.name: "Find an app, search files or ask"
                    maximumLength: 1024
                    onAccepted: {
                        if (window.matches.length === 1) intelligence.openApp(window.matches[0].id)
                        else intelligence.search(text)
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Liquid.ActionButton {
                        text: "Search project"; iconName: "files"
                        available: searchField.text.trim().length > 0 && !intelligence.commandBusy
                        onClicked: intelligence.search(searchField.text)
                    }
                    Liquid.ActionButton {
                        text: "Ask model"; iconName: "intelligence"
                        available: searchField.text.trim().length > 0 && !intelligence.commandBusy
                        onClicked: intelligence.ask(searchField.text)
                    }
                    Liquid.ActionButton {
                        text: "New agent"; iconName: "agents"
                        onClicked: intelligence.show("agents")
                    }
                    Item { Layout.fillWidth: true }
                }
                ScrollView {
                    id: commandScroll
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: availableWidth
                    clip: true
                    ColumnLayout {
                        width: commandScroll.availableWidth
                        spacing: 6
                        Repeater {
                            model: window.matches
                            delegate: Liquid.ActionButton {
                                required property var modelData
                                Layout.fillWidth: true
                                text: modelData.name
                                iconName: modelData.icon
                                available: !intelligence.commandBusy
                                onClicked: intelligence.openApp(modelData.id)
                            }
                        }
                        Repeater {
                            model: intelligence.results
                            delegate: ColumnLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 4
                                Headline { Layout.fillWidth: true; text: modelData.title }
                                Copy {
                                    Layout.fillWidth: true; text: modelData.body || ""
                                    font.pixelSize: Liquid.Tokens.bodySize
                                }
                                Liquid.ActionButton {
                                    visible: !!modelData.path
                                    text: "Open file"; iconName: "arrow-right"
                                    onClicked: intelligence.openSearchResult(modelData.path)
                                }
                            }
                        }
                    }
                }
            }

            ScrollView {
                id: agentScroll
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: agentScroll.availableWidth
                    spacing: 13
                    Headline { text: "New agent"; Layout.fillWidth: true }
                    Copy { Layout.fillWidth: true; text: "Read authorized project files and prepare a report for your review." }
                    TextArea {
                        id: objective
                        objectName: "agentObjective"
                        Layout.fillWidth: true
                        Layout.preferredHeight: 85
                        color: Liquid.Tokens.text
                        placeholderText: "What should the agent prepare?"
                        placeholderTextColor: Liquid.Tokens.secondary
                        Accessible.name: "Agent objective"
                        padding: 12
                        wrapMode: TextArea.Wrap
                        selectByMouse: true
                        background: Outline {
                            border.color: objective.activeFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Entry {
                            id: reportName
                            objectName: "reportName"
                            Layout.fillWidth: true
                            text: "Project report.txt"
                            maximumLength: 120
                            placeholderText: "New report file name"
                            Accessible.name: "New report file name"
                        }
                        Liquid.ActionButton {
                            objectName: "startAgent"
                            text: "Start agent"; iconName: "play"; primary: true
                            busy: intelligence.agentBusy && !intelligence.detail.current
                            available: objective.text.trim().length > 0 && reportName.text.trim().length > 0 && !intelligence.agentBusy
                            onClicked: intelligence.startAgent(objective.text, reportName.text)
                        }
                    }
                    RowLayout {
                        visible: !intelligence.models.project || intelligence.models.mode !== "local"
                        Layout.fillWidth: true
                        Copy {
                            text: "Choose a private project and a working local model."
                            Layout.fillWidth: true
                        }
                        Liquid.ActionButton { text: "Open Models"; iconName: "model"; onClicked: intelligence.show("models") }
                    }
                    Headline { visible: intelligence.jobs.length > 0; text: "Recent agents"; Layout.fillWidth: true }
                    Repeater {
                        model: intelligence.jobs
                        delegate: Liquid.ActionButton {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.name + "  ·  " + modelData.state
                            iconName: "document"
                            primary: intelligence.selected === modelData.key
                            onClicked: intelligence.select(modelData.key)
                        }
                    }
                    ColumnLayout {
                        id: review
                        objectName: "agentDetail"
                        visible: !!intelligence.detail.current
                        Layout.fillWidth: true
                        spacing: 9
                        property var details: intelligence.detail
                        property var draft: details.draft || ({})
                        property var history: details.history || ({})
                        property var receipt: details.receipt || ({})
                        Headline { Layout.fillWidth: true; text: review.details.state || "" }
                        Copy {
                            Layout.fillWidth: true
                            visible: !!review.details.reason || review.details.current === "running"
                            text: review.details.reason || "Working within the authorized project."
                        }
                        Copy {
                            Layout.fillWidth: true
                            visible: !!review.history.model_calls
                            text: "Model calls: " + review.history.model_calls
                        }
                        Copy {
                            Layout.fillWidth: true
                            visible: !!review.history.events && review.history.events.length > 0
                            text: (review.history.events || []).map(function(event) {
                                if (event.event === "catalogued") return "Found " + event.count + " project documents"
                                if (event.event === "read") return event.truncated ? "Read a document excerpt" : "Read a project document"
                                if (event.event === "read_unavailable") return "A document could not be read"
                                if (event.event === "drafted") return "Prepared a report from " + event.source_count + " sources"
                                return "Rejected an unsupported proposal"
                            }).join("\n")
                        }
                        Headline {
                            Layout.fillWidth: true; visible: !!review.draft.path
                            text: "Create " + (review.draft.path || "")
                        }
                        Copy {
                            Layout.fillWidth: true; visible: !!review.draft.text
                            text: "Review the exact content below. Approval creates one new file in the project folder."
                        }
                        Copy {
                            Layout.fillWidth: true; visible: !!review.draft.sources && review.draft.sources.length > 0
                            text: "Sources\n" + (review.draft.sources || []).map(function(source) { return source.path }).join("\n")
                        }
                        TextArea {
                            id: draftPreview
                            objectName: "draftPreview"
                            Layout.fillWidth: true
                            visible: !!review.draft.text
                            text: review.draft.text || ""
                            readOnly: true
                            selectByMouse: true
                            textFormat: TextEdit.PlainText
                            color: Liquid.Tokens.text
                            wrapMode: TextArea.Wrap
                            padding: 12
                            background: Outline { }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Liquid.ActionButton {
                                text: "Cancel agent"; iconName: "stop"
                                visible: review.details.current === "running" || review.details.current === "awaiting_approval"
                                available: !intelligence.agentBusy
                                onClicked: intelligence.cancelAgent()
                            }
                            Liquid.ActionButton {
                                objectName: "approveAgent"
                                text: "Approve and save"; iconName: "check"; approval: true
                                visible: !!review.draft.proposal
                                available: !intelligence.agentBusy
                                onClicked: intelligence.approveAgent()
                            }
                            Liquid.ActionButton {
                                visible: !!review.receipt.path && !!intelligence.models.project
                                text: "Open saved report"; iconName: "document"
                                onClicked: intelligence.openReport()
                            }
                            Item { Layout.fillWidth: true }
                        }
                    }
                }
            }

            ScrollView {
                id: modelsScroll
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: modelsScroll.availableWidth
                    spacing: 12
                    Headline { Layout.fillWidth: true; text: "Local model" }
                    Copy {
                        Layout.fillWidth: true
                        text: "Qwen 2.5 0.5B Instruct · 469 MiB download · Apache 2.0. CPU only. Allow about 1 GiB of memory while it runs."
                    }
                    Copy {
                        Layout.fillWidth: true
                        text: !intelligence.models.runtime ? "This installation lacks the packaged local inference runtime. You can connect an existing local server below."
                            : intelligence.models.installed ? "The verified model is installed and starts on demand when enabled."
                            : "Download the pinned model once or import the original GGUF file. Ordinary computing works without a model."
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Liquid.ActionButton {
                            text: "Download verified model"; iconName: "download"; primary: true
                            visible: !!intelligence.models.runtime && !intelligence.models.installed
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.downloadModel()
                        }
                        Liquid.ActionButton {
                            objectName: "importModel"
                            text: "Import GGUF"; iconName: "files"
                            visible: !!intelligence.models.runtime && !intelligence.models.installed
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: modelPicker.open()
                        }
                        Liquid.ActionButton {
                            objectName: "activateModel"
                            text: "Start local model"; iconName: "play"; primary: true
                            visible: !!intelligence.models.runtime && !!intelligence.models.installed
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.activateModel()
                        }
                        Liquid.ActionButton {
                            text: "Remove model"; iconName: "trash"
                            visible: !!intelligence.models.installed
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: removeDialog.open()
                        }
                        Liquid.ActionButton {
                            text: "Disable inference"; iconName: "stop"
                            visible: intelligence.models.mode === "local"
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.disableModel()
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        visible: intelligence.installing
                        ProgressBar {
                            Layout.fillWidth: true
                            from: 0; to: 100; value: intelligence.progress
                            indeterminate: intelligence.progress === 0
                            Accessible.name: "Model installation progress"
                        }
                        Liquid.ActionButton { text: "Cancel"; onClicked: intelligence.stopInstallation() }
                    }
                    Copy {
                        Layout.fillWidth: true
                        visible: intelligence.models.mode === "local"
                        text: "Model selected: " + (intelligence.models.provider || "")
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Liquid.Tokens.divider }
                    Headline { Layout.fillWidth: true; text: "Project access" }
                    Copy {
                        Layout.fillWidth: true
                        text: intelligence.models.project || "Choose a private folder for text search and agent reports. Other folders stay outside this scope."
                    }
                    Flow {
                        Layout.fillWidth: true; spacing: 8
                        Liquid.ActionButton {
                            text: "Choose folder"; iconName: "files"
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: projectPicker.open()
                        }
                        Liquid.ActionButton {
                            objectName: "createProject"
                            text: "Create private folder"; iconName: "plus"
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.createProject()
                        }
                        Liquid.ActionButton {
                            text: "Remove access"; iconName: "lock"
                            visible: !!intelligence.models.project
                            available: !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.revokeProject()
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Liquid.Tokens.divider }
                    Headline { Layout.fillWidth: true; text: "Existing local server" }
                    Copy { Layout.fillWidth: true; text: "Connect an OpenAI-compatible provider listening on this computer at 127.0.0.1:11434." }
                    RowLayout {
                        Layout.fillWidth: true
                        Entry {
                            id: modelAlias
                            Layout.fillWidth: true
                            placeholderText: "Model name"
                            Accessible.name: "Existing server model name"
                            maximumLength: 128
                        }
                        Liquid.ActionButton {
                            text: "Test"; iconName: "network"
                            available: modelAlias.text.trim().length > 0 && !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.testModel(modelAlias.text)
                        }
                        Liquid.ActionButton {
                            text: "Connect"; iconName: "check"
                            available: modelAlias.text.trim().length > 0 && !intelligence.modelBusy && !intelligence.installing
                            onClicked: intelligence.connectModel(modelAlias.text)
                        }
                    }
                }
            }
        }

        Liquid.StatusLine {
            Layout.fillWidth: true
            visible: text.length > 0
            text: intelligence.notice
            kind: intelligence.noticeKind
        }
    }

    readonly property var matches: {
        const query = searchField.text.trim().toLowerCase()
        return intelligence.applications.filter(function(app) {
            return !query || (app.name + " " + app.terms).toLowerCase().includes(query)
        })
    }

    Dialog {
        id: removeDialog
        title: "Remove the installed model?"
        modal: true
        standardButtons: Dialog.Yes | Dialog.No
        x: (window.width - width) / 2
        y: (window.height - height) / 2
        onAccepted: intelligence.removeModel()
        Copy { width: 250; text: "The downloaded model file will be removed. You can install it again later." }
    }
}
