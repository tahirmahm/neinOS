import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    property var journal: kern.mission.snapshot
    readonly property bool ready: journal.observed_at !== undefined
    property int section: 0
    readonly property bool compact: width < 550
    spacing: 10

    function localTime(seconds) {
        return new Date(seconds * 1000).toLocaleTimeString(Qt.locale(), Locale.ShortFormat)
    }
    function inspect(id) {
        if (!kern.working) kern.mission.inspect(id)
    }

    component Detail: Copy {
        font.pixelSize: 13; color: Optical.secondary
    }
    component Metric: Rectangle {
        required property string heading
        required property string value
        Layout.fillWidth: true; Layout.preferredWidth: 130
        implicitHeight: 62
        radius: 12; color: Optical.paper; border.color: Optical.divider
        Column {
            anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: 12; anchors.rightMargin: 8; spacing: 2
            Detail { width: parent.width; text: parent.parent.heading; font.pixelSize: 12; elide: Text.ElideRight; wrapMode: Text.NoWrap }
            Copy { text: parent.parent.value; font.pixelSize: 21; font.weight: Font.DemiBold }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        ColumnLayout {
            Layout.fillWidth: true; spacing: 2
            Copy { text: "Mission Control"; font.pixelSize: 24; font.weight: Font.DemiBold }
            Detail {
                text: view.ready ? "Updated " + view.localTime(view.journal.observed_at) :
                      kern.mission.busy ? "Reading the Objective journal…" : ""
            }
        }
        Item { Layout.fillWidth: true }
        KButton { objectName: "missionRefresh"; text: "Refresh"; enabled: !kern.mission.busy; onClicked: kern.mission.refresh() }
    }
    Detail { Layout.fillWidth: true; visible: !!kern.mission.error; text: kern.mission.error; Accessible.role: Accessible.AlertMessage }
    GridLayout {
        Layout.fillWidth: true; visible: view.ready
        columns: view.compact ? 2 : 4; columnSpacing: 7; rowSpacing: 6
        Metric { heading: "Saved objectives"; value: String(view.journal.objectives ?? "—") }
        Metric { heading: "Waiting grants"; value: String(view.journal.counts?.waiting ?? 0) }
        Metric { heading: "Running grants"; value: String(view.journal.counts?.running ?? 0) }
        Metric { heading: "Visible evaluators"; value: String(view.journal.processes?.evaluators ?? "—") }
    }
    RowLayout {
        Layout.fillWidth: true; visible: view.ready; spacing: 4
        Repeater {
            model: ["Maintenance", "Attempts", "Resources"]
            delegate: KButton {
                required property int index
                required property string modelData
                objectName: "missionTab" + index
                text: modelData
                primary: index === view.section
                checked: index === view.section
                Accessible.selected: checked
                onClicked: view.section = index
            }
        }
        Item { Layout.fillWidth: true }
    }
    ScrollView {
        id: scroller
        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
        contentWidth: availableWidth
        ColumnLayout {
            width: scroller.availableWidth
            spacing: 8
            Repeater {
                model: view.section === 0 ? (view.journal.grants || []) : []
                delegate: Button {
                    id: grant
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: grantBody.implicitHeight + 20
                    objectName: "missionGrant_" + modelData.id
                    Accessible.name: modelData.title + ", " + modelData.state_now + ". Inspect maintenance"
                    hoverEnabled: true; enabled: !kern.working
                    onClicked: view.inspect(modelData.id)
                    background: Rectangle {
                        radius: 12; color: Optical.paper
                        border.color: grant.visualFocus || grant.hovered ? Optical.ink : Optical.divider
                        border.width: grant.visualFocus ? 2 : 1
                    }
                    contentItem: ColumnLayout {
                        id: grantBody
                        spacing: 2
                        RowLayout {
                            Layout.fillWidth: true
                            Copy {
                                Layout.fillWidth: true; Layout.leftMargin: 8
                                text: grant.modelData.title; font.weight: Font.DemiBold
                                maximumLineCount: 2; elide: Text.ElideRight
                            }
                            Detail { text: grant.modelData.state_now; Layout.rightMargin: 8; font.weight: Font.DemiBold }
                        }
                        Detail {
                            Layout.fillWidth: true; Layout.leftMargin: 8; Layout.rightMargin: 6
                            text: grant.modelData.source_title + "." + grant.modelData.source_key + " → " +
                                  grant.modelData.target_field + "   ·   source r" + grant.modelData.source_revision +
                                  (["waiting", "running"].includes(grant.modelData.state_now) ?
                                      "   ·   " + grant.modelData.remaining + " attempts left" : "")
                        }
                        Detail {
                            Layout.fillWidth: true; Layout.leftMargin: 8; Layout.rightMargin: 6
                            visible: !!(grant.modelData.deadline_seconds || grant.modelData.max_age_seconds || grant.modelData.priority)
                            text: [grant.modelData.deadline_seconds ? "Deadline " + grant.modelData.deadline_seconds + " s" : "",
                                   grant.modelData.max_age_seconds ? "Source age ≤ " + grant.modelData.max_age_seconds + " s" : "",
                                   grant.modelData.priority ? "High priority" : ""].filter(Boolean).join("   ·   ")
                        }
                        Detail {
                            visible: !!grant.modelData.last_error; Layout.fillWidth: true; Layout.leftMargin: 8
                            text: grant.modelData.last_error
                        }
                    }
                }
            }
            Detail {
                visible: view.ready && view.section === 0 && !view.journal.grant_count
                Layout.fillWidth: true
                text: "No maintenance grants. Open a saved workspace and choose Inspect → Maintain to authorize updates."
            }
            Detail {
                visible: view.section === 0 && (view.journal.grants || []).length < (view.journal.grant_count || 0)
                text: (view.journal.grants || []).length + " of " + view.journal.grant_count + " grants shown"
            }
            Copy {
                visible: view.section === 1 && (view.journal.attempts || []).length > 0
                Layout.fillWidth: true
                text: "Latest " + (view.journal.attempts || []).length + " maintenance attempts"
                font.weight: Font.DemiBold
            }
            Detail {
                visible: view.section === 1 && (view.journal.attempts || []).length > 0
                Layout.fillWidth: true
                text: view.journal.dispatches + " evaluator launches · " + view.journal.shared +
                      " shared expression hits · " + view.journal.rejected + " rejected"
            }
            Repeater {
                model: view.section === 1 ? (view.journal.attempts || []) : []
                delegate: Rectangle {
                    id: attempt
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: attemptBody.implicitHeight + 18
                    radius: 12; color: Optical.paper; border.color: Optical.divider
                    ColumnLayout {
                        id: attemptBody
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 9; spacing: 3
                        RowLayout {
                            Layout.fillWidth: true
                            Copy { Layout.fillWidth: true; text: attempt.modelData.title; font.weight: Font.DemiBold }
                            Detail { text: attempt.modelData.state + " · " + view.localTime(attempt.modelData.started) }
                        }
                        Detail {
                            Layout.fillWidth: true
                            text: "Source r" + attempt.modelData.source_revision + " → target r" + attempt.modelData.target_revision +
                                  " · " + attempt.modelData.dispatches + " launches · " + attempt.modelData.shared + " shared hits"
                        }
                        Detail { visible: !!attempt.modelData.detail; Layout.fillWidth: true; text: attempt.modelData.detail }
                    }
                }
            }
            Detail {
                visible: view.ready && view.section === 1 && !(view.journal.attempts || []).length
                text: "No maintenance attempts recorded."
            }
            ColumnLayout {
                visible: view.ready && view.section === 2; Layout.fillWidth: true; spacing: 8
                Copy { text: "Synthesis"; font.weight: Font.DemiBold; font.pixelSize: 17 }
                Detail { Layout.fillWidth: true; text: "Selected model: " + (view.journal.provider || "Unavailable") }
                Detail {
                    visible: view.journal.processes?.synthesis_servers !== undefined
                    text: "Visible local synthesis servers: " + (view.journal.processes?.synthesis_servers ?? "—")
                }
                Detail {
                    Layout.fillWidth: true
                    text: "Process counts cover this user at the sample. Short runs can finish between samples."
                }
                Copy { text: "System pressure"; font.weight: Font.DemiBold; font.pixelSize: 17 }
                Detail {
                    Layout.fillWidth: true
                    text: Object.keys(view.journal.pressure || {}).length ? "Time with at least one task stalled, averaged over 10 seconds." :
                          "Linux pressure readings are unavailable in this session."
                }
                Repeater {
                    model: Object.keys(view.journal.pressure || {})
                    delegate: Detail {
                        required property string modelData
                        text: ({"cpu": "CPU", "memory": "Memory", "io": "I/O"})[modelData] + "   " +
                              Number(view.journal.pressure[modelData]).toFixed(2) + "%"
                    }
                }
            }
        }
    }
}
