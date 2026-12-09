import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    property bool selecting: false
    property var selected: []
    property var links: []
    property bool wiring: false
    onSelectedChanged: { links = []; wiring = false }
    spacing: 12
    RowLayout {
        Layout.fillWidth: true
        Copy { Layout.fillWidth: true; text: "Objectives"; font.pixelSize: 24; font.weight: Font.DemiBold }
        KButton {
            objectName: "missionRoute"
            text: "Mission Control"
            enabled: !kern.working
            onClicked: kern.go("mission")
        }
        KButton {
            objectName: "compositionToggle"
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
    ColumnLayout {
        Layout.fillWidth: true; visible: view.selecting && view.selected.length >= 2
        KButton {
            objectName: "connectionToggle"
            text: view.wiring ? "Hide connections" : "Connect outputs to inputs…"
            enabled: !kern.working
            onClicked: {
                view.wiring = !view.wiring
                if (view.wiring) kern.loadSources(view.selected)
            }
        }
        GridLayout {
            visible: view.wiring && kern.sources.length >= 2
            Layout.fillWidth: true; columns: view.width < 600 ? 1 : 2
            ComboBox {
                id: from
                objectName: "connectionSource"
                Layout.fillWidth: true
                model: kern.sources.map(r => ({"title": r.program.title, "id": r.id}))
                textRole: "title"; valueRole: "id"; Accessible.name: "Source workspace"
            }
            ComboBox {
                id: output
                objectName: "connectionOutput"
                Layout.fillWidth: true
                model: kern.sources.find(r => r.id === from.currentValue)?.program.outputs || []
                textRole: "label"; valueRole: "id"; Accessible.name: "Source output"
            }
            ComboBox {
                id: to
                objectName: "connectionTarget"
                Layout.fillWidth: true
                model: kern.sources.filter(r => r.id !== from.currentValue).map(r => ({"title": r.program.title, "id": r.id}))
                textRole: "title"; valueRole: "id"; Accessible.name: "Receiving workspace"
            }
            ComboBox {
                id: field
                objectName: "connectionField"
                Layout.fillWidth: true
                model: kern.sources.find(r => r.id === to.currentValue)?.program.fields || []
                textRole: "label"; valueRole: "id"; Accessible.name: "Receiving input"
            }
            KButton {
                objectName: "connectPorts"
                text: "Connect"; enabled: !!output.currentValue && !!field.currentValue
                onClicked: {
                    const remaining = view.links.filter(e => e.to_objective !== to.currentValue || e.field !== field.currentValue)
                    view.links = remaining.concat([{"from_objective": from.currentValue, "output": output.currentValue,
                                                    "to_objective": to.currentValue, "field": field.currentValue}])
                }
            }
        }
        Repeater {
            model: view.links
            delegate: Copy {
                required property var modelData
                text: (kern.sources.find(r => r.id === modelData.from_objective)?.program.title || "") +
                      "." + modelData.output + " → " +
                      (kern.sources.find(r => r.id === modelData.to_objective)?.program.title || "") + "." + modelData.field
            }
        }
    }
    RowLayout {
        visible: view.selecting
        Layout.fillWidth: true
        Entry { id: title; objectName: "compositionTitle"; Layout.fillWidth: true; placeholderText: "Combined workspace name"; Accessible.name: placeholderText }
        KButton {
            objectName: "combineButton"
            text: "Combine (" + view.selected.length + ")"
            enabled: view.selected.length >= 2 && !!title.text.trim() && !kern.working
            primary: true
            onClicked: kern.compose(title.text, view.selected, view.links)
        }
    }
}
