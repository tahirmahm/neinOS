import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../design" as Glass
import "../common" as App

ApplicationWindow {
    id: window
    visible: true
    title: "System Settings"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    readonly property var nativeMaterial: typeof visualPreview === "undefined" ? null : visualPreview
    minimumWidth: 596
    minimumHeight: 338
    readonly property string neinosSurfaceRole: "settings"
    readonly property int neinosRadius: visibility === Window.Maximized ? 0 : 24
    property bool restoreAfterScale: false
    property string section: settings.initialSection
    readonly property bool floatingSize: visibility === Window.Windowed && !restoreAfterScale
    readonly property var categories: [
        { key: "appearance", label: "Appearance", glyph: "appearance", match: "theme light dark material motion", shown: true },
        { key: "display", label: "Displays", glyph: "display", match: "resolution scaling monitor", shown: settings.screens.length > 0 },
        { key: "sound", label: "Sound", glyph: "audio", match: "volume mute output speaker", shown: !!settings.audio.available },
        { key: "network", label: "Network", glyph: "network", match: "wifi internet connection", shown: !!settings.connectivity.available },
        { key: "models", label: "Intelligence", glyph: "intelligence", match: "models agent provider project access", shown: !!settings.links.models },
        { key: "plugins", label: "Plugins", glyph: "plugins", match: "permissions extensions", shown: !!settings.links.plugins },
        { key: "about", label: "About", glyph: "info", match: "version system account", shown: true }
    ]
    readonly property var filtered: categories.filter(function(item) {
        return item.shown && (item.label + " " + item.match).toLowerCase().includes(search.text.trim().toLowerCase())
    })
    readonly property var selected: categories.find(function(item) { return item.key === section && item.shown }) || categories[0]

    Binding on width {
        when: window.floatingSize
        restoreMode: Binding.RestoreNone
        value: Math.max(window.minimumWidth, Math.min(832, window.Screen.width - 80))
    }
    Binding on height {
        when: window.floatingSize
        restoreMode: Binding.RestoreNone
        value: Math.max(window.minimumHeight, Math.min(544, window.Screen.height - 98))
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
        const scheme = settings.prefs.scheme || "system"
        Glass.Tokens.scheme = scheme === "system"
            ? (Qt.styleHints.colorScheme === Qt.ColorScheme.Dark ? "dark" : "light") : scheme
        Glass.Tokens.profile = nativeMaterial ? nativeMaterial.profile : "solid"
        Glass.Tokens.reducedMotion = !!settings.prefs.reducedMotion
    }

    function previewScale(output, target, previous) {
        if (target > previous && visibility === Window.Windowed) {
            restoreAfterScale = true
            showMaximized()
        }
        settings.previewScale(output, target)
    }

    Component.onCompleted: updateStyle()
    onNativeMaterialChanged: updateStyle()
    Connections {
        target: window.nativeMaterial
        function onProfileChanged() { window.updateStyle() }
    }
    onClosing: if (settings.preview.token) settings.finishScale(false)
    Shortcut { sequence: StandardKey.Find; onActivated: search.forceActiveFocus() }
    Shortcut { sequence: "Escape"; enabled: confirmScale.opened; onActivated: settings.finishScale(false) }

    Connections {
        target: settings
        function onPrefsChanged() { window.updateStyle() }
        function onMaterialsChanged() { window.updateStyle() }
        function onPreviewChanged() {
            if (settings.preview.token && !confirmScale.opened) confirmScale.open()
            if (!settings.preview.token && confirmScale.opened) confirmScale.close()
        }
        function onScalePreviewFinished(kept) {
            if (window.restoreAfterScale && !kept && window.visible && window.visibility === Window.Maximized)
                window.showNormal()
            window.restoreAfterScale = false
        }
    }

    component Header: Label {
        color: Glass.Tokens.ink
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 24
        font.weight: Font.DemiBold
        wrapMode: Text.Wrap
    }
    component Subtle: Label {
        color: Glass.Tokens.muted
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 13
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component GroupTitle: Label {
        color: Glass.Tokens.ink
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 14
        font.weight: Font.DemiBold
    }
    component Picker: ComboBox {
        id: picker
        implicitHeight: 35
        leftPadding: 10
        rightPadding: 27
        font.family: Glass.Tokens.fontFamily
        font.pixelSize: 13
        contentItem: Label {
            color: Glass.Tokens.ink
            font: picker.font
            text: picker.displayText
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        indicator: Image {
            x: picker.width - 20
            y: (picker.height - height) / 2
            width: 12
            height: 12
            source: Glass.Tokens.icon("arrow-down")
        }
        background: Rectangle {
            radius: 8
            color: Glass.Tokens.well
            border.color: picker.visualFocus ? Glass.Tokens.focus : Glass.Tokens.rule
            border.width: picker.visualFocus ? 1.5 : 1
        }
        delegate: ItemDelegate {
            id: option
            required property int index
            width: ListView.view.width
            implicitHeight: 34
            text: picker.textAt(index)
            highlighted: picker.highlightedIndex === index
            contentItem: Label {
                text: option.text
                color: Glass.Tokens.ink
                font: picker.font
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
            background: Rectangle {
                radius: 6
                color: option.highlighted || option.hovered || picker.currentIndex === option.index
                    ? Glass.Tokens.well : "transparent"
            }
        }
        popup: Popup {
            y: picker.height + 4
            width: picker.width
            padding: 4
            implicitHeight: contentItem.implicitHeight + 8
            contentItem: ListView {
                implicitHeight: contentHeight
                clip: true
                model: picker.popup.visible ? picker.delegateModel : null
                currentIndex: picker.highlightedIndex
                boundsBehavior: Flickable.StopAtBounds
                ScrollIndicator.vertical: ScrollIndicator {}
            }
            background: Rectangle {
                radius: 8
                color: Glass.Tokens.paper
                border.color: Glass.Tokens.rule
            }
        }
    }

    App.ChromeFrame {
        anchors.fill: parent
        hostWindow: window
        title: window.title
        applicationIcon: "settings"
        corner: window.neinosRadius

        ColumnLayout {
            id: sidebar
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.margins: 16
            anchors.topMargin: 8
            width: 179
            spacing: 10

            App.NativeTextField {
                id: search
                objectName: "settingsSearch"
                Layout.fillWidth: true
                implicitHeight: 34
                leftPadding: 31
                font.pixelSize: 13
                Accessible.name: "Find a setting"
                placeholderText: "Find a setting"
                onAccepted: if (window.filtered.length) window.section = window.filtered[0].key
                Image {
                    anchors.left: parent.left
                    anchors.leftMargin: 10
                    anchors.verticalCenter: parent.verticalCenter
                    width: 14
                    height: 14
                    source: Glass.Tokens.icon("search")
                    opacity: 0.65
                }
            }
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 2
                model: window.filtered
                boundsBehavior: Flickable.StopAtBounds
                delegate: Button {
                    id: entry
                    required property var modelData
                    width: ListView.view.width
                    height: 35
                    text: modelData.label
                    objectName: "settingsCategory-" + modelData.key
                    Accessible.name: modelData.label
                    hoverEnabled: true
                    readonly property bool selected: modelData.key === window.selected.key
                    onClicked: {
                        window.section = modelData.key
                        detailFlick.contentY = 0
                    }
                    background: Rectangle {
                        radius: 9
                        color: entry.selected || entry.hovered || entry.down ? Glass.Tokens.well : "transparent"
                        border.width: entry.visualFocus ? 1.5 : entry.selected ? 1 : 0
                        border.color: entry.visualFocus ? Glass.Tokens.focus : Glass.Tokens.rule
                    }
                    contentItem: RowLayout {
                        spacing: 9
                        Image {
                            Layout.preferredWidth: 16
                            Layout.preferredHeight: 16
                            source: Glass.Tokens.icon(entry.modelData.glyph)
                            fillMode: Image.PreserveAspectFit
                            opacity: entry.selected ? 0.92 : 0.68
                        }
                        Label {
                            Layout.fillWidth: true
                            text: entry.text
                            elide: Text.ElideRight
                            color: Glass.Tokens.ink
                            font.family: Glass.Tokens.fontFamily
                            font.pixelSize: 13
                            font.weight: entry.selected ? Font.DemiBold : Font.Normal
                        }
                    }
                }
            }
            Subtle {
                Layout.fillWidth: true
                text: "No matching settings"
                visible: window.filtered.length === 0
            }
        }

        Item {
            id: detail
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: sidebar.right
            anchors.right: parent.right
            anchors.topMargin: 1
            anchors.bottomMargin: 9
            anchors.leftMargin: 15
            anchors.rightMargin: 9
            Glass.OpticalSurface {
                anchors.fill: parent
                surfaceRole: "canvas"
                radius: 18
            }
            Flickable {
                id: detailFlick
                anchors.fill: parent
                anchors.margins: 4
                contentWidth: width
                contentHeight: content.implicitHeight + 44
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                ColumnLayout {
                    id: content
                    x: 24
                    y: 21
                    width: detailFlick.width - 48
                    spacing: 12
                    Header {
                        Layout.fillWidth: true
                        text: window.selected.label
                    }
                    Loader {
                        Layout.fillWidth: true
                        sourceComponent: ({
                            appearance: appearancePane, display: displayPane, sound: soundPane,
                            network: networkPane, models: modelPane, plugins: pluginPane, about: aboutPane
                        })[window.selected.key]
                    }
                    Subtle {
                        Layout.fillWidth: true
                        text: settings.notice.text || ""
                        visible: text.length > 0
                    }
                }
            }
        }
    }

    Component {
        id: appearancePane
        ColumnLayout {
            spacing: 14
            Subtle {
                Layout.fillWidth: true
                text: "Personalize how windows and controls look on your desktop."
            }
            GroupTitle { text: "Color scheme" }
            RowLayout {
                Layout.fillWidth: true
                spacing: 9
                Repeater {
                    model: [{ code: "light", caption: "Light" }, { code: "dark", caption: "Dark" }, { code: "system", caption: "System" }]
                    delegate: Button {
                        id: choice
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 120
                        Layout.preferredHeight: 96
                        text: modelData.caption
                        Accessible.name: modelData.caption + " appearance"
                        checkable: true
                        checked: (settings.prefs.scheme || "system") === modelData.code
                        onClicked: settings.selectScheme(modelData.code)
                        hoverEnabled: true
                        background: Rectangle {
                            radius: 11
                            border.width: choice.visualFocus || choice.checked ? 1.5 : 1
                            border.color: choice.visualFocus || choice.checked ? Glass.Tokens.focus : Glass.Tokens.rule
                            color: choice.hovered ? Glass.Tokens.well : "transparent"
                        }
                        contentItem: ColumnLayout {
                            spacing: 7
                            Item {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Rectangle {
                                    anchors.fill: parent
                                    anchors.margins: 2
                                    radius: 7
                                    color: choice.modelData.code === "dark" ? "#25313d" : "#d2dbe4"
                                    clip: true
                                    Rectangle {
                                        anchors.fill: parent
                                        anchors.margins: 7
                                        radius: 5
                                        color: choice.modelData.code === "dark" ? "#384653" : "#eff3f7"
                                        Rectangle {
                                            anchors.left: parent.left
                                            anchors.top: parent.top
                                            anchors.bottom: parent.bottom
                                            width: parent.width * 0.31
                                            radius: 4
                                            color: choice.modelData.code === "light" ? "#d9e3eb" : "#526779"
                                        }
                                        Rectangle {
                                            x: parent.width * 0.43
                                            y: 10
                                            width: parent.width * 0.37
                                            height: 2
                                            radius: 1
                                            color: choice.modelData.code === "dark" ? "#b0c1cf" : "#728797"
                                        }
                                    }
                                }
                            }
                            Label {
                                Layout.alignment: Qt.AlignHCenter
                                text: choice.text
                                color: Glass.Tokens.ink
                                font.family: Glass.Tokens.fontFamily
                                font.pixelSize: 12
                                font.weight: choice.checked ? Font.DemiBold : Font.Normal
                            }
                        }
                    }
                }
            }
            App.QuietRow {
                Layout.fillWidth: true
                label: "Surface material"
                detail: (settings.materials.selected || "Solid") + " on this display"
                Picker {
                    Layout.preferredWidth: 125
                    Accessible.name: "Surface material"
                    model: ["Auto", "Liquid", "Frost", "Solid"].filter(function(name) {
                        return !!settings.materials.profiles[name].available
                    })
                    currentIndex: model.indexOf(settings.prefs.appearance || "Auto")
                    onActivated: settings.selectMaterial(currentText)
                }
            }
            App.QuietRow {
                Layout.fillWidth: true
                label: "Reduce motion"
                detail: "Prefer immediate changes to desktop animations."
                divider: false
                Switch {
                    Accessible.name: "Reduce motion"
                    checked: !!settings.prefs.reducedMotion
                    onToggled: settings.setReducedMotion(checked)
                }
            }
            Glass.ActionButton {
                Layout.alignment: Qt.AlignRight
                iconName: "refresh"
                text: "Reset appearance"
                implicitHeight: 34
                onClicked: settings.resetAppearance()
            }
        }
    }

    Component {
        id: displayPane
        ColumnLayout {
            spacing: 14
            Subtle { Layout.fillWidth: true; text: "Adjust the size of text and controls for each display." }
            Repeater {
                model: settings.screens
                delegate: App.QuietRow {
                    id: displayRow
                    required property var modelData
                    Layout.fillWidth: true
                    label: modelData.label
                    detail: "Scale text and controls"
                    Picker {
                        Layout.preferredWidth: 116
                        objectName: "displayScalePicker"
                        Accessible.name: "Display scale"
                        model: displayRow.modelData.options
                        textRole: "label"
                        valueRole: "value"
                        currentIndex: model.findIndex(function(entry) { return entry.value === displayRow.modelData.scale })
                        enabled: !settings.preview.token
                        onActivated: window.previewScale(displayRow.modelData.name, currentValue, displayRow.modelData.scale)
                    }
                }
            }
            Subtle { Layout.fillWidth: true; text: "A scale change reverts after 15 seconds unless you keep it." }
        }
    }

    Component {
        id: soundPane
        ColumnLayout {
            spacing: 14
            Subtle { Layout.fillWidth: true; text: "Adjust the system volume and choose an output." }
            App.QuietRow {
                Layout.fillWidth: true
                label: "Output"
                detail: settings.audio.name || "Default output"
                Picker {
                    Layout.preferredWidth: 154
                    visible: model.length > 1
                    Accessible.name: "Audio output"
                    model: settings.audio.outputs || []
                    textRole: "name"
                    valueRole: "id"
                    currentIndex: model.findIndex(function(sink) { return sink.active })
                    onActivated: settings.selectOutput(currentValue)
                }
            }
            App.QuietRow {
                Layout.fillWidth: true
                label: "Volume"
                detail: Math.round(volume.value) + "%"
                divider: false
                Glass.GlyphButton {
                    iconName: settings.audio.muted ? "mute" : "audio"
                    accessibleName: settings.audio.muted ? "Unmute" : "Mute"
                    iconSize: 17
                    onClicked: settings.toggleMute()
                }
                Slider {
                    id: volume
                    Layout.preferredWidth: 130
                    Accessible.name: "Output volume"
                    from: 0
                    to: 100
                    stepSize: 1
                    value: settings.audio.value || 0
                    onMoved: volumeCommit.restart()
                    Timer {
                        id: volumeCommit
                        interval: 115
                        onTriggered: settings.setVolume(Math.round(volume.value))
                    }
                }
            }
        }
    }

    Component {
        id: networkPane
        ColumnLayout {
            spacing: 14
            App.QuietRow {
                Layout.fillWidth: true
                label: settings.connectivity.stateLabel || "Network"
                detail: settings.connectivity.name || "No active connection"
                Glass.ActionButton {
                    visible: !!settings.links.networkEditor
                    text: "Manage connections"
                    onClicked: settings.openTarget("network")
                }
            }
            App.QuietRow {
                Layout.fillWidth: true
                visible: !!settings.connectivity.wifiAvailable
                label: "Wi-Fi"
                divider: false
                Switch {
                    Accessible.name: "Wi-Fi"
                    checked: !!settings.connectivity.wifiEnabled
                    onToggled: settings.setWifi(checked)
                }
            }
        }
    }
    Component {
        id: modelPane
        App.QuietRow {
            label: "Models and project access"
            detail: "Manage the model and authorized folders in Intelligence."
            divider: false
            Glass.ActionButton {
                text: "Open Intelligence"
                onClicked: settings.openTarget("models")
            }
        }
    }
    Component {
        id: pluginPane
        App.QuietRow {
            label: "Manage plugins"
            detail: "Inspect the capabilities available to installed plugins."
            divider: false
            Glass.ActionButton {
                text: "Open Plugins"
                onClicked: settings.openTarget("plugins")
            }
        }
    }
    Component {
        id: aboutPane
        ColumnLayout {
            spacing: 10
            App.QuietRow { Layout.fillWidth: true; label: "neinOS"; detail: settings.version }
            App.QuietRow { Layout.fillWidth: true; label: "Account"; detail: settings.account; divider: false }
        }
    }

    Dialog {
        id: confirmScale
        anchors.centerIn: Overlay.overlay
        modal: true
        closePolicy: Popup.NoAutoClose
        width: Math.min(388, window.width - 30)
        padding: 22
        background: Item {
            Glass.OpticalSurface { anchors.fill: parent; surfaceRole: "canvas"; radius: 20 }
        }
        contentItem: ColumnLayout {
            spacing: 14
            GroupTitle { text: "Keep the new display scale?" }
            Subtle {
                Layout.fillWidth: true
                text: "Reverting in " + (settings.preview.remaining || 0) + " seconds."
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                Glass.ActionButton { text: "Revert"; onClicked: settings.finishScale(false) }
                Glass.ActionButton {
                    id: keep
                    objectName: "keepDisplayScale"
                    text: "Keep scale"
                    primary: true
                    onClicked: settings.finishScale(true)
                }
            }
        }
        onOpened: keep.forceActiveFocus()
    }
}
