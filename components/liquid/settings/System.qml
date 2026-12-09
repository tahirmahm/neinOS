import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../design" as Liquid

ApplicationWindow {
    id: window
    readonly property string mode: settings.initialMode
    property string page: settings.initialSection
    property int step: 0
    property string query: ""
    property bool hadControlFocus: false
    property bool restoreAfterScalePreview: false
    property real setupLaunchOffsetX: 0
    property real setupLaunchOffsetY: 0
    readonly property bool compact: mode === "control"
    readonly property bool welcome: mode === "setup"
    readonly property bool narrow: width < 820
    // Let the compositor size a maximized Settings window at the new scale.
    readonly property bool usePreferredSize: compact || welcome || (!restoreAfterScalePreview
                                             && visibility !== Window.Maximized && visibility !== Window.FullScreen)
    readonly property var categories: [
        { key: "appearance", label: "Appearance", icon: "appearance", words: "theme light dark material motion", shown: true },
        { key: "display", label: "Displays", icon: "display", words: "resolution scale zoom monitor", shown: settings.screens.length > 0 },
        { key: "sound", label: "Sound", icon: "audio", words: "volume mute speaker headphones output", shown: !!settings.audio.available },
        { key: "network", label: "Network", icon: "network", words: "internet wifi connections ethernet", shown: !!settings.connectivity.available },
        { key: "models", label: "Intelligence", icon: "intelligence", words: "models agents provider project privacy", shown: !!settings.links.models },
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
        value: Math.min(window.compact ? 378 : window.welcome ? Math.min(680, Math.max(420, window.Screen.width - window.setupLaunchOffsetX - 18)) : 960,
                        Math.max(328, window.Screen.width * 0.80))
    }
    Binding on height {
        when: window.usePreferredSize
        restoreMode: Binding.RestoreNone
        value: Math.min(window.compact ? 109 + controlBody.implicitHeight + (controlNotice.visible ? controlNotice.implicitHeight + 12 : 0)
                        : window.welcome ? Math.min(360, Math.max(220, window.Screen.height - window.setupLaunchOffsetY - 86)) : 635,
                        Math.max(window.welcome ? 220 : 300, window.Screen.height * (window.welcome ? 0.50 : 0.74)))
    }
    minimumWidth: compact ? 318 : welcome ? 420 : 590
    minimumHeight: compact ? 220 : welcome ? 220 : 360
    flags: compact ? Qt.Window | Qt.FramelessWindowHint : Qt.Window
    title: compact ? "Control Centre" : welcome ? "Setup" : "System Settings"
    visible: true
    color: compact ? "transparent" : Liquid.Tokens.background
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
        // A floating Wayland window can retain its old position as the work area shrinks.
        if (!window.welcome && !window.compact && target > previous && window.visibility === Window.Windowed) {
            window.restoreAfterScalePreview = true
            window.showMaximized()
        }
        settings.previewScale(output, target)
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
            else if (window.hadControlFocus && !confirmPower.opened) window.close()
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
            if (window.restoreAfterScalePreview && !kept && window.visible && window.visibility === Window.Maximized)
                window.showNormal()
            window.restoreAfterScalePreview = false
        }
    }
    onClosing: if (settings.preview.token) settings.finishScale(false)
    Shortcut { sequence: "Esc"; enabled: window.compact && !confirmScale.opened && !confirmPower.opened; onActivated: window.close() }
    Shortcut { sequence: "Esc"; enabled: confirmScale.opened; onActivated: settings.finishScale(false) }
    Shortcut { sequence: "Ctrl+F"; enabled: !window.compact && !window.welcome; onActivated: search.forceActiveFocus() }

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
        color: Liquid.Tokens.surface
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
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: ["Auto", "Solid", "Frost", "Liquid"]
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
                        enabled: !settings.preview.token
                        onActivated: window.previewDisplayScale(displayRow.modelData.name, currentValue, displayRow.modelData.scale)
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
            SubtleText {
                Layout.fillWidth: true
                text: settings.links.models
                    ? "Configure an optional model and choose the project folder agents may access."
                    : "Model Settings are unavailable in this session. You can continue to the desktop."
            }
            Liquid.ActionButton {
                text: "Open Model Settings"
                iconName: "model"
                available: !!settings.links.models
                onClicked: settings.openTarget("models")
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

    RowLayout {
        visible: !window.compact && !window.welcome
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: narrow ? 190 : 220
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
                                    color: entry.highlighted ? Liquid.Tokens.surface : entry.hovered ? Liquid.Tokens.pressed : "transparent"
                                    border.width: entry.visualFocus ? 2 : entry.highlighted ? 1 : 0
                                    border.color: entry.visualFocus ? Liquid.Tokens.focus : Liquid.Tokens.divider
                                }
                                contentItem: RowLayout {
                                    spacing: 10
                                    Image {
                                        Layout.preferredWidth: 18; Layout.preferredHeight: 18
                                        source: Liquid.Tokens.icon(entry.modelData.icon)
                                        fillMode: Image.PreserveAspectFit
                                    }
                                    DisplayText {
                                        Layout.fillWidth: true
                                        text: entry.text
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
                    sourceComponent: ({ appearance: appearanceContent, display: displayContent,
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
        padding: 18
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                DisplayText {
                    Layout.fillWidth: true
                    text: "Control Centre"
                    font.pixelSize: Liquid.Tokens.headingSize
                    font.weight: Font.DemiBold
                }
                Liquid.IconButton { text: "Settings"; iconName: "settings"; onClicked: settings.openTarget("settings") }
                Liquid.IconButton { text: "Close"; iconName: "close"; onClicked: window.close() }
            }
            Rule { }
            ScrollView {
                id: controls
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    id: controlBody
                    width: controls.availableWidth
                    spacing: 14
                    Loader { Layout.fillWidth: true; sourceComponent: networkContent }
                    Rule { }
                    Loader { Layout.fillWidth: true; sourceComponent: soundContent }
                    Rule { }
                    RowLayout {
                        Layout.fillWidth: true
                        Liquid.ActionButton {
                            Layout.fillWidth: true
                            text: Liquid.Tokens.dark ? "Light appearance" : "Dark appearance"
                            iconName: "appearance"
                            onClicked: settings.selectScheme(Liquid.Tokens.dark ? "light" : "dark")
                        }
                        Liquid.IconButton {
                            text: "Display settings"; iconName: "display"
                            onClicked: settings.openTarget("display")
                        }
                    }
                    SubtleText { Layout.fillWidth: true; text: (settings.materials.selected || "Solid") + " surfaces" }
                    RowLayout {
                        visible: !!settings.notifications.available || settings.powerAvailable
                        Layout.fillWidth: true
                        spacing: 10
                        Liquid.ControlRow {
                            visible: !!settings.notifications.available
                            Layout.fillWidth: true
                            title: "Do Not Disturb"
                            iconName: "night"
                            control: Switch {
                                Accessible.name: "Do Not Disturb"
                                checked: !!settings.notifications.quiet
                                onToggled: settings.setQuiet(checked)
                            }
                        }
                        Item { Layout.fillWidth: true; visible: !settings.notifications.available }
                        Liquid.IconButton {
                            visible: settings.powerAvailable
                            text: "Shut down…"
                            iconName: "power"
                            onClicked: confirmPower.open()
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
