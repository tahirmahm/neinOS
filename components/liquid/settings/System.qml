import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../design" as Liquid

ApplicationWindow {
    id: window
    readonly property string mode: settings.initialMode
    property string page: settings.initialSection
    property int step: 0
    property string query: ""
    property bool hadControlFocus: false
    readonly property bool translucentChrome: ["Translucent", "Frost", "Liquid"].indexOf(settings.materials.selected) >= 0
    readonly property bool filteredChrome: compact && ["Frost", "Liquid"].indexOf(settings.materials.active) >= 0
    readonly property color filteredTile: Qt.alpha(Liquid.Tokens.surface, Liquid.Tokens.dark ? .46 : .47)
    property bool customizing: false
    readonly property var moduleTitles: ({ connections: "Connections", brightness: "Brightness", sound: "Sound", actions: "Quick actions" })
    function showModule(key) { return !settings.controlLayout.hidden.includes(key) }
    function moduleRow(key) { return settings.controlLayout.order.indexOf(key) }
    property bool restoreAfterScalePreview: false
    property bool scaleRequestInFlight: false
    property var scaleAfterMaximize: null
    property real setupLaunchOffsetX: 0
    property real setupLaunchOffsetY: 0
    readonly property bool compact: mode === "control"
    readonly property bool welcome: mode === "setup"
    readonly property bool narrow: width < 820
    // Let the compositor size a maximized Settings window at the new scale.
    readonly property bool usePreferredSize: compact || welcome || (!restoreAfterScalePreview
                                             && visibility !== Window.Maximized && visibility !== Window.FullScreen)
    readonly property var categories: [
        { key: "system", label: "System", icon: "display", words: "overview device account display appearance workstation", shown: true },
        { key: "appearance", label: "Personalization", icon: "appearance", words: "theme light dark material motion", shown: true },
        { key: "dock", label: "Desktop & Dock", icon: "workspace", words: "position alignment magnification size spacing hide", shown: true },
        { key: "display", label: "Displays", icon: "display", words: "resolution scale zoom monitor", shown: settings.screens.length > 0 },
        { key: "sound", label: "Sound", icon: "audio", words: "volume mute speaker headphones output", shown: !!settings.audio.available },
        { key: "network", label: "Network", icon: "network", words: "internet wifi connections ethernet", shown: !!settings.connectivity.available },
        { key: "models", label: "AI Workspace", icon: "intelligence", words: "intelligence searchlight models agents provider project privacy", shown: !!settings.links.models || !!settings.links.searchlight },
        { key: "plugins", label: "Plugins", icon: "plugins", words: "extensions capabilities", shown: !!settings.links.plugins },
        { key: "about", label: "About neinOS", icon: "info", words: "system version release account", shown: true }
    ]
    readonly property var matches: categories.filter(function(item) {
        return item.shown && (item.label + " " + item.words).toLowerCase().includes(query.trim().toLowerCase())
    })
    readonly property var category: categories.find(function(item) { return item.key === page }) || categories[0]

    Binding on width {
        when: window.usePreferredSize
        restoreMode: Binding.RestoreNone
        value: Math.min(window.compact ? (settings.controlLayout.wide ? 450 : Math.max(334, Math.min(398, Math.round(Screen.width * .245)))) : window.welcome ? Math.min(680, Math.max(420, window.Screen.width - window.setupLaunchOffsetX - 18)) : 960,
                        Math.max(328, window.Screen.width * 0.80))
    }
    Binding on height {
        when: window.usePreferredSize
        restoreMode: Binding.RestoreNone
        value: Math.min(window.compact ? 116 + (window.customizing ? moduleEditor.implicitHeight : controlBody.implicitHeight) + (controlNotice.visible ? controlNotice.implicitHeight + 12 : 0)
                        : window.welcome ? Math.min(360, Math.max(220, window.Screen.height - window.setupLaunchOffsetY - 86)) : 635,
                        Math.max(window.welcome ? 220 : 300, window.Screen.height * (window.welcome ? 0.50 : 0.74)))
    }
    minimumWidth: compact ? 318 : welcome ? 420 : 590
    minimumHeight: compact ? 220 : welcome ? 220 : 360
    flags: welcome ? Qt.Window : Qt.Window | Qt.FramelessWindowHint
    title: compact ? "Control Centre" : welcome ? "Setup" : "neinOS KERN — Settings"
    visible: true
    color: welcome ? Liquid.Tokens.background : "transparent"
    readonly property int frameRadius: visibility === Window.Maximized ? 0 : 24
    background: Rectangle {
        visible: !window.welcome && !window.compact
        radius: window.frameRadius
        color: Liquid.Tokens.surface
        border.color: Liquid.Tokens.divider
    }
    font.family: Liquid.Tokens.fontFamily
    palette.window: Liquid.Tokens.background
    palette.base: Liquid.Tokens.surface
    palette.windowText: Liquid.Tokens.text
    palette.text: Liquid.Tokens.text
    palette.button: Liquid.Tokens.surface
    palette.buttonText: Liquid.Tokens.text
    palette.highlight: Liquid.Tokens.focus
    palette.highlightedText: Liquid.Tokens.surface

    function updateTokens() {
        Liquid.Tokens.scheme = settings.prefs.scheme || "system"
        Liquid.Tokens.material = settings.materials.selected || "Solid"
        Liquid.Tokens.reducedMotion = !!settings.prefs.reducedMotion
    }

    function ensureSection() {
        if (window.query.length && matches.length && !matches.some(function(entry) { return entry.key === page }))
            page = matches[0].key
    }

    function previewDisplayScale(output, target, previous) {
        if (window.scaleRequestInFlight || target === previous)
            return
        window.scaleRequestInFlight = true
        if (!window.welcome && !window.compact && target > previous && window.visibility === Window.Windowed) {
            window.restoreAfterScalePreview = true
            window.scaleAfterMaximize = { output: output, target: target, oldWidth: window.width, oldHeight: window.height }
            window.showMaximized()
            maximizeTimeout.start()
            return
        }
        settings.previewScale(output, target)
    }

    // Wayland acknowledges maximize with a configure. QWindow can announce the
    // requested state before the client has resized and submitted that frame.
    onFrameSwapped: {
        if (window.scaleAfterMaximize && window.visibility === Window.Maximized
                && (window.width !== window.scaleAfterMaximize.oldWidth || window.height !== window.scaleAfterMaximize.oldHeight
                    || window.width >= Screen.desktopAvailableWidth - 2) && !settledScale.running)
            settledScale.start()
    }
    Timer {
        id: settledScale
        interval: 200
        onTriggered: {
            const request = window.scaleAfterMaximize
            if (request) {
                window.scaleAfterMaximize = null
                maximizeTimeout.stop()
                settings.previewScale(request.output, request.target)
            }
        }
    }
    Timer {
        id: maximizeTimeout
        interval: 30000
        onTriggered: {
            if (window.scaleAfterMaximize) {
                window.scaleAfterMaximize = null
                settings.cancelScalePreparation()
            }
        }
    }

    Component.onCompleted: {
        // A live output change resizes, but does not reposition, a Wayland window.
        // Retain room for the original centred placement and the dock reserve.
        if (window.welcome) {
            window.setupLaunchOffsetX = Math.max(0, (Screen.width - window.width) / 2)
            window.setupLaunchOffsetY = Math.max(0, (Screen.height - window.height) / 2)
        }
        updateTokens()
    }
    onActiveChanged: {
        if (window.compact) {
            if (window.active) window.hadControlFocus = true
            else if (window.hadControlFocus && !settings.controlLayout.pinned && !window.customizing && !confirmPower.opened) window.close()
        }
    }
    Connections {
        target: settings
        function onPrefsChanged() { window.updateTokens() }
        function onMaterialsChanged() { window.updateTokens() }
        function onPreviewChanged() {
            if (settings.preview.token && !confirmScale.opened)
                confirmScale.open()
            if (!settings.preview.token && confirmScale.opened)
                confirmScale.close()
        }
        function onScalePreviewFinished(kept) {
            window.scaleRequestInFlight = false
            if (window.restoreAfterScalePreview && !kept && window.visible && window.visibility === Window.Maximized)
                window.showNormal()
            window.restoreAfterScalePreview = false
        }
    }
    onClosing: if (settings.preview.token) settings.finishScale(false)
    Shortcut { sequence: "Esc"; enabled: window.compact && !confirmScale.opened && !confirmPower.opened; onActivated: window.close() }
    Shortcut { sequence: "Esc"; enabled: confirmScale.opened; onActivated: settings.finishScale(false) }
    Shortcut { sequence: "Ctrl+F"; enabled: !window.compact && !window.welcome; onActivated: search.forceActiveFocus() }

    NativeDialogs.FileDialog {
        id: wallpaperPicker
        title: "Choose wallpaper"
        nameFilters: ["Images (*.jpg *.jpeg *.png *.webp)"]
        onAccepted: settings.selectWallpaper(selectedFile)
    }

    component DisplayText: Label {
        color: Liquid.Tokens.text
        font.family: Liquid.Tokens.fontFamily
        font.pixelSize: Liquid.Tokens.bodySize
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component SubtleText: DisplayText {
        color: Liquid.Tokens.secondary
        font.pixelSize: 13
    }
    component Rule: Rectangle {
        implicitHeight: 1
        Layout.fillWidth: true
        color: Liquid.Tokens.divider
    }
    component Tile: Rectangle {
        radius: 16
        color: window.filteredChrome ? window.filteredTile : Liquid.Tokens.surface
        border.width: 1
        border.color: Liquid.Tokens.divider
        Layout.fillWidth: true
        implicitHeight: 78
    }
    component Picker: ComboBox {
        id: picker
        implicitHeight: Liquid.Tokens.controlHeight
        leftPadding: 12
        rightPadding: 32
        hoverEnabled: true
        indicator: Image {
            x: picker.width - 24
            y: (picker.height - height) / 2
            width: 14; height: 14
            source: Liquid.Tokens.icon("arrow-down")
            fillMode: Image.PreserveAspectFit
        }
        contentItem: Label {
            text: picker.displayText
            color: Liquid.Tokens.text
            font.family: Liquid.Tokens.fontFamily
            font.pixelSize: 14
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 11
            color: picker.pressed ? Liquid.Tokens.pressed : picker.hovered ? Liquid.Tokens.hover : Liquid.Tokens.surface
            border.width: picker.visualFocus ? 2 : 1
            border.color: picker.visualFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
        }
    }
    component ChromeIcon: Liquid.IconButton {
        background.opacity: window.filteredChrome && !hovered && !down && !visualFocus ? .6 : 1
    }
    component QuickTile: AbstractButton {
        id: quick
        required property string detail
        required property string pictogram
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredHeight: 62
        padding: 10
        focusPolicy: Qt.StrongFocus
        hoverEnabled: true
        Accessible.name: text + ", " + detail
        background: Rectangle {
            radius: 19
            color: quick.down ? Liquid.Tokens.pressed : quick.hovered ? Liquid.Tokens.hover
                                : window.filteredChrome ? window.filteredTile
                                : window.compact && window.translucentChrome ? Qt.alpha(Liquid.Tokens.surface, .91) : Liquid.Tokens.surface
            border.width: quick.visualFocus ? 2 : 1
            border.color: quick.visualFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
        }
        contentItem: RowLayout {
            spacing: 9
            Image {
                Layout.preferredWidth: 22; Layout.preferredHeight: 22
                source: quick.pictogram === "bluetooth" ? Qt.resolvedUrl(Liquid.Tokens.dark ? "bluetooth-light.svg" : "bluetooth-dark.svg") : Liquid.Tokens.icon(quick.pictogram)
                fillMode: Image.PreserveAspectFit
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                DisplayText {
                    Layout.fillWidth: true; text: quick.text; font.weight: Font.DemiBold
                    font.pixelSize: 14; wrapMode: Text.NoWrap; elide: Text.ElideRight
                }
                SubtleText {
                    Layout.fillWidth: true; text: quick.detail; wrapMode: Text.NoWrap; elide: Text.ElideRight
                }
            }
        }
    }

    component SectionTitle: DisplayText {
        Layout.fillWidth: true
        font.pixelSize: 17
        font.weight: Font.DemiBold
    }
    component Confirmation: Dialog {
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(window.width - 32, 404)
        standardButtons: Dialog.NoButton
        background: Item {
            Liquid.ContinuousSurface {
                anchors.fill: parent
                radius: 24
                fillColor: Liquid.Tokens.surface
                rimColor: Liquid.Tokens.divider
            }
        }
    }

    Component {
        id: systemContent
        ColumnLayout {
            spacing: 16
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 116
                color: Liquid.Tokens.surface
                clip: true
                Image {
                    anchors.fill: parent
                    horizontalAlignment: Image.AlignRight
                    source: settings.wallpaper
                    fillMode: Image.PreserveAspectCrop
                    verticalAlignment: Image.AlignVCenter
                }
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Liquid.Tokens.surface }
                        GradientStop { position: 0.45; color: Liquid.Tokens.surface }
                        GradientStop { position: 1.0; color: "transparent" }
                    }
                }
                ColumnLayout {
                    anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16; spacing: 4
                    DisplayText { text: "neinOS KERN"; font.weight: Font.Bold; font.pixelSize: 24 }
                    SubtleText { text: settings.account }
                }
            }
            SectionTitle { text: "Display" }
            Tile {
                implicitHeight: systemDisplay.implicitHeight + 20
                ColumnLayout {
                    id: systemDisplay
                    anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 16
                    Loader { Layout.fillWidth: true; sourceComponent: displayContent }
                }
            }
            SectionTitle { text: "Personalization" }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    model: [{ key: "light", label: "Light" }, { key: "system", label: "Auto" }, { key: "dark", label: "Dark" }]
                    delegate: Liquid.ActionButton {
                        required property var modelData
                        Layout.fillWidth: true; text: modelData.label
                        approval: (settings.prefs.scheme || "system") === modelData.key
                        onClicked: settings.selectScheme(modelData.key)
                    }
                }
            }
            Liquid.ActionButton {
                text: "Appearance settings"; iconName: "appearance"; onClicked: window.page = "appearance"
            }
        }
    }

    Component {
        id: appearanceContent
        ColumnLayout {
            spacing: 16
            Tile {
                implicitHeight: sample.implicitHeight + 36
                RowLayout {
                    id: sample
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 16
                    Rectangle {
                        Layout.preferredWidth: 46
                        Layout.preferredHeight: 46
                        radius: 14
                        color: Liquid.Tokens.background
                        Image {
                            anchors.centerIn: parent
                            width: 25; height: 25
                            source: Liquid.Tokens.icon("mark")
                            fillMode: Image.PreserveAspectFit
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        DisplayText { Layout.fillWidth: true; text: "Live appearance"; font.weight: Font.DemiBold }
                        SubtleText { Layout.fillWidth: true; text: (settings.materials.selected || "Solid") + " surfaces" }
                    }
                }
            }
            SectionTitle { text: "Wallpaper" }
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Image {
                    Layout.preferredWidth: window.narrow ? 86 : 120; Layout.preferredHeight: 68
                    source: settings.wallpaper; fillMode: Image.PreserveAspectCrop
                }
                Liquid.ActionButton { text: "Choose image…"; iconName: "files"; onClicked: wallpaperPicker.open() }
                Liquid.IconButton { text: "Restore default wallpaper"; iconName: "refresh"; available: !!settings.prefs.wallpaper; onClicked: settings.restoreWallpaper() }
            }
            DisplayText { text: "Colour scheme"; font.weight: Font.DemiBold }
            RowLayout {
                spacing: 8
                Layout.fillWidth: true
                Repeater {
                    model: [{ key: "light", label: "Light" }, { key: "dark", label: "Dark" }, { key: "system", label: "System" }]
                    delegate: Liquid.ActionButton {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.label
                        primary: (settings.prefs.scheme || "system") === modelData.key
                        onClicked: settings.selectScheme(modelData.key)
                    }
                }
            }
            Rule { }
            DisplayText { text: "Surface material"; font.weight: Font.DemiBold }
            GridLayout {
                columns: window.narrow ? 2 : 3
                Layout.fillWidth: true
                columnSpacing: 8; rowSpacing: 8
                Repeater {
                    model: settings.materials.profiles.Translucent ? ["Auto", "Solid", "Translucent", "Frost", "Liquid"] : ["Auto", "Solid", "Frost", "Liquid"]
                    delegate: Liquid.ActionButton {
                        required property string modelData
                        Layout.fillWidth: true
                        text: modelData
                        available: settings.materials.profiles[modelData].available
                        primary: available && (settings.prefs.appearance || "Auto") === modelData
                        onClicked: settings.selectMaterial(modelData)
                    }
                }
            }
            SubtleText {
                Layout.fillWidth: true
                text: {
                    const profiles = settings.materials.profiles
                    const unavailable = ["Frost", "Liquid"].filter(name => !profiles[name].available)
                    if (unavailable.length === 2 && profiles.Frost.reason === profiles.Liquid.reason)
                        return "Frost and Liquid require compositor effects. This session uses Solid."
                    if (unavailable.length)
                        return unavailable.map(name => name + " is unavailable. " + profiles[name].reason).join(" ")
                    return (profiles[settings.prefs.appearance] || profiles.Auto).reason
                }
            }
            Rule { }
            Liquid.ControlRow {
                Layout.fillWidth: true
                title: "Reduce motion"
                description: "Use shorter or immediate transitions across the desktop."
                control: Switch {
                    Accessible.name: "Reduce motion"
                    checked: !!settings.prefs.reducedMotion
                    onToggled: settings.setReducedMotion(checked)
                }
            }
            Liquid.ActionButton { text: "Reset appearance"; iconName: "refresh"; onClicked: settings.resetAppearance() }
        }
    }

    Component {
        id: dockContent
        ColumnLayout {
            spacing: 12
            Repeater {
                model: [{ key: "size", label: "Icon size", options: ["Automatic", "Small", "Medium", "Large", "Extra large"], values: [0,40,48,56,68] },
                        { key: "spacing", label: "Spacing", options: ["Automatic", "4 px", "8 px", "12 px", "16 px", "20 px"], values: [0,4,8,12,16,20] },
                        { key: "position", label: "Alignment", options: ["Left", "Center", "Right"], values: [0,1,2] }]
                delegate: Liquid.ControlRow {
                    id: dockRow
                    required property var modelData
                    Layout.fillWidth: true; title: modelData.label
                    control: Picker {
                        Accessible.name: dockRow.title; model: dockRow.modelData.options
                        currentIndex: {
                            const prefs = settings.prefs.dock || {}
                            if (dockRow.modelData.key === "position") return ["left","center","right"].indexOf(prefs.position || "center")
                            return Math.max(0, dockRow.modelData.values.indexOf(prefs[dockRow.modelData.key] || 0))
                        }
                        onActivated: settings.chooseDock(dockRow.modelData.key, dockRow.modelData.values[currentIndex])
                    }
                }
            }
            Liquid.ControlRow {
                Layout.fillWidth: true; title: "Magnify icons"
                control: Switch { text: ""; Accessible.name: "Magnify icons"; checked: (settings.prefs.dock || {}).magnify !== false; onToggled: settings.chooseDock("magnify", checked ? 1 : 0) }
            }
            Liquid.ControlRow {
                Layout.fillWidth: true; title: "Automatically hide the dock"
                control: Switch { text: ""; Accessible.name: "Automatically hide the dock"; checked: !!(settings.prefs.dock || {}).autoHide; onToggled: settings.chooseDock("autoHide", checked ? 1 : 0) }
            }
        }
    }

    Component {
        id: displayContent
        ColumnLayout {
            spacing: 16
            Repeater {
                model: settings.screens
                delegate: Liquid.ControlRow {
                    id: displayRow
                    required property var modelData
                    Layout.fillWidth: true
                    title: modelData.label
                    description: "Scale text and controls"
                    iconName: "display"
                    control: Picker {
                        Accessible.name: "Display scale"
                        model: displayRow.modelData.options
                        textRole: "label"
                        valueRole: "value"
                        currentIndex: model.findIndex(function(option) { return option.value === displayRow.modelData.scale })
                        enabled: !window.scaleRequestInFlight && !settings.preview.token
                        onActivated: {
                            const requested = currentValue
                            currentIndex = Qt.binding(function() {
                                return model.findIndex(function(option) { return option.value === displayRow.modelData.scale })
                            })
                            window.previewDisplayScale(displayRow.modelData.name, requested, displayRow.modelData.scale)
                        }
                    }
                }
            }
            SubtleText {
                Layout.fillWidth: true
                text: settings.screens.length > 0
                    ? "Display changes revert after 15 seconds unless you keep them."
                    : "Display scaling controls are unavailable in this session."
            }
        }
    }

    Component {
        id: soundContent
        ColumnLayout {
            spacing: window.compact ? 10 : 14
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Image {
                    Layout.preferredWidth: 20; Layout.preferredHeight: 20
                    source: Liquid.Tokens.icon(settings.audio.muted ? "mute" : "audio")
                    fillMode: Image.PreserveAspectFit
                }
                ColumnLayout {
                    spacing: 1
                    Layout.fillWidth: true
                    DisplayText {
                        Layout.fillWidth: true
                        text: "Sound"
                        font.weight: Font.DemiBold
                    }
                    SubtleText {
                        Layout.fillWidth: true
                        text: settings.audio.available ? settings.audio.name
                            : (settings.audio.reason || "Checking sound…")
                    }
                }
                Liquid.IconButton {
                    visible: !!settings.audio.available
                    text: settings.audio.muted ? "Unmute" : "Mute"
                    iconName: settings.audio.muted ? "mute" : "audio"
                    onClicked: settings.toggleMute()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                visible: !!settings.audio.available
                spacing: 8
                Slider {
                    id: volume
                    Layout.fillWidth: true
                    Accessible.name: "Output volume"
                    from: 0; to: 100; stepSize: 1
                    value: settings.audio.value || 0
                    onMoved: volumeUpdate.restart()
                    Timer {
                        id: volumeUpdate
                        interval: 150; repeat: false
                        onTriggered: settings.setVolume(Math.round(volume.value))
                    }
                    background: Rectangle {
                        x: volume.leftPadding
                        y: volume.topPadding + (volume.availableHeight - height) / 2
                        width: volume.availableWidth; height: 8
                        radius: height / 2; color: Liquid.Tokens.divider
                        Rectangle {
                            width: parent.width * volume.visualPosition
                            height: parent.height; radius: parent.radius
                            color: Liquid.Tokens.text
                        }
                    }
                    handle: Rectangle {
                        x: volume.leftPadding + volume.visualPosition * (volume.availableWidth - width)
                        y: volume.topPadding + volume.availableHeight / 2 - height / 2
                        width: 20; height: 20; radius: 10
                        color: Liquid.Tokens.surface
                        border.width: volume.activeFocus ? 2 : 1
                        border.color: volume.activeFocus ? Liquid.Tokens.focus : Liquid.Tokens.secondary
                    }
                }
                SubtleText {
                    Layout.preferredWidth: 42
                    horizontalAlignment: Text.AlignRight
                    text: Math.round(volume.value) + "%"
                }
            }
            Picker {
                Layout.fillWidth: true
                visible: !!settings.audio.available && (settings.audio.outputs || []).length > 1
                Accessible.name: "Sound output"
                model: settings.audio.outputs || []
                textRole: "name"
                valueRole: "id"
                currentIndex: model.findIndex(function(entry) { return entry.active })
                onActivated: settings.selectOutput(currentValue)
            }
        }
    }

    Component {
        id: networkContent
        ColumnLayout {
            spacing: 10
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Image {
                    Layout.preferredWidth: 20; Layout.preferredHeight: 20
                    source: Liquid.Tokens.icon("network")
                    fillMode: Image.PreserveAspectFit
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    DisplayText { Layout.fillWidth: true; text: "Connections"; font.weight: Font.DemiBold }
                    SubtleText {
                        Layout.fillWidth: true
                        text: settings.connectivity.available
                            ? (settings.connectivity.name ? settings.connectivity.name + " · " : "")
                              + settings.connectivity.stateLabel
                            : (settings.connectivity.reason || "Network status is being checked.")
                    }
                }
                Switch {
                    visible: !!settings.connectivity.wifiAvailable
                    checked: !!settings.connectivity.wifiEnabled
                    text: "Wi-Fi"
                    Accessible.name: "Wi-Fi radio"
                    onToggled: settings.setWifi(checked)
                }
            }
            Liquid.ActionButton {
                visible: !window.compact && settings.links.networkEditor && !!settings.connectivity.available
                text: "Manage connections"
                iconName: "network"
                onClicked: settings.openTarget("network")
            }
        }
    }

    Component {
        id: modelsContent
        ColumnLayout {
            spacing: 12
            Liquid.ActionButton {
                visible: !!settings.links.searchlight
                text: "Open Searchlight"; iconName: "mark"
                onClicked: settings.openTarget("command")
            }
            Liquid.ActionButton {
                visible: !!settings.links.searchlight
                text: "Synthesis models"; iconName: "model"
                onClicked: settings.openTarget("kern-models")
            }
            Liquid.ActionButton {
                visible: !!settings.links.models
                text: "Intelligence model and projects"; iconName: "intelligence"
                onClicked: settings.openTarget("models")
            }
            SubtleText {
                visible: !settings.links.models && !settings.links.searchlight
                Layout.fillWidth: true; text: "Model Settings are unavailable in this session."
            }
        }
    }

    Component {
        id: pluginsContent
        ColumnLayout {
            spacing: 12
            SubtleText { Layout.fillWidth: true; text: "Review supported plugins and the permissions they request." }
            Liquid.ActionButton { text: "Open Plugin Manager"; iconName: "plugins"; onClicked: settings.openTarget("plugins") }
        }
    }

    Component {
        id: aboutContent
        ColumnLayout {
            spacing: 14
            Image {
                source: Liquid.Tokens.icon("mark")
                sourceSize.width: 52; sourceSize.height: 52
                Layout.preferredWidth: 52; Layout.preferredHeight: 52
            }
            DisplayText { text: "neinOS " + settings.version; font.weight: Font.DemiBold }
            SubtleText { Layout.fillWidth: true; text: "Local account  ·  " + settings.account }
        }
    }

    Component {
        id: welcomeContent
        ColumnLayout {
            spacing: 16
            SubtleText {
                Layout.fillWidth: true
                text: "You are using the local session for " + settings.account + ". Choose an appearance to get started."
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: [{ key: "light", label: "Light" }, { key: "dark", label: "Dark" }, { key: "system", label: "System" }]
                    delegate: Liquid.ActionButton {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.label
                        primary: (settings.prefs.scheme || "system") === modelData.key
                        onClicked: settings.selectScheme(modelData.key)
                    }
                }
            }
        }
    }

    Item {
        id: titlebar
        visible: !window.compact && !window.welcome
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        height: 40
        MouseArea {
            anchors.fill: parent
            onPressed: window.startSystemMove()
            onDoubleClicked: window.visibility === Window.Maximized ? window.showNormal() : window.showMaximized()
        }
        Row {
            anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 2
            Repeater {
                model: [{ label: "Close", glyph: "×" }, { label: "Minimize", glyph: "−" }, { label: "Maximize", glyph: "+" }]
                delegate: AbstractButton {
                    id: caption
                    required property var modelData
                    width: 23; height: 30; hoverEnabled: true; focusPolicy: Qt.StrongFocus
                    Accessible.name: modelData.label
                    ToolTip.visible: hovered; ToolTip.text: modelData.label; ToolTip.delay: 450
                    onClicked: {
                        if (modelData.label === "Close") window.close()
                        else if (modelData.label === "Minimize") window.showMinimized()
                        else if (window.visibility === Window.Maximized) window.showNormal()
                        else window.showMaximized()
                    }
                    background: Item {
                        Rectangle {
                            anchors.centerIn: parent; width: 13; height: 13; radius: 7
                            color: caption.hovered || caption.visualFocus ? Liquid.Tokens.text : Liquid.Tokens.secondary
                            Label {
                                anchors.centerIn: parent; text: caption.modelData.glyph; color: Liquid.Tokens.surface
                                font.pixelSize: 11; visible: caption.hovered || caption.visualFocus
                            }
                        }
                    }
                }
            }
        }
        DisplayText {
            anchors.centerIn: parent; text: window.title; font.pixelSize: 14; font.weight: Font.DemiBold
        }
        Rule { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1 }
    }

    RowLayout {
        visible: !window.compact && !window.welcome
        anchors.fill: parent
        anchors.topMargin: titlebar.height
        anchors.margins: 1
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: narrow ? 184 : 208
            bottomLeftRadius: window.frameRadius
            color: Liquid.Tokens.hover
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16
                RowLayout {
                    spacing: 10
                    Layout.topMargin: 4
                    Image {
                        Layout.preferredWidth: 23; Layout.preferredHeight: 23
                        source: Liquid.Tokens.icon("mark")
                        fillMode: Image.PreserveAspectFit
                    }
                    DisplayText { text: "Settings"; font.pixelSize: Liquid.Tokens.headingSize; font.weight: Font.DemiBold }
                }
                TextField {
                    id: search
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    placeholderText: "Search settings"
                    Accessible.name: "Search settings"
                    text: window.query
                    leftPadding: 12
                    color: Liquid.Tokens.text
                    placeholderTextColor: Liquid.Tokens.secondary
                    onTextEdited: { window.query = text; window.ensureSection() }
                    onAccepted: if (window.matches.length) window.page = window.matches[0].key
                    background: Rectangle {
                        radius: 10
                        color: Liquid.Tokens.surface
                        border.width: search.activeFocus ? 2 : 1
                        border.color: search.activeFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
                    }
                }
                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: availableWidth
                    clip: true
                    ColumnLayout {
                        width: parent.width
                        spacing: 4
                        Repeater {
                            model: window.matches
                            delegate: ItemDelegate {
                                id: entry
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: 42
                                highlighted: window.page === modelData.key
                                text: modelData.label
                                Accessible.name: text
                                Accessible.selected: highlighted
                                onClicked: window.page = modelData.key
                                background: Rectangle {
                                    radius: 11
                                    color: entry.highlighted ? "#FFD200" : entry.hovered ? Liquid.Tokens.pressed : "transparent"
                                    border.width: entry.visualFocus ? 2 : entry.highlighted ? 1 : 0
                                    border.color: entry.visualFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
                                }
                                contentItem: RowLayout {
                                    spacing: 10
                                    Image {
                                        Layout.preferredWidth: 18; Layout.preferredHeight: 18
                                        source: Liquid.Tokens.icon(entry.modelData.icon, entry.highlighted || !Liquid.Tokens.dark ? "dark" : "light")
                                        fillMode: Image.PreserveAspectFit
                                    }
                                    DisplayText {
                                        Layout.fillWidth: true
                                        text: entry.text
                                        color: entry.highlighted ? "#0B0B0B" : Liquid.Tokens.text
                                        font.pixelSize: 14
                                        font.weight: entry.highlighted ? Font.DemiBold : Font.Normal
                                        wrapMode: Text.NoWrap; elide: Text.ElideRight
                                    }
                                }
                            }
                        }
                        SubtleText { visible: !window.matches.length; text: "No settings found"; Layout.fillWidth: true }
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 24
            spacing: 16
            DisplayText {
                Layout.fillWidth: true
                text: window.category.label
                font.pixelSize: Liquid.Tokens.titleSize
                font.weight: Font.DemiBold
            }
            Rule { }
            ScrollView {
                id: detail
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                Loader {
                    width: detail.availableWidth - 4
                    sourceComponent: ({ system: systemContent, dock: dockContent, appearance: appearanceContent, display: displayContent,
                                       sound: soundContent, network: networkContent, models: modelsContent,
                                       plugins: pluginsContent, about: aboutContent })[window.category.key]
                }
            }
            Liquid.StatusLine {
                Layout.fillWidth: true
                visible: !!settings.notice.text
                text: settings.notice.text || ""
                kind: settings.notice.kind || "info"
            }
        }
    }

    Liquid.Panel {
        visible: window.compact
        anchors.fill: parent
        anchors.margins: 2
        padding: 16
        radius: 36
        backgroundColor: window.filteredChrome ? Qt.alpha(Liquid.Tokens.dark ? "#1a1a1c" : "#e4e4e7", Liquid.Tokens.dark ? .68 : .63)
                         : window.translucentChrome
                         ? Qt.alpha(Liquid.Tokens.background, 0.85) : Liquid.Tokens.background
        rimColor: window.filteredChrome ? Qt.alpha(Liquid.Tokens.surface, .65) : Liquid.Tokens.surface
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Image {
                    Layout.preferredWidth: 21; Layout.preferredHeight: 21
                    source: Liquid.Tokens.icon("mark"); fillMode: Image.PreserveAspectFit
                }
                DisplayText {
                    Layout.fillWidth: true
                    text: "Control Centre"
                    font.pixelSize: Liquid.Tokens.headingSize
                    font.weight: Font.DemiBold
                }
                ChromeIcon { text: window.customizing ? "Done" : "Customize modules"; iconName: window.customizing ? "check" : "settings"; onClicked: window.customizing = !window.customizing }
                ChromeIcon { text: "Close"; iconName: "close"; onClicked: window.close() }
            }
            Rule { }
            ScrollView {
                id: controls
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                Item {
                    width: controls.availableWidth
                    implicitHeight: window.customizing ? moduleEditor.implicitHeight : controlBody.implicitHeight
                ColumnLayout {
                    id: moduleEditor
                    visible: window.customizing
                    width: controls.availableWidth
                    spacing: 6
                    Repeater {
                        model: settings.controlLayout.order
                        delegate: RowLayout {
                            required property string modelData
                            required property int index
                            Layout.fillWidth: true; spacing: 4
                            CheckBox {
                                Layout.fillWidth: true; text: window.moduleTitles[parent.modelData]
                                checked: window.showModule(parent.modelData)
                                onClicked: settings.changeModule(parent.modelData, "toggle")
                            }
                            ChromeIcon { text: "Move " + window.moduleTitles[parent.modelData] + " up"; iconName: "arrow-up"; available: parent.index > 0; onClicked: settings.changeModule(parent.modelData, "up") }
                            ChromeIcon { text: "Move " + window.moduleTitles[parent.modelData] + " down"; iconName: "arrow-down"; available: parent.index < settings.controlLayout.order.length - 1; onClicked: settings.changeModule(parent.modelData, "down") }
                        }
                    }
                    CheckBox { text: "Keep panel open"; checked: !!settings.controlLayout.pinned; onClicked: settings.changeModule("pinned", "toggle") }
                    CheckBox { text: "Wide panel"; checked: !!settings.controlLayout.wide; onClicked: settings.changeModule("wide", "toggle") }
                    Liquid.ActionButton { text: "Restore defaults"; iconName: "refresh"; onClicked: settings.changeModule("defaults", "restore") }
                }
                GridLayout {
                    id: controlBody
                    visible: !window.customizing
                    columns: 1
                    width: controls.availableWidth
                    rowSpacing: 10
                    GridLayout {
                        Layout.row: window.moduleRow("connections")
                        visible: window.showModule("connections")
                        Layout.fillWidth: true
                        columns: 2; columnSpacing: 8; rowSpacing: 8
                        QuickTile {
                            text: settings.connectivity.wifiAvailable ? "Wi-Fi" : "Network"
                            detail: settings.connectivity.wifiAvailable
                                ? (settings.connectivity.wifiEnabled ? settings.connectivity.wifiName || "On" : "Off")
                                : settings.connectivity.name || settings.connectivity.stateLabel || "Unavailable"
                            pictogram: "network"
                            enabled: !!settings.connectivity.wifiAvailable || !!settings.links.networkEditor
                            onClicked: settings.connectivity.wifiAvailable
                                ? settings.setWifi(!settings.connectivity.wifiEnabled) : settings.openTarget("network")
                        }
                        QuickTile {
                            text: "Bluetooth"; pictogram: "bluetooth"
                            enabled: !!settings.bluetoothRadio.available
                            detail: enabled ? (settings.bluetoothRadio.enabled ? "On" : "Off") : "No adapter"
                            onClicked: settings.setBluetooth(!settings.bluetoothRadio.enabled)
                        }
                        QuickTile {
                            text: "Focus"; pictogram: "night"
                            enabled: !!settings.notifications.available
                            detail: enabled ? (settings.notifications.quiet ? "Do not disturb" : "Off") : "Unavailable"
                            onClicked: settings.setQuiet(!settings.notifications.quiet)
                        }
                        QuickTile {
                            text: "Appearance"; pictogram: "appearance"
                            detail: Liquid.Tokens.dark ? "Dark" : "Light"
                            onClicked: settings.selectScheme(Liquid.Tokens.dark ? "light" : "dark")
                        }
                    }
                    Tile {
                        Layout.row: window.moduleRow("brightness")
                        visible: window.showModule("brightness") && !!settings.brightness.available
                        implicitHeight: 66
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 12; spacing: 8
                            DisplayText { text: "Brightness" }
                            Slider {
                                id: backlight
                                Layout.fillWidth: true; Accessible.name: "Display brightness"
                                from: 1; to: 100; stepSize: 1
                                value: settings.brightness.value || 1
                                onMoved: backlightUpdate.restart()
                                Timer { id: backlightUpdate; interval: 150; onTriggered: settings.setBrightness(Math.round(backlight.value)) }
                            }
                        }
                    }
                    Tile {
                        Layout.row: window.moduleRow("sound")
                        visible: window.showModule("sound")
                        implicitHeight: controlSound.implicitHeight + 24
                        Loader {
                            id: controlSound
                            anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                            anchors.margins: 12; sourceComponent: soundContent
                        }
                    }
                    RowLayout {
                        Layout.row: window.moduleRow("actions")
                        visible: window.showModule("actions")
                        Layout.fillWidth: true; spacing: 8
                        ChromeIcon { Layout.fillWidth: true; text: "Display settings"; iconName: "display"; onClicked: settings.openTarget("display") }
                        ChromeIcon { Layout.fillWidth: true; text: "Sound output"; available: !!settings.audio.available; iconName: "audio"; onClicked: settings.openTarget("sound") }
                        ChromeIcon { Layout.fillWidth: true; text: "Searchlight"; iconName: "mark"; available: !!settings.links.searchlight; onClicked: settings.openTarget("command") }
                        ChromeIcon { Layout.fillWidth: true; text: "Settings"; iconName: "settings"; onClicked: settings.openTarget("settings") }
                        ChromeIcon { Layout.fillWidth: true; visible: settings.powerAvailable; text: "Shut down…"; iconName: "power"; onClicked: confirmPower.open() }
                    }
                }
                }
            }
            Liquid.StatusLine {
                id: controlNotice
                Layout.fillWidth: true
                visible: !!settings.notice.text
                text: settings.notice.text || ""
                kind: settings.notice.kind || "info"
            }
        }
    }

    Repeater {
        model: !window.compact && !window.welcome && window.visibility === Window.Windowed ? [
            Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge,
            Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge
        ] : []
        delegate: MouseArea {
            required property int modelData
            readonly property bool atLeft: !!(modelData & Qt.LeftEdge)
            readonly property bool atRight: !!(modelData & Qt.RightEdge)
            readonly property bool atTop: !!(modelData & Qt.TopEdge)
            readonly property bool atBottom: !!(modelData & Qt.BottomEdge)
            readonly property bool corner: (atLeft || atRight) && (atTop || atBottom)
            x: atRight ? window.width - width : 0
            y: atBottom ? window.height - height : 0
            width: atLeft || atRight ? (corner ? 12 : 4) : window.width
            height: atTop || atBottom ? (corner ? 12 : 4) : window.height
            cursorShape: corner ? ((atLeft && atTop) || (atRight && atBottom) ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor)
                                : atLeft || atRight ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: window.startSystemResize(modelData)
        }
    }

    ColumnLayout {
        visible: window.welcome
        anchors.fill: parent
        anchors.margins: 28
        spacing: 16
        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Image {
                Layout.preferredWidth: 30; Layout.preferredHeight: 30
                source: Liquid.Tokens.icon("mark")
                fillMode: Image.PreserveAspectFit
            }
            DisplayText {
                Layout.fillWidth: true
                text: ["Welcome to neinOS", "Your display", "Connections", "Optional intelligence"][step]
                font.pixelSize: Liquid.Tokens.titleSize
                font.weight: Font.DemiBold
            }
        }
        Rule { }
        ScrollView {
            id: onboarding
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: onboarding.availableWidth
                spacing: 14
                Loader {
                    Layout.fillWidth: true
                    sourceComponent: [welcomeContent, displayContent, networkContent, modelsContent][step]
                }
            }
        }
        Liquid.StatusLine {
            Layout.fillWidth: true
            visible: !!settings.notice.text
            text: settings.notice.text || ""
            kind: settings.notice.kind || "info"
        }
        RowLayout {
            Layout.fillWidth: true
            Liquid.ActionButton {
                visible: step > 0
                text: "Back"
                onClicked: step -= 1
            }
            Item { Layout.fillWidth: true }
            Liquid.ActionButton {
                visible: step < 3
                text: "Open desktop"
                onClicked: { if (settings.completeSetup()) window.close() }
            }
            Liquid.ActionButton {
                text: step === 3 ? "Start using neinOS" : "Continue"
                primary: true
                onClicked: {
                    if (step < 3) step += 1
                    else if (settings.completeSetup()) window.close()
                }
            }
        }
    }

    Confirmation {
        id: confirmScale
        title: "Keep this display scale?"
        closePolicy: Popup.NoAutoClose
        contentItem: ColumnLayout {
            spacing: 16
            DisplayText {
                Layout.fillWidth: true
                text: "The previous scale will return in " + (settings.preview.remaining || 0) + " seconds."
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Liquid.ActionButton { text: "Revert"; onClicked: settings.finishScale(false) }
                Liquid.ActionButton { text: "Keep changes"; primary: true; onClicked: settings.finishScale(true) }
            }
        }
    }

    Confirmation {
        id: confirmPower
        title: "Shut down neinOS?"
        contentItem: ColumnLayout {
            spacing: 16
            DisplayText { Layout.fillWidth: true; text: "Save your open work before shutting down." }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Liquid.ActionButton { text: "Cancel"; onClicked: confirmPower.close() }
                Liquid.ActionButton {
                    text: "Shut down"
                    approval: true
                    onClicked: { confirmPower.close(); settings.shutDown() }
                }
            }
        }
    }
}
