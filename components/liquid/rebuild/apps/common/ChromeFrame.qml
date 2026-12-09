import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../design" as Glass

Item {
    id: frame
    property Window hostWindow
    property string title
    property string applicationIcon: "mark"
    property bool titleVisible: true
    property string surfaceRole: "chrome"
    property real corner: 24
    default property alias body: sheet.data

    Glass.OpticalSurface {
        anchors.fill: parent
        surfaceRole: frame.surfaceRole
        radius: frame.corner
    }

    Item {
        id: titleBar
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: frame.titleVisible ? 44 : 0
        visible: frame.titleVisible

        Label {
            anchors.centerIn: parent
            text: frame.title
            font.family: Glass.Tokens.fontFamily
            font.pixelSize: 13
            font.weight: Font.DemiBold
            color: Glass.Tokens.ink
            Accessible.ignored: true
        }

        Item {
            anchors.fill: parent
            anchors.leftMargin: 118
            anchors.rightMargin: 48
            DragHandler {
                target: null
                acceptedButtons: Qt.LeftButton
                onActiveChanged: if (active && frame.hostWindow) frame.hostWindow.startSystemMove()
            }
            TapHandler {
                acceptedButtons: Qt.LeftButton
                onDoubleTapped: if (frame.hostWindow) frame.toggleMaximize()
            }
        }

        RowLayout {
            anchors.left: parent.left
            anchors.leftMargin: 13
            anchors.verticalCenter: parent.verticalCenter
            spacing: 0
            Glass.GlyphButton {
                Layout.preferredWidth: 29
                Layout.preferredHeight: 29
                iconName: "close"
                accessibleName: "Close window"
                iconSize: 11
                onClicked: frame.hostWindow.close()
            }
            Glass.GlyphButton {
                Layout.preferredWidth: 29
                Layout.preferredHeight: 29
                iconName: "minus"
                accessibleName: "Minimize window"
                iconSize: 11
                onClicked: frame.hostWindow.showMinimized()
            }
            Glass.GlyphButton {
                Layout.preferredWidth: 29
                Layout.preferredHeight: 29
                iconName: "display"
                accessibleName: frame.hostWindow && frame.hostWindow.visibility === Window.Maximized
                    ? "Restore window" : "Maximize window"
                iconSize: 12
                onClicked: frame.toggleMaximize()
            }
        }

        Image {
            anchors.right: parent.right
            anchors.rightMargin: 17
            anchors.verticalCenter: parent.verticalCenter
            width: 18
            height: 18
            source: Glass.Tokens.icon(frame.applicationIcon)
            fillMode: Image.PreserveAspectFit
            opacity: 0.62
        }
    }

    Item {
        id: sheet
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: titleBar.bottom
        anchors.bottom: parent.bottom
    }

    function toggleMaximize() {
        if (hostWindow.visibility === Window.Maximized) hostWindow.showNormal()
        else hostWindow.showMaximized()
    }
}
