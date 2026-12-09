import QtQuick

Window {
    title: "neinOS dock study"
    flags: Qt.Window | Qt.FramelessWindowHint
    width: dock.implicitWidth
    height: dock.implicitHeight
    color: "transparent"
    visible: true

    DockStrip {
        id: dock
        anchors.fill: parent
        availableApps: ["files", "terminal"]
        onActivated: app => desktopAdapter.activate(app)
    }
}
