import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "." as Liquid

ApplicationWindow {
    id: gallery
    objectName: "liquidGallery"
    property string initialScheme: "system"
    property bool initialReducedMotion: false
    property string feedback: qsTr("Choose a control to inspect its behavior.")
    property string feedbackState: "info"
    readonly property bool singleColumn: width < 858
    width: Math.min(1080, Math.max(580, Screen.desktopAvailableWidth - 64))
    height: Math.min(singleColumn ? 712 : 510, Math.max(420, Screen.desktopAvailableHeight - 80))
    minimumWidth: 560
    minimumHeight: 420
    title: qsTr("nein Liquid")
    color: Liquid.Tokens.background
    visible: true
    font.family: Liquid.Tokens.fontFamily
    palette.windowText: Liquid.Tokens.text
    palette.text: Liquid.Tokens.text
    palette.base: Liquid.Tokens.surface
    palette.window: Liquid.Tokens.background
    palette.button: Liquid.Tokens.surface
    palette.buttonText: Liquid.Tokens.text
    palette.highlight: Liquid.Tokens.focus
    palette.highlightedText: Liquid.Tokens.dark ? "#161b20" : "#ffffff"

    Component.onCompleted: {
        Liquid.Tokens.scheme = initialScheme
        Liquid.Tokens.reducedMotion = initialReducedMotion
    }

    function updateStatus(text, state) {
        feedback = text
        feedbackState = state
    }

    component Headline: Label {
        color: Liquid.Tokens.text
        font.pixelSize: Liquid.Tokens.headingSize
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
    }

    component Caption: Label {
        color: Liquid.Tokens.secondary
        font.pixelSize: Liquid.Tokens.secondarySize
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component StateName: Label {
        color: Liquid.Tokens.secondary
        font.pixelSize: Liquid.Tokens.secondarySize
        font.weight: Font.Medium
        textFormat: Text.PlainText
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: singleColumn ? 20 : 32
        anchors.rightMargin: singleColumn ? 20 : 32
        anchors.topMargin: 20
        anchors.bottomMargin: 16
        spacing: 20

        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Image {
                source: Liquid.Tokens.icon("mark")
                fillMode: Image.PreserveAspectFit
                Layout.preferredWidth: 38
                Layout.preferredHeight: 33
            }
            ColumnLayout {
                spacing: 2
                Headline { text: qsTr("nein Liquid"); font.pixelSize: Liquid.Tokens.titleSize }
                Caption { text: qsTr("Native component gallery") }
            }
            Item { Layout.fillWidth: true }
            Liquid.IconButton {
                objectName: "toggleScheme"
                iconName: Liquid.Tokens.dark ? "brightness" : "night"
                text: Liquid.Tokens.dark ? qsTr("Use light appearance") : qsTr("Use dark appearance")
                onClicked: Liquid.Tokens.scheme = Liquid.Tokens.dark ? "light" : "dark"
            }
            Liquid.IconButton {
                objectName: "toggleMotion"
                iconName: Liquid.Tokens.reducedMotion ? "play" : "pause"
                text: Liquid.Tokens.reducedMotion ? qsTr("Enable motion") : qsTr("Reduce motion")
                onClicked: Liquid.Tokens.reducedMotion = !Liquid.Tokens.reducedMotion
            }
        }

        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            contentHeight: samples.implicitHeight
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            GridLayout {
                id: samples
                width: scroll.availableWidth
                columns: gallery.singleColumn ? 1 : 2
                columnSpacing: 20
                rowSpacing: 20

                Liquid.Panel {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 480
                    Layout.preferredHeight: controls.implicitHeight + 48
                    Layout.alignment: Qt.AlignTop

                    ColumnLayout {
                        id: controls
                        anchors.fill: parent
                        spacing: 15
                        Headline { text: qsTr("Controls") }
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 20
                            rowSpacing: 13

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StateName { text: qsTr("Default") }
                                Liquid.ActionButton {
                                    objectName: "openSample"
                                    text: qsTr("Open sample")
                                    iconName: "files"
                                    onClicked: gallery.updateStatus(qsTr("Sample opened."), "success")
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StateName { text: qsTr("Approval") }
                                Liquid.ActionButton {
                                    objectName: "approveSample"
                                    text: qsTr("Approve change")
                                    iconName: "check"
                                    approval: true
                                    onClicked: gallery.updateStatus(qsTr("Gallery change approved."), "success")
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StateName { text: qsTr("Disabled") }
                                Liquid.ActionButton {
                                    objectName: "disabledSample"
                                    text: qsTr("Continue")
                                    available: false
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StateName { text: qsTr("Busy") }
                                Liquid.ActionButton {
                                    id: checkButton
                                    objectName: "busySample"
                                    text: qsTr("Check sample")
                                    busyText: qsTr("Checking…")
                                    iconName: "refresh"
                                    onClicked: {
                                        busy = true
                                        gallery.updateStatus(qsTr("Checking the gallery sample."), "busy")
                                        completion.restart()
                                    }
                                    Timer {
                                        id: completion
                                        interval: 1100
                                        onTriggered: {
                                            checkButton.busy = false
                                            gallery.updateStatus(qsTr("The sample could not connect."), "error")
                                        }
                                    }
                                }
                            }
                        }

                        Liquid.ControlRow {
                            Layout.fillWidth: true
                            title: qsTr("Reduced motion")
                            description: qsTr("Apply state changes immediately in the gallery.")
                            iconName: "accessibility"
                            separator: false
                            control: Switch {
                                objectName: "motionSwitch"
                                Accessible.name: qsTr("Reduced motion")
                                checked: Liquid.Tokens.reducedMotion
                                onToggled: Liquid.Tokens.reducedMotion = checked
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1
                            color: Liquid.Tokens.divider
                        }
                        Liquid.StatusLine {
                            objectName: "sampleStatus"
                            Layout.fillWidth: true
                            text: gallery.feedback
                            kind: gallery.feedbackState
                        }
                    }
                }

                Liquid.Panel {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 480
                    Layout.preferredHeight: study.implicitHeight + 48
                    Layout.alignment: Qt.AlignTop
                    ColumnLayout {
                        id: study
                        anchors.fill: parent
                        spacing: 14
                        RowLayout {
                            Layout.fillWidth: true
                            Headline { text: qsTr("Material study") }
                            Item { Layout.fillWidth: true }
                            Caption {
                                visible: !material.effectsAvailable
                                text: qsTr("Solid")
                            }
                            ComboBox {
                                id: materialChoice
                                objectName: "materialSelector"
                                Accessible.name: qsTr("Sample material")
                                visible: material.effectsAvailable
                                model: material.effectsAvailable ? ["Solid", "Frost", "Liquid"] : ["Solid"]
                                font.pixelSize: Liquid.Tokens.bodySize
                                implicitWidth: 110
                                implicitHeight: Liquid.Tokens.controlHeight
                            }
                        }
                        Liquid.MaterialPreview {
                            id: material
                            objectName: "materialPreview"
                            Layout.fillWidth: true
                            Layout.preferredHeight: 206
                            profile: materialChoice.currentText
                        }
                        Liquid.StatusLine {
                            Layout.fillWidth: true
                            text: material.effectsAvailable
                                ? qsTr("Sampling and refraction are limited to this preview.")
                                : qsTr("Solid is active. Shader samples require a graphics backend.")
                        }
                    }
                }
            }
        }
    }
}
