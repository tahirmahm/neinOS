import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: win
    visible: true
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    title: kern.page === "workspace" && kern.record.program ? kern.record.program.title + " — KERN" : "KERN Command"
    font.family: Optical.fontFamily
    property bool expanded: ["workspace", "objects", "models"].includes(kern.page)
    width: Math.min(expanded ? 760 : 680, Math.max(260, Screen.desktopAvailableWidth - 24))
    height: Math.min(expanded ? 540 : (kern.page === "command" && !kern.error ? 376 : 440),
                     Math.max(230, Screen.desktopAvailableHeight - 80))
    readonly property bool busy: kern.working.length > 0
    property string modelReturn: "command"

    function back() {
        if (busy) return
        if (kern.page === "command") close()
        else if (kern.page === "workspace") kern.go("objects")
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
            if (kern.working === "install") kern.cancelDownload()
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: 29
        antialiasing: true
        border.width: 1
        border.color: Optical.rim
        gradient: Gradient {
            GradientStop { position: 0; color: Optical.dark ? "#ee252628" : "#e5dfe2e8" }
            GradientStop { position: 0.55; color: Optical.dark ? "#e5292a2d" : "#e8f4f4f5" }
            GradientStop { position: 1; color: Optical.dark ? "#e5232427" : "#e2d5d7db" }
        }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Math.min(24, Math.max(12, parent.width * 0.035))
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 34
                Layout.maximumHeight: 34
                spacing: 10
                Image {
                    source: Optical.icon("mark")
                    Layout.preferredWidth: 33; Layout.preferredHeight: 29
                    fillMode: Image.PreserveAspectFit
                }
                RowLayout {
                    spacing: 5
                    Copy { text: "KERN"; font.pixelSize: 22; font.weight: Font.Bold }
                    Copy { text: "Command"; font.pixelSize: 22 }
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
                Layout.fillWidth: true
                Layout.fillHeight: true
                activeFocusOnTab: false
                sourceComponent: switch (kern.page) {
                    case "create": return createPage
                    case "workspace": return workspacePage
                    case "objects": return objectsPage
                    case "models": return modelsPage
                    default: return commandPage
                }
            }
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
                Copy {
                    Layout.fillWidth: true
                    font.pixelSize: 14
                    text: ({generate: "Generating your workspace…", install: "Installing model · " + kern.progress + "%",
                            update: "Applying changes…", compose: "Combining workspaces…"})[kern.working] || "Loading…"
                }
                KButton { visible: kern.working === "install"; text: "Cancel"; onClicked: kern.cancelDownload() }
            }
        }
    }
    Component { id: commandPage; CommandPage {} }
    Component { id: createPage; CreatePage {} }
    Component { id: workspacePage; WorkspacePage {} }
    Component { id: objectsPage; ObjectsPage {} }
    Component { id: modelsPage; ModelsPage {} }
}
