import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: win
    visible: true
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    title: kern.page === "workspace" && kern.record.program ? kern.record.program.title + " — KERN" : "Searchlight"
    font.family: Optical.fontFamily
    property bool expanded: ["workspace", "objects", "models", "mission"].includes(kern.page)
    readonly property real commandWidth: Math.min(680, Math.max(600, Math.round(Screen.width * 0.50)))
    readonly property real density: Math.max(0.86, Math.min(1.25, width / 680))
    readonly property bool floating: visibility !== Window.FullScreen && visibility !== Window.Maximized
    Binding on width {
        when: win.floating
        restoreMode: Binding.RestoreNone
        value: Math.min(win.expanded ? Math.max(720, win.commandWidth) : win.commandWidth, Math.max(260, win.Screen.desktopAvailableWidth - 24))
    }
    Binding on height {
        when: win.floating
        restoreMode: Binding.RestoreNone
        value: Math.min(win.expanded ? 540 : (kern.page === "command" && !kern.error ? 376 * win.density : 440), Math.max(230, win.Screen.desktopAvailableHeight - 80))
    }
    // Home uses the live backdrop for navigation. Reading and editing views
    // retain the higher-opacity surface underneath their native controls.
    readonly property bool lightCommandGlass: kern.page === "command" && surfaceMaterial.filtered && !Optical.dark
    readonly property bool busy: kern.working.length > 0
    property string modelReturn: "command"

    function back() {
        if (busy) return
        if (kern.page === "command") close()
        else if (kern.page === "workspace" && kern.record.preview) kern.discard()
        else if (kern.page === "workspace" && kern.mission.target === kern.record.id) kern.go("mission")
        else if (kern.page === "workspace" || kern.page === "mission") kern.go("objects")
        else if (kern.page === "models") kern.go(modelReturn)
        else kern.go("command")
    }
    function openModels() {
        modelReturn = kern.page
        kern.go("models")
    }
    Shortcut { sequence: "Escape"; onActivated: win.back() }
    onClosing: function(event) {
        if (busy) {
            event.accepted = false
            if (["install", "generate", "patch"].includes(kern.working)) kern.cancelOperation()
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: win.floating ? 23 : 0
        antialiasing: true
        border.width: 1
        border.color: Optical.rim
        gradient: Gradient {
            GradientStop { position: 0; color: surfaceMaterial.filtered ? (Optical.dark ? "#ee252628" : "#e5dfe2e8") : (Optical.dark ? "#252628" : "#dfe2e8") }
            GradientStop { position: 0.55; color: win.lightCommandGlass ? "#9de6e7ea" : surfaceMaterial.filtered ? (Optical.dark ? "#e5292a2d" : "#e8f4f4f5") : (Optical.dark ? "#292a2d" : "#f4f4f5") }
            GradientStop { position: 1; color: win.lightCommandGlass ? "#8dcfd1d7" : surfaceMaterial.filtered ? (Optical.dark ? "#e5232427" : "#e2d5d7db") : (Optical.dark ? "#232427" : "#d5d7db") }
        }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Math.min(30, Math.max(12, parent.width * 0.035))
            spacing: 12 * win.density
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 30
                Layout.maximumHeight: 34 * win.density
                spacing: 10
                TrafficLights { target: win }
                Image {
                    source: Optical.icon("mark")
                    Layout.preferredWidth: 33 * win.density; Layout.preferredHeight: 29 * win.density
                    fillMode: Image.PreserveAspectFit
                }
                RowLayout {
                    spacing: 5
                    Copy { text: "Searchlight"; font.pixelSize: 22 * win.density; font.weight: Font.DemiBold }
                }
                Item {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    DragHandler { target: null; onActiveChanged: if (active) win.startSystemMove() }
                }
                KButton {
                    visible: kern.page === "create" || kern.page === "objects"
                    objectName: "modelsRoute"
                    enabled: !win.busy
                    text: "Models"
                    onClicked: win.openModels()
                }
                KButton {
                    visible: kern.page !== "command"
                    enabled: !win.busy
                    text: "Back"
                    onClicked: win.back()
                }
            }
            Loader {
                id: page
                Layout.alignment: Qt.AlignHCenter | Qt.AlignTop
                Layout.maximumWidth: !win.floating && kern.page === "command" ? 680 : Number.POSITIVE_INFINITY
                Layout.maximumHeight: !win.floating && kern.page === "command" ? 330 : Number.POSITIVE_INFINITY
                Layout.fillWidth: true
                Layout.fillHeight: true
                activeFocusOnTab: false
                sourceComponent: switch (kern.page) {
                    case "create": return createPage
                    case "workspace": return workspacePage
                    case "objects": return objectsPage
                    case "mission": return missionPage
                    case "models": return modelsPage
                    default: return commandPage
                }
            }
            Item { visible: !win.floating && kern.page === "command"; Layout.fillHeight: true }
            Frame {
                visible: kern.error.length > 0
                Layout.fillWidth: true
                padding: 9
                background: Rectangle { radius: 9; color: Optical.paper; border.color: Optical.divider }
                contentItem: Copy { text: kern.error; font.pixelSize: 13; Accessible.role: Accessible.AlertMessage }
            }
            RowLayout {
                visible: win.busy
                Layout.fillWidth: true
                BusyIndicator { running: win.busy; Layout.preferredWidth: 22; Layout.preferredHeight: 22 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Copy {
                        objectName: "operationStage"
                        Layout.fillWidth: true
                        font.pixelSize: 14
                        text: ["generate", "patch"].includes(kern.working) ? kern.synthesisStage :
                              ({install: "Installing model · " + kern.progress + "%", update: "Applying changes…",
                                compose: "Combining workspaces…"})[kern.working] || "Loading…"
                    }
                    Copy {
                        objectName: "synthesisDetails"
                        visible: text.length > 0
                        Layout.fillWidth: true
                        color: Optical.secondary
                        font.pixelSize: 12
                        text: kern.synthesisDetails
                    }
                }
                KButton {
                    objectName: "cancelOperation"
                    visible: ["install", "generate", "patch"].includes(kern.working)
                    enabled: !kern.cancelling
                    text: "Cancel"
                    onClicked: kern.cancelOperation()
                }
            }
        }
    }
    Component { id: commandPage; CommandPage {} }
    Component { id: createPage; CreatePage {} }
    Component { id: workspacePage; WorkspacePage {} }
    Component { id: objectsPage; ObjectsPage {} }
    Component { id: missionPage; MissionPage {} }
    Component { id: modelsPage; ModelsPage {} }
}
