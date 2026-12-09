import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    property var record: kern.record
    property var source: kern.sources.find(r => r.id === chooser.currentValue)
    spacing: 8

    Copy { text: "Maintain a value"; font.pixelSize: 18; font.weight: Font.DemiBold }
    Copy {
        Layout.fillWidth: true
        text: kern.maintenance.state ? "State: " + kern.maintenance.state +
            (kern.maintenance.remaining !== undefined ? " · " + kern.maintenance.remaining + " runs remaining" : "") :
            "Use a value from another saved objective when it changes."
    }
    Copy {
        Layout.fillWidth: true; visible: !!kern.maintenance.last_error
        text: kern.maintenance.last_error || ""; color: Optical.secondary
    }
    Repeater {
        model: (kern.maintenance.attempts || []).slice(0, 3)
        delegate: Copy {
            required property var modelData
            Layout.fillWidth: true; color: Optical.secondary; font.pixelSize: 13
            text: "Source revision " + modelData.source_revision + " · " + modelData.state +
                  " · " + modelData.dispatches + " dispatched · " + modelData.shared + " shared"
        }
    }
    RowLayout {
        KButton {
            objectName: "chooseMaintenanceSource"
            text: "Choose source"; enabled: !kern.working
            onClicked: kern.listSources()
        }
        KButton {
            text: "Suspend"; visible: !!kern.maintenance.state && !["suspended", "revoked", "expired"].includes(kern.maintenance.state)
            enabled: !kern.working; onClicked: kern.maintain("suspend", {})
        }
        KButton {
            text: "Revoke"; visible: !!kern.maintenance.state && kern.maintenance.state !== "revoked"
            enabled: !kern.working; onClicked: kern.maintain("revoke", {})
        }
    }
    ComboBox {
        id: chooser
        objectName: "maintenanceSource"
        Layout.fillWidth: true
        model: kern.objects.filter(r => r.id !== view.record.id)
        textRole: "title"; valueRole: "id"; Accessible.name: "Source objective"
        visible: count > 0
    }
    KButton {
        objectName: "reviewMaintenanceSource"
        text: "Review source revision"; visible: !!chooser.currentValue; enabled: !kern.working
        onClicked: kern.loadSources([chooser.currentValue])
    }
    ColumnLayout {
        visible: !!view.source
        Layout.fillWidth: true
        Copy { Layout.fillWidth: true; text: view.source ? view.source.program.title + " · revision " + view.source.revision : "" }
        ComboBox {
            id: value
            Layout.fillWidth: true
            model: view.source ? view.source.program.outputs.concat(view.source.program.fields) : []
            textRole: "label"; valueRole: "id"; Accessible.name: "Watched source value"
        }
        Copy { text: "Update input"; color: Optical.secondary; font.pixelSize: 13 }
        ComboBox {
            id: field
            Layout.fillWidth: true; model: view.record.program.fields
            textRole: "label"; valueRole: "id"; Accessible.name: "Managed target field"
        }
        Copy {
            Layout.fillWidth: true
            text: "Allow the maintenance service to update this input after Searchlight closes. Allow up to 16 attempts over 24 hours, at least two seconds apart."
            font.pixelSize: 13; color: Optical.secondary
        }
        CheckBox {
            id: timing
            objectName: "maintenanceTiming"
            text: "Set update timing"
            Accessible.name: text
        }
        GridLayout {
            visible: timing.checked; columns: 2; columnSpacing: 8
            Layout.fillWidth: true
            Copy { text: "Update deadline"; font.pixelSize: 13 }
            ComboBox {
                id: deadline; objectName: "maintenanceDeadline"; Layout.fillWidth: true
                model: ["No deadline", "10 seconds", "1 minute", "5 minutes"]
                Accessible.name: "Update deadline from source change or authorization"
            }
            Copy { text: "Maximum source age"; font.pixelSize: 13 }
            ComboBox {
                id: freshness; objectName: "maintenanceFreshness"; Layout.fillWidth: true
                model: ["Any age", "30 seconds", "5 minutes", "1 hour"]
                Accessible.name: "Maximum source revision age"
            }
            CheckBox {
                id: urgent; Layout.columnSpan: 2
                text: "High priority when deadlines match"
                Accessible.name: text
            }
        }
        Copy {
            visible: timing.checked; Layout.fillWidth: true; color: Optical.secondary; font.pixelSize: 13
            text: "Count the deadline from the source change or your authorization, whichever came later. A missed window uses one attempt and keeps your current value."
        }
        KButton {
            objectName: "authorizeMaintenance"
            text: "Authorize updates"; primary: true
            enabled: !!value.currentValue && !!field.currentValue && !kern.working
            onClicked: kern.maintain("authorize", {"field": field.currentValue, "source": view.source.id,
                "sourceKey": value.currentValue, "sourceRevision": view.source.revision,
                "deadlineSeconds": timing.checked ? [0, 10, 60, 300][deadline.currentIndex] : 0,
                "maxAgeSeconds": timing.checked ? [0, 30, 300, 3600][freshness.currentIndex] : 0,
                "priority": timing.checked && urgent.checked ? 1 : 0})
        }
    }
}
