import QtQuick
import QtQuick.Window
import "../design" as Glass

QtObject {
    id: shell

    function updateDesign() {
        Glass.Tokens.scheme = shellService.scheme === "dark"
            || (shellService.scheme === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Dark)
            ? "dark" : "light"
        Glass.Tokens.reducedMotion = shellService.reducedMotion
    }

    function showControl() {
        if (control.visible) {
            control.close()
            return
        }
        shellService.refresh()
        dismissal.show()
        control.show()
    }

    Component.onCompleted: {
        Glass.Tokens.profile = shellService.profile
        updateDesign()
    }

    property Connections appearanceConnection: Connections {
        target: shellService
        function onStateChanged() { shell.updateDesign() }
        function onProfileChanged() { Glass.Tokens.profile = shellService.profile }
    }

    property Window bar: MenuBar {
        objectName: "neinos-bar"
        controlVisible: shell.control.visible
        onControlRequested: shell.showControl()
    }
    property Window dock: Dock { objectName: "neinos-dock" }
    property Window control: ControlCentre {
        objectName: "neinos-control"
        onVisibleChanged: {
            if (!visible)
                shell.dismissal.hide()
        }
    }
    property Window dismissal: Window {
        objectName: "neinos-dismissal"
        title: "Control Centre dismissal"
        flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        width: Screen.width
        height: Screen.height
        color: "transparent"
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onClicked: shell.control.close()
        }
    }
}
