import Quickshell
import Quickshell.Wayland

ShellRoot {
    PanelWindow {
        id: panel

        readonly property var appIds: ({
            "files": ["thunar", "org.xfce.Thunar"],
            "browser": ["firefox", "firefox-esr", "org.mozilla.firefox"],
            "terminal": ["foot"],
            "intelligence": ["org.neinos.Intelligence"],
            "workspaces": ["org.neinos.Workflows"],
            "settings": ["org.neinos.Settings"],
        })

        function windowsFor(app) {
            const ids = panel.appIds[app]
            return ToplevelManager.toplevels.values.filter(window => ids.indexOf(window.appId) >= 0)
        }

        anchors.bottom: true
        margins.bottom: 16
        implicitWidth: dock.implicitWidth
        implicitHeight: dock.implicitHeight
        color: "transparent"
        WlrLayershell.namespace: "neinos.dock.trial"
        WlrLayershell.layer: WlrLayer.Top
        mask: Region { item: dock }

        DockStrip {
            id: dock
            anchors.fill: parent
            artwork: "file:///neinos/design/icons/"
            compositorMaterial: Quickshell.env("NEINOS_HYPRGLASS_TRIAL") === "1"
            runningApps: Object.keys(panel.appIds).filter(app => panel.windowsFor(app).length > 0)
            availableApps: runningApps
            onActivated: app => {
                const windows = panel.windowsFor(app)
                if (windows.length > 0)
                    windows[0].activate()
            }
        }
    }
}
