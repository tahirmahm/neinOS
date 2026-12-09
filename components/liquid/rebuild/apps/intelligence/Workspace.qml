import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import "../../design" as Glass
import "../common" as App

ApplicationWindow {
    id: window
    visible: true
    title: "Intelligence"
    color: "transparent"
    readonly property var nativeMaterial: typeof visualPreview === "undefined" ? null : visualPreview
    flags: Qt.Window | Qt.FramelessWindowHint
    readonly property bool paletteMode: intelligence.view === "command"
    readonly property string neinosSurfaceRole: paletteMode ? "panel" : "intelligence"
    readonly property int neinosRadius: visibility === Window.Maximized ? 0 : paletteMode ? 28 : 24
    property string query: ""
    property string objective: ""
    property string outputName: ""
    property bool showResults: false
    property int cursor: 0
    property bool launchingApp: false
    property string pendingObjective: ""
    property string previousAgent: ""
    property var agentObjectives: ({})
    readonly property var matches: intelligence.applications.filter(function(item) {
        return (item.name + " " + item.terms).toLowerCase().includes(window.query.trim().toLowerCase())
    }).slice(0, 4)
    readonly property var details: intelligence.detail || ({})
    readonly property var draft: details.draft || ({})
    readonly property var receipt: details.receipt || ({})
    readonly property var history: details.history || ({})
    readonly property bool hasReview: details.current === "awaiting_approval" && !!draft.proposal

    minimumWidth: paletteMode ? 390 : 586
    minimumHeight: paletteMode ? 190 : 355
    Binding on width {
        when: window.visibility === Window.Windowed
        restoreMode: Binding.RestoreNone
        value: Math.max(window.minimumWidth, Math.min(window.paletteMode ? 594 : 818, window.Screen.width - 80))
    }
    Binding on height {
        when: window.visibility === Window.Windowed
        restoreMode: Binding.RestoreNone
        value: Math.max(window.minimumHeight, Math.min(window.paletteMode ? 286 : 558, window.Screen.height - 98))
    }
    palette.window: Glass.Tokens.paper
    palette.base: Glass.Tokens.paper
    palette.button: Glass.Tokens.well
    palette.windowText: Glass.Tokens.ink
    palette.buttonText: Glass.Tokens.ink
    palette.text: Glass.Tokens.ink
    palette.highlight: Glass.Tokens.focus
    palette.highlightedText: "white"

    function updateStyle() {
        const scheme = intelligence.appearance.scheme || "system"
        Glass.Tokens.scheme = scheme === "system"
            ? (Qt.styleHints.colorScheme === Qt.ColorScheme.Dark ? "dark" : "light") : scheme
        Glass.Tokens.reducedMotion = !!intelligence.appearance.reducedMotion
        Glass.Tokens.profile = nativeMaterial ? nativeMaterial.profile : "solid"
    }
    function searchFiles() {
        if (!query.trim()) return
        showResults = true
        intelligence.search(query)
    }
    function openApp(app) {
        if (intelligence.commandBusy) return
        launchingApp = true
        intelligence.openApp(app)
    }
    function startReport() {
        previousAgent = intelligence.selected
        pendingObjective = objective
        intelligence.startAgent(objective, outputName)
    }
    function activateCommand() {
        if (!query.trim() || intelligence.commandBusy) return
        if (!showResults && matches.length) openApp(matches[cursor].id)
        else searchFiles()
    }
    function eventLabel(event) {
        if (event.event === "catalogued") return "Found " + event.count + " project documents"
        if (event.event === "read") return event.truncated ? "Read a document excerpt" : "Read a project document"
        if (event.event === "read_unavailable") return "A document could not be read"
        if (event.event === "drafted") return "Prepared a report from " + event.source_count + " sources"
        return "Rejected an unsupported proposal"
    }
    Component.onCompleted: updateStyle()
    onNativeMaterialChanged: updateStyle()
    Connections {
        target: window.nativeMaterial
        function onProfileChanged() { window.updateStyle() }
    }
    Connections {
        target: intelligence
        function onAppearanceChanged() { window.updateStyle() }
        function onChanged() {
            if (window.launchingApp && !intelligence.commandBusy) {
                window.launchingApp = false
                if (intelligence.notice === "Application launch requested.") window.close()
            }
            if (!window.pendingObjective) return
            if (intelligence.selected && intelligence.selected !== window.previousAgent) {
                const saved = Object.assign({}, window.agentObjectives)
                saved[intelligence.selected] = window.pendingObjective
                window.agentObjectives = saved
                window.pendingObjective = ""
                window.newReport = false
            } else if (intelligence.noticeKind === "error" && !intelligence.agentBusy) {
                window.pendingObjective = ""
            }
        }
    }
    Shortcut { sequence: "Ctrl+K"; onActivated: intelligence.show("command") }
    Shortcut {
        sequence: "Escape"
        onActivated: if (window.paletteMode) window.close(); else intelligence.show("command")
    }
    FolderDialog { id: projectPicker; title: "Choose project folder"; onAccepted: intelligence.chooseProject(selectedFolder) }
    FileDialog {
        id: weightsPicker
        title: "Import the verified Qwen model"
        nameFilters: ["GGUF models (*.gguf)"]
        onAccepted: intelligence.importModel(selectedFile)
    }

    component Headline: Label {
        color: Glass.Tokens.ink
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 23
        font.weight: Font.DemiBold
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component Subtle: Label {
        color: Glass.Tokens.muted
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 13
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component RailButton: Button {
        id: control
        property string glyph
        property bool selected: false
        text: ""
        implicitHeight: 34
        leftPadding: 8
        rightPadding: 8
        hoverEnabled: true
        Accessible.name: text
        background: Rectangle {
            radius: 8
            color: control.selected || control.hovered || control.down ? Glass.Tokens.well : "transparent"
            border.width: control.visualFocus ? 1.5 : control.selected ? 1 : 0
            border.color: control.visualFocus ? Glass.Tokens.focus : Glass.Tokens.rule
        }
        contentItem: RowLayout {
            opacity: control.enabled ? 1 : 0.52
            spacing: 7
            Image {
                visible: source.toString().length > 0
                Layout.preferredWidth: 15
                Layout.preferredHeight: 15
                source: Glass.Tokens.icon(control.glyph)
                fillMode: Image.PreserveAspectFit
            }
            Label {
                Layout.fillWidth: true
                text: control.text
                color: Glass.Tokens.ink
                font.family: Glass.Tokens.fontFamily
                font.pixelSize: 13
                font.weight: control.selected ? Font.DemiBold : Font.Normal
                textFormat: Text.PlainText
                elide: Text.ElideRight
            }
        }
    }

    App.ChromeFrame {
        anchors.fill: parent
        hostWindow: window
        title: window.title
        titleVisible: !window.paletteMode
        corner: window.neinosRadius
        surfaceRole: window.paletteMode ? "panel" : "chrome"
        Loader {
            anchors.fill: parent
            sourceComponent: window.paletteMode ? commandPane : workspacePane
        }
    }

    Component {
        id: commandPane
        Item {
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Item {
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 36
                        Image {
                            anchors.centerIn: parent
                            width: 27
                            height: 27
                            source: Glass.Tokens.icon("mark")
                            fillMode: Image.PreserveAspectFit
                        }
                    }
                    App.NativeTextField {
                        id: field
                        objectName: "intelligenceQuery"
                        Layout.fillWidth: true
                        implicitHeight: 40
                        font.pixelSize: 16
                        placeholderText: "Find apps or project files"
                        Accessible.name: "Find apps or project files"
                        text: window.query
                        Component.onCompleted: forceActiveFocus()
                        onTextEdited: {
                            window.query = text
                            window.cursor = 0
                            window.showResults = false
                        }
                        onAccepted: window.activateCommand()
                        Keys.onDownPressed: if (window.matches.length) window.cursor = (window.cursor + 1) % window.matches.length
                        Keys.onUpPressed: if (window.matches.length) window.cursor = (window.cursor + window.matches.length - 1) % window.matches.length
                    }
                    Glass.GlyphButton {
                        Layout.preferredWidth: 33
                        Layout.preferredHeight: 34
                        iconName: "close"
                        accessibleName: "Close Intelligence"
                        iconSize: 13
                        onClicked: window.close()
                    }
                }
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Glass.OpticalSurface { anchors.fill: parent; radius: 13; surfaceRole: "canvas" }
                    ListView {
                        anchors.fill: parent
                        anchors.margins: 5
                        clip: true
                        visible: !window.showResults
                        model: window.matches
                        spacing: 1
                        boundsBehavior: Flickable.StopAtBounds
                        delegate: RailButton {
                            required property var modelData
                            required property int index
                            width: ListView.view.width
                            text: modelData.name
                            glyph: modelData.icon
                            selected: window.cursor === index
                            onClicked: window.openApp(modelData.id)
                        }
                    }
                    Subtle {
                        anchors.centerIn: parent
                        width: Math.min(290, parent.width - 20)
                        horizontalAlignment: Text.AlignHCenter
                        visible: !window.showResults && window.matches.length === 0
                        text: "Search the authorized project or ask your model."
                    }
                    ListView {
                        anchors.fill: parent
                        anchors.margins: 9
                        clip: true
                        visible: window.showResults
                        model: intelligence.results
                        spacing: 8
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        delegate: ColumnLayout {
                            required property var modelData
                            width: ListView.view.width - 8
                            spacing: 2
                            RailButton {
                                Layout.fillWidth: true
                                visible: !!modelData.path
                                text: modelData.title
                                glyph: "document"
                                onClicked: intelligence.openSearchResult(modelData.path)
                            }
                            Subtle {
                                Layout.fillWidth: true
                                text: modelData.body || ""
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    RailButton {
                        text: "Search project"
                        glyph: "search"
                        enabled: window.query.trim().length > 0 && !intelligence.commandBusy
                        onClicked: window.searchFiles()
                    }
                    RailButton {
                        text: "Ask model"
                        glyph: "mark"
                        enabled: window.query.trim().length > 0 && !intelligence.commandBusy
                        onClicked: {
                            window.showResults = true
                            intelligence.ask(window.query)
                        }
                    }
                    Item { Layout.fillWidth: true }
                    RailButton {
                        text: "Agents"
                        glyph: "agents"
                        onClicked: intelligence.show("agents")
                    }
                    RailButton {
                        text: "Models"
                        glyph: "model"
                        onClicked: intelligence.show("models")
                    }
                }
                Subtle {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: intelligence.notice
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
            }
        }
    }

    Component {
        id: workspacePane
        Item {
            RowLayout {
                id: rail
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.topMargin: 3
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                spacing: 4
                RailButton { text: "Command"; glyph: "search"; onClicked: intelligence.show("command") }
                RailButton { text: "Agents"; glyph: "agents"; selected: intelligence.view === "agents"; onClicked: intelligence.show("agents") }
                RailButton { text: "Models"; glyph: "model"; selected: intelligence.view === "models"; onClicked: intelligence.show("models") }
                Item { Layout.fillWidth: true }
            }
            RowLayout {
                anchors.top: rail.bottom
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.margins: 9
                anchors.topMargin: 9
                spacing: 12
                ColumnLayout {
                    Layout.fillHeight: true
                    Layout.preferredWidth: 170
                    Layout.minimumWidth: 148
                    visible: intelligence.view === "agents"
                    spacing: 8
                    RailButton {
                        Layout.fillWidth: true
                        text: "New report"
                        glyph: "plus"
                        onClicked: window.newReport = true
                    }
                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 3
                        model: intelligence.jobs
                        boundsBehavior: Flickable.StopAtBounds
                        delegate: RailButton {
                            required property var modelData
                            width: ListView.view.width
                            text: modelData.name + (modelData.state ? " · " + modelData.state : "")
                            glyph: "document"
                            selected: modelData.key === intelligence.selected && !window.newReport
                            onClicked: {
                                window.newReport = false
                                intelligence.select(modelData.key)
                            }
                        }
                    }
                }
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Glass.OpticalSurface { anchors.fill: parent; radius: 18; surfaceRole: "canvas" }
                    Flickable {
                        id: workScroll
                        anchors.fill: parent
                        anchors.margins: 4
                        contentWidth: width
                        contentHeight: workContent.implicitHeight + 40
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        ColumnLayout {
                            id: workContent
                            x: 20
                            y: 17
                            width: workScroll.width - 40
                            spacing: 12
                            Loader {
                                Layout.fillWidth: true
                                sourceComponent: intelligence.view === "models" ? modelsPane
                                    : window.newReport || !window.details.current ? newReportPane : agentPane
                            }
                            Subtle {
                                Layout.fillWidth: true
                                text: intelligence.notice
                                visible: text.length > 0
                            }
                        }
                    }
                }
            }
        }
    }

    property bool newReport: false
    Component {
        id: newReportPane
        ColumnLayout {
            spacing: 13
            Headline { Layout.fillWidth: true; text: "New report" }
            Subtle {
                Layout.fillWidth: true
                text: intelligence.models.project
                    ? "Describe the report. You can review it before saving."
                    : "Choose a private project folder and a model to start a report."
            }
            TextArea {
                id: task
                objectName: "reportObjective"
                Layout.fillWidth: true
                Layout.preferredHeight: 102
                Accessible.name: "Report objective"
                font.family: Glass.Tokens.fontFamily
                font.pixelSize: 14
                color: Glass.Tokens.ink
                placeholderText: "Describe your report"
                placeholderTextColor: Glass.Tokens.muted
                padding: 11
                wrapMode: TextEdit.Wrap
                text: window.objective
                onTextChanged: window.objective = text
                background: Rectangle {
                    radius: 10
                    color: Glass.Tokens.well
                    border.color: task.activeFocus ? Glass.Tokens.focus : Glass.Tokens.rule
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                App.NativeTextField {
                    objectName: "reportName"
                    Layout.fillWidth: true
                    placeholderText: "Report filename"
                    Accessible.name: "Report filename"
                    text: window.outputName
                    onTextEdited: window.outputName = text
                }
                Glass.ActionButton {
                    objectName: "startReport"
                    text: "Start report"
                    iconName: "play"
                    primary: true
                    loading: intelligence.agentBusy
                    enabled: !intelligence.agentBusy && window.objective.trim().length > 0 && window.outputName.trim().length > 0
                    onClicked: window.startReport()
                }
            }
            RailButton {
                visible: !intelligence.models.project || intelligence.models.mode !== "local"
                text: "Model and project access"
                glyph: "model"
                onClicked: intelligence.show("models")
            }
        }
    }
    Component {
        id: agentPane
        ColumnLayout {
            spacing: 11
            Headline { Layout.fillWidth: true; text: window.details.name || "Report" }
            Subtle {
                Layout.fillWidth: true
                text: window.details.state || ""
                font.weight: Font.DemiBold
            }
            Subtle {
                Layout.fillWidth: true
                visible: text.length > 0
                text: window.agentObjectives[intelligence.selected] || ""
            }
            Subtle {
                Layout.fillWidth: true
                visible: text.length > 0
                text: window.details.reason || (window.hasReview ? "Review the report and its sources. Approval creates one file in your project." : "")
            }
            Subtle {
                Layout.fillWidth: true
                visible: !!window.draft.sources && window.draft.sources.length > 0
                text: "Sources   " + (window.draft.sources || []).map(function(source) { return source.path }).join("  ·  ")
            }
            TextArea {
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                visible: window.hasReview
                objectName: "draftPreview"
                readOnly: true
                selectByMouse: true
                text: window.draft.text || ""
                textFormat: TextEdit.PlainText
                color: Glass.Tokens.ink
                font.family: Glass.Tokens.fontFamily
                font.pixelSize: 14
                padding: 12
                wrapMode: TextEdit.Wrap
                background: Rectangle {
                    radius: 11
                    color: Glass.Tokens.well
                    border.color: Glass.Tokens.rule
                }
            }
            Subtle {
                Layout.fillWidth: true
                visible: text.length > 0
                text: (window.history.events || []).map(window.eventLabel).join("\n")
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Glass.ActionButton {
                    visible: window.details.current === "running" || window.hasReview
                    enabled: !intelligence.agentBusy
                    text: "Cancel"
                    iconName: "stop"
                    onClicked: intelligence.cancelAgent()
                }
                Glass.ActionButton {
                    visible: window.hasReview
                    enabled: !intelligence.agentBusy
                    objectName: "approveReport"
                    text: "Approve and save"
                    iconName: "check"
                    attention: true
                    onClicked: intelligence.approveAgent()
                }
                Glass.ActionButton {
                    visible: !!window.receipt.path && !!intelligence.models.project
                    text: "Open report"
                    iconName: "document"
                    onClicked: intelligence.openReport()
                }
            }
        }
    }

    Component {
        id: modelsPane
        ColumnLayout {
            spacing: 12
            Headline { Layout.fillWidth: true; text: "Models and project access" }
            App.QuietRow {
                Layout.fillWidth: true
                label: "Local model"
                detail: intelligence.models.provider || (intelligence.models.installed ? "Verified model installed" : "Choose a model to use Intelligence")
                Glass.ActionButton {
                    text: "Import"
                    iconName: "files"
                    visible: !!intelligence.models.runtime && !intelligence.models.installed
                    enabled: !intelligence.installing
                    onClicked: weightsPicker.open()
                }
                Glass.ActionButton {
                    text: "Download"
                    iconName: "download"
                    visible: !!intelligence.models.runtime && !intelligence.models.installed
                    enabled: !intelligence.installing
                    onClicked: intelligence.downloadModel()
                }
                Glass.ActionButton {
                    text: "Enable"
                    visible: !!intelligence.models.installed && intelligence.models.mode !== "local"
                    enabled: !intelligence.modelBusy
                    onClicked: intelligence.activateModel()
                }
                Glass.ActionButton {
                    text: "Disable"
                    visible: intelligence.models.mode === "local"
                    enabled: !intelligence.modelBusy
                    onClicked: intelligence.disableModel()
                }
                Glass.GlyphButton {
                    visible: !!intelligence.models.installed && intelligence.models.mode !== "local"
                    enabled: !intelligence.modelBusy
                    iconName: "trash"
                    accessibleName: "Remove local model"
                    iconSize: 17
                    onClicked: intelligence.removeModel()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                visible: intelligence.installing
                ProgressBar {
                    Layout.fillWidth: true
                    from: 0
                    to: 100
                    value: intelligence.progress
                    Accessible.name: "Model installation progress"
                }
                Glass.ActionButton { text: "Cancel installation"; onClicked: intelligence.stopInstallation() }
            }
            App.QuietRow {
                Layout.fillWidth: true
                label: "Authorized project"
                detail: intelligence.models.project || "Choose a private folder for this workspace."
                Glass.ActionButton {
                    text: "Choose folder"
                    enabled: !intelligence.modelBusy
                    onClicked: projectPicker.open()
                }
                Glass.GlyphButton {
                    visible: !!intelligence.models.project
                    enabled: !intelligence.modelBusy
                    iconName: "close"
                    accessibleName: "Remove project access"
                    iconSize: 13
                    onClicked: intelligence.revokeProject()
                }
            }
            Glass.ActionButton {
                visible: !intelligence.models.project
                text: "Create private project"
                iconName: "plus"
                enabled: !intelligence.modelBusy
                onClicked: intelligence.createProject()
            }
            RowLayout {
                Layout.fillWidth: true
                App.NativeTextField {
                    id: aliasField
                    Layout.fillWidth: true
                    placeholderText: "Existing local model alias"
                    Accessible.name: "Existing local model alias"
                }
                Glass.ActionButton {
                    enabled: !intelligence.modelBusy && aliasField.text.trim().length > 0
                    text: "Test"
                    onClicked: intelligence.testModel(aliasField.text)
                }
                Glass.ActionButton {
                    enabled: !intelligence.modelBusy && aliasField.text.trim().length > 0
                    text: "Connect"
                    onClicked: intelligence.connectModel(aliasField.text)
                }
            }
        }
    }
}
