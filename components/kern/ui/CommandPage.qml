import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    property bool filesOnly: false
    property real density: Math.max(0.86, Math.min(1.25, (width + 48) / 680))
    readonly property var answer: kern.search.answer
    readonly property bool calculating: answer.value !== undefined || answer.error !== undefined
    property bool copied: false
    function copyResult() {
        kern.search.copyAnswer()
        copied = true
    }
    readonly property bool searching: !!input.text.trim() || filesOnly
    spacing: 14 * density
    Item {
        Layout.fillWidth: true
        Layout.preferredHeight: 59 * view.density
        Entry {
            id: input
            objectName: "commandInput"
            Accessible.name: "Command or workspace request"
            anchors.fill: parent
            leftPadding: 64
            rightPadding: shortcut.width + 24
            placeholderText: view.filesOnly ? "Search authorized files…" : "What would you like to do?"
            font.pixelSize: 23 * view.density
            onTextChanged: { view.copied = false; kern.search.search(text, view.filesOnly) }
            onAccepted: {
                if (view.calculating) {
                    if (view.answer.value !== undefined) {
                        view.copyResult()
                        copyResultButton.forceActiveFocus()
                    }
                    return
                }
                if (matches.count > 0) kern.search.activate(matches.currentIndex >= 0 ? matches.currentIndex : 0)
                else if (text.trim() && !view.filesOnly) kern.prepare(text)
                else if (!view.searching) files.forceActiveFocus()
            }
            Keys.onDownPressed: {
                if (view.calculating && view.answer.value !== undefined) copyResultButton.forceActiveFocus()
                else if (view.searching && matches.count) { matches.currentIndex = 0; matches.forceActiveFocus() }
                else if (!view.searching) files.forceActiveFocus()
            }
            KeyNavigation.down: files
            Component.onCompleted: Qt.callLater(forceActiveFocus)
            background: Rectangle {
                radius: 19
                color: Optical.dark ? "#c9424346" : "#d9ffffff"
                border.color: Optical.rim
            }
        }
        Image { anchors.left: parent.left; anchors.leftMargin: 20; anchors.verticalCenter: parent.verticalCenter; width: 26; height: 26; source: Optical.icon("search") }
        Rectangle {
            id: shortcut
            anchors.right: parent.right
            anchors.rightMargin: 13
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width >= 420 ? hint.implicitWidth + 18 : 0
            visible: width > 0
            height: 30
            radius: 10
            color: Optical.dark ? "#56575a" : "#d9dade"
            Copy { id: hint; anchors.centerIn: parent; text: view.calculating && view.answer.value !== undefined ? "Copy ↵" : input.text.length ? "Enter ↵" : "Super Space"; font.pixelSize: 13; font.weight: Font.Medium }
        }
    }
    Rectangle {
        visible: !view.searching
        Layout.fillWidth: true
        Layout.fillHeight: true
        color: Optical.dark ? "#763b3c3e" : surfaceMaterial.filtered ? "#30ffffff" : "#55ffffff"
        radius: 17
        ColumnLayout {
            anchors.fill: parent
            spacing: 0
            CommandRow {
                id: files
                objectName: "filesRoute"
                Layout.fillWidth: true; Layout.fillHeight: true
                heading: "Find a file"; detail: "Search your computer"; glyph: "files"; divide: true
                KeyNavigation.up: input; KeyNavigation.down: create
                onClicked: { view.filesOnly = true; kern.search.search(input.text, true); input.forceActiveFocus() }
            }
            CommandRow {
                id: create
                objectName: "createRoute"
                Layout.fillWidth: true; Layout.fillHeight: true
                heading: "Create a workspace"; detail: "Generate interactive functionality"; glyph: "launcher"; divide: true
                KeyNavigation.up: files; KeyNavigation.down: manage
                onClicked: kern.prepare(input.text)
            }
            CommandRow {
                id: manage
                objectName: "manageRoute"
                Layout.fillWidth: true; Layout.fillHeight: true
                heading: "Manage objectives"; detail: "Open and combine saved workspaces"; glyph: "workflow"
                KeyNavigation.up: create
                onClicked: kern.go("objects")
            }
        }
    }

    ColumnLayout {
        visible: view.calculating
        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8
        Copy { text: "Answer"; font.weight: Font.DemiBold; font.pixelSize: 14 }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true
            color: Optical.paper; radius: 16; border.color: Optical.divider
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 14; spacing: 4
                RowLayout {
                    Layout.fillWidth: true
                    Copy { text: "Calculator"; Layout.fillWidth: true; font.weight: Font.DemiBold }
                    KButton {
                        id: copyResultButton
                        objectName: "copyInlineAnswer"
                        visible: view.answer.value !== undefined
                        text: view.copied ? "Copied" : "Copy result"
                        onClicked: view.copyResult()
                        Keys.onReturnPressed: view.copyResult()
                        Keys.onEnterPressed: view.copyResult()
                        KeyNavigation.up: input
                    }
                }
                Copy {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    objectName: "inlineAnswer"
                    horizontalAlignment: view.answer.error ? Text.AlignLeft : Text.AlignRight
                    verticalAlignment: Text.AlignVCenter
                    text: view.answer.error || ((view.answer.rounded ? "≈ " : "") + (view.answer.display || ""))
                    font.weight: view.answer.error ? Font.Normal : Font.DemiBold
                    font.pixelSize: view.answer.error ? 15 : 34 * view.density
                    fontSizeMode: Text.Fit; minimumPixelSize: 13
                    wrapMode: Text.WrapAnywhere
                }
            }
        }
        KButton {
            objectName: "findCalculationInFiles"
            Layout.alignment: Qt.AlignRight
            text: "Search files instead"
            onClicked: { view.filesOnly = true; kern.search.search(input.text, true); input.forceActiveFocus() }
        }
    }
    ColumnLayout {
        visible: view.searching && !view.calculating
        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 4
        ListView {
            id: matches
            objectName: "localResults"
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true
            model: kern.search.rows
            currentIndex: -1
            keyNavigationWraps: true
            Keys.onReturnPressed: kern.search.activate(currentIndex)
            Keys.onEnterPressed: kern.search.activate(currentIndex)
            delegate: Button {
                id: hit
                required property var modelData
                required property int index
                width: matches.width - 6
                implicitHeight: 47
                Accessible.name: modelData.title + ", " + modelData.detail
                hoverEnabled: true
                onClicked: kern.search.activate(index)
                background: Rectangle {
                    radius: 10
                    color: hit.hovered || (matches.activeFocus && hit.ListView.isCurrentItem) ? Optical.paper : "transparent"
                }
                contentItem: ColumnLayout {
                    spacing: 0
                    Copy { Layout.fillWidth: true; text: hit.modelData.title; font.weight: Font.DemiBold; elide: Text.ElideRight; maximumLineCount: 1 }
                    Copy { Layout.fillWidth: true; text: hit.modelData.detail; color: Optical.secondary; elide: Text.ElideRight; maximumLineCount: 1; font.pixelSize: 13 }
                }
            }
            ScrollBar.vertical: ScrollBar {}
        }
        Copy { visible: !!kern.search.fileNote; Layout.fillWidth: true; text: kern.search.fileNote; font.pixelSize: 13; color: Optical.secondary }
        RowLayout {
            Layout.fillWidth: true
            KButton { visible: view.filesOnly; text: "All results"; onClicked: { view.filesOnly = false; kern.search.search(input.text, false) } }
            KButton { visible: view.filesOnly; text: "Open Files"; onClicked: kern.files() }
            Item { Layout.fillWidth: true }
            KButton {
                visible: !view.filesOnly && !!input.text.trim()
                objectName: "createFromQuery"
                text: "Create a workspace"; primary: true
                onClicked: kern.prepare(input.text)
            }
        }
    }
}
