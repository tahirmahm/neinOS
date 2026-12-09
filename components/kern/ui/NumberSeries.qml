import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: editor
    required property var values
    required property string label
    required property string port
    signal edited(var numbers, bool valid)
    spacing: 5

    function reload() {
        rows.clear()
        for (const value of values) rows.append({entry: String(value)})
    }
    function publish() {
        const numbers = []
        let valid = true
        for (let i = 0; i < rows.count; ++i) {
            const raw = rows.get(i).entry.trim()
            const value = Number(raw)
            if (!raw || !Number.isFinite(value)) valid = false
            numbers.push(value)
        }
        edited(numbers, valid)
    }
    onValuesChanged: if (values) reload()
    ListModel { id: rows }
    Repeater {
        model: rows
        delegate: RowLayout {
            required property int index
            required property string entry
            Layout.fillWidth: true
            Entry {
                objectName: "seriesInput_" + editor.port + "_" + index
                Layout.fillWidth: true
                Accessible.name: editor.label + ", value " + (index + 1)
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                text: entry
                onTextEdited: { rows.setProperty(index, "entry", text); editor.publish() }
            }
            KButton {
                text: "−"
                Accessible.name: "Remove value " + (index + 1)
                onClicked: { rows.remove(index); editor.publish() }
            }
        }
    }
    KButton {
        objectName: "seriesAdd_" + editor.port
        text: "Add value"
        enabled: rows.count < 32
        onClicked: { rows.append({entry: "0"}); editor.publish() }
    }
}
