import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    property bool selecting: false
    property var selected: []
    spacing: 12
    RowLayout {
        Layout.fillWidth: true
        Copy { Layout.fillWidth: true; text: "Objectives"; font.pixelSize: 24; font.weight: Font.DemiBold }
        KButton {
            text: view.selecting ? "Cancel" : "Combine"
            visible: kern.objects.length > 1
            enabled: !kern.working
            onClicked: { view.selecting = !view.selecting; view.selected = [] }
        }
        KButton { text: "Create"; primary: true; enabled: !kern.working; onClicked: kern.prepare("") }
    }
    Copy {
        visible: !kern.objects.length && !kern.working && !kern.error
        text: "Create a workspace to save your first objective."
        color: Optical.secondary
    }
    ListView {
        id: list
        Layout.fillWidth: true; Layout.fillHeight: true
        model: kern.objects
        spacing: 6
        clip: true
        currentIndex: -1
        ScrollBar.vertical: ScrollBar {}
        delegate: Button {
            id: item
            required property var modelData
            width: list.width - (list.contentHeight > list.height ? 12 : 0)
            implicitHeight: 58
            objectName: "objective_" + modelData.id
            Accessible.name: modelData.title
            enabled: !kern.working
            hoverEnabled: true
            property bool selected: view.selected.includes(modelData.id)
            onClicked: {
                if (!view.selecting) kern.open(modelData.id)
                else if (selected) view.selected = view.selected.filter(i => i !== modelData.id)
                else view.selected = view.selected.concat([modelData.id])
            }
            background: Rectangle {
                radius: 12
                color: item.selected ? "#ffe681" : Optical.paper
                border.color: item.visualFocus || item.hovered ? Optical.ink : Optical.divider
                border.width: item.visualFocus ? 2 : 1
            }
            contentItem: RowLayout {
                spacing: 12
                Image { Layout.leftMargin: 8; Layout.preferredWidth: 24; Layout.preferredHeight: 24; source: Optical.icon("launcher") }
                Copy {
                    Layout.fillWidth: true
                    color: item.selected ? "#101114" : Optical.ink
                    text: item.modelData.title
                    font.weight: Font.DemiBold
                    maximumLineCount: 2; elide: Text.ElideRight
                }
                Copy { text: item.selected ? "✓" : "r" + item.modelData.revision; color: item.selected ? "#101114" : Optical.secondary; Layout.rightMargin: 10 }
            }
        }
    }
    RowLayout {
        visible: view.selecting
        Layout.fillWidth: true
        Entry { id: title; Layout.fillWidth: true; placeholderText: "Combined workspace name"; Accessible.name: placeholderText }
        KButton {
            text: "Combine (" + view.selected.length + ")"
            enabled: view.selected.length >= 2 && !!title.text.trim() && !kern.working
            primary: true
            onClicked: kern.compose(title.text, view.selected)
        }
    }
}
