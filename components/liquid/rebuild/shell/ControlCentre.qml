import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../design" as Glass

Window {
    id: panel
    title: "neinOS Control Centre"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    width: 350
    height: Math.min(content.implicitHeight + 30, Math.max(175, Screen.height - 65))
    color: "transparent"
    property var audio: shellService.audio
    property var connections: shellService.connections
    property var quiet: shellService.quiet

    Shortcut { sequence: "Escape"; onActivated: panel.close() }

    Glass.OpticalSurface {
        anchors.fill: parent
        surfaceRole: "panel"
        radius: 26
    }

    component Caption: Label {
        color: Glass.Tokens.ink
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 13
        font.weight: Font.Medium
        elide: Text.ElideRight
    }

    component Metadata: Caption {
        color: Glass.Tokens.subtle
        font.pixelSize: 11
        font.weight: Font.Normal
    }

    component Tile: AbstractButton {
        id: tile
        property string glyph: ""
        property string detail: ""
        property bool selected: false
        implicitHeight: 57
        implicitWidth: 151
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: text + ", " + detail
        background: Rectangle {
            radius: 15
            color: tile.down ? Glass.Tokens.pressed : tile.hovered || tile.selected ? Glass.Tokens.hover
                 : Glass.Tokens.dark ? "#3a9baec7" : "#70ffffff"
            border.width: tile.visualFocus ? 2 : 1
            border.color: tile.visualFocus ? Glass.Tokens.focus : Glass.Tokens.dark ? "#356b8aa9" : "#85ffffff"
            Behavior on color { ColorAnimation { duration: Glass.Tokens.hoverDuration } }
        }
        contentItem: RowLayout {
            spacing: 8
            Image {
                Layout.preferredWidth: 20
                Layout.preferredHeight: 20
                Layout.leftMargin: 7
                source: Glass.Tokens.icon(tile.glyph)
                fillMode: Image.PreserveAspectFit
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.rightMargin: 4
                spacing: 3
                Caption { text: tile.text; Layout.fillWidth: true }
                Metadata { text: tile.detail; Layout.fillWidth: true }
            }
        }
    }

    component Rule: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        color: Glass.Tokens.rule
        opacity: 0.69
    }

    Flickable {
        anchors.fill: parent
        anchors.margins: 15
        contentWidth: width
        contentHeight: content.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: content
            width: parent.width
            spacing: 11

            RowLayout {
                Layout.fillWidth: true
                Caption { text: "Control Centre"; Layout.fillWidth: true; font.pixelSize: 16; font.weight: Font.DemiBold }
                Glass.GlyphButton {
                    Layout.preferredWidth: 31
                    Layout.preferredHeight: 31
                    iconName: "settings"
                    iconSize: 16
                    accessibleName: "Open System Settings"
                    enabled: shellService.available.includes("settings")
                    onClicked: { panel.close(); shellService.openApp("settings") }
                }
                Glass.GlyphButton {
                    Layout.preferredWidth: 30
                    Layout.preferredHeight: 30
                    iconName: "close"
                    iconSize: 13
                    accessibleName: "Close Control Centre"
                    onClicked: panel.close()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Tile {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    glyph: "network"
                    text: panel.connections.wifiAvailable ? "Wi-Fi" : "Connections"
                    detail: panel.connections.name || panel.connections.stateLabel || "Unavailable"
                    selected: panel.connections.wifiAvailable === true && panel.connections.wifiEnabled === true
                    enabled: panel.connections.wifiAvailable || shellService.available.includes("network")
                    onClicked: {
                        if (panel.connections.wifiAvailable)
                            shellService.toggleWifi()
                        else {
                            panel.close()
                            shellService.openApp("network")
                        }
                    }
                }
                Tile {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    glyph: "appearance"
                    text: "Appearance"
                    detail: Glass.Tokens.dark ? "Dark" : "Light"
                    onClicked: shellService.setDark(!Glass.Tokens.dark)
                }
            }

            Rule { visible: panel.audio.available === true }

            ColumnLayout {
                id: soundGroup
                Layout.fillWidth: true
                visible: panel.audio.available === true
                spacing: 5
                RowLayout {
                    Layout.fillWidth: true
                    Caption { text: "Sound"; Layout.fillWidth: true; font.weight: Font.DemiBold }
                    Glass.GlyphButton {
                        Layout.preferredWidth: 31
                        Layout.preferredHeight: 29
                        iconName: panel.audio.muted ? "mute" : "audio"
                        iconSize: 17
                        accessibleName: panel.audio.muted ? "Unmute sound" : "Mute sound"
                        selected: panel.audio.muted || false
                        onClicked: shellService.toggleMuted()
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Slider {
                        id: volume
                        Layout.fillWidth: true
                        Layout.preferredHeight: 28
                        from: 0
                        to: 100
                        stepSize: 1
                        Accessible.name: "Sound volume"
                        Binding on value {
                            when: !volume.pressed
                            value: panel.audio.value || 0
                            restoreMode: Binding.RestoreNone
                        }
                        onMoved: shellService.setVolume(Math.round(value))
                        background: Rectangle {
                            x: volume.leftPadding
                            y: volume.topPadding + (volume.availableHeight - height) / 2
                            width: volume.availableWidth
                            height: 5
                            radius: 2.5
                            color: Glass.Tokens.well
                            border.width: volume.visualFocus ? 1 : 0
                            border.color: Glass.Tokens.focus
                            Rectangle {
                                width: volume.visualPosition * parent.width
                                height: parent.height
                                radius: parent.radius
                                color: Glass.Tokens.dark ? "#aec9e3" : "#536c8b"
                            }
                        }
                        handle: Rectangle {
                            x: volume.leftPadding + volume.visualPosition * (volume.availableWidth - width)
                            y: volume.topPadding + (volume.availableHeight - height) / 2
                            width: 14
                            height: 14
                            radius: 7
                            color: "#f5f8fc"
                            border.width: 1
                            border.color: volume.visualFocus ? Glass.Tokens.focus : "#7493b5"
                        }
                    }
                    Metadata {
                        Layout.preferredWidth: 35
                        horizontalAlignment: Text.AlignRight
                        text: Math.round(volume.value) + "%"
                    }
                }
                Metadata {
                    Layout.fillWidth: true
                    visible: outputs.count <= 1
                    text: panel.audio.name || "Audio output"
                }
                ComboBox {
                    id: outputs
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32
                    visible: count > 1
                    model: panel.audio.outputs || []
                    textRole: "name"
                    valueRole: "id"
                    Accessible.name: "Audio output"
                    currentIndex: model.findIndex(item => item.active)
                    onActivated: shellService.chooseOutput(currentValue)
                }
            }

            Rule { visible: panel.quiet.available === true || shellService.available.includes("displays") }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Tile {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    visible: panel.quiet.available === true
                    glyph: "night"
                    text: "Do Not Disturb"
                    detail: panel.quiet.quiet ? "On" : "Off"
                    selected: panel.quiet.quiet || false
                    onClicked: shellService.toggleQuiet()
                }
                Tile {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    visible: shellService.available.includes("displays")
                    glyph: "display"
                    text: "Displays"
                    detail: "Scale and layout"
                    onClicked: { panel.close(); shellService.openApp("displays") }
                }
            }

            Metadata {
                Layout.fillWidth: true
                text: shellService.notice
                visible: text.length > 0
                elide: Text.ElideNone
                wrapMode: Text.Wrap
                Accessible.role: Accessible.AlertMessage
            }
        }
    }
}
