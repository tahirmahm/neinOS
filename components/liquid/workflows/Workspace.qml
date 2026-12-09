import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "../design" as Liquid

ApplicationWindow {
    id: window
    visible: true
    width: Math.min(1040, Screen.desktopAvailableWidth - 36)
    height: Math.min(720, Screen.desktopAvailableHeight - 36)
    minimumWidth: 700
    minimumHeight: 450
    title: "neinOS Workflows"
    color: Liquid.Tokens.background
    font.family: Liquid.Tokens.fontFamily
    palette.window: Liquid.Tokens.background
    palette.windowText: Liquid.Tokens.text
    palette.text: Liquid.Tokens.text
    palette.base: Liquid.Tokens.surface
    palette.highlight: Liquid.Tokens.focus

    property string section: controller.startMode
    property var view: controller.view
    property var selected: view.workflows.find(item => item.id === view.activeWorkflow) || null
    property var project: view.projects.find(item => item.id === view.activeProject) || null
    property string workflowPage: "details"
    property string selectedWorkflowId: view.activeWorkflow || ""
    property bool newProject: false
    property string editId: ""
    property string recipe: "offline"
    property var edits: [{kind: "search", query: "", limit: 12}]

    function applyPreferences() {
        Liquid.Tokens.scheme = controller.preferences.scheme
        Liquid.Tokens.reducedMotion = controller.preferences.reducedMotion
    }

    Component.onCompleted: applyPreferences()
    onSelectedWorkflowIdChanged: replacement.clear()
    Connections { target: controller; function onPreferencesChanged() { applyPreferences() } }

    function setSection(value) {
        section = value
        controller.chooseTab(value)
    }

    function editWorkflow(item) {
        setSection("workflows")
        workflowPage = "edit"
        editId = item ? item.id : ""
        workflowName.text = item ? item.name : ""
        recipe = item ? item.kind : "offline"
        edits = item && item.steps ? item.steps.map(step => Object.assign({}, step)) : [{kind: "search", query: "", limit: 12}]
        objective.text = item && item.objective ? item.objective : ""
        reportOutput.text = item && item.output ? item.output : ""
        workflowName.forceActiveFocus()
    }

    function updateStep(index, values) {
        const changed = editedSteps()
        changed[index] = Object.assign({}, changed[index], values)
        edits = changed
    }

    function moveStep(index, offset) {
        const changed = editedSteps()
        const item = changed.splice(index, 1)[0]
        changed.splice(index + offset, 0, item)
        edits = changed
    }

    function editedSteps() {
        return edits.map((step, index) => {
            const editor = stepEditors.itemAt(index)
            return step.kind === "search" && editor ? Object.assign({}, step, {query: editor.query}) : step
        })
    }

    component Headline: Label {
        color: Liquid.Tokens.text
        font.pixelSize: Liquid.Tokens.titleSize
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Subhead: Label {
        color: Liquid.Tokens.text
        font.pixelSize: Liquid.Tokens.headingSize
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Copy: Label {
        color: Liquid.Tokens.secondary
        font.pixelSize: Liquid.Tokens.bodySize
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Entry: TextField {
        id: field
        property string label: placeholderText
        color: Liquid.Tokens.text
        placeholderTextColor: Liquid.Tokens.secondary
        selectByMouse: true
        font.pixelSize: Liquid.Tokens.bodySize
        implicitHeight: Liquid.Tokens.controlHeight
        leftPadding: 12
        rightPadding: 12
        Accessible.name: label
        background: Rectangle {
            radius: 11
            color: Liquid.Tokens.surface
            border.width: field.activeFocus ? 2 : 1
            border.color: field.activeFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
        }
    }
    component Picker: ComboBox {
        id: picker
        font.family: Liquid.Tokens.fontFamily
        font.pixelSize: 14
        leftPadding: 12
        implicitHeight: Liquid.Tokens.controlHeight
        contentItem: Label {
            leftPadding: 0
            rightPadding: picker.indicator.width + picker.spacing
            text: picker.displayText
            textFormat: Text.PlainText
            font: picker.font
            color: Liquid.Tokens.text
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }
        indicator: Image {
            width: 16
            height: width
            x: picker.width - width - 12
            y: (picker.height - height) / 2
            source: Liquid.Tokens.icon("chevron")
        }
        background: Rectangle {
            radius: 11
            color: picker.hovered ? Liquid.Tokens.hover : Liquid.Tokens.surface
            border.width: picker.visualFocus ? 2 : 1
            border.color: picker.visualFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
        }
    }
    component Choice: ItemDelegate {
        id: item
        property string caption: ""
        property string glyph: "document"
        property bool selected: false
        implicitHeight: 44
        hoverEnabled: true
        Accessible.name: text
        Accessible.selected: selected
        background: Rectangle {
            radius: 10
            color: item.selected ? Liquid.Tokens.pressed : item.hovered ? Liquid.Tokens.hover : "transparent"
            border.width: item.visualFocus ? 2 : 0
            border.color: Liquid.Tokens.focus
        }
        contentItem: RowLayout {
            spacing: 9
            Image {
                source: Liquid.Tokens.icon(item.glyph)
                Layout.preferredWidth: 17
                Layout.preferredHeight: 17
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Label {
                    Layout.fillWidth: true
                    text: item.text
                    textFormat: Text.PlainText
                    color: Liquid.Tokens.text
                    font.pixelSize: 14
                    font.weight: item.selected ? Font.DemiBold : Font.Normal
                    elide: Text.ElideRight
                }
                Label {
                    Layout.fillWidth: true
                    visible: item.caption !== ""
                    text: item.caption
                    textFormat: Text.PlainText
                    color: Liquid.Tokens.secondary
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
            }
        }
    }
    component Draft: ColumnLayout {
        id: draftPanel
        property var draft: ({})
        spacing: 10
        visible: draft.path !== undefined
        Subhead { Layout.fillWidth: true; text: "Review before saving" }
        Copy {
            Layout.fillWidth: true
            text: draftPanel.draft.path ? "Create “" + draftPanel.draft.path + "” in the authorized project folder." : ""
        }
        Copy {
            Layout.fillWidth: true
            visible: !!draftPanel.draft.sources && draftPanel.draft.sources.length > 0
            text: visible ? "Sources used · " + draftPanel.draft.sources.join(", ") : ""
        }
        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: 162
            clip: true
            TextArea {
                text: draftPanel.draft.body || ""
                textFormat: TextEdit.PlainText
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
                font.pixelSize: Liquid.Tokens.bodySize
                Accessible.name: "Content to save"
                color: Liquid.Tokens.text
                background: Rectangle { radius: 11; color: Liquid.Tokens.background }
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16

        ColumnLayout {
            Layout.preferredWidth: window.width < 840 ? 188 : 226
            Layout.maximumWidth: Layout.preferredWidth
            Layout.fillWidth: false
            Layout.fillHeight: true
            spacing: 8

            RowLayout {
                Layout.leftMargin: 8
                Layout.bottomMargin: 8
                spacing: 10
                Image {
                    Layout.preferredWidth: 24
                    Layout.preferredHeight: 24
                    source: Liquid.Tokens.icon("mark")
                    fillMode: Image.PreserveAspectFit
                }
                Subhead { text: "Workflows" }
            }
            Choice {
                Layout.fillWidth: true
                text: "Saved workflows"
                objectName: "saved-workflows-tab"
                glyph: "workflow"
                selected: section === "workflows"
                enabled: !view.busy
                onClicked: setSection("workflows")
            }
            Choice {
                Layout.fillWidth: true
                text: "Live Projects"
                objectName: "live-projects-tab"
                glyph: "workspace"
                selected: section === "live-projects"
                enabled: !view.busy
                onClicked: setSection("live-projects")
            }
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Liquid.Tokens.divider }
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 2
                model: window.section === "workflows" ? view.workflows : view.projects
                ScrollBar.vertical: ScrollBar { }
                delegate: Choice {
                    required property var modelData
                    objectName: "library-row-" + modelData.id
                    width: ListView.view.width - 4
                    text: modelData.name
                    selected: window.section === "workflows" ? modelData.id === view.activeWorkflow : modelData.id === view.activeProject
                    glyph: window.section === "workflows" ? "workflow" : "document"
                    enabled: !view.busy
                    onClicked: {
                        if (window.section === "workflows") {
                            controller.selectWorkflow(modelData.id)
                            workflowPage = "details"
                        } else {
                            newProject = false
                            projectOutput.text = ""
                            controller.selectProject(modelData.id)
                        }
                    }
                }
            }
            Liquid.ActionButton {
                Layout.fillWidth: true
                text: section === "workflows" ? "New workflow" : "New Live Project"
                iconName: "plus"
                objectName: "new-library-item"
                available: view.available && !view.busy
                onClicked: {
                    if (section === "workflows") {
                        editWorkflow(null)
                    } else {
                        controller.selectProject("")
                        projectName.text = ""
                        brief.text = ""
                        amounts.text = ""
                        newProject = true
                        projectName.forceActiveFocus()
                    }
                }
            }
        }

        Liquid.Panel {
            Layout.fillWidth: true
            Layout.fillHeight: true
            padding: 18
            radius: Liquid.Tokens.windowRadius
            ColumnLayout {
                anchors.fill: parent
                spacing: 8
                ScrollView {
                    id: host
                    objectName: "workspace-scroll"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentWidth: availableWidth
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded; active: true }
                    ColumnLayout {
                        width: host.availableWidth
                        spacing: 14

                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: section === "workflows" && workflowPage === "edit"
                            spacing: 12
                            Headline { Layout.fillWidth: true; text: editId ? "Edit workflow" : "New workflow" }
                            Entry { id: workflowName; objectName: "workflow-name"; Layout.fillWidth: true; placeholderText: "Workflow name" }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                Liquid.ActionButton { text: "Offline steps"; primary: recipe === "offline"; onClicked: recipe = "offline" }
                                Liquid.ActionButton { objectName: "report-recipe"; text: "Project report"; primary: recipe === "report"; onClicked: recipe = "report" }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: recipe === "offline"
                                spacing: 8
                                Repeater {
                                    id: stepEditors
                                    model: edits
                                    ColumnLayout {
                                        id: stepRow
                                        required property var modelData
                                        required property int index
                                        property alias query: queryField.text
                                        Layout.fillWidth: true
                                        spacing: 6
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Picker {
                                                Layout.fillWidth: true
                                                model: ["Find project files", "Check system service"]
                                                currentIndex: stepRow.modelData.kind === "check" ? 1 : 0
                                                implicitHeight: Liquid.Tokens.controlHeight
                                                Accessible.name: "Action for step " + (stepRow.index + 1)
                                                onActivated: choice => updateStep(stepRow.index,
                                                    choice === 1 ? {kind: "check"} : {kind: "search", query: "", limit: 12})
                                            }
                                            Liquid.IconButton {
                                                text: "Move step up"; iconName: "arrow-up"; available: stepRow.index > 0
                                                onClicked: moveStep(stepRow.index, -1)
                                            }
                                            Liquid.IconButton {
                                                text: "Move step down"; iconName: "arrow-down"; available: stepRow.index + 1 < edits.length
                                                onClicked: moveStep(stepRow.index, 1)
                                            }
                                            Liquid.IconButton {
                                                text: "Remove step"; iconName: "trash"; available: edits.length > 1
                                                onClicked: edits = editedSteps().filter((_, index) => index !== stepRow.index)
                                            }
                                        }
                                        Entry {
                                            id: queryField
                                            Layout.fillWidth: true
                                            visible: stepRow.modelData.kind === "search"
                                            placeholderText: "Words to find"
                                            objectName: "step-query-" + stepRow.index
                                            text: stepRow.modelData.query || ""
                                        }
                                    }
                                }
                                Liquid.ActionButton {
                                    text: "Add action"; iconName: "plus"; available: edits.length < 16
                                    onClicked: edits = editedSteps().concat([{kind: "search", query: "", limit: 12}])
                                }
                                Copy {
                                    Layout.fillWidth: true
                                    text: "Search steps read the authorized project index. You can list current matches after a run."
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: recipe === "report"
                                spacing: 8
                                Copy { Layout.fillWidth: true; text: "An authorized project folder and a connected local model are required." }
                                TextArea {
                                    id: objective
                                    objectName: "report-objective"
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 88
                                    placeholderText: "What should the report cover?"
                                    textFormat: TextEdit.PlainText
                                    wrapMode: TextEdit.Wrap
                                    Accessible.name: "Report objective"
                                    color: Liquid.Tokens.text
                                    background: Rectangle { radius: 11; color: Liquid.Tokens.background }
                                }
                                Entry { id: reportOutput; objectName: "report-filename"; Layout.fillWidth: true; placeholderText: "Report filename" }
                                Liquid.ActionButton { text: "Model and project access"; iconName: "model"; onClicked: controller.openProjectSettings() }
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                Liquid.ActionButton {
                                    objectName: "save-workflow"
                                    text: "Save workflow"; primary: true; available: view.available && !view.busy
                                    onClicked: {
                                        if (controller.saveWorkflow(editId, workflowName.text, recipe, editedSteps(), objective.text, reportOutput.text))
                                            workflowPage = "details"
                                    }
                                }
                                Liquid.ActionButton { text: "Cancel"; onClicked: workflowPage = "details" }
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: section === "workflows" && workflowPage === "details"
                            spacing: 12
                            Headline { Layout.fillWidth: true; text: selected ? selected.name : "Saved workflows" }
                            Copy {
                                Layout.fillWidth: true
                                text: !selected ? "Save the searches you repeat or set up a report you can review before saving."
                                    : selected.kind === "report" ? "Project report · local model and approval required"
                                    : selected.steps.length + " offline " + (selected.steps.length === 1 ? "step" : "steps")
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                visible: selected !== null
                                Liquid.ActionButton {
                                    objectName: "run-workflow"
                                    text: selected && selected.kind === "report" ? "Prepare report" : "Run workflow"
                                    iconName: "play"; primary: true; available: selected !== null && !view.busy
                                    onClicked: controller.runWorkflow(selected.id, replacement.text)
                                }
                                Liquid.ActionButton { text: "Edit"; available: selected !== null && !view.busy; onClicked: editWorkflow(selected) }
                                Liquid.ActionButton { text: "Duplicate"; available: selected !== null && !view.busy; onClicked: controller.duplicateWorkflow(selected.id) }
                                Liquid.ActionButton { text: "Remove"; available: selected !== null && !view.busy; onClicked: confirmation.open() }
                            }
                            Liquid.ActionButton {
                                visible: !selected
                                text: "Create a workflow"; primary: true; iconName: "plus"; available: view.available && !view.busy
                                onClicked: editWorkflow(null)
                            }
                            Entry {
                                id: replacement
                                Layout.fillWidth: true
                                visible: !!selected && selected.kind === "report"
                                placeholderText: visible ? "Filename for this run · " + selected.output : ""
                                label: "Optional different filename for the next report"
                                Connections { target: controller; function onChanged() { if (!selected || selected.kind !== "report") replacement.clear() } }
                            }
                            Repeater {
                                model: selected && selected.kind === "offline" ? selected.steps : []
                                Copy {
                                    required property var modelData
                                    required property int index
                                    Layout.fillWidth: true
                                    text: (index + 1) + "   " + (modelData.kind === "check" ? "Check system service" : "Find “" + modelData.query + "”")
                                }
                            }
                            Copy {
                                Layout.fillWidth: true
                                visible: !!selected && selected.kind === "report"
                                text: visible ? selected.objective : ""
                            }
                            Subhead { Layout.fillWidth: true; visible: view.runs.length > 0; text: "Run history" }
                            Picker {
                                id: history
                                Layout.fillWidth: true
                                visible: view.runs.length > 0
                                model: view.runs.map(run => run.started + "  ·  " + run.label)
                                currentIndex: view.runs.findIndex(run => run.key === view.activeRun)
                                implicitHeight: Liquid.Tokens.controlHeight
                                Accessible.name: "Choose a saved run to inspect"
                                onActivated: index => controller.selectRun(view.runs[index].key)
                            }
                            Repeater {
                                model: view.runLog
                                Copy { required property string modelData; Layout.fillWidth: true; text: modelData }
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                visible: view.activeRun !== ""
                                Liquid.ActionButton { objectName: "cancel-run"; text: "Cancel run"; iconName: "stop"; visible: view.canCancel; available: !view.busy; onClicked: controller.cancelRun() }
                                Liquid.ActionButton { objectName: "replay-workflow"; text: "Replay saved steps"; iconName: "refresh"; visible: view.canReplay; available: !view.busy; onClicked: controller.replayRun() }
                                Liquid.ActionButton { objectName: "current-matches"; text: "Show current matches"; iconName: "search"; visible: view.canShowMatches; available: !view.busy; onClicked: controller.currentMatches() }
                                Liquid.IconButton { text: "Refresh selected run"; iconName: "refresh"; available: !view.busy; onClicked: controller.refreshSelectedRun() }
                            }
                            Repeater {
                                model: view.matches
                                ColumnLayout {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    spacing: 4
                                    Subhead { Layout.fillWidth: true; text: "Current matches for “" + modelData.query + "”" }
                                    Copy { Layout.fillWidth: true; text: modelData.paths.length ? modelData.paths.join("\n") : "No current matches." }
                                }
                            }
                            Draft { Layout.fillWidth: true; draft: view.runDraft }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: section === "live-projects" && newProject
                            spacing: 10
                            Headline { Layout.fillWidth: true; text: "New Live Project" }
                            Copy { Layout.fillWidth: true; text: "Make a report from a brief and amounts file. Live Projects keeps results it can still use when one source changes." }
                            Entry { id: projectName; objectName: "project-name"; Layout.fillWidth: true; placeholderText: "Project name" }
                            Entry { id: brief; objectName: "project-brief"; Layout.fillWidth: true; placeholderText: "Brief file, for example brief.txt" }
                            Entry { id: amounts; objectName: "project-amounts"; Layout.fillWidth: true; placeholderText: "Amounts file, one whole number per line" }
                            Copy { Layout.fillWidth: true; text: "Both files belong in the authorized project folder." }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                Liquid.ActionButton {
                                    text: "Save project"; primary: true; available: view.available && !view.busy
                                    objectName: "save-live-project"
                                    onClicked: { if (controller.createProject(projectName.text, brief.text, amounts.text)) newProject = false }
                                }
                                Liquid.ActionButton { text: "Project access"; iconName: "settings"; onClicked: controller.openProjectSettings() }
                                Liquid.ActionButton { text: "Cancel"; onClicked: newProject = false }
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: section === "live-projects" && !newProject
                            spacing: 12
                            Headline { Layout.fillWidth: true; text: project ? project.name : "Live Projects" }
                            Copy {
                                Layout.fillWidth: true
                                text: project ? "Uses " + project.brief + " and " + project.amounts + " in the authorized folder."
                                    : "Connect two source files, review a report, and see exactly what changes when you update the sources."
                            }
                            Liquid.ActionButton {
                                visible: project === null
                                text: "Create a Live Project"; iconName: "plus"; primary: true; available: view.available && !view.busy
                                onClicked: { newProject = true; projectName.forceActiveFocus() }
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 8
                                visible: project !== null
                                Liquid.ActionButton {
                                    text: "Check for changes"; primary: true; iconName: "refresh"
                                    objectName: "repair-live-project"
                                    visible: !!project && project.registered; available: !view.busy
                                    onClicked: controller.repairProject()
                                }
                                Liquid.ActionButton {
                                    text: "Finish project setup"; primary: true
                                    visible: !!project && !project.registered; available: !view.busy
                                    onClicked: controller.registerProject()
                                }
                                Liquid.ActionButton { text: "Project access"; iconName: "settings"; onClicked: controller.openProjectSettings() }
                            }
                            Copy { Layout.fillWidth: true; visible: !!view.projectInfo.summary; text: view.projectInfo.summary || "" }
                            Repeater {
                                model: view.projectInfo.trace || []
                                Copy {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    text: modelData.label + " · " + modelData.detail
                                }
                            }
                            Entry {
                                id: projectOutput
                                objectName: "live-project-output"
                                Layout.fillWidth: true
                                visible: !!view.projectInfo.hasRun
                                placeholderText: "New report filename, for example project-report.txt"
                            }
                            Liquid.ActionButton {
                                visible: !!view.projectInfo.hasRun
                                text: "Preview output"; iconName: "document"; available: !view.busy
                                objectName: "preview-live-project"
                                onClicked: controller.previewProject(projectOutput.text)
                            }
                            Draft { Layout.fillWidth: true; draft: view.projectDraft }
                            Repeater {
                                model: view.projectInfo.outputs || []
                                Copy { required property string modelData; Layout.fillWidth: true; text: "Saved · " + modelData }
                            }
                            Repeater {
                                model: view.projectInfo.revisions || []
                                Copy { required property string modelData; Layout.fillWidth: true; text: "Previous check · " + modelData }
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: view.message !== "" || (section === "live-projects" ? !!view.projectDraft.path : !!view.runDraft.path)
                    spacing: 12
                    Liquid.StatusLine {
                        id: feedback
                        Layout.fillWidth: true
                        visible: view.message !== ""
                        text: view.message
                        kind: view.tone
                    }
                    Liquid.ActionButton {
                        id: approvalAction
                        objectName: section === "live-projects" ? "project-draft-approve" : "run-draft-approve"
                        visible: section === "live-projects" ? !!view.projectDraft.path : !!view.runDraft.path
                        text: "Approve and save"
                        iconName: "check"
                        approval: true
                        available: !view.busy
                        onClicked: {
                            if (section === "live-projects") controller.approveProject()
                            else controller.approveRun()
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: confirmation
        anchors.centerIn: parent
        modal: true
        width: Math.min(380, window.width - 40)
        title: "Remove this saved workflow?"
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: { if (selected) controller.deleteWorkflow(selected.id) }
        contentItem: Copy { text: "Its local run history will also be removed." }
    }
}
